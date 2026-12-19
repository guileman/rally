#!/usr/bin/env python3
"""Zonas manuales - parte UI (editor de tramos). Idempotente.

Inserta en index.html (ya parcheado por patch_export.py):
  * módulo /*ZUI-BEGIN*/../*ZUI-END*/ con catálogo de respaldo, normalización de `zonas` y CSS;
  * panel "Zonas y entorno" + modo de mapa "Zonas" dentro del editor de tramos (dibujar polígonos,
    mover vértices, formulario con listas desplegables);
  * enganches en MapView (down/drag/up/key/context para herramientas propias), TrackStore
    (normalizarPista / clonar / newTrack), DraftStore, guardado/carga/import/export del editor,
    autoSaveTrack y generate() -> buildWorld({..., zonas}).
Además agrega la sección de ayuda "Zonas y entorno" a src/help/ayuda.html, docs/ayuda.html
(y al texto de ayuda ya incrustado en index.html por patch_export.py).

Uso: python3 tools/patch_zonas_ui.py [index.html]
Contrato de datos: /home/claude/zonas/CONTRATO.md (settings.zonas)."""
import json, re, sys, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(path, encoding="utf-8").read()

# ---------------------------------------------------------------- 0) quitar inyección anterior
s = re.sub(r"  /\*ZUI-BEGIN\*/.*?/\*ZUI-END\*/\n", "", s, flags=re.S)
s = re.sub(r"    /\*ZUI-ED-BEGIN\*/.*?/\*ZUI-ED-END\*/\n", "", s, flags=re.S)

REPL = []  # (viejo, nuevo): se revierten antes de aplicar para que el parche sea re-aplicable


def rep(old, new):
    REPL.append((old, new))


# ---------------------------------------------------------------- 1) módulo común
MODULE = r'''  /*ZUI-BEGIN*/
  // Zonas manuales (UI): catálogo de respaldo, normalización y estilos. Contrato: settings.zonas
  var ZUI_FALLBACK = {
    especies: [
      { key: "latifoliado", label: "Latifoliado (hoja ancha)" },
      { key: "pino", label: "Pino" },
      { key: "eucalipto", label: "Eucalipto" },
      { key: "arbusto", label: "Arbustos" },
      { key: "pastizal_alto", label: "Pastizal alto" }
    ],
    suelos: [
      { key: "grava", label: "Grava / ripio" },
      { key: "tierra", label: "Tierra" },
      { key: "pasto", label: "Pasto" },
      { key: "barro", label: "Barro" },
      { key: "arena", label: "Arena" },
      { key: "roca", label: "Roca" },
      { key: "asfalto", label: "Asfalto" }
    ]
  };
  function zonasCatalogo() {
    const c = typeof window !== "undefined" && window.__ZONAS_CATALOGO;
    const ok = (a) => Array.isArray(a) && a.length && a.every((x2) => x2 && typeof x2.key === "string");
    return {
      especies: c && ok(c.especies) ? c.especies : ZUI_FALLBACK.especies,
      suelos: c && ok(c.suelos) ? c.suelos : ZUI_FALLBACK.suelos
    };
  }
  function zonasDefault() {
    return { modoConstrucciones: "auto", modoVegetacion: "auto", lista: [] };
  }
  function zonasClone(z) {
    return z ? JSON.parse(JSON.stringify(z)) : z;
  }
  var ZUI_VEG_DEF = { especie: "latifoliado", tamano: 1, variacion: 0.2, densidad: 1 };
  var ZUI_TER_DEF = { suelo: "tierra", rugosidad: 1, piedra: false };
  /** Normaliza settings.zonas (datos viejos, importados o corruptos). null si no es un objeto. */
  function zonasLimpiar(z) {
    if (!z || typeof z !== "object" || Array.isArray(z)) return null;
    const num = (v, lo, hi, def) => typeof v === "number" && Number.isFinite(v) ? Math.min(hi, Math.max(lo, +v.toFixed(3))) : def;
    const key = (v, def) => typeof v === "string" && /^[a-z0-9_]{1,32}$/.test(v) ? v : def;
    const fin = (v) => typeof v === "number" && Number.isFinite(v);
    const out = {
      modoConstrucciones: z.modoConstrucciones === "ninguna" ? "ninguna" : "auto",
      modoVegetacion: z.modoVegetacion === "manual" ? "manual" : "auto",
      lista: []
    };
    const ids = /* @__PURE__ */ new Set();
    const src = Array.isArray(z.lista) ? z.lista.slice(0, 500) : [];
    for (const q of src) {
      if (!q || typeof q !== "object") continue;
      const poly = (Array.isArray(q.poly) ? q.poly : []).filter((p) => p && fin(p.lon) && fin(p.lat) && Math.abs(p.lat) <= 90 && Math.abs(p.lon) <= 180).map((p) => ({ lon: p.lon, lat: p.lat }));
      if (poly.length > 3 && poly[0].lon === poly[poly.length - 1].lon && poly[0].lat === poly[poly.length - 1].lat) poly.pop();
      if (poly.length < 3) continue;
      const tipo = q.tipo === "terreno" ? "terreno" : "vegetacion";
      let id = typeof q.id === "string" && q.id && q.id.length <= 40 && !ids.has(q.id) ? q.id : null;
      if (!id) {
        let k2 = out.lista.length + 1;
        while (ids.has("z" + k2) || src.some((o) => o && o.id === "z" + k2)) k2++;
        id = "z" + k2;
      }
      ids.add(id);
      const zona = {
        id,
        tipo,
        nombre: typeof q.nombre === "string" && q.nombre.trim() ? q.nombre.slice(0, 60) : "Zona " + (out.lista.length + 1),
        poly
      };
      if (tipo === "vegetacion") {
        zona.especie = key(q.especie, ZUI_VEG_DEF.especie);
        zona.tamano = num(q.tamano, 0.5, 2, ZUI_VEG_DEF.tamano);
        zona.variacion = num(q.variacion, 0, 0.5, ZUI_VEG_DEF.variacion);
        zona.densidad = num(q.densidad, 0, 2, ZUI_VEG_DEF.densidad);
      } else {
        zona.suelo = key(q.suelo, ZUI_TER_DEF.suelo);
        zona.rugosidad = num(q.rugosidad, 0, 3, ZUI_TER_DEF.rugosidad);
        zona.piedra = q.piedra === true;
      }
      out.lista.push(zona);
    }
    return out;
  }
  var ZUI_CSS = `
.zui-sw{display:inline-block;width:11px;height:11px;border-radius:50%;border:2px solid #0d1117;box-shadow:0 0 0 1px #fff3;flex:none}
.te-item.zui-it{cursor:pointer}
.te-item.zui-it .hd{display:flex;gap:7px;align-items:center;min-width:0}
.te-item.zui-it .hd .nm{flex:1;min-width:0}
.te-item.zui-it.off{opacity:.6}
.zui-note{font-size:11.5px;padding:6px 8px;border-radius:7px;border:1px solid #7a5a2a;background:#241b0e;color:#ffd08a;display:none}
.zui-note.on{display:block}
.zui-note.info{border-color:var(--te-line);background:#0f151d;color:var(--te-dim)}
.zui-field{display:flex;gap:6px;align-items:center;min-width:0}
.zui-field>span:first-child{min-width:96px;color:var(--te-dim);font-size:12px}
.zui-field select,.zui-field input[type=text]{flex:1;min-width:0}
.zui-field input[type=range]{flex:1;min-width:80px;accent-color:var(--te-accent)}
.zui-field output{min-width:38px;text-align:right;font-variant-numeric:tabular-nums;color:var(--te-txt);font-size:12px}
.zui-form{display:flex;flex-direction:column;gap:7px;background:#0f151d;border:1px solid var(--te-accent);border-radius:8px;padding:8px}
.zui-form .zui-title{display:flex;gap:7px;align-items:center;font-weight:600}
.zui-draw{display:none;flex-direction:column;gap:6px;border:1px dashed var(--te-accent);border-radius:8px;padding:7px 8px}
.zui-draw.on{display:flex}
.te-mapgroup.zui-drawbar{display:none}
.te-mapgroup.zui-drawbar.on{display:flex}
.te-mapbtn.zui-ok{color:#8dff9a}
@media (pointer:coarse){.zui-field input[type=range]{height:30px}.te-item.zui-it{padding:8px}}
`;
  function zuiInjectStyle() {
    if (document.getElementById("zui-style")) return;
    const st = document.createElement("style");
    st.id = "zui-style";
    st.textContent = ZUI_CSS;
    document.head.appendChild(st);
  }
  /*ZUI-END*/
'''
anchor = "  // src/ui/trackeditor.js\n"
assert s.count(anchor) == 1
s = s.replace(anchor, MODULE + anchor)

