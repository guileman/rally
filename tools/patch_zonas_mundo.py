#!/usr/bin/env python3
"""Zonas manuales — parte MUNDO (idempotente).
Aplica sobre un index.html ya parcheado por patch_export.py:
  - módulo JS (ZONAS_ESPECIES, ZONAS_SUELOS, window.__ZONAS_CATALOGO y funciones zonas*) antes de src/world/world.js
  - ganchos dentro de buildWorld() que leen options.zonas
  - variante de árbol forzada (eucalipto) en el renderer de árboles v2 (trees.variant opcional)
Sin zonas y con modos "auto", buildWorld hace exactamente lo mismo que antes.
Uso: python3 tools/patch_zonas_mundo.py [index.html]"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(path, encoding="utf-8").read()

# ---------------------------------------------------------------- 0) quitar aplicación anterior
s = re.sub(r"  /\*ZM-BEGIN\*/.*?/\*ZM-END\*/\n", "", s, flags=re.S)
s = re.sub(r"/\*ZM<\*/.*?/\*>ZM\*/", "", s, flags=re.S)                 # ganchos insertados

def ins_after(anchor, code):
    global s
    assert s.count(anchor) == 1, ("ancla no única", anchor, s.count(anchor))
    s = s.replace(anchor, anchor + "/*ZM<*/" + code + "/*>ZM*/")

def ins_before(anchor, code):
    global s
    assert s.count(anchor) == 1, ("ancla no única", anchor, s.count(anchor))
    s = s.replace(anchor, "/*ZM<*/" + code + "/*>ZM*/" + anchor)

def repl(old, new):
    """Reemplazo reversible: deja el original en un comentario-marcador para poder re-aplicar."""
    global s
    assert s.count(old) == 1, ("texto no único", old, s.count(old))
    assert "*/" not in old
    s = s.replace(old, "/*ZM[*/" + new + "/*|" + old + "]ZM*/")

# reemplazos reversibles: /*ZM[*/nuevo/*|original]ZM*/ -> original
s = re.sub(r"/\*ZM\[\*/.*?/\*\|(.*?)\]ZM\*/", r"\1", s, flags=re.S)

# ---------------------------------------------------------------- 1) módulo JS
JS = r"""
  // zonas manuales (construcciones / vegetación / terreno) — tools/patch_zonas_mundo.py
  var ZONAS_ESPECIES = [
    { key: "latifoliado", label: "Latifoliado (hoja ancha)" },
    { key: "pino", label: "Pino" },
    { key: "eucalipto", label: "Eucalipto" },
    { key: "arbusto", label: "Arbustos" },
    { key: "pastizal_alto", label: "Pastizal alto" }
  ];
  var ZONAS_SUELOS = [
    { key: "grava", label: "Grava / ripio" },
    { key: "tierra", label: "Tierra" },
    { key: "pasto", label: "Pasto" },
    { key: "barro", label: "Barro" },
    { key: "arena", label: "Arena" },
    { key: "roca", label: "Roca" },
    { key: "asfalto", label: "Asfalto" }
  ];
  if (typeof window !== "undefined") window.__ZONAS_CATALOGO = { especies: ZONAS_ESPECIES.map((e) => ({ ...e })), suelos: ZONAS_SUELOS.map((e) => ({ ...e })) };
  var ZONAS_SURF = { grava: SURF.GRAVEL, tierra: SURF.DIRT, pasto: SURF.GRASS, barro: SURF.MUD, arena: SURF.SAND, roca: SURF.ROCK, asfalto: SURF.ASPHALT };
  // color base (sRGB) del albedo por tipo de suelo
  var ZONAS_SUELO_RGB = { grava: [150, 141, 126], tierra: [128, 99, 72], pasto: [92, 112, 55], barro: [82, 66, 50], arena: [204, 184, 142], roca: [126, 120, 110], asfalto: [62, 62, 64] };
  // pesos de splat (pasto, suelo desnudo, roca/grava, bosque) que usa el shader del terreno
  var ZONAS_SPLAT = { grava: [0, 90, 165, 0], tierra: [0, 255, 0, 0], pasto: [255, 0, 0, 0], barro: [0, 255, 0, 0], arena: [0, 255, 0, 0], roca: [0, 40, 215, 0], asfalto: [0, 0, 0, 0] };
  // especie -> tipo v2 (0 latifoliado, 1 conífera, 2 arbusto, 3 alto: variante 1 = eucalipto), alto H y radio R nominales (m)
  var ZONAS_SP = {
    latifoliado: { kd: 0, H: 10, R: 4.5, rgb: [62, 86, 40], v: 255 },
    pino: { kd: 1, H: 14, R: 2.8, rgb: [40, 64, 40], v: 255 },
    eucalipto: { kd: 3, H: 22, R: 4.2, rgb: [96, 108, 80], v: 1 },
    arbusto: { kd: 2, H: 2, R: 1.4, rgb: [80, 94, 50], v: 255 },
    pastizal_alto: { kd: 2, H: 0.9, R: 0.8, rgb: [128, 120, 70], v: 255, grass: true }
  };
  var ZONAS_B = 3;
  var ZONAS_OCT = [[28, 1], [14, 0.6], [7, 0.38], [3.5, 0.22]];
  function zonasSS(a, b, x2) {
    let t = (x2 - a) / (b - a);
    t = t < 0 ? 0 : t > 1 ? 1 : t;
    return t * t * (3 - 2 * t);
  }
  function zonasNum(v, lo, hi, def) {
    v = v === null || v === void 0 || v === "" ? NaN : +v;
    return isFinite(v) ? Math.min(hi, Math.max(lo, v)) : def;
  }
  // Normaliza options.zonas. Devuelve null si no hay nada que hacer (=> buildWorld idéntico al original).
  function zonasPrep(aoi, zo) {
    if (!zo || typeof zo !== "object") return null;
    const noB = zo.modoConstrucciones === "ninguna", manual = zo.modoVegetacion === "manual";
    const list = Array.isArray(zo.lista) ? zo.lista : [];
    const fr = aoi && aoi.frame;
    const okF = !!fr && isFinite(fr.lon0) && isFinite(fr.lat0);
    const kx = okF ? fr.kx || 6378137 * Math.cos(fr.lat0 * Math.PI / 180) * Math.PI / 180 : 0, kz = okF ? fr.kz || 6378137 * Math.PI / 180 : 0;
    const veg = [], terr = [];
    let skipped = 0;
    list.forEach((z, zi) => {
      if (!z || z.tipo !== "vegetacion" && z.tipo !== "terreno") {
        skipped++;
        return;
      }
      const P = [];
      if (okF && Array.isArray(z.poly))
        for (const p of z.poly) {
          const lon = +(p && p.lon), lat = +(p && p.lat);
          if (isFinite(lon) && isFinite(lat)) P.push([(lon - fr.lon0) * kx, -(lat - fr.lat0) * kz]);
        }
      if (P.length > 3) {
        const f = P[0], g = P[P.length - 1];
        if (Math.abs(f[0] - g[0]) < 1e-3 && Math.abs(f[1] - g[1]) < 1e-3) P.pop();
      }
      let A2 = 0, xa = 1 / 0, xb = -1 / 0, za = 1 / 0, zb = -1 / 0;
      for (let k2 = 0; k2 < P.length; k2++) {
        const p = P[k2], q = P[(k2 + 1) % P.length];
        A2 += p[0] * q[1] - q[0] * p[1];
        xa = Math.min(xa, p[0]), xb = Math.max(xb, p[0]), za = Math.min(za, p[1]), zb = Math.max(zb, p[1]);
      }
      if (P.length < 3 || Math.abs(A2) / 2 < 1) {
        skipped++;
        return;
      }
      const Z = { i: zi, id: z.id, nombre: z.nombre, poly: P, xa, xb, za, zb, area: Math.abs(A2) / 2, seed: Math.imul(zi + 1, 2654435761) >>> 0 };
      if (z.tipo === "vegetacion") {
        const key = ZONAS_SP[z.especie] ? z.especie : "latifoliado";
        Object.assign(Z, { especie: key, sp: ZONAS_SP[key], tamano: zonasNum(z.tamano, 0.3, 3, 1), variacion: zonasNum(z.variacion, 0, 0.5, 0.2), densidad: zonasNum(z.densidad, 0, 2, 1) });
        veg.push(Z);
      } else {
        const key = ZONAS_SURF[z.suelo] !== void 0 ? z.suelo : null;
        const piedra = z.piedra === true || z.piedra === 1 || z.piedra === "true";
        const rug = zonasNum(z.rugosidad, 0, 3, 1);
        Object.assign(Z, { suelo: piedra ? "roca" : key, surf: piedra ? SURF.ROCK : key ? ZONAS_SURF[key] : -1, piedra, rug, rugEff: piedra ? Math.max(2, rug) : rug });
        terr.push(Z);
      }
    });
    if (!noB && !manual && !terr.length) return null;
    const vegU = manual ? veg : [];
    return {
      noB,
      manual,
      keepGrass: zo.conservarPasto === true,
      veg: vegU,
      terr,
      all: vegU.concat(terr),
      stats: { modoConstrucciones: noB ? "ninguna" : "auto", modoVegetacion: manual ? "manual" : "auto", zonasVegetacion: vegU.length, zonasTerreno: terr.length, omitidas: skipped + (manual ? 0 : veg.length), sinMarco: !okF && list.length > 0, arboles: 0, piedras: 0, relieveMaxM: 0 }
    };
  }
  // Rasteriza cada polígono (peso 0..1 con borde suave de ZONAS_B m centrado en el borde).
  async function zonasRasterize(ZN, pacer) {
    const B = ZONAS_B, hb = B / 2;
    for (const Z of ZN.all) {
      const m = B + 1, xa = Z.xa - m, za = Z.za - m, W = Z.xb - Z.xa + 2 * m, H = Z.zb - Z.za + 2 * m;
      const d = Math.max(0.5, Math.sqrt(W * H / 3e6));
      const nx = Math.ceil(W / d) + 1, nz = Math.ceil(H / d) + 1, n = nx * nz;
      const ins = new Uint8Array(n), dist = new Float32Array(n).fill(1e9), P = Z.poly, np = P.length, xs = [];
      for (let j = 0; j < nz; j++) {
        const z = za + j * d;
        xs.length = 0;
        for (let k2 = 0; k2 < np; k2++) {
          const p = P[k2], q = P[(k2 + 1) % np];
          if (p[1] > z !== q[1] > z) xs.push(p[0] + (z - p[1]) / (q[1] - p[1]) * (q[0] - p[0]));
        }
        xs.sort((a, b) => a - b);
        for (let k2 = 0; k2 + 1 < xs.length; k2 += 2) {
          const i0 = Math.max(0, Math.ceil((xs[k2] - xa) / d)), i1 = Math.min(nx - 1, Math.floor((xs[k2 + 1] - xa) / d));
          for (let i2 = i0; i2 <= i1; i2++) ins[j * nx + i2] = 1;
        }
      }
      for (let k2 = 0; k2 < np; k2++) {
        const p = P[k2], q = P[(k2 + 1) % np], ex = q[0] - p[0], ez = q[1] - p[1], L2 = ex * ex + ez * ez || 1e-9;
        const i0 = Math.max(0, Math.floor((Math.min(p[0], q[0]) - hb - xa) / d)), i1 = Math.min(nx - 1, Math.ceil((Math.max(p[0], q[0]) + hb - xa) / d));
        const j0 = Math.max(0, Math.floor((Math.min(p[1], q[1]) - hb - za) / d)), j1 = Math.min(nz - 1, Math.ceil((Math.max(p[1], q[1]) + hb - za) / d));
        for (let j = j0; j <= j1; j++)
          for (let i2 = i0; i2 <= i1; i2++) {
            const x2 = xa + i2 * d, z = za + j * d;
            let t = ((x2 - p[0]) * ex + (z - p[1]) * ez) / L2;
            t = t < 0 ? 0 : t > 1 ? 1 : t;
            const dd = Math.hypot(x2 - p[0] - t * ex, z - p[1] - t * ez), qq = j * nx + i2;
            if (dd < dist[qq]) dist[qq] = dd;
          }
      }
      const w = new Float32Array(n);
      for (let q = 0; q < n; q++) w[q] = zonasSS(-hb, hb, ins[q] ? dist[q] : -dist[q]);
      Z.r = { xa, za, d, nx, nz, w, xb: xa + (nx - 1) * d, zb: za + (nz - 1) * d };
      await pacer.tick();
    }
  }
  function zonasW(Z, x2, z) {
    const r = Z.r;
    if (x2 <= r.xa || z <= r.za || x2 >= r.xb || z >= r.zb) return 0;
    const u = (x2 - r.xa) / r.d, v = (z - r.za) / r.d;
    let i2 = u | 0, j = v | 0;
    if (i2 > r.nx - 2) i2 = r.nx - 2;
    if (j > r.nz - 2) j = r.nz - 2;
    const fx = u - i2, fy = v - j, q = j * r.nx + i2, w = r.w;
    return (w[q] * (1 - fx) + w[q + 1] * fx) * (1 - fy) + (w[q + r.nx] * (1 - fx) + w[q + r.nx + 1] * fx) * fy;
  }
  // zona de terreno dominante (las posteriores de la lista pisan a las anteriores)
  function zonasTerrAt(ZN, x2, z, out) {
    let bi = -1, bw = 0;
    const T = ZN.terr;
    for (let k2 = 0; k2 < T.length; k2++) {
      const w = zonasW(T[k2], x2, z);
      if (w > 0 && (w >= bw || w > 0.5)) bi = k2, bw = w;
    }
    out[0] = bw;
    return bi;
  }
  // recorre las celdas de una grilla {nx,nz,dx,(dz),x0,z0} que caen en zonas de terreno
  async function zonasEach(ZN, spec, fn, pacer) {
    if (!ZN.terr.length) return;
    let xa = 1 / 0, xb = -1 / 0, za = 1 / 0, zb = -1 / 0;
    for (const Z of ZN.terr) xa = Math.min(xa, Z.r.xa), xb = Math.max(xb, Z.r.xb), za = Math.min(za, Z.r.za), zb = Math.max(zb, Z.r.zb);
    const { nx, nz, dx, x0, z0 } = spec, dz = spec.dz || dx;
    const i0 = Math.max(0, Math.floor((xa - x0) / dx)), i1 = Math.min(nx - 1, Math.ceil((xb - x0) / dx));
    const j0 = Math.max(0, Math.floor((za - z0) / dz)), j1 = Math.min(nz - 1, Math.ceil((zb - z0) / dz));
    const o = [0];
    for (let j = j0; j <= j1; j++) {
      const z = z0 + j * dz;
      for (let i2 = i0; i2 <= i1; i2++) {
        const x2 = x0 + i2 * dx, k2 = zonasTerrAt(ZN, x2, z, o);
        if (k2 >= 0 && o[0] > 0) fn(j * nx + i2, x2, z, ZN.terr[k2], o[0]);
      }
      if (pacer && ((j - j0) & 63) === 63) await pacer.tick();
    }
  }
  // tipo de suelo en la grilla de superficies (física + mapa de superficies del export). Respeta el agua.
  async function zonasApplySurf(ZN, ids, sg, pacer) {
    await zonasEach(ZN, sg, (q, x2, z, Z, w) => {
      if (Z.surf < 0 || ids[q] === SURF.WATER) return;
      if (w >= 0.999 || hash012(q, 17, Z.seed) < w) ids[q] = Z.surf;
    }, pacer);
  }
  function zonasBumpMul(r) {
    return r < 1 ? 0.2 + 0.8 * r : 1 + 0.5 * (r - 1);
  }
  // relieve fino (bump de la física fuera del camino)
  async function zonasBump(ZN, O, sg, pacer) {
    await zonasEach(ZN, sg, (q, x2, z, Z, w) => {
      O[q] *= 1 + (zonasBumpMul(Z.rugEff) - 1) * w;
    }, pacer);
  }
  // relieve geométrico: va a la grilla del terreno (k2) => está en height, groundHeight y heightNoMicro (export)
  async function zonasRelief(ZN, k2, o, pacer) {
    if (!ZN.terr.some((Z) => Z.rugEff !== 1)) return;
    const { nx, nz, dx, h: h3 } = k2, G = o.G2, b = o.bounds, P = new Float64Array(6);
    const rd = (x2, z) => {
      x2 = x2 < b.xMin ? b.xMin : x2 > b.xMax ? b.xMax : x2, z = z < b.zMin ? b.zMin : z > b.zMax ? b.zMax : z;
      const c = G.cellOf(x2, z);
      if (c < 0 || G.A[c] < 0) return 1 / 0;
      G.nearest(x2, z, P);
      return Math.sqrt(P[4]);
    };
    const c0 = o.hw + o.sh + 1, c1 = c0 + 8;
    const smooth = ZN.terr.some((Z) => Z.rugEff < 1) ? gaussBlur(h3, nx, nz, Math.max(1, 6 / dx)) : null;
    let mx = 0;
    await zonasEach(ZN, k2, (q, x2, z, Z, w) => {
      const r = Z.rugEff;
      if (r === 1) return;
      const fr = zonasSS(c0, c1, rd(x2, z)), k = w * fr;
      if (k <= 0) return;
      if (r < 1) {
        if (smooth) h3[q] += (smooth[q] - h3[q]) * (1 - r) * 0.85 * k;
        return;
      }
      const A = 1.1 * Math.pow(r - 1, 1.6);
      let sum = 0, ws = 0, prev = 1;
      for (let oi = 0; oi < ZONAS_OCT.length; oi++) {
        const lam = ZONAS_OCT[oi][0], w0 = ZONAS_OCT[oi][1];
        if (lam < 2.5 * dx) break;
        const n = perlin2(x2 / lam, z / lam, o.seed + 3301 + oi * 17);
        if (Z.piedra) {
          let rr = 1 - Math.abs(n);
          rr *= rr;
          sum += (rr - 0.42) * w0 * (0.5 + 0.5 * prev);
          prev = rr;
        } else sum += n * w0;
        ws += w0;
      }
      if (!ws) return;
      const add = A * k * 1.6 * sum / ws;
      h3[q] += add * o.vEx;
      if (Math.abs(add) > mx) mx = Math.abs(add);
    }, pacer);
    ZN.stats.relieveMaxM = +mx.toFixed(2);
  }
  // árboles/arbustos dentro de los polígonos de vegetación (Poisson por grilla con jitter + separación mínima)
  async function zonasScatter(ZN, o, grassOk, pacer) {
    const X = [], Zs = [], Rr = [], Hh = [], K = [], V = [], C = [], MD = [], Rot = [];
    const cell = 4, hm = /* @__PURE__ */ new Map(), key = (i2, j) => Math.imul(i2, 73856093) ^ Math.imul(j, 19349663);
    const maxT = o.maxTrees || 6e4;
    const specs = ZN.veg.map((Z) => {
      if (Z.sp.grass && grassOk || Z.densidad <= 0) return null;
      const sp = Z.sp;
      const S = Math.max(0.8, 1.7 * sp.R * Math.pow(Z.tamano, 0.85) / Math.sqrt(Z.densidad));
      return { sp, S, minD: 0.72 * S };
    });
    let reachM = 0;
    for (const e of specs) if (e) reachM = Math.max(reachM, e.minD);
    const reach = Math.max(1, Math.ceil(reachM / cell));
    let cnt = 0;
    for (let zi = 0; zi < ZN.veg.length && X.length < maxT; zi++) {
      const Z = ZN.veg[zi], e = specs[zi];
      if (!e) continue;
      const { sp, S, minD } = e, rnd = mulberry323((Math.imul(o.seed | 0, 7919) ^ Z.seed) >>> 0);
      for (let gz = Z.za; gz < Z.zb && X.length < maxT; gz += S) {
        for (let gx = Z.xa; gx < Z.xb; gx += S) {
          const x2 = gx + rnd() * S, z = gz + rnd() * S, u = rnd(), t1 = rnd(), t2 = rnd(), t3 = rnd(), t4 = rnd();
          const w = zonasW(Z, x2, z);
          if (w <= 0 || u >= w) continue;
          const ts = Z.tamano * (1 + Z.variacion * (2 * t1 - 1));
          const hh = sp.H * ts * (0.95 + 0.1 * t3), rr = sp.R * Math.pow(ts, 0.85) * (0.88 + 0.24 * t2);
          if (o.exclude(x2, z, rr)) continue;
          const ci = Math.floor(x2 / cell), cj = Math.floor(z / cell);
          let bad = false;
          for (let dj = -reach; dj <= reach && !bad; dj++)
            for (let di = -reach; di <= reach && !bad; di++) {
              const a = hm.get(key(ci + di, cj + dj));
              if (!a) continue;
              for (const j of a) {
                const ex = X[j] - x2, ez = Zs[j] - z, lim = 0.5 * (minD + MD[j]);
                if (ex * ex + ez * ez < lim * lim) {
                  bad = true;
                  break;
                }
              }
            }
          if (bad) continue;
          const j = X.length, kk = key(ci, cj);
          let a = hm.get(kk);
          a || hm.set(kk, a = []);
          a.push(j);
          X.push(x2), Zs.push(z), Rr.push(rr), Hh.push(hh), K.push(sp.kd), V.push(sp.v), MD.push(minD), Rot.push(6.283185307 * t4);
          const tone = 0.86 + 0.28 * rnd(), hue = 0.06 * (rnd() - 0.5);
          C.push([sp.rgb[0] * tone * (1 + hue), sp.rgb[1] * tone, sp.rgb[2] * tone * (1 - hue)]);
          if (X.length >= maxT) break;
        }
        if ((++cnt & 31) === 0) await pacer.tick();
      }
    }
    return { n: X.length, X, Zs, Rr, Hh, K, V, C, Rot };
  }
  function zonasBuildTrees(T, heightFn) {
    const c = T.n, cl = (v) => Math.max(0, Math.min(255, Math.round(v)));
    const v2 = { count: c, x: new Float32Array(c), z: new Float32Array(c), y: new Float32Array(c), radius: new Float32Array(c), height: new Float32Array(c), rot: new Float32Array(c), kind: new Uint8Array(c), r: new Uint8Array(c), g: new Uint8Array(c), b: new Uint8Array(c), variant: new Uint8Array(c) };
    const v1 = { count: c, x: v2.x, z: v2.z, y: v2.y, scale: new Float32Array(c), rot: v2.rot, kind: new Uint8Array(c) };
    const kinds = [0, 0, 0, 0];
    for (let q = 0; q < c; q++) {
      const kd = T.K[q];
      v2.x[q] = T.X[q], v2.z[q] = T.Zs[q], v2.y[q] = heightFn(T.X[q], T.Zs[q]);
      v2.radius[q] = T.Rr[q], v2.height[q] = T.Hh[q], v2.rot[q] = T.Rot[q], v2.kind[q] = kd, v2.variant[q] = T.V[q];
      v2.r[q] = cl(T.C[q][0]), v2.g[q] = cl(T.C[q][1]), v2.b[q] = cl(T.C[q][2]);
      v1.kind[q] = V1_KIND[kd];
      v1.scale[q] = Math.max(0.1, Math.min(3, T.Hh[q] / V1_BASE_H[kd]));
      kinds[kd]++;
    }
    return { v2, v1, kinds };
  }
  // modo manual (pipeline v2): reemplaza los árboles detectados de la imagen por los de las zonas.
  // Se conservan crownMask (procesado del albedo) y la elevación del sol estimada por las sombras.
  async function zonasTreesV2(ZN, base, o, pacer) {
    const T = await zonasScatter(ZN, o, true, pacer), R = zonasBuildTrees(T, o.heightFn);
    ZN.stats.arboles = T.n;
    return { v2: R.v2, v1: R.v1, crownMask: base.crownMask, kinds: R.kinds, detected: 0, tanSunElev: base.tanSunElev };
  }
  async function zonasTreesV1(ZN, bt, o, pacer) {
    const T = await zonasScatter(ZN, o, false, pacer), R = zonasBuildTrees(T, o.heightFn);
    ZN.stats.arboles = T.n;
    return { trees: R.v1, grass: bt.grass, spacing: 0, expected: T.n };
  }
  // grillas v2: pasto, splat, rocosidad, dosel
  async function zonasGrids(ZN, g, spec, o, pacer) {
    const gr = g.grass, sp = g.splat.w, rk = g.rockiness, dry = g.dry, hw = o.hw, sh = o.sh;
    const grassRoad = (x2, z) => {
      if (o.buildingAt(x2, z)) return 0;
      const r = o.roadDist(x2, z);
      return r <= hw + 1.5 ? 0 : r <= hw + sh ? 0.5 : 1;
    };
    if (ZN.manual) {
      if (!ZN.keepGrass) gr.density.fill(0);
      const cn = g.canopy, cc = cn.c, t = o.trees;
      cc.fill(0);
      for (let k2 = 0; k2 < t.count; k2++) {
        if (t.kind[k2] === 2) continue;
        const r = t.radius[k2], cx = (t.x[k2] - cn.x0) / cn.dx, cz = (t.z[k2] - cn.z0) / cn.dx, rr = r / cn.dx;
        for (let j = Math.max(0, Math.floor(cz - rr)); j <= Math.min(cn.nz - 1, Math.ceil(cz + rr)); j++)
          for (let i2 = Math.max(0, Math.floor(cx - rr)); i2 <= Math.min(cn.nx - 1, Math.ceil(cx + rr)); i2++) {
            const d = Math.hypot(i2 - cx, j - cz) / Math.max(rr, 0.5);
            if (d < 1) cc[j * cn.nx + i2] = Math.max(cc[j * cn.nx + i2], Math.round(255 * (1 - d * d * 0.6)));
          }
      }
      for (const Z of ZN.veg) {
        if (!Z.sp.grass || Z.densidad <= 0) continue;
        const i0 = Math.max(0, Math.floor((Z.r.xa - gr.x0) / gr.dx)), i1 = Math.min(gr.nx - 1, Math.ceil((Z.r.xb - gr.x0) / gr.dx));
        const j0 = Math.max(0, Math.floor((Z.r.za - gr.z0) / gr.dx)), j1 = Math.min(gr.nz - 1, Math.ceil((Z.r.zb - gr.z0) / gr.dx));
        const dd = Math.min(1, 0.25 + 0.75 * Z.densidad);
        for (let j = j0; j <= j1; j++) {
          for (let i2 = i0; i2 <= i1; i2++) {
            const x2 = gr.x0 + i2 * gr.dx, z = gr.z0 + j * gr.dx, w = zonasW(Z, x2, z);
            if (w <= 0) continue;
            const q = j * gr.nx + i2, gk = grassRoad(x2, z);
            gr.density[q] = Math.max(gr.density[q], Math.round(255 * dd * w * gk));
            if (w > 0.3) gr.height[q] = Math.round(Math.max(25, Math.min(250, 95 * Z.tamano * (1 + Z.variacion * (2 * hash012(i2, j, Z.seed) - 1)))));
          }
          if (((j - j0) & 63) === 63) await pacer.tick();
        }
      }
    }
    await zonasEach(ZN, spec, (q, x2, z, Z, w) => {
      const rdv = o.roadDist(x2, z), k = w * zonasSS(hw + 0.4 * sh, hw + sh, rdv);
      if (k <= 0) return;
      const T = Z.suelo && ZONAS_SPLAT[Z.suelo];
      if (T) for (let c = 0; c < 4; c++) sp[4 * q + c] = Math.round(sp[4 * q + c] + (T[c] - sp[4 * q + c]) * k);
      if (Z.piedra) rk[q] = Math.max(rk[q], Math.round(255 * k));
      else if (Z.suelo === "roca") rk[q] = Math.max(rk[q], Math.round(200 * k));
      else if (Z.suelo) rk[q] = Math.round(rk[q] * (1 - k));
      if (Z.suelo === "barro") dry[q] = Math.round(dry[q] * (1 - k));
      else if (Z.suelo === "arena") dry[q] = Math.max(dry[q], Math.round(200 * k));
      if (Z.suelo === "pasto") {
        gr.density[q] = Math.max(gr.density[q], Math.round(170 * k * grassRoad(x2, z)));
        if (gr.height[q] < 12) gr.height[q] = 18;
      } else if (Z.suelo === "tierra" || Z.suelo === "barro") gr.density[q] = Math.round(gr.density[q] * (1 - 0.7 * k));
      else if (Z.suelo) gr.density[q] = Math.round(gr.density[q] * (1 - k));
    }, pacer);
  }
  // textura procedural de roca (sRGB)
  function zonasRockRGB(x2, z, seed, r0, g0, b0, out) {
    const n1 = perlin2(x2 / 13, z / 13, seed + 501), n4 = perlin2(x2 / 4, z / 4, seed + 507), n2 = perlin2(x2 / 1.6, z / 1.6, seed + 502);
    const t = Math.min(1, Math.max(0, 0.5 + 0.6 * n1 + 0.2 * n4));
    let r = 142 + (100 - 142) * t, g = 136 + (91 - 136) * t, b = 126 + (80 - 126) * t;
    // bochas / lajas: crestas claras y bajos oscuros
    const bl = 1 - Math.abs(perlin2(x2 / 3.4, z / 3.4, seed + 510));
    let br = (0.84 + 0.3 * bl * bl) * (1 + 0.07 * n2) * (0.96 + 0.08 * hash012(Math.floor(x2 * 2), Math.floor(z * 2), seed + 511));
    // fisuras largas (con deformación de dominio) y fisuras finas en parches
    const wx = x2 + 2.5 * perlin2(x2 / 7, z / 7, seed + 508), wz = z + 2.5 * perlin2(x2 / 7, z / 7, seed + 509);
    const c1 = 1 - Math.abs(perlin2(wx / 10, wz / 10, seed + 504)), c2 = 1 - Math.abs(perlin2(wx / 4, wz / 4, seed + 505));
    br *= 1 - 0.45 * zonasSS(0.93, 0.985, c1) - 0.25 * zonasSS(0.965, 0.995, c2) * zonasSS(-0.1, 0.3, n4);
    // líquenes / óxido
    const li = zonasSS(0.35, 0.75, perlin2(x2 / 6.5, z / 6.5, seed + 506)) * 0.28;
    r += (130 - r) * li, g += (124 - g) * li, b += (88 - b) * li;
    // conserva el sombreado de gran escala de la foto
    const Y0 = 0.3 * r0 + 0.59 * g0 + 0.11 * b0, shd = Math.min(1.12, Math.max(0.82, 0.9 + 0.2 * Y0 / 120));
    out[0] = r * br * shd, out[1] = g * br * shd, out[2] = b * br * shd;
  }
  // pinta el albedo (world.ground = v2.albedo; textura del simulador y textura_suelo.png del export)
  async function zonasPaintAlbedo(ZN, img, b, roadDist, hw, sh, seed, pacer) {
    if (!img || !img.data) return;
    const W = img.width, H = img.height, mx = (b.xMax - b.xMin) / W, mz = (b.zMax - b.zMin) / H, D = img.data;
    const spec = { nx: W, nz: H, dx: mx, dz: mz, x0: b.xMin + 0.5 * mx, z0: b.zMin + 0.5 * mz }, col = [0, 0, 0];
    const cl = (v) => v < 0 ? 0 : v > 255 ? 255 : Math.round(v);
    await zonasEach(ZN, spec, (q, x2, z, Z, w) => {
      const rd = roadDist(x2, z), k = w * (rd === 1 / 0 ? 1 : zonasSS(hw + 0.5 * sh, hw + sh + 1, rd));
      if (k <= 3e-3) return;
      const o = q * 4, r0 = D[o], g0 = D[o + 1], b0 = D[o + 2];
      let a;
      if (Z.piedra) {
        zonasRockRGB(x2, z, seed, r0, g0, b0, col);
        a = 0.93 * k;
      } else {
        const T = Z.suelo && ZONAS_SUELO_RGB[Z.suelo];
        if (!T) return;
        const v = 1 + 0.12 * perlin2(x2 / 6, z / 6, seed + 71) + 0.07 * perlin2(x2 / 1.7, z / 1.7, seed + 72);
        col[0] = T[0] * v, col[1] = T[1] * v, col[2] = T[2] * v;
        a = (Z.suelo === "roca" ? 0.85 : 0.72) * k;
      }
      D[o] = cl(r0 + (col[0] - r0) * a), D[o + 1] = cl(g0 + (col[1] - g0) * a), D[o + 2] = cl(b0 + (col[2] - b0) * a);
    }, pacer);
  }
  // piedras sueltas extra (formato de placeRocks) dentro de zonas rocosas
  function zonasRocks(ZN, R0, o) {
    const A = { x: [], z: [], y: [], size: [], rot: [], squash: [], sink: [], variant: [], r: [], g: [], b: [] };
    const img = o.albedo, bb = o.bounds, cl = (v) => Math.max(0, Math.min(255, Math.round(v)));
    const W = img ? img.width : 0, H = img ? img.height : 0, mx = img ? (bb.xMax - bb.xMin) / W : 1, mz = img ? (bb.zMax - bb.zMin) / H : 1;
    const colAt = (x2, z, rad, out) => {
      if (!img) return out[0] = 120, out[1] = 115, out[2] = 105, out;
      const ci = (x2 - bb.xMin) / mx - 0.5, cj = (z - bb.zMin) / mz - 0.5, rp = Math.max(1, Math.round(rad / mx));
      let R = 0, G = 0, B = 0, n = 0;
      for (let dj = -rp; dj <= rp; dj += rp)
        for (let di = -rp; di <= rp; di += rp) {
          const u = Math.round(ci + di), v = Math.round(cj + dj);
          if (u < 0 || v < 0 || u >= W || v >= H) continue;
          const p = (v * W + u) * 4;
          R += img.data[p], G += img.data[p + 1], B += img.data[p + 2], n++;
        }
      n = n || 1;
      out[0] = R / n, out[1] = G / n, out[2] = B / n;
      return out;
    };
    const col = [0, 0, 0], maxN = 2e4;
    for (const Z of ZN.terr) {
      const dens = Z.piedra ? 1 : Z.suelo === "roca" ? 0.45 : Z.rugEff >= 2.5 ? 0.15 : 0;
      if (!dens) continue;
      const step = 2.2, rnd = mulberry323((Math.imul(o.seed | 0, 104729) ^ Z.seed ^ 1540483477) >>> 0);
      for (let gz = Z.za; gz < Z.zb && A.x.length < maxN; gz += step)
        for (let gx = Z.xa; gx < Z.xb && A.x.length < maxN; gx += step) {
          const x2 = gx + rnd() * step, z = gz + rnd() * step, u = rnd(), us = rnd(), r1 = rnd(), r2 = rnd(), r3 = rnd(), r4 = rnd(), r5 = rnd();
          const w = zonasW(Z, x2, z);
          if (w <= 0) continue;
          const cn = 0.5 + 0.5 * perlin2(x2 / 15, z / 15, o.seed + 611);
          if (u >= 0.5 * dens * w * (0.55 + 0.45 * cn)) continue;
          let s = 0.12 * Math.pow(1 / Math.max(0.03, us), 0.6) * (0.75 + 0.5 * cn) * (Z.piedra ? 1 : 0.8);
          s = Math.min(2.4, Math.max(0.12, s));
          if (o.exclude(x2, z, s)) continue;
          A.x.push(x2), A.z.push(z), A.y.push(o.heightFn(x2, z)), A.size.push(s), A.rot.push(6.283185307 * r1);
          A.squash.push(0.4 + 0.6 * r2), A.sink.push(0.15 + 0.45 * r3), A.variant.push(Math.floor(8 * r4));
          colAt(x2, z, s, col);
          const yv = 0.3 * col[0] + 0.59 * col[1] + 0.11 * col[2], tone = 0.9 + 0.2 * r5;
          A.r.push(cl((yv + (col[0] - yv) * 0.45) * tone + 14)), A.g.push(cl((yv + (col[1] - yv) * 0.45) * tone + 14)), A.b.push(cl((yv + (col[2] - yv) * 0.45) * tone + 12));
        }
    }
    const m = A.x.length;
    ZN.stats.piedras = m;
    if (!m) return R0;
    const n0 = R0 ? R0.count : 0, n = n0 + m;
    const R = { count: n };
    for (const k2 of ["x", "z", "y", "size", "rot", "squash", "sink"]) {
      R[k2] = new Float32Array(n);
      if (n0) R[k2].set(R0[k2].subarray(0, n0));
      R[k2].set(A[k2], n0);
    }
    for (const k2 of ["variant", "r", "g", "b"]) {
      R[k2] = new Uint8Array(n);
      if (n0) R[k2].set(R0[k2].subarray(0, n0));
      R[k2].set(A[k2], n0);
    }
    return R;
  }
