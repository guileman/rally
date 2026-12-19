#!/usr/bin/env python3
"""Deriva de index.html (con exportador) una versión que solo genera y exporta, sin simulación.
Uso: python3 tools/patch_solo_exportar.py [entrada.html] [salida.html]"""
import sys, re, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "exportador.html")
s = open(src, encoding="utf-8").read()

old = 'setLoadProgress(0.92, "Construyendo la escena 3D…"), await nextTick(), await startGame(o, t, e);'
assert s.count(old) == 1
new = '''setLoadProgress(0.9, "Exportando el circuito…"), await nextTick();
      e && e.dispose && (() => { try { e.dispose(); } catch {} })();
      const res = await exportWorldRBR(o, { name: "circuito_" + new Date().toISOString().slice(0, 10), step: 0, texSize: 4096, maxTrees: 1500, roadMesh: true, buildings: true }, (f, m) => setLoadProgress(0.9 + 0.1 * f, "Exportando: " + m));
      const a = document.createElement("a");
      a.href = URL.createObjectURL(res.blob);
      a.download = res.filename;
      document.body.appendChild(a);
      a.click();
      setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4e3);
      const st = res.stats;
      setLoadProgress(1, "Listo: " + res.filename + " (" + st.sizeMB + " MB) · malla " + st.step + " m, " + st.vertices.toLocaleString() + " vértices · textura " + st.texture + " · " + st.houses + " casas · " + st.trees + " árboles" + (st.warnings.length ? " · ⚠ " + st.warnings.join(" ") : ""));
      qsel("#btnLoadBack").style.display = "";
      window.__lastExport = res;'''
s = s.replace(old, new)
s = s.replace("Generar circuito y conducir", "Generar y exportar")
# ocultar lo que necesita simulación en el inicio
css = "#btnTest,#btnGoCars,#btnGoQuality,.homeKeys{display:none!important}"
s = s.replace("</style>", css + "\n</style>", 1)
s = s.replace("<title>", "<title>Exportador de circuitos · ", 1)
open(dst, "w", encoding="utf-8").write(s)
print("OK", dst, len(s))
