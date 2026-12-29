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

## How I got POSTAL running on my PSP Street

One day I looked at my PSP Street and wondered if I could play the original 1997 POSTAL on it. I figured I’d copy a build to my memory stick and be running around Home that evening.

I found [Memorix101’s PSP port](https://github.com/Memorix101/postal-psp#known-issues). The author had released an alpha and reported that it played well in PPSSPP but ran slowly and unreliably on real hardware. I wanted to play through the game on my Street, so I decided to give porting it a shot myself.

I started with [Running With Scissors’ source code](https://github.com/RWS-Studios/POSTAL-SourceCode), my Steam copy of POSTAL and a ChatGPT subscription. I spent the next two or three days working on the port. Most of the PSP code came from vibe coding with Codex, which I called “ChatGPT Codex Astra 6.3”. I worked out the controls, decided what to change after each round of testing and tried the builds on my Street.

I still remember getting the menu to load. I pressed Start and the PSP powered off. I turned it back on and tried Options. Same result. Exit, of course, worked perfectly.

We tracked the crash down to misaligned memory reads in the menu renderer. Once that was fixed, I played through Home and Tokyo on my Street, dying a couple of times in Tokyo. Those two maps convinced me to give players three aiming options — Off, Assist and Auto.

Then came the marching band in Parade of Disasters. Dozens of musicians were going through the same motions, and the engine was drawing each one from scratch. It can now reuse pixel and depth data for matching poses within a frame. In quieter scenes I kept seeing the counter swing between 40 and 50 FPS, so I chose a 30 FPS cap for steadier pacing.

## Status

All 22 maps were opened in PPSSPP during development. The two silent clips show v1.0.0 in PPSSPP.

Crowds can still cause frame drops. Saves resume at the beginning of a level. Some text is small and some ambient samples may be missing. Multiplayer is disabled. A full hardware playthrough is still needed. Please include firmware, hardware, build, map and reproduction steps in [bug reports](https://github.com/bbagdan430-stack/POSTAL-PSP/issues). Code is licensed under [GPL v2](LICENSE).
