#!/usr/bin/env python3
"""Arte y música del título PS5 (sce_sys): icon0.png, pic0.dds, pic1.dds, snd0.at9 y param.json.

Orden de preferencia (lo llama construir.sh):
  ícono  : <personalizar>/icono.(png|jpg|jpeg|webp) → el ícono oficial de TU copia (si sus metadatos lo traen)
           → el genérico de ps5/arte
  fondo  : <personalizar>/fondo.(png|jpg|jpeg|webp) → el genérico de ps5/arte
  música : <personalizar>/musica.at9 (ATRAC9, 48 kHz) → la genérica de ps5/arte/snd0.at9

La consola pide el fondo en DDS BC7 de 3840x2160 (lo codifica bc7enc_rdo, de PS5_Vulkan) y la música en ATRAC9 con
marca de bucle (se agrega si falta). El volumen de la música se mide y se escribe en param.json (loudnessSnd0) para que
la consola la nivele con la de los demás juegos.
"""
import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile

from PIL import Image, ImageOps

EXT = (".png", ".jpg", ".jpeg", ".webp")
GUID_ATRAC9 = "d242e147ba368d4d88fc61654f8c836c"


def buscar(carpeta, nombre, exts):
    if not carpeta or not os.path.isdir(carpeta):
        return None
    for e in exts:
        for n in (nombre + e, nombre.upper() + e, nombre.capitalize() + e):
            p = os.path.join(carpeta, n)
            if os.path.isfile(p):
                return p
    return None


def icono_de_la_copia(copia):
    """El JPEG del ícono en los metadatos de la copia (bloque 3), como lo lee el lanzador oficial; None si no está."""
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, os.path.join(raiz, "tools"))
    try:
        import nup  # noqa: E402
        n = nup.Nup(copia)
    except Exception as e:  # noqa: BLE001
        print(f"  (no se pudo leer la copia para el ícono: {e})")
        return None
    for i in range(len(n.contents)):
        try:
            m = n.meta(i)
        except Exception:  # noqa: BLE001
            continue
        off = 0
        while off + 8 <= len(m):
            genre, taille = struct.unpack_from("<II", m, off)
            if genre == 3 and m[off + 8:off + 10] == b"\xff\xd8":
                return m[off + 8:off + 8 + taille]
            off += 8 + taille
            if taille == 0:
                break
    return None


def cubrir(img, w, h):
    """Escala y recorta al centro para llenar w×h sin deformar."""
    return ImageOps.fit(img.convert("RGB"), (w, h), Image.LANCZOS, centering=(0.5, 0.5))


