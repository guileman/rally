  // src/edit3d/suelo.js
  // Texturas del terreno para RBR, armadas por ruido como las de la pista: un mosaico de 8 m que se repite sin costura, con
  // manchas, piedras, matas, fisuras y musgo. El grano fino sale de las texturas del simulador (o del paquete real).
  var SU_M = 8;
  /** Ruido suave G x G que empalma en los cuatro bordes; n = celdas por lado. */
  function suRuido(G, n, s, oct = 4) {
    const F = new Float32Array(G * G), T2 = 6.283185307;
    let amp = 1, tot = 0;
    for (let o = 0; o < oct; o++, n *= 2, amp *= 0.5) {
      tot += amp;
      const T = new Float32Array(n * n), k1 = Math.max(1, Math.round(n * 0.4)), k2 = Math.max(1, Math.round(n * 0.27)), wx = new Float32Array(G), wy = new Float32Array(G);
      for (let i = 0; i < n * n; i++) T[i] = rlHash(i % n, i / n | 0, s + o * 23);
      for (let i = 0; i < G; i++) wx[i] = 0.4 * Math.sin(T2 * k1 * i / G + s) + 0.3 * Math.sin(T2 * k2 * i / G + 2.3 * s), wy[i] = 0.4 * Math.sin(T2 * k1 * i / G + 1.7 * s) + 0.3 * Math.sin(T2 * k2 * i / G + 0.6 * s);
      for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
        const fx = x / G * n + wy[y] + n, fy = y / G * n + wx[x] + n, i = Math.floor(fx), j = Math.floor(fy), u = fx - i, v = fy - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v), i0 = i % n, i1 = (i + 1) % n, j0 = j % n * n, j1 = (j + 1) % n * n;
        F[y * G + x] += amp * ((T[j0 + i0] * (1 - a) + T[j0 + i1] * a) * (1 - b) + (T[j1 + i0] * (1 - a) + T[j1 + i1] * a) * b);
      }
    }
    for (let p = 0; p < F.length; p++) F[p] /= tot;
    return F;
  }
  /** Reparte los valores parejo entre 0 y 1: "menor que 0,3" cubre siempre el 30 %. */
  function suParejo(F) {
    const h = new Float32Array(4097);
    for (const v of F) h[Math.min(4095, Math.max(0, v * 4096 | 0)) + 1]++;
    for (let i = 1; i < 4097; i++) h[i] += h[i - 1];
    const O = new Float32Array(F.length);
    for (let p = 0; p < F.length; p++) {
      const f = Math.min(4095.99, Math.max(0, F[p] * 4096)), i = f | 0;
      O[p] = (h[i] + (h[i + 1] - h[i]) * (f - i)) / F.length;
    }
    return O;
  }
  /** Piedras o bloques: { D: distancia al borde (m), A: azar de cada uno, X, Y: posición dentro del bloque (m) }. */
  function suBloques(G, n, s, onda) {
    const c = SU_M / n, D = new Float32Array(G * G), A = new Float32Array(G * G), X = new Float32Array(G * G), Y = new Float32Array(G * G), o1 = suRuido(G, n * 2, s + 3, 3), o2 = suRuido(G, n * 2, s + 4, 3), px = new Float32Array(n * n), py = new Float32Array(n * n), az = new Float32Array(n * n);
    for (let i = 0; i < n * n; i++) px[i] = 0.12 + 0.76 * rlHash(i % n, i / n | 0, s), py[i] = 0.12 + 0.76 * rlHash(i % n, i / n | 0, s + 1), az[i] = rlHash(i % n, i / n | 0, s + 2);
    for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
      const p = y * G + x, fx = x / G * n + (o1[p] - 0.5) * onda, fy = y / G * n + (o2[p] - 0.5) * onda, ci = Math.floor(fx), cj = Math.floor(fy);
      let a = 1e9, b = 1e9, ax = 0, ay = 0, bx = 0, by = 0, k = 0;
      for (let j = cj - 1; j <= cj + 1; j++) for (let i = ci - 1; i <= ci + 1; i++) {
        const q = ((j % n + n) % n) * n + (i % n + n) % n, sx = i + px[q] - fx, sy = j + py[q] - fy, d = sx * sx + sy * sy;
        if (d < a) b = a, bx = ax, by = ay, a = d, ax = sx, ay = sy, k = q;
        else if (d < b) b = d, bx = sx, by = sy;
      }
      D[p] = (b - a) / (2 * Math.hypot(bx - ax, by - ay) + 1e-6) * c;
      A[p] = az[k], X[p] = -ax * c, Y[p] = -ay * c;
    }
    return { D, A, X, Y };
  }
  // último resultado por clase y tamaño: la roca se usa en el terreno y en la pintura
  var suListo = /* @__PURE__ */ new Map();
  async function suLienzo(clase, S) {
    const k = clase + ":" + S + ":" + (PK.info || "");
    if (!suListo.has(k)) suListo.set(k, (SU_PASTOS[clase] ? suPasto(clase, S) : clase.startsWith("foto_") ? suFoto(clase, S) : clase.startsWith("monte") ? suMonte(clase, S) : clase === "erosion" ? suErosion(S) : clase === "lecho" ? suLecho(S) : suHacer(clase, S)).then((U) => {
      const D = new Uint8ClampedArray(S * S * 4), G = new Uint8Array(S * S);
      for (let p = 0; p < G.length; p++) D[p * 4] = U.F[p * 3], D[p * 4 + 1] = U.F[p * 3 + 1], D[p * 4 + 2] = U.F[p * 3 + 2], D[p * 4 + 3] = 255, G[p] = Math.max(0, Math.min(255, U.M[p] * 255));
      return { im: new ImageData(D, S, S), G };
    }));
    return suListo.get(k);
  }
  /** Pastos dibujados hoja por hoja, vistos desde arriba. m: lado del mosaico (m); n: hojas sueltas por m2; l: largo de hoja (m);
      cubre: parte del suelo tapada; seco: parte de hojas secas; man: contraste de los manchones; mt: matas por m2; r: radio de mata (m). */
  var SU_PASTOS = {
    gramilla: { m: 8, n: 16000, l: [0.025, 0.06], cubre: 1, seco: 0.36, man: 0.35, ve: [[98, 104, 60], [116, 118, 70], [132, 130, 82]], se: [[158, 146, 100], [178, 164, 118]], su: [122, 104, 78] },
    campo: { m: 24, n: 900, l: [0.08, 0.2], cubre: 1, seco: 0.4, man: 0.5, ve: [[98, 104, 60], [116, 118, 70], [132, 130, 82]], se: [[158, 146, 100], [178, 164, 118]], su: [122, 104, 78] },
    matas: { m: 24, n: 330, l: [0.07, 0.16], cubre: 0.8, seco: 0.45, man: 0.7, mt: 3.4, r: [0.16, 0.42], ve: [[88, 98, 54], [108, 112, 64], [126, 126, 78]], se: [[156, 142, 94], [180, 164, 114]], su: [126, 106, 78] },
    pajonal: { m: 24, n: 330, l: [0.08, 0.2], cubre: 0.85, seco: 0.78, man: 0.6, mt: 3.2, r: [0.28, 0.7], ve: [[112, 112, 66], [132, 126, 78]], se: [[162, 142, 90], [186, 164, 108], [204, 184, 130]], su: [118, 98, 70] },
    ralo: { m: 24, n: 480, l: [0.06, 0.16], cubre: 0.5, seco: 0.55, man: 0.4, mt: 0.9, r: [0.1, 0.26], ve: [[98, 102, 60], [118, 118, 72]], se: [[156, 142, 98], [176, 160, 114]], su: [144, 120, 90] },
    pradera: { m: 24, n: 800, l: [0.1, 0.24], cubre: 1, seco: 0.16, man: 0.5, mt: 0.8, r: [0.15, 0.4], ve: [[74, 92, 44], [92, 108, 54], [112, 122, 66]], se: [[140, 134, 84], [158, 148, 96]], su: [104, 92, 64] }
  };
  async function suPasto(clase, S) {
    const C = SU_PASTOS[clase], N = Math.max(1024, S), px = N / C.m, G = 512, gk = G / N, ss = rlSS, a = suParejo(suRuido(G, 3, 811, 4)), b = suParejo(suRuido(G, 8, 823, 4)), d = suRuido(G, 64, 839, 2), D = new Float32Array(N * N * 3), H = new Float32Array(N * N);
    const md = (v) => (v % N + N) % N | 0, g = (x, y) => (y * gk | 0) * G + (x * gk | 0);
    let s = 7919;
    const az = () => (s = Math.imul(s ^ s >>> 15, 2246822519) + 1640531527 | 0, ((s ^ s >>> 13) >>> 0) / 4294967296);
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const p = y * N + x, q = g(x, y), l = (0.62 + 0.3 * d[q] + 0.22 * az()) * (0.9 + 0.2 * b[q]);
      for (let c = 0; c < 3; c++) D[p * 3 + c] = C.su[c] * l;
    }
    /** Una hoja: oscura en la base y clara en la punta. k: cuánta luz recibe; de: seca o verde. */
    const hoja = (x, y, an, L, k, de) => {
      const P = de ? C.se : C.ve, f = az() * (P.length - 1), A = P[f | 0], B = P[Math.min(P.length - 1, (f | 0) + 1)], u = f % 1, n = Math.max(2, Math.round(L * px)), cu = (az() - 0.5) * 1.6;
      // las hojas que miran a la luz (arriba a la izquierda) van más claras
      const lu = k * (1 - 0.13 * (Math.cos(an) + Math.sin(an)) / 1.414);
      let X = x, Y = y;
      for (let i = 0; i < n; i++) {
        const t = i / (n - 1), w = an + cu * t, q = md(Y) * N + md(X), v = lu * (0.6 + 0.48 * t), o = t > 0.8 ? 0.65 : 0.9;
        for (let c = 0; c < 3; c++) D[q * 3 + c] += ((A[c] + (B[c] - A[c]) * u) * v - D[q * 3 + c]) * o;
        H[q] = Math.max(H[q], 0.35 + 0.65 * t * Math.min(1, k));
        X += Math.cos(w), Y += Math.sin(w);
      }
    };
    // manto: primero las hojas de abajo, en sombra, y encima las de arriba
    const T = Math.round(C.n * C.m * C.m);
    for (let i = 0; i < T; i++) {
      const x = az() * N, y = az() * N, q = g(x, y), z = i / T, cl = b[q] * 0.8 + a[q] * 0.2 + (d[q] - 0.5) * 0.9;
      if (C.cubre < 1 && cl > C.cubre && az() > 0.12) continue;
      // lo seco va en manchones grandes y no salpicado parejo
      const se = az() < C.seco * (1 + C.man * (a[q] - 0.5) * 2.2 + (d[q] - 0.5) * 0.9);
      hoja(x, y, az() * 6.2832, (C.l[0] + (C.l[1] - C.l[0]) * az()) * (0.8 + 0.4 * b[q]), (0.76 + 0.42 * z) * (0.86 + 0.28 * d[q]) * (1 + C.man * 0.16 * (b[q] - 0.5)), se);
      if ((i & 131071) === 0) await expYield();
    }
    // matas: sombra al pie y hojas que salen del centro
    const M2 = Math.round((C.mt || 0) * C.m * C.m);
    for (let i = 0; i < M2; i++) {
      const x = az() * N, y = az() * N, q = g(x, y), u = az(), r = C.r[0] + (C.r[1] - C.r[0]) * u * u, R = r * px;
      if (az() > ss(0.05, 0.6, b[q] * 0.7 + d[q] * 0.5)) continue;
      const cx = x + R * 0.3, cy = y + R * 0.3, e = Math.ceil(R * 1.15);
      for (let j = -e; j <= e; j++) for (let k = -e; k <= e; k++) {
        const z = Math.hypot(j, k) / (R * 1.15), p = md(cy + j) * N + md(cx + k), f = 1 - 0.42 * (1 - ss(0.45, 1, z));
        D[p * 3] *= f, D[p * 3 + 1] *= f, D[p * 3 + 2] *= f;
      }
      const n = Math.round(26 + 620 * r * Math.min(1, px / 60)), sq = Math.min(0.96, C.seco * (0.6 + 0.8 * az())), k0 = 0.86 + 0.24 * az();
      for (let j = 0; j < n; j++) {
        const an = az() * 6.2832, c = az() * R * 0.35, z = j / n;
        hoja(x + Math.cos(an) * c, y + Math.sin(an) * c, an + (az() - 0.5) * 0.7, r * (1.05 - 0.6 * z) * (0.7 + 0.5 * az()), k0 * (0.68 + 0.46 * z), az() < sq);
      }
      if ((i & 255) === 0) await expYield();
    }
    const F = new Float32Array(S * S * 3), M = new Float32Array(S * S), e = N / S, w = 1 / (e * e);
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const p = y * N + x, q = (y / e | 0) * S + (x / e | 0);
      for (let c = 0; c < 3; c++) F[q * 3 + c] += D[p * 3 + c] * w;
      M[q] += H[p] * w;
    }
    return { F, M, S, m: C.m };
  }
  // mosaicos sacados de fotos propias con tools/pasto_foto.py, y rocas de Poly Haven (CC0) con tools/texturas_polyhaven.py
  var SU_FOTO = __ED3_FOTO__;
  async function suFoto(clase, S) {
    const bin = Uint8Array.from(atob(SU_FOTO[clase]), (c) => c.charCodeAt(0)), D = await pkPx(new Blob([bin], { type: "image/webp" }), S), F = new Float32Array(S * S * 3), Y = new Float32Array(S * S), b64 = SU_FOTO[clase + "_h"];
    if (b64) {
      // las de Poly Haven traen su mapa de altura
      const A = await pkPx(new Blob([Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))], { type: "image/webp" }), S);
      for (let p = 0; p < S * S; p++) {
        Y[p] = A[p * 4] / 255;
        for (let c = 0; c < 3; c++) F[p * 3 + c] = D[p * 4 + c];
      }
      return { F, M: suParejo(Y), S, m: 1 };
    }
    for (let p = 0; p < S * S; p++) for (let c = 0; c < 3; c++) F[p * 3 + c] = D[p * 4 + c], Y[p] += D[p * 4 + c] / 765;
    // sin mapa de altura: las hojas claras se toman como altas y la sombra, como hueco
    return { F, M: suParejo(Y), S, m: 6 };
  }
  /** Tierra lavada por el agua: la de siempre, sin pasto, ocre, con costra clara donde se secó, arrastres y grietas finas. */
  async function suErosion(S) {
    const U = await suHacer("tierra", S), G = Math.min(1024, S), a = suParejo(suRuido(G, 4, 311, 5)), b = suRuido(G, 14, 317, 4), c = suRuido(G, 40, 331, 2), k = G / S, ss = rlSS;
    let me = 0;
    for (let p = 0; p < U.F.length; p++) me += U.F[p] / U.F.length;
    for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
      const p = y * S + x, g = (y * k | 0) * G + (x * k | 0), cla = ss(0.45, 0.85, a[g] + (b[g] - 0.5) * 0.9) * 0.8, gri = (1 - ss(0.0, 0.035, Math.abs(b[g] - 0.5))) * 0.3 * ss(0.4, 0.7, a[g]), L = (U.F[p * 3] + U.F[p * 3 + 1] + U.F[p * 3 + 2]) / 3 / me, l = (0.35 + 0.65 * L) * (1 - gri) * (0.92 + 0.16 * c[g]);
      U.F[p * 3] = (164 + 34 * cla) * l, U.F[p * 3 + 1] = (133 + 36 * cla) * l, U.F[p * 3 + 2] = (102 + 40 * cla) * l;
    }
    return U;
  }
  /** Lecho de río: canto rodado de 2 a 35 cm, gris, ocre y verdoso, sobre arena y ripio. */
  async function suLecho(S) {
    const Sb = Math.min(1024, S), C = await expCapa("gravelfino", 5, Sb), G = Math.min(512, S), a = suParejo(suRuido(G, 4, 611, 4)), n = Math.round(SU_M / (C.m * 1.3)), D = new Float32Array(S * S * 4), me = [0, 0, 0], px = S / SU_M, F = new Float32Array(S * S * 3), M = new Float32Array(S * S);
    for (let p = 0; p < C.F.length; p++) me[p % 3] += C.F[p] / (C.F.length / 3);
    const lm = (me[0] + me[1] + me[2]) / 3;
    for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
      const q = n * Sb / S, b = ((y * q | 0) % Sb * Sb + (x * q | 0) % Sb) * 3, g = a[(y * G / S | 0) * G + (x * G / S | 0)], l = (C.F[b] + C.F[b + 1] + C.F[b + 2]) / 3 / lm * (0.8 + 0.2 * g), p = (y * S + x) * 4;
      D[p] = 128 * l, D[p + 1] = 117 * l, D[p + 2] = 99 * l;
    }
    const PAL = [[142, 142, 138], [120, 122, 122], [164, 156, 142], [150, 134, 112], [112, 120, 108], [136, 112, 98], [98, 102, 106], [206, 202, 192]], L = [];
    for (let i = 0; i < 15e3; i++) {
      const u = rlHash(i, 1, 620), x = rlHash(i, 2, 620), y = rlHash(i, 3, 620), g = a[(y * G | 0) * G + (x * G | 0)], r = 0.012 + 0.03 * u + 0.13 * u ** 9;
      // manchones de piedra chica y de piedra grande
      if (r > 0.05 ? rlHash(i, 4, 620) > g * 1.3 : rlHash(i, 4, 620) > 1.25 - g * 0.6) continue;
      L.push([x, y, r, i]);
    }
    L.sort((p, q) => p[2] - q[2]);
    for (const [x, y, r, i] of L) {
      const H = (e) => rlHash(i, e, 630), c = PAL[Math.min(7, H(1) * 7.25 | 0)], R = Math.max(0.6, r * px), X = x * S, k0 = 0.82 + 0.34 * H(2), v = [c[0] * k0, c[1] * k0, c[2] * k0];
      for (const d of [0, -S, S]) if (X + d > -R * 2 - 2 && X + d < S + R * 2 + 2) cmPiedra(D, S, X + d, y * S, R, H(3) * 6.2832, 0.62 + 0.34 * H(4), v, 1, H(5) * 6.2832, H(6) * 6.2832, 0.55, 1, 0, 0.8);
    }
    await expYield();
    for (let p = 0; p < S * S; p++) {
      const l = (D[p * 4] + D[p * 4 + 1] + D[p * 4 + 2]) / 3;
      F[p * 3] = D[p * 4], F[p * 3 + 1] = D[p * 4 + 1], F[p * 3 + 2] = D[p * 4 + 2], M[p] = Math.max(0, Math.min(1, l / 170));
    }
    return { F, M, S, m: SU_M };
  }
  /** Una clase de suelo ("tierra", "pasto", "roca", "bosque", "aflora": roca que asoma en el camino). Devuelve color S x S x 3, relieve para la mezcla (0..1) y metros. */
  async function suHacer(clase, S, seco) {
    const G = Math.min(1024, S), Sb = Math.min(1024, S), ss = rlSS, F = new Float32Array(S * S * 3), M = new Float32Array(S * S), cap = async (kind, seed) => {
      const C = await expCapa(kind, seed, Sb), me = [0, 0, 0];
      for (let p = 0; p < C.F.length; p++) me[p % 3] += C.F[p] / (C.F.length / 3);
      return { F: C.F, H: C.H, me, n: Math.max(1, Math.round(SU_M / (C.m * (C.real ? 1.15 : 1.4)))) };
    };
    const T = await cap("dirt", 3), R = await cap("gravel", 4), rocosa = clase === "roca" || clase === "aflora", P = rocosa ? await cap("rock", 6) : clase === "bosque" ? await cap("forestFloor", 5) : await cap("grass", 1), Q = rocosa ? null : await cap("dryGrass", 2);
    const f0 = suRuido(G, 7, 11, 2), f1 = suParejo(suRuido(G, 3, 23, 5)), f2 = suParejo(suRuido(G, 6, 41, 4)), f3 = suRuido(G, 24, 59, 3), f4 = suParejo(suRuido(G, 2, 71, 4));
    await expYield();
    // piedras sueltas; en la roca, bloques grandes y fisuras chicas
    const b1 = suBloques(G, rocosa ? 4 : 40, 131, rocosa ? 1.5 : 0.35), b2 = suBloques(G, rocosa ? 13 : 90, 173, rocosa ? 1.2 : 0.5);
    await expYield();
    const a3 = [0, 0, 0], c3 = [0, 0, 0];
    let hOut = 0;
    // dos lecturas corridas de la misma textura, elegidas por ruido y por el relieve
    const toma = (C, x, y, f, out, o, esc = 1) => {
      const q = C.n * esc * Sb / S, a = ((y * q + o * 131 | 0) % Sb) * Sb + (x * q + o * 57 | 0) % Sb, b = ((y * q + 0.37 * Sb + o * 71 | 0) % Sb) * Sb + (x * q + 0.61 * Sb + o * 29 | 0) % Sb, t = ss(-0.14, 0.14, (f - 0.5) * 2.4 + (C.H[b] - C.H[a]) * 0.6);
      hOut = C.H[a] * (1 - t) + C.H[b] * t;
      for (let c = 0; c < 3; c++) out[c] = C.F[a * 3 + c] * (1 - t) + C.F[b * 3 + c] * t;
    };
    for (let y = 0; y < S; y++) {
      const gy = y / S * G, j0 = gy | 0, fy = gy - j0, r0 = j0 * G, r1 = (j0 + 1) % G * G;
      for (let x = 0; x < S; x++) {
        const gx = x / S * G, i0 = gx | 0, fx = gx - i0, i1 = (i0 + 1) % G, w0 = (1 - fx) * (1 - fy), w1 = fx * (1 - fy), w2 = (1 - fx) * fy, w3 = fx * fy, L = (A) => A[r0 + i0] * w0 + A[r0 + i1] * w1 + A[r1 + i0] * w2 + A[r1 + i1] * w3, near = (fy < 0.5 ? r0 : r1) + (fx < 0.5 ? i0 : i1);
        const n0 = L(f0), n1 = L(f1), n2 = L(f2), n3 = L(f3), n4 = L(f4);
        let r, g, b, m = 0.5;
        // tierra: está debajo de todo
        toma(T, x, y, n0, a3, 0);
        const ht = hOut;
        r = a3[0], g = a3[1], b = a3[2];
        let l = 1 + (n4 - 0.5) * 0.2 + (n3 - 0.5) * 0.16;
        // piedra suelta: cada celda que toca tiene una, con luz arriba a la izquierda y sombra al pie
        const piedra = (B, cubre, tam) => {
          const az = B.A[near];
          if (az > cubre) return 0;
          const d = L(B.D) - tam * (0.15 + az / cubre * 0.5), e = ss(0, px * 2.2, d), X = B.X[near], Y = B.Y[near];
          if (d < 0) {
            l *= 1 - 0.35 * ss(-tam * 0.7, 0, d) * ss(-0.02, 0.05, X + Y);
            return 0;
          }
          const fa = Math.sin(az * 5e3) * X + Math.cos(az * 5e3) * Y > tam * 0.12 ? 0.9 : 1.04, lu = (0.8 + 0.22 * ss(0, tam * 0.35, d) - Math.max(-0.2, Math.min(0.2, (X + Y) / tam * 0.2))) * fa, t = 0.78 + 0.4 * (az * 977 % 1);
          for (let c = 0; c < 3; c++) c3[c] = (R.me[c] * 0.6 + T.me[c] * 0.4) * t * lu * (0.7 + 0.5 * a3[1] / T.me[1] * 0.6 + (ht - 0.5) * 0.3);
          return e;
        };
        const px = SU_M / S;
        if (clase === "tierra") {
          // ripio menudo en manchones, terrones, pasto seco ralo y alguna piedra
          toma(R, x, y, 1 - n0, c3, 1);
          const tr = ss(-0.1, 0.1, (n2 - 0.72) * 2.6 + (hOut - ht) * 0.5);
          for (let c = 0, k; c < 3; c++) k = c3[c] * (0.55 * T.me[c] / R.me[c] + 0.45), c === 0 ? r += (k - r) * tr : c === 1 ? g += (k - g) * tr : b += (k - b) * tr;
          toma(Q, x, y, n0, a3, 2);
          const tq = ss(-0.2, 0.2, (n1 - 0.86) * 2 + (hOut - 0.55) * 1.6 + (n3 - 0.5) * 0.9) * 0.6;
          // paja rala, apenas más clara que la tierra: entera se veía como un parche repetido
          for (let c = 0; c < 3; c++) a3[c] *= 0.45 + 0.55 * T.me[c] / Q.me[c];
          r += (a3[0] - r) * tq, g += (a3[1] - g) * tq, b += (a3[2] - b) * tq;
          l *= 1 - 0.2 * ss(0.75, 1, 1 - n1);
          toma(T, x, y, n0, a3, 0);
          const e1 = piedra(b1, 0.025, 0.045);
          e1 && (r += (c3[0] - r) * e1, g += (c3[1] - g) * e1, b += (c3[2] - b) * e1);
          const e2 = piedra(b2, 0.07, 0.016);
          e2 && (r += (c3[0] - r) * e2, g += (c3[1] - g) * e2, b += (c3[2] - b) * e2);
          m = ht;
        } else if (clase === "pasto" || clase === "bosque") {
          const bos = clase === "bosque";
          toma(P, x, y, n0, a3, 1);
          const h1 = hOut;
          toma(Q, x, y, 1 - n0, c3, 2);
          // pasto verde y seco en manchones; en el bosque, hojarasca con musgo y pasto ralo
          const k = ss(-0.12, 0.12, (n1 * (bos ? 1 : 0.45) + (bos ? 0 : n2 * 0.55) - (bos ? 0.86 - (n3 - 0.5) * 0.8 : seco ? 0.35 : 0.62)) * 2.4 + (hOut - h1) * 0.5), kk = bos ? k * 0.6 : k;
          if (!bos) for (let c = 0; c < 3; c++) {
            // el verde y el seco se acercan entre sí: desde lejos no se ven parches que se repiten
            const me = P.me[c] * 0.6 + Q.me[c] * 0.4;
            a3[c] *= 0.45 + 0.55 * me / P.me[c], c3[c] *= 0.45 + 0.55 * me / Q.me[c];
          }
          else for (let c = 0; c < 3; c++) c3[c] *= 0.3 + 0.7 * P.me[c] / Q.me[c];
          let r1_ = a3[0] + (c3[0] - a3[0]) * kk, g1_ = a3[1] + (c3[1] - a3[1]) * kk, b1_ = a3[2] + (c3[2] - a3[2]) * kk;
          const h = h1 + (hOut - h1) * kk;
          if (bos) {
            const mu = ss(0.8, 0.95, n4) * ss(0.35, 0.6, n3) * 0.6, y0 = (r1_ + g1_ + b1_) / 3;
            r1_ += (y0 * 0.72 - r1_) * mu, g1_ += (y0 * 0.98 - g1_) * mu, b1_ += (y0 * 0.42 - b1_) * mu;
          }
          // matas: claras arriba, oscuras entre una y otra
          const la = l * (1 + (n3 - 0.5) * (bos ? 0.35 : 0.6)) * (0.8 + 0.4 * ss(0.2, 0.75, h)) * (1 + (n2 - 0.5) * 0.22);
          // claros con tierra: el borde lo recorta el relieve del pasto
          const claro = n2 * 0.7 + n1 * 0.3, cu = ss(-0.05, 0.05, claro - (bos ? 0.13 : 0.2) + (h - 0.5) * 0.3 + (n3 - 0.5) * 0.25);
          const so = 1 - 0.3 * (1 - cu) * ss(0.1, 0.24, claro);
          // en el bosque el claro tiene el color de la hojarasca: no se recorta como un parche
          if (bos) r *= 0.35 + 0.65 * P.me[0] / T.me[0], g *= 0.35 + 0.65 * P.me[1] / T.me[1], b *= 0.35 + 0.65 * P.me[2] / T.me[2];
          r = r * l * so * (1 - cu) + r1_ * la * cu, g = g * l * so * (1 - cu) + g1_ * la * cu, b = b * l * so * (1 - cu) + b1_ * la * cu;
          l = 1;
          m = cu * (0.7 + 0.3 * ss(0.2, 0.6, h));
        } else {
          // roca: bloques con caras inclinadas, dos escalas de grano, fisuras, líquenes y tierra en las juntas
          const az = b1.A[near], X = b1.X[near], Y = b1.Y[near], an = az * 6.283, d1 = L(b1.D), d2 = L(b2.D);
          toma(P, x, y, n0, a3, 1);
          const h1 = hOut;
          toma(P, x, y, 1 - n0, c3, 4, 3);
          const h2 = hOut;
          const y0 = 0.9 + 0.2 * az, ab = ss(0.42, 0.62, n1), plano = 1 + Math.max(-0.22, Math.min(0.22, (Math.cos(an) * X + Math.sin(an) * Y) * 0.2)), bis = 1 + 0.18 * ab * (1 - ss(0, 0.12, d1)) * (X + Y < 0 ? 1 : -1);
          const f = (1 - 0.62 * ab * (1 - ss(0, 0.012 + 0.05 * n3, d1 + (h1 - 0.5) * 0.03))) * (1 - 0.5 * (1 - ss(0.002, 0.016, d2 + (h2 - 0.5) * 0.02)) * ss(0.4, 0.6, n2));
          l = y0 * plano * bis * f * (1 + (n3 - 0.5) * 0.3) * (1 + (n4 - 0.5) * 0.2);
          const fi = Math.pow(Math.max(0.3, c3[1] / P.me[1]), 0.48), co = Math.pow(Math.max(0.3, a3[1] / P.me[1]), 0.25);
          // color de roca serrana: pardo grisáceo, con vetas claras de cuarzo y manchas de óxido
          const af = clase === "aflora", l0 = Math.max(0.2, (a3[0] + a3[1] + a3[2]) / (P.me[0] + P.me[1] + P.me[2])), a2 = b2.A[near], g2 = a2 * 977 % 1 * 6.283;
          // caras chicas: cada bloque de medio metro mira para otro lado
          const cara = 1 + (a2 - 0.5) * 0.24 + Math.max(-0.14, Math.min(0.14, (Math.cos(g2) * b2.X[near] + Math.sin(g2) * b2.Y[near]) * 0.55)) + 0.12 * (1 - ss(0, 0.05, d2)) * (b2.X[near] + b2.Y[near] < 0 ? 1 : -1);
          const ro = Math.pow(l0 * fi, 0.62) * cara, cz = ss(0.5, 0.8, n4 * 0.7 + n2 * 0.3 + (n3 - 0.5) * 0.9 + (h1 - 0.5) * 0.4), ox = ss(0.55, 0.95, n2 + (n3 - 0.5) * 0.5) * 0.5, va = 0.7 * n1 + 0.3 * az;
          const tono = (A2, B2, C2, D2, c) => {
            let v = A2 + (B2 - A2) * va;
            v += (D2 - v) * ox;
            v += (C2 - v) * cz * (af ? 0.85 : 0.6);
            // queda parte del matiz propio de la textura
            return v * ro * (1 + 0.35 * (a3[c] / P.me[c] / l0 - 1));
          };
          if (af) r = tono(172, 198, 226, 190, 0), g = tono(140, 166, 200, 144, 1), b = tono(112, 134, 170, 104, 2);
          else r = tono(122, 156, 202, 154, 0), g = tono(101, 132, 184, 113, 1), b = tono(85, 107, 160, 80, 2);
          const li = ss(0.78, 0.92, n1) * ss(0.45, 0.6, n3) * 0.5, q = (r + g + b) / 3;
          r += (q * 1.12 - r) * li, g += (q * 1.14 - g) * li, b += (q * 0.86 - b) * li;
          // tierra y pasto metidos en las juntas anchas y en algunos huecos
          let ju = Math.max((1 - ss(0.01, 0.07, d1 + (h1 - 0.5) * 0.08)) * ss(0.6, 0.8, n4) * ab, ss(0.95, 1, n2 + (0.5 - h1) * 0.16));
          if (af) ju = Math.max(ju, ss(0.62, 0.7, n2 * 0.6 + n1 * 0.4 + (0.5 - h1) * 0.25));
          toma(T, x, y, n0, a3, 0);
          const tl = (a3[0] + a3[1] + a3[2]) / (T.me[0] + T.me[1] + T.me[2]) * (af ? 1 : 0.82);
          r = r * l * (1 - ju) + 178 * tl * ju, g = g * l * (1 - ju) + 138 * tl * ju, b = b * l * (1 - ju) + 102 * tl * ju;
          l = 1;
          m = (1 - ju) * (0.75 + 0.25 * ss(0.2, 0.6, h1));
        }
        const p = (y * S + x) * 3;
        F[p] = r * l, F[p + 1] = g * l, F[p + 2] = b * l, M[y * S + x] = m;
      }
      if ((y & 63) === 0) await expYield();
    }
    return { F, M, S, m: SU_M };
  }
  ed3.suHacer = suHacer;
  ed3.pkGuardar = pkGuardar;
