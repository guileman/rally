# RBR Track Editor

Editor de tramos para Richard Burns Rally, con simulador incluido, en un solo archivo HTML (`index.html`). Se juega en el navegador, con modo VR (WebXR) para Meta Quest.

- Autos: Focus, Polo, Subaru, buggy diésel y camión KAMAZ 4326-9 del Dakar (`src/autos`, `tools/patch_kamaz.py`).
- Caja automática o manual, teclas reasignables.
- VR: botón "Entrar en VR" (requiere abrirlo por https).

## Cómo abrirlo

GitHub no ejecuta el programa: descargá [`index.html`](index.html) (botón **Download raw file**, arriba a la derecha del archivo) y abrilo con Chrome o Edge.

## Mapa

Vistas de satélite, calles, topográfico y alturas, con etiquetas de rutas, calles y localidades (`tools/patch_mapas.py`).

Las alturas salen de [Mapterhorn](https://mapterhorn.com/attribution) (láser donde hay, Copernicus en el resto) y, si no responde, de AWS Terrain Tiles; las curvas de nivel van rotuladas (`tools/patch_dem.py`).

Las alturas se limpian de lomas falsas antes de generar, y de fábrica el relieve no se exagera ni se le agregan cerros (`tools/patch_alturas.py`).

## Editar en 3D

Tocá **Generar circuito** y después **Editar en 3D** (o **Conducir**). El circuito queda generado al volver al editor.

- **Tramo completo en un archivo** (`.rbrtramo`): trazado, ajustes, relieve, pintura, objetos y texturas, con 💾 en el editor 3D o «Guardar archivo» en el de mapa.

- **Insertar y mover** objetos propios (`.glb`, `.fbx`, `.obj`, `.stl`), con tamaño real y colisión.
- **Biblioteca incluida** de árboles, arbustos, pastos y rocas (12 a 560 triángulos), más una versión lejana de cada uno (4 a 40 triángulos, una sola textura) para cubrir cerros (fotos de [ambientCG](https://ambientcg.com), CC0; se arman con `tools/vegetacion`).
- **Suelo por ruido** (`src/edit3d/suelo.js`): tierra, pasto, bosque y roca en mosaicos de 8 m; las laderas de más de 60° salen de roca. Rocas que asoman en el camino con la brocha de relieve.
- **Luz global horneada** (`src/edit3d/luz.js`, `tools/patch_luz.py`): trazador de caminos en WebGL2 sobre el relieve, árboles y casas (3 rebotes), guardado en una textura; acabado con resplandor, viñeta y contraste. Se exporta en `luz_global.bin`.
- **Rocas de [Poly Haven](https://polyhaven.com)** (CC0, `tools/texturas_polyhaven.py`): [rocky_terrain_02](https://polyhaven.com/a/rocky_terrain_02) y [03](https://polyhaven.com/a/rocky_terrain_03) para zonas rocosas de lejos, [rocks_ground_02](https://polyhaven.com/a/rocks_ground_02) en los costados con desnivel, [rocks_ground_05](https://polyhaven.com/a/rocks_ground_05) en la roca que asoma en la pista y [marble_cliff_06](https://polyhaven.com/a/marble_cliff_06) en la roca en capas.
- **Automático según la foto** (`src/edit3d/auto.js`): texturas del terreno por clase y distancia al camino, árboles donde hay copas, cruces de caminos y desvíos (el asfalto sigue y la pista se va al ripio, o al revés). Asfalto o ripio por tramo con su perfil (`tools/patch_camino.py`).
- **Rocas según la foto satelital** (`src/edit3d/rocas.js`): detecta afloramientos por contraste fino y color, y deduce su forma de las luces y sombras. Se borran con brocha las que sobren.
- **Erosión por agua** (`src/edit3d/relieve.js`): cárcavas, surcos, cauces, barrancas y cerros con quebradas que siguen el trazo de la brocha, con su tierra erosionada. Brocha de vegetación de un tipo o de varios al azar, con proporciones.
- **Ríos** (`src/edit3d/rio.js`): trazo por nodos que talla el cauce, pinta el lecho, pone agua animada (Water Object de RBR), rápidos, vados con salpicadura y piedras al azar de la biblioteca.
- **Cielo y cerros** (`src/edit3d/cielo.js`): nubes, neblina y distancia de dibujo para RBR; textura de monte visto de lejos que se aplica sola en los cerros, y botón que planta las crestas visibles desde el camino.
- **Brochas** de piedras y vegetación, con mezclas de especies, y modo borrar.
- **Camino:** armar largada y llegada con un botón; cinta, vallas y alambrado entre dos puntos marcados, siguiendo curvas y pendientes; o repetir un objeto a lo largo de la pista.
- **Tipos de pista:** 4 ripios, 3 tierras y 4 pavimentos generados por ruido, de borde a borde, en 4 tramos salteados que empalman entre sí (`src/edit3d/pista.js`); cada uno con su piso físico en RBR.
- **Pasto de una foto propia:** `tools/pasto_foto.py` arma un mosaico sin costuras de 6 m con una foto tomada desde arriba (`src/edit3d/fotos`).
- **Largada y llegada planas:** los tramos abiertos llevan 50 m de pista recta antes de la largada y después de la llegada, a nivel los 20 m pegados al arco (`tools/patch_largada.py`).
- **Objetos de rally:** 25 modelos propios (arcos, controles, vallas, fardos, público…), hechos con `tools/vegetacion/rally.py`.
- **Texturas** propias para la pista, y las piedras.

## Exportar a RBR sin abrir Blender

El `.zip` exportado trae `EXPORTAR_A_RBR.bat`: descomprimilo y hacé doble clic. Necesita Blender 5.2 con el addon RBR Track Exporter.

## Exportar a Blender / Richard Burns Rally

Con un tramo cargado: botón **📦 Exportar** (o en el menú de pausa). Genera un `.zip` con terreno, textura satelital,
mapa de superficies, camino, driveline, posición del auto y `importar_en_blender.py`. El código está en `src/export/`;
`python3 tools/patch_export.py` lo inserta en `index.html`. Guía completa de uso (generar, Blender y qué hacer después): [`docs/AYUDA.md`](docs/AYUDA.md) · [ayuda web](docs/ayuda.html).
