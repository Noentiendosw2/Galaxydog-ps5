"""Galaxydog PS5 Builder: arma la carpeta del título SFRC00002 (StarFox Remake PS5) desde TU copia del juego, en Windows.

    Galaxydog-PS5-Builder.exe                          pide la copia (.nup) y busca solo la carpeta del lanzador oficial
    python\\python.exe -I app\\galaxydog.py --copia <.nup> [--oficial <carpeta>] [--salida <carpeta>] [-j N]

Lo que no sale de la copia viene listo en kit\\ (ps5/builder/hacer_kit.py): el runtime compilado para la PS5, RADV, el
SDK, la receta de enlace, clang/ld.lld (LLVM 18.1.3), ps5-native-tool.exe y bc7enc.exe. Aquí se hace lo que sí sale de
la copia, como ps5/builder/construir.sh en Linux:
  1. este PC                  memoria, disco, cuántas compilaciones a la vez
  2. tu copia                 se verifica (Star Fox, actualización 2.0.0) y se extrae (recomp/launcher/preparer.py)
  3. el código del juego      ARM64 → C++ (recomp/fullbuild.py --solo-cpp)
  4. compilación para PS5     ~900 archivos con el clang del kit
  5. eboot                    enlace (ld.lld), débiles a 0, importaciones, memoria flexible, ps5-native-tool
  6. carpeta del título       eboot firmado, libc.prx, imágenes, shaders del lanzador oficial, arte y música

Cada paso ya hecho se salta al volver a correrlo. Todo lo intermedio queda en trabajo\\, junto al .exe.
NADA DE LO QUE PRODUCE SE PUEDE COMPARTIR: sale de tu copia y es solo para tu consola.
"""
import argparse
import concurrent.futures
import ctypes
import glob
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KIT = os.path.join(RAIZ, "kit")
TRABAJO = os.path.join(RAIZ, "trabajo")
SRC = os.path.join(TRABAJO, "src")
LOGS = os.path.join(TRABAJO, "logs")
MODULOS = ["sdk", "subsdk0", "subsdk1", "subsdk2", "subsdk3", "main"]
GB = 1 << 30
SHADERS_COMPLETOS = 2380   # los del lanzador oficial después de abrir el juego una vez (72 los crea el juego al iniciar)


class Falla(Exception):
    pass


def paso(t):
    print(f"\n==> {t}", flush=True)


def nota(t):
    print(f"    {t}", flush=True)


def kit_info():
    try:
        return json.load(open(os.path.join(KIT, "kit.json"), encoding="utf-8"))
    except OSError:
        raise Falla("no está la carpeta kit junto al programa: descomprime el .zip completo y abre el .exe desde ahí")


def poner(arg, kit):
    return arg.replace("{kit}", KIT.replace("\\", "/")).replace("{src}", SRC.replace("\\", "/")) if isinstance(arg, str) else arg


def herramienta(*rel):
    p = os.path.join(KIT, *rel)
    if not os.path.exists(p):
        raise Falla(f"falta {p}: descomprime el .zip completo de nuevo")
    return p


def correr_log(nombre, cmd, cwd=None, env=None, filtro=None):
    """corre cmd con su salida en logs\\<nombre>.log; filtro(línea) decide qué mostrar. Devuelve el código."""
    os.makedirs(LOGS, exist_ok=True)
    log = os.path.join(LOGS, nombre + ".log")
    with open(log, "w", encoding="utf-8", errors="replace") as f:
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for linea in p.stdout:
            f.write(linea)
            f.flush()
            if filtro:
                t = filtro(linea.rstrip("\n"))
                if t:
                    nota(t)
        return p.wait(), log


