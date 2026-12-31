//
// kernel.h
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     https://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.
//
// Modifications Copyright (C) 2026 aminch <https://github.com/aminch>
// Modified for BMA800XL from BMC64's src/kernel.h: parts of the class (the
// USB handlers, Run and the Circle device members) come from it and
// viceapp.h; the rest is BMA800XL's.
//
// The Circle kernel for BM800Pad (bm800rpi4 for Raspberry Pi 4 and bm800rpi5
// for Raspberry Pi 5): brings up the hardware, then runs the atari800 emulator
// on core 1 while core 0 services USB and cores 2 and 3 assist with video
// scaling/CRT rendering.
//

#ifndef BMA800XL_KERNEL_H_
#define BMA800XL_KERNEL_H_

#include <SDCard/emmc.h>
#include <circle/actled.h>
#include <circle/cputhrottle.h>
#include <circle/devicenameservice.h>
#include <circle/exceptionhandler.h>
#include <circle/gpiomanager.h>
#include <circle/gpiopin.h>
#include <circle/input/console.h>
#include <circle/input/mouse.h>
#include <circle/interrupt.h>
#include <circle/koptions.h>
#include <circle/logger.h>
#include <circle/memory.h>
#include <circle/multicore.h>
#include <circle/nulldevice.h>
#include <circle/sched/scheduler.h>
#include <circle/sched/task.h>
#include <circle/serial.h>
#include <circle/spinlock.h>
#include <circle/timer.h>
#include <circle/types.h>
#include <circle/usb/usbgamepad.h>
#include <circle/usb/usbhcidevice.h>
#include <circle/usb/usbkeyboard.h>
#if RASPPI == 4 && !defined(USE_XHCI_INTERNAL)
#include <circle/usb/xhcisharedmemallocator.h>
#elif RASPPI >= 5
#include <circle/usb/dwhcidevice.h>
#endif
#include <fatfs/ff.h>

#include "host.h"
#include "logging.h"
#include "options.h"

// Display and sound through Circle's framebuffer, Pi 4 / Pi 5 HVS/KMS, V3D
// 4.2 / 7.1 GPU and HDMI/headphone sound drivers (src/av/, src/kms/, src/v3d/).
#include "av/sound.h"
#include "av/video.h"
#include "v3d/crt.h"

#define MAX_KEYBOARDS 4
#define MAX_MICE 4

enum TShutdownMode { ShutdownNone, ShutdownHalt, ShutdownReboot };

// Runs the emulator on core 1; cores 2 and 3 help draw filtered frames.
class CEmulatorCore : public CMultiCoreSupport {
public:
  CEmulatorCore(CMemorySystem *pMemorySystem);
  void Run(unsigned nCore) override;
  void Launch(void);

private:
  volatile bool m_bLaunch;
};

class CKernel {
public:
  CKernel(void);
  ~CKernel(void);

  bool Initialize(void);
  TShutdownMode Run(void);

  // Called (through host.h) from the emulator on core 1.
  int VideoInit(int width, int height, uint8_t **pixels, int *pitch);
  void DisplaySize(int *width, int *height);
  bool DisplayMatchRate(double fps);
  bool DisplayResolutionChoice(void);
  void VideoSetView(int x, int y, int w, int h, double aspect);
  void VideoSetPalette(int index, uint32_t rgb);
  void VideoUpdatePalette(void);
  void VideoPresent(int wait_vsync);
  unsigned SoundOpen(unsigned freq, int channels, unsigned latency_frames);
  void SoundClose(void);
  unsigned SoundFreeFrames(void);
  unsigned SoundMinBufferMs(void);
  void SoundWrite(const int16_t *samples, unsigned frames);
  int KeyEvent(int *usage, int *pressed);
  int KeyDown(int usage);
  unsigned KeyModifiers(void);
  int PadState(int pad);
  int PadInfo(int pad, struct host_pad_info *info);
  uint32_t PadButtons(int pad);
  int PadInput(int pad, struct host_pad_input *input);
  unsigned Mouse(int *dx, int *dy);
  unsigned USBStick(int n) const {
    return n >= 0 && n < HOST_USB_STICKS ? m_USBStick[n] : 0;
  }
  int GpioJoystick(int port);
  int GpioPaddle(int port, int paddle);
  double Time(void);
  void Reboot(void);
  void PowerOff(void);
  bool SetLogDestination(int destination);
  int GetLogDestination(void) const { return mLog.GetDestination(); }
  // Core 1: writes queued log text to the log file.
  void DrainLog(void) { mLog.Drain(); }

