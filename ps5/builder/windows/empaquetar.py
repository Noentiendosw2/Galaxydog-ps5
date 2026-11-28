#!/usr/bin/env python3
"""El .zip portátil del builder de Windows (se arma en Linux o WSL; no hace falta un PC con Windows).

    bash ps5/builder/construir.sh --solo-kit <kit>             el kit, sin copia del juego
    python3 ps5/builder/windows/empaquetar.py --kit <kit> [--salida dist/builder]

Queda dist/builder/Galaxydog-PS5-Builder-<versión>-windows-x64.zip (+ .sha256):

    Galaxydog-PS5-Builder/
      Galaxydog-PS5-Builder.exe    el inicio (lanzador.c): la ventana (app/ventana.py); --cli: la consola
      LEEME.txt                    los pasos
      personalizar/                tu ícono, tu fondo y tu música (opcional)
      app/                         la ventana (ventana.py, icono.png) y el builder (galaxydog.py)
      python/                      CPython 3.13 (python-build-standalone) con zstandard, lz4, capstone y Pillow
      kit/                         lo del título que no sale del juego (hacer_kit.py), ya compilado
      LICENSE

Lo que se descarga lleva su SHA-256 fijo aquí. El .zip no tiene NADA del juego: el juego sale de la copia de cada uno.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(AQUI)))
PYTHON = ("https://github.com/astral-sh/python-build-standalone/releases/download/20261110/"
          "cpython-3.13.18+20261110-x86_64-pc-windows-msvc-install_only_stripped.tar.gz",
          "2e0fed09d48989f64c9305da9ff2d37a41c0d13ab2aa6283405b2b620dfbf805")
# (los del lanzador oficial, recomp/launcher/outils.py, y Pillow para el arte)
PAQUETES = ["zstandard==0.25.0", "lz4==4.4.5", "capstone==5.0.7", "pillow==11.3.0"]
NOMBRE = "Galaxydog-PS5-Builder"
LEEME = """Galaxydog PS5 Builder {version} — StarFox Remake PS5

Arma la carpeta del juego para tu PS5 (SFRC00002) a partir de TU copia de Star Fox. No instala nada.

LO QUE NECESITAS
  - Tu copia de Star Fox (Nintendo Switch 2) con la actualización 2.0.0, en un archivo .nup. Nada más.
  - Windows 10/11 de 64 bits, unos 12 GB libres en el disco y, mejor, 16 GB de memoria.

PASOS
  1. Descomprime este .zip completo en una carpeta (por ejemplo C:\\Galaxydog).
  2. Abre Galaxydog-PS5-Builder.exe.
  3. En "Tu copia (.nup)" elige tu copia. En "Crear la carpeta en" elige dónde dejar el resultado (por defecto, junto
     a tu copia).
  4. Aprieta "Armar" y espera: la primera vez tarda unos 25 minutos en un PC de escritorio moderno y 3 horas o más en un notebook de bajo consumo. Si algo falla, el mensaje dice
     qué pasó; corrígelo y vuelve a apretar "Armar": los pasos ya hechos se saltan.
  5. Al final se abre la carpeta con SFRC00002, lista para copiar a la PS5.

EN LA PS5 (jailbreak con kstuff, ShadowMountPlus y elfldr)
  1. Copia la carpeta SFRC00002 completa a /data/homebrew/ (queda /data/homebrew/SFRC00002).
  2. Copia tu copia del juego (.nup) a /data/starfox/ (cualquier nombre que termine en .nup).
  3. Abre StarFox Remake PS5. La primera vez prepara los gráficos (2 a 3 minutos, con una barra).
  Si dice "Ocurrió un error" justo después de copiar archivos nuevos, reinicia la consola.

PERSONALIZAR (opcional)
  Deja en la carpeta personalizar\\ tu icono.png, tu fondo.png o tu musica.at9 (ATRAC9, 48 kHz) y vuelve a abrir el
  .exe. Ver personalizar\\LEEME.txt. Por defecto se usan un arte y una música genéricos (por derechos de autor).

IMPORTANTE
  La carpeta SFRC00002 contiene código y datos de TU copia del juego: es solo para tu consola. No la compartas, no la
  subas, no la distribuyas. Este builder no contiene ningún archivo del juego. Star Fox es (c) Nintendo; proyecto de
  fans sin relación con Nintendo ni Sony.
  Lo intermedio queda en la carpeta trabajo\\ (unos 7 GB): puedes borrarla cuando tengas tu SFRC00002.
  Sin ventana: Galaxydog-PS5-Builder.exe --cli --copia "<tu copia>.nup" [--salida "<carpeta>"]

Licencia GPL-3.0 (LICENSE). Créditos: SpaceAnimalsRecomp (SerenityG4K y colaboradores), PS5_Vulkan / PS5_Mesa /
PS5_PayloadSDK (Mihawk-99), PS5_Grapnel y los ports de Longshot (morpheus302, heydemoura, yeistark y otros), LLVM,
CPython.
"""
PERSONALIZAR = """Deja aquí tu arte y tu música (opcional) y vuelve a abrir Galaxydog-PS5-Builder.exe:

  icono.png  (o .jpg / .webp)   el ícono del menú de la PS5: cualquier tamaño, se recorta al centro en cuadrado (512x512)
  fondo.png  (o .jpg / .webp)   el fondo al elegir y abrir el juego: ideal 16:9 (1920x1080 o 3840x2160)
  musica.at9                    la música al pararte sobre el juego: ATRAC9, 48 kHz, estéreo, hasta ~85 s y 2 MB

