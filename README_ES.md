# Galaxydog PS5 — StarFox Remake PS5 (`SFRC00002`)

**Star Fox (Nintendo Switch 2) como una aplicación nativa de PlayStation 5, armada en tu PC a partir de tu propia copia
del juego, con un builder de una sola ventana para Windows.**

| | |
|---|---|
| **Juego** | Star Fox — Nintendo Switch 2 · ID del programa **`0400E88025B1A000`** · actualización **2.0.0** (`.nup`) |
| **Título en la PS5** | StarFox Remake PS5 · `SFRC00002` |
| **Probado hasta ahora en** | **PS5 base (Slim), firmware 13.00**, con kstuff, ShadowMountPlus y elfldr. Otros firmwares y la PS5 Pro todavía no se han probado. |

> 🌐 **Language / Idioma:** [English (`README.md`)](README.md) · **Español (`README_ES.md`)**

> [!IMPORTANT]
> **Aquí no hay archivos del juego.** Este repositorio y su builder no contienen código, código traducido, shaders,
> imágenes, música ni claves del juego. Todo lo que el builder produce sale de **tu propia copia** y es **solo para tu
> consola**: nunca compartas, subas ni distribuyas la carpeta `SFRC00002`, ni siquiera con alguien que tenga el juego
> (puede armar la suya). Star Fox es © Nintendo. Es un proyecto de fans no oficial, sin relación con Nintendo ni Sony,
> y no se da soporte a la piratería de ninguna forma.

