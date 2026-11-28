# StarFox Remake PS5 — historia del port

Bitácora técnica del port de SpaceAnimalsRecomp (Star Fox, Nintendo Switch 2, actualización 2.0.0) a la PS5 con
jailbreak, en orden. Cada prueba en la consola se hizo en una PS5 base (Slim), firmware 13.00, con kstuff,
ShadowMountPlus, elfldr, ftpsrv y klogsrv (el log del kernel se leía desde el PC). Para portar otro juego, ver
[GUIA_PORTEAR.md](GUIA_PORTEAR.md) (también explica cómo está armado el código).

> Todo lo que se cita del juego (código traducido, imágenes, shaders) se armó desde una copia propia y nunca se
> publicó. Este documento no contiene nada del juego.

## Resumen

| | |
|---|---|
| Resultado | El juego completo, de principio a fin, sin cierres (partida de 63 min de una sola vez); 60 fps casi siempre |
| Peor caso | Corneria, tramos con 3.500–4.100 dibujos por imagen: mínimo 38–39 fps, casi siempre 40–45, vuelve a 60 enseguida |
| Resoluciones | 1080p, 1440p, 4K (elegibles desde el menú del juego); la resolución casi no cambia el rendimiento: el freno es la CPU |
| Tamaño | `eboot.bin` ~853 MB; carpeta del título ~1,4 GB (`work/` 323 MB de imágenes del juego, shaders 241 MB) |
| Primer arranque | 2.380 shaders compilados en la consola en ~110 s (pantalla de preparación con barra); después, ~5 s |
| Cambios al recompilador | Base de la memoria invitada `0x7000000000` → `0x1000000000`; opción `--solo-cpp` en `fullbuild.py` |
| Cambios al runtime | Casi todo en `recomp/runtime/os/ps5/`; el resto en `#ifdef __PROSPERO__` (la compilación de PC no los ve) |

## Fase 0 — herramientas

- WSL2 con Ubuntu 24.04. Toolchain de PS5 compilado desde el código, en revisiones fijas: PS5_Vulkan `7f492b4c`,
  PS5_Mesa `0f86253f` (RADV), PS5_PayloadSDK `55a2de04` (Mihawk-99). clang 18.1.3 de Ubuntu.
- Línea base en PC (Ryzen 5 7500F, RX 6600M, 1080p): Corneria, el peor caso, 5,5–8,3 ms de hilo gráfico y ~10 ms de
  GPU por imagen; mínimo 56 fps.

## Fase 1 — "hola mundo" en la consola

Un título mínimo con RADV enlazado: Vulkan 1.4, `PlayStation 5 GPU (RADV NAVI21)`, 12 GB vistos por Vulkan, las 9
extensiones que usa SpaceAnimalsRecomp presentes, mando (scePad), sonido (sceAudioOut), pantalla por `VK_KHR_display`
(3840×2160, 2560×1440, 1920×1080 a **59,94 Hz**), cierre limpio.

Lecciones:
- Los mesh shaders se anuncian pero **cuelgan la GPU** de la PS5 base: no activarlos.
- RADV se presenta como NAVI21 (GFX10.3) pero la PS5 base es GFX10.1: `RADV_DEBUG=nongg`.
- El refresco es 59,94 Hz, no 60.

## Fase 2 — mover la memoria del juego

La PS5 no deja reservar en `0x7000000000` (la base que usa el runtime de PC). La base invitada pasa a `0x1000000000`
(`hos.h` `RECOMP_AS_BASE`, `module.py` `GUEST_BASE`, `memory.cpp`, `nvn_cmd.cpp`, y `fullbuild.py` traduce las
direcciones absolutas de `lots.txt`). Los shaders no dependen de la base. Probado primero en PC: igual que el original.

Estimación para la PS5: ~2,5 µs por dibujo en PC → 14–17 ms con más de 3.000 dibujos en la CPU de la PS5 (justo en el
límite de 16,7 ms). Memoria: 6,0 GB del juego + 4,3 GB de video + ~1 GB de runtime ≈ 11,3 de ~11,9 GB.

## Fase 3 — el runtime para PS5

1. **`plat_ps5.h`**, incluido en cada archivo (`-include`): equivalentes FreeBSD de `gettid`, `MAP_NORESERVE`,
   `MAP_FIXED_NOREPLACE`; `malloc.h` y `sys/sysinfo.h` propios. 27 de 32 archivos compilan.
