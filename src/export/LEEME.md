# Tramo exportado de RBR Track Editor → Blender → Richard Burns Rally

**Rápido:** doble clic en `EXPORTAR_A_RBR.bat` (con el .zip descomprimido). Importa, exporta y deja el tramo en la carpeta Maps del juego sin abrir Blender. Necesita Blender 5.2 y el addon RBR Track Exporter.

Esta carpeta la generó RBR Track Editor. Contiene el terreno y todo lo necesario para
continuar en Blender y después exportar con el addon **RBR Track Exporter**.

## Contenido

| Archivo | Para qué sirve |
|---|---|
| `stage.json` | Datos del tramo (límites, driveline, posición del auto, eventos, avisos). |
| `terreno_alturas.f32` | Alturas del terreno (float32), ya con el camino tallado (bombeo, banquinas, cunetas, taludes). |
| `textura_suelo.png` | Foto satelital mejorada, tamaño potencia de 2, cubre exactamente el área. |
| `superficies_color.png` | Mapa de superficies por color (grava, tierra, pasto, bosque, asfalto, barro, agua, arena, roca). Guía para el Material Map Editor. |
| `camino.json` | Cinta del camino de alta resolución (más fina que el terreno). |
| `piedras.csv` | Piedras más grandes (hasta 800), que el script modela como geometría real con colisión (objeto `piedras`). |
| `casas.json`, `arboles.csv` | Casas (huellas con altura) y árboles reducidos, solo como referencia de ubicación. |
| `importar_en_blender.py` | Arma todo en Blender. |

Coordenadas: **X este, Y norte, Z arriba, metros.** El origen es el centro del área.

## Pasos

1. Descomprimí el `.zip` en una carpeta.
2. Abrí **Blender 3.1 o 3.2** (en inglés) con el addon RBR Track Exporter instalado.
3. Pestaña **Scripting** → abrí `importar_en_blender.py` → **Run Script**.
   Si dice que no encuentra `stage.json`, editá `CARPETA` al principio del script con la ruta de la carpeta descomprimida.
4. Se crea la colección `Tramo_<nombre>` con:
   - `GeomBlock_*`: el terreno partido en bloques de ~200 m.
   - `camino`: la cinta del camino.
   - `Driveline`: curva Bezier del eje (extendida 50 m antes del inicio y 150 m después de la llegada).
   - `CarLocation`: el eje Y mira hacia donde arranca el auto, unos 8 m antes de la línea de largada.
   - `Evento_*`: marcadores de inicio, dos parciales, llegada y fin del tramo.
   - `piedras`: geometría real (se exporta con el terreno).
   - `casas` y `arboles_marcador`: referencias.
5. En el addon: marcá los bloques como **Geom Block** con colisiones, pasá la textura a **DDS (DXT1/3/5)**
   en potencia de 2, asigná los materiales RBR (RBR Shader / RBR Texture). El script ya arma las superficies por zona,
   los eventos, las notas del copiloto, el brake wall, la zona de registro y el clima. Elegí un Track ID libre y exportá.

## Límites y avisos

- No se verificó con Richard Burns Rally ni con el addon: es el punto de partida, no el tramo terminado.
- El camino de alta resolución está 2 cm sobre el terreno, y el terreno se hunde 15 cm bajo él para evitar parpadeos.
- Los árboles y casas son marcadores: en RBR hay que ubicar objetos propios del juego o modelados.
- Los puentes no se exportan; el circuito cerrado se exporta como una sola vuelta (RBR es punta a punta).
- Mirá `warnings` dentro de `stage.json`.
