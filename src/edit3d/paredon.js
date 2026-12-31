  // ---------------------------------------------------------------------------------------------------------------
  // Paredones pintados: se guardan los TRAZOS (ed3.pr) y la roca se vuelve a armar a partir de ellos, por cuadros de
  // PR_L metros. Cada cuadro sale de un campo 3D en coordenadas del mundo (pared + bloques + grietas + ruido), así los
  // vecinos coinciden justo en la unión. Trazo: { r, h, b, g, f, m, p:[[x,z],…] } o { x:1, r, p } para quitar.
  // ---------------------------------------------------------------------------------------------------------------
  var PR_L = 12, PR_PASO = 0.25, PR_BLO = { chicos: 1.7, medianos: 2.8, grandes: 4.2 };
  var PR_FORMAS = { pared: "Paredón (cara vertical)", aflora: "Afloramiento (redondeado)" };
  ed3.pr = [];
  ed3.pa = { o: "pinta", f: "pared", radio: 5, h: 6, b: "medianos", g: 0.6, m: true, limpia: true };
  /** Arma un cuadro. No usa nada de afuera: corre igual en un hilo aparte. */
  function prGen(T) {
    const { x0, z0, L, p, n, gp, gm, H, D, tr } = T, N = Math.round(L / p), W = N + 3, K = p < 0.4 ? 7 : 2, C = W + 2 * K, co = (i, j) => (j + K) * C + i + K;
    const ss = (a, b, x) => (x = Math.max(0, Math.min(1, (x - a) / (b - a))), x * x * (3 - 2 * x));
    const smax = (a, b, k) => {
      const h = Math.max(0, Math.min(1, 0.5 + 0.5 * (a - b) / k));
      return b + (a - b) * h + k * h * (1 - h);
    };
    const smin = (a, b, k) => -smax(-a, -b, k);
    const hs = (a, b, c) => {
      let h = Math.imul(a, 374761393) ^ Math.imul(b, 668265263) ^ Math.imul(c, 2147483589);
      h = Math.imul(h ^ h >>> 13, 1274126177);
      return h ^ h >>> 16;
    };
    const az = (h) => (h >>> 0) / 4294967296;
    // ruido suave en 3D, de -1 a 1 aproximadamente
    const V = new Float32Array(32768);
    for (let i = 0; i < 32768; i++) V[i] = az(hs(i, 77, 5)) * 2 - 1;
    const no = (x, y, z) => {
      const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z), u = x - i, v = y - j, w = z - k, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v), c = w * w * (3 - 2 * w);
      const i0 = i & 31, i1 = i + 1 & 31, j0 = (j & 31) << 5, j1 = (j + 1 & 31) << 5, k0 = (k & 31) << 10, k1 = (k + 1 & 31) << 10;
      const e = V[i0 | j0 | k0], f = V[i0 | j1 | k0], g = V[i0 | j0 | k1], h = V[i0 | j1 | k1], q = e + (V[i1 | j0 | k0] - e) * a, r = f + (V[i1 | j1 | k0] - f) * a, s = g + (V[i1 | j0 | k1] - g) * a, t = h + (V[i1 | j1 | k1] - h) * a, m = q + (r - q) * b;
      return (m + (s + (t - s) * b - m) * c) * 1.5;
    };
    // columnas: altura del suelo, cuánto adentro de lo pintado, alto, grietas y tamaño de bloque
    const [G, Q, A, R, B, M] = [0, 0, 0, 0, 0, 0].map(() => new Float32Array(C * C));
    let y0 = 1e9, y1 = -1e9;
    const bil = (F, x, z) => {
      const a = (x - x0 + gm) / gp, b = (z - z0 + gm) / gp, i = Math.max(0, Math.min(n - 2, Math.floor(a))), j = Math.max(0, Math.min(n - 2, Math.floor(b))), u = a - i, v = b - j, o = j * n + i;
      return (F[o] * (1 - u) + F[o + 1] * u) * (1 - v) + (F[o + n] * (1 - u) + F[o + n + 1] * u) * v;
    };
    for (let j = -K; j < W + K; j++) for (let i = -K; i < W + K; i++) {
      const x = x0 + (i - 1) * p, z = z0 + (j - 1) * p, o = co(i, j);
      let d = -99, w = 0, h = 0, g = 0, b = 0, mt = 0;
      for (const S of tr) {
        let m = 1e9;
        const P = S.p;
        for (let k = 0; k < P.length; k++) {
          const a = P[k], c = P[k + 1] || a, ux = c[0] - a[0], uz = c[1] - a[1], l = ux * ux + uz * uz, t = l ? Math.max(0, Math.min(1, ((x - a[0]) * ux + (z - a[1]) * uz) / l)) : 0, q = (x - a[0] - ux * t) ** 2 + (z - a[1] - uz * t) ** 2;
          if (q < m) m = q;
        }
        const e = S.r - Math.sqrt(m);
        if (S.x) {
          d = Math.min(d, -e);
          continue;
        }
        if (e < -3) continue;
        // alto: donde se cruzan dos trazos pasa de uno a otro de a poco
        const q = Math.max(0.02, e + 1.2) ** 2, al = S.f === "aflora" ? S.h * Math.sqrt(Math.max(0.02, 1 - (1 - Math.max(0, Math.min(1, e / S.r))) ** 2)) : S.h;
        h = (h * w + al * q) / (w + q), g = (g * w + S.g * q) / (w + q), w += q;
        if (e > d || !b) b = S.b, mt = S.m;
        d = Math.max(d, e);
      }
      d = Math.min(d, bil(D, x, z));
      G[o] = bil(H, x, z), Q[o] = d, A[o] = h, R[o] = g, B[o] = b || 2.8, M[o] = mt;
      if (d > -2 && i >= 0 && j >= 0 && i < W && j < W) y0 = Math.min(y0, G[o]), y1 = Math.max(y1, G[o] + h);
    }
    if (y1 < y0) return null;
    y0 = Math.floor((y0 - 1) / p) * p, y1 = Math.ceil((y1 + 1.5) / p) * p;
    const cb = (F, a, b) => {
      a += K, b += K;
      const i = Math.max(0, Math.min(C - 2, Math.floor(a))), j = Math.max(0, Math.min(C - 2, Math.floor(b))), u = Math.max(0, Math.min(1, a - i)), v = Math.max(0, Math.min(1, b - j)), o = j * C + i;
      return (F[o] * (1 - u) + F[o + 1] * u) * (1 - v) + (F[o + C] * (1 - u) + F[o + C + 1] * u) * v;
    };
    // celdas de Voronoi inclinadas: distancia a la unión con la vecina, y la identidad de las dos
    let vA = 0, vB = 0;
    const celda = (x, y, z, t, ey, s) => {
      const a = x / (t * 0.85), b = y / (t * ey), c = z / t, i = Math.floor(a), j = Math.floor(b), k = Math.floor(c);
      let d1 = 1e9, d2 = 1e9, ax = 0, ay = 0, az_ = 0, bx = 0, by = 0, bz = 0;
      for (let q = -1; q < 2; q++) for (let r = -1; r < 2; r++) for (let w = -1; w < 2; w++) {
        const h = hs(i + q, j + r, k + w + s * 1009), px = i + q + 0.5 + ((h & 1023) / 1023 - 0.5) * 0.86, py = j + r + 0.5 + ((h >>> 10 & 1023) / 1023 - 0.5) * 0.86, pz = k + w + 0.5 + ((h >>> 20 & 1023) / 1023 - 0.5) * 0.86, e = (px - a) ** 2 + (py - b) ** 2 + (pz - c) ** 2;
        if (e < d1) d2 = d1, bx = ax, by = ay, bz = az_, vB = vA, d1 = e, ax = px, ay = py, az_ = pz, vA = h;
        else if (e < d2) d2 = e, bx = px, by = py, bz = pz, vB = h;
      }
      return (d2 - d1) / (2 * Math.sqrt((ax - bx) ** 2 + (ay - by) ** 2 + (az_ - bz) ** 2) + 1e-6) * t;
    };
    const campo = (x, y, z) => {
      const a = (x - x0) / p + 1, b = (z - z0) / p + 1, d = cb(Q, a, b);
      if (d < -2.4) return 2;
      const h = y - cb(G, a, b), H1 = cb(A, a, b), gr = cb(R, a, b), t = B[Math.max(0, Math.min(C - 1, Math.round(b) + K)) * C + Math.max(0, Math.min(C - 1, Math.round(a) + K))], e = t / 3.2;
      const cu = -d + 0.35 + 0.09 * Math.max(0, h) + (0.55 * no(x / 4.2, y / 9, z / 4.2 + 9) + 0.2 * no(x / 1.7, y / 3, z / 1.7)) * Math.min(1, e + 0.3);
      const te = h - H1 * (0.86 + 0.2 * no(x / 5.5, 3.3, z / 5.5) + 0.07 * no(x / 2.1, 8.3, z / 2.1));
      const S0 = smax(cu, te, 0.9 * Math.min(1, e));
      if (S0 > 1 || S0 < -1.1) return S0;
      const wx = x + 0.32 * e * no(x / 2.6, y / 2.6, z / 2.6), wy = y + 0.32 * e * no(x / 2.6 + 9, y / 2.6, z / 2.6 + 4), wz = z + 0.32 * e * no(x / 2.6, y / 2.6 + 7, z / 2.6 + 15), ux = wx + 0.42 * wy, uy = wy - 0.22 * wx + 0.1 * wz, uz = wz - 0.16 * wy;
      let k = celda(ux, uy, uz, t, 1.3, 1), u = az(hs(vA, 3, 1)) * 2 - 1, j = Math.abs((vA ^ vB) % 9973) / 9973, S = S0 + (u * u * u * 0.5 + u * 0.12) * e * (0.35 + gr);
      const ab = (j < 0.4 ? 0.1 + 0.3 * j : 0.22 + 1.25 * Math.pow(j - 0.4, 1.2)) * e * (0.25 + 1.25 * gr), ra = 0.75 * ab, q = Math.max(0, ra - k);
      S += (ra - Math.sqrt(Math.max(0, ra * ra - q * q))) * 0.8 + 0.85 * ab * Math.exp(-((k / (0.07 + 0.08 * ab)) ** 2));
      // fracturas chicas, solo en algunas partes
      const f = ss(-0.15, 0.6, no(x / 2.4 + 20, y / 2.4, z / 2.4)) * (0.3 + gr);
      if (f > 0.02) {
        k = celda(ux + 3.3, uy + 1.7, uz + 5.1, t * 0.4, 1.5, 2);
        S += f * e * ((az(hs(vA, 7, 2)) - 0.5) * 0.2 + 0.13 * Math.exp(-((k / 0.09) ** 2)));
      }
      S = smin(S, S0 + 0.55, 0.25);
      return S + 0.09 * Math.abs(no(x / 1.5, y / 1.5, z / 1.5 + 40)) + 0.05 * no(x / 0.8, y / 0.8, z / 0.8) + 0.025 * no(x / 0.33, y / 0.33, z / 0.33);
    };
    // muestras y superficie (surface nets)
    const NY = Math.round((y1 - y0) / p) + 1, S = new Float32Array(W * W * NY).fill(2), at = (i, k, j) => (j * W + i) * NY + k;
    for (let j = 0; j < W; j++) for (let i = 0; i < W; i++) {
      const o = j * W + i, c = co(i, j);
      if (Q[c] < -2) continue;
      const kb = Math.max(0, Math.floor((G[c] - 1 - y0) / p));
      for (let k = 0; k < NY; k++) S[o * NY + k] = k < kb ? S[o * NY + kb] : campo(x0 + (i - 1) * p, y0 + k * p, z0 + (j - 1) * p);
      for (let k = 0; k < kb; k++) S[o * NY + k] = S[o * NY + kb];
    }
    const id = new Int32Array(W * W * NY).fill(-1), P = [];
    for (let j = 0; j < W - 1; j++) for (let i = 0; i < W - 1; i++) for (let k = 0; k < NY - 1; k++) {
      let c = 0, x = 0, y = 0, z = 0, m = 0;
      const v = [S[at(i, k, j)], S[at(i + 1, k, j)], S[at(i, k + 1, j)], S[at(i + 1, k + 1, j)], S[at(i, k, j + 1)], S[at(i + 1, k, j + 1)], S[at(i, k + 1, j + 1)], S[at(i + 1, k + 1, j + 1)]];
      for (let q = 0; q < 8; q++) v[q] < 0 && (m |= 1 << q);
      if (!m || m === 255) continue;
      for (let q = 0; q < 8; q++) for (const b of [1, 2, 4]) if (!(q & b) && (m >> q & 1) !== (m >> (q | b) & 1)) {
        const t = v[q] / (v[q] - v[q | b]);
        x += (q & 1) + (b === 1 ? t : 0), y += (q >> 1 & 1) + (b === 2 ? t : 0), z += (q >> 2 & 1) + (b === 4 ? t : 0), c++;
      }
      id[at(i, k, j)] = P.length / 3;
      P.push(x0 + (i - 1 + x / c) * p, y0 + (k + y / c) * p, z0 + (j - 1 + z / c) * p);
    }
    const nv = P.length / 3;
    if (!nv) return null;
    const sue = (x, z) => cb(G, (x - x0) / p + 1, (z - z0) / p + 1), Nn = new Float32Array(nv * 3), Sm = new Float32Array(nv), e = p > 0.4 ? 0.3 : 0.09;
    const hh = new Float32Array(nv);
    for (let i = 0; i < nv; i++) {
      let x = P[i * 3], y = P[i * 3 + 1], z = P[i * 3 + 2];
      let c = campo(x, y, z), a = campo(x + e, y, z) - c, b = campo(x, y + e, z) - c, d = campo(x, y, z + e) - c, l = Math.hypot(a, b, d) || 1;
      // el vértice se arrima a la superficie exacta
      const m = Math.max(-0.4 * p, Math.min(0.4 * p, -c * e / l * 0.8));
      x += a / l * m, y += b / l * m, z += d / l * m;
      P[i * 3] = x, P[i * 3 + 1] = y, P[i * 3 + 2] = z;
      Nn[i * 3] = a / l, Nn[i * 3 + 1] = b / l, Nn[i * 3 + 2] = d / l;
      hh[i] = y - sue(x, z);
      if (p > 0.4) {
        Sm[i] = 0.85;
        continue;
      }
      // sombra propia: cuánto lugar libre hay hacia afuera
      let o = 0;
      for (const [q, w] of [[0.22, 0.4], [0.6, 0.35], [1.5, 0.25]]) {
        const X = x + a / l * q, Y = y + (b / l + 0.25) * q, Z = z + d / l * q;
        o += w * Math.max(0, Math.min(1, Math.min(campo(X, Y, Z), Math.max(0, Y - sue(X, Z)) + 0.1) / (q * 0.85)));
      }
      Sm[i] = Math.max(0.2, Math.min(1, (0.24 + 0.76 * o) * (0.93 + 0.13 * no(x / 3.1, y / 2, z / 3.1))));
    }
    // caras: cada arista de la grilla que cruza la superficie, del cuadro que la contiene
    const Fq = [], par = new Int32Array(nv).map((q, i) => i), raiz = (i) => {
      while (par[i] !== i) i = par[i] = par[par[i]];
      return i;
    };
    const cara = (a, b, c, d, al) => {
      if (a < 0 || b < 0 || c < 0 || d < 0) return;
      if (Math.max(hh[a], hh[b], hh[c], hh[d]) < -0.45) return;
      Fq.push(al ? [a, b, c, d] : [a, d, c, b]);
      const r = raiz(a);
      par[raiz(b)] = r, par[raiz(c)] = r, par[raiz(d)] = r;
    };
    for (let j = 1; j <= N; j++) for (let i = 1; i <= N; i++) for (let k = 1; k < NY - 1; k++) {
      const s = S[at(i, k, j)] < 0;
      if (s !== S[at(i + 1, k, j)] < 0) cara(id[at(i, k - 1, j - 1)], id[at(i, k, j - 1)], id[at(i, k, j)], id[at(i, k - 1, j)], s);
      if (s !== S[at(i, k + 1, j)] < 0) cara(id[at(i - 1, k, j - 1)], id[at(i - 1, k, j)], id[at(i, k, j)], id[at(i, k, j - 1)], s);
      if (s !== S[at(i, k, j + 1)] < 0) cara(id[at(i - 1, k - 1, j)], id[at(i, k - 1, j)], id[at(i, k, j)], id[at(i - 1, k, j)], s);
    }
    // fuera las migajas que no apoyan en el suelo ni siguen en el cuadro vecino
    const nu = new Int32Array(nv), ok = new Uint8Array(nv);
    for (let i = 0; i < nv; i++) {
      const r = raiz(i), x = P[i * 3] - x0, z = P[i * 3 + 2] - z0;
      nu[r]++;
      if (hh[i] < 0.1 || x < p || z < p || x > L - p || z > L - p) ok[r] = 1;
    }
    // textura por caja: cada cara usa el plano que mejor la mira
    const cx = x0 + L / 2, cz = z0 + L / 2, cy = T.cy, ma = /* @__PURE__ */ new Map(), pos = [], nor = [], uv = [], som = [], idx = [];
    const ver = (v, e) => {
      let q = ma.get(v * 3 + e);
      if (q != null) return q;
      const x = P[v * 3], y = P[v * 3 + 1], z = P[v * 3 + 2];
      ma.set(v * 3 + e, q = som.length);
      pos.push(x - cx, y - cy, z - cz), nor.push(Nn[v * 3], Nn[v * 3 + 1], Nn[v * 3 + 2]), som.push(Sm[v]);
      uv.push((e === 0 ? z : x) / 6, (e === 1 ? z : y) / 6);
      return q;
    };
    for (const [a, b, c, d] of Fq) {
      const r = raiz(a);
      if (!ok[r] || nu[r] < 12) continue;
      const q = [0, 1, 2].map((e) => {
        const u = (e + 1) % 3, w = (e + 2) % 3;
        return Math.abs((P[c * 3 + u] - P[a * 3 + u]) * (P[d * 3 + w] - P[b * 3 + w]) - (P[c * 3 + w] - P[a * 3 + w]) * (P[d * 3 + u] - P[b * 3 + u]));
      }), e = q[1] > q[0] && q[1] > q[2] ? 1 : q[0] > q[2] ? 0 : 2, [A1, B1, C1, D1] = [a, b, c, d].map((v) => ver(v, e));
      // por la diagonal más corta
      const l = (a2, b2) => (P[a2 * 3] - P[b2 * 3]) ** 2 + (P[a2 * 3 + 1] - P[b2 * 3 + 1]) ** 2 + (P[a2 * 3 + 2] - P[b2 * 3 + 2]) ** 2;
      l(a, c) < l(b, d) ? idx.push(A1, B1, C1, A1, C1, D1) : idx.push(A1, B1, D1, B1, C1, D1);
    }
    if (!idx.length) return null;
    // matas en las repisas y cajas de choque
    const ma2 = [], caj = [];
    if (p < 0.4) {
      for (let i = 0; i < nv && ma2.length < 60; i++) {
        const x = P[i * 3], z = P[i * 3 + 2], q = co(Math.round((x - x0) / p + 1), Math.round((z - z0) / p + 1));
        if (!M[q] || Nn[i * 3 + 1] < 0.8 || hh[i] < 0.5 || x < x0 || z < z0 || x >= x0 + L || z >= z0 + L || !ok[raiz(i)]) continue;
        const h = hs(Math.round(x * 50), Math.round(z * 50), 11);
        if (az(h) < 0.012 + 0.09 * ss(0.1, 0.6, no(x / 3, 1.5, z / 3)) * (1.2 - Sm[i])) ma2.push([x - cx, P[i * 3 + 1] - 0.06 - cy, z - cz, az(hs(h, 1, 1)) * 6.283, 0.55 + 0.6 * az(hs(h, 2, 1)), az(hs(h, 3, 1))]);
      }
      const E = 1.5, m = Math.round(L / E), q = Math.round(E / p), to = new Float32Array(m * m);
      for (let b = 0; b < m; b++) for (let a = 0; a < m; a++) {
        let s = 0, c = 0;
        for (let j = 0; j < q; j++) for (let i = 0; i < q; i++) {
          const o = (b * q + j + 1) * W + a * q + i + 1;
          let t = 0;
          for (let k = NY - 1; k > 0; k--) if (S[o * NY + k] < 0) {
            t = y0 + k * p - G[co(a * q + i + 1, b * q + j + 1)];
            break;
          }
          t > 0.4 && (s += t, c++);
        }
        if (c > q * q * 0.4) to[b * m + a] = s / c;
      }
      for (let b = 0; b < m; b++) for (let a = 0; a < m; a++) {
        const t = to[b * m + a];
        if (!t) continue;
        let c = a + 1;
        while (c < m && to[b * m + c] && Math.abs(to[b * m + c] - t) < 1.5) c++;
        const X = (a + c) / 2 * E - L / 2, Z = (b + 0.5) * E - L / 2;
        caj.push([X, Z, (c - a) * E / 2, E / 2, t]);
        a = c - 1;
      }
    }
    return { pos: new Float32Array(pos), nor: new Float32Array(nor), uv: new Float32Array(uv), som: new Float32Array(som), idx: new Uint32Array(idx), matas: ma2, cajas: caj };
  }
  // ---- hilo aparte (si el navegador no lo permite, se calcula en el mismo)
  function prHilo() {
    if (ed3.prW !== void 0) return ed3.prW;
    try {
      const w = new Worker(URL.createObjectURL(new Blob(["const prGen=" + prGen.toString() + ";onmessage=(e)=>{let r=null,m='';try{r=prGen(e.data)}catch(x){m=String(x)}postMessage([e.data.n0,r,m],r?[r.pos.buffer,r.nor.buffer,r.uv.buffer,r.som.buffer,r.idx.buffer]:[])}"], { type: "text/javascript" })));
      ed3.prQ = /* @__PURE__ */ new Map();
      w.onmessage = (e) => {
        const f = ed3.prQ.get(e.data[0]);
        ed3.prQ.delete(e.data[0]);
        e.data[2] && console.error("paredón: " + e.data[2]);
        f && f[0](e.data[1]);
      };
      w.onerror = () => {
        ed3.prW = null;
        for (const [, f] of ed3.prQ) f[0](prGen(f[1]));
        ed3.prQ.clear();
      };
      return ed3.prW = w;
    } catch {
      return ed3.prW = null;
    }
  }
  var prPedir = (T) => {
    const w = prHilo();
    if (!w) return expYield().then(() => prGen(T));
    return new Promise((ok) => {
      T.n0 = ed3.prN = (ed3.prN || 0) + 1;
      ed3.prQ.set(T.n0, [ok, T]);
      w.postMessage(T);
    });
  };
  /** Datos de un cuadro: suelo, distancia permitida a los caminos y trazos que lo tocan. */
  function prDatos(i, j, p) {
    const x0 = i * PR_L, z0 = j * PR_L, m = 3, tr = [];
    for (const T of ed3.pr) if (prToca(T, i, j)) tr.push({ ...T, b: PR_BLO[T.b] || 2.8 });
    if (!tr.some((T) => !T.x)) return null;
    const gp = 0.5, n = (PR_L + 2 * m) / gp + 1, H = new Float32Array(n * n), D = new Float32Array(n * n), r = ed3.world.road, b = ed3.world.bounds;
    for (let q = 0; q < n; q++) for (let k = 0; k < n; k++) {
      const x = x0 - m + k * gp, z = z0 - m + q * gp, c = cxEn(x, z);
      H[q * n + k] = ed3H(Math.max(b.xMin, Math.min(b.xMax, x)), Math.max(b.zMin, Math.min(b.zMax, z)));
      D[q * n + k] = Math.min(r ? ed3Road(x, z) - r.halfWidth - 0.9 : 99, c ? c.d - 4.4 : 99, x - b.xMin - 1, b.xMax - 1 - x, z - b.zMin - 1, b.zMax - 1 - z);
    }
    return { x0, z0, L: PR_L, p, n, gp, gm: m, H, D, tr, cy: ed3H(x0 + PR_L / 2, z0 + PR_L / 2) };
  }
  function prToca(T, i, j) {
    const m = T.r + 5, x0 = i * PR_L - m, x1 = (i + 1) * PR_L + m, z0 = j * PR_L - m, z1 = (j + 1) * PR_L + m, P = T.p;
    for (let k = 0; k < P.length; k++) {
      const a = P[k], b = P[k + 1] || a;
      if (Math.max(a[0], b[0]) > x0 && Math.min(a[0], b[0]) < x1 && Math.max(a[1], b[1]) > z0 && Math.min(a[1], b[1]) < z1) return true;
    }
    return false;
  }
  var prCuadros = (L) => {
    const s = /* @__PURE__ */ new Set();
    for (const T of L) for (let k = 0; k < T.p.length; k++) {
      const a = T.p[k], b = T.p[k + 1] || a, m = T.r + 2;
      for (let j = Math.floor((Math.min(a[1], b[1]) - m) / PR_L); j <= Math.floor((Math.max(a[1], b[1]) + m) / PR_L); j++) for (let i = Math.floor((Math.min(a[0], b[0]) - m) / PR_L); i <= Math.floor((Math.max(a[0], b[0]) + m) / PR_L); i++) s.add(i + "," + j);
    }
    return s;
  };
  // ---- de los datos a un objeto como los de la biblioteca (pero que no se guarda ahí)
  var PR_MATAS = ["v_serrano_mata", "v_pasto_seco", "v_arbusto"];
  function prMats() {
    if (ed3.prM) return ed3.prM;
    const bin = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0)), M = [{ color: [1, 1, 1], op: 1, tex: new Blob([bin(SU_FOTO.granito)], { type: "image/webp" }), alfa: false, hoja: false, tk: "granito" }], G2 = [];
    PR_MATAS.forEach((id) => {
      const o = ed3.lib.get(id);
      if (!o || !o.mats[0].tex) return;
      G2.push({ mat: M.length, q: o.partes[0], alto: o.dim[1] * o.esc, esc: o.esc });
      M.push({ ...o.mats[0], tk: "granito_" + id });
    });
    return ed3.prM = { M, G2 };
  }
  function prObjeto(i, j, g, cy) {
    const { M, G2 } = prMats(), partes = [{ mat: 0, pos: g.pos, nor: g.nor, uv: g.uv, som: g.som, idx: g.idx }];
    G2.forEach((e, t) => {
      const L = g.matas.filter((m) => (m[5] * G2.length | 0) === t), q = e.q, n = q.pos.length / 3;
      if (!L.length) return;
      const P = { mat: e.mat, pos: new Float32Array(L.length * n * 3), nor: new Float32Array(L.length * n * 3), uv: new Float32Array(L.length * n * 2), som: new Float32Array(L.length * n), idx: new Uint32Array(L.length * q.idx.length) };
      L.forEach((m, k) => {
        const c = Math.cos(m[3]), s = Math.sin(m[3]), f = 0.75 * m[4] / Math.max(0.3, e.alto) * e.esc;
        for (let v = 0; v < n; v++) {
          const o = (k * n + v) * 3, x = q.pos[v * 3], z = q.pos[v * 3 + 2], a = q.nor[v * 3], b = q.nor[v * 3 + 2];
          P.pos[o] = m[0] + (x * c + z * s) * f, P.pos[o + 1] = m[1] + q.pos[v * 3 + 1] * f, P.pos[o + 2] = m[2] + (z * c - x * s) * f;
          P.nor[o] = a * c + b * s, P.nor[o + 1] = q.nor[v * 3 + 1], P.nor[o + 2] = b * c - a * s;
          P.som[k * n + v] = q.som ? q.som[v] : 1;
        }
        P.uv.set(q.uv, k * n * 2);
        for (let v = 0; v < q.idx.length; v++) P.idx[k * q.idx.length + v] = q.idx[v] + k * n;
      });
      partes.push(P);
    });
    let y1 = 0.1, tris = 0;
    for (const P of partes) {
      tris += P.idx.length / 3;
      for (let k = 1; k < P.pos.length; k += 3) y1 = Math.max(y1, P.pos[k]);
    }
    const us = [...new Set(partes.map((P) => P.mat))];
    return { id: "pr_" + i + "_" + j, nombre: "Paredón pintado " + i + " " + j, cat: "paredones", col: "edificio", radio: 0.3, esc: 1, cap: 0, fijo: true, x: (i + 0.5) * PR_L, y: cy, z: (j + 0.5) * PR_L, dim: [PR_L, y1, PR_L], tris, cajas: g.cajas, somb: g.cajas.map(([x, z, a, b, t]) => ["caja", x, -z, a * 2, b * 2, 0, t, 0.95]), partes: partes.map((P) => ({ ...P, mat: us.indexOf(P.mat) })), mats: us.map((k) => M[k]) };
  }
  // ---- lo que se ve
  function prQuita(c) {
    const e = ed3.prG && ed3.prG.get(c);
    if (!e) return;
    for (const m of e.m || []) m.removeFromParent(), m.geometry.dispose(), m.material.dispose();
    ed3.prG.delete(c);
  }
  function prMuestra(c, o, clave, w) {
    const sc = game && game.world === w && game.scene && game.scene.scene;
    prQuita(c);
    const e = { o, clave, m: [] };
    ed3.prG.set(c, e);
    if (!sc || !o) return;
    if (!ed3.prV || ed3.prV.parent !== sc) ed3.prV && ed3.prV.removeFromParent(), ed3.prV = new Group(), ed3.prV.name = "paredones", sc.add(ed3.prV);
    for (const g of ed3Geos(o)) {
      const m = new Mesh(g.geo, g.mat);
      m.position.set(o.x, o.y, o.z);
      m.castShadow = true;
      m.receiveShadow = !g.mat.userData.hoja;
      ed3.prV.add(m);
      e.m.push(m);
    }
  }
  /** Pone al día la roca: rehace solo los cuadros que cambiaron. borrador = vista rápida mientras se pinta. */
  async function prVer(borrador) {
    const w = ed3.world;
    ed3.prG = ed3.prG || /* @__PURE__ */ new Map();
    if (ed3.prMu !== w) {
      for (const c of [...ed3.prG.keys()]) prQuita(c);
      ed3.prMu = w, ed3.prK = null;
    }
    if (!w) return;
    const K = JSON.stringify(ed3.pr) + (w.__jz || "") + (w.__jr || "") + (w.__cxS || []).length + !!borrador;
    if (K === ed3.prK) return ed3.prP;
    ed3.prK = K;
    const v = ed3.prT = (ed3.prT || 0) + 1, vale = () => ed3.prT === v && ed3.world === w;
    return ed3.prP = (async () => {
      const C = prCuadros(ed3.pr.filter((T) => !T.x)), p = borrador ? 0.75 : PR_PASO;
      for (const c of [...ed3.prG.keys()]) C.has(c) || prQuita(c);
      const L = [];
      for (const c of C) {
        const [i, j] = c.split(",").map(Number), T = prDatos(i, j, p);
        if (!T) {
          prQuita(c);
          continue;
        }
        let h = 0;
        for (const A of [T.H, T.D]) for (let q = 0; q < A.length; q++) h = Math.imul(h ^ Math.round(A[q] * 100), 16777619);
        const cl = h + JSON.stringify(T.tr), e = ed3.prG.get(c);
        // lo que ya está fino y no cambió, queda
        if (e && e.clave.slice(1) === cl && (e.clave[0] === "f" || borrador)) continue;
        L.push([c, i, j, T, (borrador ? "b" : "f") + cl]);
        L.length % 4 || await expYield();
        if (!vale()) return;
      }
      let n = 0;
      for (const [c, i, j, T, cl] of L) {
        if (!borrador && L.length > 3) prAviso("Armando la roca: " + n + " de " + L.length);
        const cy = T.cy, g = await prPedir(T);
        if (!vale()) return;
        prMuestra(c, g && prObjeto(i, j, g, cy), cl, w);
        n++;
      }
      if (borrador) return;
      prAviso("");
      ed3Obst();
      ed3Count();
    })();
  }
  function prAviso(t) {
    const e = document.getElementById("ed3pr");
    if (e) e.textContent = t;
  }
  var prObjetos = () => [...(ed3.prG || /* @__PURE__ */ new Map()).values()].map((e) => e.o).filter(Boolean);
  // ---- la brocha
  function prIni(h) {
    const u = ed3.pa, P = [[+h.x.toFixed(2), +h.z.toFixed(2)]], q = u.o === "quita";
    if (q && !ed3.pr.length) return ed3Msg("Todavía no hay paredones pintados.");
    ed3.pr.push(ed3.prA = q ? { x: 1, r: u.radio, p: P } : { r: u.radio, h: u.h, b: u.b, g: u.g, f: u.f, m: u.m ? 1 : 0, p: P });
    prBorrador();
  }
  function prMover(h) {
    const T = ed3.prA, a = T && T.p[T.p.length - 1];
    if (!T || Math.hypot(h.x - a[0], h.z - a[1]) < Math.max(0.5, T.r * 0.15)) return;
    T.p.push([+h.x.toFixed(2), +h.z.toFixed(2)]);
    prBorrador();
  }
  function prBorrador() {
    // de a uno: si todavía está calculando, se vuelve a pedir al terminar
    if (ed3.prB) return ed3.prB = 2;
    ed3.prB = 1;
    prVer(true).finally(() => {
      const o = ed3.prB === 2;
      ed3.prB = 0;
      o && ed3.prA && prBorrador();
    });
  }
  function prFin() {
    const T = ed3.prA;
    if (!T) return;
    ed3.prA = null;
    T.p = prSimple(T.p, 0.12);
    if (T.x) {
      // quitar donde no había nada no deja rastro
      const i = ed3.pr.indexOf(T), hay = ed3.pr.slice(0, i).some((S) => !S.x && prCerca(S, T));
      if (!hay) ed3.pr.splice(i, 1);
      // si lo que quedaba se borró entero, tampoco hacen falta los trazos
      return prLimpia();
    }
    if (ed3.pa.limpia) {
      let a = null;
      for (const q of T.p) if (!a || q === T.p[T.p.length - 1] || Math.hypot(q[0] - a[0], q[1] - a[1]) > T.r * 0.6) {
        a = q;
        for (const t of ["veg", "piedras"]) {
          const c = { x: q[0], z: q[1], r: T.r + 0.3, q: t };
          if (ed3Mask([c]) > 0) ed3.bor.push(c), ed3Auto(c);
        }
      }
    }
  }
  var prCerca = (S, T) => S.p.some((a) => T.p.some((b) => Math.hypot(a[0] - b[0], a[1] - b[1]) < S.r + T.r + 12));
  /** Saca los trazos que quedaron tapados por completo por pasadas de quitar. */
  function prLimpia() {
    const q = ed3.pr;
    ed3.pr = q.filter((S, i) => S.x || !S.p.every((a, k) => {
      const b = S.p[k + 1] || a, n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 1) || 1;
      for (let t = 0; t < n; t++) for (let e = 0; e < 12; e++) {
        const x = a[0] + (b[0] - a[0]) * t / n + S.r * Math.cos(e * 0.5236), z = a[1] + (b[1] - a[1]) * t / n + S.r * Math.sin(e * 0.5236);
        for (const [X, Z] of [[x, z], [a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n]]) if (!q.slice(i + 1).some((T) => T.x && prDist(T, X, Z) < T.r + 0.3)) return false;
      }
      return true;
    }));
    // una pasada de quitar sin nada pintado antes no sirve
    while (ed3.pr.length && ed3.pr[0].x) ed3.pr.shift();
  }
  function prDist(T, x, z) {
    let m = 1e9;
    for (let k = 0; k < T.p.length; k++) {
      const a = T.p[k], c = T.p[k + 1] || a, ux = c[0] - a[0], uz = c[1] - a[1], l = ux * ux + uz * uz, t = l ? Math.max(0, Math.min(1, ((x - a[0]) * ux + (z - a[1]) * uz) / l)) : 0;
      m = Math.min(m, Math.hypot(x - a[0] - ux * t, z - a[1] - uz * t));
    }
    return m;
  }
  /** Menos puntos con la misma forma (Douglas-Peucker). */
  function prSimple(P, e) {
    if (P.length < 3) return P;
    const a = P[0], b = P[P.length - 1];
    let m = 0, k = 0;
    for (let i = 1; i < P.length - 1; i++) {
      const d = prDist({ p: [a, b] }, P[i][0], P[i][1]);
      if (d > m) m = d, k = i;
    }
    return m > e ? [...prSimple(P.slice(0, k + 1), e).slice(0, -1), ...prSimple(P.slice(k), e)] : [a, b];
  }
  /** La brocha roja de Borrar también saca lo pintado. */
  function prBorra(x, z, r) {
    if (!ed3.pr.length || !ed3.pr.some((S) => !S.x && prDist(S, x, z) < S.r + r)) return;
    const u = ed3.pr[ed3.pr.length - 1], q = [+x.toFixed(2), +z.toFixed(2)];
    if (ed3.prE && ed3.prE === u && u.r === r) u.p.push(q);
    else ed3.pr.push(ed3.prE = { x: 1, r, p: [q] });
    prBorrador();
  }