2. **Mini-SDL3** (`os/ps5/sdl_ps5.cpp`): en vez de reescribir `present.cpp`, `audio_out.cpp` e `input.cpp`, la PS5 les
   da las ~50 funciones de SDL3 que usan (cabeceras oficiales SDL 3.4.20, solo `.h`): DualSense por scePad (botones en
   las posiciones de SDL; **menú: panel táctil + OPTIONS**, porque el botón PS y Create son del sistema), sonido
   flotante → 16 bits → sceAudioOut, ventana = pantalla entera, superficie por `VK_KHR_display`, `dlopen`/`dlsym`
   desde una tabla. Futex con `_umtx_op`. `libc_ps5.cpp`: `timegm`, `fnmatch`, `posix_fadvise`, `strsignal`,
   `pathconf`; `fork`/`execl` fallan (sin procesos hijos).
3. **Memoria, pilas, arranque, cierre** (`memoire_ps5.cpp`, `demarrage_ps5.cpp`), siguiendo a Longshot:
   - la ventana de 64 GB del juego se reserva sin memoria detrás y se respalda con **memoria directa** en bloques de
     64 KB, con permisos de CPU y GPU (el render importa los pools del juego); `mem_commit_lazy` (el montón) se respalda
     al primer acceso, desde el manejador de fallas `SIGSEGV` que el motor ya tenía;
   - pilas de hilos (256 MB) y fibras (64 MB) en rangos de memoria directa que crecen al tocarlos;
   - ajustes desde `starfox_env.txt` (`NOMBRE=valor`); datos del jugador en `/data/starfox/`; `_exit` →
     `sceSystemServiceLoadExec("exit")` (cierre sin reporte de fallo).
4. **Código del juego**: 908 archivos de C++ (3,2 GB), 27 min de compilación, 752 MB de código. Dos funciones gigantes
   (`main_00771`, `main_00830`) hacen caer a clang 18 (código 139) en -O2 y -O1.
5. **Título**: enlace con la receta de PS5_Vulkan (`tools/radv-link.sh`), firma con `ps5-native-tool`, carpeta con la
   disposición del PC (`/app0/recomp/build/full/`, `/app0/work/*.bin`). Las funciones de `libc_ps5.cpp` quedan locales
   al enlazar (un título no exporta nada) y se comprueba que ninguna importación quede sin dueño.

**Estudio de PS5_Grapnel** (morpheus302) antes de probar: fibras en ensamblador (`ucontext` corrompe memoria en la
consola), carpeta de datos en `/data` (ShadowMountPlus reciente la hace visible), `setpriority` anulado, mando tolerante
a 2 s de "desconexión", y **RADV con los 7 parches de Grapnel** (`RADV_PS5_SYNC_CS=1`, `RADV_PS5_LATE_ALLOC=off`).

## Pruebas en la consola