  static CKernel *Get(void) { return s_pThis; }

private:
  static void KeyStatusHandlerRaw(unsigned char ucModifiers,
                                  const unsigned char RawKeys[6], void *pArg);
  static void KeyboardRemovedHandler(CDevice *pDevice, void *pContext);
  static void GamePadStatusHandler(unsigned nDeviceIndex,
                                   const TGamePadState *pState);
  static void GamePadRemovedHandler(CDevice *pDevice, void *pContext);
  static void MouseStatusHandler(unsigned nButtons, int nDisplacementX,
                                 int nDisplacementY, int nWheelMove,
                                 void *pArg);
  static void MouseRemovedHandler(CDevice *pDevice, void *pContext);
  static void USBStickRemovedHandler(CDevice *pDevice, void *pContext);

public:
  // Core 0, task level: sets up USB devices that were plugged in.
  void UpdateUSBPlugAndPlay(void);

private:
  void SetupUSBKeyboards(void);
  void SetupUSBGamePads(void);
  void SetupUSBMice(void);
  void SetupUSBSticks(void);
  void SetupGPIOJoysticks(void);
  void SetupGPIOPaddles(void);
  void PollGPIOPaddles(void);
  void FeedGPIOPaddleBytes(const uint8_t *data, unsigned length);
  void PushKeyEvent(int usage, int pressed);
  void UpdateMergedKeys(void);

private:
  // Order matters: members are constructed in this order.
  CActLED mActLED;
  CKernelOptions mKernelOptions;
  Options mOptions;
  CDeviceNameService mDeviceNameService;
  CNullDevice mNullDevice;
  CExceptionHandler mExceptionHandler;
  CInterruptSystem mInterrupt;
  // UART0 (GPIO14/15, Circle device 0) for console logging and serial monitor.
  CSerialDevice mSerial;
  // UART4 on Pi 4 (Circle device 4) / UART3 on Pi 5 (Circle device 3),
  // both on GPIO8 TX / GPIO9 RX, for binary paddle frames from the RP2040
  // ADC bridge when GPIO controllers are enabled.
  CSerialDevice mPaddleSerial;
  // The logger and stdio write here; it passes it on to mSerial, a file or
  // nowhere.
  CLogDevice mLog;
  CTimer mTimer;
  CLogger mLogger;
  CScheduler mScheduler;
  CGPIOManager mGPIOManager;
  // Sets the ARM's clock to its maximum when cmdline.txt has fast=true
  // otherwise bare metal runs at the minimum (Circle's doc/realtime.txt).
  CCPUThrottle mCPUThrottle;
  CEMMCDevice mEMMC;
  FATFS mFileSystem;
  // The USB sticks (umsd1..umsd3) as the FatFs volumes "USB:", "USB2:" and
  // "USB3:". Mounted once at boot without reading them; FatFs reads a stick
  // in when it is first used, and again after it has been pulled out or
  // swapped (Circle's addon/fatfs/diskio.cpp drops a removed device).
  FATFS mUSBFileSystem[HOST_USB_STICKS];
#if RASPPI == 4 && !defined(USE_XHCI_INTERNAL)
  CXHCISharedMemAllocator mUSBSharedMem;
  CUSBHCIDevice mUSBHCI;
  CXHCIDevice mUSBHCIInternal;
#elif RASPPI >= 5
  CUSBHCIDevice mUSBHCI;
  CDWHCIDevice mUSBOTGHCI;
#else
  CUSBHCIDevice mUSBHCI;
#endif
  CConsole mConsole;
  CEmulatorCore mEmulatorCore;

