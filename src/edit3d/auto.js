  // src/edit3d/auto.js
  // Lo que se arma solo a partir del trazado y de la foto: cinta de asfalto por tramos, cruces de caminos, texturas del terreno
  // según la foto y la distancia al camino, y árboles. La pintura automática va en w.__au, una copia del mapa de pintura
  // que rlTodo usa de base: lo que se pinta a mano queda siempre encima.
  var AU_DEF = { tex: false, arb: false, cerca: 14, media: 60, tinte: 0.7, dist: 150, esp: "forma" };
  ed3.au = { ...AU_DEF };
  // texturas automáticas: las mismas de la paleta, pero con el color de la foto. No aparecen en la lista para pintar.
  // [textura, veces más grande]
  var AU_TEX = {
    gramilla: ["p_gramilla", 1], tierra: ["p_tierra", 1.6], hojas: ["p_hojas", 1.4], roca: ["p_roca", 1],
    campo: ["p_campo", 1], pradera: ["p_pradera", 1], ralo: ["p_ralo", 1], matas: ["p_matas", 1], roca2: ["p_roca", 3],
    lpasto: ["p_monte_pasto", 1], lmonte: ["p_monte_serrano", 1], lbosque: ["p_monte_bosque", 1], lralo: ["p_ralo", 3], lroca: ["p_roca", 7]
  };
  for (const k in AU_TEX) Object.defineProperty(ED3_PAL, "@" + k, { enumerable: false, value: { ...ED3_PAL[AU_TEX[k][0]], metros: ED3_PAL[AU_TEX[k][0]].metros * AU_TEX[k][1], foto: true, arch: "auto_" + k } });
  Object.defineProperty(ED3_PAL, "@banquina", { enumerable: false, value: { ...ED3_PAL.p_ripio, arch: "banquina", banq: true, col: [167, 137, 108] } });
  // por clase de suelo: cerca, a media distancia y lejos (mosaicos cada vez más grandes)
  var AU_CLASE = { verde: ["@gramilla", "@pradera", "@lpasto"], seco: ["@gramilla", "@campo", "@lpasto"], ralo: ["@tierra", "@ralo", "@lralo"], bosque: ["@hojas", "@matas", "@lbosque"], roca: ["@roca", "@roca2", "@lroca"], monte: ["@gramilla", "@matas", "@lmonte"] };
  var auPista = (id) => {
    const P = ed3.world && ed3.world.road && ed3.world.road.sup;
    return P ? P.ids.filter((q) => q !== "r" && q !== P.base && (!id || q === id)) : [];
  };
  // ---- cruces
  function cxLista() {
    const te = ed3.world && ed3.world.__te, l = te && te.zonas && te.zonas.lista, F = ed3Frame();
    if (!Array.isArray(l) || !F.geo) return [];
    return l.filter((z) => z && z.tipo === "camino" && Array.isArray(z.poly) && z.poly.length > 1).map((z) => ({ sup: z.sup, an: +z.ancho || 5, p: z.poly.map((p) => F.from(+p.lon, +p.lat)) }));
  }
  /** Eje y altura de cada cruce. Sobre la pista manda la altura de la pista; de ahí sale en rampa hasta el terreno. */
  function cxPerfil(C) {
    const w = ed3.world, b = w.bounds, rd = w.road, hw = rd ? rd.halfWidth : 0, H = w.heightNoMicro, P = riCurva(C.p).filter((q) => q[0] > b.xMin + 2 && q[0] < b.xMax - 2 && q[1] > b.zMin + 2 && q[1] < b.zMax - 2), n = P.length;
    if (n < 4) return null;
    const S = { ...C, n, x: new Float32Array(n), z: new Float32Array(n), tx: new Float32Array(n), tz: new Float32Array(n), y: new Float32Array(n), d: new Float32Array(n).fill(99) }, fijo = new Uint8Array(n), E = hw + (rd && rd.sup ? 7.5 : (rd ? rd.shoulder || 0 : 0) + 2.5);
    for (let i = 0; i < n; i++) {
      const a = P[Math.max(0, i - 2)], c = P[Math.min(n - 1, i + 2)], l = Math.hypot(c[0] - a[0], c[1] - a[1]) || 1, e = rd && ed3Cerca(P[i][0], P[i][1]);
      S.x[i] = P[i][0], S.z[i] = P[i][1], S.tx[i] = (c[0] - a[0]) / l, S.tz[i] = (c[1] - a[1]) / l;
      if (e) S.d[i] = e.d;
      S.y[i] = H(P[i][0], P[i][1]);
      // 1: pista; 2: banquina y cuneta de la pista (se rellena entre un lado y el otro)
      fijo[i] = S.d[i] <= hw + 0.3 ? 1 : S.d[i] < E ? 2 : 0;
      // el borde del asfalto tiene un escalón: el cruce llega a ras de la cinta
      if (fijo[i] === 1 && S.d[i] > hw - 0.3 && i) S.y[i] = fijo[i - 1] === 1 ? S.y[i - 1] : S.y[i];
    }
    for (let i = 0; i < n; i++) {
      if (fijo[i] !== 2) continue;
      let j = i;
      while (j < n && fijo[j] === 2) j++;
      const a = i ? S.y[i - 1] : S.y[Math.min(n - 1, j)], c = j < n ? S.y[j] : a;
      for (let k = i; k < j; k++) S.y[k] = a + (c - a) * (k - i + 1) / (j - i + 1);
      i = j - 1;
    }
    // suaviza el terreno sin mover la pista, y limita la pendiente de la salida
    const y = Float32Array.from(S.y);
    for (let v = 0; v < 3; v++) {
      const A = new Float64Array(n + 1);
      for (let i = 0; i < n; i++) A[i + 1] = A[i] + y[i];
      for (let i = 0; i < n; i++) if (fijo[i] !== 1) {
        const q = Math.min(6, i, n - 1 - i);
        y[i] = (A[i + q + 1] - A[i - q]) / (2 * q + 1);
      }
    }
    for (let v = 0; v < 2; v++) for (let q = 1; q < n; q++) {
      const i = v ? n - 1 - q : q, a = v ? i + 1 : i - 1;
      if (fijo[i] !== 1 && S.d[i] < 60) y[i] = Math.max(y[a] - 0.16, Math.min(y[a] + 0.16, y[i]));
    }
    S.y = y;
    return S;
  }
  /** Recorre los puntos de una grilla cerca de un cruce: fn(i, j, distancia al eje, altura del eje, x, z). */
  function cxZona(S, R, c, x0, z0, nx, nz, fn) {
    const M = /* @__PURE__ */ new Map();
    for (let k = 0; k < S.n; k++) {
      const i0 = Math.max(1, Math.ceil((S.x[k] - R - x0) / c)), i1 = Math.min(nx - 2, Math.floor((S.x[k] + R - x0) / c)), j0 = Math.max(1, Math.ceil((S.z[k] - R - z0) / c)), j1 = Math.min(nz - 2, Math.floor((S.z[k] + R - z0) / c));
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
        const d = (x0 + i * c - S.x[k]) ** 2 + (z0 + j * c - S.z[k]) ** 2, q = j * 131072 + i, o = M.get(q);
        if (d <= R * R && (!o || d < o[0])) M.set(q, [d, k]);
      }
    }
    for (const [q, [, k]] of M) {
      const i = q % 131072, j = (q - i) / 131072, x = x0 + i * c, z = z0 + j * c, dx = x - S.x[k], dz = z - S.z[k], al = dx * S.tx[k] + dz * S.tz[k], la = Math.abs(-dx * S.tz[k] + dz * S.tx[k]), f = Math.max(0, Math.min(S.n - 1.001, k + al)), e = Math.floor(f);
      fn(i, j, Math.hypot(la, Math.max(0, Math.abs(k + al - f) - 0.01)), S.y[e] + (S.y[e + 1] - S.y[e]) * (f - e), x, z);
    }
  }
  /** Talla los cruces en su propia grilla (w.__cr). Se hace una vez por mundo, sobre el terreno sin editar. */
  function cxTallar() {
    const w = ed3.world, L = cxLista();
    w.__cr = null, w.__cxS = [], w.__cxC = [];
    if (!L.length || !w.__esc) return;
    const f0 = w.__esc.f, b = w.bounds, rd = w.road, hw = rd ? rd.halfWidth : 0, H = w.heightNoMicro, G = /* @__PURE__ */ new Map();
    w.__esc.f = null;
    for (const C of L) {
      const S = cxPerfil(C);
      if (!S) continue;
      const m = C.an / 2;
      cxZona(S, m + 9, RL_D, b.xMin, b.zMin, Math.floor((b.xMax - b.xMin) / RL_D) + 1, Math.floor((b.zMax - b.zMin) / RL_D) + 1, (i, j, d, y, x, z) => {
        const c = rd && ed3Cerca(x, z);
        if (c && c.d <= hw) return;
        const h = H(x, z), t = y - (C.sup === "asfalto" ? 0.02 : 0.03) * Math.min(d, m), an = Math.max(1.6, Math.min(8, 1.8 * Math.abs(t - h))), v = (t - h) * (1 - rlSS(m + 0.5, m + 0.5 + an, d)) * (c ? rlSS(hw, hw + 0.4, c.d) : 1), o = rlCelda(G, i, j);
        // donde se tocan dos cruces gana el que más mueve
        if (Math.abs(v) > Math.abs(o)) rlSuma(G, i, j, v - o);
      });
      for (let k = 0; k < S.n; k += Math.max(1, Math.round(m * 0.6))) w.__cxC.push({ x: S.x[k], z: S.z[k], r: m + 1.2, q: "todo" });
      w.__cxS.push(S);
    }
    w.__cr = G.size ? G : null;
    w.__esc.f = G.size ? ed3Delta : f0;
  }
  // ---- pintura automática
  /** Clase de suelo por punto de una grilla de paso C, mirando el color de la foto y lo que ya clasificó el generador. */
  function auClases() {
    const w = ed3.world, b = w.bounds, g = w.ground, sg = w.surfaceGrid, C = Math.max(2, Math.max(b.xMax - b.xMin, b.zMax - b.zMin) / 1024), nx = Math.ceil((b.xMax - b.xMin) / C) + 1, nz = Math.ceil((b.zMax - b.zMin) / C) + 1, K = new Uint8Array(nx * nz), N = Object.keys(AU_CLASE), id = (k) => N.indexOf(k);
    if (!g || !g.data) return null;
    const ex = new Float32Array(nx * nz), lu = new Float32Array(nx * nz), mx = g.width / (b.xMax - b.xMin), mz = g.height / (b.zMax - b.zMin);
    for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
      let R = 0, G = 0, B = 0;
      for (let q = 0; q < 9; q++) {
        const u = Math.max(0, Math.min(g.width - 1, (i + (q % 3 - 1) * 0.6) * C * mx | 0)), v = Math.max(0, Math.min(g.height - 1, (j + ((q / 3 | 0) - 1) * 0.6) * C * mz | 0)), p = (v * g.width + u) * 4;
        R += g.data[p], G += g.data[p + 1], B += g.data[p + 2];
      }
      const s = R + G + B + 5;
      ex[j * nx + i] = (2 * G - R - B) / s, lu[j * nx + i] = s / 27 / 255;
    }
    // lo verde se mide contra el resto de la misma foto: en una sierra seca casi nada es verde de verdad
    const e = rfBorra(ex, nx, nz, 1.2), l = rfBorra(lu, nx, nz, 1.2), o = Float32Array.from(e).sort(), md = o[o.length >> 1], ol = Float32Array.from(l).sort(), ml = ol[ol.length >> 1];
    const verde = Math.max(0.05, Math.min(0.13, md + 0.03));
    for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
      const p = j * nx + i, x = i * C + b.xMin, z = j * C + b.zMin, c = sg && sg.ids ? sg.ids[Math.min(sg.nz - 1, Math.max(0, Math.round((z - sg.z0) / sg.dx))) * sg.nx + Math.min(sg.nx - 1, Math.max(0, Math.round((x - sg.x0) / sg.dx)))] : 2;
      K[p] = id(c === 8 ? "roca" : c === 3 ? "bosque" : e[p] > verde ? l[p] < ml * 0.72 ? "monte" : "verde" : e[p] < 0.012 && l[p] > ml * 0.92 || c === 7 || (c === 0 || c === 1) && e[p] < 0.03 ? "ralo" : "seco");
    }
    return { K, C, nx, nz, N };
  }
  function auPintar() {
    const w = ed3.world, rd = w.road, sup = rd && rd.sup, A = ed3.au;
    w.__au = null;
    if (!A.tex && !sup && !(w.__cxS || []).length) return;
    const M = ptMapa(), a = new Uint8Array(M.a.length), hw = rd ? rd.halfWidth : 0, b = w.bounds;
    if (A.tex) {
      const Q = auClases(), D = Q && ceMapa();
      if (Q) {
        const T = Q.N.map((k) => AU_CLASE[k].map((r) => ptId(r)));
        // ruido precalculado: los bordes entre clases y entre distancias salen irregulares
        const n = 256, n1 = suRuido(n, 16, 907, 4), n2 = suRuido(n, 16, 911, 4), ce = M.c;
        for (let j = 0; j < M.nz; j++) for (let i = 0; i < M.nx; i++) {
          const x = M.x0 + (i + 0.5) * ce, z = M.z0 + (j + 0.5) * ce, r = ((z * 2.7 | 0) & 255) * n + ((x * 2.7 | 0) & 255), r2 = ((z * 0.83 | 0) & 255) * n + ((x * 0.83 | 0) & 255), u = n1[r] - 0.5, v = n2[r2] - 0.5;
          const ci = Math.max(0, Math.min(Q.nx - 1, Math.round((x - b.xMin + u * 7 + v * 5) / Q.C))), cj = Math.max(0, Math.min(Q.nz - 1, Math.round((z - b.zMin + v * 7 - u * 5) / Q.C))), t = T[Q.K[cj * Q.nx + ci]];
          // distancia al camino
          const fx = Math.min(D.nx - 1.001, (x - D.x0) / D.c), fz = Math.min(D.nz - 1.001, (z - D.z0) / D.c), p = Math.floor(fx), q = Math.floor(fz), f = fx - p, g = fz - q, o = q * D.nx + p, d = (D.D[o] * (1 - f) + D.D[o + 1] * f) * (1 - g) + (D.D[o + D.nx] * (1 - f) + D.D[o + D.nx + 1] * f) * g;
          if (d < hw + 0.8) {
            const c = ed3Cerca(x, z);
            if (c && c.d < hw + 0.5) continue;
          }
          const k1 = rlSS(A.cerca * 0.65, A.cerca * 1.5, d + v * A.cerca * 0.9), k2 = rlSS(A.media * 0.75, A.media * 1.35, d + v * A.media * 0.5), k = (j * M.nx + i) * 4, m = Math.round(255 * (k2 > 0 ? k2 : k1)), i1 = k2 > 0 ? t[1] : t[0], i2 = k2 > 0 ? t[2] : t[1];
          if (i1 === i2) a[k] = i1, a[k + 1] = 255;
          else a[k] = i1, a[k + 1] = 255 - m, a[k + 2] = i2, a[k + 3] = m;
        }
      }
    }
    // cruces: tierra a los costados y la superficie elegida
    for (const S of w.__cxS || []) {
      const m = S.an / 2, i1 = ptId({ asfalto: "p_asfalto", ripio: "p_ripio", tierra: "p_tierra" }[S.sup]), i2 = ptId("p_tierra");
      cxZona(S, m + 2.5, M.c, M.x0 + M.c / 2, M.z0 + M.c / 2, M.nx, M.nz, (i, j, d, y, x, z) => {
        const c = rd && ed3Cerca(x, z), e = c ? rlSS(hw + 0.1, hw + 0.7, c.d) : 1, r = (rlFbm(x * 0.7, z * 0.7, 41) - 0.5) * (S.sup === "asfalto" ? 0.25 : 1.1), o = (j * M.nx + i) * 4;
        const t = Math.round(255 * e * (1 - rlSS(m + 0.3, m + 1.6, d + r)));
        t > 0 && ptPon(a, o, i2, t);
        const v = Math.round(255 * e * (1 - rlSS(m - 0.35, m + (S.sup === "asfalto" ? 0.1 : 0.5), d + r)));
        v > 0 && i1 !== i2 && ptPon(a, o, i1, v);
      });
    }
    // cinta de asfalto y banquina de ripio, tramo por tramo
    if (sup) {
      const ids = sup.ids.map((q) => q === "r" || q === sup.base ? 0 : ptId(q)), rp = ptId("@banquina"), E = hw + CA_BAN + 1.2, ya = /* @__PURE__ */ new Set();
      for (let k = 0; k < rd.n; k++) {
        if (sup.ids[sup.ix[k]] === "r") continue;
        const x0 = rd.x[k], z0 = rd.z[k];
        for (let j = Math.max(0, Math.floor((z0 - E - M.z0) / M.c)); j <= Math.min(M.nz - 1, Math.ceil((z0 + E - M.z0) / M.c)); j++) for (let i = Math.max(0, Math.floor((x0 - E - M.x0) / M.c)); i <= Math.min(M.nx - 1, Math.ceil((x0 + E - M.x0) / M.c)); i++) {
          const o = j * M.nx + i;
          if (ya.has(o)) continue;
          const x = M.x0 + (i + 0.5) * M.c, z = M.z0 + (j + 0.5) * M.c, c = ed3Cerca(x, z);
          if (!c || c.d > E || sup.ids[sup.ix[c.k]] === "r") continue;
          ya.add(o);
          // entre dos texeles de pista el peso se interpola: la cinta se pinta un poco más ancha y la recorta su propia malla
          // el pavimento de todo el tramo lo pone «Pista de todo el tramo»: así se puede cambiar desde el editor
          if (c.d < hw + 0.9 && !ids[sup.ix[c.k]]) continue;
          if (c.d < hw + 0.9) a[o * 4] = ids[sup.ix[c.k]], a[o * 4 + 1] = 255, a[o * 4 + 2] = a[o * 4 + 3] = 0;
          else {
            const v = Math.round(235 * (1 - rlSS(hw + CA_BAN - 0.5, hw + CA_BAN + 0.8, c.d + (rlFbm(x * 0.8, z * 0.8, 43) - 0.5) * 1.2)));
            v > 0 && ptPon(a, o * 4, rp, v);
          }
        }
      }
    }
    w.__au = a;
  }
  // ---- árboles
  var AU_ESP = { forma: ["Según la forma de la copa"], sierra: ["Monte serrano", ["algarrobo", "espinillo", "algarrobo"], ["espinillo", "jarilla"]], bosque: ["Bosque de hoja ancha", ["frondoso", "roble"], ["arbusto", "espinillo"]], pinar: ["Pinar", ["abeto"], ["arbusto"]], euca: ["Eucaliptal", ["eucalipto"], ["arbusto", "eucalipto"]], secos: ["Árboles secos", ["seco", "algarrobo"], ["ramas", "espinillo"]] };
  var auArb = () => ed3.items.filter((t) => t.au);
  /** Los árboles que el generador detectó en la foto (lugar, copa y altura) pasan a ser objetos de la biblioteca. */
  function auArboles() {
    const w = ed3.world, T = w.v2 && w.v2.trees, L = [], u = ed3.au, rd = w.road, hw = rd ? rd.halfWidth : 0;
    ed3.items = ed3.items.filter((t) => !t.au);
    if (!u.arb || !T || !T.count) return 0;
    const D = ceMapa(), S = AU_ESP[u.esp] || AU_ESP.forma, F = { 0: [["frondoso", "roble", "algarrobo"], ["espinillo", "arbusto"]], 1: [["abeto"], ["abeto"]], 2: [["arbusto", "jarilla", "matorral"], ["arbusto", "jarilla"]], 3: [["eucalipto"], ["eucalipto"]] };
    for (let i = 0; i < T.count; i++) {
      const x = T.x[i], z = T.z[i], d = D.D[Math.min(D.nz - 1, Math.round((z - D.z0) / D.c)) * D.nx + Math.min(D.nx - 1, Math.round((x - D.x0) / D.c))];
      if (d > u.dist) continue;
      const R = Math.max(0.5, T.radius[i]), kd = T.kind[i], g = S[1] ? [S[1], S[2]] : F[kd] || F[0], G = kd === 2 || R < 1.5 ? g[1] : g[0], h = rlHash(i, 3, 97), e = G[h * G.length | 0], c = ed3Cerca(x, z);
      // cerca, el modelo completo; lejos, el liviano
      const v = "v_" + e, l = "l_" + e, ref = d < 45 && ed3.lib.has(v) ? v : ed3.lib.has(l) ? l : v, o = ed3.lib.get(ref);
      if (!o) continue;
      const an = Math.max(o.dim[0], o.dim[2]) * o.esc, s = Math.max(0.45, Math.min(1.7, 2 * R / an));
      if (c && c.d < hw + 1.5 + Math.min(1.5, R * 0.4)) continue;
      if ((w.__cxC || []).some((q) => (q.x - x) ** 2 + (q.z - z) ** 2 < q.r * q.r)) continue;
      L.push([d, { ...ed3New(ref, x, z, +s.toFixed(3), +(rlHash(i, 5, 97) * 6.2832).toFixed(3)), au: 1 }]);
    }
    // si son demasiados se quedan los más cercanos al camino
    L.sort((a, b) => a[0] - b[0]);
    const cu = [0, 0], tope = [ED3_MAXO * 0.5, ED3_MAXO * 0.75], N = L.filter(([, t]) => cu[ed3Lejos(t) ? 1 : 0]++ < tope[ed3Lejos(t) ? 1 : 0]).map((q) => q[1]);
    ed3.items = ed3.items.concat(N);
    u.hasta = L.length > N.length && N.length ? L[N.length - 1][0] : u.dist;
    return N.length;
  }
  /** Lo automático que depende del mundo. Se llama al cargar y cuando cambia un ajuste. */
  function auTodo(que) {
    const w = ed3.world;
    if (que !== "arb") {
      if (w.__cr === void 0) cxTallar();
      auPintar();
      w.__jp = "x";
      if (w.__cr && !w.__crV) w.__crV = true, rlVista(null), rlApoyos();
      rlTodo();
    }
  }
  /** ¿Ese árbol del generador ya está reemplazado por uno de la biblioteca? */
  function auTapa(x, z) {
    if (!ed3.au.arb || !ed3.world.__esc) return false;
    const D = ceMapa(), d = D.D[Math.max(0, Math.min(D.nz - 1, Math.round((z - D.z0) / D.c))) * D.nx + Math.max(0, Math.min(D.nx - 1, Math.round((x - D.x0) / D.c)))];
    return d <= (ed3.au.hasta ?? ed3.au.dist);
  }
  function auCambia(k, v) {
    const n = ed3.items.length;
    ed3Do(() => {
      ed3.au = { ...ed3.au, [k]: v };
      if (k === "arb" || k === "esp" || k === "dist") auArboles();
      else auTodo("tex");
    });
    if (k === "arb" || k === "dist") ed3Auto(), ed3Obst();
    if (k === "arb") ed3Msg(v ? auArb().length + " árboles ubicados según la foto." : "Volvieron los árboles del generador.");
    else if (k === "esp") ed3Msg("Especies cambiadas.");
    else ed3Msg(k === "tex" && !v ? "Queda solo la foto satelital." : "Texturas actualizadas.");
  }
