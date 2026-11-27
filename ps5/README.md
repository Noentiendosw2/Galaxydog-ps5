# StarFox Remake PS5

Port para **PS5 con jailbreak** de [SpaceAnimalsRecomp](https://github.com/SerenityG4K/SpaceAnimalsRecomp), la
recompilación estática de *Star Fox* (Nintendo Switch 2, actualización 2.0.0). El juego corre como una aplicación
nativa de la PS5, armada en **tu** PC a partir de **tu propia copia** del juego.

*English: [README.en.md](README.en.md)*

> **Este repositorio no contiene ningún archivo del juego**: ni código, ni código traducido, ni shaders, ni imágenes,
> ni música, ni claves. Todo lo que el builder produce sale de tu copia y es **solo para tu consola**: no lo
> compartas, no lo subas, no lo distribuyas. Star Fox es © Nintendo. Este es un proyecto de fans, sin relación con
> Nintendo ni con Sony. No se da soporte a la piratería de ninguna forma.

## Cómo anda

- Probado en una **PS5 base (Slim), firmware 13.00**, de principio a fin del juego.
- **60 fps** casi todo el tiempo. En los dos tramos más cargados de Corneria baja por momentos a 38–45 fps y se
  recupera rápido; el resto de los niveles va prácticamente siempre a 60.
- Resolución elegible en el menú del juego: 1080p, **1440p (recomendada)** o 4K.
- Control de la PS5 con vibración, sonido completo, guardado de partida.
- La primera vez que se abre, prepara los gráficos (2 a 3 minutos, con barra de avance). Después abre en segundos.

## Lo que necesitas

**En la PS5:** jailbreak con estos payloads: `kstuff`, `ShadowMountPlus` (el más reciente), `elfldr`, y un modo de
copiar archivos a la consola (USB, `ftpsrv` u otro).

**En el PC:**
- Tu copia de Star Fox (Nintendo Switch 2) con la actualización **2.0.0**, en formato `.nup`.
- Windows 10/11 de 64 bits, unos **12 GB libres** y, mejor, 16 GB de memoria (con menos funciona, más lento).
- El [SpaceAnimalsRecomp oficial](https://github.com/SerenityG4K/SpaceAnimalsRecomp/releases) 1.2.0 para Windows.
- **Galaxydog-PS5-Builder** (el `.zip` de la página *Releases* de este repositorio). No hay que instalar nada más:
  trae su propio Python, su compilador y todo lo de la PS5 ya preparado.

## Paso 1 — arma el juego para PC con el lanzador oficial

Descarga el SpaceAnimalsRecomp oficial, ábrelo y arma el juego con tu copia ("RECOMPILAR EL JUEGO"), como indica su
propio README. Tarda 20 a 35 minutos. Cuando diga *Play*, **ábrelo una vez y ciérralo** (al abrirse crea los últimos
shaders).

Este paso verifica tu copia y traduce los shaders del juego; el builder los toma de esa carpeta.

## Paso 2 — Galaxydog-PS5-Builder.exe

1. Descomprime el `.zip` **completo** en una carpeta (por ejemplo `C:\Galaxydog`). No lo abras desde adentro del `.zip`.
2. Abre **`Galaxydog-PS5-Builder.exe`**. Se abre una ventana negra que va contando cada paso.
3. Elige tu copia (`.nup`) en la ventana que aparece. El builder busca solo la carpeta del SpaceAnimalsRecomp oficial
   (Descargas, Escritorio, Documentos, la raíz de los discos); si no la encuentra, te la pide.
4. Espera. La primera vez tarda entre **20 y 90 minutos** según el PC (23 min en uno de 12 núcleos y 32 GB): verifica tu copia, traduce el código del juego,
   lo compila para la PS5, arma el `eboot.bin` y la carpeta del título.
5. Al final queda la carpeta **`SFRC00002`** junto al `.exe` (y se abre el Explorador ahí).

Si algo falla, el mensaje dice qué pasó y dónde está el detalle (`trabajo\logs`). Corrígelo y vuelve a abrir el `.exe`:
los pasos ya hechos se saltan. Cuando tengas tu `SFRC00002` puedes borrar la carpeta `trabajo` (unos 7 GB).

Sin ventana, desde una terminal:

```powershell
.\Galaxydog-PS5-Builder.exe --copia "C:\ruta\Star Fox [0400E88025B1A000].nup" --oficial "C:\ruta\SpaceAnimalsRecomp-1.2.0"
```

## Paso 3 — a la PS5

1. Copia la carpeta **`SFRC00002`** completa a donde ShadowMount detecte tus juegos.
2. Copia tu copia del juego (`.nup`) a **`/data/starfox/`** (cualquier nombre que termine en `.nup`).
3. Carga los payloads y abre *StarFox Remake PS5*. La primera vez prepara los gráficos: 2 a 3 minutos, con una barra
   de avance. Después abre en segundos.

Si al abrir la consola dice "Ocurrió un error" justo después de copiar archivos nuevos, reiníciala: ShadowMount no
volvió a montar la carpeta.

**La carpeta `SFRC00002` es solo para tu consola.** Lleva el código traducido del juego, sus imágenes y sus shaders,
sacados de tu copia: no se comparte, ni siquiera con alguien que tenga su propia copia. Para eso está el builder: cada
uno arma la suya.

## Menú del juego

**Panel táctil + OPTIONS** abre el menú: resolución, idioma, vibración, mostrar fps y más. Los cambios que necesitan
reiniciar el juego avisan antes de cerrarlo. Tus ajustes se guardan en `/data/starfox/recomp.ini`.

## Personalización: tu ícono, tu fondo y tu música

Por defecto el título usa un arte y una música genéricos, hechos para este proyecto. Si tu copia trae el ícono oficial
en sus metadatos, el builder lo usa como ícono. Para poner los tuyos, deja tus archivos en la carpeta **`personalizar`** que está junto a
`Galaxydog-PS5-Builder.exe` y vuelve a abrir el `.exe` (el resto ya está hecho: tarda unos minutos):

| Archivo | Qué es | Formato |
|---|---|---|
| `icono.png` (o `.jpg`, `.webp`) | el ícono en el menú de la PS5 | cualquier tamaño; se recorta al centro en cuadrado y queda en 512×512 |
| `fondo.png` (o `.jpg`, `.webp`) | el fondo al elegir y al abrir el juego | ideal 16:9 (1920×1080 o 3840×2160); se recorta al centro y queda en 4K |
| `musica.at9` | la música al pararte sobre el juego | **ATRAC9**, 48 kHz, estéreo, hasta ~85 s y 2 MB |

Sobre la música: la PS5 **solo** acepta ATRAC9 (`.at9`). Un `.mp3`, `.wav`, `.ogg` o un `.at3` (ATRAC3plus) no
sirven, aunque se les cambie la extensión. Convierte tu audio con un codificador ATRAC9 (no viene incluido: no es libre)
a **48 kHz**. El builder le agrega solo la marca de repetición (loop) y mide su volumen para que la consola lo nivele
con el de los demás juegos. Consejo: que el final se funda con el comienzo, para que el loop no sea brusco.

Usa solo imágenes y música que tengas derecho a usar. Lo que pongas ahí queda en tu PC y en tu consola: nunca lo subas
a este repositorio.

## Ajustes avanzados

`starfox_env.txt` (en la carpeta del título, o copiado a `/data/starfox/`) admite ajustes de diagnóstico; están
explicados dentro del archivo. Lo normal es no necesitar ninguno.

## En Linux (o WSL), sin el .exe

`ps5/builder/construir.sh` hace lo mismo en Linux x86-64 (Ubuntu 24.04): descarga y compila todas las herramientas
de la PS5 en versiones fijas (la primera vez, 1 a 2 horas). `bash ps5/builder/construir.sh --help` explica sus
opciones; `--solo-kit` arma, sin ninguna copia del juego, el kit que lleva el `.exe`
(`ps5/builder/windows/empaquetar.py` hace el `.zip`).

## Documentación técnica

- [docs/ps5/HISTORIA.md](../docs/ps5/HISTORIA.md): todas las pruebas en la consola, qué funcionó y qué no, el rendimiento.
- [docs/ps5/GUIA_PORTEAR.md](../docs/ps5/GUIA_PORTEAR.md): cómo está armado el port y cómo portar otro juego.

## Créditos y licencias

- **SpaceAnimalsRecomp** — SerenityG4K y colaboradores (GPL-3.0): la recompilación, el runtime y casi todo el trabajo.
- **PS5_Vulkan, PS5_Mesa, PS5_PayloadSDK** — Mihawk-99: RADV en la PS5, la receta de enlace, el SDK.
- **PS5_Grapnel** y los ports de **Longshot** — morpheus302, heydemoura, yeistark y otros: soluciones de memoria,
  pilas, fibras, reloj y estabilidad de la GPU en la consola, y los parches de RADV.
- Este port: cambios en `recomp/runtime/os/ps5/`, `ps5/` y algunos archivos del runtime (marcados `__PROSPERO__`).

Licencia: **GPL-3.0**, como SpaceAnimalsRecomp (ver `LICENSE`). El arte y la música genéricos de `ps5/arte/` son
originales de este proyecto (generados por `generar_arte.py` y `generar_musica.py`) y se distribuyen con la misma
licencia.
