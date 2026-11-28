#!/usr/bin/env bash
# StarFox Remake PS5 — builder: arma la carpeta del título para PS5 desde TU copia del juego.
#
#   bash ps5/builder/construir.sh --copia "<tu copia>.nup" [opciones]
#
# Opciones:
#   --copia FILE         tu copia de Star Fox (Nintendo Switch 2) con la actualización 2.0.0, en formato .nup
#   --salida DIR         dónde dejar la carpeta del título (por defecto: ./salida)
#   --personalizar DIR   tu arte y tu música (por defecto: ps5/personalizar); ver ps5/README.md
#   --trabajo DIR        herramientas y archivos intermedios (por defecto: ~/.cache/starfox-ps5)
#   -j N                 compilaciones a la vez (por defecto: según núcleos y memoria)
#   --instalar-paquetes  (con sudo) instala los paquetes de Ubuntu que hacen falta y termina
#   --solo-kit DIR       sin copia del juego: herramientas y runtime, y el kit del builder de Windows en DIR
#                        (ps5/builder/hacer_kit.py; lo usa ps5/builder/windows/empaquetar.py)
#
# Corre en Linux x86-64 (Ubuntu 24.04 recomendado), también en WSL2 de Windows. Necesita ~40 GB libres y 16 GB de RAM.
# Cada paso se salta si ya está hecho: si algo falla, se corrige y se vuelve a correr el mismo comando.
#
# NADA DE LO QUE ESTE SCRIPT PRODUCE SE PUEDE COMPARTIR: el eboot.bin, el código traducido, los shaders y las
# imágenes del juego vienen de tu copia. Son solo para tu consola.
set -euo pipefail

# ------------------------------------------------------------------------------------------------ versiones fijas
# (las mismas con las que se probó el port; cambiarlas cambia el resultado)
VULKAN_REV=7f492b4c                                   # mihawk-99/PS5_Vulkan: receta de enlace, herramienta del eboot
MESA_REV=0f86253f674c425052948eb3cb116c81e646a734     # mihawk-99/PS5_Mesa: RADV, el driver Vulkan
SDK_REV=55a2de04e3364f0a6c8d6c337dc95436cf091ef0      # mihawk-99/PS5_PayloadSDK
GRAPNEL_REV=1c1ef3372cd8413258c4f216f9b91495124d655f  # morpheus302/PS5_Grapnel: sus 7 parches de RADV
VK_HEADERS=v1.4.345 SPIRV_HEADERS=vulkan-sdk-1.4.341.0 SDL_REL=3.4.20
PYTHON_PACKAGES=(meson ninja mako pyyaml packaging zstandard lz4 capstone numpy pillow)
APT_PACKAGES="git curl wget unzip xz-utils rsync make cmake nasm pkg-config bison flex file ca-certificates python3 \
python3-venv clang lld llvm llvm-dev libclang-rt-18-dev libclang-dev libclang-cpp-dev libclc-18-dev \
libllvmspirvlib-18-dev spirv-tools glslang-tools zlib1g-dev libzstd-dev g++ ffmpeg \np7zip-full g++-mingw-w64-x86-64-posix gcc-mingw-w64-x86-64-posix"
# Funciones gigantes que clang 18 compila mal o no compila en -O2: se dejan sin optimizar (solo ellas)
OPTNONE=("main_00771_0000:f_110f3a6200" "main_00830_0000:f_110fc18c80")
NLOTES_MIN=900

die() { printf '\n*** %s\n' "$*" >&2; exit 1; }
step() { printf '\n==> %s\n' "$*"; }
note() { printf '    %s\n' "$*"; }

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
solo_kit= copia= salida=$PWD/salida personalizar=$repo/ps5/personalizar trabajo=$HOME/.cache/starfox-ps5 jobs=
while (( $# )); do
    case $1 in
        --copia) copia=$2; shift ;;
        --salida) salida=$2; shift ;;
        --personalizar) personalizar=$2; shift ;;
        --trabajo) trabajo=$2; shift ;;
        -j) jobs=$2; shift ;;
        --solo-kit) solo_kit=$(realpath -m "$2"); shift ;;
        --instalar-paquetes)
            command -v apt-get > /dev/null || die "--instalar-paquetes es para Ubuntu/Debian"
            apt-get update
            # shellcheck disable=SC2086
            DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends $APT_PACKAGES
            exit 0 ;;
        -h | --help) sed -n '2,22p' "$0"; exit 0 ;;
        *) die "opción desconocida: $1 (--help)" ;;
    esac
    shift
