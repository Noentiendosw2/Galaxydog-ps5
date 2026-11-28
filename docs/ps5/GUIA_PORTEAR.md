# Guía: cómo está hecho este port y cómo portar otro juego

Para quien quiera continuar este port (forks), portar otra recompilación de Switch / Switch 2 a la PS5, o pedírselo
a una IA. La historia de las pruebas, con qué funcionó y qué no, está en [HISTORIA.md](HISTORIA.md).

## 1. Cómo está armado

```
copia del juego (.nup) ──► preparer.py: verifica y extrae ──► fullbuild.py --solo-cpp: ARM64 → C++ (908 archivos)
                                                                     │
runtime de SpaceAnimalsRecomp (recomp/runtime) ──┐                   ▼
  + capa PS5 (recomp/runtime/os/ps5)             ├──► clang 18, -target x86_64-sie-ps5 ──► ld.lld (receta RADV de
RADV (PS5_Mesa + parches) ───────────────────────┘                                          PS5_Vulkan) ──► ps5-native-tool
                                                                                                           (link + firma)
                                                                                                               │
copia ──► romfs_shaders.py (paquetes + biblioteca VIPR) ──► shaderc.py + glslang: 2380 SPIR-V ─┐            │
work/*.bin (imágenes del juego) + sce_sys (arte) ───────────────────────────────────────────────┴► carpeta SFRC00002
```

- **Los shaders** se traducen en el PC (el traductor de SpaceAnimalsRecomp es Python + glslang; no corre en la consola)
  y la PS5 los compila para su tarjeta la primera vez (~110 s). Los 131 que el juego crea al iniciar no están en los
  paquetes de shaders: están en una biblioteca `VIPR` de `romfs/data.zip` (ver HISTORIA.md). Longshot, en cambio,
  lleva el traductor de suyu dentro del ejecutable y traduce en la consola.

- **El juego** se traduce igual que en PC (el mismo recompilador, con la base de memoria cambiada) y se compila para la
  PS5 con las mismas opciones que en PC (`-O2 -march=znver2`: la CPU de la PS5 es Zen 2).
- **El render** es el de PC: NVN (la API de la Switch) traducido a Vulkan. En la PS5, Vulkan lo da **RADV** (el driver
  de AMD de Mesa) enlazado dentro del ejecutable, gracias a PS5_Vulkan / PS5_Mesa de Mihawk-99.
- **El sistema** (ventana, mando, sonido, hilos, memoria) lo da `recomp/runtime/os/ps5/`; el runtime de PC casi no se
  tocó: lo que cambia está en `#ifdef __PROSPERO__`.

## 2. Los archivos del port

| Archivo | Qué hace |
|---|---|
| `os/ps5/plat_ps5.h` | Se incluye en cada archivo del runtime: lo que difiere de Linux en FreeBSD/PS5 |
| `os/ps5/include/` | Cabeceras de Linux que la PS5 no tiene (`malloc.h`, `sys/sysinfo.h`, `linux/futex.h`) |
| `os/ps5/sdl_ps5.cpp` | Mini-SDL3: las ~50 funciones de SDL3 que usa el runtime, hechas con scePad, sceAudioOut y `VK_KHR_display` |
| `os/ps5/platform.c/.h` | Mando DualSense (scePad), de Mihawk-99 (MIT) |
| `os/ps5/memoire_ps5.cpp` | La memoria del juego: ventana de 64 GB respaldada con memoria directa (CPU+GPU), al primer acceso; pilas en una arena propia; puesta a cero en una ventana aparte |
| `os/ps5/fibre_ps5.*` | Fibras en ensamblador (de Grapnel): `ucontext` no sirve en la consola |
| `os/ps5/horloge_ps5.cpp` | Reloj por TSC calibrado (una llamada al sistema cuesta ~1 µs) |
| `os/ps5/libc_ps5.cpp` | Funciones de libc que faltan en la consola (quedan locales al enlazar) |
| `os/ps5/demarrage_ps5.cpp` | Arranque: lee `starfox_env.txt`, ubica la copia en `/data/starfox`, valores por defecto (`RADV_DEBUG=nongg`, `RECOMP_NO_HOST_LIBC=1`…) |
| `host_main.cpp`, `kernel.cpp`, `memory.cpp`, `runtime.cpp` | Manejador de fallas, futex, memoria y reloj en `#ifdef __PROSPERO__` |
| `vk_render.cpp`, `nvn_gpu.cpp`, `nvn_exec.cpp` | Optimizaciones de la traducción de comandos (cada una con su interruptor `SFX_PS5_*`, ver `ps5/titulo/starfox_env.txt`), pantalla de preparación de shaders |
| `menu.cpp`, `settings.cpp` | Menú en la PS5 (panel táctil + OPTIONS), ajustes en `/data/starfox/recomp.ini`, resolución → modo de pantalla, aviso de reinicio |
| `recomp/fullbuild.py` | `--solo-cpp`: escribe el C++ sin compilarlo para PC |
| `ps5/builder/` | Los builders (Linux: `construir.sh`; Windows: `windows/`), el enlace (`enlazar.sh`), el arte (`arte.py`), el parche de RADV |
| `ps5/titulo/` | `param.json` (id SFRC00002, memoria flexible 1024 MiB) y `starfox_env.txt` |

