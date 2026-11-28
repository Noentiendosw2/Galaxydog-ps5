# Galaxydog PS5 — StarFox Remake PS5 (`SFRC00002`)

**Star Fox (Nintendo Switch 2) as a native PlayStation 5 application, built on your PC from your own copy of the game,
with a one-window builder for Windows.**

| | |
|---|---|
| **Game** | Star Fox — Nintendo Switch 2 · program ID **`0400E88025B1A000`** · update **2.0.0** (`.nup`) |
| **PS5 title** | StarFox Remake PS5 · `SFRC00002` |
| **Tested so far on** | **base PS5 (Slim), firmware 13.00**, with kstuff, ShadowMountPlus and elfldr. Other firmwares and the PS5 Pro are not tested yet. |

> 🌐 **Language / Idioma:** **English (`README.md`)** · [Español (`README_ES.md`)](README_ES.md)

> [!IMPORTANT]
> **No game files here.** This repository and its builder contain no code, translated code, shaders, images, music or
> keys from the game. Everything the builder makes comes from **your own copy** and is **for your own console only**:
> never share, upload or distribute the `SFRC00002` folder, not even with someone who owns the game (they can build
> their own). Star Fox is © Nintendo. This is an unofficial fan project, not affiliated with Nintendo or Sony, and
> piracy is not supported in any way.

