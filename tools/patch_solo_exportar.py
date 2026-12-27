#!/usr/bin/env python3
"""Deriva de index.html (con exportador) una versión que solo genera y exporta, sin simulación.
Uso: python3 tools/patch_solo_exportar.py [entrada.html] [salida.html]"""
import sys, re, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "exportador.html")
s = open(src, encoding="utf-8").read()

old = "const __eo = window.__expOnly === true;"
assert s.count(old) == 1
s = s.replace(old, "const __eo = true;")
s = s.replace(">Generar circuito</button>", ">Generar y exportar</button>")
old = "var TM = { gen: null, juego: null };"
assert s.count(old) == 1
s = s.replace(old, "var TM = { gen: null, juego: null, solo: true };")
# ocultar lo que necesita simulación en el inicio
css = "#btnTest,#btnGoCars,#btnGoQuality,.homeKeys,#btnGenerateExp,.genDos,#genNote{display:none!important}"
s = s.replace("</style>", css + "\n</style>", 1)
s = s.replace("<title>", "<title>Exportador · ", 1)
open(dst, "w", encoding="utf-8").write(s)
print("OK", dst, len(s))
