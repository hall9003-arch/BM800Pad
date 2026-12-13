//
// test.cpp
//
// BMA800XL - A bare metal Atari 800XL emulator for Raspberry Pi
// Copyright (C) 2026 aminch <https://github.com/aminch>
//
// This program is free software: you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation, either version 3 of the License, or
// (at your option) any later version.
//
// This program is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU General Public License for more details.
//
// You should have received a copy of the GNU General Public License
// along with this program.  If not, see <https://www.gnu.org/licenses/>.
//
// Tests the shared filter kernel and mode-setting calculations
// (src/kms/common/) on a PC.
//
//   tools/pi4kms/run_tests.sh
//

#include "../../src/kms/common/filter.h"
#include "tests.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int g_failed = 0;

void Check(bool ok, const char *name, const char *what) {
  printf("%s  %s: %s\n", ok ? "PASS" : "FAIL", name, what);
  if (!ok) {
    g_failed++;
  }
}

static void TestKernel(kms::Filter filter, const char *name) {
  int c[32];
  kms::KernelCoefficients(filter, c);
  bool symmetric = true, in_range = true, sums = true;
  for (int i = 0; i < 32; i++) {
    symmetric = symmetric && c[i] == c[31 - i];
    in_range = in_range && c[i] >= -256 && c[i] <= 255;
  }
  for (int p = 0; p < 8; p++) {
    sums = sums && c[p] + c[p + 8] + c[p + 16] + c[p + 24] == 256;
  }
  Check(symmetric, name, "symmetric");
  Check(in_range, name, "coefficients fit 9 signed bits");
  Check(sums, name, "each phase's four taps add up to 256");

  uint32_t words[11];
  kms::KernelWords(filter, words);
  bool packed = true;
  for (int w = 0; w < 5; w++) {
    for (int k = 0; k < 3; k++) {
      int v = (int)((words[w] >> (9 * k)) & 0x1FF);
      if (v & 0x100) {
        v -= 0x200;
      }
      packed = packed && v == c[3 * w + k];
    }
  }
  packed = packed && (words[5] & 0x1FF) == ((uint32_t)c[15] & 0x1FF) &&
           ((words[5] >> 9) & 0x1FF) == ((uint32_t)c[15] & 0x1FF) &&
           (words[5] >> 18) == 0;
  for (int w = 6; w < 11; w++) {
    packed = packed && words[w] == words[10 - w];
  }
  Check(packed, name, "packed 3 per word, words 6-10 mirroring 4-0");
}

static void TestKernels(void) {
  TestKernel(kms::Filter::Smooth, "kernel smooth");
  TestKernel(kms::Filter::Sharp, "kernel sharp");

  int c[32];
  kms::KernelCoefficients(kms::Filter::Smooth, c);
  // Mitchell-Netravali at 1/16 pixel: (7/6 x^3 - 2 x^2 + 8/9) * 256.
  double x = 1.0 / 16;
  double k = ((7.0 * x * x * x - 12.0 * x * x + 16.0 / 3.0) / 6.0) * 256.0;
  char what[96];
  snprintf(what, sizeof what, "centre tap %d, Mitchell-Netravali %.1f", c[15], k);
  Check(abs(c[15] - (int)lround(k)) <= 3, "kernel smooth", what);
  bool negative_lobes = c[4] < 0 && c[5] < 0;
  Check(negative_lobes, "kernel smooth", "negative lobes 1 to 2 pixels out");

  kms::KernelCoefficients(kms::Filter::Sharp, c);
  bool box = true;
  for (int p = 0; p < 8; p++) {
    int big = 0, one = 0, zero = 0;
    for (int t = 0; t < 4; t++) {
      int v = c[p + 8 * t];
      big += v == 255;
      one += v == 1;
      zero += v == 0;
    }
    box = box && big == 1 && one == 1 && zero == 2;
  }
  Check(box, "kernel sharp", "one tap of 255 (and its neighbour 1) per phase");
}

int main(void) {
  TestKernels();
  RunModeTests();
  if (g_failed) {
    printf("\n%d test(s) failed.\n", g_failed);
    return 1;
  }
  printf("\nAll tests passed.\n");
  return 0;
}