# ---------------------------------------------------------------- 2) TrackStore / formato de pista
rep('    pista.created = esFechaValida(obj.created) ? obj.created : ahora();',
    '    /*ZUI*/if (obj.zonas !== void 0 && obj.zonas !== null) { const zz = zonasLimpiar(obj.zonas); if (zz) pista.zonas = zz; }\n'
    '    pista.created = esFechaValida(obj.created) ? obj.created : ahora();')
rep('    return { ...p, points: p.points.map((q) => q.a ? { lat: q.lat, lon: q.lon, a: { ...q.a } } : { lat: q.lat, lon: q.lon }) };',
    '    const r0 = { ...p, points: p.points.map((q) => q.a ? { lat: q.lat, lon: q.lon, a: { ...q.a } } : { lat: q.lat, lon: q.lon }) };\n'
    '    /*ZUI*/if (p.zonas) r0.zonas = zonasClone(p.zonas);\n'
    '    return r0;')
rep('      notes: o.notes,\n', '      notes: o.notes,\n      zonas: o.zonas /*ZUI*/,\n')
# borrador del editor
rep('          synthetic: d.synthetic === true,',
    '          synthetic: d.synthetic === true,\n          zonas: d.zonas && typeof d.zonas === "object" ? d.zonas : null /*ZUI*/,')

# ---------------------------------------------------------------- 3) MapView: herramientas con arrastre propio
rep('''      if (e.button === 2) return;
      const hit = this._hit(x2, y, e.pointerType === "touch" ? 18 : HIT_PX);''',
    '''      if (e.button === 2) return;
      /*ZUI*/if (this.toolHandler && this.toolHandler.down) {
        const llz = this.screenToLonLat(x2, y);
        const rz = this.toolHandler.down({ lon: llz[0], lat: llz[1], x: x2, y, touch: e.pointerType === "touch", shift: e.shiftKey });
        if (rz) {
          this._drag = { mode: rz === "grab" ? "tool" : "toolpan", idx: -1, moved: false, sx: x2, sy: y, mx: this.view.mx, my: this.view.my, snap: null, shift: e.shiftKey, touch: e.pointerType === "touch" };
          return;
        }
      }
      const hit = this._hit(x2, y, e.pointerType === "touch" ? 18 : HIT_PX);''')
rep('''        if (!d.moved) return;
        if (d.mode === "pan") {''',
    '''        if (!d.moved) return;
        /*ZUI*/if (d.mode === "tool") {
          const llz = this.screenToLonLat(x2, y);
          if (this.toolHandler && this.toolHandler.drag) this.toolHandler.drag({ lon: llz[0], lat: llz[1], x: x2, y });
          this._dirty = true;
          return;
        }
        if (d.mode === "pan" || d.mode === "toolpan") {''')
rep('''        const i2 = this._hit(x2, y);
        let span = null;''',
    '''        const i2 = this.toolHandler && this.toolHandler.blockPath ? -1 : this._hit(x2, y) /*ZUI*/;
        let span = null;''')
rep('          this.toolHandler.move({', '          this._thCursor = this.toolHandler.move({ /*ZUI*/')
rep('this.canvas.style.cursor = i2 >= 0 ? "pointer" : span ? "cell" : this._baseCursor || "crosshair";',
    'this.canvas.style.cursor = i2 >= 0 ? "pointer" : span ? "cell" : this.toolHandler && this._thCursor || this._baseCursor || "crosshair" /*ZUI*/;')
rep('''      if (!d || !p || cancelled || e.button === 2 || d.moved) return;
      const now2 = performance.now();''',
    '''      /*ZUI*/if (d && (d.mode === "tool" || d.mode === "toolpan")) {
        const th = this.toolHandler;
        if (d.mode === "tool") {
          if (th && th.up) th.up({ moved: d.moved, cancelled: !!cancelled });
          return;
        }
        if (!p || cancelled || e.button === 2 || d.moved || !th || !th.click) return;
        const llz = this.screenToLonLat(d.sx, d.sy);
        th.click({ lon: llz[0], lat: llz[1], x: d.sx, y: d.sy, shift: !!d.shift, touch: !!d.touch });
        return;
      }
      if (!d || !p || cancelled || e.button === 2 || d.moved) return;
      const now2 = performance.now();''')
rep('''        const [x2, y] = this._rel(e);
        const i2 = this._hit(x2, y);
        if (i2 >= 0) this.deletePoint(i2);''',
    '''        const [x2, y] = this._rel(e);
        /*ZUI*/if (this.toolHandler && this.toolHandler.blockPath) {
          if (this.toolHandler.context) this.toolHandler.context({ x: x2, y });
          return;
        }
        const i2 = this._hit(x2, y);
        if (i2 >= 0) this.deletePoint(i2);''')
rep('''        if (t && t.isContentEditable) return;
        const k2 = e.key.toLowerCase();''',
    '''        if (t && t.isContentEditable) return;
        /*ZUI*/if (this.toolHandler && this.toolHandler.key && this.toolHandler.key(e)) return;
        const k2 = e.key.toLowerCase();''')

# ---------------------------------------------------------------- 4) editor de tramos
rep('''    store,
    draft
  } = {}) {''', '''    store,
    draft,
    zonas: zonasOpt /*ZUI*/
  } = {}) {''')
rep('const sig = () => JSON.stringify([st.name.trim(), mv.closed, mv.path.map((p) => [+p.lon.toFixed(7), +p.lat.toFixed(7), p.a || 0])]);',
    'const sig = () => JSON.stringify([st.name.trim(), mv.closed, mv.path.map((p) => [+p.lon.toFixed(7), +p.lat.toFixed(7), p.a || 0]), zuiSig() /*ZUI*/]);')
rep('''        if (st.tool === "trace") trace.stop();
        st.tool = id;
        if (id === "trace") {
          trace.start();
          mv.setTool("draw");
        } else {''', '''        if (st.tool === "trace") trace.stop();
        if (st.tool === "zonas") zui.stop() /*ZUI*/;
        st.tool = id;
        if (id === "trace") {
          trace.start();
          mv.setTool("draw");
        } else if (id === "zonas") {
          mv.setTool("draw");
          zui.start();
        } else {''')
rep('''      ui.traceBox.style.display = st.tool === "trace" ? "flex" : "none";''',
    '''      ui.traceBox.style.display = st.tool === "trace" ? "flex" : "none";
      /*ZUI*/zui.sync();''')
rep('''      const now2 = mv.toolHandler ? "trace" : mv.tool;
      if (now2 !== st.tool) {
        if (st.tool === "trace" && now2 !== "trace") trace.stop(true);''',
    '''      const now2 = mv.toolHandler ? mv.toolHandler.name === "zonas" ? "zonas" : "trace" : mv.tool /*ZUI*/;
      if (now2 !== st.tool) {
        if (st.tool === "trace" && now2 !== "trace") trace.stop(true);
        if (st.tool === "zonas" && now2 !== "zonas") zui.stop(true);''')
rep('''        roadWidth: st.roadWidth
      };
    }
    function updateStatusPill() {''', '''        roadWidth: st.roadWidth,
        zonas: zonasClone(zuiGet()) /*ZUI*/
      };
    }
    function updateStatusPill() {''')
rep('''            newTrack(tr.name, tr.points, {
              closed: tr.closed,
              roadWidth: tr.roadWidth
            })''', '''            newTrack(tr.name, tr.points, {
              closed: tr.closed,
              roadWidth: tr.roadWidth,
              zonas: tr.zonas /*ZUI*/
            })''')
