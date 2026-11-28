# StarFox Remake PS5

A port to **jailbroken PS5** of [SpaceAnimalsRecomp](https://github.com/SerenityG4K/SpaceAnimalsRecomp), the static
recompilation of *Star Fox* (Nintendo Switch 2, update 2.0.0). The game runs as a native PS5 application, built on
**your** PC from **your own copy** of the game.

*Español: [README.md](README.md)*

> **This repository contains no game files**: no code, no translated code, no shaders, no images, no music, no keys.
> Everything the builder produces comes from your copy and is **for your own console only**: don't share it, upload
> it or distribute it. Star Fox is © Nintendo. This is a fan project, not affiliated with Nintendo or Sony. Piracy is
> not supported in any way.

## How it runs

- Tested on a **base PS5 (Slim), firmware 13.00**, from start to end of the game.
- **60 fps** almost all the time. In the two busiest stretches of Corneria it dips for a moment to 38–45 fps and
  recovers quickly; the other levels stay practically always at 60.
- Resolution chosen in the in-game menu: 1080p, **1440p (recommended)** or 4K.
- PS5 controller with rumble, full sound, save games.
- The first time it opens, it prepares the graphics (2 to 3 minutes, with a progress bar). After that it opens in
  seconds.

## What you need

**On the PS5:** a jailbreak with these payloads: `kstuff`, `ShadowMountPlus` (latest), `elfldr`, and a way to copy
files to the console (USB, `ftpsrv` or another).

**On the PC:**
- Your copy of Star Fox (Nintendo Switch 2) with update **2.0.0**, as a `.nup` file.
- Windows 10/11 64-bit, about **12 GB free** and, ideally, 16 GB of RAM (less works, more slowly).
- **Galaxydog-PS5-Builder** (the `.zip` on this repository's *Releases* page). That's all: it carries its own Python,
  its compiler and everything for the PS5 ready-made. Nothing to install, not even the PC SpaceAnimalsRecomp.

## Step 1 — Galaxydog-PS5-Builder.exe

1. Unpack the **whole** `.zip` into a folder (for example `C:\Galaxydog`). Don't run it from inside the `.zip`.
2. Start **`Galaxydog-PS5-Builder.exe`**.
3. In **Tu copia (.nup)** choose your copy. In **Crear la carpeta en** choose where to put the result (by default, next
   to your copy).
4. Press **Armar**. The window ticks each step and the bar moves. The first time takes **20 to 90 minutes** depending
   on the PC (about 25 on one with 12 cores and 32 GB): it checks your copy, translates the game's code and its 2380
   shaders, compiles for the PS5, makes the `eboot.bin` and the title folder.
5. When it ends, the folder with **`SFRC00002`** opens, ready to copy.

If something fails, the window says what happened and shows the log (also in `trabajo\logs`). Fix it and press
**Armar** again: steps already done are skipped. Once you have your `SFRC00002` you can delete the `trabajo` folder
(about 7 GB).

Without the window, from a terminal:

```powershell
.\Galaxydog-PS5-Builder.exe --cli --copia "C:\path\Star Fox [0400E88025B1A000].nup"
```

## Step 2 — to the PS5

1. Copy the whole **`SFRC00002`** folder to where ShadowMount finds your games.
2. Copy your game copy (`.nup`) to **`/data/starfox/`** (any name ending in `.nup`).
3. Load the payloads and open *StarFox Remake PS5*. The first time it prepares the graphics: 2 to 3 minutes, with a
   progress bar. After that it opens in seconds.

If the console says "An error has occurred" when opening it right after copying new files, restart it: ShadowMount
didn't mount the folder again.

**The `SFRC00002` folder is for your own console only.** It carries the game's translated code, its images and its
shaders, taken from your copy: it isn't shared, not even with someone who owns their own copy. That's what the
builder is for: everyone builds their own.

## In-game menu

**Touch pad + OPTIONS** opens the menu: resolution, language, rumble, show fps and more. Changes that need a restart
say so before closing the game. Your settings are kept in `/data/starfox/recomp.ini`.

## Customization: your icon, background and music

By default the title uses generic art and music made for this project. If your copy carries the official icon in its
metadata, the builder uses it as the icon. To use your own, put your files in the **`personalizar`** folder next to
`Galaxydog-PS5-Builder.exe` and start the `.exe` again (the rest is already done: it takes a few minutes):

| File | What it is | Format |
|---|---|---|
| `icono.png` (or `.jpg`, `.webp`) | the icon in the PS5 menu | any size; center-cropped to a square, saved at 512×512 |
| `fondo.png` (or `.jpg`, `.webp`) | the background when selecting and opening the game | ideally 16:9 (1920×1080 or 3840×2160); center-cropped, saved at 4K |
| `musica.at9` | the music when the game is selected | **ATRAC9**, 48 kHz, stereo, up to ~85 s and 2 MB |

About the music: the PS5 **only** accepts ATRAC9 (`.at9`). An `.mp3`, `.wav`, `.ogg` or an `.at3` (ATRAC3plus) won't
work, even renamed. Convert your audio with an ATRAC9 encoder (not included: it isn't free) at **48 kHz**. The builder
adds the loop marker itself and measures the loudness so the console levels it with other games. Tip: let the end
blend into the start, so the loop isn't abrupt.

Only use images and music you have the right to use. What you put there stays on your PC and your console: never
upload it to this repository.

## Advanced settings

`starfox_env.txt` (in the title folder, or copied to `/data/starfox/`) takes diagnostic settings, explained inside the
file. Normally none are needed.

## On Linux (or WSL), without the .exe

`ps5/builder/construir.sh` does the same on Linux x86-64 (Ubuntu 24.04): it downloads and builds all the PS5 tools at
pinned versions (1 to 2 hours the first time). `bash ps5/builder/construir.sh --help` explains its options;
`--solo-kit` builds, with no game copy at all, the kit the `.exe` carries (`ps5/builder/windows/empaquetar.py` makes the
`.zip`).

## Technical documentation (in Spanish)

- [docs/ps5/HISTORIA.md](../docs/ps5/HISTORIA.md): every console test, what worked and what didn't, performance.
- [docs/ps5/GUIA_PORTEAR.md](../docs/ps5/GUIA_PORTEAR.md): how the port is built and how to port another game.

## Credits and licenses

- **SpaceAnimalsRecomp** — SerenityG4K and contributors (GPL-3.0): the recompilation, the runtime and almost all the
  work.
- **PS5_Vulkan, PS5_Mesa, PS5_PayloadSDK** — Mihawk-99: RADV on the PS5, the link recipe, the SDK.
- **PS5_Grapnel** and the **Longshot** ports — morpheus302, heydemoura, yeistark and others: memory, stacks, fibers,
  clock and GPU stability solutions on the console, and the RADV patches.
- This port: changes in `recomp/runtime/os/ps5/`, `ps5/` and a few runtime files (marked `__PROSPERO__`).

License: **GPL-3.0**, like SpaceAnimalsRecomp (see `LICENSE`). The generic art and music in `ps5/arte/` are original to
this project (made by `generar_arte.py` and `generar_musica.py`) and are distributed under the same license.
