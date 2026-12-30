#!/usr/bin/env python3
"""Relieve más fiel: limpia las lomas falsas de los datos de altura y deja de fábrica el relieve sin exagerar ni agregar cerros.
Idempotente. Uso: python3 tools/patch_alturas.py [index.html]"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(path, encoding="utf-8", newline="").read()
if "/*ALTURAS-BEGIN*/" in s:
    print("alturas: ya aplicado"); sys.exit(0)

def r(a, b, n=1):
    global s
    assert s.count(a) == n, ("ancla", s.count(a), a[:90])
    s = s.replace(a, b)

r("  async function buildWorld(i2, t = {}, e) {", '''  /*ALTURAS-BEGIN*/
  /** Limpia los datos de altura. Los públicos salen de radar, con un punto cada 30 m y varios metros de error: en un campo parejo
      aparecen lomas y pozos que no existen. En cada lugar se compara cuánto varía el terreno con lo que varía por error (en metros):
      si es parecido se alisa, y si es mucho más (sierras, barrancos) queda como estaba. */
  async function alLimpiar(D, k, tick) {
    if (!(k > 0)) return D;
    const { nx, nz, dx } = D, n = nx * nz, h = Float32Array.from(D.h), bl = async (A, m) => gaussianBlurGrid(Float32Array.from(A), nx, nz, m / dx, tick);
    const a = await bl(h, 14), b = await bl(a, 38), o = new Float32Array(n);
    for (const [A, B, ru] of [[h, a, 0.55], [a, b, 1]]) {
      const e = new Float32Array(n), t = (ru * k) ** 2;
      for (let i = 0; i < n; i++) e[i] = (A[i] - B[i]) ** 2;
      const E = await bl(e, 45);
      for (let i = 0; i < n; i++) o[i] += (A[i] - B[i]) * Math.max(0, 1 - t / Math.max(E[i], 1e-6));
    }
    for (let i = 0; i < n; i++) o[i] += b[i];
    return { ...D, h: o };
  }
  /** Ajustes guardados con los valores de fábrica viejos: pasan a los nuevos. Lo que se había elegido a mano no se toca. */
  function alAjustes(a) {
    if (typeof a.demLimpieza === "number") return a;
    a.demLimpieza = 1;
    if (a.verticalExaggeration === 1.3) a.verticalExaggeration = 1;
    if (a.mountainRelief === 1) a.mountainRelief = 0;
    return a;
  }
  /*ALTURAS-END*/
  async function buildWorld(i2, t = {}, e) {''')
r("let R = i2.dem, C = makeDemSampler(R)", '''// el mapa demo y los modelos de elevación propios (más finos que los públicos) van como vienen
    let R = i2.source && i2.source.synthetic || i2.meta && i2.meta.demZoom > 15 ? i2.dem : await alLimpiar(i2.dem, t.demLimpieza ?? 1, c), C = makeDemSampler(R)''')
r("    verticalExaggeration: 1.3,\n    roughnessScale: 1,", "    verticalExaggeration: 1,\n    roughnessScale: 1,")
r("    roadSurface: 0,\n    mountainRelief: 1\n  };", "    roadSurface: 0,\n    mountainRelief: 0,\n    demLimpieza: 1\n  };")
r('''      JSON.parse(localStorage.getItem("rally.settings") || "{}")
''', '''      alAjustes(JSON.parse(localStorage.getItem("rally.settings") || "{}"))
''')
r('    ["mountainRelief", "Relieve extra y rocas en montaña", "×", 0, 3, 0.1, 1],', '    ["demLimpieza", "Quitar lomas falsas de los datos de altura", "×", 0, 3, 0.1, 1],\n    ["mountainRelief", "Relieve inventado y rocas en montaña", "×", 0, 3, 0.1, 1],')
r("          mountainRelief: settings.mountainRelief,\n", "          mountainRelief: settings.mountainRelief,\n          demLimpieza: settings.demLimpieza,\n")
r('''      for (let i = 0; i <= k; i++) K[at(i)] = h;
''', '''      // los 20 m pegados al arco van a nivel; el resto acompaña al terreno, para no cortar el cerro ni quedar en el aire
      const pl = Math.round(20 / ds), q = Math.round(10 / ds);
      let dt = 0;
      if (J && k > pl + q) {
        for (let i = 0; i < q; i++) dt += J[at(i)] / q;
        dt = Math.max(-2, Math.min(2, dt - h)) * Math.min(1, ((k - pl) * ds / 30) ** 2);
      }
      for (let i = 0; i <= k; i++) K[at(i)] = h + dt * Math.max(0, (k - pl - i) / (k - pl)) ** 2;
''')
r("function llAplanar(K, v, gMax, rMin) {", "function llAplanar(K, v, gMax, rMin, J) {")
r("llAplanar(K, v, a.maxRoadGrade, a.minVertRadius);", "llAplanar(K, v, a.maxRoadGrade, a.minVertRadius, J);")
open(path, "w", encoding="utf-8", newline="").write(s)
print("alturas: OK")
