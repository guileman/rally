#!/usr/bin/env python3
"""Inserta el exportador Blender/RBR en index.html (idempotente).
Uso: python3 tools/patch_export.py [index.html]"""
import json, re, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(path, encoding="utf-8").read()
rd = lambda n: open(os.path.join(ROOT, "src", "export", n), encoding="utf-8").read()

# 1) quitar inyecciones anteriores
s = re.sub(r"  /\*EXP-BEGIN\*/.*?/\*EXP-END\*/\n", "", s, flags=re.S)
s = re.sub(r"<!--EXP-HTML-BEGIN-->.*?<!--EXP-HTML-END-->\n  ", "", s, flags=re.S)
s = re.sub(r"/\*EXP-CSS-BEGIN\*/.*?/\*EXP-CSS-END\*/\n", "", s, flags=re.S)
s = s.replace('<button class="btn" id="btnExport2">📦 Exportar</button>', "")
s = s.replace('\n  <button class="btn primary" id="btnGenerateExp" disabled>Generar circuito y exportar</button>', "")
s = s.replace('\n    <button class="mbtn" id="btnHelp">❓ Ayuda</button>', "")
s = re.sub(r"<!--EXP-HELP-BEGIN-->.*?<!--EXP-HELP-END-->\n", "", s, flags=re.S)
s = s.replace("const __eo = window.__expOnly === true; window.__expOnly = false;\n    ", "")
s = re.sub(r"if \(__eo\) \{ await expOnlyFlow\(o, e\); \} else \{ (.*?) \}(?=\n    \} catch)", r"\1", s, flags=re.S)

# 2) módulo JS antes de src/main.js
js = rd("rbr.js").replace("__EXP_PY__", json.dumps(rd("importar_en_blender.py"))).replace("__EXP_AUTO__", json.dumps(rd("exportar_a_rbr.py"))).replace("__EXP_BAT__", json.dumps(rd("EXPORTAR_A_RBR.bat"))).replace("__EXP_README__", json.dumps(rd("LEEME.md"))).replace("__EXP_HELP__", json.dumps(open(os.path.join(ROOT, "src", "help", "ayuda.html"), encoding="utf-8").read()).replace("</", "<\\/"))
assert s.count("  // src/main.js") == 1
s = s.replace("  // src/main.js", "  /*EXP-BEGIN*/\n" + js + "\n  /*EXP-END*/\n  // src/main.js")

# 3) CSS
css = """/*EXP-CSS-BEGIN*/#expDlg{position:absolute;inset:0;z-index:50;background:#05080ddd;display:none;align-items:center;justify-content:center;overflow:auto}#expDlg.on{display:flex}#expDlg .dlg{max-height:92vh;overflow:auto}#expDlg label{display:flex;gap:8px;align-items:center;justify-content:space-between;font-size:13px}#expDlg input[type=text],#expDlg select{min-width:150px}#expInfo{font-size:12px;color:var(--dim);white-space:pre-wrap;word-break:break-word}/*EXP-CSS-END*/"""
assert s.count("</style>") >= 1
s = s.replace("</style>", css + "\n</style>", 1)

