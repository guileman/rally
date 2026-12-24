#!/usr/bin/env python3
"""Agrega el editor 3D (biblioteca, insertar/mover, brochas, texturas propias) y los datos de exportación automática.
Uso: python3 tools/patch_edit3d.py [index.html]  (después de patch_export / zonas / fondo, idempotente)"""
import sys, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def leer_js():
    """edit3d.js con los objetos incluidos (src/edit3d/objetos/*.glb) embebidos en base64."""
    import base64, hashlib, json
    pre = []
    for ident, arch, nombre, col, radio in (("pre_pino", "pino_juego", "Pino", "arbol", 0.15), ("pre_casa_galeria", "casa_galeria", "Casa con galería", "edificio", 0.25),
                                            ("pre_casa_ladrillo", "casa_ladrillo", "Casa de ladrillo", "edificio", 0.25)):
        b = open(os.path.join(ROOT, "src/edit3d/objetos", arch + ".glb"), "rb").read()
        pre.append({"id": ident, "nombre": nombre, "col": col, "radio": radio, "ver": hashlib.sha1(b).hexdigest()[:8], "b64": base64.b64encode(b).decode()})
    js = open(os.path.join(ROOT, "src/edit3d/edit3d.js"), encoding="utf-8").read()
    assert js.count("__ED3_PRE__") == 1
    return js.replace("__ED3_PRE__", json.dumps(pre, ensure_ascii=False))


f = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(f, encoding="utf-8").read()
if "/*ED3-BEGIN*/" in s:
    s = re.sub(r"  /\*ED3-BEGIN\*/.*?/\*ED3-END\*/\n", lambda m: "  /*ED3-BEGIN*/\n" + leer_js() + "  /*ED3-END*/\n", s, flags=re.S)
    open(f, "w", encoding="utf-8").write(s); print("OK editor 3D (actualizado)"); sys.exit()


def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:120])
    s = s.replace(a, b)


