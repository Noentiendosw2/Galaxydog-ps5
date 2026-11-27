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
- Windows 10/11 with **WSL2** (Ubuntu 24.04), or Linux x86-64 (Ubuntu 24.04 recommended).
- 16 GB of RAM and about 60 GB free (40 for the builder, the rest for step 1).
- The [official SpaceAnimalsRecomp](https://github.com/SerenityG4K/SpaceAnimalsRecomp/releases) 1.2.0.

## Step 1 — build the game for PC with the official launcher

Download the official SpaceAnimalsRecomp, open it and build the game from your copy ("RECOMPILE THE GAME"), as its own
README says. It takes 20 to 35 minutes. When it says *Play*, start it once and close it.

This step checks your copy and translates the game's shaders; the builder takes them from that folder.

## Step 2 — the PS5 builder

In Ubuntu (or in the WSL terminal):

```bash
git clone -b ps5 https://github.com/<this-repository>.git starfox-ps5
cd starfox-ps5
sudo bash ps5/builder/construir.sh --instalar-paquetes        # once
bash ps5/builder/construir.sh \
    --copia "/mnt/c/Users/<you>/Downloads/Star Fox [0400E88025B1A000].nup" \
    --oficial "/mnt/c/Users/<you>/Downloads/SpaceAnimalsRecomp-1.2.0"
```

(In WSL, `C:\` is `/mnt/c/`. Clone the repository **inside** Linux, for example in your home folder: building on
`/mnt/c` is several times slower.)

The first run takes 1 to 2 hours: it downloads and prepares the PS5 tools (always at the same versions), translates the
game's code and compiles it for the console. If something fails, fix what the message says and run the same command
again: steps already done are skipped.

At the end you get the folder **`salida/SFRC00002`**.

## Step 3 — to the PS5

1. Copy the whole **`SFRC00002`** folder to where ShadowMount finds your games.
2. Copy your game copy (`.nup`) to **`/data/starfox/`** (any name ending in `.nup`).
3. Load the payloads and open *StarFox Remake PS5*.

If the console says "An error has occurred" when opening it right after copying new files, restart it: ShadowMount
didn't mount the folder again.

## In-game menu

**Touch pad + OPTIONS** opens the menu: resolution, language, rumble, show fps and more. Changes that need a restart
say so before closing the game. Your settings are kept in `/data/starfox/recomp.ini`.

## Customization: your icon, background and music

By default the title uses generic art and music made for this project. If your copy carries the official icon in its
metadata, the builder uses it as the icon. To use your own, put your files in **`ps5/personalizar/`** (or another
folder with `--personalizar`) and run the builder again:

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

## Credits and licenses

- **SpaceAnimalsRecomp** — SerenityG4K and contributors (GPL-3.0): the recompilation, the runtime and almost all the
  work.
- **PS5_Vulkan, PS5_Mesa, PS5_PayloadSDK** — Mihawk-99: RADV on the PS5, the link recipe, the SDK.
- **PS5_Grapnel** and the **Longshot** ports — morpheus302, heydemoura, yeistark and others: memory, stacks, fibers,
  clock and GPU stability solutions on the console, and the RADV patches.
- This port: changes in `recomp/runtime/os/ps5/`, `ps5/` and a few runtime files (marked `__PROSPERO__`).

License: **GPL-3.0**, like SpaceAnimalsRecomp (see `LICENSE`). The generic art and music in `ps5/arte/` are original to
this project (made by `generar_arte.py` and `generar_musica.py`) and are distributed under the same license.