| Prueba | Qué pasó | Causa / corrección |
|---|---|---|
| 1 | `EXECFAIL 12` y **la consola se apagó** | Los segmentos del ejecutable (813 MiB) se cargan en la **memoria flexible** del título (`param.json` `kernel.flexibleMemorySize`, 448 MiB por defecto, máx. 1024). Subida a 1024 MiB (~205 libres). Título nuevo SFRC00002 para que la consola relea `param.json`. El builder se niega a armar un título con menos de 128 MiB libres |
| 2 | Carga, muere al crear el hilo principal del juego ("page not present" en el tope de su pila) | Un hilo nuevo escribe su pila antes de llegar a nuestro código: el tope de cada pila se respalda al crearla (2 MB hilos, 256 KB fibras) |
| 3 | **Pantalla de título**, 60 fps, sonido; al apretar A, `SYSTEM_XO_VIOLATION` en `f_110fc18c80` (lote 830) | Código mal compilado por clang en las 2 funciones gigantes (clang 19 y `-march=x86-64-v3`, igual) |
| 4 | Con esos 2 lotes en -O0, la cinemática corre (vibración incluida); al saltarla, `CreateFiberEx failed` | Las pilas ubicadas por la consola caían en la zona de sus bibliotecas: arena propia de pilas en 160–224 GB |
| 5–6 | Lectura nula cargando el tutorial | (siguiente prueba) |
| 7 | `RECOMP_NO_HOST_LIBC=1` pasa la carga (memmove/memcpy/strcmp de `libc.prx` fallaban: el juego usa las suyas, por defecto en PS5). Luego, un dato del juego relido a cero | `adosser` proyectaba la memoria en el lugar del juego y la ponía a cero *después*: un hilo de carga que ya escribía ahí perdía sus datos. Puesta a cero en una ventana aparte (1 GB en `0x3800000000`) antes de proyectar |
| 8 | **Juego estable**: 23 min, tutorial, Corneria completa, Sector Y | Corneria 41–48 fps en el tramo más cargado (3.120 dibujos), el mismo punto donde el PC baja a ~50 |
| 9 | Ícono, fondo y música; menú (idioma, resolución con aviso de reinicio) | Reloj por **TSC** (~10 ns) en vez de `clock_gettime` (935 ns, llamada al sistema). Las 2 funciones gigantes con `optnone` solo ellas (el resto del lote en -O2). La resolución casi no cuesta: el freno es la CPU |
| 10 | **63 min de partida sin un cierre**, todos los niveles hasta Andross | Medición por segundo (`[mesure]`): juego, traducción de comandos y GPU van en serie por imagen |
| 11 | `RADV_PS5_SYNC_CS=0` casi sin efecto; espera de fin de RADV más fina (100 µs en vez de 1 ms, parche propio) | La traducción de `DrawElements` = 10–11 ms por imagen (~2,9 µs por dibujo, igual que en PC) |
| 12 | Envío por tramos: no ayuda | Etapas por dibujo con TSC: **texturas 4,0 ms**, descriptores 2,5, dibujo 2,2, pipeline 1,0. La caché de enlaces de texturas se invalidaba en cada imagen |
| 13 | Caché de texturas válida entre imágenes | Corneria mín 36,6; texturas 2,16 → 1,51 ms; DrawElements −15 % |
| 14 | No repetir `vkCmdBind*` ya puestos | <50 fps: 28 s (antes 35); DrawElements 7,51 → 6,79 ms |
| 15 | Descriptores por lotes de 64 | Sin cambio medible; push descriptors descartado (ahorraría ~0,3 ms) |
| 16 | Tabla por MB de dirección para buscar imports | Búsqueda 1,25 → 1,10 ms |
| 17 | Versión de enlaces por etapa (no comparar ~5 KB por dibujo), caché de páginas de contadores | **2,26 µs por dibujo** (desde ~3,1), mín Corneria 39 |
| 18 | Versión definitiva: medición apagada, aviso del menú, pantalla de preparación de shaders | "Por lejos la versión más estable": mín 38, normalmente 40–45 en los tramos pesados |
| builder | La carpeta armada por el builder desde cero (WSL) | Igual a la probada salvo 448 bytes del eboot (rutas de compilación incrustadas); probada en la consola |

Notas de esas pruebas:
- **"Ocurrió un error" (0x80940033)** al abrir justo después de copiar archivos nuevos: ShadowMount no volvió a montar
  la carpeta. Se arregla reiniciando la consola.
- La **pantalla de preparación** aparece solo si la preparación es lenta (>3 s y menos de un cuarto hecho). Para volver
  a verla hay que borrar **dos** cachés: `/data/starfox/radv-shader-cache` y `SFRC00002/recomp/build/full/pipelines.cache`
  (la consola escribe esta en la carpeta del título). La barra llega rápido a 99 % y espera los últimos shaders.
- Cambiar el driver (RADV) recompila los 2.380 shaders una vez (~110 s).
- El contador en pantalla promedia distinto que el log: en los tramos pesados mostraba 33–35 cuando el log de 10 s
  decía 40–43.

## Rendimiento: qué funcionó y qué no

| Cambio | Efecto |
|---|---|
| Reloj TSC calibrado contra `CLOCK_MONOTONIC` (método de Grapnel/Mihawk) | Necesario (cada lectura costaba 935 ns); poco efecto en fps |
| `optnone` solo en las 2 funciones gigantes | Recupera -O2 en el resto de sus lotes |
| Caché de enlaces de texturas entre imágenes (`SFX_PS5_LIE_COMPLETE=1` vuelve atrás) | −15 % de traducción |
| No repetir binds (`SFX_PS5_REBIND=1`) | −10 % |
| Versión de enlaces por etapa (`SFX_PS5_SANS_VERSION=1`) | −6 % |
| Tabla de imports por MB (`SFX_PS5_POOL_SCAN=1`), contadores con caché (`SFX_PS5_COMPTEURS=1`) | pequeño |
| Descriptores en lotes de 64 (`SFX_PS5_DESC_UN_A_UN=1`) | ninguno medible (se dejó) |
| `RADV_PS5_SYNC_CS=0` | ninguno (se deja en 1, probado en todo el juego) |
| Espera fina de RADV (parche `0001-radv-ps5-espera-fina.patch`, `RADV_PS5_WAIT_SLEEP_US`) | pequeño |
| Envío parcial (`RECOMP_PARTIAL_SUBMIT`) | ninguno (quitado) |
| Compilar con -Os / -O1 para achicar el eboot | -Os solo −3 %, -O1 lo agranda: no |