rep('''    function clearTrack() {
      mv.setPath([], { closed: false, history: false });''', '''    function clearTrack() {
      mv.setPath([], { closed: false, history: false });
      /*ZUI*/{ const z0 = zuiGet(); zui.setAll({ modoConstrucciones: z0.modoConstrucciones, modoVegetacion: z0.modoVegetacion, lista: [] }, true); }''')
rep('''      st.name = tr.name === NAME_DEFAULT ? "" : tr.name;
      ui.nameIn.value = st.name;
      st.savedSig = tr.id ? sig() : null;''', '''      st.name = tr.name === NAME_DEFAULT ? "" : tr.name;
      ui.nameIn.value = st.name;
      /*ZUI*/zui.setAll(tr.zonas ? zonasLimpiar(tr.zonas) || zonasDefault() : zonasDefault(), true);
      st.savedSig = tr.id ? sig() : null;''')
rep('''        st.id = null;
        st.savedSig = null;
        const nm = tr.name && tr.name !== NAME_DEFAULT ? tr.name : "";''', '''        st.id = null;
        st.savedSig = null;
        /*ZUI*/if (tr.zonas) zui.setAll(zonasLimpiar(tr.zonas) || zonasDefault(), true);
        const nm = tr.name && tr.name !== NAME_DEFAULT ? tr.name : "";''')
rep('''        savedSig: st.savedSig,
        synthetic:''', '''        savedSig: st.savedSig,
        zonas: zuiGet() /*ZUI*/,
        synthetic:''')
rep('''      const known = d.trackId && trackStore.get(d.trackId);''', '''      /*ZUI*/if (d.zonas) { const zd = zonasLimpiar(d.zonas); if (zd) zui.setAll(zd, true); }
      const known = d.trackId && trackStore.get(d.trackId);''')
rep('''            text: `${km.toFixed(2)} km · ${t.points.length} puntos · ${t.closed ? "circuito" : "punto a punto"} · ${fmtDate(t.modified)}`''',
    '''            text: `${km.toFixed(2)} km · ${t.points.length} puntos · ${t.closed ? "circuito" : "punto a punto"}${t.zonas && t.zonas.lista && t.zonas.lista.length ? " · " + t.zonas.lista.length + (t.zonas.lista.length === 1 ? " zona" : " zonas") : ""} · ${fmtDate(t.modified)}` /*ZUI*/''')
rep('''      setTool,
      say,''', '''      setTool,
      zonas: zui /*ZUI*/,
      say,''')