"""
anchor_mod = "  // src/world/world.js\n"
assert s.count(anchor_mod) == 1
s = s.replace(anchor_mod, "  /*ZM-BEGIN*/" + JS + "  /*ZM-END*/\n" + anchor_mod)

# ---------------------------------------------------------------- 2) ganchos en buildWorld
# 2a) zonas: normalizar + rasterizar y pisar el suelo tras la clasificación
repl('o("clasificacion"), await c.force(0.14, "Generando el relieve…");',
     'o("clasificacion"); let __zn = zonasPrep(i2, t.zonas); if (__zn) { await zonasRasterize(__zn, c); await zonasApplySurf(__zn, T2, _, c); } await c.force(0.14, "Generando el relieve…");')
# 2b) bump de la física
ins_before("    await gaussianBlurGrid(L, _.nx, _.nz, 2, c), await gaussianBlurGrid(O, _.nx, _.nz, 1, c);",
           "    if (__zn) await zonasBump(__zn, O, _, c);\n")
# 2c) relieve geométrico en la grilla del terreno (antes de taludes y de la copia Me)
ins_before("    let at = new Float64Array(y), Pt = new Float64Array(y);",
           "    if (__zn && __zn.terr.length) await zonasRelief(__zn, k2, { G2, bounds: u, hw: h3, sh: f, vEx: d, seed: l }, c);\n")
# 2d) sin construcciones
repl("V = x2 ? buildingsFromOSM(x2, i2.sat, u, l) : [];",
     "V = x2 && !(__zn && __zn.noB) ? buildingsFromOSM(x2, i2.sat, u, l) : [];")
repl("    if (a.buildingsFromImage) {\n      let F = makeBuildingIndex(V, 20);",
     "    if (a.buildingsFromImage && !(__zn && __zn.noB)) {\n      let F = makeBuildingIndex(V, 20);")
# 2e) vegetación manual (v2)
ins_after("""        subPacer(c, 0.42, 0.5)
      );""", "\n      if (__zn && __zn.manual) v2t = await zonasTreesV2(__zn, v2t, { exclude: treeEx, heightFn: re, seed: l, maxTrees: t.maxTrees ?? 6e4 }, c);")
# 2e') vegetación manual (v1, pipeline viejo)
ins_after('    o("vegetacion");', """
    if (__zn && __zn.manual && !V2) bt = await zonasTreesV1(__zn, bt, { seed: l, maxTrees: a.maxTrees, heightFn: re, exclude: (F, $, r2) => {
      let it = G2.cellOf(F, $);
      if (it >= 0 && ht[it] >= 0) {
        let ot = Zt(F, $);
        if (ot.dist < Math.max(ie, h3 + ot.emb + 0.5) + 0.35 * r2) return true;
      }
      return T2[E(F, $)] === SURF.WATER || Lt.contains(F, $, 1.5);
    } }, c);""")
# 2f) grillas v2 (pasto, splat, rocosidad, dosel) y re-aplicar el suelo tras la marca de roca
ins_after("      bt.grass = v2g.grass;",
          "\n      if (__zn) await zonasGrids(__zn, v2g, v2spec, { roadDist: roadDistFn, hw: h3, sh: f, buildingAt: (F2, $2) => Lt.contains(F2, $2, 0.3), trees: v2t.v2 }, c);")
ins_before('      o("materiales");', "      if (__zn) await zonasApplySurf(__zn, T2, _, c);\n")
# 2g) albedo
ins_before("    let Un = [], Ne = bt.trees, v2 = null;",
           "    if (__zn && __zn.terr.length) await zonasPaintAlbedo(__zn, Le, u, roadDistFn, h3, f, l, c);\n")
# 2h) piedras sueltas en zonas rocosas
ins_after('      o("rocas_camino"), await c.force(0.97, "Últimos detalles…");',
          "\n      if (__zn && __zn.terr.length) rocks = zonasRocks(__zn, rocks, { exclude: (F, $, r2) => roadDistFn(F, $) < h3 + f + 1 + r2 || T2[E(F, $)] === SURF.WATER || Lt.contains(F, $, r2 + 0.5), heightFn: re, albedo: Le, bounds: u, seed: l });")
# 2i) estadísticas
ins_after("      memoryMB: +N.toFixed(1)", ",\n      ...__zn ? { zonas: __zn.stats } : {}")

# ---------------------------------------------------------------- 3) renderer: variante forzada (eucalipto)
repl("const k2 = t.kind[i2] & 3, v = hash013(i2, 11) < 0.5 ? 0 : 1,",
     "const k2 = t.kind[i2] & 3, v = t.variant && t.variant[i2] < 2 ? t.variant[i2] : hash013(i2, 11) < 0.5 ? 0 : 1,")

open(path, "w", encoding="utf-8").write(s)
print("OK zonas mundo", len(s))