Lo que queda: el juego y la traducción de sus comandos gráficos van **en serie** en cada imagen. El siguiente paso
(no hecho) es traducir en otro hilo, en paralelo con el juego.

## El builder

1. **Linux / WSL** (`ps5/builder/construir.sh`): descarga y compila todo en revisiones fijas (PS5_Vulkan, PS5_Mesa +
   los 7 parches de Grapnel + el nuestro, PS5_PayloadSDK, cabeceras), verifica la copia con el `preparer.py` del
   recompilador, traduce (`fullbuild.py --solo-cpp`), compila, enlaza, firma y arma la carpeta. 35 min con las
   herramientas ya bajadas. Arreglos en el camino: los parches de Grapnel no traen autor (`git apply --index` y un
   commit), `grep -q` en tubería bajo `pipefail` da falso fallo, el `preparer` exige la carpeta `outils/` del paquete
   de PC (`RECOMP_OUTILS_DU_PC=1`), meson tomaba `llvm-config-19` si estaba instalado (el builder ahora se niega).
2. **Windows** (`ps5/builder/windows/`): el modelo del builder de Longshot. Un kit sin nada del juego
   (`construir.sh --solo-kit`, `hacer_kit.py`): runtime ya compilado para PS5, RADV, SDK, receta de enlace con rutas
   `{kit}`, clang/ld.lld de **LLVM 18.1.3 oficial para Windows** (mismo código máquina que el clang de Ubuntu: medido),
   `ps5-native-tool.exe` y `bc7enc.exe` compilados con mingw (firma y DDS idénticos byte a byte a los de Linux). Con
   CPython 3.13 portátil y un `.exe` de inicio, en un `.zip`. El C++ que traduce en Windows es idéntico, archivo por
   archivo, al de Linux. El LLVM oficial de Windows reparte registros distinto que el clang de Ubuntu en 9 de los 908
   objetos (funciones gigantes; las 2 con `optnone`, iguales): el eboot difiere en +256 bytes.
3. **Sin el SpaceAnimalsRecomp de PC.** La primera versión del `.exe` tomaba los 2.380 shaders de la carpeta del
   lanzador oficial: 2.308 salen de los paquetes de la romfs, pero 72 los crea el juego al abrirse y el lanzador los
   capturaba abriendo el juego en el PC. Búsqueda: no están tal cual ni comprimidos (zlib/zstd) en los módulos (los
   "hallazgos" iniciales eran coincidencias en relleno de NOPs); sí en **una entrada de `romfs/data.zip`** del contenido
   "patch" (18,7 MB, cabecera `VIPR`): 165 programas, 131 distintos = exactamente los 131 que el juego crea al iniciar
   (72 traducibles + 59 del DLSS). Cada uno: sección de control NVN (`0x98761234`), `ctl[0x30]` = inicio del código
   desde la sección (0xE0 o 0xF8), `ctl[0x38]` = su tamaño. `romfs_shaders.py` los extrae; traducidos dan **2.380
   `.spv` y `.meta` idénticos byte a byte** a los del oficial (y a los de la carpeta probada en la consola), en ~80 s.
   El builder solo necesita el `.nup`. Ventana como la de Longshot Plus (tkinter, `ventana.py`).

## Arte del título y derechos

El repositorio solo trae arte y música **genéricos**, originales del proyecto (`ps5/arte/generar_arte.py`: galaxia con
4 naves; `generar_musica.py`: tema espacial tranquilo de 64 s). Si la copia trae el ícono oficial en sus metadatos
(bloque 3), el builder lo usa; la copia de prueba no lo traía. Cada uno puede poner los suyos en `personalizar/`
(ícono, fondo 16:9, música ATRAC9 48 kHz). Formatos de la consola: `icon0.png` 512×512, `pic0/pic1.dds` 3840×2160
BC7 (bc7enc_rdo + cabecera como texconv), `snd0.at9` ATRAC9 con bloque `smpl` de bucle y ≤ 2 MiB, `loudnessSnd0` en
`param.json`. La PS5 rechaza ATRAC3plus (`.at3`) y 44,1 kHz.
