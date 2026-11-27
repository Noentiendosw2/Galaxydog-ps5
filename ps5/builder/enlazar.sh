#!/usr/bin/env bash
# Enlaza el eboot.elf de StarFox Remake PS5 (lo llama construir.sh).
#   bash enlazar.sh <sdk> <PS5_Vulkan> <objetos> <salida> <param.json>
#
# La receta de los ports de Longshot (heydemoura ps5/tools/link.sh): RADV por tools/radv-link.sh de PS5_Vulkan,
# --gc-sections, débiles sin definir fijados a 0, ninguna importación nula, y las funciones de libc propias del port
# (recomp/runtime/os/ps5/libc_ps5.cpp) locales. Comprueba que el ejecutable quepa en la memoria flexible del título.
set -euo pipefail
sdk=$1 vulkan=$2 obj=$3 work=$4 param=$5
archive="$vulkan/.deps/native/radv-release/lib/libvulkan_radeon.ps5.a"
native="$vulkan/tooling/native"
tool="$vulkan/build/host/ps5-native-tool"
flexible_mb=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("kernel", {}).get("flexibleMemorySize", 448 << 20) >> 20)' "$param")
export PS5_CLANG=${PS5_CLANG:-$(command -v clang)}

nrt=$(ls "$obj"/runtime/*.o | wc -l) njg=$(ls "$obj"/juego/*/*.o | wc -l)
echo "objetos: runtime $nrt, juego $njg"
rm -rf "$work"
mkdir -p "$work/obj" "$work/stubs"
cc() { PS5_PAYLOAD_SDK="$sdk" sh "$vulkan/tooling/prospero-clang18" "$@"; }
cc -std=c++20 -O2 -fno-exceptions -fno-rtti -c "$native/app_crt.cpp" -o "$work/obj/app_crt.o"
stub() {
    cc -std=c11 -O2 -fPIC -c "$vulkan/$2" -o "$work/obj/$1_stub.o"
    "$sdk/bin/prospero-lld" --shared -soname "$1.prx" -o "$work/stubs/$1.so" "$work/obj/$1_stub.o"
}
stub libSceAgc vendor/ps5/sdk/stubs/agc_canary_link_stub.c
stub libSceAgcDriver vendor/ps5/sdk/stubs/agc_driver_canary_link_stub.c
ls "$obj"/runtime/*.o "$obj"/juego/*/*.o > "$work/objetos.txt"
printf '{\n    local:\n        timegm;\n        fnmatch;\n        posix_fadvise;\n        strsignal;\n        fork;\n        execl;\n        pathconf;\n};\n' > "$work/local.map"

# shellcheck source=/dev/null
source "$vulkan/tools/radv-link.sh"
radv_link_recipe "$vulkan" "$sdk" "$archive" || exit 2
enlazar() {
    "$sdk/bin/prospero-lld" "${radv_linker_script[@]}" --eh-frame-hdr "${radv_link_flags[@]}" "$@" \
        --version-script "$native/app-symbols.map" --version-script "$work/local.map" --exclude-libs=ALL --gc-sections \
        -e _start -Map="$work/starfox.map" -o "$work/llvm-pie.elf" \
        "$work/obj/app_crt.o" @"$work/objetos.txt" "$work/stubs/libSceAgc.so" "$work/stubs/libSceAgcDriver.so" \
        "${radv_link_inputs[@]}" --as-needed "$sdk"/target/lib/*.so
}
t0=$SECONDS
enlazar
for library in "$sdk"/target/lib/*.so "$work/stubs/libSceAgc.so" "$work/stubs/libSceAgcDriver.so"; do
    case ${library##*/} in libkernel_sys.so | libScePosixForWebKit.so) continue ;; esac
    "$sdk/bin/llvm-nm" -D --defined-only "$library" 2> /dev/null | awk '{ print $NF }'
done | sort -u > "$work/exportados.txt"
"$sdk/bin/llvm-nm" -D --undefined-only "$work/llvm-pie.elf" |
    awk '$1 == "w" || $1 == "v" { sub(/@.*/, "", $2); print $2 }' | sort -u |
    comm -23 - "$work/exportados.txt" | sed 's/.*/--defsym=&=0/' > "$work/debiles.rsp"
[[ ! -s $work/debiles.rsp ]] || enlazar @"$work/debiles.rsp"
echo "enlazado: $(( $(stat -c %s "$work/llvm-pie.elf") >> 20 )) MB en $(( SECONDS - t0 )) s; $(wc -l < "$work/debiles.rsp") débiles fijados a 0"
nulas=$(comm -23 \
    <("$sdk/bin/llvm-nm" -D --undefined-only "$work/llvm-pie.elf" | awk '$1 == "U" { sub(/@.*/, "", $2); print $2 }' | sort -u) \
    "$work/exportados.txt")
[[ -z $nulas ]] || { echo "importaciones que ningún módulo exporta: ${nulas//$'\n'/ }"; exit 1; }
# Los segmentos del ejecutable se cargan en la memoria flexible del título (param.json): si no caben con margen, la
# consola no lo abre (EXECFAIL 12) y puede llegar a apagarse.
seg_mb=$(llvm-readelf -l -W "$work/llvm-pie.elf" | awk '$1 == "LOAD" { s += strtonum($6) } END { printf "%.1f", s / 1048576 }')
libre=$(awk -v f="$flexible_mb" -v s="$seg_mb" 'BEGIN { printf "%.0f", f - s - 5.4 }')
echo "memoria flexible: $flexible_mb MiB, segmentos $seg_mb MiB → ~$libre MiB libres al arrancar"
(( libre >= 128 )) || { echo "EL EJECUTABLE NO CABE en la memoria flexible"; exit 1; }
"$tool" link --in "$work/llvm-pie.elf" --out "$work/eboot.elf" \
    --stub-dir "$sdk/target/lib" --stub "$work/stubs/libSceAgc.so" --stub "$work/stubs/libSceAgcDriver.so" \
    --module-sdk 0x02000009 --companion-sdk 0x08050001 --file-name eboot.elf > "$work/native-tool.log"
echo "eboot.elf listo"