> [!NOTE]
> **Hecho con IA, como el proyecto que porta.** El port para PS5, su builder y estos documentos los escribió una IA
> (Claude de Anthropic, mediante Claude Code), dirigida y probada en una consola real por una persona. El proyecto de
> PC en que se basa, [SpaceAnimalsRecomp](https://github.com/SerenityG4K/SpaceAnimalsRecomp), se hizo igual.

---

## Créditos y agradecimientos

* **[SerenityG4K](https://github.com/SerenityG4K) — [SpaceAnimalsRecomp](https://github.com/SerenityG4K/SpaceAnimalsRecomp):**
  la recompilación estática de Star Fox, su runtime (NVN sobre Vulkan) y el traductor de shaders. Casi todo el trabajo.
* **[Mihawk-99](https://github.com/mihawk-99):** RADV (el driver Vulkan de Mesa) en la PS5, la receta de enlace y las
  herramientas del ejecutable de la consola ([PS5_Vulkan](https://github.com/mihawk-99/PS5_Vulkan),
  [PS5_Mesa](https://github.com/mihawk-99/PS5_Mesa), [PS5_PayloadSDK](https://github.com/mihawk-99/PS5_PayloadSDK)).
* **[morpheus302](https://github.com/morpheus302) — [PS5_Grapnel](https://github.com/morpheus302/PS5_Grapnel)** y los
  ports de Longshot para PS5 (**[heydemoura](https://github.com/heydemoura/PS5_Longshot)**,
  **[yeistark](https://github.com/yeistark/Longshot_ps5)** y otros): memoria, pilas, fibras, reloj y estabilidad de la
  GPU en la consola, los parches de RADV, y el modelo de builder que sigue este.

La lista completa está en [Referencias](#referencias).

---

## Qué esperar

Probado en una **PS5 base (Slim), firmware 13.00**, el juego completo de principio a fin (una partida de 63 minutos
seguidos sin un solo cierre).

| | |
|---|---|
| **Resolución** | 1080p, **1440p (recomendada)** o 4K, desde el menú del juego. |
| **Controles** | DualSense con vibración. Sonido completo, guardado y carga, todos los idiomas del juego. |
| **Primer arranque** | La consola prepara los gráficos una vez: **2 a 3 minutos**, con barra de avance ("Relax, ..."). Después abre en segundos. |
| **Consolas** | PS5 base (Fat y Slim). La Pro todavía no está probada. |

**Rendimiento por resolución** (PS5 base, contador de fps en pantalla; la ruta completa del juego se jugó una vez de
principio a fin, sin un solo cierre):

| Resolución | A 60 fps | Bajones puntuales en zonas de alta carga |
|---|---|---|
| **1080p** | 90–95 % del juego | entre 50 y 55 fps |
| **1440p (2K)** | 80–85 % del juego | entre 40 y 45 fps |
| **2160p (4K)** | 70–75 % del juego | entre 30 y 35 fps |

**Zonas de alta carga detectadas** (en la ruta completa; puede haber más): **Corneria** (sus dos tramos más cargados,
los arcos sobre el agua), **Sector X**, **Titania** y **Venom**. El resto de los niveles va prácticamente siempre a 60.
Los bajones duran pocos segundos y se recuperan solos. El límite es el procesador (el juego y la traducción de sus
órdenes gráficas van uno tras otro).

---

## Instalar y jugar

El juego no se distribuye listo para jugar. El título se arma **en tu computador, a partir de tu propia copia**, con
**Galaxydog PS5 Builder**, y luego se copia a la consola.

### Descarga el builder

En la [página de Releases](../../releases/latest) de este repositorio:

| Tu computador | Archivo |
|---|---|
| **Windows 10/11 (x64)** | `Galaxydog-PS5-Builder-<versión>-windows-x64.zip` — una carpeta portátil, sin instalador (~200 MB, ~650 MB descomprimido) |
| **Linux (x64)** | sin paquete: se arma desde el código con `ps5/builder/construir.sh` ([abajo](#armar-desde-el-código)) |

Cada archivo trae al lado su `.sha256`.

### Lo que necesitas

**Tu copia del juego:** Star Fox (Nintendo Switch 2), programa `0400E88025B1A000`, **actualización 2.0.0**, en un
archivo `.nup`. Otras versiones no sirven. El mismo archivo se usa dos veces: el builder lee el juego desde él en tu
computador, y la consola lee los datos del juego desde él mientras juegas.

**Una PlayStation 5 que corra homebrew:** con jailbreak y los payloads **`kstuff`**, **`ShadowMountPlus`** (la versión
más reciente) y **`elfldr`**, y una forma de copiarle archivos (USB, `ftpsrv` u otro servidor FTP). Este repositorio
no explica cómo prepararla.

**Un computador para armarlo:**

| | |
|---|---|
| **Sistema** | Windows 10 u 11 de 64 bits. |
| **Memoria** | 16 GB recomendados; con menos funciona, más lento (compila menos archivos a la vez). |
| **Disco** | Unos 12 GB libres donde esté el builder (7 GB son sus archivos de trabajo, que puedes borrar después). |
| **Tiempo** | Depende mucho del PC. Unos **25 minutos en un PC de escritorio moderno** (Ryzen 5 7500F, 32 GB: 7 archivos compilados a la vez). **3 horas o más en un notebook de bajo consumo** (Ryzen 5 5500U, 12 GB: 2–3 a la vez, y su procesador de 15 W baja la velocidad cuando trabajan todos los núcleos). Enchufado, en máximo rendimiento y con los demás programas cerrados, va más rápido. |
| **Internet** | Solo para descargar el builder. El armado no descarga nada. |

El builder trae su propio compilador (LLVM 18), Python, compilador de shaders y las partes del título ya preparadas:
**no hay que instalar nada más**, y no necesitas la versión de PC de SpaceAnimalsRecomp.

### Arma el título

1. **Descomprime el zip completo** en una carpeta (por ejemplo `C:\Galaxydog`). No separes nada: el programa necesita
   lo que tiene al lado.
2. **Abre `Galaxydog-PS5-Builder.exe`.** Windows puede mostrar *"Windows protegió su PC"*: el programa no tiene firma
   digital. Toca **Más información → Ejecutar de todas formas**.
3. **Tu copia (.nup):** elige tu copia.
4. **Crear la carpeta en:** elige dónde crear la carpeta del título (por defecto, junto a tu copia).
5. Aprieta **Armar**. La ventana marca sus siete pasos y muestra una barra de avance; **Mostrar el registro** muestra
   el detalle.

| Paso | Qué hace |
|---|---|
| 1. Este PC | memoria, disco, cuántos archivos compilar a la vez |
| 2. Tu copia | comprueba que sea Star Fox 2.0.0 y extrae el programa del juego |
| 3. El código del juego | traduce el código ARM64 a C++ (~900 archivos, unos 2 minutos) |
| 4. Los shaders | saca de tu copia los 2.380 shaders del juego y los traduce a SPIR-V (1 a 2 minutos) |
| 5. Compilar para la PS5 | el paso largo (unos 20 minutos en un PC de escritorio moderno, horas en un notebook de bajo consumo) |
| 6. El eboot | enlaza y revisa el ejecutable de la consola |
| 7. La carpeta del título | lo firma y arma `SFRC00002` con tu ícono, fondo y música |

Al terminar se abre la carpeta con **`SFRC00002`**. Si algo falla, la ventana dice qué pasó; corrígelo y vuelve a
apretar **Armar**: los pasos ya hechos se saltan.

### A la consola

1. Copia la carpeta **`SFRC00002`** completa a **`/data/homebrew/`**, para que quede **`/data/homebrew/SFRC00002`**,
   con `eboot.bin` directamente adentro (ShadowMountPlus la monta desde ahí).
2. Copia tu copia del juego a **`/data/starfox/`** (cualquier nombre que termine en `.nup`; crea la carpeta si no
   existe).
3. Abre **StarFox Remake PS5** desde el inicio. La primera vez prepara los gráficos (2 a 3 minutos).

```text
/data/
├── homebrew/
│   └── SFRC00002/                    <-- ★ la carpeta que arma el builder, copiada completa
│       ├── eboot.bin                 <-- el juego, compilado para la PS5
│       ├── sce_sys/                  <-- ícono, fondo, música, param.json
│       ├── sce_module/libc.prx
│       ├── work/                     <-- las imágenes del programa del juego (de tu copia)
│       ├── recomp/build/full/        <-- shaders (shader_cache/), manifiesto, ajustes por defecto
│       └── starfox_env.txt           <-- plantilla de ajustes avanzados
└── starfox/                          <-- la creas tú; el título guarda aquí sus datos
    ├── Star Fox [0400E88025B1A000].nup   <-- ★ tu copia (cualquier nombre terminado en .nup)
    ├── recomp.ini                    <-- tus ajustes del menú (se crea en el primer arranque)
    ├── SpaceAnimalsRecomp/save/      <-- ★ tus partidas (¡respáldalas!)
    ├── radv-shader-cache/            <-- los gráficos preparados la primera vez (se puede borrar)
    ├── starfox_env.txt               <-- ajustes avanzados opcionales (ver abajo)
    └── recomp_run.log                <-- lo que el título anotó de su última ejecución
```

Si al abrirlo la consola dice **"Ocurrió un error"** justo después de copiar archivos nuevos, reiníciala:
ShadowMountPlus no volvió a montar la carpeta.

### Actualizar

Arma de nuevo con el builder nuevo y copia la `SFRC00002` nueva encima de la anterior. Tus partidas y ajustes están en
`/data/starfox/` y se conservan.

---

## Personalización: tu ícono, tu fondo y tu música

**Por defecto el título usa un arte y una música genéricos, hechos para este proyecto** (una galaxia con cuatro naves y
un tema espacial tranquilo), porque el arte y la música del juego tienen derechos de autor y no se pueden incluir. Si
tu copia trae el ícono oficial en sus metadatos, el builder lo usa. Para poner los tuyos, deja tus archivos en la
carpeta **`personalizar`**, junto a `Galaxydog-PS5-Builder.exe`, y aprieta **Armar** otra vez (solo se rehace el
último paso: unos minutos):

| Archivo (en `personalizar\`) | Qué es | Formato |
|---|---|---|
| `icono.png` (o `.jpg`, `.webp`) | el ícono en el inicio de la PS5 | cualquier tamaño; se recorta al centro en cuadrado y queda en 512×512 |
| `fondo.png` (o `.jpg`, `.webp`) | el fondo al elegir el juego y mientras abre | ideal 16:9 (1920×1080 o 3840×2160); se recorta al centro y queda en 4K (DDS BC7) |
| `musica.at9` | la música al pararte sobre el juego | **ATRAC9**, 48 kHz, estéreo, hasta ~85 s y 2 MB |

Sobre la música: la PS5 **solo** acepta ATRAC9 (`.at9`). Un `.mp3`, `.wav`, `.ogg` o un `.at3` (ATRAC3plus) no
sirven, aunque les cambies la extensión, y 44,1 kHz tampoco. Convierte tu audio con un codificador ATRAC9 a **48 kHz**
(no viene incluido: no es libre). El builder le agrega solo la marca de repetición (loop). Consejo: que el final se
funda con el comienzo, para que el loop no sea brusco.

La consola guarda en caché el ícono, el fondo y la música: si los cambias, pueden seguir saliendo los anteriores hasta
que reinicies la consola. Usa solo imágenes y música que tengas derecho a usar, y nunca las subas aquí.

---

## Menú del juego

**Panel táctil + OPTIONS** abre el menú (el botón PS y Create son del sistema): resolución, idioma, vibración, mostrar
fps y más. Los cambios que necesitan reiniciar lo avisan y cierran el juego; ábrelo de nuevo. Los ajustes se guardan en
`/data/starfox/recomp.ini`.

## Ajustes avanzados

`starfox_env.txt` (en la carpeta del título, o una copia en `/data/starfox/`, que sobrevive a las actualizaciones)
admite ajustes de diagnóstico, explicados dentro del archivo: medición de rendimiento por segundo
(`SFX_PS5_MESURE=1`) e interruptores que apagan cada optimización. Lo normal es no necesitar ninguno.

## Si algo falla

- **El armado se detiene con un mensaje:** léelo, corrige lo que dice y aprieta **Armar** de nuevo. El registro
  completo está en la carpeta `trabajo\logs` del builder.
- **"tu copia no pasó la verificación":** el archivo no es Star Fox con la actualización 2.0.0, o no es un `.nup`.
- **"no hay espacio" / una compilación se detiene sin razón clara:** libera espacio, cierra otros programas (memoria)
  y arma de nuevo.
- **Windows avisa al abrir el builder:** no tiene firma digital (Más información → Ejecutar de todas formas). Algunos
  antivirus también preguntan por el compilador: es el `clang.exe` oficial de LLVM.
- **"Ocurrió un error" (0x80940033) en la consola:** reiníciala después de copiar archivos nuevos.
- **Sigue saliendo el ícono o la música anterior:** la consola los tiene en caché; reiníciala.
- **Sin la ventana:** `Galaxydog-PS5-Builder.exe --cli --copia "<tu copia>.nup" [--salida "<carpeta>"]`.

---

## Cómo funciona

El código ARM64 del juego lo traduce a C++ el recompilador de SpaceAnimalsRecomp, y se compila para el procesador de
la PS5 (Zen 2) con clang 18. La API gráfica de la Switch 2 (NVN) corre sobre Vulkan, que en la PS5 es RADV, el driver
de AMD de Mesa, enlazado dentro del ejecutable. Una capa delgada para PS5 (`recomp/runtime/os/ps5/`) le da al runtime
lo que le daban Windows o Linux: memoria, hilos, fibras, reloj, control, sonido y pantalla. Los 2.380 shaders del
juego se traducen a SPIR-V en el PC y la consola los compila para su tarjeta en el primer arranque.

- **[docs/ps5/HISTORIA.md](docs/ps5/HISTORIA.md)** — la historia completa: cada prueba en la consola, qué funcionó y qué no, el rendimiento.
- **[docs/ps5/GUIA_PORTEAR.md](docs/ps5/GUIA_PORTEAR.md)** — cómo está armado el port y cómo portar otro juego.
- **[docs/ps5/LESSONS.md](docs/ps5/LESSONS.md)** — lo aprendido, en inglés, para quien porte otro juego recompilado de Switch / Switch 2 a la PS5.

## Armar desde el código

En Linux x86-64 (Ubuntu 24.04; WSL2 sirve), desde un clon de la rama `ps5` de este repositorio:

```bash
sudo bash ps5/builder/construir.sh --instalar-paquetes                      # una vez
bash ps5/builder/construir.sh --copia "<tu copia>.nup"                      # la carpeta del título, en ./salida
bash ps5/builder/construir.sh --solo-kit <carpeta>                          # sin juego: el kit del builder de Windows
python3 ps5/builder/windows/empaquetar.py --kit <carpeta>                   # el zip del builder de Windows
```

`construir.sh` descarga y compila todas las herramientas de la PS5 en revisiones fijas (1 a 2 horas la primera vez) y
luego hace lo mismo que el builder de Windows. `bash ps5/builder/construir.sh --help` explica sus opciones.

---

## Referencias

| Proyecto | Para qué se usó |
|---|---|
| [SerenityG4K/SpaceAnimalsRecomp](https://github.com/SerenityG4K/SpaceAnimalsRecomp) | el recompilador, el runtime y el traductor de shaders de los que este port es un fork (su propio README: [README.SpaceAnimalsRecomp.md](README.SpaceAnimalsRecomp.md)) |
| [mihawk-99/PS5_Vulkan](https://github.com/mihawk-99/PS5_Vulkan) | receta de enlace de RADV, `ps5-native-tool` (enlace y firma), `libc.prx`, el clang para PS5, `bc7enc_rdo` |
| [mihawk-99/PS5_Mesa](https://github.com/mihawk-99/PS5_Mesa) | Mesa / RADV para la PS5 |
| [mihawk-99/PS5_PayloadSDK](https://github.com/mihawk-99/PS5_PayloadSDK), [ps5-payload-dev/sdk](https://github.com/ps5-payload-dev/sdk) | el SDK de la PS5 (cabeceras, bibliotecas, enlazador) |
| [morpheus302/PS5_Grapnel](https://github.com/morpheus302/PS5_Grapnel) | 7 parches de estabilidad de RADV, fibras en ensamblador, lecciones de memoria y pilas |
| [heydemoura/PS5_Longshot](https://github.com/heydemoura/PS5_Longshot), [yeistark/Longshot_ps5](https://github.com/yeistark/Longshot_ps5) | el modelo de builder portátil (kit, Python y LLVM incluidos, lanzador), la capa de memoria de PS5 |
| [llvm/llvm-project](https://github.com/llvm/llvm-project) 18.1.3 | clang y ld.lld, en Linux y Windows |
| [KhronosGroup/glslang](https://github.com/KhronosGroup/glslang) 16.6.0 | GLSL → SPIR-V |
| [astral-sh/python-build-standalone](https://github.com/astral-sh/python-build-standalone) | el Python portátil del builder |
| [richgel999/bc7enc_rdo](https://github.com/richgel999/bc7enc_rdo) | la codificación BC7 de la imagen de fondo |
| [libsdl-org/SDL](https://github.com/libsdl-org/SDL) 3.4 (solo cabeceras), [Dear ImGui](https://github.com/ocornut/imgui), [zlib](https://github.com/madler/zlib) | la interfaz de control/sonido del runtime, el menú del juego, compresión |

## Licencia

**GPL-3.0**, como SpaceAnimalsRecomp ([LICENSE](LICENSE)). Los cambios del port para PS5 están en
`recomp/runtime/os/ps5/`, `ps5/`, `docs/ps5/` y algunos archivos del runtime (marcados `__PROSPERO__`). El arte y la
música genéricos de `ps5/arte/` son originales de este proyecto (los generan `generar_arte.py` y `generar_musica.py`)
y se distribuyen con la misma licencia. Las partes de terceros conservan sus licencias (las lleva el `kit/` del
builder).

Star Fox es una marca de Nintendo. PlayStation es una marca de Sony Interactive Entertainment. Este proyecto no tiene
relación con ninguna de las dos ni su respaldo.
