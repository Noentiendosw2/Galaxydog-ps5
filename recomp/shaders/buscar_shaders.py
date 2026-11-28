#!/usr/bin/env python3
"""¿Dónde guarda el juego los shaders que crea al ejecutarse? Los busca en todas las entradas de la romfs de la copia.

    python -I shaders/buscar_shaders.py --nup <copia.nup> --vaciados <carpeta> [--contenido patch,base] [--salida informe.txt]

Port PS5 (2026-11-27). El runtime guarda cada shader que no conoce («unknown shader … saved to shaders/», nvn_cmd.cpp)
como h<empreinte>_<i>.ctl (la sección de control NVN, 0x2000 bytes) y h<empreinte>_<i>.bin (el código). En Star Fox
2.0.0, 131 de esos shaders no estaban en los paquetes que lee romfs_shaders.py, y el lanzador oficial los relevaba
abriendo el juego en el PC. Esta herramienta los encontró sin abrir el juego: todos en una sola entrada de data.zip
(cabecera «VIPR»), que romfs_shaders.py ahora lee (vipr_programmes).

Cómo busca, para que sirva en otro juego (Metroid…):
  - no busca el comienzo del código: los primeros bytes pueden diferir o ser relleno (instrucciones NOP repetidas dan
    coincidencias falsas por todas partes, lo que pasó primero aquí);
  - toma de cada shader dos huellas: el identificador de 16 bytes de su sección de control (ctl[0x20:0x30]) y 24 bytes
    distintivos de su código (sin NOPs, con al menos 14 valores distintos);
  - lee COMPLETA cada entrada de la romfs (contenidos «patch» y «base»), descomprimida, y busca las huellas;
  - informa, por entrada, cuántos shaders tiene, su tamaño y sus primeros bytes (la cabecera dice el formato).
Lee unos 20 GB descomprimidos: 20 a 40 minutos. Si nada aparece, buscar también en los módulos (work/*.bin) y probar
formatos comprimidos (zlib, zstd, lz4) dentro de las entradas.
"""
import argparse
import collections
import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(AQUI, "..", "..", "tools"))
import romfs_shaders  # noqa: E402

NOP = bytes.fromhex("18790000000000000000000000c00f00")   # NOP de la GPU de la Switch 2 (relleno entre programas)


def huellas(carpeta):
    """{empreinte: (id de la sección de control, trozo distintivo del código)} de los vaciados h<e>_<i>.ctl/.bin"""
    r = {}
    for f in sorted(os.listdir(carpeta)):
        if not (f.startswith("h") and f.endswith(".ctl")) or f.endswith("_r.ctl"):
            continue
        base = f[:-4]
        h = base[1:].split("_")[0]
        if h in r or not os.path.exists(os.path.join(carpeta, base + ".bin")):
            continue
        ctl = open(os.path.join(carpeta, f), "rb").read()
        code = open(os.path.join(carpeta, base + ".bin"), "rb").read()
        trozo = None
        for off in range(64, len(code) - 24, 16):
            k = code[off:off + 24]
            if NOP[:8] not in k and len(set(k)) >= 14:
                trozo = k
                break
        r[h] = (ctl[0x20:0x30], trozo)
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nup", required=True)
    ap.add_argument("--vaciados", required=True, help="carpeta con los h<empreinte>_<i>.ctl/.bin que guardó el runtime")
    ap.add_argument("--contenido", default="patch,base")
    ap.add_argument("--salida")
    a = ap.parse_args()
    hs = huellas(a.vaciados)
    print(f"{len(hs)} shaders vaciados en ejecución")
    lineas = []
    for contenido in a.contenido.split(","):
        try:
            dz = romfs_shaders.DataZip(a.nup, contenido)
        except Exception as e:  # noqa: BLE001
            print(f"{contenido}: sin data.zip ({e})")
            continue
        t0, por_entrada, hallados = time.time(), collections.defaultdict(set), set()
        for i, ent in enumerate(dz.entries):
            try:
                b = dz.read(ent)
            except Exception:  # noqa: BLE001
                continue
            for h, (ident, trozo) in hs.items():
                if (ident and ident in b) or (trozo and trozo in b):
                    por_entrada[ent[0]].add(h)
                    hallados.add(h)
            if i % 5000 == 0:
                print(f"  {contenido}: {i}/{len(dz.entries)} entradas, {time.time() - t0:.0f} s", flush=True)
        print(f"{contenido}: {len(hallados)} de {len(hs)} hallados, en {len(por_entrada)} entradas ({time.time() - t0:.0f} s)")
        for nombre, s in sorted(por_entrada.items(), key=lambda x: -len(x[1])):
            ent = next(e for e in dz.entries if e[0] == nombre)
            cab = dz.read(ent, limit=16)[:16]
            l = f"  {contenido} {nombre}: {len(s)} shaders, {ent[3]} bytes, cabecera {cab[:4]!r} {cab.hex()}"
            print(l)
            lineas.append(l)
    if a.salida:
        open(a.salida, "w", encoding="utf-8").write("\n".join(lineas) + "\n")


if __name__ == "__main__":
    main()