done
if [[ -z $solo_kit ]]; then
    [[ -n $copia && -f $copia ]] || die "falta --copia (tu copia .nup): '${copia}'"
    copia=$(realpath "$copia")
fi
mkdir -p "$trabajo/logs" "$salida"
salida=$(realpath "$salida") trabajo=$(realpath "$trabajo")
logs=$trabajo/logs
[[ -n $jobs ]] || jobs=$(awk -v n="$(nproc)" '/MemAvailable/ { m = int($2 / 1048576 / 2.5); print (m < n ? (m < 1 ? 1 : m) : n) }' /proc/meminfo)

run() {   # nombre comando...: callado, el final del log si falla
    local log="$logs/$1.log" t0=$SECONDS
    shift
    "$@" > "$log" 2>&1 || { tail -n 40 "$log" >&2; die "falló este paso; log completo: $log"; }
    note "listo en $(( SECONDS - t0 )) s"
}

# ------------------------------------------------------------------------------------------------ 1. este PC
step "1/6 este PC"
[[ $(uname -m) == x86_64 ]] || die "hace falta un PC x86-64"
falta=()
for c in git curl unzip tar xz rsync make cmake nasm pkg-config bison flex python3 clang clang++ llvm-ar llvm-readelf \
         glslangValidator ffmpeg sha256sum; do
    command -v "$c" > /dev/null || falta+=("$c")
