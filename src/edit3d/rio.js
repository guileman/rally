  // src/edit3d/rio.js
  // Ríos: un trazo de nodos que talla el cauce, pinta el lecho, pone el agua y reparte piedras. Todo sale de ed3.rio, así que se
  // rehace igual al cargar, deshacer o mover un nodo. En RBR el agua es una malla "Water Object": dos texturas que se
  // desplazan, transparencia y brillo del sol; no refleja el paisaje, así que el cielo va dibujado en la textura.
  var RI_DEF = { an: 8, irr: 0.5, pr: 0.8, ori: 5, hun: 0.4, vel: 1, esp: 0.25, op: 0.6, tono: "clara", lecho: "p_lecho", cruce: "abajo", rq: { on: true, refs: null, dens: 5, min: 0.3, max: 1.8, dis: "grupos", s: 1 } };
  var RI_TONO = { clara: ["Clara, de sierra", [52, 78, 70], [150, 172, 178]], verde: ["Verde", [38, 66, 46], [132, 158, 142]], marron: ["Marrón, con barro", [104, 82, 56], [178, 164, 142]], oscura: ["Oscura", [22, 32, 34], [118, 136, 148]], deshielo: ["Celeste, de deshielo", [66, 118, 124], [172, 204, 210]] };
  var RI_LECHO = [["p_lecho", "Canto rodado"], ["p_arena", "Arena"], ["p_grueso", "Ripio grueso"], ["p_barro", "Barro"], ["p_roca", "Roca"], ["", "Sin pintar"]];
  var RI_DIS = [["grupos", "En grupos"], ["orillas", "Más en las orillas"], ["centro", "Más en el medio"], ["pareja", "Pareja"]];
  var RI_M = 8, riTx = /* @__PURE__ */ new Map(), riT = { value: 0 };
  ed3.rio = [];
  var riDe = (R) => ({ ...RI_DEF, ...R, rq: { ...RI_DEF.rq, ...R.rq } });
  var riClave = () => JSON.stringify(ed3.rio.map((R) => [R.i, R.p, R.an, R.irr, R.pr, R.ori, R.hun, R.lecho, R.cruce, R.s]));
  var riSel = () => ed3.rio.find((R) => R.i === ed3.riS) || null;
  /** Curva suave por los nodos, cada 1 m: [x, z, factor de ancho]. */
  function riCurva(p) {
    const O = [], n = p.length;
    if (n < 2) return p.map((q) => [q[0], q[1], q[2] ?? 1]);
    for (let i = 0; i < n - 1; i++) {
      const b = p[i], c = p[i + 1], a = p[i - 1] || [2 * b[0] - c[0], 2 * b[1] - c[1]], d = p[i + 2] || [2 * c[0] - b[0], 2 * c[1] - b[1]], l = Math.hypot(c[0] - b[0], c[1] - b[1]), m = Math.max(2, Math.ceil(l)), T = (q, r) => Math.max(1e-3, Math.sqrt(Math.hypot(r[0] - q[0], r[1] - q[1]))), t1 = T(a, b), t2 = T(b, c), t3 = T(c, d);
      for (let j = i ? 1 : 0; j <= m; j++) {
        const t = j / m, t22 = t * t, t33 = t22 * t, o = [0, 0];
        for (let e = 0; e < 2; e++) {
          // Catmull-Rom centrípeta: no hace rulos cuando los nodos están desparejos
          const m1 = t2 * ((b[e] - a[e]) / t1 - (c[e] - a[e]) / (t1 + t2) + (c[e] - b[e]) / t2), m2 = t2 * ((c[e] - b[e]) / t2 - (d[e] - b[e]) / (t2 + t3) + (d[e] - c[e]) / t3);
          o[e] = (2 * t33 - 3 * t22 + 1) * b[e] + (t33 - 2 * t22 + t) * m1 + (-2 * t33 + 3 * t22) * c[e] + (t33 - t22) * m2;
        }
        const k0 = b[2] ?? 1, k1 = c[2] ?? 1;
        O.push([o[0], o[1], k0 + (k1 - k0) * (3 * t22 - 2 * t33)]);
      }
    }
    // paso parejo de 1 m
    const Q = [O[0]];
    let r = 0;
    for (let i = 1; i < O.length; i++) {
      const a = O[i - 1], b = O[i], l = Math.hypot(b[0] - a[0], b[1] - a[1]);
      let d = 1 - r;
      for (; d <= l; d += 1) {
        const t = d / l;
        Q.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]);
      }
      r = l - (d - 1);
    }
    return Q;
  }
  /** Eje, orillas y nivel del agua de un río, de aguas arriba a aguas abajo. El terreno se lee sin ríos. */
  function riPerfil(R0) {
    const R = riDe(R0), w = ed3.world, b = w.bounds, rd = w.road, H = w.heightNoMicro, sd = (R.s | 0) % 9973, dentro = (x, z) => x > b.xMin + 1 && x < b.xMax - 1 && z > b.zMin + 1 && z < b.zMax - 1;
    let P = riCurva(R.p);
    if (P.length < 4) return null;
    const N = P.length, tan = (A, i) => {
      const a = A[Math.max(0, i - 2)], c = A[Math.min(A.length - 1, i + 2)], l = Math.hypot(c[0] - a[0], c[1] - a[1]) || 1;
      return [(c[0] - a[0]) / l, (c[1] - a[1]) / l];
    };
    // vaivén del eje: más suelto cuanto más irregular
    P = P.map((q, i) => {
      const t = tan(P, i), lo = R.an * 2.6 + 6, o = (rlFbm(i / lo, sd * 0.37, 51) - 0.5) * 2 * R.irr * R.an * 0.55 * rlSS(0, lo, Math.min(i, N - 1 - i));
      return [q[0] - t[1] * o, q[1] + t[0] * o, q[2]];
    }).filter((q) => dentro(q[0], q[1]));
    const n = P.length;
    if (n < 4) return null;
    const S = { R, n, x: new Float32Array(n), z: new Float32Array(n), tx: new Float32Array(n), tz: new Float32Array(n), a: new Float32Array(n), b: new Float32Array(n), y: new Float32Array(n), pe: new Float32Array(n), v: new Uint8Array(n) }, h = new Float32Array(n);
    const m0 = (i) => H(P[i][0], P[i][1]), e = Math.max(2, n >> 3);
    let ini = 0, fin = 0;
    for (let i = 0; i < e; i++) ini += m0(i), fin += m0(n - 1 - i);
    // el agua va siempre de lo alto a lo bajo, se haya dibujado como se haya dibujado
    if (fin > ini + 0.02 * e) P.reverse();
    const borde = (q) => Math.min(q[0] - b.xMin, b.xMax - q[0], q[1] - b.zMin, b.zMax - q[1]) < 12;
    for (let i = 0; i < n; i++) {
      const t = tan(P, i), hw = R.an / 2 * P[i][2], lo = R.an * 1.4 + 3, f = (s) => 1 + R.irr * 0.75 * (rlFbm(i / lo, sd * 0.61 + s, 57) - 0.5) * 2 + R.irr * 0.22 * (rlRuido(i / 2.3, s + sd * 0.13, 59) - 0.5);
      // las puntas se cierran, salvo que el río salga del mapa
      let c = 1;
      if (!borde(P[0])) c *= Math.sqrt(Math.max(0.02, Math.min(1, i / (R.an * 1.1))));
      if (!borde(P[n - 1])) c *= Math.sqrt(Math.max(0.02, Math.min(1, (n - 1 - i) / (R.an * 1.1))));
      S.x[i] = P[i][0], S.z[i] = P[i][1], S.tx[i] = t[0], S.tz[i] = t[1], S.a[i] = Math.max(0.3, hw * c * Math.max(0.35, f(0))), S.b[i] = Math.max(0.3, hw * c * Math.max(0.35, f(40)));
      let y = 1e9;
      for (const q of [-0.8, -0.4, 0, 0.4, 0.8]) {
        const l = q < 0 ? q * S.a[i] : q * S.b[i], x = P[i][0] - t[1] * l, z = P[i][1] + t[0] * l;
        if (dentro(x, z)) y = Math.min(y, H(x, z));
      }
      h[i] = y - R.hun;
      const r = rd && ed3Cerca(P[i][0], P[i][1]), E = rd ? rd.halfWidth + (rd.shoulder || 0) : 0;
      if (r && r.d < E + 5) {
        const k0 = (w.__ry0 || rd.y)[r.k] + ed3Delta(rd.x[r.k], rd.z[r.k]);
        if (R.cruce === "vado") h[i] = Math.min(h[i], k0 - 0.22), S.v[i] = 1;
        else h[i] = Math.min(h[i], k0 - 0.9);
      }
    }
    // nunca sube aguas abajo; después se suavizan los escalones
    for (let i = 1; i < n; i++) h[i] = Math.min(h[i], h[i - 1]);
    const A = new Float64Array(n + 1), V = 9;
    for (let i = 0; i < n; i++) A[i + 1] = A[i] + h[i];
    for (let i = 0; i < n; i++) {
      const v = Math.min(V, i, n - 1 - i), i0 = i - v, i1 = i + v;
      S.y[i] = Math.min((A[i1 + 1] - A[i0]) / (i1 - i0 + 1), h[Math.max(0, i - 2)] + 0.12);
    }
    for (let i = 1; i < n; i++) S.y[i] = Math.min(S.y[i], S.y[i - 1]);
    for (let i = 0; i < n; i++) S.pe[i] = (S.y[Math.max(0, i - 3)] - S.y[Math.min(n - 1, i + 3)]) / Math.max(1, Math.min(n - 1, i + 3) - Math.max(0, i - 3));
    return S;
  }
  /** Punto del río más cercano, ya medido al través: { i, l: lateral, w: ancho de ese lado, d: distancia a la orilla }. */
  function riEn(S, x, z, k) {
    const dx = x - S.x[k], dz = z - S.z[k], al = dx * S.tx[k] + dz * S.tz[k], l = -dx * S.tz[k] + dz * S.tx[k], f = Math.max(0, Math.min(S.n - 1, k + al)), i = Math.min(S.n - 2, Math.floor(f)), u = f - i, W = l < 0 ? S.a : S.b, w = W[i] + (W[i + 1] - W[i]) * u, pu = k + al < 0 ? -(k + al) : Math.max(0, k + al - S.n + 1);
    return { l, w, d: (pu > 0 ? Math.hypot(l, pu) : Math.abs(l)) - w, y: S.y[i] + (S.y[i + 1] - S.y[i]) * u, pu };
  }
  /** Lo esculpido que toca la zona de los ríos: si cambia, el cauce quedó viejo. */
  function riRel() {
    const c = ed3.world.__riC0;
    return c ? JSON.stringify(ed3.tz.filter((T) => T.f !== "ondas" && (T.f === "foto" || T.p.some((p) => p[0] > c[0] - T.r && p[0] < c[1] + T.r && p[1] > c[2] - T.r && p[1] < c[3] + T.r)))) : "";
  }
  /** Anota si hay que actualizar los ríos y lo devuelve. */
  var riMira = () => ed3.world.__riSucio = !!ed3.world.__riC0 && riRel() !== ed3.world.__riRel;
  /** Rehace cauce, lecho y agua sobre el relieve de ahora. */
  function riAlDia() {
    const w = ed3.world;
    if (!w || !w.__riSucio) return false;
    w.__jr = "";
    rlTodo();
    return true;
  }
  function riActualizar() {
    ed3Msg("Actualizando el río…");
    // un respiro para que se vea el mensaje
    setTimeout(() => {
      if (!ed3.world || !riAlDia()) return;
      ed3Sync(), ed3Ground(), riVista(), riNodos(), ed3Ui();
      ed3Msg("Río actualizado.");
    }, 60);
  }
  /** Talla el cauce en una grilla aparte (w.__rio) y prepara lo que oculta la vegetación. Devuelve la caja que tocó. */
  function riTallar() {
    const w = ed3.world, b = w.bounds, rd = w.road, E = rd ? rd.halfWidth + (rd.shoulder || 0) : 0, viejo = w.__riC0;
    w.__rio = null, w.__riM = [], w.__riC = [], w.__riC0 = null, w.__riRel = "";
    if (!ed3.rio.length) return viejo;
    w.__esc.f = ed3DeltaO;
    const G = /* @__PURE__ */ new Map(), H = w.heightNoMicro, caja = [1e9, -1e9, 1e9, -1e9], i9 = (b.xMax - b.xMin) / RL_D - 1, j9 = (b.zMax - b.zMin) / RL_D - 1;
    for (const R0 of ed3.rio) {
      const S = riPerfil(R0);
      if (!S) continue;
      const R = S.R, C = /* @__PURE__ */ new Map(), sd = (R.s | 0) % 997;
      S.i = R0.i;
      // muestra más cercana de cada celda
      let k5 = 0;
      for (let k = 0; k < S.n; k++) {
        const hw = Math.max(S.a[k], S.b[k]);
        if (k % 4 === 0) {
          k5 = 0;
          for (const s of [-1, 1]) for (const q of [R.ori * 0.6, R.ori, 14]) {
            const x = S.x[k] - S.tz[k] * s * (hw + q), z = S.z[k] + S.tx[k] * s * (hw + q);
            if (x > b.xMin && x < b.xMax && z > b.zMin && z < b.zMax) k5 = Math.max(k5, Math.abs(H(x, z) - S.y[k]));
          }
        }
        const Rk = hw + Math.min(34, Math.max(R.ori, k5 * 1.3, S.v[k] ? 16 : 0)) + 1.5, r2 = Rk * Rk, x = S.x[k], z = S.z[k], i0 = Math.max(1, Math.ceil((x - Rk - b.xMin) / RL_D)), i1 = Math.min(i9, Math.floor((x + Rk - b.xMin) / RL_D)), j0 = Math.max(1, Math.ceil((z - Rk - b.zMin) / RL_D)), j1 = Math.min(j9, Math.floor((z + Rk - b.zMin) / RL_D));
        caja[0] = Math.min(caja[0], x - Rk), caja[1] = Math.max(caja[1], x + Rk), caja[2] = Math.min(caja[2], z - Rk), caja[3] = Math.max(caja[3], z + Rk);
        for (let j = j0; j <= j1; j++) {
          const dz = b.zMin + j * RL_D - z, q = (j & 31) * RL_N;
          let cc = null, ck = -1;
          for (let i = i0; i <= i1; i++) {
            const dx = b.xMin + i * RL_D - x, d2 = dx * dx + dz * dz;
            if (d2 > r2) continue;
            const kk = (i >> 5) * 65536 + (j >> 5);
            if (kk !== ck) {
              ck = kk, cc = C.get(kk);
              cc || C.set(kk, cc = { d: new Float32Array(RL_N * RL_N).fill(1e9), k: new Int32Array(RL_N * RL_N) });
            }
            const o = q + (i & 31);
            if (d2 < cc.d[o]) cc.d[o] = d2, cc.k[o] = k;
          }
        }
        if (k % Math.max(2, Math.round(hw * 0.7)) === 0) w.__riC.push({ x, z, r: hw + 0.8, q: "veg" }, { x, z, r: hw + 0.4, q: "piedras" });
      }
      for (const [kk, c] of C) {
        const ci = Math.floor(kk / 65536) * 32, cj = kk % 65536 * 32;
        for (let o = 0; o < c.d.length; o++) {
          if (c.d[o] > 1e8) continue;
          const i = ci + (o & 31), j = cj + (o >> 5), x = b.xMin + i * RL_D, z = b.zMin + j * RL_D, k = c.k[o], e = riEn(S, x, z, k), h = H(x, z), rc = rd ? ed3Cerca(x, z) : null;
          let y, m = 1;
          const vado = S.v[k] && rc && rc.d < E + 7 ? 1 - rlSS(E + 1, E + 6, rc.d) : 0;
          if (rc && R.cruce !== "vado") m = rlSS(E + 0.4, E + 3.4, rc.d);
          if (m <= 0) continue;
          if (e.d < 0) {
            // fondo: cubeta con pozones y bancos; en el vado, playo y parejo
            const t = Math.abs(e.l) / e.w, f = Math.pow(Math.max(0, 1 - t * t), 0.7), poz = 1 + R.irr * 0.9 * (rlFbm(x / 5.5, z / 5.5, 61 + sd) - 0.5) * 2, pr = R.pr * Math.max(0.3, poz) * f + R.irr * 0.12 * (rlRuido(x * 1.1, z * 1.1, 67) - 0.5) * f;
            y = e.y - (pr * (1 - vado) + 0.17 * Math.min(1, f * 2.2) * vado);
          } else {
            const al = Math.abs(h - e.y), B = Math.min(34, Math.max(R.ori * (0.65 + 0.7 * rlFbm(x / 9, z / 9, 71 + sd)), al * 1.15, vado * Math.max(14, al * 9))), t = e.d / B;
            if (t >= 1) continue;
            y = e.y + 0.05 * Math.min(1, e.d / 0.5) + (h - e.y - 0.05) * (vado > 0.5 ? rlSS(0, 1, t) : Math.pow(rlSS(0, 1, t), 1 - 0.35 * R.irr * rlRuido(x / 6, z / 6, 73)));
            // barranca irregular: la tierra se desgaja
            y += R.irr * Math.min(0.5, al * 0.22) * (rlFbm(x / 2.6, z / 2.6, 79) - 0.5) * 4 * t * (1 - t) * (1 - vado);
          }
          const v = (y - h) * m, a = rlCelda(G, i, j);
          // donde se juntan dos ríos queda el más hondo
          if (Math.abs(v) > 1e-3 && (a === 0 || v < a)) rlSuma(G, i, j, v - a);
        }
      }
      S.C = C;
      w.__riM.push(S);
    }
    if (caja[0] > caja[1]) return viejo;
    w.__rio = G, w.__riC0 = caja, w.__riRel = riRel();
    return viejo ? [Math.min(caja[0], viejo[0]), Math.max(caja[1], viejo[1]), Math.min(caja[2], viejo[2]), Math.max(caja[3], viejo[3])] : caja;
  }
  /** Lecho y playas: van antes que lo pintado a mano. */
  function riPintar() {
    const w = ed3.world, rd = w.road, E = rd ? rd.halfWidth + 0.6 : 0;
    for (const S of w.__riM || []) {
      const q = S.R.lecho, id = q ? ptId(q) : 0, M = ptMapa();
      if (!id) continue;
      for (let k = 0; k < S.n; k++) {
        const Rk = Math.max(S.a[k], S.b[k]) + 3, i0 = Math.max(0, Math.floor((S.x[k] - Rk - M.x0) / M.c)), i1 = Math.min(M.nx - 1, Math.ceil((S.x[k] + Rk - M.x0) / M.c)), j0 = Math.max(0, Math.floor((S.z[k] - Rk - M.z0) / M.c)), j1 = Math.min(M.nz - 1, Math.ceil((S.z[k] + Rk - M.z0) / M.c));
        for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
          const x = M.x0 + (i + 0.5) * M.c, z = M.z0 + (j + 0.5) * M.c, dx = x - S.x[k], dz = z - S.z[k];
          // cada muestra se ocupa solo de su metro
          if (Math.abs(dx * S.tx[k] + dz * S.tz[k]) > 0.5 * M.c + 0.6 || dx * dx + dz * dz > Rk * Rk) continue;
          const e = riEn(S, x, z, k);
          let v = 1 - rlSS(0.2, 1.5 + S.R.irr * 1.8 * rlFbm(x / 5, z / 5, 83), e.d + (rlFbm(x * 0.9, z * 0.9, 87) - 0.5) * 0.9);
          if (v > 0 && rd) {
            const c = ed3Cerca(x, z);
            if (c) v *= rlSS(E, E + 1.2, c.d);
          }
          v = Math.round(v * 255);
          const o = (j * M.nx + i) * 4;
          v > 0 && ptPon(M.a, o, id, v);
        }
      }
    }
  }
  /** Ruido que empalma, con valores 0..1 y estirado a lo largo de la corriente. */
  function riCampo(G, n, s, ex, oct = 4) {
    const F = suParejo(suRuido(G, n, s, oct));
    if (ex === 1) return F;
    const O = new Float32Array(G * G);
    for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) O[y * G + x] = F[y * G + x * ex % G];
    return O;
  }
  /** Texturas del agua: a = superficie con el cielo dibujado, b = ondas claras y espuma, c = brillo del sol, e = estela de las piedras. */
  async function riAgua(R) {
    const k = [R.tono, (+R.op).toFixed(2), (+R.esp).toFixed(2)].join();
    if (!riTx.has(k)) riTx.set(k, (async () => {
      const S = 1024, T = RI_TONO[R.tono] || RI_TONO.clara, h1 = riCampo(S, 7, 401, 2, 5), h2 = riCampo(S, 16, 409, 2, 4), h3 = riCampo(S, 11, 419, 3, 5), g = riCampo(S, 3, 431, 1, 4), f1 = riCampo(S, 10, 443, 4, 5), f2 = riCampo(S, 40, 449, 1, 3), N = S * S, ss = rlSS;
      await expYield();
      const A = new Uint8ClampedArray(N * 4), B = new Uint8ClampedArray(N * 4), C = new Uint8ClampedArray(N * 4), E = new Uint8ClampedArray(N * 4), alt = (x, y) => {
        const p = (y & 1023) * S + (x & 1023);
        return h1[p] * 0.6 + h2[p] * 0.4;
      };
      for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
        const p = y * S + x, q = p * 4, h = alt(x, y), sx = (alt(x + 3, y) - alt(x - 3, y)) * 4, sy = (alt(x, y + 3) - alt(x, y - 3)) * 6;
        // las caras que miran para arriba y lejos muestran cielo; los valles, el fondo
        const c = ss(-0.55, 0.75, sy + sx * 0.5 + (h - 0.5) * 0.9 + (g[p] - 0.5) * 0.35), cr = Math.pow(1 - Math.min(1, Math.abs(h3[p] - 0.5) * 7), 3) * ss(0.35, 0.8, h);
        for (let e = 0; e < 3; e++) A[q + e] = T[1][e] + (T[2][e] - T[1][e]) * c * 0.62 + 34 * cr;
        A[q + 3] = 255 * Math.min(1, R.op * (0.86 + 0.2 * c) + (1 - R.op) * 0.35 * cr);
        // espuma en hilos, cortada en manchones
        const es = ss(1.02 - 0.62 * R.esp, 1.3 - 0.62 * R.esp, f1[p] * 0.55 + h3[p] * 0.2 + f2[p] * 0.35 + (g[p] - 0.5) * 0.6) * Math.min(1, R.esp * 4), on = ss(0.55, 0.95, h2[p] * 0.6 + h3[p] * 0.4), a = Math.max(on * 0.34, es * (0.3 + 0.35 * f2[p]));
        for (let e = 0; e < 3; e++) B[q + e] = (T[2][e] * 0.75 + 60) * (1 - es) + (236 - 6 * e) * es * (0.88 + 0.12 * f2[p]);
        B[q + 3] = 255 * a;
        // agua blanca, para los rápidos
        const bl = ss(0.35, 0.75, f1[p] * 0.45 + f2[p] * 0.3 + h3[p] * 0.25 + (g[p] - 0.5) * 0.25), so = 0.8 + 0.2 * h;
        E[q] = 234 * so, E[q + 1] = 239 * so, E[q + 2] = 238 * so, E[q + 3] = 255 * (0.12 + 0.86 * bl);
        const br = 255 * Math.pow(ss(0.45, 1, c * 0.6 + h2[p] * 0.4), 2) * 0.75;
        C[q] = C[q + 1] = C[q + 2] = br, C[q + 3] = 255;
      }
      await expYield();
      const M = 256, W = new Uint8ClampedArray(M * M * 4);
      // estela: arco de espuma aguas arriba y dos hilos que se abren aguas abajo (hacia y = M)
      for (let y = 0; y < M; y++) for (let x = 0; x < M; x++) {
        const u = (x / M - 0.5) * 2, v = y / M, r = 0.3, d = Math.hypot(u, (v - 0.27) * 2.6), n = f2[(y * 3 & 1023) * S + (x * 3 & 1023)], m = f1[(y * 2 & 1023) * S + (x * 2 & 1023)], an = r + 0.1 + (v - 0.25) * 0.42, hi = Math.exp(-(((Math.abs(u) - an) / 0.13) ** 2)) * ss(0.2, 0.34, v), ar = Math.exp(-(((d - r - 0.12) / 0.1) ** 2)) * (1 - ss(0.25, 0.4, v)), re = Math.exp(-((u / 0.3) ** 2)) * ss(0.36, 0.45, v) * 0.6, q = (y * M + x) * 4;
        const a = Math.max(ar, (hi + re) * (1 - ss(0.45, 0.97, v))) * ss(0.25, 0.7, n * 0.5 + m * 0.5 + 0.12) * ss(0, 0.06, v) * ss(1, 0.88, Math.abs(u));
        W[q] = 232, W[q + 1] = 236, W[q + 2] = 234, W[q + 3] = 235 * Math.min(1, a);
      }
      return { S, M, a: A, b: B, c: C, d: E, e: W };
    })());
    return riTx.get(k);
  }
  /** Malla del agua: filas al través cada "paso" m. Devuelve posición, uv en metros / 8, color y opacidad por vértice. */
  function riMalla(S, paso) {
    const Q = 11, F = [], w = ed3.world, H = w.heightNoMicro, P = [], U = [], K = [], I = [];
    for (let k = 0; k < S.n; k += paso) F.push(k);
    F[F.length - 1] !== S.n - 1 && F.push(S.n - 1);
    F.forEach((k, r) => {
      const nx = -S.tz[k], nz = S.tx[k];
      for (let c = 0; c < Q; c++) {
        const t = c / (Q - 1) * 2 - 1, u = Math.sign(t) * Math.pow(Math.abs(t), 0.8), l = u * ((u < 0 ? S.a[k] : S.b[k]) + 0.45), x = S.x[k] + nx * l, z = S.z[k] + nz * l, y = S.y[k] + 0.02, hondo = y - H(x, z);
        // más oscura contra la barranca y en lo hondo; transparente donde apenas moja
        const ba = Math.max(0, Math.max(H(x + nx * 5, z + nz * 5), H(x - nx * 5, z - nz * 5)) - y), so = (1 - 0.3 * rlSS(0.4, 4, ba)) * (1 - 0.16 * rlSS(0.4, 1.6, hondo));
        P.push(x, y, z), U.push(l / RI_M, k / RI_M), K.push(so, so, so, S.v[k] ? 0.75 * rlSS(-0.02, 0.12, hondo) : rlSS(-0.03, 0.4, hondo));
        if (r && c) {
          const a = r * Q + c;
          I.push(a - Q - 1, a - Q, a, a - 1);
        }
      }
    });
    return { P, U, K, I, F, Q };
  }
  /** Rápidos: donde baja con fuerza va una capa de espuma, que se apaga en las puntas. */
  var riEspuma = (S, k) => Math.min(0.95, rlSS(0.035, 0.15, S.pe[k]) * (0.45 + S.R.esp));
  /** Piedras que asoman del agua: [x, z, y, medio ancho, dirección]. */
  function riEstelas(S) {
    const O = [];
    for (const t of ed3.items) {
      if (t.k !== "o" || !(t.rio === S.i || ed3CatDe(t.ref) === "rocas")) continue;
      const k = riMuestra(S, t.x, t.z);
      if (k < 0) continue;
      const e = riEn(S, t.x, t.z, k), o = ed3.lib.get(t.ref), dm = o.dim.map((q) => q * o.esc * t.s), pie = ed3H(t.x, t.z) + (t.dy || 0);
      if (e.d < -0.2 && pie + dm[1] > e.y + 0.06 && pie < e.y && Math.max(dm[0], dm[2]) > 0.35) O.push([t.x, t.z, e.y, Math.max(dm[0], dm[2]) * 0.5, k]);
    }
    return O;
  }
  function riMuestra(S, x, z) {
    const b = ed3.world.bounds, i = Math.round((x - b.xMin) / RL_D), j = Math.round((z - b.zMin) / RL_D), c = S.C.get((i >> 5) * 65536 + (j >> 5)), o = (j & 31) * RL_N + (i & 31);
    return c && c.d[o] < 1e8 ? c.k[o] : -1;
  }
  // ---- piedras
  var riTipos = () => [...ed3.lib.values()].filter((o) => ed3Cat(o) === "rocas");
  /** Vuelve a repartir las piedras de un río. Las que se movieron a mano ya no son del río y quedan. */
  function riPiedras(R0) {
    ed3.items = ed3.items.filter((t) => t.rio !== R0.i);
    const S = (ed3.world.__riM || []).find((q) => q.i === R0.i);
    if (!S || !S.R.rq.on) return 0;
    const Q = S.R.rq, L = (Q.refs || riTipos().map((o) => o.id)).filter((id) => ed3.lib.has(id)), w = ed3.world, rd = w.road, E = rd ? rd.halfWidth + 1.6 : 0;
    if (!L.length || Q.dens <= 0) return 0;
    let sem = (R0.s | 0) % 1e5 + Q.s * 7919, area = 0;
    const az = () => rlHash(sem++, 3, 907), ex = Math.min(3, S.R.ori * 0.5), hay = /* @__PURE__ */ new Map(), libre = Math.min(4e3, ED3_MAXO - ed3.items.filter((t) => t.k !== "r" && !ed3Lejos(t)).length);
    for (let k = 0; k < S.n; k++) area += S.a[k] + S.b[k] + 2 * ex;
    const total = Math.min(libre, Math.round(area * Q.dens / 100)), G = [];
    if (Q.dis === "grupos") for (let i = 0; i < Math.max(1, total / 7); i++) G.push([az() * (S.n - 1), az() * 2 - 1, 1 + az() * 3.5]);
    let n = 0;
    for (let v = 0; v < total * 8 && n < total; v++) {
      let k, t;
      if (G.length && az() < 0.85) {
        const g = G[az() * G.length | 0], r = Math.sqrt(-2 * Math.log(az() + 1e-6)) * g[2], a = az() * 6.2832;
        k = Math.round(g[0] + Math.cos(a) * r), t = g[1] + Math.sin(a) * r / (S.R.an / 2 + ex);
      } else {
        k = Math.round(az() * (S.n - 1)), t = az() * 2 - 1;
        if (Q.dis === "orillas") t = Math.sign(t) * (1 - Math.abs(t) ** 2.2 * 0.5);
        if (Q.dis === "centro") t *= Math.abs(t) ** 0.8 * 0.8;
      }
      if (k < 0 || k >= S.n || Math.abs(t) > 1) continue;
      const l = t * ((t < 0 ? S.a[k] : S.b[k]) + ex), x = S.x[k] - S.tz[k] * l, z = S.z[k] + S.tx[k] * l, tam = Q.min + (Q.max - Q.min) * az() ** 2.4, ref = L[az() * L.length | 0], o = ed3.lib.get(ref), dm = o.dim.map((q) => q * o.esc), plano = dm[1] < 0.12, s = plano ? 0.8 + 0.7 * az() : tam / Math.max(dm[0], dm[2]), rad = Math.max(dm[0], dm[2]) * s / 2;
      if (!ed3In(x, z) || rd && ed3Road(x, z) < E + rad) continue;
      const ci = Math.floor(x / 3), cj = Math.floor(z / 3);
      let mal = false;
      for (let a = -1; a < 2 && !mal; a++) for (let c = -1; c < 2 && !mal; c++) mal = (hay.get(ci + a + ":" + (cj + c)) || []).some((q) => Math.hypot(q[0] - x, q[1] - z) < (q[2] + rad) * 0.72);
      if (mal) continue;
      const kk = ci + ":" + cj;
      hay.has(kk) || hay.set(kk, []);
      hay.get(kk).push([x, z, rad]);
      const it = ed3New(ref, +x.toFixed(2), +z.toFixed(2), +s.toFixed(3), +(az() * 6.2832).toFixed(3));
      // medio enterradas en el lecho
      if (!plano) it.dy = -+(dm[1] * s * (0.1 + 0.28 * az())).toFixed(3);
      it.rio = R0.i;
      ed3.items.push(it);
      n++;
    }
    return n;
  }
  /** Aplica un cambio en los ríos. "R": río cuyas piedras hay que repartir de nuevo (null = todos). */
  function riCambio(R) {
    if (!ed3.world.__esc) return ed3Msg("Los ríos funcionan en tramos generados desde el mapa.");
    rlSuperficie();
    rlTodo();
    for (const q of R ? [R] : ed3.rio) riPiedras(q);
    const vivos = new Set(ed3.rio.map((q) => q.i));
    ed3.items = ed3.items.filter((t) => t.rio == null || vivos.has(t.rio));
    ed3Auto();
    ed3Ground();
    riNodos();
  }
  // ---- vista en el editor y al conducir
  var riHuella = () => JSON.stringify([ed3.rio, ed3.items.filter((t) => t.k === "o" && (t.rio != null || ed3CatDe(t.ref) === "rocas"))]);
  /** Rehace el agua solo si cambió algo que la afecta: un río, el cauce o una piedra. */
  function riVer() {
    const k = riHuella(), v = ed3.riV;
    if (!v || v.k !== k || v.M !== ed3.world.__riM || v.g !== ed3.g) riVista();
  }
  function riVista() {
    ed3.riV = { M: ed3.world && ed3.world.__riM, g: ed3.g, k: riHuella() };
    for (const m of ed3.riG || []) m.removeFromParent(), m.geometry.dispose(), m.material.dispose();
    ed3.riG = [];
    const L = ed3.world && ed3.world.__riM || [], g0 = ed3.g, tk = ed3.riK = {};
    if (!L.length || !g0) return;
    for (const S of L) riAgua(S.R).then((T) => {
      if (ed3.riK !== tk || ed3.g !== g0) return;
      T.tx = T.tx || ["a", "b", "d", "e"].reduce((o, k) => {
        const s = k === "e" ? T.M : T.S, t = o[k] = new DataTexture(new Uint8Array(T[k].buffer), s, s, RGBAFormat, UnsignedByteType);
        t.colorSpace = SRGBColorSpace;
        t.wrapS = t.wrapT = RepeatWrapping;
        t.magFilter = LinearFilter, t.minFilter = LinearMipmapLinearFilter;
        t.generateMipmaps = true, t.anisotropy = 8, t.needsUpdate = true;
        return o;
      }, {});
      const pon = (M, ta, tb, va, vb, or) => {
        const g = new BufferGeometry(), I = [];
        g.setAttribute("position", new BufferAttribute(new Float32Array(M.P), 3));
        g.setAttribute("uv", new BufferAttribute(new Float32Array(M.U), 2));
        g.setAttribute("color", new BufferAttribute(new Float32Array(M.K), 4));
        for (let q = 0; q < M.I.length; q += 4) I.push(M.I[q], M.I[q + 1], M.I[q + 2], M.I[q], M.I[q + 2], M.I[q + 3]);
        g.setIndex(new BufferAttribute(new Uint32Array(I), 1));
        const N = new Float32Array(M.P.length);
        for (let q = 1; q < N.length; q += 3) N[q] = 1;
        g.setAttribute("normal", new BufferAttribute(N, 3));
        const m = new MeshStandardMaterial({ map: ta, roughness: 0.32, vertexColors: true, transparent: true, depthWrite: false, side: DoubleSide }), uv = { value: new Vector2(va, vb) }, t2 = { value: tb || ta };
        // la misma mezcla que hace RBR: con dos texturas, la opacidad por vértice solo mezcla la segunda; con una, apaga la capa
        m.onBeforeCompile = (s) => {
          s.uniforms.uAgT = riT, s.uniforms.uAgV = uv, s.uniforms.tAgB = t2;
          s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nuniform float uAgT;\nuniform vec2 uAgV;\nuniform sampler2D tAgB;").replace("#include <map_fragment>", "vec4 aA = texture2D(map, vMapUv - vec2(0.0, uAgT * uAgV.x)), aB = texture2D(tAgB, vMapUv - vec2(0.0, uAgT * uAgV.y));\n" + (tb ? "diffuseColor = vec4(diffuseColor.rgb * mix(aA.rgb, aB.rgb, aB.a * vColor.a), aA.a / max(vColor.a, 0.004));" : "diffuseColor = vec4(diffuseColor.rgb * aA.rgb, aA.a);"));
        };
        m.customProgramCacheKey = () => "agua" + (tb ? 2 : 1);
        const q = new Mesh(g, m);
        q.receiveShadow = true;
        q.renderOrder = or;
        q.onBeforeRender = () => riT.value = performance.now() / 1e3 % 3600;
        g0.add(q);
        ed3.riG.push(q);
      };
      const v = S.R.vel / RI_M, M = riMalla(S, 1);
      pon(M, T.tx.a, T.tx.b, v, v * 1.4, 5);
      const E = riCapa(S, M);
      E && pon(E, T.tx.d, null, v * 1.5, 0, 6);
      const W = riCintas(S);
      W && pon(W, T.tx.e, null, 0, 0, 7);
    });
  }
  function riCapa(S, M) {
    const e = M.F.map((k) => riEspuma(S, k));
    if (!e.some((q) => q > 0.05)) return null;
    const I = [];
    for (let q = 0; q < M.I.length; q += 4) Math.max(e[M.I[q] / M.Q | 0], e[M.I[q + 2] / M.Q | 0]) > 0.02 && I.push(M.I[q], M.I[q + 1], M.I[q + 2], M.I[q + 3]);
    return { ...M, I, P: M.P.map((q, i) => i % 3 === 1 ? q + 0.03 : q), U: M.U.map((q, i) => i & 1 ? q * 1.6 + 0.31 : q * 1.6 + 0.17), K: M.K.map((q, i) => (i & 3) === 3 ? q * e[(i >> 2) / M.Q | 0] : 1) };
  }
  function riCintas(S) {
    const L = riEstelas(S), P = [], U = [], K = [], I = [];
    for (const [x, z, y, r, k] of L) {
      const a = r * 3.1, b = P.length / 3, tx = S.tx[k], tz = S.tz[k];
      // la piedra queda al 27 % del largo
      for (const [u, v] of [[-1, 0], [-1, 1], [1, 1], [1, 0]]) {
        const l = u * a * 0.72, s = (v - 0.27) * a * 1.6, f = Math.max(0, Math.min(S.n - 1, Math.round(k + s)));
        P.push(x + tx * s - tz * l, Math.min(y, S.y[f] + 0.02) + 0.05, z + tz * s + tx * l), U.push((u + 1) / 2, v), K.push(1, 1, 1, 0.9);
      }
      I.push(b, b + 3, b + 2, b + 1);
    }
    return P.length ? { P, U, K, I } : null;
  }
  // ---- nodos
  var riNod = () => ed3.riNu ? ed3.riNu.p : (riSel() || { p: [] }).p;
  function riNodos() {
    if (!ed3.g) return;
    if (!ed3.riL) {
      const g = new BufferGeometry();
      g.setAttribute("position", new BufferAttribute(new Float32Array(4e3 * 3), 3));
      ed3.riL = new LineSegments(g, new LineBasicMaterial({ color: 5030655, depthTest: false, transparent: true }));
      ed3.riB = new InstancedMesh(new SphereGeometry(1, 12, 8), new MeshBasicMaterial({ color: 16777215, depthTest: false, transparent: true, opacity: 0.9 }), 400);
      for (const m of [ed3.riL, ed3.riB]) m.frustumCulled = false, m.renderOrder = 999;
      ed3.riB.onBeforeRender = (a, b, cam) => riBolas(cam);
    }
    for (const m of [ed3.riL, ed3.riB]) m.parent !== ed3.g && ed3.g.add(m);
    const on = ed3.on && ed3.tool === "ri", p = on ? riNod() : [], c = on && p.length > 1 ? riCurva(p) : [], a = ed3.riL.geometry.attributes.position, st = Math.max(1, Math.ceil(c.length / 1990));
    let n = 0;
    for (let i = 0; i + 1 < c.length && n < 3998; i += st) for (const q of [c[i], c[Math.min(c.length - 1, i + st)]]) a.setXYZ(n++, q[0], riAlto(q[0], q[1]) + 0.3, q[1]);
    a.needsUpdate = true;
    ed3.riL.geometry.setDrawRange(0, n);
    ed3.riL.visible = n > 0;
    ed3.riB.count = Math.min(400, p.length), ed3.riB.visible = p.length > 0;
    p.length && riBolas(game.scene.camera);
  }
  function riAlto(x, z) {
    let y = ed3H(x, z);
    for (const S of ed3.world.__riM || []) {
      const k = riMuestra(S, x, z);
      if (k >= 0 && riEn(S, x, z, k).d < 0) y = Math.max(y, S.y[k]);
    }
    return y;
  }
  /** Las bolitas se ven siempre del mismo tamaño. */
  function riBolas(cam) {
    const p = riNod(), m = new Matrix4(), c = new Color();
    for (let i = 0; i < Math.min(400, p.length); i++) {
      const y = riAlto(p[i][0], p[i][1]) + 0.3, d = Math.hypot(cam.position.x - p[i][0], cam.position.y - y, cam.position.z - p[i][1]), s = Math.max(0.15, d * 9e-3) * (i === ed3.riN ? 1.5 : 1);
      ed3.riB.setMatrixAt(i, m.makeScale(s, s, s).setPosition(p[i][0], y, p[i][1]));
      ed3.riB.setColorAt(i, c.set(i === ed3.riN ? 16757560 : 16777215));
    }
    ed3.riB.instanceMatrix.needsUpdate = true;
    if (ed3.riB.instanceColor) ed3.riB.instanceColor.needsUpdate = true;
  }
  function riNodoEn(h) {
    const c = game.scene.camera.position, p = riNod();
    let b = -1, bd = 1e9;
    p.forEach((q, i) => {
      const d = Math.hypot(q[0] - h.x, q[1] - h.z), lim = Math.max(1, Math.hypot(c.x - q[0], c.y - ed3H(q[0], q[1]), c.z - q[1]) * 0.022);
      if (d < lim && d < bd) b = i, bd = d;
    });
    return b;
  }
  function riToque(h) {
    if (!h) return;
    if (ed3.riNu) {
      const P = ed3.riNu.p, u = P[P.length - 1];
      if (u && Math.hypot(u[0] - h.x, u[1] - h.z) < 0.8) return;
      P.push([+h.x.toFixed(2), +h.z.toFixed(2), 1]);
      ed3.riN = P.length - 1;
      return riNodos(), ed3Ui();
    }
    // sobre un río: lo elige; si ya estaba elegido, agrega un nodo ahí
    const S = (ed3.world.__riM || []).find((q) => {
      const k = riMuestra(q, h.x, h.z);
      return k >= 0 && riEn(q, h.x, h.z, k).d < 0.6;
    });
    if (!S) return ed3.riN = null, riNodos(), ed3Ui();
    if (S.i !== ed3.riS) return ed3.riS = S.i, ed3.riN = null, riNodos(), ed3Ui();
    ed3Do(() => {
      const R = riSel(), c = R.p;
      let b = 0, bd = 1e9;
      for (let i = 0; i + 1 < c.length; i++) {
        const dx = c[i + 1][0] - c[i][0], dz = c[i + 1][1] - c[i][1], t = Math.max(0, Math.min(1, ((h.x - c[i][0]) * dx + (h.z - c[i][1]) * dz) / (dx * dx + dz * dz || 1))), d = Math.hypot(c[i][0] + dx * t - h.x, c[i][1] + dz * t - h.z);
        if (d < bd) bd = d, b = i;
      }
      c.splice(b + 1, 0, [+h.x.toFixed(2), +h.z.toFixed(2), +(((c[b][2] ?? 1) + (c[b + 1][2] ?? 1)) / 2).toFixed(2)]);
      ed3.riN = b + 1;
      riCambio(R);
    });
  }
  function riNuevo() {
    if (!ed3.world.__esc) return ed3Msg("Los ríos funcionan en tramos generados desde el mapa.");
    ed3.riNu = { p: [] }, ed3.riN = null, ed3.riS = null;
    riNodos(), ed3Ui();
  }
  function riTerminar() {
    const q = ed3.riNu;
    ed3.riNu = null, ed3.riN = null;
    if (!q || q.p.length < 2) return q && ed3Msg("Un río necesita al menos dos nodos."), riNodos(), ed3Ui();
    const an = ed3.riU || {}, R = { ...riDe(an), i: ed3Id(), s: Math.random() * 1e5 | 0, p: q.p };
    ed3Do(() => {
      ed3.rio.push(R);
      ed3.riS = R.i;
      riCambio(R);
    });
    if (!(ed3.world.__riM || []).some((s) => s.i === R.i)) ed3Msg("El trazo quedó muy corto o fuera del mapa.");
  }
  function riQuitarNodo() {
    const R = riSel(), n = ed3.riN;
    if (ed3.riNu) return n != null && ed3.riNu.p.splice(n, 1), ed3.riN = null, riNodos(), ed3Ui();
    if (!R || n == null) return;
    if (R.p.length < 3) return ed3Msg("Le quedan dos nodos: para sacarlo entero, usá «Borrar río».");
    ed3Do(() => (R.p.splice(n, 1), ed3.riN = null, riCambio(R)));
  }
  // ---- exportación
  async function riExport(files, J) {
    const L = ed3.world.__riM || [], R3 = expR3;
    if (!L.length) return 0;
    J.rios = [];
    const ya = /* @__PURE__ */ new Set();
    for (const S of L) {
      const T = await riAgua(S.R), n = [S.R.tono, Math.round(S.R.op * 100), Math.round(S.R.esp * 100)].join("_"), f = (k) => "texturas/agua_" + (k === "e" ? "estela" : n + "_" + k) + ".png";
      for (const k of "abcde") {
        if (ya.has(f(k))) continue;
        ya.add(f(k));
        const s = k === "e" ? T.M : T.S, D = new Uint8ClampedArray(T[k].length);
        // la fila 0 de la imagen es v = 1: se da vuelta para que la corriente vaya para el mismo lado
        for (let y = 0; y < s; y++) D.set(T[k].subarray(y * s * 4, (y + 1) * s * 4), (s - 1 - y) * s * 4);
        files.push({ name: f(k), data: await expRgbaToPng(D, s, s) });
        await expYield();
      }
      const M = riMalla(S, 2), E = riCapa(S, M), W = riCintas(S), sal = (m) => m && { v: Array.from({ length: m.P.length / 3 }, (_, i) => [R3(m.P[i * 3]), R3(-m.P[i * 3 + 2]), R3(m.P[i * 3 + 1])]).flat(), uv: m.U.map((q) => +q.toFixed(4)), c: m.K.map((q) => +q.toFixed(3)), f: m.I };
      const v = S.R.vel / RI_M, vados = [];
      // salpicaduras: RBR usa cuadros del tamaño de un auto, a la altura del agua
      const rd = ed3.world.road, Er = rd ? rd.halfWidth + 1 : 0;
      for (let k = 1; k < S.n && vados.length < 60; k += 3) for (let l = -S.a[k] + 1.2; l <= S.b[k] - 1.2; l += 3) {
        const x = S.x[k] - S.tz[k] * l, z = S.z[k] + S.tx[k] * l;
        if (S.v[k] && ed3Road(x, z) < Er) vados.push([[-1.5, -1.5], [1.5, -1.5], [1.5, 1.5], [-1.5, 1.5]].map(([a, b]) => [R3(x + S.tx[k] * a - S.tz[k] * b), R3(-(z + S.tz[k] * a + S.tx[k] * b)), R3(S.y[k] + 0.02)]));
      }
      J.rios.push({ agua: sal(M), espuma: sal(E), estela: sal(W), vel: [[0, +v.toFixed(4)], [0.004, +(v * 1.4).toFixed(4)]], velE: [[0, +(v * 1.5).toFixed(4)], [0, 0]], tex: { a: f("a"), b: f("b"), brillo: f("c"), rapido: f("d"), estela: f("e") }, vados });
    }
    return L.length;
  }