EDITOR = r'''    /*ZUI-ED-BEGIN*/
    // ---- Zonas y entorno (construcciones, vegetación manual, zonas de terreno / rocosas)
    var zuiLocal;
    function zuiGet() {
      let z = null;
      try {
        z = zonasOpt && zonasOpt.get ? zonasOpt.get() : zuiLocal;
      } catch {
        z = null;
      }
      if (!z || typeof z !== "object" || !Array.isArray(z.lista)) {
        z = zonasDefault();
        zuiPut(z);
      }
      return z;
    }
    function zuiPut(z) {
      if (zonasOpt && zonasOpt.set) {
        try {
          zonasOpt.set(z);
        } catch {
        }
      } else zuiLocal = z;
    }
    function zuiSig() {
      const z = zuiGet();
      return z.lista.length || z.modoConstrucciones !== "auto" || z.modoVegetacion !== "auto" ? JSON.stringify(z) : 0;
    }
    const zui = (() => {
      zuiInjectStyle();
      const Z = { sel: null, selV: -1, drawing: null, drag: null, lastClick: null, hoverV: -1 };
      const data = () => zuiGet();
      const find = (id) => data().lista.find((z) => z.id === id) || null;
      const cat = () => zonasCatalogo();
      const labelOf = (list, k2) => {
        const it = list.find((x2) => x2.key === k2);
        return it ? it.label : k2;
      };
      const r7 = (v) => +v.toFixed(7);
      const isRock = (z) => z.tipo === "terreno" && z.piedra;
      const colors = (z) => z.tipo === "vegetacion" ? { s: "#5ad17a", f: "rgba(70,190,95,0.26)", t: "#c9f5d3" } : isRock(z) ? { s: "#c3c9d1", f: "rgba(140,146,156,0.42)", t: "#eef1f5" } : { s: "#d0904f", f: "rgba(175,112,52,0.32)", t: "#f6dcc0" };
      const vegOff = (z) => z.tipo === "vegetacion" && data().modoVegetacion !== "manual";
      const scr = (z) => z.poly.map((p) => mv.lonLatToScreen(p.lon, p.lat));
      const hitVertex = (z, x2, y, r) => {
        const pts = scr(z);
        let best = -1, bd = r * r;
        pts.forEach(([px2, py2], i2) => {
          const d2 = (px2 - x2) ** 2 + (py2 - y) ** 2;
          if (d2 <= bd) {
            bd = d2;
            best = i2;
          }
        });
        return best;
      };
      const hitMid = (z, x2, y, r) => {
        const pts = scr(z);
        for (let i2 = 0; i2 < pts.length; i2++) {
          const a = pts[i2], b = pts[(i2 + 1) % pts.length];
          if (Math.hypot(a[0] - b[0], a[1] - b[1]) < 3 * r) continue;
          if (Math.hypot((a[0] + b[0]) / 2 - x2, (a[1] + b[1]) / 2 - y) <= r) return i2;
        }
        return -1;
      };
      const inside = (z, x2, y) => {
        const pts = scr(z);
        let c = false;
        for (let i2 = 0, j = pts.length - 1; i2 < pts.length; j = i2++) {
          const [xi, yi] = pts[i2], [xj, yj] = pts[j];
          if (yi > y !== yj > y && x2 < (xj - xi) * (y - yi) / (yj - yi || 1e-9) + xi) c = !c;
        }
        return c;
      };
      const areaM2 = (z) => {
        const lat0 = z.poly.reduce((a, p) => a + p.lat, 0) / z.poly.length;
        const ky = 111320, kx = ky * Math.cos(lat0 * Math.PI / 180);
        let a = 0;
        z.poly.forEach((p, i2) => {
          const q = z.poly[(i2 + 1) % z.poly.length];
          a += p.lon * kx * (q.lat * ky) - q.lon * kx * (p.lat * ky);
        });
        return Math.abs(a / 2);
      };
      const fmtArea = (m2) => m2 >= 1e4 ? (m2 / 1e4).toFixed(m2 >= 1e5 ? 1 : 2) + " ha" : Math.round(m2) + " m²";
      const nextId = () => {
        let n = 0;
        for (const z of data().lista) {
          const m = /^z(\d+)$/.exec(z.id);
          if (m) n = Math.max(n, +m[1]);
        }
        return "z" + (n + 1);
      };
      const describe = (z) => z.tipo === "vegetacion" ? `Vegetación · ${labelOf(cat().especies, z.especie)} · densidad ${z.densidad.toFixed(2)}` : `Terreno · ${labelOf(cat().suelos, z.suelo)}${z.piedra ? " · rocosa" : ""} · rugosidad ${z.rugosidad.toFixed(1)}`;
      // ---------- persistencia / refresco
      const commit = ({ list = true, form = true } = {}) => {
        zuiPut(data());
        if (list) renderList2();
        if (form) renderForm();
        syncTop();
        mv.requestRedraw();
        updateStatusPill();
        scheduleDraft();
      };
      // ---------- panel
      const opt = (v, t) => h2("option", { value: v, text: t });
      ui.zBuild = h2("select", { "aria-label": "Construcciones", onchange: (e) => {
        data().modoConstrucciones = e.target.value === "ninguna" ? "ninguna" : "auto";
        commit({ list: false, form: false });
      } }, opt("auto", "Automático"), opt("ninguna", "Sin construcciones"));
      ui.zVeg = h2("select", { "aria-label": "Vegetación", onchange: (e) => {
        data().modoVegetacion = e.target.value === "manual" ? "manual" : "auto";
        commit({ form: false });
      } }, opt("auto", "Automática"), opt("manual", "Manual (zonas)"));
      ui.zNote = h2("div", { class: "zui-note", role: "status" });
      ui.zNote2 = h2("div", { class: "zui-note info" });
      const addBtn = (tipo, label) => h2("button", { class: "te-btn small", text: label, title: tipo === "vegetacion" ? "Dibujá un polígono y asignale especie, tamaño y densidad" : "Dibujá un polígono y asignale tipo de suelo, rugosidad o zona rocosa", onclick: () => startDraw(tipo) });
      ui.zAddV = addBtn("vegetacion", "+ Zona de vegetación");
      ui.zAddT = addBtn("terreno", "+ Zona de terreno");
      ui.zDrawMsg = h2("div", { class: "te-hint" });
      ui.zDrawOk = h2("button", { class: "te-btn small primary", text: "✓ Cerrar zona", onclick: () => finish() });
      ui.zDrawUndo = h2("button", { class: "te-btn small", text: "⌫ Último punto", onclick: () => undoVertex() });
      ui.zDrawCancel = h2("button", { class: "te-btn small danger", text: "✕ Cancelar", onclick: () => cancelDraw() });
      ui.zDraw = h2("div", { class: "zui-draw" }, ui.zDrawMsg, h2("div", { class: "te-row" }, ui.zDrawOk, ui.zDrawUndo, ui.zDrawCancel));
      ui.zList = h2("ul", { class: "te-list" });
      ui.zForm = h2("div", { class: "zui-form", style: "display:none" });
      const field = (label, ctl) => h2("label", { class: "zui-field" }, h2("span", { text: label }), ctl);
      const cardZ = card2(
        "Zonas y entorno",
        true,
        field("Construcciones", ui.zBuild),
        field("Vegetación", ui.zVeg),
        ui.zNote,
        h2("div", { class: "te-sub", text: "Dibujar zonas en el mapa" }),
        h2("div", { class: "te-row" }, ui.zAddV, ui.zAddT),
        ui.zDraw,
        h2("div", { class: "te-sub", text: "Zonas" }),
        ui.zList,
        ui.zForm,
        ui.zNote2
      );
      cardZ.d.classList.add("zui-card");
      root.insertBefore(cardZ.d, cardPista.d);
      // ---------- botones sobre el mapa
      ui.mTools.zonas = mapTool("zonas", "Zonas", "Dibujar y editar zonas de vegetación y de terreno");
      ui.mapTools.firstChild.appendChild(ui.mTools.zonas);
      const mb = (txt, title, fn, cls = "") => h2("button", { class: "te-mapbtn " + cls, text: txt, title, onclick: fn });
      ui.zBar = h2(
        "div",
        { class: "te-mapgroup zui-drawbar" },
        mb("✓ Cerrar zona", "Cierra el polígono (también doble clic o clic en el primer vértice)", () => finish(), "zui-ok"),
        mb("⌫", "Borra el último vértice (Retroceso / Supr)", () => undoVertex()),
        mb("✕", "Cancela la zona (Esc)", () => cancelDraw())
      );
      ui.mapTools.appendChild(ui.zBar);
      function syncTop() {
        const z = data();
        ui.zBuild.value = z.modoConstrucciones;
        ui.zVeg.value = z.modoVegetacion;
        const nv = z.lista.filter((q) => q.tipo === "vegetacion").length, nt = z.lista.length - nv;
        const notes = [];
        if (z.modoVegetacion !== "manual" && nv) notes.push(`Vegetación está en Automática: ${nv === 1 ? "la zona de vegetación se ignora" : "las " + nv + " zonas de vegetación se ignoran"}. Las zonas de vegetación solo se usan en modo Manual.`);
        if (z.modoVegetacion === "manual" && !nv) notes.push("Vegetación Manual sin zonas: el tramo queda sin árboles ni arbustos. Dibujá zonas con «+ Zona de vegetación».");
        ui.zNote.textContent = notes.join(" ");
        ui.zNote.classList.toggle("on", notes.length > 0);
        const info = [];
        if (z.modoVegetacion !== "manual") info.push("Las zonas de vegetación solo se usan con Vegetación: Manual.");
        if (z.modoConstrucciones === "ninguna") info.push("Sin construcciones: no se generan casas ni edificios (tampoco en la exportación).");
        ui.zNote2.textContent = info.join(" ");
        ui.zNote2.classList.toggle("on", info.length > 0);
        const flags = [z.modoConstrucciones === "ninguna" ? "sin casas" : "", z.modoVegetacion === "manual" ? "veg. manual" : ""].filter(Boolean);
        cardZ.sumInfo.textContent = [z.lista.length ? `${z.lista.length} ${z.lista.length === 1 ? "zona" : "zonas"}` : "", ...flags].filter(Boolean).join(" · ");
        ui.zAddV.disabled = ui.zAddT.disabled = false;
        void nt;
      }
      function renderList2() {
        const z = data();
        if (!z.lista.length) {
          ui.zList.replaceChildren(h2("li", { class: "te-empty", text: "Todavía no hay zonas. Usá «+ Zona de vegetación» o «+ Zona de terreno» y marcá el polígono en el mapa." }));
          return;
        }
        ui.zList.replaceChildren(...z.lista.map((q) => {
          const c = colors(q);
          const li = h2("li", { class: "te-item zui-it" + (q.id === Z.sel ? " cur" : "") + (vegOff(q) ? " off" : ""), "data-zona": q.id, title: "Seleccionar y editar" });
          li.addEventListener("click", (e) => {
            if (e.target.closest("button")) return;
            select(q.id, true);
          });
          const del = h2("button", { class: "te-btn small danger", text: "Borrar", onclick: () => askDelete(q.id) });
          li.append(
            h2("div", { class: "hd" }, h2("span", { class: "zui-sw", style: `background:${c.s}` }), h2("div", { class: "nm", text: q.nombre, title: q.nombre }), del),
            h2("div", { class: "mt", text: `${describe(q)} · ${q.poly.length} vértices · ${fmtArea(areaM2(q))}${vegOff(q) ? " · inactiva (veg. automática)" : ""}` })
          );
          return li;
        }));
      }
      function slider(label, lo, hi, step, val, fmt2, fn) {
        const inp = h2("input", { type: "range", min: String(lo), max: String(hi), step: String(step), value: String(val), "aria-label": label });
        const out = h2("output", { text: fmt2(val) });
        inp.addEventListener("input", () => {
          const v = +inp.value;
          out.textContent = fmt2(v);
          fn(v);
        });
        return field(label, h2("div", { class: "te-row", style: "flex:1;flex-wrap:nowrap" }, inp, out));
      }
      function select2(label, list, val, fn) {
        const sel = h2("select", { "aria-label": label, onchange: (e) => fn(e.target.value) }, list.map((x2) => h2("option", { value: x2.key, text: x2.label })));
        if (!list.some((x2) => x2.key === val)) sel.append(h2("option", { value: val, text: val }));
        sel.value = val;
        return field(label, sel);
      }
      function renderForm() {
        const z = Z.sel && find(Z.sel);
        if (!z) {
          ui.zForm.style.display = "none";
          ui.zForm.replaceChildren();
          return;
        }
        ui.zForm.style.display = "";
        const c = colors(z);
        const light = () => {
          zuiPut(data());
          mv.requestRedraw();
          updateStatusPill();
          scheduleDraft();
          const li = ui.zList.querySelector(`[data-zona="${z.id}"]`);
          if (li) {
            li.querySelector(".nm").textContent = z.nombre;
            li.querySelector(".mt").textContent = `${describe(z)} · ${z.poly.length} vértices · ${fmtArea(areaM2(z))}${vegOff(z) ? " · inactiva (veg. automática)" : ""}`;
          }
        };
        const nameIn = h2("input", { type: "text", maxlength: "60", value: z.nombre, "aria-label": "Nombre de la zona" });
        nameIn.addEventListener("input", () => {
          z.nombre = nameIn.value.slice(0, 60) || "Zona";
          light();
        });
        nameIn.addEventListener("keydown", (e) => e.stopPropagation());
        const tipoSel = h2("select", { "aria-label": "Tipo de zona", onchange: (e) => {
          const t = e.target.value === "terreno" ? "terreno" : "vegetacion";
          if (t === z.tipo) return;
          for (const k2 of ["especie", "tamano", "variacion", "densidad", "suelo", "rugosidad", "piedra"]) delete z[k2];
          z.tipo = t;
          Object.assign(z, t === "vegetacion" ? ZUI_VEG_DEF : ZUI_TER_DEF);
          commit();
        } }, opt("vegetacion", "Vegetación"), opt("terreno", "Terreno"));
        tipoSel.value = z.tipo;
        const kids = [
          h2("div", { class: "zui-title" }, h2("span", { class: "zui-sw", style: `background:${c.s}` }), h2("span", { text: "Zona seleccionada" }), h2("span", { class: "te-hint", style: "margin-left:auto", text: `${z.poly.length} vértices · ${fmtArea(areaM2(z))}` })),
          field("Nombre", nameIn),
          field("Tipo", tipoSel)
        ];
        const f2 = (v) => v.toFixed(2);
        if (z.tipo === "vegetacion") {
          kids.push(
            select2("Especie", cat().especies, z.especie, (v) => {
              z.especie = v;
              light();
            }),
            slider("Tamaño", 0.5, 2, 0.05, z.tamano, (v) => "×" + f2(v), (v) => {
              z.tamano = v;
              light();
            }),
            slider("Variación", 0, 0.5, 0.01, z.variacion, (v) => "±" + Math.round(v * 100) + " %", (v) => {
              z.variacion = v;
              light();
            }),
            slider("Densidad", 0, 2, 0.05, z.densidad, (v) => "×" + f2(v), (v) => {
              z.densidad = v;
              light();
            }),
            h2("div", { class: "te-hint", text: "Tamaño: escala de altura (1 = normal). Variación: diferencia de tamaño entre ejemplares. Densidad: 1 = bosque normal, 0 = ninguno, 2 = muy denso." })
          );
          if (vegOff(z)) kids.push(h2("div", { class: "zui-note on", text: "Esta zona solo se usa si Vegetación está en «Manual (zonas)»." }));
        } else {
          const rocaHint = h2("div", { class: "te-hint" });
          const syncRoca = () => rocaHint.textContent = z.piedra ? `Zona rocosa: textura de piedra, piedras sueltas y relieve marcado (rugosidad efectiva ${Math.max(2, z.rugosidad).toFixed(1)}).` : "Rugosidad: relieve adicional del suelo (0 = liso, 1 = normal, 3 = muy rugoso). También sale en la exportación.";
          const chk = h2("input", { type: "checkbox", checked: z.piedra ? "" : null, onchange: (e) => {
            z.piedra = !!e.target.checked;
            commit();
          } });
          kids.push(
            select2("Tipo de suelo", cat().suelos, z.suelo, (v) => {
              z.suelo = v;
              light();
            }),
            slider("Rugosidad", 0, 3, 0.1, z.rugosidad, (v) => v.toFixed(1), (v) => {
              z.rugosidad = v;
              syncRoca();
              light();
            }),
            h2("label", { class: "te-chk" }, chk, "Zona rocosa (textura de piedra y mucha rugosidad)"),
            rocaHint
          );
          syncRoca();
        }
        const delV = h2("button", { class: "te-btn small", text: "Borrar vértice", title: "Borra el vértice seleccionado (Supr)", disabled: Z.selV < 0 || z.poly.length <= 3 ? "" : null, onclick: () => deleteVertex() });
        kids.push(h2(
          "div",
          { class: "te-row" },
          h2("button", { class: "te-btn small", text: "Encuadrar", title: "Centra el mapa en la zona", onclick: () => mv.fitBounds(z.poly, 80) }),
          st.tool === "zonas" ? delV : h2("button", { class: "te-btn small", text: "Editar en el mapa", title: "Activa el modo Zonas", onclick: () => setTool("zonas") }),
          h2("button", { class: "te-btn small danger", text: "Borrar zona", onclick: () => askDelete(z.id) })
        ));
        ui.zForm.replaceChildren(...kids);
      }
      // ---------- acciones
      function select(id, fromList) {
        Z.sel = id;
        Z.selV = -1;
        if (fromList && st.tool !== "zonas") setTool("zonas");
        renderList2();
        renderForm();
        mv.requestRedraw();
      }
      function askDelete(id) {
        const z = find(id);
        if (!z) return;
        ask(`¿Borrar la zona "${z.nombre}"?`, [{ label: "Borrar zona", danger: true, fn: () => {
          const L = data().lista, i2 = L.findIndex((q) => q.id === id);
          if (i2 >= 0) L.splice(i2, 1);
          if (Z.sel === id) {
            Z.sel = null;
            Z.selV = -1;
          }
          commit();
        } }]);
      }
      function startDraw(tipo) {
        cardZ.d.open = true;
        if (st.tool !== "zonas") setTool("zonas");
        Z.drawing = { tipo, pts: [] };
        Z.sel = null;
        Z.selV = -1;
        Z.lastClick = null;
        renderList2();
        renderForm();
        syncDraw();
        mv.requestRedraw();
      }
      function cancelDraw() {
        if (!Z.drawing) return;
        Z.drawing = null;
        syncDraw();
        mv.requestRedraw();
      }
      function undoVertex() {
        if (!Z.drawing) return;
        if (Z.drawing.pts.length) Z.drawing.pts.pop();
        else return cancelDraw();
        syncDraw();
        mv.requestRedraw();
      }
      function finish() {
        const d = Z.drawing;
        if (!d) return;
        if (d.pts.length < 3) {
          say("Una zona necesita al menos 3 vértices: seguí marcando puntos en el mapa.", "warn", 4e3);
          return;
        }
        const L = data().lista;
        const n = L.filter((q) => q.tipo === d.tipo).length + 1;
        const z = { id: nextId(), tipo: d.tipo, nombre: (d.tipo === "vegetacion" ? "Vegetación " : "Terreno ") + n, poly: d.pts.map((p) => ({ lon: r7(p.lon), lat: r7(p.lat) })) };
        Object.assign(z, d.tipo === "vegetacion" ? ZUI_VEG_DEF : ZUI_TER_DEF);
        L.push(z);
        Z.drawing = null;
        Z.sel = z.id;
        Z.selV = -1;
        syncDraw();
        commit();
        if (d.tipo === "vegetacion" && data().modoVegetacion !== "manual") say("Zona creada. Ojo: las zonas de vegetación solo se usan con Vegetación «Manual (zonas)».", "warn", 7e3);
        else say(`Zona "${z.nombre}" creada. Elegí sus parámetros en el panel «Zonas y entorno».`, "ok", 4e3);
      }
      function deleteVertex() {
        const z = Z.sel && find(Z.sel);
        if (!z || Z.selV < 0) return;
        if (z.poly.length <= 3) return say("Una zona necesita al menos 3 vértices. Para quitarla usá «Borrar zona».", "warn", 4e3);
        z.poly.splice(Z.selV, 1);
        Z.selV = -1;
        commit();
      }
      function syncDraw() {
        const d = Z.drawing;
        ui.zDraw.classList.toggle("on", !!d);
        ui.zBar.classList.toggle("on", !!d && st.tool === "zonas");
        if (d) {
          ui.zDrawMsg.textContent = `Dibujando zona de ${d.tipo === "vegetacion" ? "vegetación" : "terreno"}: ${d.pts.length} ${d.pts.length === 1 ? "vértice" : "vértices"}. Marcá los vértices en el mapa; doble clic o clic en el primer vértice para cerrar.`;
          ui.zDrawOk.disabled = d.pts.length < 3;
          ui.zBar.firstChild.disabled = d.pts.length < 3;
        }
        ui.zAddV.classList.toggle("on", !!d && d.tipo === "vegetacion");
        ui.zAddT.classList.toggle("on", !!d && d.tipo === "terreno");
        syncHint();
      }
      function syncHint() {
        if (st.tool !== "zonas") return;
        ui.hint.textContent = Z.drawing ? "Zonas · clic: agregar vértice · doble clic o primer vértice: cerrar · ⌫: borrar el último · Esc: cancelar" : "Zonas · clic en una zona: elegirla · arrastrar vértice: moverlo · punto medio: agregar vértice · Esc: salir";
      }
      // ---------- herramienta del mapa
      const R = (touch) => touch ? 20 : 10;
      const handler = {
        name: "zonas",
        cursor: "crosshair",
        blockPath: true,
        down: ({ x: x2, y, touch }) => {
          if (Z.drag) handler.up({ moved: true });
          if (Z.drawing) return "click";
          const cur = Z.sel && find(Z.sel);
          if (cur) {
            const vi = hitVertex(cur, x2, y, R(touch));
            if (vi >= 0) {
              Z.drag = { id: cur.id, vi, moved: false };
              Z.selV = vi;
              mv.requestRedraw();
              return "grab";
            }
            const mi = hitMid(cur, x2, y, R(touch) * 0.8);
            if (mi >= 0) {
              const a = cur.poly[mi], b = cur.poly[(mi + 1) % cur.poly.length];
              cur.poly.splice(mi + 1, 0, { lon: r7((a.lon + b.lon) / 2), lat: r7((a.lat + b.lat) / 2) });
              Z.drag = { id: cur.id, vi: mi + 1, moved: false, inserted: true };
              Z.selV = mi + 1;
              mv.requestRedraw();
              return "grab";
            }
          }
          const L = data().lista;
          for (let k2 = L.length - 1; k2 >= 0; k2--) {
            const vi = hitVertex(L[k2], x2, y, R(touch));
            if (vi >= 0) {
              Z.sel = L[k2].id;
              Z.selV = vi;
              Z.drag = { id: L[k2].id, vi, moved: false, reselect: true };
              mv.requestRedraw();
              return "grab";
            }
          }
          return "click";
        },
        drag: ({ lon, lat }) => {
          const z = Z.drag && find(Z.drag.id);
          if (!z) return;
          z.poly[Z.drag.vi] = { lon: r7(lon), lat: r7(lat) };
          Z.drag.moved = true;
          mv.requestRedraw();
        },
        up: ({ moved }) => {
          const d = Z.drag;
          Z.drag = null;
          if (!d) return;
          if (d.moved || d.inserted || moved && d.moved) commit();
          else {
            if (d.reselect) renderList2();
            renderForm();
            mv.requestRedraw();
          }
        },
        click: ({ lon, lat, x: x2, y, touch }) => {
          const now2 = performance.now();
          if (Z.drawing) {
            const pts = Z.drawing.pts, lc = Z.lastClick;
            Z.lastClick = { x: x2, y, t: now2 };
            if (lc && now2 - lc.t < 420 && Math.hypot(x2 - lc.x, y - lc.y) < (touch ? 24 : 10)) {
              Z.lastClick = null;
              if (pts.length >= 3) finish();
              return true;
            }
            if (pts.length >= 3) {
              const [fx, fy] = mv.lonLatToScreen(pts[0].lon, pts[0].lat);
              if (Math.hypot(x2 - fx, y - fy) <= (touch ? 22 : 12)) {
                finish();
                return true;
              }
            }
            pts.push({ lon, lat });
            syncDraw();
            mv.requestRedraw();
            return true;
          }
          const L = data().lista;
          let hit = null;
          for (let k2 = L.length - 1; k2 >= 0; k2--) if (inside(L[k2], x2, y)) {
            hit = L[k2];
            break;
          }
          if ((hit ? hit.id : null) !== Z.sel || Z.selV >= 0) {
            Z.sel = hit ? hit.id : null;
            Z.selV = -1;
            renderList2();
            renderForm();
            mv.requestRedraw();
          }
          return true;
        },
        move: ({ x: x2, y }) => {
          if (Z.drawing) {
            mv.requestRedraw();
            const p0 = Z.drawing.pts[0];
            if (p0 && Z.drawing.pts.length >= 3) {
              const [fx, fy] = mv.lonLatToScreen(p0.lon, p0.lat);
              if (Math.hypot(x2 - fx, y - fy) <= 12) return "pointer";
            }
            return "crosshair";
          }
          const cur = Z.sel && find(Z.sel);
          if (cur && (hitVertex(cur, x2, y, 10) >= 0 || hitMid(cur, x2, y, 8) >= 0)) return "grab";
          for (const z of data().lista) if (hitVertex(z, x2, y, 10) >= 0) return "grab";
          for (const z of data().lista) if (inside(z, x2, y)) return "pointer";
          return "default";
        },
        key: (e) => {
          if (e.ctrlKey || e.metaKey || e.altKey) return false;
          const k2 = e.key;
          if (Z.drawing) {
            if (k2 === "Escape") cancelDraw();
            else if (k2 === "Backspace" || k2 === "Delete") undoVertex();
            else if (k2 === "Enter") finish();
            else return false;
            e.preventDefault();
            return true;
          }
          if (Z.sel && (k2 === "Delete" || k2 === "Backspace") && Z.selV >= 0) {
            e.preventDefault();
            deleteVertex();
            return true;
          }
          if (Z.sel && k2 === "Escape") {
            Z.sel = null;
            Z.selV = -1;
            renderList2();
            renderForm();
            mv.requestRedraw();
            return true;
          }
          return false;
        },
        context: () => {
          if (Z.drawing) undoVertex();
        },
        onEnd: () => {
          Z.drawing = null;
          Z.drag = null;
          syncDraw();
        }
      };
      // ---------- dibujo sobre el mapa
      let rockPat = null;
      const rockPattern = (ctx) => {
        if (rockPat) return rockPat;
        const c = document.createElement("canvas");
        c.width = c.height = 14;
        const g = c.getContext("2d");
        g.fillStyle = "rgba(235,238,242,0.55)";
        for (const [px2, py2, r] of [[3, 3, 1.6], [10, 5, 1.2], [6, 10, 1.9], [12, 12, 1]]) {
          g.beginPath();
          g.arc(px2, py2, r, 0, Math.PI * 2);
          g.fill();
        }
        rockPat = ctx.createPattern(c, "repeat");
        return rockPat;
      };
      const label = (ctx, z, pts, active) => {
        let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity, cx = 0, cy = 0;
        for (const [px2, py2] of pts) {
          minX = Math.min(minX, px2);
          maxX = Math.max(maxX, px2);
          minY = Math.min(minY, py2);
          maxY = Math.max(maxY, py2);
          cx += px2;
          cy += py2;
        }
        if (maxX - minX < 36 && maxY - minY < 24) return;
        cx /= pts.length;
        cy /= pts.length;
        const c = colors(z);
        const sub = z.tipo === "vegetacion" ? labelOf(cat().especies, z.especie) : labelOf(cat().suelos, z.suelo) + (z.piedra ? " · rocosa" : "");
        ctx.font = "600 12px system-ui,sans-serif";
        const w1 = ctx.measureText(z.nombre).width;
        ctx.font = "11px system-ui,sans-serif";
        const w2 = ctx.measureText(sub).width;
        const w = Math.max(w1, w2) + 12, hh = 32;
        ctx.fillStyle = "rgba(13,17,23,0.78)";
        ctx.strokeStyle = c.s;
        ctx.lineWidth = 1;
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(cx - w / 2, cy - hh / 2, w, hh, 6);
        else ctx.rect(cx - w / 2, cy - hh / 2, w, hh);
        ctx.fill();
        ctx.stroke();
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillStyle = c.t;
        ctx.font = "600 12px system-ui,sans-serif";
        ctx.fillText(z.nombre, cx, cy - 7);
        ctx.fillStyle = "#9fb0c4";
        ctx.font = "11px system-ui,sans-serif";
        ctx.fillText(sub + (vegOff(z) ? " (inactiva)" : ""), cx, cy + 8);
        void active;
      };
      const drawZone = (ctx, z, active, sel) => {
        const pts = scr(z), c = colors(z), off = vegOff(z);
        ctx.save();
        ctx.beginPath();
        pts.forEach(([px2, py2], i2) => i2 ? ctx.lineTo(px2, py2) : ctx.moveTo(px2, py2));
        ctx.closePath();
        ctx.globalAlpha = off ? 0.55 : 1;
        ctx.fillStyle = c.f;
        ctx.fill();
        if (isRock(z)) {
          ctx.fillStyle = rockPattern(ctx);
          ctx.fill();
        }
        ctx.setLineDash(off ? [6, 5] : []);
        ctx.lineJoin = "round";
        if (sel) {
          ctx.lineWidth = 5;
          ctx.strokeStyle = "rgba(13,17,23,0.85)";
          ctx.stroke();
        }
        ctx.lineWidth = sel ? 2.6 : 1.8;
        ctx.strokeStyle = c.s;
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.globalAlpha = 1;
        label(ctx, z, pts, active);
        if (active) {
          if (sel) {
            for (let i2 = 0; i2 < pts.length; i2++) {
              const a = pts[i2], b = pts[(i2 + 1) % pts.length];
              if (Math.hypot(a[0] - b[0], a[1] - b[1]) < 30) continue;
              ctx.beginPath();
              ctx.arc((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 3.5, 0, Math.PI * 2);
              ctx.fillStyle = "rgba(255,255,255,0.55)";
              ctx.fill();
            }
          }
          pts.forEach(([px2, py2], i2) => {
            const big = sel && i2 === Z.selV;
            ctx.beginPath();
            ctx.arc(px2, py2, sel ? big ? 7 : 5.5 : 3, 0, Math.PI * 2);
            ctx.fillStyle = sel ? big ? "#4cc2ff" : "#ffffff" : c.s;
            ctx.fill();
            ctx.lineWidth = 2;
            ctx.strokeStyle = sel ? c.s : "rgba(13,17,23,0.8)";
            ctx.stroke();
          });
        }
        ctx.restore();
      };
      const drawDraft = (ctx) => {
        const d = Z.drawing;
        const c = colors({ tipo: d.tipo, piedra: false });
        const pts = d.pts.map((p) => mv.lonLatToScreen(p.lon, p.lat));
        ctx.save();
        if (pts.length >= 3) {
          ctx.beginPath();
          pts.forEach(([px2, py2], i2) => i2 ? ctx.lineTo(px2, py2) : ctx.moveTo(px2, py2));
          ctx.closePath();
          ctx.fillStyle = c.f;
          ctx.fill();
        }
        ctx.beginPath();
        pts.forEach(([px2, py2], i2) => i2 ? ctx.lineTo(px2, py2) : ctx.moveTo(px2, py2));
        if (mv.mouse && pts.length && st.tool === "zonas") ctx.lineTo(mv.mouse[0], mv.mouse[1]);
        ctx.lineWidth = 4.5;
        ctx.strokeStyle = "rgba(13,17,23,0.8)";
        ctx.stroke();
        ctx.lineWidth = 2.2;
        ctx.strokeStyle = c.s;
        ctx.setLineDash([7, 5]);
        ctx.stroke();
        ctx.setLineDash([]);
        pts.forEach(([px2, py2], i2) => {
          ctx.beginPath();
          ctx.arc(px2, py2, i2 === 0 && pts.length >= 3 ? 8 : 5, 0, Math.PI * 2);
          ctx.fillStyle = i2 === 0 ? c.s : "#ffffff";
          ctx.fill();
          ctx.lineWidth = 2;
          ctx.strokeStyle = "rgba(13,17,23,0.9)";
          ctx.stroke();
        });
        ctx.restore();
      };
      const unOverlay = mv.addOverlay((ctx) => {
        const z = data(), active = st.tool === "zonas";
        for (const q of z.lista) if (q.id !== Z.sel) drawZone(ctx, q, active, false);
        const s0 = Z.sel && find(Z.sel);
        if (s0) drawZone(ctx, s0, active, true);
        if (Z.drawing) drawDraft(ctx);
      });
      disposers.push(unOverlay);
      const api = {
        start() {
          mv.setToolHandler(handler);
          cardZ.d.open = true;
          syncDraw();
          renderForm();
          mv.requestRedraw();
        },
        stop(silent) {
          Z.drawing = null;
          Z.drag = null;
          if (!silent && mv.toolHandler === handler) mv.setToolHandler(null);
          syncDraw();
          renderForm();
          mv.requestRedraw();
        },
        sync() {
          syncDraw();
          renderForm();
          mv.requestRedraw();
        },
        /** Reemplaza todo settings.zonas (al cargar / importar / pista nueva). */
        setAll(z, quiet) {
          zuiPut(zonasLimpiar(z) || zonasDefault());
          Z.drawing = null;
          Z.drag = null;
          if (Z.sel && !find(Z.sel)) Z.sel = null;
          Z.selV = -1;
          syncDraw();
          if (quiet) {
            renderList2();
            renderForm();
            syncTop();
            mv.requestRedraw();
          } else commit();
        },
        get: () => zuiGet(),
        startDraw,
        finish,
        cancelDraw,
        select: (id) => select(id, true),
        get selected() {
          return Z.sel;
        },
        get drawing() {
          return Z.drawing ? { tipo: Z.drawing.tipo, n: Z.drawing.pts.length } : null;
        }
      };
      renderList2();
      renderForm();
      syncTop();
      return api;
    })();
    /*ZUI-ED-END*/
'''
anchor = '''    function setTool(id) {
      if (st.tool === id) return;
      selfTool = true;'''
