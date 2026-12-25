# Ayuda: del mapa a Richard Burns Rally

Este programa genera un tramo de rally a partir de un mapa satelital y lo exporta para continuarlo en
**Blender** y, desde ahí, llevarlo a **Richard Burns Rally (RBR)** con el addon *RBR Track Exporter*.

```
Simulador / Exportador (navegador)  →  .zip  →  Blender (script + addon)  →  archivos de RBR  →  carpeta del juego
```

Qué se verificó y qué no está al final (sección 6).

## 1. Qué archivo usar

| Archivo | Para qué |
|---|---|
| `exportador-circuito-rbr.html` | Solo genera y exporta. Botón **Generar y exportar**. Sin conducción. |
| `rbr-track-editor-*.html` | El simulador completo. Botón **📦 Exportar** (en pantalla o en la pausa) con el tramo cargado. |

Se abren con doble clic en Chrome o Edge. Hace falta internet para el mapa real; hay un mapa demo sin conexión.

## 2. Generar y exportar el tramo

1. **Crear tramo** → elegí *Mapa real* (o *Demo sin conexión*).
2. Buscá el lugar y marcá los puntos del camino sobre el mapa. El primero es la largada y el último la llegada.
   Cada nodo tiene su perfil (curvatura, bombeo, peralte, cunetas); los valores por defecto ya están cargados.
3. **Generar y exportar** (en el simulador: generar, y después **📦 Exportar** y elegir las opciones).
4. Se descarga `circuito_AAAA-MM-DD_blender_rbr.zip`.

Opciones de exportación (en el simulador): resolución de malla (automática ≈ 300 mil vértices; 1–8 m),
tamaño de textura (hasta 4096), árboles de referencia y casas.

Contenido del zip (carpeta `tramo/`):

| Archivo | Descripción |
|---|---|
| `stage.json` | Límites, driveline, posición del auto, eventos y avisos. |
| `terreno_alturas.f32` | Alturas del terreno (float32), con el camino tallado. |
| `textura_suelo.png` | Foto satelital mejorada, tamaño potencia de 2. |
| `superficies_color.png` | Mapa de superficies por color (guía). |
| `camino.json` | Cinta del camino en alta resolución. |
| `casas.json`, `arboles.csv` | Referencias de casas y árboles. |
| `importar_en_blender.py` | Script que arma todo en Blender. |

Coordenadas: X este, Y norte, Z arriba, en metros. El origen es el centro del área.

<!--ZUI-MD-BEGIN-->
### Zonas y entorno