js = leer_js()
rep("  // src/main.js\n", "  /*ED3-BEGIN*/\n" + js + "  /*ED3-END*/\n  // src/main.js\n")
# datos del tramo que necesita el editor (traza, marco geográfico y zonas)
rep("if (__eo) { await expOnlyFlow(o, e); }", "o.__te = { path: i2, frame: n.frame, zonas: zonasClone(ov ? ov.zonas || null : settings.zonas) };\n      if (__eo) { await expOnlyFlow(o, e); }")
# bucle, teclado y mouse
rep("    if (t.replay) return replayFrame(i2, t);\n", "    if (t.replay) return replayFrame(i2, t);\n    if (t.edit3d) return ed3Tick(i2, t);\n")
rep("if (!game || game.replay) return;\n    const t = actionOf(i2.code);", "if (!game || game.replay || game.edit3d) return;\n    const t = actionOf(i2.code);")
rep("if (!game || ev.button !== 0) return;\n      last =", "if (!game || game.edit3d || ev.button !== 0) return;\n      last =")
rep("  function stopGame() {\n    if (game) {\n", "  function stopGame() {\n    if (game) {\n      ed3Exit();\n")
# al empezar: cargar lo que ya estaba puesto en este tramo
rep("bindLookMouse(game.scene.renderer.domElement), initPace()", "ed3Load(i2).then(() => game && game.world === i2 && (ed3Sync(), ed3Ground(), ed3Auto(), ed3Obst())).catch((x2) => console.error(x2)), bindLookMouse(game.scene.renderer.domElement), initPace()")
css = """#ed3{position:absolute;right:0;top:0;bottom:0;width:min(330px,88vw);z-index:40;background:#0f151cf2;border-left:1px solid var(--line);display:none;flex-direction:column;font-size:13px}
.ed3on #ed3{display:flex}.ed3on .hud{display:none!important}#ed3 h4{margin:12px 0 6px;font-size:13px}#ed3 header{display:flex;gap:6px;align-items:center;padding:8px 10px;border-bottom:1px solid var(--line)}#ed3 header b{flex:1}
#ed3tabs{display:grid;grid-template-columns:repeat(6,1fr);border-bottom:1px solid var(--line)}#ed3tabs button{background:none;border:0;color:inherit;padding:9px 1px;font-size:12px;cursor:pointer;border-bottom:2px solid transparent}#ed3tabs button.on{border-color:var(--accent,#4cc2ff);background:#1a2530}
#ed3body{flex:1;overflow:auto;padding:10px;display:flex;flex-direction:column;gap:7px}#ed3body>*{flex:none}#ed3 footer{padding:7px 10px;border-top:1px solid var(--line);font-size:12px}#ed3msg{color:var(--warn,#ffa24c);min-height:0}
.ed3r{display:grid;grid-template-columns:104px 1fr auto;gap:8px;align-items:center}.ed3r input,.ed3r select{min-width:0;width:100%;box-sizing:border-box}.ed3r output{min-width:52px;text-align:right;font-variant-numeric:tabular-nums}.ed3r select,.ed3r input[type=text],.ed3r input[type=number]{grid-column:2/4}.ed3c{display:flex;gap:8px;align-items:center}
.ed3g{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}.ed3g button{background:#18212b;border:1px solid var(--line);border-radius:7px;color:inherit;padding:3px;cursor:pointer;min-width:0}.ed3g button.on{border-color:var(--accent,#4cc2ff);background:#1d3345}.ed3g img,.ed3g i{display:block;width:100%;aspect-ratio:1;object-fit:contain;font-size:30px;font-style:normal;line-height:1.9}.ed3g span{display:block;font-size:10.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ed3b{display:flex;gap:6px;flex-wrap:wrap}.ed3t{height:120px;border-radius:7px;background-size:60px 60px}
@media(max-width:700px){#ed3{top:auto;left:0;width:auto;height:52vh;border-left:0;border-top:1px solid var(--line)}#ed3.min{height:auto}#ed3.min #ed3body,#ed3.min footer{display:none}}@media(min-width:701px){#ed3min{display:none}}
"""
i = s.index("</style>")
s = s[:i] + css + s[i:]
rep('  <button class="hud panel" id="btnExport"', """  <button class="hud panel" id="btnEdit3d" title="Insertar y mover objetos, pintar piedras y vegetación, cambiar texturas" style="top:224px;left:14px;padding:4px 10px;font-size:12px;pointer-events:auto;cursor:pointer;color:inherit">✏ Editar en 3D</button>
  <div id="ed3"><header><b>Editar en 3D</b><button class="btn small" id="ed3undo" title="Deshacer (Ctrl+Z)" aria-label="Deshacer">↶</button><button class="btn small" id="ed3redo" title="Rehacer (Ctrl+Y)" aria-label="Rehacer">↷</button><button class="btn small" id="ed3exp">📦 Exportar</button><button class="btn small primary" id="ed3out">Listo</button><button class="btn small" id="ed3min" aria-label="Achicar panel">▾</button></header>
    <div id="ed3tabs"><button data-t="sel">Mover</button><button data-t="ins">Insertar</button><button data-t="br">Brocha</button><button data-t="bo">Borrar</button><button data-t="al">Camino</button><button data-t="tex">Texturas</button></div>
    <div id="ed3body"></div><footer><div id="ed3msg" role="status"></div><div id="ed3cnt"></div></footer></div>
  <button class="hud panel" id="btnExport\"""")
# exportación automática: Track ID en el diálogo
rep('    <label>Resolución de la malla <select id="expStep">', '    <label>Track ID de RBR <input type="number" id="expId" min="1" max="9999" placeholder="se pregunta al exportar"></label>\n    <label>Resolución de la malla <select id="expStep">')
open(f, "w", encoding="utf-8").write(s)
print("OK editor 3D")