# 4) HTML: botón HUD + diálogo (tras el diálogo de teclas) y botón en la pausa
html = """<!--EXP-HTML-BEGIN-->
  <button class="hud panel" id="btnExport" title="Exportar el mundo a Blender / Richard Burns Rally" style="top:192px;left:14px;padding:4px 10px;font-size:12px;pointer-events:auto;cursor:pointer;color:inherit">📦 Exportar</button>
  <div id="expDlg"><div class="dlg"><h2>Exportar a Blender / Richard Burns Rally</h2>
    <div class="hint">Genera un .zip con terreno, textura satelital, mapa de superficies, camino, driveline y un script para Blender. Después se continúa con el addon RBR Track Exporter.</div>
    <label>Nombre <input type="text" id="expName" value="tramo"></label>
    <label>Resolución de la malla <select id="expStep"><option value="0" selected>Automática (≈300 mil vértices)</option><option value="1">1 m (muy pesada)</option><option value="2">2 m</option><option value="3">3 m</option><option value="4">4 m</option><option value="6">6 m</option><option value="8">8 m (liviana)</option></select></label>
    <label>Textura <select id="expTex"><option value="4096" selected>hasta 4096 px</option><option value="2048">hasta 2048 px</option><option value="1024">hasta 1024 px</option></select></label>
    <label>Árboles de referencia <select id="expTrees"><option value="0">ninguno</option><option value="500">500</option><option value="1500" selected>1500</option><option value="4000">4000</option></select></label>
    <label>Piedras (geometría) <select id="expRocks"><option value="0">ninguna</option><option value="300">300</option><option value="800" selected>800</option><option value="2000">2000</option></select></label>
    <label>Peso del camino en el terreno <select id="expRoadW"><option value="0">ninguno (terreno natural)</option><option value="6">medio (6 m de transición)</option><option value="12" selected>alto (12 m)</option><option value="24">muy alto (24 m, terraplén suave)</option></select></label>
    <label class="chk"><input type="checkbox" id="expRoad" checked> Camino de alta resolución (cinta)</label>
    <label class="chk"><input type="checkbox" id="expHouses" checked> Casas (cajas de referencia)</label>
    <div id="expInfo"></div>
    <div class="inline" style="justify-content:flex-end"><button class="btn" id="expClose">Cerrar</button><button class="btn primary" id="expGo">Exportar</button></div>
  </div></div>
<!--EXP-HTML-END-->"""
anchor = '<div class="hud panel" id="carBtn"'
assert s.count(anchor) == 1
s = s.replace(anchor, html + "\n  " + anchor)
s = s.replace('<button class="btn" id="btnKeys2">', '<button class="btn" id="btnExport2">📦 Exportar</button><button class="btn" id="btnKeys2">', 1)

# 5) botón "Generar circuito y exportar" en el editor + rama en generate()
btn_old = '<button class="btn primary" id="btnGenerate" disabled>Generar circuito y conducir</button>'
assert s.count(btn_old) == 1
s = s.replace(btn_old, btn_old + '\n  <button class="btn primary" id="btnGenerateExp" disabled>Generar circuito y exportar</button>')
head_old = 'async function generate(ov) {\n    lastMode = ov ? "saved" : "map";'
assert s.count(head_old) == 1
s = s.replace(head_old, 'async function generate(ov) {\n    const __eo = window.__expOnly === true; window.__expOnly = false;\n    lastMode = ov ? "saved" : "map";')
go_old = 'setLoadProgress(0.92, "Construyendo la escena 3D…"), await nextTick(), await startGame(o, t, e);'
assert s.count(go_old) == 1
s = s.replace(go_old, 'if (__eo) { await expOnlyFlow(o, e); } else { ' + go_old + ' }')

# 6) menú principal: botón Ayuda + pantalla de ayuda (página web con índice)
q_old = '<button class="mbtn" id="btnGoQuality">⚙ Calidad gráfica</button>'
assert s.count(q_old) == 1
s = s.replace(q_old, q_old + '\n    <button class="mbtn" id="btnHelp">❓ Ayuda</button>')
help_html = """<!--EXP-HELP-BEGIN-->
<div id="screenHelp" class="screen" style="flex-direction:column;background:#0d1117">
  <div style="display:flex;gap:10px;align-items:center;padding:8px 12px;border-bottom:1px solid var(--line)">
    <button class="btn small" data-back>← Volver al menú principal</button><b>Ayuda</b><span style="flex:1"></span>
    <button class="btn small" id="helpOpen" title="Abre la ayuda como página web en otra pestaña">Abrir en pestaña nueva ↗</button>
  </div>
  <iframe id="helpFrame" title="Ayuda" style="flex:1;border:0;width:100%;background:#0d1117"></iframe>
</div>
<!--EXP-HELP-END-->
"""
anchor2 = '<!-- ============ CALIDAD GRÁFICA ============ -->'
assert s.count(anchor2) == 1
s = s.replace(anchor2, help_html + anchor2)

open(path, "w", encoding="utf-8").write(s)
print("OK", len(s))