assert s.count(anchor) == 1
s = s.replace(anchor, EDITOR + anchor)

# ---------------------------------------------------------------- 5) main.js: settings, editor, autoguardado, generate
rep('''  var saveSettings = () => {
    try {
      localStorage.setItem("rally.settings", JSON.stringify(settings));''', '''  /*ZUI*/settings.zonas = zonasLimpiar(settings.zonas) || zonasDefault();
  var saveSettings = () => {
    try {
      localStorage.setItem("rally.settings", JSON.stringify(settings));''')
rep('''      store: libStore,
      mapView,''', '''      store: libStore,
      mapView,
      zonas: { get: () => settings.zonas, set: (z) => { settings.zonas = z; saveSettings(); } } /*ZUI*/,''')
rep('''          vegetationDensity: settings.vegetationDensity,
          pipeline: "v2",''', '''          vegetationDensity: settings.vegetationDensity,
          zonas: zonasClone(ov ? ov.zonas || null : settings.zonas) /*ZUI*/,
          pipeline: "v2",''')
rep('''      const sig = JSON.stringify([closed, pts.map((p) => [+p.lon.toFixed(7), +p.lat.toFixed(7), p.a || 0])]);
      const dup = libStore.list().some((x2) => JSON.stringify([!!x2.closed, x2.points.map((p) => [+p.lon.toFixed(7), +p.lat.toFixed(7), p.a || 0])]) === sig);''',
    '''      const zsig = (z) => z && (z.lista && z.lista.length || z.modoConstrucciones === "ninguna" || z.modoVegetacion === "manual") ? JSON.stringify(z) : 0;
      const sig = JSON.stringify([closed, pts.map((p) => [+p.lon.toFixed(7), +p.lat.toFixed(7), p.a || 0]), zsig(zsAuto)]);
      const dup = libStore.list().some((x2) => JSON.stringify([!!x2.closed, x2.points.map((p) => [+p.lon.toFixed(7), +p.lat.toFixed(7), p.a || 0]), zsig(x2.zonas)]) === sig) /*ZUI*/;''')
