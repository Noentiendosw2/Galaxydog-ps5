# StarFox Remake PS5 — the `ps5/` folder

The full instructions (install, custom icon, background and music, in-game menu, troubleshooting) are on the
repository's front page: **[README.md](../README.md)** (Español: [README_ES.md](../README_ES.md)).

| Folder | What is there |
|---|---|
| `builder/` | the builders: `windows/` (Galaxydog PS5 Builder: `galaxydog.py`, `ventana.py`, `lanzador.c`, `empaquetar.py`), `construir.sh` (Linux), `hacer_kit.py` (the kit, with no game), `enlazar.sh`, `arte.py`, `parches/` (RADV) |
| `titulo/` | `param.json` (SFRC00002, 1024 MiB flexible memory), `starfox_env.txt`, default `recomp.ini` |
| `arte/` | the generic icon, background and music, and the programs that make them |
| `personalizar/` | (Linux) your icon, background and music; on Windows it is the `personalizar` folder next to the `.exe` |

The port's history and the guide to porting other games: [docs/ps5/](../docs/ps5/).
