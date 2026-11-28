# Porting a recompiled Switch / Switch 2 game to the PS5 — what we learned

Everything this port taught us, written as a base for the next one (another SpaceAnimalsRecomp-style static
recompilation, a Longshot-style one, or a new game such as the next Metroid). The day-by-day story, with every console
test, is in Spanish in [HISTORIA.md](HISTORIA.md); the code map is in [GUIA_PORTEAR.md](GUIA_PORTEAR.md).

Console used throughout: base PS5 (Slim), firmware 13.00, `kstuff` + `ShadowMountPlus` + `elfldr` + `ftpsrv`, and
`klogsrv` to read the kernel log from the PC (it is how every crash below was found).

---

## 1. The plan that worked

| Phase | Goal | Done when |
|---|---|---|
| 0 | Toolchain at pinned revisions (PS5_Vulkan, PS5_Mesa, PS5_PayloadSDK, clang 18) | a sample builds |
| 1 | "Hello world" title: RADV linked in, Vulkan device, swapchain, pad, audio | it runs and exits cleanly on the console |
| 2 | Move the guest address space where the PS5 lets you reserve it; test **on PC** first | the PC build still plays |
| 3 | Runtime compiled for the PS5, one subsystem at a time (platform header, SDL-like layer, memory, stacks, fibers) | it links with no unresolved symbol |
| 4 | The game's code compiled for the PS5 | every object builds |
| 5 | Link, sign, lay out the title folder | the console starts it |
| 6 | Console tests, one change at a time, klog every run | the game is playable end to end |
| 7 | Performance: **measure first**, then fix what the measurement shows | — |
| 8 | Builder for players (no game files in it), docs | a stranger's PC builds a working folder from only their copy |

**One change per console test.** Each test had a written "what to look at" sheet and a klog capture. When two things
change at once you cannot tell which one fixed or broke it.

