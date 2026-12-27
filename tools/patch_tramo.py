#!/usr/bin/env python3
"""Generar y conducir por separado, circuito que queda generado al volver al editor, guardar/abrir el tramo completo
y panel de zonas oculto. Va después de patch_edit3d.py (usa src/edit3d/tramo.js). Idempotente.
Uso: python3 tools/patch_tramo.py [index.html]"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(path, encoding="utf-8").read()
if 'id="btnDrive"' in s:
    print("tramo: ya aplicado"); sys.exit(0)

def r(a, b, n=1):
    global s
    assert s.count(a) == n, ("ancla", s.count(a), a[:100])
    s = s.replace(a, b)

# ---- botones
r('''  <button class="btn primary" id="btnGenerate" disabled>Generar circuito y conducir</button>
  <button class="btn primary" id="btnGenerateExp" disabled>Generar circuito y exportar</button>
''', '''  <button class="btn primary" id="btnGenerate" disabled>Generar circuito</button>
  <div class="genDos"><button class="btn" id="btnDrive" disabled>🏁 Conducir</button><button class="btn" id="btnMap3d" disabled>✏ Editar en 3D</button></div>
  <button class="btn" id="btnGenerateExp" disabled>📦 Generar y exportar a RBR</button>
  <div class="hint" id="genNote" role="status"></div>
''')
r("#genBar .btn{width:100%;padding:11px 14px;font-size:15px}", "#genBar{display:flex;flex-direction:column;gap:7px}#genBar .btn{width:100%;padding:11px 14px;font-size:15px}#genBar .genDos{display:grid;grid-template-columns:1fr 1fr;gap:7px}#genBar .genDos .btn{padding:11px 6px}#genBar .hint:empty{display:none}")
r('        qsel("#btnGenerate").disabled = !st.canGenerate;\n', '        qsel("#btnGenerate").disabled = !st.canGenerate;\n        setTimeout(tmUi, 0);\n')
# ---- generar
r("  async function generate(ov) {\n", "  async function generate(ov, modo) {\n")
r("    ov && ov.roadWidth && (settings.roadWidth = ov.roadWidth);\n    showScreen(\"screenLoad\"),", '''    ov && ov.roadWidth && (settings.roadWidth = ov.roadWidth);
    const tmPts = i2.map((p, q) => nodeAttrs[q] ? { lat: p.lat, lon: p.lon, a: nodeAttrs[q] } : { lat: p.lat, lon: p.lon }), tmZ = ov ? ov.zonas || null : settings.zonas, tmC = ov ? !!ov.closed : !!mapView.closed;
    if (TM.gen && TM.gen.sig === tmSig(tmPts, tmC, tmZ)) {
      // ya está generado: no se repite
      if (__eo) return tmExportar();
      if (modo !== "gen") return tmEntrar(false);
    }
    tmOlvidar();
    showScreen("screenLoad"),''')
r("      if (__eo) { await expOnlyFlow(o, e); } else {", '''      const tr = ov || trackEditor && trackEditor.getTrack() || {};
      TM.gen = { sig: tmSig(tmPts, tmC, tmZ), world: o, closed: t, lugar: lastMode, track: { name: tr.name || "tramo", closed: tmC, points: tmPts, roadWidth: settings.roadWidth, zonas: zonasClone(tmZ) } };
      tmUi();
      if (modo === "gen" && !__eo) {
        try {
          e.dispose && e.dispose();
        } catch {
        }
        setLoadProgress(1, "Listo");
        showScreen("screenMap");
        return;
      }
      if (__eo) { await expOnlyFlow(o, e); } else {''')
r('  qsel("#btnGenerate").addEventListener("click", () => generate());', '  qsel("#btnGenerate").addEventListener("click", () => generate(null, "gen"));')
# ---- volver sin perder lo generado
r('    let i2 = game && game.free;\n    stopGame(), qsel("#pause")', '    let i2 = game && game.free;\n    tmApartar(), qsel("#pause")')
r('  async function startGame(i2, t, e, n = false) {\n', '  async function startGame(i2, t, e, n = false) {\n    tmSoltar();\n')
r('    i2 === "screenLoad" && setTimeout(() => paintLoadBackdrop(), 0);\n', '    i2 === "screenLoad" && setTimeout(() => paintLoadBackdrop(), 0);\n    // el auto se arma al entrar: si se va a cambiar, hay que rehacer la escena\n    i2 === "screenCars" && tmSoltar();\n    i2 === "screenMap" && setTimeout(tmUi, 0);\n')
r('    game && game.scene && game.scene.setQuality(i2);\n  }', '    game && game.scene && game.scene.setQuality(i2);\n    tmSoltar();\n  }')
# ---- zonas: el panel ya no se muestra; las de tramos viejos se siguen aplicando y se pueden quitar
r('''      cardZ.d.classList.add("zui-card");
      root.insertBefore(cardZ.d, cardPista.d);
''', '''      cardZ.d.classList.add("zui-card");
      cardZ.d.style.display = "none";
      root.insertBefore(cardZ.d, cardPista.d);
      ui.zAviso = h2(
        "div",
        { class: "te-hint", style: "display:none" },
        "Este tramo tiene zonas o ajustes de entorno de una versión anterior. Se siguen aplicando. ",
        h2("button", { class: "te-btn small", text: "Quitarlos", onclick: () => ask("¿Quitar las zonas y los ajustes de entorno de este tramo? No se puede deshacer.", [{ label: "Quitar", danger: true, fn: () => (zui.setAll(zonasDefault(), true), updateStatusPill(), scheduleDraft(), tmUi()) }]) })
      );
      root.insertBefore(ui.zAviso, cardPista.d);
''')
r('      ui.mapTools.firstChild.appendChild(ui.mTools.zonas);\n', '      ui.mTools.zonas.style.display = "none";\n      ui.mapTools.firstChild.appendChild(ui.mTools.zonas);\n')
r('        ui.zBuild.value = z.modoConstrucciones;\n', '        ui.zAviso.style.display = zuiSig() ? "" : "none";\n        ui.zBuild.value = z.modoConstrucciones;\n')
r('/*ZUI*/{ const z0 = zuiGet(); zui.setAll({ modoConstrucciones: z0.modoConstrucciones, modoVegetacion: z0.modoVegetacion, lista: [] }, true); }', '/*ZUI*/zui.setAll(zonasDefault(), true);')
# ---- tramo completo en el editor de mapa
r('''      h2("div", { class: "te-row" }, ui.btnPhoto),
      ui.saveAsRow,
''', '''      ui.saveAsRow,
      h2("div", { class: "te-sub", text: "Tramo completo en un archivo" }),
      h2(
        "div",
        { class: "te-row" },
        ui.btnTramo = h2("button", { class: "te-btn small", text: "💾 Guardar archivo", title: "Trazado, relieve, objetos y texturas en un solo archivo", onclick: () => tmGuardar(currentTrack()).then((m) => say(m, "ok", 7e3)).catch((e) => say("No se pudo guardar: " + e.message, "err")) }),
        h2("button", { class: "te-btn small", text: "📂 Abrir archivo", onclick: () => ui.fileTramo.click() }),
        ui.fileTramo = h2("input", { type: "file", accept: ".rbrtramo,.rbrte", style: "display:none", onchange: (e) => {
          const f = e.target.files[0];
          e.target.value = "";
          f && importFile(f);
        } })
      ),
      h2("div", { class: "te-hint", text: "Incluye el trazado, los ajustes y todo lo hecho en el editor 3D: relieve, pintura, objetos y texturas." }),
      h2("div", { class: "te-row" }, ui.btnPhoto),
''')
r('''    async function importFile(file) {
''', '''    async function abrirTramo(file) {
      let R;
      try {
        R = await tmLeer(file);
      } catch (e) {
        return say(`No se pudo abrir "${file.name}": ${e.message}`, "err");
      }
      if (!R.tramo) {
        await R.aplicar(false);
        renderList();
        return say(`Copia cargada: ${R.objetos} objetos y ${R.texturas} texturas.`, "ok", 7e3);
      }
      const abrir = async (pisar) => {
        try {
          await R.aplicar(pisar);
        } catch (e) {
          return say("No se pudo abrir: " + e.message, "err");
        }
        loadTrack({ ...R.tramo, id: void 0 });
        if (onChange) onChange(refresh("path"));
        say(`Tramo "${R.tramo.name}" abierto. ${R.resumen ? R.resumen + ". " : ""}Tocá «Generar circuito».`, "ok", 1e4);
      };
      confirmDiscard(`Se abre "${R.tramo.name}".`, () => {
        if (!R.conflicto) return abrir(true);
        ask("En este navegador ya hay una edición 3D más nueva de este mismo tramo. ¿Cuál usar?", [
          { label: "La de este navegador", primary: true, fn: () => abrir(false) },
          { label: "La del archivo (reemplaza)", danger: true, fn: () => abrir(true) }
        ]);
      });
    }
    async function importFile(file) {
      if (/\\.(rbrtramo|rbrte)$/i.test(file.name)) return abrirTramo(file);
''')
r('      ui.btnSaveAs.disabled = mv.path.length < 2;\n', '      ui.btnSaveAs.disabled = mv.path.length < 2;\n      ui.btnTramo.disabled = mv.path.length < 2;\n')
# qué edición 3D lleva cada pista guardada
r('''    function renderList() {
      const items = trackStore.list();
''', '''    function renderList() {
      const items = trackStore.list();
      ed3All("scene").then((S) => ui.list.querySelectorAll("li[data-pista]").forEach((li) => {
        const t = items.find((q) => q.id === li.dataset.pista), x2 = t && tmResumen(tmEscena(S, t.points)), m = li.querySelector(".mt");
        m && x2 && !m.dataset.r && (m.dataset.r = 1, m.textContent += " · " + x2);
      })).catch(() => {
      });
''')
r('''            class: "te-item" + (t.id === st.id ? " cur" : "")
          });
          const head''', '''            class: "te-item" + (t.id === st.id ? " cur" : ""),
            "data-pista": t.id
          });
          const head''')
r('`Pista "${saved.name}" guardada.`', '`Pista "${saved.name}" guardada en este navegador, con su edición 3D.`')
r('title: "Guarda la pista en este navegador"', 'title: "Guarda la pista en este navegador, con lo hecho en el editor 3D"')
r('"Soltá el archivo GPX, KML, GeoJSON o JSON"', '"Soltá el archivo del tramo, GPX, KML, GeoJSON o JSON"')
open(path, "w", encoding="utf-8").write(s)
print("tramo: OK")