  Pi4Video mVideo;
  Pi4Sound mPi4Sound;
  v3d::Gpu mGpu;
  v3d::Renderer mRenderer;
  v3d::Crt mCrt;

  // Keyboards. Each reports its own set of pressed keys; the emulator sees
  // the union of all of them.
  CUSBKeyboardDevice *m_pKeyboard[MAX_KEYBOARDS];
  unsigned m_KeyboardIndex[MAX_KEYBOARDS];
  unsigned char m_KeyboardModifiers[MAX_KEYBOARDS];
  unsigned char m_KeyboardKeys[MAX_KEYBOARDS][6];
  unsigned char m_KeyDown[256];
  unsigned char m_MergedModifiers;

  // Keyboard events from the USB interrupt (core 0) to the emulator (core 1).
  // Single producer, single consumer.
  enum { KEY_QUEUE_SIZE = 128 };
  volatile unsigned m_KeyQueueHead;
  volatile unsigned m_KeyQueueTail;
  unsigned short m_KeyQueue[KEY_QUEUE_SIZE];

  CUSBGamePadDevice *m_pGamePad[HOST_PADS];
  volatile int m_PadState[HOST_PADS];
  struct host_pad_info m_PadInfo[HOST_PADS];
  uint32_t m_PadButtons[HOST_PADS];
  struct host_pad_input m_PadInput[HOST_PADS];
  // Axes the direction is read from on pads Circle doesn't know.
  int m_PadAxisX[HOST_PADS];
  int m_PadAxisY[HOST_PADS];

  // Mice (guarded by m_Lock). The buttons are the union of each mouse's.
  // Movement from all of them adds up to one position; each report's
  // movement is spread evenly over the time since the report before, and
  // the emulator is given the position a fixed delay ago (Mouse()).
  CMouseDevice *m_pMouse[MAX_MICE];
  unsigned m_MouseIndex[MAX_MICE];
  unsigned m_MouseButtons[MAX_MICE];
  enum { MOUSE_HISTORY = 64 };
  struct TMouseReport {
    unsigned start, end;  // clock ticks the movement covers
    int x, y;             // position after it
    int dx, dy;           // the movement
  };
  TMouseReport m_MouseHistory[MOUSE_HISTORY];
  unsigned m_MouseReports = 0;     // reports kept so far
  unsigned m_MouseLastReport = 0;  // clock ticks
  int m_MouseX = 0, m_MouseY = 0;
  int m_MouseReadX = 0, m_MouseReadY = 0;  // position given to the emulator

  // The USB sticks plugged in, set on core 0 and read by the emulator on
  // core 1 (host_usb_stick()): each one's number, or 0 when there is none.
  CDevice *m_pUSBStick[HOST_USB_STICKS];
  unsigned m_USBStickIndex[HOST_USB_STICKS];
  volatile unsigned m_USBStick[HOST_USB_STICKS];
  unsigned m_USBSticks;  // sticks plugged in since boot

  bool m_bUSBReady;
#if (RASPPI == 4 && !defined(USE_XHCI_INTERNAL)) || RASPPI >= 5
  bool m_bUSBInternalReady;
#endif
  bool m_bGPIOJoysticks;
  CGPIOPin *m_pJoyPins[2][5];

  bool m_bGPIOPaddles;
  unsigned m_PaddleParseState;
  uint8_t m_PaddleFrame[4];
  unsigned m_GpioPaddlesLastTicks;
  // Atomic snapshot written on core 0 and read on core 1:
  // bit 32 = valid packet received, bytes 0..3 = POT0..POT3 (0..228).
  uint64_t m_GpioPaddlesPacked;

  CSpinLock m_Lock;

  static CKernel *s_pThis;
  // Until the emulator is launched only core 0 runs, and may write the log
  // file itself.
  bool mStarting = true;
  static void PanicHandler(void);
  friend void FlushStartupLog(void);
};

#endif
