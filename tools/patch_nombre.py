#!/usr/bin/env python3
"""Nombre visible del programa: "RBR Track Editor". Solo cambia textos de pantalla: las claves internas
(rally.*, rally-track, __rally) quedan igual para no perder circuitos ni ajustes guardados. Idempotente."""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
f = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(f, encoding="utf-8").read()
for a, b in [
    ("<title>Simulador de rally 3D — circuito desde mapa satelital</title>", "<title>RBR Track Editor</title>"),
    ('<h1 class="homeTitle">Rally 3D</h1>', '<h1 class="homeTitle">RBR Track Editor</h1>'),
    ('<div class="homeSub">Simulador de rally con física realista</div>', '<div class="homeSub">Editor de tramos para Richard Burns Rally</div>'),
    ("<h1>Rally 3D · circuito desde mapa satelital</h1>", "<h1>RBR Track Editor · circuito desde mapa satelital</h1>"),
]:
    if s.count(b) == 1 and s.count(a) == 0:
        continue
    assert s.count(a) == 1, (s.count(a), a)
    s = s.replace(a, b)
open(f, "w", encoding="utf-8").write(s)
print("OK nombre")
