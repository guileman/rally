# RBR Track Editor

Editor de tramos para Richard Burns Rally, con simulador incluido, en un solo archivo HTML (`index.html`). Se juega en el navegador, con modo VR (WebXR) para Meta Quest.

- Autos: Focus, Polo, Subaru y buggy diésel.
- Caja automática o manual, teclas reasignables.
- VR: botón "Entrar en VR" (requiere abrirlo por https).

## Exportar a Blender / Richard Burns Rally

Con un tramo cargado: botón **📦 Exportar** (o en el menú de pausa). Genera un `.zip` con terreno, textura satelital,
mapa de superficies, camino, driveline, posición del auto y `importar_en_blender.py`. El código está en `src/export/`;
`python3 tools/patch_export.py` lo inserta en `index.html`. Guía completa de uso (generar, Blender y qué hacer después): [`docs/AYUDA.md`](docs/AYUDA.md) · [ayuda web](docs/ayuda.html).