## 3. Reglas de la consola aprendidas a la fuerza

1. **Memoria flexible**: los segmentos del ejecutable se cargan ahí. Si no caben con margen (~128 MiB), `EXECFAIL 12` y
   la consola puede **apagarse**. Máximo 1024 MiB (`param.json` `kernel.flexibleMemorySize`); cada MiB sale de la
   memoria directa del juego. Un juego traducido pesa ~3 veces su binario ARM.
2. Cambiar `param.json` de un título ya registrado puede no releerse: usar un **id de título nuevo**.
3. **Pilas**: un hilo nuevo escribe su pila antes de tu código: respaldar el tope al crearla. Las pilas que ubica la
   consola pueden caer sobre sus bibliotecas: usar una arena propia.
4. **Memoria compartida entre hilos**: nunca dejar accesible una zona antes de ponerla a cero.
5. Las funciones de `libc.prx` de la consola (memcpy, memmove, strcmp) fallaron con el juego: usar las propias.
6. clang 18 compila mal funciones gigantes generadas (miles de bloques): `optnone` solo en ellas.
7. RADV: `RADV_DEBUG=nongg` en la PS5 base; nada de mesh shaders; los parches de Grapnel para estabilidad.
8. El refresco es 59,94 Hz. Mando: el botón PS y Create son del sistema.
9. Las llamadas al sistema son caras (~1 µs): leer el reloj por TSC.
10. ShadowMount: tras copiar archivos nuevos, "Ocurrió un error" (0x80940033) se arregla reiniciando la consola.

## 4. Para portar otra recompilación

1. **Toolchain** en revisiones fijas: las de `construir.sh` (PS5_Vulkan, PS5_Mesa, PS5_PayloadSDK, PS5_Grapnel).
   Hacer primero un "hola mundo" con RADV (Fase 1 de HISTORIA.md) para confirmar consola + payloads.
2. **Base de memoria**: buscar dónde el recompilador fija la dirección del espacio invitado y moverla a una zona que
   la PS5 deje reservar (aquí `0x1000000000`, 64 GB). Probar primero en PC.
3. **Runtime**: compilar el runtime de PC con el clang de PS5 (`plat_ps5.h` incluido en cada archivo) y resolver uno a
   uno los archivos que fallen. Si el runtime usa SDL, imitar SDL (como `sdl_ps5.cpp`) en vez de reescribirlo.
4. **Memoria y pilas**: copiar `memoire_ps5.cpp` y `fibre_ps5.*`; ajustar a cómo el runtime pide memoria.
5. **Enlace**: `enlazar.sh` (receta de PS5_Vulkan, débiles a 0, ninguna importación nula, chequeo de memoria flexible).
6. **Probar con klog** (klogsrv): cada falla trae dirección y `rip`; con el `.map` del enlace se ubica la función.
7. **Shaders creados en ejecución**: abrir una vez la versión de PC con el vaciado de shaders activo y pasar la carpeta
   de vaciados a `recomp/shaders/buscar_shaders.py`: dice en qué entradas de la romfs están (en Star Fox, una
   biblioteca `VIPR`) y con qué cabecera, para enseñarle ese formato al extractor. Así el builder no necesita abrir el
   juego.
8. **Medir antes de optimizar**: `SFX_PS5_MESURE=1` muestra por segundo qué espera a qué. En este port el freno fue
   la traducción de comandos gráficos en la CPU.

## 5. Para una IA que continúe el trabajo

- El repositorio no tiene ningún archivo del juego, y así debe seguir: nada de código traducido, shaders, imágenes,
  música, claves ni lo que genere el builder.
- La rama es `ps5`. Los comentarios del runtime original están en francés; los del port, en español.
- Antes de cambiar el runtime, compilar en PC (la compilación de PC no debe cambiar) y probar en la consola; cada
  optimización lleva un interruptor `SFX_PS5_*` para volver atrás.
- Pendiente con más potencial: traducir los comandos gráficos en otro hilo, en paralelo con el juego
  (HISTORIA.md, "Rendimiento").
