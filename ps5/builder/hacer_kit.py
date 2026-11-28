#!/usr/bin/env python3
"""El kit del builder de Windows: todo lo del título que NO sale de la copia del juego, ya compilado.

    bash ps5/builder/construir.sh --solo-kit          (pasos 1, 2 y el runtime; luego llama a este script)
    python3 ps5/builder/hacer_kit.py --trabajo ~/.cache/starfox-ps5 --salida <carpeta del kit>

Corre en Linux (o WSL). No usa ninguna copia del juego: el kit tiene el runtime compilado para la PS5 (44 objetos), RADV
con sus parches, el SDK, la receta de enlace con sus rutas puestas como {kit}, libc.prx, el clang/ld.lld de LLVM 18.1.3
para Windows (el mismo clang que el de Ubuntu 24.04: código máquina idéntico, medido), ps5-native-tool.exe y bc7enc.exe
compilados con mingw, y el código Python del recompilador (src/). ps5/builder/windows/galaxydog.py hace el resto en el PC
del jugador, a partir de su copia.

Lo que se descarga lleva su SHA-256 fijo aquí.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DESCARGAS = {
    "llvm": ("https://github.com/llvm/llvm-project/releases/download/llvmorg-18.1.3/LLVM-18.1.3-win64.exe",
             "45fdce095dbde8981deaee4359a2a7528825fe99b0fc933871f19e2f319159fa"),
    "zlib": ("https://github.com/madler/zlib/releases/download/v1.3.1/zlib-1.3.1.tar.gz",
             "9a93b2b7dfdac77ceba5a558a580e74667dd6fede4585b91eefb60f03b72df23"),
    # (el mismo que usa el lanzador oficial: recomp/launcher/outils.py)
    "glslang": ("https://github.com/KhronosGroup/glslang/releases/download/16.6.0/glslang-16.6.0-windows-x86_64-release.zip",
                "82bf434e69b9bb4829de7e2b4bc2c5e7a7861e53d66cf75e5cc70f5f694a8d9b"),
}
LLVM_BIN = ("clang.exe", "ld.lld.exe", "llvm-nm.exe")
ZLIB = ("adler32", "compress", "crc32", "deflate", "gzclose", "gzlib", "gzread", "gzwrite", "infback", "inffast",
        "inflate", "inftrees", "trees", "uncompr", "zutil")
NATIVE = ("native_app_builder.cpp", "self_container.cpp", "elf_object.cpp", "sce_module_writer.cpp")
BC7 = ("bc7enc.cpp", "bc7decomp.cpp", "bc7decomp_ref.cpp", "lodepng.cpp", "test.cpp", "rgbcx.cpp", "utils.cpp", "ert.cpp",
       "rdo_bc_encoder.cpp")
# (las mismas de enlazar.sh: funciones de libc propias del port que quedan locales)
LOCAL_MAP = "{\n    local:\n        timegm;\n        fnmatch;\n        posix_fadvise;\n        strsignal;\n        fork;\n        execl;\n        pathconf;\n};\n"
# Funciones gigantes que clang 18 compila mal o no compila en -O2 (construir.sh: OPTNONE)
OPTNONE = ["main_00771_0000:f_110f3a6200", "main_00830_0000:f_110fc18c80"]


def decir(t):
    print("kit: " + t, flush=True)


def correr(cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def bajar(nombre, cache):
    url, quiero = DESCARGAS[nombre]
    os.makedirs(cache, exist_ok=True)
    p = os.path.join(cache, url.rsplit("/", 1)[1])
    if not os.path.exists(p):
        decir("descargando " + url)
        urllib.request.urlretrieve(url, p + ".part")
        os.replace(p + ".part", p)
    if sha256(p) != quiero:
        sys.exit(f"kit: {p} no tiene el SHA-256 esperado ({quiero}): no se usa")
    return p


def copiar(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


def rastreados(*rutas):
    out = subprocess.run(["git", "-C", REPO, "ls-files", "-z", "--"] + list(rutas), capture_output=True, check=True).stdout
    return [p for p in out.decode().split("\0") if p]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trabajo", default=os.path.expanduser("~/.cache/starfox-ps5"))
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    trabajo, kit = os.path.abspath(a.trabajo), os.path.abspath(a.salida)
    cache = os.path.join(trabajo, "descargas-windows")
    vulkan = os.path.join(trabajo, "proyectos", "PS5_Vulkan")
    sdk = os.path.join(trabajo, "deps", "ps5-payload-sdk")
    radv = os.path.join(vulkan, ".deps", "native", "radv-release", "lib", "libvulkan_radeon.ps5.a")
    objrt = os.path.join(trabajo, "obj", "runtime")
    for p in (radv, os.path.join(sdk, "bin", "prospero-lld"), os.path.join(vulkan, "runtime", "libc.prx")):
        if not os.path.exists(p):
            sys.exit(f"kit: falta {p}: corre antes  bash ps5/builder/construir.sh --solo-kit")
    if b"RADV_PS5_WAIT_SLEEP_US" not in open(radv, "rb").read():
        sys.exit("kit: RADV no tiene nuestro parche (ps5/builder/parches)")
    objetos = sorted(f for f in os.listdir(objrt) if f.endswith(".o")) if os.path.isdir(objrt) else []
    if len(objetos) < 40:
        sys.exit(f"kit: solo {len(objetos)} objetos del runtime en {objrt}: corre  construir.sh --solo-kit")
    # el runtime compilado tiene que ser el de este repositorio tal cual (sin cambios sin guardar)
    sucio = subprocess.run(["git", "-C", REPO, "status", "--porcelain", "--", "recomp/runtime"], capture_output=True,
                           text=True).stdout.strip()
    if sucio:
        sys.exit("kit: hay cambios sin guardar en recomp/runtime: guárdalos (commit) y vuelve a compilar el runtime")
    if os.path.exists(kit):
        shutil.rmtree(kit)
    os.makedirs(kit)

    # ---- objetos que no son del juego ----
    for f in objetos:
        copiar(os.path.join(objrt, f), os.path.join(kit, "obj", "runtime", f))
    env = dict(os.environ, PS5_PAYLOAD_SDK=sdk, PS5_CLANG=os.environ.get("PS5_CLANG") or shutil.which("clang"))
    cc = lambda *args: correr(["sh", os.path.join(vulkan, "tooling", "prospero-clang18")] + list(args), env=env)
    native = os.path.join(vulkan, "tooling", "native")
    cc("-std=c++20", "-O2", "-fno-exceptions", "-fno-rtti", "-c", os.path.join(native, "app_crt.cpp"),
       "-o", os.path.join(kit, "obj", "app_crt.o"))
    os.makedirs(os.path.join(kit, "lib", "stubs"))
    for lib, src in (("libSceAgc", "agc_canary_link_stub.c"), ("libSceAgcDriver", "agc_driver_canary_link_stub.c")):
        o = os.path.join(kit, "lib", "stubs", lib + "_stub.o")
        cc("-std=c11", "-O2", "-fPIC", "-c", os.path.join(vulkan, "vendor", "ps5", "sdk", "stubs", src), "-o", o)
        correr([os.path.join(sdk, "bin", "prospero-lld"), "--shared", "-soname", lib + ".prx", "-o",
                os.path.join(kit, "lib", "stubs", lib + ".so"), o])
        os.remove(o)

    # ---- la receta de enlace de PS5_Vulkan, con sus rutas cambiadas por {kit} ----
    script = r'''
set -euo pipefail
source "$1/tools/radv-link.sh"
radv_link_recipe "$1" "$2" "$3" > /dev/null
printf '%s\0' "${radv_linker_script[@]}"; printf 'SEP\0'
printf '%s\0' "${radv_link_flags[@]}"; printf 'SEP\0'
printf '%s\0' "${radv_link_inputs[@]}"
'''
    r = subprocess.run(["bash", "-c", script, "receta", vulkan, sdk, radv], capture_output=True, check=True, env=env)
    partes = [[x for x in p.split("\0") if x] for p in r.stdout.decode().split("SEP\0")]
    builtins = next(x for x in partes[2] if x.endswith("libclang_rt.builtins-x86_64.a"))
    copiar(radv, os.path.join(kit, "lib", "libvulkan_radeon.ps5.a"))
    copiar(builtins, os.path.join(kit, "lib", "libclang_rt.builtins-x86_64.a"))
    decir("SDK (target)")
    shutil.copytree(os.path.join(sdk, "target"), os.path.join(kit, "sdk", "target"), symlinks=False)
    shutil.copytree(native, os.path.join(kit, "enlace", "native"), ignore=shutil.ignore_patterns("*.cpp", "*.hpp", "runtime"))
    copiar(os.path.join(vulkan, "tooling", "psbc", "ps5-pie-unwind.ld"), os.path.join(kit, "enlace", "psbc", "ps5-pie-unwind.ld"))
    mapa = os.path.join(vulkan, "build", "radv-platform-local.map")
    copiar(mapa, os.path.join(kit, "enlace", "radv-platform-local.map"))
    lugares = [(mapa, "{kit}/enlace/radv-platform-local.map"), (os.path.join(vulkan, "tooling", "psbc"), "{kit}/enlace/psbc"),
               (native, "{kit}/enlace/native"), (radv, "{kit}/lib/libvulkan_radeon.ps5.a"),
               (builtins, "{kit}/lib/libclang_rt.builtins-x86_64.a"), (sdk, "{kit}/sdk")]

    def puesto(arg):
        for real, nombre in lugares:
            arg = arg.replace(real, nombre)
        if any(s in arg for s in ("/home/", "/usr/", "/mnt/", trabajo)):
            sys.exit("kit: un argumento del enlace todavía nombra este PC: " + arg)
        return arg
    with open(os.path.join(kit, "enlace", "local.map"), "w", newline="\n") as f:
        f.write(LOCAL_MAP)
    exportados = set()
    libs = sorted(f for f in os.listdir(os.path.join(sdk, "target", "lib")) if f.endswith(".so"))
    for lib in [os.path.join(sdk, "target", "lib", f) for f in libs if f not in ("libkernel_sys.so", "libScePosixForWebKit.so")] + \
            [os.path.join(kit, "lib", "stubs", n) for n in ("libSceAgc.so", "libSceAgcDriver.so")]:
        out = subprocess.run([os.path.join(sdk, "bin", "llvm-nm"), "-D", "--defined-only", lib], capture_output=True, text=True).stdout
        exportados.update(l.split()[-1] for l in out.splitlines() if l.strip())
    with open(os.path.join(kit, "enlace", "exportados.txt"), "w", newline="\n") as f:
        f.write("\n".join(sorted(exportados)) + "\n")

    # ---- el título: libc.prx ----
    prx = os.path.join(vulkan, "runtime", "libc.prx")
    esperado = open(prx + ".sha256").read().split()[0]
    if sha256(prx) != esperado:
        sys.exit("kit: libc.prx no coincide con su .sha256")
    copiar(prx, os.path.join(kit, "titulo", "sce_module", "libc.prx"))

    # ---- LLVM 18.1.3 para Windows (el instalador oficial se abre con 7z) ----
    llvm = os.path.join(cache, "llvm-18.1.3")
    if not os.path.exists(os.path.join(llvm, ".listo")):
        exe = bajar("llvm", cache)
        shutil.rmtree(llvm, ignore_errors=True)
        os.makedirs(llvm)
        correr(["7z", "x", "-y", "-o" + llvm, exe], stdout=subprocess.DEVNULL)
        open(os.path.join(llvm, ".listo"), "w").close()
    for b in LLVM_BIN:
        copiar(os.path.join(llvm, "bin", b), os.path.join(kit, "llvm", "bin", b))
    shutil.copytree(os.path.join(llvm, "lib", "clang", "18", "include"), os.path.join(kit, "llvm", "lib", "clang", "18", "include"))
    for d in ("", "bin", "share"):
        if os.path.exists(os.path.join(llvm, d, "LICENSE.TXT")):
            copiar(os.path.join(llvm, d, "LICENSE.TXT"), os.path.join(kit, "llvm", "LICENSE.TXT"))
            break

    # ---- ps5-native-tool.exe y bc7enc.exe (mingw, estáticos) ----
    zdir = os.path.join(cache, "zlib-1.3.1")
    if not os.path.isdir(zdir):
        with tarfile.open(bajar("zlib", cache)) as t:
            t.extractall(cache, filter="tar")
    zobj = os.path.join(cache, "zlib-obj")
    os.makedirs(zobj, exist_ok=True)
    for f in ZLIB:
        correr(["x86_64-w64-mingw32-gcc-posix", "-O2", "-w", "-c", os.path.join(zdir, f + ".c"), "-o", os.path.join(zobj, f + ".o")])
    os.makedirs(os.path.join(kit, "herramientas"))
    decir("ps5-native-tool.exe")
    correr(["x86_64-w64-mingw32-g++-posix", "-std=c++20", "-O2", "-w", "-static", "-I", zdir] + [os.path.join(native, f) for f in NATIVE] +
           [os.path.join(zobj, f + ".o") for f in ZLIB] + ["-o", os.path.join(kit, "herramientas", "ps5-native-tool.exe")])
    decir("bc7enc.exe")
    bc7 = os.path.join(vulkan, ".deps", "native", "bc7enc_rdo")
    correr(["x86_64-w64-mingw32-g++-posix", "-std=c++17", "-O3", "-w", "-static", "-fopenmp", "-include", "cstdint", "-DNDEBUG"] +
           [os.path.join(bc7, f) for f in BC7] + ["-o", os.path.join(kit, "herramientas", "bc7enc.exe")])

    decir("glslang.exe")
    import zipfile
    with zipfile.ZipFile(bajar("glslang", cache)) as z:
        nombres = z.namelist()
        exe = next(n for n in nombres if n.replace("\\", "/").endswith("bin/glslang.exe"))
        open(os.path.join(kit, "herramientas", "glslang.exe"), "wb").write(z.read(exe))
        lic = next((n for n in nombres if os.path.basename(n).upper().startswith("LICENSE")), None)
        if lic:
            open(os.path.join(kit, "herramientas", "glslang-LICENSE.txt"), "wb").write(z.read(lic))

    # ---- el código del recompilador y del título (solo archivos versionados) ----
    for rel in rastreados("recomp", "tools", "ps5/arte", "ps5/titulo", "ps5/builder/arte.py", "ps5/personalizar", "LICENSE"):
        if rel.startswith(("recomp/bench/", "recomp/verif/")):
            continue
        copiar(os.path.join(REPO, rel), os.path.join(kit, "src", rel))

    rev = lambda d: subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    info = {
        "formato": 1,
        "starfox_ps5": rev(REPO),
        "PS5_Vulkan": rev(vulkan),
        "radv": open(os.path.join(trabajo, ".radv-rev")).read().strip() if os.path.exists(os.path.join(trabajo, ".radv-rev")) else "",
        "clang": "LLVM 18.1.3 (llvm-project, win64)",
        # (lo que agrega tooling/prospero-clang18 de PS5_Vulkan)
        "banderas_ps5": ["-target", "x86_64-sie-ps5", "-fvisibility-nodllstorageclass=default", "-isysroot", "{kit}/sdk",
                         "-isystem", "{kit}/sdk/target/include/c++/v1", "-isystem", "{kit}/sdk/target/include",
                         "-fno-stack-protector", "-fno-plt", "-femulated-tls", "-fdenormal-fp-math=ieee"],
        # (construir.sh: juego_flags)
        "banderas_juego": ["-x", "c++", "-std=c++17", "-fno-strict-aliasing", "-ffp-contract=off", "-mcx16", "-march=znver2",
                           "-fwrapv", "-O2", "-g0", "-fexceptions", "-ffunction-sections", "-fdata-sections", "-w",
                           "-I", "{src}/recomp/runtime", "-include", "{src}/recomp/runtime/clang_compat.h"],
        "optnone": OPTNONE,
        "lotes_minimo": 900,
        # (lo que agrega el prospero-lld del SDK: -T propio, así que sin su ldscript)
        "lld_antes": ["-m", "elf_x86_64", "-pie", "--eh-frame-hdr", "-z", "max-page-size=0x4000", "-mllvm", "-emulated-tls"],
        "lld_despues": ["--hash-style=gnu"],
        "enlace": {"script": [puesto(x) for x in partes[0]], "flags": [puesto(x) for x in partes[1]],
                   "inputs": [puesto(x) for x in partes[2]]},
        "objetos_runtime": objetos,
    }
    with open(os.path.join(kit, "kit.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(info, f, indent=1, ensure_ascii=False)
    total = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(kit) for f in fs)
    decir(f"{kit}: {len(objetos)} objetos del runtime, {total >> 20} MB")


if __name__ == "__main__":
    main()
