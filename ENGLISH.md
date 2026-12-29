# POSTAL (1997) for PSP Street

[Download v1.0.0](https://github.com/bbagdan430-stack/POSTAL-PSP/releases/download/v1.0.0/POSTAL-PSP-v1.0.0.zip) · [Gameplay videos](README.md#геймплей) · [Source and build notes](DEVELOPMENT.md)

An unofficial single-player port of [Running With Scissors' original engine](https://github.com/RWS-Studios/POSTAL-SourceCode) targeting the homebrew-enabled PSP Street E1000. This is an experimental release with a 30 FPS gameplay cap. Use your own [original Steam installation](https://store.steampowered.com/app/232770/POSTAL/). Game data is not included.

## Installation

Extract the release ZIP. Install Python 3.11 or later. From the directory containing EBOOT.PBP run the following in PowerShell, adjusting the first path to the directory containing POSTAL.INI, res and title.

~~~powershell
python .\psp\stage.py "C:\Program Files (x86)\Steam\steamapps\common\POSTAL1" ".\out\PSP\GAME\POSTAL"
~~~

Copy the PSP/GAME/POSTAL folder from out to the memory stick. Disconnect USB and launch POSTAL (1997) under Game → Memory Stick. PPSSPP can open the staged EBOOT.PBP. For an existing installation, back up POSTAL.INI and savegame, then replace only EBOOT.PBP.

Move with the analog stick. Fire with the four face buttons, combining adjacent buttons for diagonals. Hold R to use the selected aim mode. Choose Off, Assist or Auto in Options → Controls → Aim mode. L crouches. D-pad left/right cycles weapons, up executes and down walks. Start pauses and Select advances after meeting the objective. Cross confirms and Circle goes back in menus.

## Status

The project began with the owner's Steam copy and real PSP tests. Most of the PSP port was written through iterative prompting with OpenAI Codex. The original game engine is by Running With Scissors. An early build could power off the PSP when entering submenus. After alignment fixes the owner completed Home and Tokyo on an early test build. All 22 maps were opened in PPSSPP during development. Version 1.0.0 adds frame pacing. The included clips show v1.0.0 in PPSSPP with sound off.

Crowds can still cause frame drops. Saves resume at the beginning of a level. Some text is small and some ambient samples may be missing. Multiplayer is disabled. A full hardware playthrough is still needed. Please include firmware, hardware, build, map and reproduction steps in [bug reports](https://github.com/bbagdan430-stack/POSTAL-PSP/issues). Code is licensed under [GPL v2](LICENSE).
