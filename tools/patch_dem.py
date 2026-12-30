#!/usr/bin/env python3
"""Alturas medidas en el suelo: Mapterhorn (láser donde hay, Copernicus en el resto) y, si no responde, AWS como antes.
Curvas de nivel rotuladas en la vista Alturas. Va después de patch_alturas.py. Idempotente. Uso: python3 tools/patch_dem.py [index.html]"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(path, encoding="utf-8", newline="").read()
if "/*DEM-SUELO*/" in s:
    print("dem: ya aplicado"); sys.exit(0)

def r(a, b, n=1):
    global s
    assert s.count(a) == n, ("ancla", s.count(a), a[:90])
    s = s.replace(a, b)

r('''  var DEFAULT_DEM_SOURCES = [
''', '''  var DEFAULT_DEM_SOURCES = [
    /*DEM-SUELO*/
    {
      id: "mapterhorn",
      name: "Mapterhorn",
      format: "mapterhorn",
      urls: ["https://tiles.mapterhorn.com/{z}/{x}/{y}.webp"],
      maxZoom: 15,
      attribution: "Relieve: © Mapterhorn (láser de cada país y Copernicus DEM)"
    },
''')
r('''    async _demNative(src, z, x2, y, signal, errs) {
''', '''    /** Mapterhorn: cuadros de 512 puntos. Donde hay láser llegan a z13 o más; en el resto, a z12 (unos 30 m) y se interpola.
        "nativo" dice de qué zoom salió: 13 o más es láser. */
    async _demSuelo(src, z, x2, y, signal) {
      const pide = (m, a, b) => this._shared(this._parents, `mh/${m}/${a}/${b}`, async (sg) => {
        const url = fill2(src.urls[0], m, a, b);
        let r;
        try {
          r = await this._bytes(url, { signal: sg, service: "elevación" });
        } catch (e) {
          if (e && e.kind === "http" && e.status === 404) return null;
          throw e;
        }
        let img;
        try {
          img = await decodeImageBlob(new Blob([r.bytes], { type: "image/webp" }));
        } catch (e) {
          throw new TileError(`${hostOf(url)} devolvió algo que no es una imagen de elevación válida. URL: ${url}`, { url, kind: "imagen", cause: e });
        }
        if (img.width !== 512 || img.height !== 512) throw new TileError(`El cuadro de elevación de ${hostOf(url)} tiene otro tamaño. URL: ${url}`, { url, kind: "imagen" });
        const h = terrariumToHeights(img.data, 512 * 512);
        for (let i = 0; i < h.length; i++) if (!(h[i] > -1e3 && h[i] < 9500)) h[i] = NaN;
        return h;
      }, signal);
      if (z < 1) throw new TileError("Zoom sin datos de elevación.", { kind: "http", status: 404 });
      // si un cuadro falla se usa el que lo contiene, con menos detalle: mezclar con otra fuente dejaría un escalón en el terreno
      let m = z - 1, P = null, err = null, f = 0;
      for (; m >= 0 && !P && f < 3; m--) try {
        P = await pide(m, x2 >> z - m, y >> z - m);
      } catch (e) {
        if (e && e.name === "AbortError") throw e;
        err = e, f++;
      }
      if (!P && err) throw err;
      if (!P) throw new TileError("No hay datos de elevación en esta zona.", { kind: "http", status: 404 });
      m++;
      const o = new Float32Array(65536), k = 2 ** (z - 1 - m), px = x2 >> z - m, py = y >> z - m, X0 = x2 * 256 / k, Y0 = y * 256 / k, n = 2 ** m;
      if (k === 1) {
        for (let j = 0; j < 256; j++) for (let i = 0; i < 256; i++) o[j * 256 + i] = P[(Y0 - py * 512 + j) * 512 + X0 - px * 512 + i];
        return { width: 256, height: 256, data: o, nativo: m };
      }
      // interpolación suave (Catmull-Rom); usa los cuadros vecinos para que no quede un escalón en la unión
      const T = /* @__PURE__ */ new Map([[px + "/" + py, P]]), a0 = Math.floor(X0 - 1.5) >> 9, a1 = Math.floor(X0 + 256 / k + 1.5) >> 9, b0 = Math.floor(Y0 - 1.5) >> 9, b1 = Math.floor(Y0 + 256 / k + 1.5) >> 9, L = [];
      for (let b = b0; b <= b1; b++) for (let a = a0; a <= a1; a++) if (b >= 0 && b < n && !T.has(a + "/" + b)) L.push(pide(m, (a + n) % n, b).then((t) => T.set(a + "/" + b, t)).catch((e) => {
        if (e && e.name === "AbortError") throw e;
      }));
      await Promise.all(L);
      const v = (x, y3) => {
        const t = T.get((x >> 9) + "/" + (y3 >> 9));
        return t ? t[(y3 & 511) * 512 + (x & 511)] : P[Math.max(0, Math.min(511, y3 - py * 512)) * 512 + Math.max(0, Math.min(511, x - px * 512))];
      }, w = (t) => [((2 - t) * t - 1) * t / 2, ((3 * t - 5) * t * t + 2) / 2, ((4 - 3 * t) * t + 1) * t / 2, (t - 1) * t * t / 2], x3 = Math.floor(X0 - 0.5) - 1, y3 = Math.floor(Y0 - 0.5) - 1, W = Math.ceil(256 / k) + 5, G = new Float32Array(W * W);
      for (let j = 0; j < W; j++) for (let i = 0; i < W; i++) G[j * W + i] = v(x3 + i, y3 + j);
      for (let j = 0; j < 256; j++) {
        const fy = Y0 + (j + 0.5) / k - 0.5, iy = Math.floor(fy), wy = w(fy - iy);
        for (let i = 0; i < 256; i++) {
          const fx = X0 + (i + 0.5) / k - 0.5, ix = Math.floor(fx), wx = w(fx - ix);
          let h = 0;
          for (let q = 0; q < 4; q++) for (let p = 0; p < 4; p++) h += wy[q] * wx[p] * G[(iy - 1 - y3 + q) * W + ix - 1 - x3 + p];
          o[j * 256 + i] = h;
        }
      }
      return { width: 256, height: 256, data: o, nativo: m };
    }
    async _demNative(src, z, x2, y, signal, errs) {
      if (src.format === "mapterhorn") return this._demSuelo(src, z, x2, y, signal);
''')
# de qué salieron las alturas del área, para limpiar solo lo que hace falta
r("            demG.ok++;\n", "            demG.ok++;\n            demG.nativo = Math.min(demG.nativo ?? 99, $e.nativo ?? 0), (demG.src = demG.src || new Set()).add($e.src);\n")
r("        demZoom: re,\n", "        demZoom: re,\n        demNativo: df || dt ? 0 : demG.nativo ?? 0,\n")
r("    for (let _t = 0; _t < vt.length; _t++) vt[_t] > -1e3 || (vt[_t] = NaN);", '''    demG.src && demG.src.size > 1 && f.push("Las alturas salieron de dos fuentes distintas porque una falló a mitad de la descarga: puede haber escalones. Conviene volver a generar en un rato.");
    for (let _t = 0; _t < vt.length; _t++) vt[_t] > -1e3 || (vt[_t] = NaN);''')
# en el borde de cada cuadro la pendiente se medía con la mitad del salto y quedaba una raya
r("const dzdx = (at(i2 + 1, j) - at(i2 - 1, j)) / (2 * mpp) * exag;", "const dzdx = (at(i2 + 1, j) - at(i2 - 1, j)) / ((i2 && i2 < W - 1 ? 2 : 1) * mpp) * exag;")
r("const dzdy = (at(i2, j + 1) - at(i2, j - 1)) / (2 * mpp) * exag;", "const dzdy = (at(i2, j + 1) - at(i2, j - 1)) / ((j && j < H - 1 ? 2 : 1) * mpp) * exag;")
r('''i2.meta && i2.meta.demZoom > 15 ? i2.dem : await alLimpiar(i2.dem, t.demLimpieza ?? 1, c)''', '''i2.meta && (i2.meta.demZoom > 15 || i2.meta.demNativo > 12) ? i2.dem : await alLimpiar(i2.dem, (t.demLimpieza ?? 1) * (i2.meta && i2.meta.demNativo === 12 ? 0.4 : 1), c)''')
r("// el mapa demo y los modelos de elevación propios (más finos que los públicos) van como vienen", "// el mapa demo, el láser y los modelos de elevación propios van como vienen; Copernicus tiene menos error que los datos viejos")
r("Los públicos salen de radar, con un punto cada 30 m y varios metros de error", "Los que salen de radar traen un punto cada 30 m y algunos metros de error")
r("Mapa real: Esri World Imagery + AWS Terrain + OpenStreetMap", "Mapa real: Esri World Imagery + Mapterhorn + OpenStreetMap")
r("Relieve: AWS Terrain Tiles (Mapzen)\";\n  var CACHE_KEY = \"rally.loadbg.v2\"", "Relieve: © Mapterhorn\";\n  var CACHE_KEY = \"rally.loadbg.v3\"")
# curvas rotuladas
r("z === 13 ? 25 : z === 14 ? 10 : 5;", "z === 13 ? 25 : z === 14 ? 10 : z < 17 ? 5 : 2;")
r('''  function demTileToRgba(dem, z, y) {
''', '''  /** Lugares para escribir la altura de las curvas: hasta cuatro por cuadro, lejos del borde, con la dirección de la curva. */
  function demRotulos(dem, z) {
    const W = dem.width, h = dem.data, iv = contourInterval(z), o = [];
    for (let c = 0; c < 4; c++) {
      const cx = W * (c % 2 ? 0.75 : 0.25), cy = W * (c > 1 ? 0.75 : 0.25);
      let m = null, bd = 1e9;
      for (let j = Math.round(cy - W * 0.17); j < cy + W * 0.17; j += 2) for (let i = Math.round(cx - W * 0.17); i < cx + W * 0.17; i++) {
        const p = j * W + i, a = Math.floor(h[p] / iv), b = Math.floor(h[p + 1] / iv), e = Math.floor(h[p + W] / iv);
        if (a === b && a === e) continue;
        const n = Math.max(a, b, e), d = Math.hypot(i - cx, j - cy) - (n % 5 ? 0 : W * 0.1);
        if (d < bd) bd = d, m = [i, j, n];
      }
      if (!m) continue;
      const p = m[1] * W + m[0], g = 6, gx = h[p + g] - h[p - g], gy = h[p + g * W] - h[p - g * W];
      let an = Math.atan2(gx, -gy);
      an > Math.PI / 2 ? an -= Math.PI : an < -Math.PI / 2 && (an += Math.PI);
      if (Number.isFinite(an)) o.push([m[0] / W, m[1] / W, an, m[2] * iv]);
    }
    return o;
  }
  function demTileToRgba(dem, z, y) {
''')
r("    return { width: W, height: H, data: out };\n  }\n\n  // src/geo/mapview.js", "    return { width: W, height: H, data: out, rot: demRotulos(dem, z) };\n  }\n\n  // src/geo/mapview.js")
r("          this._cache.set(job.k, { cv, t: this._frame || 0 });", "          this._cache.set(job.k, { cv, t: this._frame || 0, rot: img.rot });")
r('''      missing.sort((a, b) => a[0] - b[0]);
      for (const [d, mx, my] of missing''', '''      if (this.mapMode === "dem") {
        // altura de cada curva, sin encimar los carteles
        const P = [];
        ctx.save();
        ctx.font = "600 11px Inter, system-ui, sans-serif";
        ctx.textAlign = "center", ctx.textBaseline = "middle", ctx.lineJoin = "round", ctx.lineWidth = 3.5;
        for (let ty = Math.max(0, y0); ty <= Math.min(n - 1, y1); ty++) for (let tx = x0; tx <= x1; tx++) {
          const e = this._cache.get(this._key(z, (tx % n + n) % n, ty));
          for (const [u, v, an, m] of e && e.rot || []) {
            const X = (tx + u - cx) * tpx + w / 2, Y = (ty + v - cy) * tpx + h3 / 2;
            if (P.some((q) => Math.hypot(q[0] - X, q[1] - Y) < 62)) continue;
            P.push([X, Y]);
            ctx.save();
            ctx.translate(X, Y), ctx.rotate(an);
            ctx.strokeStyle = "rgba(240,246,226,.9)", ctx.fillStyle = "#4a2a12";
            ctx.strokeText(m + " m", 0, 0), ctx.fillText(m + " m", 0, 0);
            ctx.restore();
          }
        }
        ctx.restore();
      }
      missing.sort((a, b) => a[0] - b[0]);
      for (const [d, mx, my] of missing''')
r("Alturas (DEM) muestra los datos de elevación que usa el simulador, con curvas de nivel.</div>", "Alturas (DEM) muestra los datos de elevación que usa el simulador, con curvas de nivel y su altura en metros.</div>")
open(path, "w", encoding="utf-8", newline="").write(s)
print("dem: OK")
