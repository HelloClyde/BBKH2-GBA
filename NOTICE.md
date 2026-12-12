# Source and license notices

This H2 port derives from HelloClyde/BBKH1-GBA at
3d2b6d4d047e33fb68a72b61d3da13ec8444e427. The H1 and H2 platform, frontend, runtime, build scripts, homebrew tests and original
icon are released under GNU GPL version 3 or (at your option) any later version.
See LICENSE. Copyright (C) 2026 HelloClyde and contributors.

`src/libc/freestanding.c` and the initial freestanding declarations were adapted
from this author's HelloClyde/BBK9588-gba, commit
`57c2792ec374b394df24c0ee898bb8624cf95a85`. The H1 adaptation is distributed under
the H1 project's GPL-3.0-or-later terms. It replaces 9588 firmware dependencies
with H1 calls, now adapted to the H2 API. This does not change the license of the separate 9588 repository.

Third-party components retain their upstream terms and copyright notices:

- `third_party/gpsp`: libretro/gpSP at
  `69e86ebe89f14c3f5f75b809c12c0a953b3d6ce4`, GPL-2.0-or-later as stated in
  the compiled source headers. Includes libretro-common components under their
  individual notices. The open GBA BIOS is by Normmatt and the VBA/VBA-M teams;
  its source headers also allow GPL-2.0-or-later. BIOS source is included in the
  pinned checkout and full release source bundle.
- `third_party/gnuboy`: rofl0r/gnuboy at
  `c367bb4ba96fb07cd62f72f5ecb43aeff7012564`, GPL-2.0-or-later as stated in
  `main.c`'s copyright text. Retain its COPYING and CREDITS.
- `vendor/h2-sdk`: HelloClyde/BBKH2-bda-sdk at
  `e4ef27262d7ec4446b685845aca09a37553701cb`, Apache License 2.0. See the
  SDK LICENSE and NOTICE. The original H1 version used the Apache-licensed
  MrDefinition1999/bbk-h1-bda-sdk.
- The combined application is distributed under GPL-3.0-or-later, selecting
  GPLv3 under the upstream cores' later-version option. The SDK remains
  Apache-2.0. Compatibility reference:
  https://www.apache.org/licenses/GPL-compatibility.html .
- The H2 firmware supplies the GBK bitmap font at runtime. Device fonts are
  not bundled. The launcher label is an original fixed bitmap in tools/icon_h2.py.
- GNU MIPS toolchain binaries are build dependencies, not bundled with the
  application. Their GPL and runtime-library exception terms remain upstream;
  GCC 15.2.0 sources: https://ftp.gnu.org/gnu/gcc/gcc-15.2.0/ .

H1 modifications to gpSP and gnuboy are reproduced in build copies by
`tools/prepare_gpsp.py` and `tools/prepare_gnuboy.py`, retaining upstream headers.
The gpSP and gnuboy checkouts stay at their pinned upstream versions.
The included H2 SDK adds a native file selection API, direct touch and button
polling for fullscreen applications, and LCD memory limits.

`assets/gba-icon.png` was generated for this project using imagegen. The original
handheld composition follows the glossy visual style of H1 applications; no
existing application's icon pixels were reused. See `assets/README.md`.

No firmware, device dumps, commercial ROMs or Nintendo BIOS are supplied.
H2 verification screenshots show the application with original test programs.
