#!/usr/bin/env python3
"""Tramos planos y rectos de 50 m antes de la largada y después de la llegada (circuitos abiertos).
world.road pasa a incluirlos; road.s0 y road.s1 son la largada y la llegada sobre el eje. Idempotente.
Uso: python3 tools/patch_largada.py [index.html]"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(path, encoding="utf-8").read()
if "/*LL-BEGIN*/" in s:
    print("largada: ya aplicado"); sys.exit(0)

def r(a, b, n=1):
    global s
    assert s.count(a) == n, ("ancla", s.count(a), a[:90])
    s = s.replace(a, b)

r("  async function buildWorld(i2, t = {}, e) {", '''  /*LL-BEGIN*/
  var LL_LARGO = 50, LL_DENTRO = 25;
  /** Agrega al eje v un tramo recto en cada punta. Se acorta si se sale del mapa o si pisaría otra parte del camino. */
  function llExtender(v, cerrado, b, hw) {
    if (cerrado) return Object.assign(v, { k0: 0, k1: 0 });
    const n = v.n, ds = v.ds, X = v.x, Z = v.z, m = hw + 6, sep = 2 * hw + 6;
    const punta = (fin, otros) => {
      const q = Math.min(n - 1, Math.max(1, Math.round(4 / ds))), i = fin ? n - 1 : 0, j = fin ? n - 1 - q : q, l = Math.hypot(X[i] - X[j], Z[i] - Z[j]) || 1, tx = (X[i] - X[j]) / l, tz = (Z[i] - Z[j]) / l, P = [], N = Math.round(LL_LARGO / ds);
      for (let k = 1; k <= N; k++) {
        const x = X[i] + tx * k * ds, z = Z[i] + tz * k * ds;
        if (x < b.xMin + m || x > b.xMax - m || z < b.zMin + m || z > b.zMax - m) break;
        if (k % 4 === 0) {
          let toca = false;
          // lo que está cerca siguiendo el camino no cuenta
          const libre = Math.round((sep + 14) / ds);
          for (let c = 0; c < n && !toca; c += 4) if (Math.abs(c - i) + k > 2 * libre && Math.hypot(X[c] - x, Z[c] - z) < sep) toca = true;
          for (const o of otros) if (Math.hypot(o[0] - x, o[1] - z) < sep) toca = true;
          if (toca) {
            P.length = Math.max(0, P.length - 4);
            break;
          }
        }
        P.push([x, z]);
      }
      return P;
    };
    const A = punta(false, []), B = punta(true, A), T = A.reverse().concat(Array.from(X, (x, i) => [x, Z[i]]), B);
    return { x: Float64Array.from(T, (p) => p[0]), z: Float64Array.from(T, (p) => p[1]), n: T.length, ds, length: (T.length - 1) * ds, k0: A.length, k1: B.length };
  }
  /** Terreno que ve el perfil: en las puntas, una altura pareja (la media del lugar, sin alejarse mucho de la largada o la llegada). */
  function llTerreno(J, v) {
    const R = Float64Array.from(J), n = v.n;
    for (const [k, i0, borde] of [[v.k0, 0, v.k0], [v.k1, n - v.k1, n - 1 - v.k1]]) {
      if (!k) continue;
      let h = 0;
      for (let i = i0; i < i0 + k; i++) h += J[i];
      h = Math.max(J[borde] - 1.5, Math.min(J[borde] + 1.5, h / k));
      for (let i = i0; i < i0 + k; i++) R[i] = h;
      // la rampa hacia el terreno queda dentro del tramo, y el perfil la suaviza con sus límites de pendiente y curvatura
      const e = Math.min(Math.round(LL_DENTRO / v.ds), Math.floor((n - v.k0 - v.k1) / 5));
      for (let i = 0; i < e; i++) R[i0 ? i0 - 1 - i : k + i] = h;
    }
    return R;
  }
  /** Deja las puntas a nivel y las empalma con el tramo con una curva suave: la más corta que respeta la pendiente y el radio vertical máximos. */
  function llAplanar(K, v, gMax, rMin) {
    const n = v.n, ds = v.ds, util = n - v.k0 - v.k1;
    for (const [k, fin] of [[v.k0, false], [v.k1, true]]) {
      if (!k) continue;
      const at = (i) => fin ? n - 1 - i : i, h = K[at(k >> 1)], tope = Math.min(Math.floor(util * 0.45), Math.round(200 / ds));
      let mejor = null;
      for (let e = Math.min(tope, Math.round(16 / ds)); e <= tope; e += 4) {
        // cúbica desde (h, pendiente 0) hasta la altura y la pendiente que el perfil ya tenía
        const w = e * ds, D = K[at(k + e)] - h, g = (K[at(k + e + 1)] - K[at(k + e - 1)]) / (2 * ds), c2 = 3 * D - g * w, c3 = g * w - 2 * D;
        let gm = 0;
        for (let j = 0; j <= 20; j++) gm = Math.max(gm, Math.abs(2 * c2 * j / 20 + 3 * c3 * j * j / 400) / w);
        const cm = Math.max(Math.abs(2 * c2), Math.abs(2 * c2 + 6 * c3)) / (w * w), mal = Math.max(gm / (gMax * 1.01), cm * rMin);
        if (!mejor || mal < mejor.mal) mejor = { mal, e, c2, c3 };
        if (mal <= 1) break;
      }
      for (let i = 0; i <= k; i++) K[at(i)] = h;
      if (mejor) for (let i = 1; i < mejor.e; i++) {
        const u = i / mejor.e;
        K[at(k + i)] = h + u * u * (mejor.c2 + mejor.c3 * u);
      }
    }
    return K;
  }
  /** 1 en las puntas, 0 en el tramo (para sacarles el peralte y casi toda la rugosidad). */
  function llEn(i, v) {
    const e = 15 / v.ds, d = v.k0 && i < v.k0 + e ? v.k0 + e - i : v.k1 && i > v.n - 1 - v.k1 - e ? i - (v.n - 1 - v.k1 - e) : 0;
    return Math.min(1, d / e);
  }
  /*LL-END*/
  async function buildWorld(i2, t = {}, e) {''')
r("v = resampleByArcLength(M.x, M.z, 0.5), y = v.n,", "v = llExtender(resampleByArcLength(M.x, M.z, 0.5), p, u, h3), y = v.n,")
r("clamp4(Math.round(cum[Math.min(q2, cum.length - 1)] / b), 0, y - 1));", "clamp4(Math.round(cum[Math.min(q2, cum.length - 1)] / b) + v.k0, 0, y - 1));")
r("pK = fill3(vPk), dA = true;", "pK = fill3(vPk), dA = true;\n        for (let q2 = 0; q2 < y; q2++) pK[q2] *= 1 - llEn(q2, v);")
r("K = await solveVerticalProfile(\n      J,", "K = await solveVerticalProfile(\n      llTerreno(J, v),")
r("Z = new Float64Array(y);\n    for (let F = 0; F < y; F++) Z[F] = Math.atan2(", "Z = new Float64Array(y);\n    llAplanar(K, v, a.maxRoadGrade, a.minVertRadius);\n    for (let F = 0; F < y; F++) Z[F] = Math.atan2(")
r("it ? gt.eval(et2[0], et2[1]) : 0", "it ? gt.eval(et2[0], et2[1]) * (1 - 0.75 * llEn(et2[0] / b, v)) : 0")
r("it ? gt.eval(st[0], st[1]) : 0", "it ? gt.eval(st[0], st[1]) * (1 - 0.75 * llEn(st[0] / b, v)) : 0")
r("    let zn = {\n      length: S,\n", "    let zn = {\n      length: S,\n      s0: v.k0 * b,\n      s1: S - v.k1 * b,\n")
r("Ze = Math.max(1, Math.round(S / 500)), je = [];", "Ze = Math.max(1, Math.round((zn.s1 - zn.s0) / 500)), je = [];")
r("let $ = F === Ze ? S : F * S / Ze, it = Ae($);", "let $ = F === Ze ? zn.s1 : zn.s0 + F * (zn.s1 - zn.s0) / Ze, it = Ae($);")
r("    let nt = {\n      length: S,\n      closed: p,", "    let nt = {\n      length: zn.s1 - zn.s0,\n      closed: p,")
# carrera
r("i2.P = 0, i2.sPrev = 0, i2.nextCp = 1", "i2.P = i2.sPrev = i2.free ? 0 : i2.world.road.s0 || 0, i2.nextCp = 1")
r("i2.lastGoodS = 0, qsel", "i2.lastGoodS = i2.sPrev, qsel")
r("!t.closed && t.P >= r - 3 && finishRun();", "!t.closed && t.P >= (e.road.s1 ?? r) - 0.5 && finishRun();")
r("    let o = t.world.road.length * t.laps;\n    qsel(\"#hProg\").textContent = clampMain(t.P / o * 100, 0, 100)", "    let rd = t.world.road, s0 = rd.s0 || 0, o = ((rd.s1 ?? rd.length) - s0) * t.laps;\n    qsel(\"#hProg\").textContent = clampMain((t.P - s0) / o * 100, 0, 100)")
open(path, "w", encoding="utf-8").write(s)
print("largada: OK")