> [!NOTE]
> **Made with AI, like the project it ports.** The PS5 port, its builder and these documents were written by an AI
> (Anthropic's Claude, through Claude Code), directed and tested on a real console by a human. The PC project it is
> based on, [SpaceAnimalsRecomp](https://github.com/SerenityG4K/SpaceAnimalsRecomp), was made the same way.

---

## Credits & Acknowledgments

* **[SerenityG4K](https://github.com/SerenityG4K) — [SpaceAnimalsRecomp](https://github.com/SerenityG4K/SpaceAnimalsRecomp):**
  the static recompilation of Star Fox, its runtime (NVN on Vulkan), the shader translator. Almost all of the work.
* **[Mihawk-99](https://github.com/mihawk-99):** RADV (Mesa's Vulkan driver) on the PS5, the link recipe and the
  console executable tools ([PS5_Vulkan](https://github.com/mihawk-99/PS5_Vulkan), [PS5_Mesa](https://github.com/mihawk-99/PS5_Mesa),
  [PS5_PayloadSDK](https://github.com/mihawk-99/PS5_PayloadSDK)).
* **[morpheus302](https://github.com/morpheus302) — [PS5_Grapnel](https://github.com/morpheus302/PS5_Grapnel)** and the
  Longshot PS5 ports (**[heydemoura](https://github.com/heydemoura/PS5_Longshot)**, **[yeistark](https://github.com/yeistark/Longshot_ps5)**
  and others): memory, stacks, fibers, clock and GPU stability on the console, the RADV patches, and the builder model
  this one follows.

The full list is under [References](#references).

---

## What to expect

Tested on a **base PS5 (Slim), firmware 13.00**, the whole game from start to end (one 63-minute session with no crash).

| | |
|---|---|
| **Resolution** | 1080p, **1440p (recommended)** or 4K, chosen in the in-game menu. |
| **Controls** | DualSense with rumble. Full sound, saving and loading, every game language. |
| **First start** | The console prepares the graphics once: **2 to 3 minutes**, with a progress bar ("Relax, ..."). After that it opens in seconds. |
| **Consoles** | Base PS5 (Fat and Slim). The Pro is not tested yet. |

**Performance by resolution** (base PS5, on-screen fps counter; the whole game was played once from start to end,
without a single crash):

| Resolution | At 60 fps | Brief dips in high-load areas |
|---|---|---|
| **1080p** | 90–95 % of the game | to 50–55 fps |
| **1440p (2K)** | 80–85 % of the game | to 40–45 fps |
| **2160p (4K)** | 70–75 % of the game | to 30–35 fps |

**High-load areas found** (on the full run; there may be more): **Corneria** (its two busiest stretches, the arches over
the water), **Sector X**, **Titania** and **Venom**. The other levels stay practically always at 60. The dips last a few
seconds and recover by themselves. The limit is the processor (the game and the translation of its graphics commands
run one after the other).

---

## Install and play

The game is not distributed ready to play. The title is built **on your computer, from your own copy**, by
**Galaxydog PS5 Builder**, then copied to the console.

### Download the builder

From this repository's [Releases page](../../releases/latest):

| Your computer | File |
|---|---|
| **Windows 10/11 (x64)** | `Galaxydog-PS5-Builder-<version>-windows-x64.zip` — a portable folder, no installer (~200 MB, ~650 MB unpacked) |
| **Linux (x64)** | no package: build from source with `ps5/builder/construir.sh` ([below](#build-from-source)) |

Each file has a `.sha256` beside it.

### What you need

**Your game copy:** Star Fox (Nintendo Switch 2), program `0400E88025B1A000`, **update 2.0.0**, as a `.nup` file.
Other versions are not supported. The same file is used twice: the builder reads the game from it on your computer,
and the console reads the game's data from it while you play.

**A PlayStation 5 that runs homebrew:** a jailbroken console with the payloads **`kstuff`**, **`ShadowMountPlus`**
(latest version) and **`elfldr`**, and a way to copy files to it (USB, `ftpsrv` or another FTP server). This
repository does not explain how to set that up.

**A computer to build on:**

| | |
|---|---|
| **System** | 64-bit Windows 10 or 11. |
| **Memory** | 16 GB recommended; it works with less, more slowly (it compiles fewer files at once). |
| **Storage** | About 12 GB free where the builder is (7 GB of its work files, which you can delete afterwards). |
| **Time** | Depends a lot on the PC. About **25 minutes on a modern desktop** (Ryzen 5 7500F, 32 GB: 7 files compiled at once). **3 hours or more on a low-power laptop** (Ryzen 5 5500U, 12 GB: 2–3 at once, and its 15 W processor slows down when every core works). Plugged in, on maximum performance, with other programs closed, it goes faster. |
| **Internet** | Only to download the builder. The build itself downloads nothing. |

The builder carries its own compiler (LLVM 18), Python, shader compiler and the ready-built parts of the title:
**there is nothing else to install**, and you don't need the PC version of SpaceAnimalsRecomp.

### Build the title

1. **Unpack the whole zip** into a folder (for example `C:\Galaxydog`). Keep the folder whole: the program needs what
   is beside it.
2. **Start `Galaxydog-PS5-Builder.exe`.** Windows may show *"Windows protected your PC"*: the program is not
   code-signed. Click **More info → Run anyway**.
3. **Tu copia (.nup):** choose your copy.
4. **Crear la carpeta en:** choose where to make the title folder (by default, next to your copy).
5. Press **Armar** (Build). The window ticks its seven steps and shows a progress bar; **Mostrar el registro** shows
   the log.

| Step | What it does |
|---|---|
| 1. This PC | memory, disk, how many files to compile at once |
| 2. Your copy | checks it is Star Fox 2.0.0 and extracts the game's program |
| 3. The game's code | translates the ARM64 code to C++ (~900 files, about 2 minutes) |
| 4. The shaders | takes the game's 2,380 shaders from your copy and translates them to SPIR-V (about 1–2 minutes) |
| 5. Compile for the PS5 | the long step (about 20 minutes on a modern desktop, hours on a low-power laptop) |
| 6. The eboot | links and checks the console executable |
| 7. The title folder | signs it and lays out `SFRC00002` with your icon, background and music |

When it ends, the folder with **`SFRC00002`** opens. If something fails, the window says what happened; fix it and
press **Armar** again: steps already done are skipped.

### Put it on the console

1. Copy the whole **`SFRC00002`** folder to **`/data/homebrew/`**, so that it is **`/data/homebrew/SFRC00002`**, with
   `eboot.bin` directly inside it (ShadowMountPlus mounts it from there).
2. Copy your game copy to **`/data/starfox/`** (any name ending in `.nup`; make the folder if it isn't there).
3. Start **StarFox Remake PS5** from the home screen. The first start prepares the graphics (2 to 3 minutes).

```text
/data/
├── homebrew/
│   └── SFRC00002/                    <-- ★ the folder built by the builder, copied whole
│       ├── eboot.bin                 <-- the game, compiled for the PS5
│       ├── sce_sys/                  <-- icon, background, music, param.json
│       ├── sce_module/libc.prx
│       ├── work/                     <-- the game's program images (from your copy)
│       ├── recomp/build/full/        <-- shaders (shader_cache/), manifest, default settings
│       └── starfox_env.txt           <-- advanced settings template
└── starfox/                          <-- made by you; the title keeps its data here
    ├── Star Fox [0400E88025B1A000].nup   <-- ★ your copy (any name ending in .nup)
    ├── recomp.ini                    <-- your in-game settings (made on first start)
    ├── SpaceAnimalsRecomp/save/      <-- ★ your saves (back them up!)
    ├── radv-shader-cache/            <-- the graphics prepared on first start (safe to delete)
    ├── starfox_env.txt               <-- optional advanced settings (see below)
    └── recomp_run.log                <-- what the title wrote about its last run
```

If the console says **"An error has occurred"** when you open it right after copying new files, restart the console:
ShadowMountPlus didn't mount the folder again.

### Updating

Build again with the new builder and copy the new `SFRC00002` over the old one. Your saves and settings are in
`/data/starfox/` and are kept.

---

## Customization: your icon, background and music

**By default the title uses generic art and music made for this project** (a galaxy with four ships, and a calm space
theme), because the game's own art and music are copyrighted and can't be shipped. If your copy carries the official
icon in its metadata, the builder uses it. To use your own, put your files in the **`personalizar`** folder next to
`Galaxydog-PS5-Builder.exe` and press **Armar** again (only the last step is redone: a few minutes):

| File (in `personalizar\`) | What it is | Format |
|---|---|---|
| `icono.png` (or `.jpg`, `.webp`) | the icon on the PS5 home screen | any size; center-cropped to a square, saved at 512×512 |
| `fondo.png` (or `.jpg`, `.webp`) | the background when the game is selected and while it opens | ideally 16:9 (1920×1080 or 3840×2160); center-cropped, saved at 4K (BC7 DDS) |
| `musica.at9` | the music when the game is selected | **ATRAC9**, 48 kHz, stereo, up to ~85 s and 2 MB |

About the music: the PS5 **only** accepts ATRAC9 (`.at9`). An `.mp3`, `.wav`, `.ogg` or `.at3` (ATRAC3plus) won't
work, even renamed, and 44.1 kHz won't either. Convert your audio with an ATRAC9 encoder at **48 kHz** (not included:
it isn't free). The builder adds the loop marker itself. Tip: let the end blend into the start, so the loop isn't
abrupt.

The console caches the icon, background and music: if you change them, the old ones may show until you restart the
console. Only use images and music you have the right to use, and never upload them here.

---

## In-game menu

**Touch pad + OPTIONS** opens the menu (the PS and Create buttons belong to the system): resolution, language,
rumble, show fps and more. Changes that need a restart say so and close the game; start it again. Settings are kept in
`/data/starfox/recomp.ini`.

## Advanced settings

`starfox_env.txt` (in the title folder, or a copy in `/data/starfox/`, which survives updates) takes diagnostic
settings, explained inside the file: per-second performance measurement (`SFX_PS5_MESURE=1`) and switches that turn
each optimization off. Normally none are needed.

## If something goes wrong

- **The build stops with a message:** read it, fix what it says and press **Armar** again. The whole log is in the
  builder's `trabajo\logs` folder.
- **"your copy did not pass verification":** the file is not Star Fox with update 2.0.0, or not a `.nup`.
- **"not enough disk space" / a compile stops for no clear reason:** free space, close other programs (memory), and
  build again.
- **Windows warns when the builder starts:** it is not code-signed (More info → Run anyway). Some antivirus programs
  also ask about the compiler: it is LLVM's own `clang.exe`.
- **"An error has occurred" (0x80940033) on the console:** restart the console after copying new files.
- **The old icon or music still shows:** the console caches them; restart it.
- **Without the window:** `Galaxydog-PS5-Builder.exe --cli --copia "<your copy>.nup" [--salida "<folder>"]`.

---

## How it works

The game's ARM64 code is translated to C++ by SpaceAnimalsRecomp's recompiler and compiled for the PS5's processor
(Zen 2) with clang 18. The Switch 2 graphics API (NVN) runs on Vulkan, which on the PS5 is RADV, Mesa's AMD driver,
linked inside the executable. A thin PS5 layer (`recomp/runtime/os/ps5/`) gives the runtime what Windows or Linux
gave it: memory, threads, fibers, clock, controller, sound and display. The game's 2,380 shaders are translated to
SPIR-V on the PC and compiled for the GPU by the console on first start.

- **[docs/ps5/LESSONS.md](docs/ps5/LESSONS.md)** — what we learned, for anyone porting another recompiled Switch / Switch 2 game to the PS5 (English).
- **[docs/ps5/HISTORIA.md](docs/ps5/HISTORIA.md)** — the full story: every console test, what worked and what didn't, performance (Spanish).
- **[docs/ps5/GUIA_PORTEAR.md](docs/ps5/GUIA_PORTEAR.md)** — how the port is built and how to port another game (Spanish).

## Build from source

On Linux x86-64 (Ubuntu 24.04; WSL2 works), from a clone of this repository's `ps5` branch:

```bash
sudo bash ps5/builder/construir.sh --instalar-paquetes                      # once
bash ps5/builder/construir.sh --copia "<your copy>.nup"                     # the title folder, in ./salida
bash ps5/builder/construir.sh --solo-kit <dir>                              # no game: the Windows builder's kit
python3 ps5/builder/windows/empaquetar.py --kit <dir>                       # the Windows builder's zip
```

`construir.sh` downloads and builds every PS5 tool at pinned revisions (1 to 2 hours the first time), then does what
the Windows builder does. `bash ps5/builder/construir.sh --help` explains its options.

---

## References

| Project | Used for |
|---|---|
| [SerenityG4K/SpaceAnimalsRecomp](https://github.com/SerenityG4K/SpaceAnimalsRecomp) | the recompiler, runtime and shader translator this port is a fork of (its own README: [README.SpaceAnimalsRecomp.md](README.SpaceAnimalsRecomp.md)) |
| [mihawk-99/PS5_Vulkan](https://github.com/mihawk-99/PS5_Vulkan) | RADV link recipe, `ps5-native-tool` (link and sign), `libc.prx`, the PS5 clang wrapper, `bc7enc_rdo` setup |
| [mihawk-99/PS5_Mesa](https://github.com/mihawk-99/PS5_Mesa) | Mesa / RADV for the PS5 |
| [mihawk-99/PS5_PayloadSDK](https://github.com/mihawk-99/PS5_PayloadSDK), [ps5-payload-dev/sdk](https://github.com/ps5-payload-dev/sdk) | the PS5 SDK (headers, libraries, linker) |
| [morpheus302/PS5_Grapnel](https://github.com/morpheus302/PS5_Grapnel) | 7 RADV stability patches, assembly fibers, lessons on memory and stacks |
| [heydemoura/PS5_Longshot](https://github.com/heydemoura/PS5_Longshot), [yeistark/Longshot_ps5](https://github.com/yeistark/Longshot_ps5) | the portable builder model (kit, bundled Python and LLVM, launcher), the PS5 memory layer |
| [llvm/llvm-project](https://github.com/llvm/llvm-project) 18.1.3 | clang and ld.lld, on Linux and Windows |
| [KhronosGroup/glslang](https://github.com/KhronosGroup/glslang) 16.6.0 | GLSL → SPIR-V |
| [astral-sh/python-build-standalone](https://github.com/astral-sh/python-build-standalone) | the builder's portable Python |
| [richgel999/bc7enc_rdo](https://github.com/richgel999/bc7enc_rdo) | the background image's BC7 encoding |
| [libsdl-org/SDL](https://github.com/libsdl-org/SDL) 3.4 (headers only), [Dear ImGui](https://github.com/ocornut/imgui), [zlib](https://github.com/madler/zlib) | the runtime's controller/sound interface, the in-game menu, compression |

## License

**GPL-3.0**, like SpaceAnimalsRecomp ([LICENSE](LICENSE)). The PS5 port's changes are in `recomp/runtime/os/ps5/`,
`ps5/`, `docs/ps5/` and a few runtime files (marked `__PROSPERO__`). The generic art and music in `ps5/arte/` are
original to this project (made by `generar_arte.py` and `generar_musica.py`) and distributed under the same license.
Third-party parts keep their own licenses (the builder's `kit/` carries them).

Star Fox is a trademark of Nintendo. PlayStation is a trademark of Sony Interactive Entertainment. This project is not
affiliated with or endorsed by either.