La PS5 SOLO acepta música ATRAC9 (.at9): un .mp3, .wav, .ogg o .at3 no sirven, aunque les cambies la extensión.
El builder le agrega solo la marca de repetición (loop). Usa solo imágenes y música que tengas derecho a usar.
Sin archivos aquí se usan el ícono, el fondo y la música genéricos del proyecto.
"""


def decir(t):
    print("empaquetar: " + t, flush=True)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def bajar(url, quiero, cache):
    import urllib.request
    os.makedirs(cache, exist_ok=True)
    p = os.path.join(cache, url.rsplit("/", 1)[1])
    if not os.path.exists(p):
        decir("descargando " + url)
        urllib.request.urlretrieve(url, p + ".part")
        os.replace(p + ".part", p)
    if sha256(p) != quiero:
        sys.exit(f"empaquetar: {p} no tiene el SHA-256 esperado: no se usa")
    return p


def crlf(ruta, texto):
    with open(ruta, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(texto)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kit", required=True)
    ap.add_argument("--salida", default=os.path.join(REPO, "dist", "builder"))
    ap.add_argument("--cache", default=os.path.expanduser("~/.cache/starfox-ps5/descargas-windows"))
    ap.add_argument("--solo-carpeta", action="store_true")
    a = ap.parse_args()
    kit, salida = os.path.abspath(a.kit), os.path.abspath(a.salida)
    if not os.path.exists(os.path.join(kit, "kit.json")):
        sys.exit(f"empaquetar: no hay kit en {kit} (construir.sh --solo-kit)")
    # (BUILDER_VERSION: el nombre de la versión publicada, p. ej. v1.0.0; si no, la descripción de git de este commit)
    version = os.environ.get("BUILDER_VERSION") or subprocess.run(
        ["git", "-C", REPO, "describe", "--tags", "--always", "--dirty"], capture_output=True, text=True).stdout.strip() or "dev"
    top = os.path.join(salida, NOMBRE)
    shutil.rmtree(top, ignore_errors=True)
    os.makedirs(top)

    with tarfile.open(bajar(*PYTHON, a.cache)) as t:
        t.extractall(top, filter="tar")
    ruedas = os.path.join(a.cache, "ruedas-windows")
    shutil.rmtree(ruedas, ignore_errors=True)
    subprocess.run([sys.executable, "-m", "pip", "download", "-q", "--disable-pip-version-check", "--only-binary=:all:",
                    "--platform", "win_amd64", "--python-version", "3.13", "--implementation", "cp", "-d", ruedas] + PAQUETES,
                   check=True)
    site = os.path.join(top, "python", "Lib", "site-packages")
    for w in sorted(os.listdir(ruedas)):
        with zipfile.ZipFile(os.path.join(ruedas, w)) as z:
            z.extractall(site)
    for basura in ("include", "libs", os.path.join("Lib", "test"), os.path.join("Lib", "idlelib")):
        shutil.rmtree(os.path.join(top, "python", basura), ignore_errors=True)

    os.makedirs(os.path.join(top, "app"))
    for f in ("galaxydog.py", "ventana.py"):
        shutil.copy2(os.path.join(AQUI, f), os.path.join(top, "app", f))
    # (el ícono genérico del proyecto: la ventana y el .exe)
    from PIL import Image
    icono = Image.open(os.path.join(REPO, "ps5", "arte", "icono_512.png")).convert("RGBA")
    icono.resize((128, 128), Image.LANCZOS).save(os.path.join(top, "app", "icono.png"))
    tmp = os.path.join(a.cache, "lanzador")
    os.makedirs(tmp, exist_ok=True)
    icono.save(os.path.join(tmp, "icono.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    with open(os.path.join(tmp, "lanzador.rc"), "w") as f:
        f.write('1 ICON "icono.ico"\n')
    subprocess.run(["x86_64-w64-mingw32-windres", "lanzador.rc", "-O", "coff", "-o", "lanzador.res"], cwd=tmp, check=True)
    open(os.path.join(top, "VERSION"), "w").write(version + "\n")
    decir("kit")
    shutil.copytree(kit, os.path.join(top, "kit"))
    subprocess.run(["x86_64-w64-mingw32-gcc-posix", "-O2", "-municode", "-mwindows", "-static", os.path.join(AQUI, "lanzador.c"),
                    os.path.join(tmp, "lanzador.res"), "-o", os.path.join(top, NOMBRE + ".exe")], check=True)
    os.makedirs(os.path.join(top, "personalizar"))
    crlf(os.path.join(top, "personalizar", "LEEME.txt"), PERSONALIZAR)
    crlf(os.path.join(top, "LEEME.txt"), LEEME.format(version=version))
    shutil.copy2(os.path.join(REPO, "LICENSE"), os.path.join(top, "LICENSE"))
    total = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(top) for f in fs)
    decir(f"{top} ({total >> 20} MB)")
    if a.solo_carpeta:
        return 0
    out = os.path.join(salida, f"{NOMBRE}-{version}-windows-x64.zip")
    if os.path.exists(out):
        os.remove(out)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for d, _, fs in sorted(os.walk(top)):
            for f in sorted(fs):
                p = os.path.join(d, f)
                z.write(p, os.path.relpath(p, salida))
    with open(out + ".sha256", "w") as f:
        f.write(f"{sha256(out)}  {os.path.basename(out)}\n")
    decir(f"{out} ({os.path.getsize(out) >> 20} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
