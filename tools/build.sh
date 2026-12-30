#!/bin/bash
# Reconstruye index.html y exportador.html. Uso: tools/build.sh <index.original.html>
set -e
cd "$(dirname "$0")/.."
cp "${1:-/tmp/index.orig.html}" index.html
python3 tools/patch_export.py
python3 tools/patch_zonas_mundo.py index.html
python3 tools/patch_zonas_ui.py index.html
python3 tools/patch_fondo.py index.html
python3 tools/patch_largada.py index.html
python3 tools/patch_nodo.py index.html
python3 tools/patch_edit3d.py index.html
python3 tools/patch_tramo.py index.html
python3 tools/patch_camino.py index.html
python3 tools/patch_luz.py index.html
python3 tools/patch_nombre.py index.html
python3 tools/patch_kamaz.py index.html
python3 tools/patch_mapas.py index.html
python3 tools/patch_alturas.py index.html
python3 tools/patch_dem.py index.html
python3 tools/patch_solo_exportar.py