En el editor, el panel **Zonas y entorno** permite: Construcciones *Automático* / *Sin construcciones*; Vegetación *Automática* / *Manual (zonas)*; y dibujar polígonos (**+ Zona de vegetación**, **+ Zona de terreno**, modo **Zonas** del mapa) con especie, tamaño, variación y densidad, o tipo de suelo, rugosidad y *zona rocosa* (textura de piedra y mucha rugosidad). Doble clic o clic en el primer vértice cierra la zona; Supr/Retroceso borra el último vértice; Esc cancela. Se guarda con la pista y se aplica al conducir y al exportar. Detalle en [ayuda web](ayuda.html#ed-zonas).
<!--ZUI-MD-END-->

## 3. Preparar Blender (una sola vez)

1. Instalá Blender. El script se probó en **Blender 5.2**; el addon de RBR figura para 3.1/3.2, pero en 5.2 también
   se instaló y exportó en las pruebas. Si algo del addon falla en tu versión, usá 3.2.
2. Instalá el addon **RBR Track Exporter** (richardburnsrally.github.io/blender-track-exporter). Blender en inglés.
3. En **Edit → Preferences → Add-ons → RBR Track Exporter**, agregá una *Export Directory*: la carpeta
   `Maps` de tu RBR (o el subdirectorio que use tu instalación de RSF).

## 4. Importar el tramo en Blender

1. Descomprimí el zip. Dentro queda la carpeta `tramo` con `stage.json`.
2. En Blender: pestaña **Scripting** → **Open** → `importar_en_blender.py` → **Run Script**.
   Si no encuentra `stage.json`, escribí la ruta de la carpeta `tramo` en la línea `CARPETA = ""` y corré de nuevo.
3. Se crea la colección `Tramo_<nombre>`:

| Objeto | Qué es |
|---|---|
| `GeomBlock_*` | El terreno en bloques de ~200 m, con material RBR (Geom Block cercano, con colisión) y la textura. |
| `camino` | Cinta del camino de alta resolución (2 cm sobre el terreno). |
| `Driveline` | Curva Bezier del eje, con 50 m extra antes de largar y 150 m después de llegar. |
| `CarLocation` | Dónde arranca el auto (8 m antes de la línea). Su eje Y mira hacia donde se avanza. |
| `Evento_*` | Marcadores: inicio, dos parciales, llegada y fin del tramo. |
| `casas`, `arboles_marcador` | Solo referencia de ubicación. |

Si el addon está instalado, el script además asigna la driveline y el CarLocation en *RBR Scene Settings* y
crea el material RBR. Si no lo detecta, deja un material común y lo avisa en la consola.

## 5. Después del script: lo que hay que hacer en Blender y en el juego

### 5.1 En el panel **RBR Scene Settings** (pestaña **Scene** del editor de Propiedades; no está en la barra lateral N)

- **Track ID**: el script lo completa con uno libre. **Nunca uses 0**: el juego se cierra justo antes de largar.
- **Track name**, **Author**, **Country code**.
- **Surface**: TARMAC, GRAVEL o SNOW (superficie general del tramo).
- **Tint sets** (mañana, mediodía, tarde, nublado) y **surface types** (seco, húmedo, mojado): activá los que vayas a ofrecer.
- Confirmá que **Driveline** y **Car location** estén asignados.
- **Export to**: elegí la *Export Directory* que agregaste en el paso 3.

### 5.2 Tareas del tramo (el script no las hace)

- **Superficies del terreno.** El script las arma solo (mapas de material físico por zona a partir de `superficies_color.png`,
  celdas de ~14 m, seco/húmedo/mojado; el camino va aparte, de grava). Podés retocarlas con *Edit material maps*.
- **Textura.** El addon la convierte; `Compress textures` la comprime. Revisá el tamaño del paquete resultante.
- **Eventos, notas, brake wall, zona de registro y clima.** El script ya los crea: eventos de la driveline, notas del
  copiloto por curvatura (30 m antes de cada curva), brake wall (polígono a 10 m del borde del terreno), zona de registro
  (esfera de 25 m en la largada) y un clima por cada tint set. Revisalos y ajustalos (pestañas *Object* y *World*).
- **Casas, árboles y demás objetos.** Son solo marcadores de ubicación. Hay que reemplazarlos por objetos propios
  (modelados o del juego). Los **puentes** no se exportan.
- **Tramos con mucho desnivel.** Revisá las pendientes del camino antes de exportar: un desnivel grande en pocos metros
  se siente muy fuerte en el juego.

### 5.3 Exportar

1. **Export Track** en el panel del addon. Revisá la lista de errores y avisos que muestra al terminar.
   - Los avisos `no-auto-spawn` y `no-auto-spawn-if-flipped` por cada bloque se pueden ignorar.
2. Se crea la carpeta `<TrackID>-<Nombre>` dentro de la *Export Directory* con estos archivos (pruebas reales):
   `track-<ID>_M.col`, `.lbs`, `.trk`, `.mat`, `.dls`, `.fnc`, `.ini`, `track-<ID>_M_textures.rbz`,
   `TextureFilenameMap<ID>.ini`, y a nivel del juego `Tracks<ID>.ini` y `TrackSettings<ID>.ini`.
   La `_M` es el tint set de la mañana; hay un juego de archivos por cada tint set activo.

### 5.4 En el juego

1. Verificá que los archivos estén donde los lee tu instalación (carpeta `Maps` de RBR, o el subdirectorio de RSF).
2. Iniciá RBR (o RSF) y buscá el tramo por el nombre.
3. Probalo. Si el addon muestra errores con código (por ejemplo `E0101`), anotalos: indican qué corregir en Blender.

## 6. Qué está verificado y qué no

Verificado:
- Generación y exportación en Chrome (sin pantalla) y flujo completo del exportador.
- Importación en Blender 5.2.2 con el addon RBR Track Exporter instalado, con dos tramos distintos.
- Export Track del addon con 0 errores y archivos de RBR generados.

**No verificado**: cargar y conducir el tramo dentro de Richard Burns Rally o RSF. Tampoco las superficies por zona, las notas ni el clima
generados automáticamente ni el ajuste fino de colisiones y física. Tomá el resultado como un punto de partida.

## 7. Problemas frecuentes

| Síntoma | Qué hacer |
|---|---|
| `FileNotFoundError ... stage.json` | Poné la ruta de la carpeta `tramo` en `CARPETA` dentro del script. |
| El script no configura el addon | Instalá/activá *RBR Track Exporter* y volvé a correr el script en una escena limpia. |
| *No export directory* | Agregá una *Export Directory* en las preferencias del addon y elegila en *Export to*. |
| *No collision geometry* | Algún bloque no tiene el material RBR con colisión: volvé a correr el script. |
| Muchos vértices / Blender lento | Exportá con malla de 4–8 m o un área menor. |
| Textura borrosa de cerca | Es la resolución de la foto satelital (≈ 0,3–0,6 m/píxel). |