def dds_bc7(png, dds, bc7):
    subprocess.run([bc7, "-q", "-g", os.path.basename(png), os.path.basename(dds)], cwd=os.path.dirname(png), check=True,
                   stdout=subprocess.DEVNULL)
    d = bytearray(open(dds, "rb").read())
    assert d[:4] == b"DDS " and d[84:88] == b"DX10", "bc7enc no escribió un DDS DX10"
    h, w = struct.unpack_from("<II", d, 12)
    fmt, dim, _, arr, _ = struct.unpack_from("<IIIII", d, 128)
    assert (w, h) == (3840, 2160) and (fmt, dim, arr) == (98, 3, 1) and len(d) == 148 + (w // 4) * (h // 4) * 16
    struct.pack_into("<I", d, 8, struct.unpack_from("<I", d, 8)[0] | 0x20000)   # DDSD_MIPMAPCOUNT
    struct.pack_into("<I", d, 24, 1)
    struct.pack_into("<I", d, 28, 1)
    struct.pack_into("<I", d, 144, 1)   # alfa recta (lo que la consola acepta, como texconv)
    open(dds, "wb").write(d)


def at9_con_bucle(src, dst):
    """Comprueba que sea ATRAC9 48 kHz (≤ 2 MiB) y agrega el bucle de todo el tema si falta. Rinde la duración (s)."""
    d = open(src, "rb").read()
    if d[:4] != b"RIFF" or d[8:12] != b"WAVE":
        raise ValueError("no es un archivo RIFF/WAVE (.at9)")
    bloques, i = [], 12
    while i + 8 <= len(d):
        cid, n = d[i:i + 4], struct.unpack_from("<I", d, i + 4)[0]
        bloques.append((cid, d[i + 8:i + 8 + n]))
        i += 8 + n + (n & 1)
    b = dict(bloques)
    fmt = b.get(b"fmt ", b"")
    if len(fmt) < 40 or fmt[24:40].hex() != GUID_ATRAC9:
        raise ValueError("no es ATRAC9 (la PS5 solo acepta ATRAC9; ATRAC3/AT3plus no sirven)")
    if struct.unpack_from("<I", fmt, 4)[0] != 48000:
        raise ValueError("debe ser de 48000 Hz")
    muestras, retardo, _ = struct.unpack_from("<III", b[b"fact"])
    if b"smpl" not in b:
        smpl = struct.pack("<IIIIIIIII", 0, 0, 20833, 60, 0, 0, 0, 1, 24) + \
            struct.pack("<IIIIII", 0, 0, retardo, retardo + muestras - 1, 0, 0)
        nuevos = []
        for cid, cuerpo in bloques:
            if cid == b"data":
                nuevos.append((b"smpl", smpl))
            nuevos.append((cid, cuerpo))
        bloques = nuevos
    cuerpo = b"WAVE" + b"".join(c + struct.pack("<I", len(x)) + x + (b"\0" if len(x) & 1 else b"") for c, x in bloques)
    out = b"RIFF" + struct.pack("<I", len(cuerpo)) + cuerpo
    if len(out) > 2097152:
        raise ValueError("pesa más de 2 MiB (la consola lo rechaza): acórtalo a ~85 s o menos")
    open(dst, "wb").write(out)
    return muestras / 48000


def volumen(at9):
    """LUFS integrados (ffmpeg decodifica ATRAC9); None si no se puede medir."""
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", at9, "-af", "ebur128", "-f", "null", "-"],
                           capture_output=True, text=True)
        lineas = r.stderr.splitlines()
        for k, l in enumerate(lineas):
            if "Integrated loudness" in l:
                for l2 in lineas[k:k + 4]:
                    if " I:" in l2:
                        return float(l2.split("I:")[1].split()[0])
    except Exception:  # noqa: BLE001
        pass
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--copia", required=True)
    ap.add_argument("--personalizar")
    ap.add_argument("--generico", required=True)
    ap.add_argument("--bc7", required=True)
    ap.add_argument("--param", required=True)
    ap.add_argument("--sce-sys", required=True)
    a = ap.parse_args()
    os.makedirs(a.sce_sys, exist_ok=True)
    tmp = tempfile.mkdtemp()
    try:
        # ícono
        p = buscar(a.personalizar, "icono", EXT)
        if p:
            cubrir(Image.open(p), 512, 512).save(os.path.join(a.sce_sys, "icon0.png"))
            print(f"ícono: el tuyo ({os.path.basename(p)})")
        else:
            jpg = icono_de_la_copia(a.copia)
            if jpg:
                ruta = os.path.join(tmp, "icono.jpg")
                open(ruta, "wb").write(jpg)
                cubrir(Image.open(ruta), 512, 512).save(os.path.join(a.sce_sys, "icon0.png"))
                print("ícono: el oficial de tu copia")
            else:
                shutil.copy(os.path.join(a.generico, "icono_512.png"), os.path.join(a.sce_sys, "icon0.png"))
                print("ícono: genérico (tu copia no trae ícono; puedes poner el tuyo en la carpeta de personalización)")
        # fondo
        p = buscar(a.personalizar, "fondo", EXT)
        png = os.path.join(tmp, "fondo.png")
        if p:
            cubrir(Image.open(p), 3840, 2160).save(png)
            print(f"fondo: el tuyo ({os.path.basename(p)})")
        else:
            cubrir(Image.open(os.path.join(a.generico, "fondo_3840x2160.png")), 3840, 2160).save(png)
            print("fondo: genérico")
        dds = os.path.join(tmp, "fondo.dds")
        dds_bc7(png, dds, a.bc7)
        shutil.copy(dds, os.path.join(a.sce_sys, "pic0.dds"))
        shutil.copy(dds, os.path.join(a.sce_sys, "pic1.dds"))
        # música
        param = json.load(open(a.param, encoding="utf-8"))
        p = buscar(a.personalizar, "musica", (".at9",)) or buscar(a.personalizar, "snd0", (".at9",))
        dst = os.path.join(a.sce_sys, "snd0.at9")
        origen = "la tuya"
        if p:
            try:
                dur = at9_con_bucle(p, dst)
            except ValueError as e:
                print(f"música: la tuya no sirve ({e}); se usa la genérica")
                p = None
        if not p:
            origen = "genérica"
            dur = at9_con_bucle(os.path.join(a.generico, "snd0.at9"), dst)
        otras = [f for f in os.listdir(a.personalizar)] if a.personalizar and os.path.isdir(a.personalizar) else []
        if any(f.lower().startswith("musica.") and not f.lower().endswith(".at9") for f in otras):
            print("  aviso: hay una música que no es .at9: la PS5 exige ATRAC9 (ver ps5/README.md)")
        lufs = volumen(dst)
        if lufs is not None:
            param.setdefault("pubtools", {})["loudnessSnd0"] = f"{lufs:.2f}"
        print(f"música: {origen} ({dur:.0f} s{f', {lufs:.1f} LUFS' if lufs is not None else ''})")
        with open(os.path.join(a.sce_sys, "param.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(param, f, indent=2, ensure_ascii=False)
            f.write("\n")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