**Compare byte for byte whenever you can.** Every step of the builder was checked against a known-good result:
translated C++ (908/908 files identical between Linux and Windows), objects (machine code), shaders (2,380 `.spv` and
`.meta` identical to the official launcher's), the final folder (4,776 files). When something differs, find out
exactly what and why before moving on (see §6).

---

## 2. Console rules learned the hard way

1. **Flexible memory.** The executable's segments are loaded into the title's *flexible memory*
   (`param.json` → `kernel.flexibleMemorySize`, default 448 MiB, max 1024). If they don't fit with margin you get
   `EXECFAIL 12` and **the console may power off**. A translated game is ~3× its ARM binary (241 MB → 773 MB here).
   Set 1024 MiB and make the builder refuse a title with less than ~128 MiB left. `-Os` only saved 3 %.
2. **A changed `param.json` may not be re-read** for a title the console already knows: use a new title ID.
3. **Stacks.** A new thread touches its stack before your code runs: commit the top of every stack when you create it.
   Stacks the system places can land on its own libraries: use your own stack arena (here 160–224 GiB).
4. **Never make memory reachable before zeroing it.** Mapping first and zeroing after lost data written by another
   thread in between (a crash that looked like a game bug). Zero in a separate window, then map.
5. **The console's `libc.prx` memcpy/memmove/strcmp misbehaved** with the game: use your own (`RECOMP_NO_HOST_LIBC=1`).
6. **`ucontext` fibers corrupt memory**: use assembly fibers (from PS5_Grapnel).
7. **Syscalls cost ~1 µs.** Reading the clock was 935 ns: use the TSC, calibrated against `CLOCK_MONOTONIC`.
8. **RADV on the base PS5:** `RADV_DEBUG=nongg`; never use mesh shaders (they hang the GPU); apply Grapnel's 7
   stability patches. Display refresh is 59.94 Hz.
9. **The PS and Create buttons belong to the system.** We open the in-game menu with touch pad + OPTIONS.
10. **ShadowMountPlus:** right after copying new files, "An error has occurred" (0x80940033) is fixed by restarting the
    console. The console also caches a title's icon, background and music until a restart.
11. **Two shader caches.** To see the first-start shader preparation again you must delete both the driver's cache and
    the pipeline cache the title writes into its own folder.
12. **Title art formats:** `icon0.png` 512×512; `pic0.dds`/`pic1.dds` 3840×2160 **BC7** DDS (bc7enc_rdo, header fixed
    like texconv's); `snd0.at9` **ATRAC9 48 kHz** with an `smpl` loop chunk, ≤ 2 MiB; `loudnessSnd0` in `param.json`.
    ATRAC3plus (`.at3`) and 44.1 kHz are rejected. There is no free ATRAC9 encoder.

## 3. Compiler lessons

- **clang 18 miscompiles a few gigantic generated functions** (thousands of basic blocks): crashes at -O2/-O1, and at
  -O2 a silent wrong result found only on the console. clang 19 was no better. The fix that keeps speed:
  `__attribute__((optnone))` on just those functions (the rest of their file stays -O2).
- **Different builds of the "same" clang are not identical.** LLVM 18.1.3 official for Windows and Ubuntu's 18.1.3 gave
  identical machine code in 899 of 908 files; the other 9 differ in register allocation inside giant functions. Both
  are valid, but a folder built with the other compiler must be tested on the console again.
- Keep the compile flags identical to the PC build's (`-march=znver2` fits the PS5's Zen 2).
- Weak undefined symbols: link once, list them, link again with `--defsym=<sym>=0`. Then fail the build if any strong
  import is exported by no console module (a missing import crashes at load).

## 4. Shaders: where they come from, and the ones that hide

SpaceAnimalsRecomp translates the game's shaders **on the PC** (Python: NVN → GLSL, then glslang → SPIR-V). The PS5 only
compiles the SPIR-V for its GPU on first start (~110 s for 2,380). Longshot instead links a shader recompiler (suyu's)
into the executable and translates on the console, so it never misses a shader — but that recompiler targets the
Switch 1 GPU, and porting a Python translator to C++ is a large job.

**The hidden shaders.** The romfs shader packages gave 2,308 shaders; 131 more are created by the game at start
(72 translatable compute shaders + 59 for DLSS). The official launcher captured them by **running the game on the PC**
for a few seconds. To make the builder need only the player's copy, we searched for them:

1. They are **not** in the executable modules as-is, nor zlib/zstd-compressed. (A first search "found" all of them in
   the SDK module: false positives from matching runs of GPU NOP padding. Always use distinctive probes.)
2. A full scan of every romfs entry found **all 131 in one 18.7 MB entry of `data.zip`** whose header is `VIPR`:
   165 programs (131 distinct), each an NVN control section (magic `0x98761234`) followed by its code, with
   `ctl[0x30]` = code offset from the control section (0xE0 or 0xF8) and `ctl[0x38]` = code size.
3. Extracted that way and translated, they gave **byte-identical** `.spv` and `.meta` to the official launcher's.

`recomp/shaders/buscar_shaders.py` is that search, made reusable: give it your copy and the folder of shaders the
runtime dumped at run time ("unknown shader"), and it reports which romfs entries contain them and their headers.
**For the next game:** run the PC build once with shader dumping on, then run this tool; whatever container format it
points to is what the extractor must learn.

## 5. Performance: measure before you optimize

- Add a cheap per-second measurement (here `[mesure]`, TSC-based, off by default) that says who waits for whom: frames,
  worst interval, GPU busy, time the game waits on its syncs, and the cost of each stage of the command translation.
- What it showed here: nobody is saturated; **the game and the translation of its graphics commands run one after the
  other each frame** (the PC version dips at the same spot). Resolution barely matters (1080p, 1440p and 4K within a
  few fps). The CPU cost per draw was the lever: 3.1 → 2.26 µs per draw.
- What helped: a texture-binding cache valid across frames (−15 %), skipping redundant `vkCmdBind*` (−10 %),
  versioned binding state instead of comparing ~5 KB per draw (−6 %), lookup tables instead of scans. What did not:
  partial command submission, a different RADV sync mode, batched descriptor allocation.
- Every optimization has a switch (`SFX_PS5_*=1` turns it off) so a visual bug can be pinned in one test.
- Next big lever (not done): translate graphics commands on another thread, in parallel with the game.

## 6. The builder for players

The model is Longshot's: **a kit** with everything that is not made from the game, compiled once (runtime objects,
RADV, SDK, link recipe with `{kit}` placeholders, LLVM, signing tool, glslang), **a portable Python**, and a pipeline
that does only what needs the player's copy. On Windows it is a zip with an `.exe` launcher and a window; no installer.

- Build the kit and the zip **on Linux**, cross-compiling the Windows tools with mingw; check they produce the same
  bytes as the Linux tools (`ps5-native-tool` signing, `bc7enc`, clang machine code).
- Pin every download with a SHA-256.
- Paths with spaces: pass arguments as lists, and give `ld.lld` response files with `--rsp-quoting=posix`.
- Skip finished steps on a re-run; show the last lines of a failed step's log and where the whole log is.
- **The legal line:** the repository and the zip carry no game data at all. The output folder (translated code,
  shaders, program images) is made from the player's copy and stays theirs.
- **Final proof:** build on a clean machine that never had any of the project's files, from only the zip and the copy.

## 7. Checklist for the next port

- [ ] Hello-world title with RADV on the console, klog working.
- [ ] Guest address space moved and tested on PC.
- [ ] Runtime compiles for the PS5; SDL-like layer instead of rewriting subsystems.
- [ ] Memory: direct memory, lazy commit, zero before mapping, own stack arena, committed stack tops, asm fibers.
- [ ] Flexible memory sized and checked by the builder.
- [ ] Giant functions: find them early (compiler crashes or console-only faults), `optnone` only them.
- [ ] Shaders: romfs packages **and** the ones created at run time (dump on PC, then `buscar_shaders.py`).
- [ ] Per-second measurement before any optimization; one switch per optimization.
- [ ] Builder: kit with no game data, byte-for-byte checks, clean-machine test.