rep('''  function autoSaveTrack(pts, closed) {
    try {''', '''  function autoSaveTrack(pts, closed, zsAuto = settings.zonas /*ZUI*/) {
    try {''')
rep('''        roadWidth: settings.roadWidth
      });
    } catch {
    }
    qsel("#screenTracks").classList.contains("on") && renderHomeTracks();''', '''        roadWidth: settings.roadWidth,
        zonas: zonasClone(zsAuto) /*ZUI*/
      });
    } catch {
    }
    qsel("#screenTracks").classList.contains("on") && renderHomeTracks();''')
rep('''    autoSaveTrack(i2, ov ? !!ov.closed : !!mapView.closed);''',
    '''    autoSaveTrack(i2, ov ? !!ov.closed : !!mapView.closed, ov ? ov.zonas || null : settings.zonas) /*ZUI*/;''')

# ---------------------------------------------------------------- aplicar reemplazos (revirtiendo antes)
for old, new in REPL:
    if new in s:
        s = s.replace(new, old)
for old, new in REPL:
    n = s.count(old)
    assert n == 1, ("ancla no encontrada o repetida (%d): %r" % (n, old[:90]))
    s = s.replace(old, new)

# ---------------------------------------------------------------- 6) ayuda
HELP_NAV = '<!--ZUI-NAV-BEGIN--><a class="sub" href="#ed-zonas">Zonas y entorno</a><!--ZUI-NAV-END-->\n  '
HELP_SEC = '''<!--ZUI-HELP-BEGIN-->
<h3 id="ed-zonas">Zonas y entorno</h3>
<p>El panel <b>Zonas y entorno</b> (a la derecha, debajo de «Forma del nodo») decide qué se genera alrededor del camino y permite dibujar zonas propias sobre el mapa. Todo se guarda con la pista y se aplica tanto al <b>conducir</b> como al <b>exportar</b>.</p>
<table>
<tr><th>Opción</th><th>Qué hace</th></tr>
<tr><td><b>Construcciones</b></td><td><b>Automático</b>: casas y edificios como hasta ahora. <b>Sin construcciones</b>: no se genera ninguna (ni colisión ni casas en el zip de exportación).</td></tr>
<tr><td><b>Vegetación</b></td><td><b>Automática</b>: árboles y pasto según el mapa, como hasta ahora. <b>Manual (zonas)</b>: no hay vegetación automática; solo crece dentro de las zonas de vegetación que dibujes.</td></tr>
</table>
<h4>Dibujar una zona</h4>
<ol>
  <li>Tocá <b>+ Zona de vegetación</b> o <b>+ Zona de terreno</b> (o el botón <b>Zonas</b> de la barra del mapa). El mapa pasa al modo <b>Zonas</b>: los clics ya no agregan puntos al trazado.</li>
  <li>Marcá los vértices del polígono con clics (o toques) sobre el mapa. Arrastrar el mapa lo sigue desplazando.</li>
  <li>Para cerrar: <b>doble clic</b>, clic en el <b>primer vértice</b>, <kbd>Enter</kbd> o <b>✓ Cerrar zona</b>. Hacen falta al menos 3 vértices.</li>
  <li><kbd>Retroceso</kbd> / <kbd>Supr</kbd> (o clic derecho, o <b>⌫</b>) borra el último vértice; <kbd>Esc</kbd> o <b>✕</b> cancela la zona.</li>
  <li>Elegí los parámetros en el formulario de la zona seleccionada (abajo de la lista de zonas).</li>
</ol>
<h4>Editar zonas</h4>
<ul>
  <li>En modo <b>Zonas</b>: clic dentro de una zona la selecciona (también tocándola en la lista). Arrastrá un <b>vértice</b> para moverlo; arrastrá el <b>punto medio</b> de un lado para agregar un vértice; <kbd>Supr</kbd> o <b>Borrar vértice</b> quita el vértice seleccionado.</li>
  <li><b>Borrar zona</b> la elimina. <b>Encuadrar</b> centra el mapa en ella.</li>
  <li>En los modos Dibujar, Mover todo y Calcar camino las zonas se ven pero no se editan. <kbd>Esc</kbd> (sin zona seleccionada) vuelve a Dibujar.</li>
  <li>Colores: <b style="color:#5ad17a">verde</b> vegetación, <b style="color:#d0904f">marrón</b> terreno, <b style="color:#c3c9d1">gris con puntos</b> zona rocosa. Una zona de vegetación con borde punteado está inactiva porque Vegetación está en Automática.</li>
</ul>
<h4>Parámetros</h4>
<table>
<tr><th>Zona</th><th>Campo</th><th>Qué es</th></tr>
<tr><td rowspan="4">Vegetación</td><td>Especie</td><td>Latifoliado (hoja ancha), pino, eucalipto, arbustos o pastizal alto.</td></tr>
<tr><td>Tamaño</td><td>Escala de altura, de 0,5 a 2 (1 = normal).</td></tr>
<tr><td>Variación</td><td>Diferencia de tamaño entre ejemplares, de 0 a 50 %.</td></tr>
<tr><td>Densidad</td><td>0 = nada, 1 = bosque normal, 2 = muy denso.</td></tr>
<tr><td rowspan="3">Terreno</td><td>Tipo de suelo</td><td>Grava, tierra, pasto, barro, arena, roca o asfalto: cambia el color base y el agarre.</td></tr>
<tr><td>Rugosidad</td><td>Relieve adicional del suelo, de 0 (liso) a 3 (muy rugoso). Es geometría real: también sale en la exportación a Blender / RBR.</td></tr>
<tr><td>Zona rocosa</td><td>Pinta el suelo con textura de piedra (en el simulador y en <code>textura_suelo.png</code>), agrega más piedras sueltas y usa como mínimo rugosidad 2.</td></tr>
</table>
<div class="note">Las zonas se guardan con la pista (Guardar, tramos guardados, exportar/importar JSON) y se recuperan al abrirla. Los formatos GPX, KML y GeoJSON solo llevan el trazado, sin zonas. Las pistas viejas, sin zonas, se abren con Construcciones y Vegetación en Automático.</div>
<!--ZUI-HELP-END-->
'''
HELP_ANCHOR_NAV = '<a class="sub" href="#ed-gen">'
HELP_ANCHOR_SEC = '<h3 id="ed-gen">'