def final_del_log(log, n=15):
    try:
        lineas = open(log, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return ""
    return "\n".join("      " + l for l in lineas[-n:])


# ------------------------------------------------------------------------------------------------ 1. este PC
def memoria_libre():
    class M(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
    m = M()
    m.dwLength = ctypes.sizeof(M)
    if os.name == "nt" and ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        return m.ullTotalPhys, m.ullAvailPhys
    try:
        d = dict(l.split(":", 1) for l in open("/proc/meminfo"))
        return int(d["MemTotal"].split()[0]) << 10, int(d["MemAvailable"].split()[0]) << 10
    except Exception:  # noqa: BLE001
        return 16 * GB, 8 * GB


def este_pc(jobs):
    total, libre = memoria_libre()
    nucleos = os.cpu_count() or 2
    if not jobs:
        jobs = max(1, min(nucleos, int(libre / (2.5 * GB))))
    disco = shutil.disk_usage(RAIZ).free
    if disco < 12 * GB:
        raise Falla(f"hay {disco / GB:.0f} GB libres en este disco: hacen falta unos 12 (mueve la carpeta del builder a "
                    "otro disco o libera espacio)")
    try:
        RAIZ.encode("mbcs", errors="strict")
    except (UnicodeEncodeError, LookupError):
        raise Falla("la ruta de esta carpeta tiene caracteres que el compilador no acepta: muévela, por ejemplo a "
                    "C:\\Galaxydog")
    nota(f"ok: {nucleos} núcleos, {total / GB:.0f} GB de memoria ({libre / GB:.0f} libres), {disco / GB:.0f} GB de disco "
         f"libres; {jobs} compilaciones a la vez")
    return jobs


# ------------------------------------------------------------------------------------------------ elegir archivos
def ventana():
    try:
        import tkinter
        from tkinter import filedialog, messagebox  # noqa: F401
        r = tkinter.Tk()
        r.withdraw()
        r.attributes("-topmost", True)
        return r
    except Exception:  # noqa: BLE001
        return None


def pedir_copia():
    r = ventana()
    if r:
        from tkinter import filedialog
        p = filedialog.askopenfilename(parent=r, title="Elige tu copia de Star Fox (.nup, actualización 2.0.0)",
                                       filetypes=[("Copia del juego", "*.nup"), ("Todos los archivos", "*.*")])
        r.destroy()
        return p
    return input("    Ruta de tu copia (.nup): ").strip().strip('"')


def pedir_oficial():
    r = ventana()
    if r:
        from tkinter import filedialog
        p = filedialog.askdirectory(parent=r, title="Elige la carpeta del SpaceAnimalsRecomp oficial (donde armaste el juego para PC)")
        r.destroy()
        return p
    return input("    Carpeta del SpaceAnimalsRecomp oficial: ").strip().strip('"')


def contar_shaders(carpeta):
    sc = os.path.join(carpeta, "recomp", "build", "full", "shader_cache")
    try:
        return sum(1 for f in os.listdir(sc) if f.endswith(".spv"))
    except OSError:
        return 0


def buscar_oficial():
    """la carpeta del lanzador oficial con el juego armado (≥ 2000 shaders): junto al builder, en Descargas, Escritorio,
    Documentos, la carpeta del usuario y la raíz de cada disco, hasta 4 niveles"""
    casa = os.path.expanduser("~")
    bases = [os.path.dirname(RAIZ)] + [os.path.join(casa, d) for d in ("Downloads", "Descargas", "Desktop", "Escritorio",
                                                                       "Documents", "Documentos")] + [casa]
    bases += [f"{l}:\\" for l in "CDEFGHIJ" if os.path.isdir(f"{l}:\\")]
    vistos, mejor = set(), None
    fin = time.time() + 90
    for base in bases:
        if not os.path.isdir(base):
            continue
        prof0 = base.rstrip("\\/").count(os.sep)
        for raiz, dirs, _ in os.walk(base):
            if time.time() > fin:
                return mejor
            clave = os.path.normcase(raiz)
            if clave in vistos:
                dirs[:] = []
                continue
            vistos.add(clave)
            if "recomp" in dirs and os.path.isdir(os.path.join(raiz, "recomp", "build", "full", "shader_cache")):
                n = contar_shaders(raiz)
                if n >= 2000 and os.path.normcase(raiz) != os.path.normcase(SRC) and (not mejor or n > mejor[1]):
                    mejor = (raiz, n)
                dirs[:] = []
                continue
            if raiz.rstrip("\\/").count(os.sep) - prof0 >= 4:
                dirs[:] = []
                continue
            dirs[:] = [d for d in dirs if not d.startswith((".", "$")) and d.lower() not in
                       ("windows", "program files", "program files (x86)", "programdata", "appdata", "node_modules",
                        "system volume information", "recycler")]
        if mejor and mejor[1] >= SHADERS_COMPLETOS:
            return mejor
    return mejor


# ------------------------------------------------------------------------------------------------ 2 y 3. copia y código
def preparar_src(info):
    sello = os.path.join(TRABAJO, ".src")
    antes = open(sello).read().strip() if os.path.exists(sello) else None
    if antes == info["starfox_ps5"]:
        return
    if antes:   # otra versión del builder: el código traducido y compilado se rehace
        shutil.rmtree(os.path.join(SRC, "recomp", "out"), ignore_errors=True)
        shutil.rmtree(os.path.join(TRABAJO, "obj"), ignore_errors=True)
    shutil.copytree(os.path.join(KIT, "src"), SRC, dirs_exist_ok=True)
    open(sello, "w").write(info["starfox_ps5"])


def entorno(info, copia):
    e = dict(os.environ)
    e.update(RECOMP_OUTILS_DU_PC="1", RECOMP_NUP=copia, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
             RECOMP_CXX=herramienta("llvm", "bin", "clang.exe"))
    return e


def copia_y_codigo(info, copia, jobs):
    paso("2/6 tu copia (verificación y extracción)")

    def ver(l):
        if l.startswith("@erreur"):
            return "ERROR: " + l[8:]
        if l.startswith("@etape"):
            return {"verifier": "verificando la copia", "extraire": "extrayendo", "images": "preparando las imágenes del juego"}.get(l.split()[1])
        return None
    cod, log = correr_log("preparer", [sys.executable, "-X", "utf8", "-u", os.path.join(SRC, "recomp", "launcher", "preparer.py"),
                                       "--copie", copia, "--fils", str(jobs), "--etapes", "verifier,extraire,images"],
                          cwd=SRC, env=entorno(info, copia), filtro=ver)
    if cod:
        raise Falla(f"tu copia no pasó la verificación o la extracción (¿es Star Fox con la actualización 2.0.0?).\n"
                    f"    Detalle: {log}\n{final_del_log(log, 8)}")
    nota("copia verificada: Star Fox, actualización 2.0.0")

    paso("3/6 el código del juego: ARM64 → C++ (unos minutos)")
    out = os.path.join(SRC, "recomp", "out", "full")
    lotes = glob.glob(os.path.join(out, "*", "*.cpp"))
    lotes = [l for l in lotes if not l.endswith(".optnone.cpp")]
    if len(lotes) < info["lotes_minimo"] or not os.path.exists(os.path.join(SRC, "recomp", "build", "full", "manifest.txt")):
        t0 = time.time()
        cod, log = correr_log("fullbuild", [sys.executable, "-X", "utf8", "-u", "fullbuild.py"] + MODULOS +
                              ["-j", str(jobs), "--solo-cpp"], cwd=os.path.join(SRC, "recomp"), env=entorno(info, copia))
        if cod:
            raise Falla(f"la traducción falló. Detalle: {log}\n{final_del_log(log)}")
        lotes = [l for l in glob.glob(os.path.join(out, "*", "*.cpp")) if not l.endswith(".optnone.cpp")]
        nota(f"listo en {time.time() - t0:.0f} s")
    if len(lotes) < info["lotes_minimo"]:
        raise Falla(f"solo {len(lotes)} archivos de C++ (se esperan más de {info['lotes_minimo']})")
    nota(f"{len(lotes)} archivos de C++")
    return lotes


# ------------------------------------------------------------------------------------------------ 4. compilación
def compilar(info, lotes, jobs):
    paso("4/6 compilación para PS5 (la primera vez: 25 a 60 min)")
    clang = herramienta("llvm", "bin", "clang.exe")
    banderas = [poner(x, KIT) for x in info["banderas_ps5"] + info["banderas_juego"]]
    optnone = {e.split(":")[0]: e.split(":")[1] for e in info["optnone"]}
    for lote, fn in optnone.items():
        src = os.path.join(SRC, "recomp", "out", "full", lote.split("_")[0], lote + ".cpp")
        dst = src[:-4] + ".optnone.cpp"
        if not os.path.exists(src):
            raise Falla(f"no está {src} (¿otra versión del juego?)")
        if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
            t = open(src, encoding="utf-8", errors="surrogateescape").read()
            a = f"\nvoid {fn}(CPUState* ctx) {{"
            if a not in t:
                raise Falla(f"no se encontró {fn} en {lote}")
            t = t.replace(a, f"\n__attribute__((optnone, noinline)) void {fn}(CPUState* ctx) {{", 1)
            open(dst, "w", encoding="utf-8", errors="surrogateescape", newline="\n").write(t)
    obj = os.path.join(TRABAJO, "obj", "juego")
    trabajos = []
    for f in lotes:
        b, m = os.path.splitext(os.path.basename(f))[0], os.path.basename(os.path.dirname(f))
        fuente = f[:-4] + ".optnone.cpp" if b in optnone else f
        o = os.path.join(obj, m, b + ".o")
        if os.path.exists(o) and os.path.getmtime(o) >= os.path.getmtime(fuente):
            continue
        trabajos.append((os.path.getsize(fuente), fuente, o, b))
    trabajos.sort(reverse=True)   # los grandes primero: terminan todos más o menos juntos
    listos = len(lotes) - len(trabajos)
    if not trabajos:
        nota(f"juego: {len(lotes)} objetos (ya compilados)")
        return [os.path.join(obj, os.path.basename(os.path.dirname(f)), os.path.splitext(os.path.basename(f))[0] + ".o") for f in lotes]
    os.makedirs(os.path.join(LOGS, "compilacion"), exist_ok=True)
    t0, hechos, fallas, cerrojo = time.time(), [0], [], threading.Lock()
    total = sum(t[0] for t in trabajos)

    def uno(t):
        _, fuente, o, b = t
        os.makedirs(os.path.dirname(o), exist_ok=True)
        log = os.path.join(LOGS, "compilacion", b + ".log")
        with open(log, "w", encoding="utf-8", errors="replace") as fl:
            r = subprocess.run([clang] + banderas + ["-c", fuente, "-o", o + ".tmp"], stdout=fl, stderr=subprocess.STDOUT,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        with cerrojo:
            if r.returncode:
                fallas.append((b, log))
                try:
                    os.remove(o + ".tmp")
                except OSError:
                    pass
            else:
                os.replace(o + ".tmp", o)
            hechos[0] += 1
            hechos.append(t[0])
            n = hechos[0]
            if n % 25 == 0 or n == len(trabajos):
                # (por bytes de C++: los grandes van primero y tardan más)
                pasado, bytes_hechos = time.time() - t0, sum(hechos[1:])
                resta = pasado / bytes_hechos * (total - bytes_hechos)
                nota(f"{listos + n}/{len(lotes)} ({100 * (listos + n) // len(lotes)} %), faltan ~{resta / 60:.0f} min")
    with concurrent.futures.ThreadPoolExecutor(jobs) as ex:
        list(ex.map(uno, trabajos))
    if fallas:
        b, log = fallas[0]
        raise Falla(f"{len(fallas)} archivo(s) del juego no compilaron (el primero: {b}). Detalle: {log}\n{final_del_log(log, 10)}")
    nota(f"juego: {len(lotes)} objetos ({time.time() - t0:.0f} s)")
    return [os.path.join(obj, os.path.basename(os.path.dirname(f)), os.path.splitext(os.path.basename(f))[0] + ".o") for f in lotes]


# ------------------------------------------------------------------------------------------------ 5. eboot
def rsp(ruta, args):
    """archivo de respuesta para ld.lld con comillas POSIX (--rsp-quoting=posix): rutas con espacios"""
    with open(ruta, "w", encoding="utf-8", newline="\n") as f:
        for a in args:
            f.write('"' + a.replace("\\", "/").replace('"', '\\"') + '"\n')


def segmentos_mib(elf):
    with open(elf, "rb") as f:
        h = f.read(64)
        if h[:4] != b"\x7fELF" or h[4] != 2:
            raise Falla("el enlace no produjo un ELF de 64 bits")
        phoff, = struct.unpack_from("<Q", h, 0x20)
        phentsize, phnum = struct.unpack_from("<HH", h, 0x36)
        f.seek(phoff)
        ph = f.read(phentsize * phnum)
    total = 0
    for i in range(phnum):
        tipo, = struct.unpack_from("<I", ph, i * phentsize)
        if tipo == 1:   # PT_LOAD
            total += struct.unpack_from("<Q", ph, i * phentsize + 40)[0]
    return total / (1 << 20)


def simbolos(nm, elf, clases):
    out = subprocess.run([nm, "-D", "--undefined-only", elf], capture_output=True, text=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    r = set()
    for l in out.splitlines():
        p = l.split()
        if len(p) >= 2 and p[0] in clases:
            r.add(p[1].split("@")[0])
    return r


def enlazar(info, objetos, param):
    paso("5/6 enlace del eboot.bin")
    lld, nm = herramienta("llvm", "bin", "ld.lld.exe"), herramienta("llvm", "bin", "llvm-nm.exe")
    tool = herramienta("herramientas", "ps5-native-tool.exe")
    w = os.path.join(TRABAJO, "enlace")
    shutil.rmtree(w, ignore_errors=True)
    os.makedirs(w)
    sdk_lib = os.path.join(KIT, "sdk", "target", "lib")
    stubs = [os.path.join(KIT, "lib", "stubs", n) for n in ("libSceAgc.so", "libSceAgcDriver.so")]
    rt = [os.path.join(KIT, "obj", "runtime", f) for f in info["objetos_runtime"]]
    rsp(os.path.join(w, "objetos.rsp"), rt + objetos)
    so = sorted(glob.glob(os.path.join(sdk_lib, "*.so")))
    e = info["enlace"]
    pie = os.path.join(w, "llvm-pie.elf")
    base = ([lld, "--rsp-quoting=posix"] + info["lld_antes"] + [poner(x, KIT) for x in e["script"]] + ["--eh-frame-hdr"] +
            [poner(x, KIT) for x in e["flags"]])
    resto = (["--version-script", os.path.join(KIT, "enlace", "native", "app-symbols.map"),
              "--version-script", os.path.join(KIT, "enlace", "local.map"), "--exclude-libs=ALL", "--gc-sections",
              "-e", "_start", "-o", pie, os.path.join(KIT, "obj", "app_crt.o"), "@" + os.path.join(w, "objetos.rsp")] +
             stubs + [poner(x, KIT) for x in e["inputs"]] + ["--as-needed"] + so + info["lld_despues"])

    def ld(extra, nombre):
        cod, log = correr_log(nombre, base + extra + resto)
        if cod:
            raise Falla(f"el enlace falló. Detalle: {log}\n{final_del_log(log, 12)}")
    t0 = time.time()
    ld([], "enlace1")
    exportados = set(open(os.path.join(KIT, "enlace", "exportados.txt")).read().split())
    debiles = sorted(simbolos(nm, pie, ("w", "v")) - exportados)
    if debiles:
        rsp(os.path.join(w, "debiles.rsp"), [f"--defsym={s}=0" for s in debiles])
        ld(["@" + os.path.join(w, "debiles.rsp")], "enlace2")
    nota(f"enlazado: {os.path.getsize(pie) >> 20} MB en {time.time() - t0:.0f} s; {len(debiles)} débiles fijados a 0")
    nulas = sorted(simbolos(nm, pie, ("U",)) - exportados)
    if nulas:
        raise Falla("importaciones que ningún módulo de la PS5 exporta: " + " ".join(nulas[:20]))
    flexible = json.load(open(param, encoding="utf-8")).get("kernel", {}).get("flexibleMemorySize", 448 << 20) >> 20
    seg = segmentos_mib(pie)
    libre = flexible - seg - 5.4
    nota(f"memoria flexible: {flexible} MiB, segmentos {seg:.1f} MiB → ~{libre:.0f} MiB libres al arrancar")
    if libre < 128:
        raise Falla("EL EJECUTABLE NO CABE en la memoria flexible del título")
    elf = os.path.join(w, "eboot.elf")
    cod, log = correr_log("native-tool", [tool, "link", "--in", pie, "--out", elf, "--stub-dir", sdk_lib, "--stub", stubs[0],
                                          "--stub", stubs[1], "--module-sdk", "0x02000009", "--companion-sdk", "0x08050001",
                                          "--file-name", "eboot.elf"])
    if cod or not os.path.exists(elf):
        raise Falla(f"ps5-native-tool no armó el eboot. Detalle: {log}\n{final_del_log(log)}")
    return elf


# ------------------------------------------------------------------------------------------------ 6. título
def titulo(info, elf, copia, oficial, salida, param):
    paso("6/6 carpeta del título")
    tid = json.load(open(param, encoding="utf-8"))["titleId"]
    app = os.path.join(salida, tid)
    if os.path.exists(app):
        shutil.rmtree(app)
    for d in ("sce_sys", "sce_module", os.path.join("recomp", "build", "full", "shader_cache"), "work"):
        os.makedirs(os.path.join(app, d))
    cod, log = correr_log("firma", [herramienta("herramientas", "ps5-native-tool.exe"), "self", "--sign", "--in", elf, "--out",
                                    os.path.join(app, "eboot.bin"), "--magic", "0x1D3D154F"])
    if cod:
        raise Falla(f"la firma del eboot falló. Detalle: {log}\n{final_del_log(log)}")
    shutil.copy2(herramienta("titulo", "sce_module", "libc.prx"), os.path.join(app, "sce_module", "libc.prx"))
    shutil.copy2(os.path.join(SRC, "ps5", "titulo", "starfox_env.txt"), os.path.join(app, "starfox_env.txt"))
    # manifiesto: imágenes en /app0/work, la copia en /data/starfox (como construir.sh)
    full = os.path.join(SRC, "recomp", "build", "full")
    with open(os.path.join(full, "manifest.txt"), encoding="utf-8", errors="surrogateescape") as f, \
            open(os.path.join(app, "recomp", "build", "full", "manifest.txt"), "w", encoding="utf-8",
                 errors="surrogateescape", newline="\n") as g:
        for l in f:
            l = l.rstrip("\r\n")
            c = l.split()
            if c and c[0] == "nup":
                g.write("nup /data/starfox/starfox.nup\n")
            elif len(c) >= 6 and not c[0].startswith("#") and c[0] != "romfs":
                g.write(" ".join(c[:5]) + " /app0/work/" + re.split(r"[\\/]", l)[-1] + "\n")
            else:
                g.write(l + "\n")
    bins = glob.glob(os.path.join(SRC, "work", "*.bin"))
    if not bins:
        raise Falla("no están las imágenes del juego (trabajo\\src\\work\\*.bin): vuelve a correr el builder")
    for b in bins:
        shutil.copy2(b, os.path.join(app, "work"))
    sc = os.path.join(oficial, "recomp", "build", "full", "shader_cache")
    destino = os.path.join(app, "recomp", "build", "full", "shader_cache")
    n = 0
    for f in os.listdir(sc):
        if f.endswith((".spv", ".meta")):
            shutil.copy2(os.path.join(sc, f), destino)
            n += f.endswith(".spv")
    nota(f"shaders: {n} (del lanzador oficial)")
    ini = os.path.join(oficial, "recomp", "build", "full", "recomp.ini")
    if os.path.exists(ini):
        with open(ini, "rb") as f:
            open(os.path.join(app, "recomp", "build", "full", "recomp.ini"), "wb").write(f.read().replace(b"\r\n", b"\n"))
    cod, log = correr_log("arte", [sys.executable, "-X", "utf8", os.path.join(SRC, "ps5", "builder", "arte.py"), "--copia", copia,
                                   "--personalizar", os.path.join(RAIZ, "personalizar"), "--generico", os.path.join(SRC, "ps5", "arte"),
                                   "--bc7", herramienta("herramientas", "bc7enc.exe"), "--param", param, "--sce-sys",
                                   os.path.join(app, "sce_sys")], cwd=SRC, filtro=lambda l: l)
    if cod:
        raise Falla(f"el arte del título falló. Detalle: {log}\n{final_del_log(log)}")
    return app, tid


def tamano(carpeta):
    return sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(carpeta) for f in fs)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    ap = argparse.ArgumentParser(description="Galaxydog PS5 Builder: StarFox Remake PS5 desde tu copia del juego")
    ap.add_argument("--copia", help="tu copia de Star Fox (.nup, actualización 2.0.0)")
    ap.add_argument("--oficial", help="la carpeta del SpaceAnimalsRecomp oficial donde armaste el juego para PC")
    ap.add_argument("--salida", default=RAIZ, help="dónde dejar la carpeta SFRC00002 (por defecto: junto al .exe)")
    ap.add_argument("-j", type=int, default=0, help="compilaciones a la vez")
    ap.add_argument("--pausa", action="store_true", help="esperar Enter al final (lo pone el .exe)")
    a = ap.parse_args()
    print("Galaxydog PS5 Builder — StarFox Remake PS5\n"
          "Arma la carpeta del juego para tu PS5 a partir de TU copia. Lo que produce es solo para tu consola: no lo compartas.")
    t0, cod = time.time(), 0
    try:
        info = kit_info()
        paso("1/6 este PC")
        jobs = este_pc(a.j)
        copia = a.copia
        if not copia:
            nota("elige tu copia del juego (.nup) en la ventana que se abrió")
            copia = pedir_copia()
        if not copia or not os.path.isfile(copia):
            raise Falla("no se eligió una copia del juego (.nup)")
        copia = os.path.abspath(copia)
        nota(f"copia: {os.path.basename(copia)}")
        oficial = a.oficial
        if not oficial:
            nota("buscando la carpeta del SpaceAnimalsRecomp oficial (donde armaste el juego para PC)...")
            hallado = buscar_oficial()
            if hallado:
                oficial = hallado[0]
            else:
                nota("no la encontré: elígela en la ventana que se abrió")
                oficial = pedir_oficial()
        n = contar_shaders(oficial) if oficial else 0
        if n < 2000:
            raise Falla(f"en «{oficial}» hay {n} shaders traducidos: arma primero el juego para PC con el lanzador oficial "
                        "de SpaceAnimalsRecomp (RECOMPILAR EL JUEGO), ábrelo una vez y ciérralo; luego vuelve a abrir este builder")
        oficial = os.path.abspath(oficial)
        nota(f"lanzador oficial: {oficial} ({n} shaders)")
        if n < SHADERS_COMPLETOS:
            nota(f"aviso: se esperan {SHADERS_COMPLETOS}; abre el juego una vez con el lanzador oficial para completarlos")
        os.makedirs(TRABAJO, exist_ok=True)
        preparar_src(info)
        param = os.path.join(SRC, "ps5", "titulo", "param.json")
        lotes = copia_y_codigo(info, copia, jobs)
        objetos = compilar(info, lotes, jobs)
        elf = enlazar(info, objetos, param)
        app, tid = titulo(info, elf, copia, oficial, os.path.abspath(a.salida), param)
        print(f"\n==> LISTO: {app} ({tamano(app) / GB:.1f} GB) en {(time.time() - t0) / 60:.0f} min\n")
        print(f"  En la PS5:\n"
              f"    1. Copia la carpeta {tid} completa donde ShadowMount la detecte.\n"
              f"    2. Copia tu copia del juego (.nup) a /data/starfox/ (cualquier nombre terminado en .nup).\n"
              f"    3. Abre StarFox Remake PS5. La primera vez prepara los gráficos: 2 a 3 minutos con una barra de avance.\n\n"
              f"  Recuerda: esta carpeta contiene código y datos de TU copia del juego. Es solo para tu consola; no la compartas.")
        if os.name == "nt" and a.pausa:
            subprocess.run(["explorer", "/select,", app])
    except Falla as e:
        print(f"\n*** {e}\n\n  Corrige lo que dice el mensaje y vuelve a abrir el builder: los pasos ya hechos se saltan.")
        cod = 1
    except KeyboardInterrupt:
        print("\n*** detenido")
        cod = 1
    except Exception as e:  # noqa: BLE001
        import traceback
        os.makedirs(LOGS, exist_ok=True)
        with open(os.path.join(LOGS, "error.txt"), "w", encoding="utf-8") as f:
            traceback.print_exc(file=f)
        print(f"\n*** error inesperado: {type(e).__name__}: {e}\n    Detalle: {os.path.join(LOGS, 'error.txt')}")
        cod = 1
    if a.pausa:
        try:
            input("\nPresiona Enter para cerrar esta ventana...")
        except EOFError:
            pass
    return cod


if __name__ == "__main__":
    sys.exit(main())