done
(( ${#falta[@]} == 0 )) || die "faltan: ${falta[*]}. Instálalos con: sudo bash $0 --instalar-paquetes"
for v in 19 20 21; do   # RADV se compila con LLVM 18: con otro llvm-config instalado, meson lo toma y falla
    command -v "llvm-config-$v" > /dev/null && die "hay un LLVM $v instalado (llvm-config-$v): RADV necesita el LLVM 18 de Ubuntu 24.04. Desinstala llvm-$v (o usa otra instalación de WSL)"
done
libre=$(df -BG --output=avail "$trabajo" | tail -1 | tr -dc 0-9)
(( libre >= 40 )) || note "aviso: solo $libre GB libres en $trabajo (hacen falta ~40)"
[[ $trabajo != /mnt/* ]] || note "aviso: $trabajo está en un disco de Windows: será varias veces más lento"
note "ok: $(nproc) núcleos, $(awk '/MemTotal/ { printf "%.0f GB", $2 / 1048576 }' /proc/meminfo), $jobs compilaciones a la vez"

python=$trabajo/venv/bin/python
if [[ ! -x $python || $(cat "$trabajo/venv/.paquetes" 2> /dev/null) != "${PYTHON_PACKAGES[*]}" ]]; then
    [[ -x $python ]] || python3 -m venv "$trabajo/venv"
    run pip "$python" -m pip install --disable-pip-version-check "${PYTHON_PACKAGES[@]}"
    echo "${PYTHON_PACKAGES[*]}" > "$trabajo/venv/.paquetes"
fi
export PATH="$trabajo/venv/bin:$PATH"

# ------------------------------------------------------------------------------------------------ 2. herramientas
step "2/6 herramientas de PS5 (la primera vez: 20 a 40 min)"
proy=$trabajo/proyectos deps=$trabajo/deps
mkdir -p "$proy" "$deps/descargas"
proyecto() {   # dueño nombre revisión [--no-checkout]
    local dueno=$1 nombre=$2 rev=$3 p="$proy/$2"
    shift 3
    [[ -d $p/.git ]] || git clone -q "$@" "https://github.com/$dueno/$nombre.git" "$p"
    git -C "$p" cat-file -e "$rev^{commit}" 2> /dev/null || git -C "$p" fetch -q origin
    git -C "$p" cat-file -e "$rev^{commit}" 2> /dev/null || die "$nombre no tiene la revisión $rev"
    [[ " $* " == *" --no-checkout "* ]] || git -C "$p" checkout -q --detach "$rev"
    note "$nombre ${rev:0:11}"
}
proyecto mihawk-99 PS5_Vulkan "$VULKAN_REV"
proyecto mihawk-99 PS5_Mesa "$MESA_REV" --no-checkout
proyecto mihawk-99 PS5_PayloadSDK "$SDK_REV" --no-checkout
proyecto morpheus302 PS5_Grapnel "$GRAPNEL_REV" --no-checkout
vulkan=$proy/PS5_Vulkan
export PS5_PAYLOAD_SDK_FORK="$proy/PS5_PayloadSDK" PS5_MESA_FORK="$proy/PS5_Mesa"

sdk_pin=$(sed -n 's/^sdk_revision=//p' "$vulkan/tools/setup-native-dependencies.sh")
if [[ $(cat "$vulkan/.deps/native/ps5-payload-sdk/.ps5-sdk-revision" 2> /dev/null) != "$sdk_pin" ]]; then
    note "SDK de PS5_Vulkan"
    (cd "$vulkan" && run vulkan-sdk bash tools/setup-native-dependencies.sh)
fi
if [[ ! -x $vulkan/build/host/ps5-native-tool || ! -f $vulkan/runtime/libc.prx ]]; then
    note "herramienta del eboot y libc.prx"
    (cd "$vulkan" && make > "$logs/vulkan-make.log" 2>&1) || true
    [[ -x $vulkan/build/host/ps5-native-tool && -f $vulkan/runtime/libc.prx ]] || die "PS5_Vulkan no se armó: $logs/vulkan-make.log"
fi
# RADV con los parches de Grapnel y el nuestro (aviso de fin más fino), en una rama propia del clon de PS5_Mesa
radv_lib=$vulkan/.deps/native/radv-release/lib/libvulkan_radeon.ps5.a
mesa_wt=$trabajo/mesa-starfox
radv_rev_file=$trabajo/.radv-rev
if [[ ! -f $radv_lib || ! -f $radv_rev_file ]]; then
    note "RADV con parches: el paso largo"
    rm -rf "$mesa_wt"
    git -C "$proy/PS5_Mesa" worktree prune
    git -C "$proy/PS5_Mesa" worktree add -q --detach "$mesa_wt" "$MESA_REV"
    git -C "$proy/PS5_Grapnel" archive "$GRAPNEL_REV" ps5/mesa-patches | tar -x -C "$trabajo"
    # (los parches de Grapnel no traen autor: se aplican al índice y se guardan juntos, no con git am)
    for p in "$trabajo"/ps5/mesa-patches/000*.patch "$repo"/ps5/builder/parches/*.patch; do
        git -C "$mesa_wt" apply --index "$p" || die "no se pudo aplicar $(basename "$p")"
    done
    git -C "$mesa_wt" -c user.name=builder -c user.email=builder@localhost commit -q \
        -m "PS5_Mesa ${MESA_REV:0:11} + Grapnel ps5/mesa-patches + StarFox PS5"
    rev=$(git -C "$mesa_wt" rev-parse HEAD)
    (cd "$vulkan" && run radv env PS5_MESA_REVISION="$rev" MAKEFLAGS=-j"$jobs" bash tools/build-radv.sh release)
    [[ -f $radv_lib ]] || die "RADV no quedó en $radv_lib"
    grep -aq RADV_PS5_WAIT_SLEEP_US "$radv_lib" || die "RADV se armó sin nuestro parche"   # (sin tubería: pipefail)
    echo "$rev" > "$radv_rev_file"
fi
sdk=$deps/ps5-payload-sdk
if [[ $(cat "$sdk/.ps5-sdk-revision" 2> /dev/null) != "$SDK_REV" ]]; then
    note "SDK de payloads del título"
    arbol=$(mktemp -d)
    git -C "$proy/PS5_PayloadSDK" archive "$SDK_REV" | tar -x -C "$arbol"
    run sdk bash "$arbol/platform/tools/setup-sdk.sh" "$sdk" "$SDK_REV" "$deps/descargas"
    rm -rf -- "$arbol"
fi
[[ -x $sdk/bin/prospero-lld ]] || die "el SDK quedó incompleto en $sdk"
for spec in "KhronosGroup/Vulkan-Headers $VK_HEADERS vulkanheaders" "KhronosGroup/SPIRV-Headers $SPIRV_HEADERS spirv-headers" \
            "libsdl-org/SDL release-$SDL_REL sdl3"; do
    read -r gh tag nombre <<< "$spec"
    destino="$deps/$nombre/$tag"
    if [[ ! -d $destino/include ]]; then
        curl -fsSL --retry 5 --proto '=https' -o "$deps/descargas/$nombre-$tag.tar.gz" "https://github.com/$gh/archive/refs/tags/$tag.tar.gz"
        mkdir -p "$destino"
        tar -xzf "$deps/descargas/$nombre-$tag.tar.gz" -C "$destino" --strip-components=1
    fi
done
vk_inc=$deps/vulkanheaders/$VK_HEADERS/include sdl_inc=$deps/sdl3/release-$SDL_REL/include
bc7=$vulkan/.deps/native/bc7enc_rdo/build/bc7enc
[[ -x $bc7 ]] || (cd "$vulkan" && run bc7enc bash tools/setup-asset-dependencies.sh)
note "herramientas listas"
cxx() { PS5_PAYLOAD_SDK="$sdk" sh "$vulkan/tooling/prospero-clang18" "$@"; }

# ------------------------------------------------------------------------------------------------ 3. código del juego
cd "$repo"
if [[ -z $solo_kit ]]; then
step "3/6 tu copia y el código del juego (con el recompilador de este repositorio)"
# el Python y el compilador de este sistema (venv del paso 1), no la carpeta outils/ de los paquetes del PC
export RECOMP_OUTILS_DU_PC=1 RECOMP_SANS_SECOURS=1
"$python" -X utf8 -u recomp/launcher/preparer.py --copie "$copia" --etapes verifier,extraire,images > "$logs/preparer.log" 2>&1 ||
    { grep -E '@erreur|Error|error' "$logs/preparer.log" | tail -5 >&2; die "tu copia no pasó la verificación o la extracción: $logs/preparer.log"; }
note "copia verificada: Star Fox, actualización 2.0.0"
nlotes=$(ls recomp/out/full/*/*.cpp 2> /dev/null | wc -l || true)
if (( nlotes < NLOTES_MIN )) || [[ ! -f recomp/build/full/manifest.txt ]]; then
    note "traduciendo el código ARM64 a C++ (unos minutos)"
    (cd recomp && RECOMP_NUP="$copia" run fullbuild "$python" -X utf8 -u fullbuild.py sdk subsdk0 subsdk1 subsdk2 subsdk3 main \
        -j "$jobs" --solo-cpp)
    nlotes=$(ls recomp/out/full/*/*.cpp | wc -l)
fi
(( nlotes >= NLOTES_MIN )) || die "solo $nlotes archivos de C++ (se esperan más de $NLOTES_MIN)"
note "$nlotes archivos de C++"
# shaders: los paquetes de la romfs y la biblioteca VIPR (los que el juego crea al iniciar), NVN → GLSL → SPIR-V
nspv=$(ls recomp/build/full/shader_cache/*.spv 2> /dev/null | wc -l || true)
if (( nspv < 2380 )); then
    note "traduciendo los shaders del juego (2 a 5 min)"
    (cd recomp && run shaders-extraer "$python" -X utf8 -u shaders/romfs_shaders.py --nup "$copia" --out build/full/shaders)
    (cd recomp && RECOMP_GLSLANG=$(command -v glslangValidator) run shaders-traducir "$python" -X utf8 -u shaders/shaderc.py \
        -j "$(nproc)")
    nspv=$(ls recomp/build/full/shader_cache/*.spv | wc -l)
fi
(( nspv >= 2000 )) || die "solo $nspv shaders traducidos (se esperan 2380): $logs/shaders-traducir.log"
note "$nspv shaders"
fi

# ------------------------------------------------------------------------------------------------ 4. compilación
step "4/6 compilación para PS5 (la primera vez: 25 a 60 min)"
obj=$trabajo/obj
mkdir -p "$obj/runtime" "$obj/juego" "$logs/compilacion"
rt=$repo/recomp/runtime
rt_flags=(-std=c++17 -fno-strict-aliasing -ffp-contract=off -mcx16 -march=znver2 -O2 -g1 -frtti -fexceptions
          -ffunction-sections -fdata-sections -Wno-everything -I "$rt/os/ps5/include" -include "$rt/os/ps5/plat_ps5.h"
          -I "$rt" -I "$rt/os" -I "$vk_inc" -I "$rt/third_party" -I "$sdl_inc" -I "$rt/third_party/imgui"
          "-DIMGUI_USER_CONFIG=<os/menu_imconfig.h>")
juego_flags=(-x c++ -std=c++17 -fno-strict-aliasing -ffp-contract=off -mcx16 -march=znver2 -fwrapv -O2 -g0 -fexceptions
             -ffunction-sections -fdata-sections -w -I "$rt" -include "$rt/clang_compat.h")
export -f cxx
export sdk vulkan obj logs
compilar() {   # fuente objeto log banderas...  (solo si el objeto es más viejo que la fuente)
    local f=$1 o=$2 l=$3
    shift 3
    [[ -f $o && $o -nt $f ]] && return 0
    cxx "$@" -c "$f" -o "$o.tmp" > "$l" 2>&1 && mv "$o.tmp" "$o" || { echo "FALLA $f (log: $l)"; rm -f "$o.tmp"; return 1; }
}
export -f compilar
(cd "$rt" && printf '%s\n' *.cpp os/*.cpp os/ps5/*.cpp os/ps5/*.c third_party/imgui/imgui.cpp third_party/imgui/imgui_draw.cpp \
    third_party/imgui/imgui_tables.cpp third_party/imgui/imgui_widgets.cpp third_party/imgui/backends/imgui_impl_vulkan.cpp) |
    RT="$rt" FL="$(printf '%q ' "${rt_flags[@]}")" xargs -P "$jobs" -I{} bash -c '
        f=$1; n=$(echo "$f" | tr / _); n=${n%.*}
        if [[ $f == *.c ]]; then eval "fl=(-std=c11 -O2 -march=znver2 -ffunction-sections -fdata-sections -Wno-everything)"
        else eval "fl=($FL)"; fi
        compilar "$RT/$f" "$obj/runtime/$n.o" "$logs/compilacion/rt_$n.log" "${fl[@]}"' _ {} |
    tee "$logs/compilacion-runtime.txt" || true   # (un fallo se informa abajo, con su mensaje)
grep -q FALLA "$logs/compilacion-runtime.txt" && die "el runtime no compiló (ver arriba)"
note "runtime: $(ls "$obj"/runtime/*.o | wc -l) objetos"
if [[ -n $solo_kit ]]; then
    step "kit del builder de Windows"
    "$python" "$repo/ps5/builder/hacer_kit.py" --trabajo "$trabajo" --salida "$solo_kit"
    exit 0
fi
# lotes con una función gigante: copia de la fuente con esa función en optnone
for e in "${OPTNONE[@]}"; do
    lote=${e%%:*} fn=${e##*:} m=${lote%%_*}
    src=recomp/out/full/$m/$lote.cpp dst=recomp/out/full/$m/$lote.optnone.cpp
    [[ -f $src ]] || die "no está $src (¿otra versión del juego?)"
    if [[ ! -f $dst || $dst -ot $src ]]; then
        sed "s/^void $fn(CPUState\* ctx) {/__attribute__((optnone, noinline)) void $fn(CPUState* ctx) {/" "$src" > "$dst"
        grep -q "optnone, noinline)) void $fn(" "$dst" || die "no se encontró $fn en $lote"
    fi
done
t0=$SECONDS
ls recomp/out/full/*/*.cpp | grep -v '\.optnone\.cpp$' |
    FL="$(printf '%q ' "${juego_flags[@]}")" OPTNONE_LIST="${OPTNONE[*]}" xargs -P "$jobs" -I{} bash -c '
        f=$1; b=$(basename "$f" .cpp); m=$(basename "$(dirname "$f")"); eval "fl=($FL)"
        for e in $OPTNONE_LIST; do [[ ${e%%:*} == "$b" ]] && f=${f%.cpp}.optnone.cpp; done
        mkdir -p "$obj/juego/$m"
        compilar "$f" "$obj/juego/$m/$b.o" "$logs/compilacion/$b.log" "${fl[@]}"' _ {} |
    tee "$logs/compilacion-juego.txt" || true
grep -q FALLA "$logs/compilacion-juego.txt" && die "hay lotes del juego que no compilaron (ver arriba)"
note "juego: $(ls "$obj"/juego/*/*.o | wc -l) objetos ($(( SECONDS - t0 )) s)"

# ------------------------------------------------------------------------------------------------ 5. eboot
step "5/6 enlace del eboot.bin"
bash "$repo/ps5/builder/enlazar.sh" "$sdk" "$vulkan" "$obj" "$trabajo/enlace" "$repo/ps5/titulo/param.json" > "$logs/enlace.log" 2>&1 ||
    { tail -n 20 "$logs/enlace.log" >&2; die "el enlace falló: $logs/enlace.log"; }
grep -E 'enlazado|memoria flexible' "$logs/enlace.log" | sed 's/^/    /'

# ------------------------------------------------------------------------------------------------ 6. título
step "6/6 carpeta del título"
id=$("$python" -c 'import json,sys; print(json.load(open(sys.argv[1]))["titleId"])' "$repo/ps5/titulo/param.json")
app=$salida/$id
rm -rf "$app"
mkdir -p "$app/sce_sys" "$app/sce_module" "$app/recomp/build/full/shader_cache" "$app/work"
"$vulkan/build/host/ps5-native-tool" self --sign --in "$trabajo/enlace/eboot.elf" --out "$app/eboot.bin" --magic 0x1D3D154F > /dev/null
(cd "$vulkan/runtime" && sha256sum --check --strict --quiet libc.prx.sha256)
cp "$vulkan/runtime/libc.prx" "$app/sce_module/libc.prx"
cp "$repo/ps5/titulo/starfox_env.txt" "$app/starfox_env.txt"
# manifiesto: imágenes en /app0/work, la copia en /data/starfox
awk '$1 == "nup" { print "nup /data/starfox/starfox.nup"; next }
     NF >= 6 && $1 !~ /^#/ && $1 != "romfs" { n = split($0, p, /[\\\/]/); printf "%s %s %s %s %s /app0/work/%s\n", $1, $2, $3, $4, $5, p[n]; next }
     { print }' recomp/build/full/manifest.txt > "$app/recomp/build/full/manifest.txt"
cp work/*.bin "$app/work/"
# shaders: los traducidos de tu copia en el paso 3 (los mismos 2380 que el lanzador oficial)
cp recomp/build/full/shader_cache/*.spv recomp/build/full/shader_cache/*.meta "$app/recomp/build/full/shader_cache/"
cp "$repo/ps5/titulo/recomp.ini" "$app/recomp/build/full/recomp.ini"
# arte y música
"$python" "$repo/ps5/builder/arte.py" --copia "$copia" --personalizar "$personalizar" --generico "$repo/ps5/arte" \
    --bc7 "$bc7" --param "$repo/ps5/titulo/param.json" --sce-sys "$app/sce_sys" > "$logs/arte.log" 2>&1 ||
    { tail -n 20 "$logs/arte.log" >&2; die "el arte del título falló: $logs/arte.log"; }
sed 's/^/    /' "$logs/arte.log"

printf '\n==> LISTO: %s (%s)\n' "$app" "$(du -sh "$app" | cut -f1)"
cat << EOF

  En la PS5 (ver ps5/README.md):
    1. Copia la carpeta $id completa a /data/homebrew/ (queda /data/homebrew/$id).
    2. Copia tu copia del juego (.nup) a /data/starfox/ (cualquier nombre terminado en .nup).
    3. Abre el juego. La primera vez prepara los shaders: 2 a 3 minutos con una barra de avance.

  Recuerda: esta carpeta contiene código y datos de TU copia del juego. Es solo para tu consola; no la compartas.
EOF