def patch_help(t):
    t = re.sub(r"<!--ZUI-NAV-BEGIN-->.*?<!--ZUI-NAV-END-->\n  ", "", t, flags=re.S)
    t = re.sub(r"<!--ZUI-HELP-BEGIN-->.*?<!--ZUI-HELP-END-->\n\n?", "", t, flags=re.S)
    if t.count(HELP_ANCHOR_NAV) != 1 or t.count(HELP_ANCHOR_SEC) != 1:
        return None
    t = t.replace(HELP_ANCHOR_NAV, HELP_NAV + HELP_ANCHOR_NAV)
    t = t.replace(HELP_ANCHOR_SEC, HELP_SEC + "\n" + HELP_ANCHOR_SEC)
    return t


for rel in ("src/help/ayuda.html", "docs/ayuda.html"):
    fp = os.path.join(ROOT, rel)
    if os.path.exists(fp):
        t = patch_help(open(fp, encoding="utf-8").read())
        if t is None:
            print("AVISO: no se encontraron las anclas de ayuda en", rel)
        else:
            open(fp, "w", encoding="utf-8").write(t)

# docs/AYUDA.md: mención breve (idempotente)
md = os.path.join(ROOT, "docs", "AYUDA.md")
if os.path.exists(md):
    t = open(md, encoding="utf-8").read()
    t = re.sub(r"<!--ZUI-MD-BEGIN-->.*?<!--ZUI-MD-END-->\n\n?", "", t, flags=re.S)
    blk = ("<!--ZUI-MD-BEGIN-->\n### Zonas y entorno\n\n"
           "En el editor, el panel **Zonas y entorno** permite: Construcciones *Automático* / *Sin construcciones*; "
           "Vegetación *Automática* / *Manual (zonas)*; y dibujar polígonos (**+ Zona de vegetación**, **+ Zona de terreno**, "
           "modo **Zonas** del mapa) con especie, tamaño, variación y densidad, o tipo de suelo, rugosidad y *zona rocosa* "
           "(textura de piedra y mucha rugosidad). Doble clic o clic en el primer vértice cierra la zona; Supr/Retroceso borra "
           "el último vértice; Esc cancela. Se guarda con la pista y se aplica al conducir y al exportar. "
           "Detalle en [ayuda web](ayuda.html#ed-zonas).\n<!--ZUI-MD-END-->\n\n")
    m = re.search(r"^## 3\. ", t, flags=re.M)
    t = t[:m.start()] + blk + t[m.start():] if m else t.rstrip("\n") + "\n\n" + blk
    open(md, "w", encoding="utf-8").write(t)

# ayuda ya incrustada en index.html por patch_export.py (cadena JSON EXP_HELP)
enc = lambda x: json.dumps(x)[1:-1].replace("</", "<\\/")
m = re.search(r'var EXP_HELP = (".*?");\n', s)
if m:
    help_txt = json.loads(m.group(1).replace("<\\/", "</"))
    t = patch_help(help_txt)
    if t is not None:
        s = s[:m.start(1)] + json.dumps(t).replace("</", "<\\/") + s[m.end(1):]
    else:
        print("AVISO: EXP_HELP sin anclas; no se agregó la sección de ayuda incrustada")

open(path, "w", encoding="utf-8").write(s)
print("OK zonas UI", len(s))
