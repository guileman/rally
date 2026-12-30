#!/usr/bin/env python3
"""Editor de mapa: vista "Calles" y etiquetas (rutas, calles y localidades) sobre el satélite y las alturas.
Idempotente. Uso: python3 tools/patch_mapas.py [index.html]"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
f = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(f, encoding="utf-8", newline="").read()
if "/*MAPAS*/" in s:
    print("mapas: ya aplicado"); sys.exit(0)


def r(a, b, n=1):
    global s
    assert s.count(a) == n, ("ancla", s.count(a), a[:100])
    s = s.replace(a, b)


# ---- fuentes. blankTile=false: donde no hay detalle responde 404 en lugar de un cuadro gris
r("  var DEFAULT_TOPO_SOURCES = [\n", '''  /*MAPAS*/
  var esriUrls = (n) => ["server", "services"].map((h) => "https://" + h + ".arcgisonline.com/ArcGIS/rest/services/" + n + "/MapServer/tile/{z}/{y}/{x}?blankTile=false");
  var CALLES_SRC = { id: "esri-calles", name: "Esri World Street Map", urls: esriUrls("World_Street_Map"), maxZoom: 19 };
  var ETIQ_SRC = [
    { id: "esri-rutas", name: "Esri World Transportation", urls: esriUrls("Reference/World_Transportation"), maxZoom: 19 },
    { id: "esri-lugares", name: "Esri World Boundaries and Places", urls: esriUrls("Reference/World_Boundaries_and_Places"), maxZoom: 19 }
  ];
  var CALLES_ATTR = "Mapa de calles © Esri, HERE, Garmin, USGS, OpenStreetMap", ETIQ_ATTR = "Etiquetas © Esri, HERE, Garmin, OpenStreetMap";
  var DEFAULT_TOPO_SOURCES = [
''')
r("    /** Tesela del mapa topográfico (Esri World Topo; respaldo OpenTopoMap). */\n", '''    /** Tesela de una fuente; si en esa zona no llega a tanto detalle, se agranda la del nivel anterior. */
    async _conDetalle(src, z, x2, y, signal) {
      for (let m = Math.min(z, src.maxZoom), n = 0; m >= 0 && n < 5; m--, n++) {
        const errs = [];
        try {
          return await this._satFromSource({ ...src, maxZoom: m }, z, x2, y, signal, errs);
        } catch (e) {
          if (e && e.name === "AbortError") throw e;
          // un 404 sin cabeceras CORS el navegador lo muestra como bloqueo: también es "acá no hay"
          if (![...errs, e].some((q) => q && (q.status === 404 || q.kind === "cors"))) throw this._summarize(`el mapa ${src.name}`, errs.length ? errs : [e]);
        }
      }
      return { width: 256, height: 256, data: new Uint8ClampedArray(256 * 256 * 4), vacia: true };
    }
    /** Tesela del mapa de calles. */
    getStreetTile(z, x2, y, { signal } = {}) {
      this._calles = this._calles || /* @__PURE__ */ new Map();
      return this._shared(this._calles, `${z}/${x2}/${y}`, (sg) => this._conDetalle(CALLES_SRC, z, x2, y, sg), signal);
    }
    /** Etiquetas con fondo transparente: rutas y calles, y encima localidades y límites. */
    getLabelTile(z, x2, y, { signal } = {}) {
      this._etiq = this._etiq || /* @__PURE__ */ new Map();
      return this._shared(this._etiq, `${z}/${x2}/${y}`, async (sg) => {
        const R = await Promise.allSettled(ETIQ_SRC.map((q) => this._conDetalle(q, z, x2, y, sg))), L = R.filter((q) => q.status === "fulfilled").map((q) => q.value);
        if (!L.length) throw R[0].reason;
        const o = new Uint8ClampedArray(L[0].data);
        if (L[1]) for (let p = 0, d = L[1].data; p < o.length; p += 4) {
          const a = d[p + 3] / 255;
          if (!a) continue;
          const b = o[p + 3] / 255 * (1 - a), t = a + b;
          for (let c = 0; c < 3; c++) o[p + c] = (d[p + c] * a + o[p + c] * b) / t;
          o[p + 3] = t * 255;
        }
        return { width: 256, height: 256, data: o };
      }, signal);
    }
    /** Tesela del mapa topográfico (Esri World Topo; respaldo OpenTopoMap). */
''')
# las fallas de estos mapas no cuentan para dar por caído el servidor, que es el mismo del satélite
r('      if (err2 && err2.kind === "http" && err2.status === 404) return;\n', '      if (err2 && (err2.kind === "http" && err2.status === 404 || String(err2.url).includes("blankTile="))) return;\n')
# ---- vista
r("  var MAX_CACHED_TILES = 320;", "  var MAX_CACHED_TILES = 640;")
r('      this.mapMode = "sat";\n', '''      this.mapMode = "sat";
      try {
        this.etiquetas = localStorage.getItem("rbrte.etiquetas") !== "no";
      } catch {
        this.etiquetas = true;
      }
''')
r('/** Vista del mapa: "sat" (satélite), "topo"', '/** Vista del mapa: "sat" (satélite), "calles", "topo"')
r('if (!["sat", "topo", "dem"].includes(mode)', 'if (!["sat", "calles", "topo", "dem"].includes(mode)')
r("    _applyModeAttr() {\n", '''    /** Las etiquetas van sobre el satélite y las alturas; los mapas de calles y topográfico ya traen los nombres. */
    _conEtiquetas() {
      return !!this.etiquetas && (this.mapMode === "sat" || this.mapMode === "dem") && !!this.source && typeof this.source.getLabelTile === "function";
    }
    setLabels(on) {
      this.etiquetas = !!on;
      try {
        localStorage.setItem("rbrte.etiquetas", on ? "si" : "no");
      } catch {
      }
      this._applyModeAttr();
      this._dirty = true;
    }
    _applyModeAttr() {
''')
r('this.ui.attr.textContent = mode === "topo" ?', 'this.ui.attr.textContent = (mode === "calles" ? typeof this.source.getStreetTile === "function" ? CALLES_ATTR : "El mapa demo no tiene calles: se ve el satélite" : mode === "topo" ?')
r('''contourInterval(Math.round(this.view.zoom)) + " m" : info.attribution || "";''', '''contourInterval(Math.round(this.view.zoom)) + " m" : info.attribution || "") + (this._conEtiquetas() ? " · " + ETIQ_ATTR : "");''')
r('      this.mapMode !== "sat" && this._applyModeAttr();\n', "      this._applyModeAttr();\n")
r('''    _key(z, x2, y) {
      return (this.mapMode || "sat") + ":"''', '''    _key(z, x2, y, m) {
      return (m || this.mapMode || "sat") + ":"''')
r('''    _tileCanvas(z, x2, y) {
      const c = this._cache.get(this._key(z, x2, y));''', '''    _tileCanvas(z, x2, y, m) {
      const c = this._cache.get(this._key(z, x2, y, m));''')
r('''    _request(z, x2, y, prio) {
      const k2 = this._key(z, x2, y);''', '''    _request(z, x2, y, prio, m) {
      const k2 = this._key(z, x2, y, m);''')
r('src: this.source, mode: this.mapMode || "sat" };', 'src: this.source, mode: m || this.mapMode || "sat" };')
r('() => job.mode === "dem" ||', '() => job.mode === "etiq" ? job.src.getLabelTile(job.z, job.x, job.y) : job.mode === "calles" && typeof job.src.getStreetTile === "function" ? job.src.getStreetTile(job.z, job.x, job.y) : job.mode === "dem" ||')
r('''      missing.sort((a, b) => a[0] - b[0]);
      for (const [d, mx, my] of missing.slice(0, 40)) {''', '''      if (this._conEtiquetas()) {
        for (let ty = Math.max(0, y0); ty <= Math.min(n - 1, y1); ty++) for (let tx = x0; tx <= x1; tx++) {
          const wx = (tx % n + n) % n, px2 = Math.round((tx - cx) * tpx + w / 2), py2 = Math.round((ty - cy) * tpx + h3 / 2);
          // sin el píxel de solape del fondo: con transparencia se vería doble
          const an = Math.round((tx + 1 - cx) * tpx + w / 2) - px2, al = Math.round((ty + 1 - cy) * tpx + h3 / 2) - py2, cv = this._tileCanvas(z, wx, ty, "etiq");
          if (cv) {
            ctx.drawImage(cv, px2, py2, an, al);
            continue;
          }
          const k3 = this._key(z, wx, ty, "etiq"), ent = this._cache.get(k3);
          if (ent && ent.err && nowT - ent.errT > TILE_RETRY_MS) this._cache.delete(k3);
          if (!this._cache.has(k3)) this._request(z, wx, ty, 500 + Math.hypot(tx + 0.5 - cx, ty + 0.5 - cy), "etiq");
          for (let up = 1; up <= 4 && z - up >= 0; up++) {
            const pc = this._tileCanvas(z - up, wx >> up, ty >> up, "etiq"), q = MAP_TILE_PX / (1 << up);
            if (!pc) continue;
            ctx.drawImage(pc, (wx - (wx >> up << up)) * q, (ty - (ty >> up << up)) * q, q, q, px2, py2, an, al);
            break;
          }
        }
      }
      missing.sort((a, b) => a[0] - b[0]);
      for (const [d, mx, my] of missing.slice(0, 40)) {''')
# ---- botones
r('data-mode="sat">Satélite</button>', 'data-mode="sat">Satélite</button><button class="btn" data-mode="calles">Calles</button>')
r('          <div class="hint" id="mapModeHint">', '          <label class="chk" id="lblEtiq" style="margin-top:6px"><input type="checkbox" id="chkEtiq"> Etiquetas (rutas, calles y localidades)</label>\n          <div class="hint" id="mapModeHint">')
r('''        document.querySelectorAll("#mapModes [data-mode]").forEach((x2) => x2.classList.toggle("on", x2 === b));
      };
    });
''', '''        document.querySelectorAll("#mapModes [data-mode]").forEach((x2) => x2.classList.toggle("on", x2 === b));
        etiqUi();
      };
    });
    const etiq = qsel("#chkEtiq"), etiqUi = () => {
      // los mapas de calles y topográfico traen los nombres dibujados: no se pueden apagar
      const fijo = mapView.mapMode === "calles" || mapView.mapMode === "topo";
      etiq.disabled = fijo;
      etiq.checked = fijo || mapView.etiquetas;
      qsel("#lblEtiq").title = fijo ? "Este mapa ya trae los nombres dibujados." : "Muestra los nombres sobre el mapa. No cambia el circuito.";
    };
    etiq.onchange = () => mapView.setLabels(etiq.checked);
    etiqUi();
''')
open(f, "w", encoding="utf-8", newline="").write(s)
print("OK mapas", len(s))
