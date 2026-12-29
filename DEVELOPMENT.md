# Building and improving POSTAL PSP

Based on [POSTAL-SourceCode at adb5a30](https://github.com/RWS-Studios/POSTAL-SourceCode/tree/adb5a30c10dcdfe7758883938f706cb9b53cf496). This PSP source snapshot excludes desktop SDK binaries, local game data and developer profiles. The original copyright notices and [GPL v2](LICENSE) are retained.

## Build on Windows

Use [PSPDEV](https://github.com/pspdev/pspdev) with PSPSDK, the PSP SDL2 port and Python 3.11+. The tested toolchain used GCC 15.2.0 and SDL2 2.32.10. The source tree uses mixed-case include paths. Use a case-insensitive filesystem. Run from the repository root.

~~~powershell
$env:PSPDEV = "C:/psp-build/pspdev"
python psp/build.py -j 6 --rebuild
python psp/verify.py
~~~

The compiler produces build/postal.elf and EBOOT.PBP in the repository root. The release/ directory contains the public binary for comparison. Follow the [installation instructions](ENGLISH.md) to stage a separate copy. Never commit game resources, saves, local credentials or personal paths.

## Where to start

- `psp/platform.cpp` handles the PSP display, button translation and frame pacing. The swap interval counts display refreshes already spent rendering.
- `dude.cpp` handles aiming. Check both R and the face buttons when changing target selection.
- `scene.cpp` and `psp/crowd.inc` cache matching musician poses within one camera snap, including depth for instruments. Test clipping at screen edges and different lighting.
- `realm.cpp` caches terrain projection results. Preserve collision boundaries and compare the same route before and after edits.
- `RSPiX/Src/GREEN/3D` and `RSPiX/Src/GREEN/BLiT` contain the software renderer. Check alignment on hardware, especially in menus.
- `psp/stage.py` and `psp/verify.py` prepare a personal copy and check level references. The PPSSPP scripts are developer tools. Use a separate save profile, a local-only debugger, matching ELF symbols and Python websocket-client. Disable the debugger when finished.

## Useful contributions

Measure busy sections of Parade on real hardware, check save/load across campaign branches, test sleep and resume, and improve HUD legibility. Include frame times, a short reproduction path and the device model. Avoid reducing population or changing mission goals to improve benchmarks.
