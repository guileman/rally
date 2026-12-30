  // src/edit3d/rocas.js
  // Rocas según la foto satelital. La roca es más gris que el pasto y menos rojiza que la tierra de la misma foto; las luces y sombras de la foto dan
  // la forma: la cara clara mira al sol y la oscura le da la espalda. El resultado es una grilla (rf) que se guarda con el tramo;
  // ed3.tz / ed3.pt llevan una entrada f:"foto" que la nombra, así deshacer funciona igual que con las brochas.
  var RF_C = 0.8, RF_N = 32, RF_F = 0.6, RF_MAX = 120;
  ed3.rf = /* @__PURE__ */ new Map();
  ed3.fo = { sens: 0.5, h: 2, dist: 60, tex: 0.7, sol: -1, tipo: "gris" };
  /** Se queda solo con la foto cercana al camino, para no retener la imagen entera en memoria. */
  function rfFoto(w) {
    const g = w && w.ground, F = g && g.foto, r = w && w.road, b = w && w.bounds;
    if (!F || !F.sat || !r || !b) return;
    const S = F.sat, n = 64, mx = (b.xMax - b.xMin) / S.width, mz = (b.zMax - b.zMin) / S.height, T = /* @__PURE__ */ new Map(), R = RF_MAX + 30, st = Math.max(1, Math.round(15 / r.ds));
    for (let k = 0; k < r.n; k += st) {
      const i0 = Math.max(0, Math.floor((r.x[k] - R - b.xMin) / mx / n)), i1 = Math.min((S.width - 1) / n | 0, Math.floor((r.x[k] + R - b.xMin) / mx / n)), j0 = Math.max(0, Math.floor((r.z[k] - R - b.zMin) / mz / n)), j1 = Math.min((S.height - 1) / n | 0, Math.floor((r.z[k] + R - b.zMin) / mz / n));
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
        const q = j * 65536 + i;
        if (T.has(q)) continue;
        const t = new Uint8Array(n * n * 3);
        for (let v = 0; v < n; v++) for (let u = 0; u < n; u++) {
          const p = (Math.min(S.height - 1, j * n + v) * S.width + Math.min(S.width - 1, i * n + u)) * 4, o = (v * n + u) * 3;
          t[o] = S.data[p], t[o + 1] = S.data[p + 1], t[o + 2] = S.data[p + 2];
        }
        T.set(q, t);
      }
    }
    g.foto = { T, mx, mz, sol: F.sun };
  }
  /** Desenfoque: tres pasadas de promedio móvil (casi gaussiano). s en puntos. */
  function rfBorra(A, W, H, s) {
    const r = Math.max(1, Math.round((Math.sqrt(4 * s * s + 1) - 1) / 2)), B = new Float32Array(A.length), n = 1 / (2 * r + 1);
    let a = Float32Array.from(A), b = B;
    for (let k = 0; k < 3; k++) {
      for (let y = 0; y < H; y++) {
        const o = y * W;
        let m = a[o] * r;
        for (let x = 0; x <= r; x++) m += a[o + Math.min(W - 1, x)];
        for (let x = 0; x < W; x++) b[o + x] = m * n, m += a[o + Math.min(W - 1, x + r + 1)] - a[o + Math.max(0, x - r)];
      }
      for (let x = 0; x < W; x++) {
        let m = b[x] * r;
        for (let y = 0; y <= r; y++) m += b[Math.min(H - 1, y) * W + x];
        for (let y = 0; y < H; y++) a[y * W + x] = m * n, m += b[Math.min(H - 1, y + r + 1) * W + x] - b[Math.max(0, y - r) * W + x];
      }
    }
    return a;
  }
  /** Saturación (0 = gris) y tono (0 = rojizo, 1 = amarillo, más = verdoso) de un color. */
  var rfSat = (r, g, b) => {
    const a = Math.max(r, g, b);
    return (a - Math.min(r, g, b)) / (a + 0.012);
  }, rfTono = (r, g, b) => Math.max(-1, Math.min(2, (g - b) / (Math.max(r - b, 0) + 0.02)));
  /** Referencias de esta foto: hasta qué saturación es gris, y el brillo y el tono del medio. Así sirve en una sierra seca o en una verde. */
  function rfRef(F) {
    const S = [], L = [], H = [];
    // promedios de 4 x 4 puntos: sin el ruido de la compresión
    for (const t of F.T.values()) for (let v = 0; v < 64; v += 8) for (let u = 0; u < 64; u += 8) {
      let r = 0, g = 0, b = 0;
      for (let q = 0; q < 16; q++) {
        const o = ((v + (q >> 2)) * 64 + u + (q & 3)) * 3;
        r += t[o], g += t[o + 1], b += t[o + 2];
      }
      r /= 4080, g /= 4080, b /= 4080;
      const l = 0.3 * r + 0.59 * g + 0.11 * b;
      if (l > 0.12) S.push(rfSat(r, g, b)), L.push(l), H.push(rfTono(r, g, b));
    }
    if (S.length < 50) return { s: 0.24, l: 0.35, t: 0.65 };
    // corte entre gris y color: el que mejor separa la foto en dos grupos (Otsu)
    const h = new Float64Array(100), n = S.length;
    let m = 0, w0 = 0, m0 = 0, bs = -1, k = 0;
    for (const x of S) h[Math.min(99, x * 100 | 0)]++;
    for (let i = 0; i < 100; i++) m += i * h[i];
    for (let i = 0; i < 99; i++) {
      w0 += h[i], m0 += i * h[i];
      if (!w0 || w0 === n) continue;
      const d = m0 / w0 - (m - m0) / (n - w0), q = w0 * (n - w0) * d * d;
      if (q > bs) bs = q, k = i + 1;
    }
    const me = (A) => A.sort((a, b) => a - b)[A.length >> 1];
    return { s: Math.max(0.14, Math.min(0.31, k / 100)), l: me(L), t: me(H) };
  }
  /** Un bloque de la foto -> [M: dónde hay roca 0..1, h: forma según las sombras] a RF_F metros por punto. */
  function rfBloque(F, b, x0, z0, W, H, sens, ax, az, ref) {
    const N = W * H, L = new Float32Array(N), ex = new Float32Array(N), cr = new Float32Array(N), cg = new Float32Array(N), cb = new Float32Array(N), px = RF_F, roja = ed3.fo.tipo === "roja";
    let t = null, tk = -1, hay = 0;
    const lee = (i, j, c) => {
      const k = (j >> 6) * 65536 + (i >> 6);
      if (k !== tk) t = F.T.get(k), tk = k;
      return t ? t[((j & 63) * 64 + (i & 63)) * 3 + c] : -1;
    };
    // si la foto es más fina que la grilla se promedian varios puntos
    const e = Math.max(1, Math.min(3, Math.round(px / F.mx)));
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      let R = 0, G = 0, B = 0, n = 0;
      for (let q = 0; q < e * e; q++) {
        const fx = Math.max(0, (x0 + (x + (q % e + 0.5) / e) * px - b.xMin) / F.mx - 0.5), fz = Math.max(0, (z0 + (y + ((q / e | 0) + 0.5) / e) * px - b.zMin) / F.mz - 0.5), i = Math.floor(fx), j = Math.floor(fz), u = fx - i, v = fz - j;
        if (lee(i, j, 0) < 0 || lee(i + 1, j, 0) < 0 || lee(i, j + 1, 0) < 0 || lee(i + 1, j + 1, 0) < 0) continue;
        const m = (c) => (lee(i, j, c) * (1 - u) + lee(i + 1, j, c) * u) * (1 - v) + (lee(i, j + 1, c) * (1 - u) + lee(i + 1, j + 1, c) * u) * v;
        R += m(0), G += m(1), B += m(2), n++;
      }
      const o = y * W + x;
      if (!n) {
        L[o] = -1;
        continue;
      }
      R /= n * 255, G /= n * 255, B /= n * 255, hay++;
      cr[o] = R, cg[o] = G, cb[o] = B;
      L[o] = 0.3 * R + 0.59 * G + 0.11 * B, ex[o] = (2 * G - R - B) / (R + G + B + 0.02);
    }
    if (!hay) return null;
    let me = 0;
    for (let o = 0; o < N; o++) if (L[o] >= 0) me += L[o];
    me /= hay;
    for (let o = 0; o < N; o++) if (L[o] < 0) L[o] = me;
    const bo = (A, m) => rfBorra(A, W, H, m / px), m14 = bo(L, 14), L8 = bo(L, 0.8), L7 = bo(L, 7), e15 = bo(ex, 1.5), ar = new Float32Array(N);
    // árboles: manchas muy oscuras que no tiran a gris ni a rosado. Se tapan para que no parezcan roca
    for (let o = 0; o < N; o++) ar[o] = (1 - rlSS(0.42, 0.62, L8[o] / m14[o])) * rlSS(-0.03, 0.01, e15[o]) > 0.4 ? 1 : 0;
    const A = bo(ar, 2), L2 = new Float32Array(N);
    for (let o = 0; o < N; o++) A[o] = Math.min(1, A[o] * 4), L2[o] = L[o] * (1 - A[o]) + L7[o] * A[o];
    const a6 = bo(L2, 0.6), a7 = bo(L2, 7), a14 = bo(L2, 14), rel = new Float32Array(N), r2 = new Float32Array(N);
    for (let o = 0; o < N; o++) rel[o] = Math.max(-0.28, Math.min(0.28, (a6[o] - a7[o]) / (a14[o] + 0.05))), r2[o] = rel[o] * rel[o];
    const en = bo(r2, 4), R1 = bo(cr, 0.9), G1 = bo(cg, 0.9), B1 = bo(cb, 0.9), g0 = new Float32Array(N), M = new Float32Array(N), sg = ref.s + 0.1 * (sens - 0.5);
    if (roja) {
      // roca del color de la tierra: el color no ayuda, manda el contraste fino en lo que no es verde
      const co = bo(ex.map((v, o) => v * (1 - A[o])), 2.5), u = 0.095 - 0.07 * sens;
      for (let o = 0; o < N; o++) M[o] = rlSS(u * 0.75, u * 1.35, Math.sqrt(en[o]) * (1 - rlSS(-5e-3, 0.045, co[o])) * (1 - A[o]));
    } else for (let o = 0; o < N; o++) {
      const s = rfSat(R1[o], G1[o], B1[o]), l = 0.3 * R1[o] + 0.59 * G1[o] + 0.11 * B1[o];
      // tierra pelada y huellas: claras y más rojizas que el resto. Si casi no hay color el tono no dice nada
      const ti = (1 - rlSS(ref.t - 0.11, ref.t - 0.02, rfTono(R1[o], G1[o], B1[o]))) * rlSS(0.1, 0.17, s) * rlSS(ref.l * 0.9, ref.l * 1.15, l);
      g0[o] = (1 - rlSS(sg - 0.045, sg + 0.035, s)) * rlSS(ref.l * 0.45, ref.l * 0.7, l) * (1 - ti) * (1 - A[o]);
    }
    // se juntan los pedazos de un mismo afloramiento y se descartan los puntos sueltos y lo liso (asfalto, techos, campo parejo)
    const g1 = bo(g0, 1.2);
    if (!roja) for (let o = 0; o < N; o++) M[o] = rlSS(0.3, 0.6, g1[o]) * rlSS(0.02, 0.045, Math.sqrt(en[o]));
    // altura: se suman las luces del lado del sol y se restan las del otro, cada vez con menos peso
    const la = 4 / px, h = new Float32Array(N), T = [];
    for (let k = 1; k < 3 * la; k++) T.push([Math.round(k * ax) + Math.round(k * az) * W, Math.round(k * ax), Math.round(k * az), Math.exp(-k / la)]);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const o = y * W + x;
      if (M[o] < 0.02) continue;
      let s = 0;
      for (const [d, i, j, k] of T) if (x + i >= 0 && x + i < W && y + j >= 0 && y + j < H && x - i >= 0 && x - i < W && y - j >= 0 && y - j < H) s += k * (rel[o + d] - rel[o - d]);
      h[o] = s;
    }
    return [M, bo(h, 0.6), bo(M, 5)];
  }
  /** De dónde viene la luz en la foto (0 = norte, 90 = este). */
  function rfSol(F) {
    if (ed3.fo.sol >= 0) return ed3.fo.sol;
    const te = ed3.world.__te, sur = !te || !te.path || !te.path[0] || te.path[0].lat < 0;
    // las fotos se toman a media mañana: al sur del ecuador el sol está al noreste y al norte, al sudeste
    const p = sur ? 55 : 130, a = F.sol && F.sol.azimuthDeg, d = isFinite(a) ? Math.abs((a - p + 540) % 360 - 180) : 999;
    return d < 60 && F.sol.confidence > 0.3 ? a : p;
  }
  async function rfGenerar() {
    const w = ed3.world, F = w && w.ground && w.ground.foto, u = ed3.fo, r = w && w.road;
    if (!w.__esc || !F || !F.T || !r) return ed3Msg("Hace falta un tramo generado desde el mapa con foto satelital. Si lo tenías abierto de antes, volvé a generarlo.");
    if (ed3.foT) return;
    ed3.foT = true;
    ed3Ui();
    try {
      const b = w.bounds, B = 160, m = 24, D = u.dist, az = rfSol(F) * Math.PI / 180, bl = /* @__PURE__ */ new Set(), st = Math.max(1, Math.round(8 / r.ds)), P = [], ref = rfRef(F);
      for (let k = 0; k < r.n; k += st) P.push([r.x[k], r.z[k]]);
      for (const p of P) for (let j = Math.floor((p[1] - D - b.zMin) / B); j <= Math.floor((p[1] + D - b.zMin) / B); j++) for (let i = Math.floor((p[0] - D - b.xMin) / B); i <= Math.floor((p[0] + D - b.xMin) / B); i++) if (i >= 0 && j >= 0 && b.xMin + i * B < b.xMax && b.zMin + j * B < b.zMax) bl.add(j * 65536 + i);
      const nb = B / RF_C, W = Math.round((B + 2 * m) / RF_F), out = [], mu = [];
      let n = 0, tot = 0, con = 0;
      for (const q of bl) {
        const X = b.xMin + (q & 65535) * B, Z = b.zMin + (q >> 16) * B, R = rfBloque(F, b, X - m, Z - m, W, W, u.sens, Math.sin(az), -Math.cos(az), ref), c = P.filter((p) => p[0] > X - D && p[0] < X + B + D && p[1] > Z - D && p[1] < Z + B + D);
        ed3Msg("Buscando rocas en la foto… " + Math.round(++n / bl.size * 100) + " %");
        await expYield();
        if (!R) continue;
        const o = new Float32Array(nb * nb * 3);
        for (let j = 0; j < nb; j++) for (let i = 0; i < nb; i++) {
          const x = X + i * RF_C, z = Z + j * RF_C;
          let d = 1e9;
          for (const p of c) d = Math.min(d, (p[0] - x) ** 2 + (p[1] - z) ** 2);
          d = Math.sqrt(d);
          if (d > D) continue;
          tot++;
          const fx = (i * RF_C + m) / RF_F - 0.5, fz = (j * RF_C + m) / RF_F - 0.5, a = Math.floor(fx), e = Math.floor(fz), s = fx - a, t = fz - e, k = e * W + a, L = (A) => (A[k] * (1 - s) + A[k + 1] * s) * (1 - t) + (A[k + W] * (1 - s) + A[k + W + 1] * s) * t, M = L(R[0]) * (1 - rlSS(D * 0.85, D, d));
          if (M < 0.02) continue;
          const p = (j * nb + i) * 3;
          o[p] = M, o[p + 1] = L(R[1]), o[p + 2] = L(R[2]);
          if (M > 0.5) con++, mu.push(o[p + 1]);
        }
        out.push([q, o]);
      }
      if (!con) return ed3Msg("No encontré rocas en la foto cerca del camino. Probá subir «Cuánto detecta» o cambiar el «Color de la roca».");
      // las rocas más marcadas de esta foto llegan a la altura elegida
      mu.sort((p, q) => p - q);
      const p93 = Math.max(0.15, mu[Math.min(mu.length - 1, mu.length * 0.93 | 0)]), T = /* @__PURE__ */ new Map();
      for (const [q, o] of out) for (let j = 0; j < nb; j++) for (let i = 0; i < nb; i++) {
        const p = (j * nb + i) * 3;
        if (!o[p]) continue;
        const v = Math.round(o[p] * Math.max(0.12, Math.min(1.25, 0.2 + 0.22 * o[p + 2] + 0.6 * Math.max(-0.5, Math.min(1.4, o[p + 1] / p93)))) * 200);
        if (v < 1) continue;
        const I = (q & 65535) * nb + i, J = (q >> 16) * nb + j, k = (J >> 5) * 65536 + (I >> 5);
        let t = T.get(k);
        t || T.set(k, t = new Uint8Array(RF_N * RF_N));
        t[(J & 31) * RF_N + (I & 31)] = v;
      }
      if (ed3.world !== w) return;
      const id = "f" + ed3Id();
      ed3.rf.set(id, { c: [RF_C, RF_C], x0: b.xMin, z0: b.zMin, T });
      ed3Do(() => {
        rfFuera();
        const s = Math.random() * 1e6 | 0;
        // va primero: lo que hagas con las brochas queda encima
        ed3.tz.unshift({ o: "s", d: "t", f: "foto", k: id, h: u.h, r: 1, s, p: [] });
        if (u.tex > 0) ed3.pt.unshift({ q: "p_roca", d: "t", f: "foto", k: id, r: 1, a: u.tex, s, p: [] });
        rlTodo();
      });
      ed3Ground();
      ed3Msg("Listo: rocas en el " + Math.max(1, Math.round(con / tot * 100)) + " % del terreno hasta " + D + " m del camino.");
    } finally {
      ed3.foT = false;
      ed3Ui();
    }
  }
  /** Saca las rocas de la foto y lo que se les había borrado con la brocha. */
  function rfFuera() {
    ed3.tz = ed3.tz.filter((T) => T.f !== "foto" && T.o !== "x");
    ed3.pt = ed3.pt.filter((T) => T.f !== "foto" && T.f !== "quita");
  }
  function rfQuitar() {
    ed3Do(() => (rfFuera(), rlTodo()));
    ed3Ground();
  }
  var rfHay = () => ed3.tz.some((T) => T.f === "foto");
  /** Altura 0..1,25 de la grilla en un punto. */
  function rfLee(R, x, z) {
    const fx = (x - R.x0) / R.c[0], fz = (z - R.z0) / R.c[1], i = Math.floor(fx), j = Math.floor(fz), u = fx - i, v = fz - j, g = (a, b) => {
      const t = R.T.get((b >> 5) * 65536 + (a >> 5));
      return t ? t[(b & 31) * RF_N + (a & 31)] : 0;
    };
    return ((g(i, j) * (1 - u) + g(i + 1, j) * u) * (1 - v) + (g(i, j + 1) * (1 - u) + g(i + 1, j + 1) * u) * v) / 200;
  }
  /** Recorre los puntos de una grilla de paso c que caen en zonas con roca. */
  function rfZona(R, c, x0, z0, nx, nz, fn) {
    const lx = RF_N * R.c[0], lz = RF_N * R.c[1], ya = /* @__PURE__ */ new Set();
    for (const k of R.T.keys()) {
      const X = R.x0 + (k & 65535) * lx, Z = R.z0 + (k >> 16) * lz;
      const i0 = Math.max(1, Math.ceil((X - R.c[0] - x0) / c)), i1 = Math.min(nx - 2, Math.ceil((X + lx - x0) / c)), j0 = Math.max(1, Math.ceil((Z - R.c[1] - z0) / c)), j1 = Math.min(nz - 2, Math.ceil((Z + lz - z0) / c));
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
        // cada punto lo hace un solo cuadro: el suyo o, si ahí no hay roca, el primero que lo toca
        const a = Math.floor((x0 + i * c - R.x0) / lx + 1e-7), b = Math.floor((z0 + j * c - R.z0) / lz + 1e-7);
        if (b * 65536 + a !== k) {
          const q = j * 131072 + i;
          if (R.T.has(b * 65536 + a) || ya.has(q)) continue;
          ya.add(q);
        }
        fn(i, j, x0 + i * c, z0 + j * c);
      }
    }
  }
  /** Forma final por punto de relieve: la foto da el bulto y el cálculo agrega bloques y filos que la foto no llega a mostrar. */
  function rfForma(R, s) {
    const w = ed3.world, b = w.bounds;
    if (R.g && R.w === w) return R.g;
    const G = /* @__PURE__ */ new Map(), rd = w.road, hw = rd ? rd.halfWidth : 0;
    rfZona(R, RL_D, b.xMin, b.zMin, Math.floor((b.xMax - b.xMin) / RL_D) + 1, Math.floor((b.zMax - b.zMin) / RL_D) + 1, (i, j, x, z) => {
      let v = rfLee(R, x, z);
      if (v < 0.01) return;
      const c = ed3Cerca(x, z);
      if (c) v *= rlSS(hw + 1.2, hw + 4.5, c.d);
      if (v < 0.01) return;
      const e = 1 - Math.abs(2 * rlRuido(x * 0.55, z * 0.55, s + 3) - 1);
      rlSuma(G, i, j, v * (0.66 + 0.4 * rlLosa(x, z, s) + 0.26 * e * e));
    });
    return R.w = w, R.g = G;
  }
  function rfRelieve(T) {
    const R = ed3.rf.get(T.k), w = ed3.world;
    if (!R) return;
    // __rf: lo que aporta la foto en cada punto; la brocha de quitar trabaja sobre esto
    w.__rf = w.__rf || /* @__PURE__ */ new Map();
    for (const [k, c] of rfForma(R, T.s)) {
      let a = w.__rl.get(k), q = w.__rf.get(k);
      a || w.__rl.set(k, a = new Float32Array(RL_N * RL_N));
      q || w.__rf.set(k, q = new Float32Array(RL_N * RL_N));
      for (let i = 0; i < c.length; i++) a[i] += c[i] * T.h, q[i] += c[i] * T.h;
    }
  }
  function rfPinta(T) {
    const R = ed3.rf.get(T.k);
    if (!R) return;
    // con el color de la foto: así cada afloramiento queda del gris que tiene
    const M = ptMapa(), id = ptId(T.q === "p_roca" ? "@rocafoto" : T.q), rd = ed3.world.road, hw = rd ? rd.halfWidth : 0;
    if (!id) return;
    rfZona(R, M.c, M.x0 + M.c / 2, M.z0 + M.c / 2, M.nx, M.nz, (i, j, x, z) => {
      let v = rlSS(0.1, 0.3, rfLee(R, x, z) + (rlFbm(x * 0.8, z * 0.8, 23) - 0.5) * 0.12);
      if (v <= 0) return;
      const c = ed3Cerca(x, z);
      if (c) v *= rlSS(hw + 0.8, hw + 2.6, c.d);
      v = Math.round(v * T.a * 255);
      if (v > 0) ptPon(M.a, (j * M.nx + i) * 4, id, v);
    });
  }
  /** Brocha de quitar: baja solo lo que puso la foto. */
  function rfBorrar(T, x, z) {
    const w = ed3.world, b = w.bounds, G = w.__rf, R = T.r * 1.05;
    for (let j = Math.max(1, Math.floor((z - R - b.zMin) / RL_D)); j <= (z + R - b.zMin) / RL_D; j++) for (let i = Math.max(1, Math.floor((x - R - b.xMin) / RL_D)); i <= (x + R - b.xMin) / RL_D; i++) {
      const h = G ? rlCelda(G, i, j) : 0;
      if (!h) continue;
      const q = -h * (1 - rlSS(0.75, 1, Math.hypot(b.xMin + i * RL_D - x, b.zMin + j * RL_D - z) / T.r));
      rlSuma(G, i, j, q), rlSuma(w.__rl, i, j, q);
    }
    return [x - R, x + R, z - R, z + R];
  }
  // ---- guardar con el tramo: solo los cuadros con roca, en texto
  function rfGuarda(F) {
    const o = {};
    for (const T of ed3.tz) if (T.f === "foto" && ed3.rf.has(T.k)) {
      const R = ed3.rf.get(T.k);
      if (!R.b64) {
        const L = [...R.T.values()], u = new Uint8Array(L.length * RF_N * RF_N);
        L.forEach((t, i) => u.set(t, i * RF_N * RF_N));
        let s = "";
        for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768));
        R.b64 = btoa(s);
      }
      o[T.k] = { a: F.to(R.x0, R.z0), b: F.to(R.x0 + 1e3 * R.c[0], R.z0 + 1e3 * R.c[1]), t: [...R.T.keys()], d: R.b64 };
    }
    return o;
  }
  function rfCarga(F, o) {
    for (const k in o || {}) {
      const q = o[k], a = F.from(...q.a), b = F.from(...q.b), s = atob(q.d), n = RF_N * RF_N, T = /* @__PURE__ */ new Map();
      q.t.forEach((t, i) => T.set(t, Uint8Array.from(s.substr(i * n, n), (c) => c.charCodeAt(0))));
      ed3.rf.set(k, { c: [(b[0] - a[0]) / 1e3, (b[1] - a[1]) / 1e3], x0: a[0], z0: a[1], T, b64: q.d });
    }
  }
