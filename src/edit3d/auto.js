  // src/edit3d/auto.js
  // Lo que se arma solo a partir del trazado y de la foto: cinta de asfalto por tramos, cruces de caminos, texturas del terreno
  // según la foto y la distancia al camino, y árboles. La pintura automática va en w.__au, una copia del mapa de pintura
  // que rlTodo usa de base: lo que se pinta a mano queda siempre encima.
  var AU_DEF = { tex: false, arb: false, cerca: 14, media: 60, tinte: 0.7, pasto: "gramilla", dist: 150, esp: "forma", cos: true, cosD: 14, cosP: 26 };
  ed3.au = { ...AU_DEF };
  // texturas automáticas: las mismas de la paleta, pero con el color de la foto. No aparecen en la lista para pintar.
  // [textura, veces más grande]
  var AU_TEX = {
    gramilla: ["p_gramilla", 1], foto: ["p_foto", 1], tierra: ["p_tierra", 1.6], hojas: ["p_hojas", 1.4], roca: ["p_roca", 1],
    campo: ["p_campo", 1], pradera: ["p_pradera", 1], ralo: ["p_ralo", 1], matas: ["p_matas", 1], roca2: ["p_rocosa2", 1], campo2: ["p_rocosa", 1],
    lpasto: ["p_monte_pasto", 1], lmonte: ["p_monte_serrano", 1], lbosque: ["p_monte_bosque", 1], lralo: ["p_ralo", 3], lroca: ["p_rocosa2", 1.3], lcampo: ["p_rocosa", 1.3]
  };
  for (const k in AU_TEX) Object.defineProperty(ED3_PAL, "@" + k, { enumerable: false, value: { ...ED3_PAL[AU_TEX[k][0]], metros: ED3_PAL[AU_TEX[k][0]].metros * AU_TEX[k][1], foto: true, arch: "auto_" + k, ...(/^p_rocosa/.test(AU_TEX[k][0]) ? { cro: 0.35 } : {}) } });
  // la de «Rocas según la foto»: color de la foto, pero cuenta como pintada a mano (agarre de roca y sin pasto encima)
  Object.defineProperty(ED3_PAL, "@rocafoto", { enumerable: false, value: { ...ED3_PAL.p_roca, foto: true, mano: true, arch: "roca_foto" } });
  // la de los costados del camino con desnivel: automática, pero con su propio color y agarre de roca
  Object.defineProperty(ED3_PAL, "@costado", { enumerable: false, value: { ...ED3_PAL.p_costado, arch: "costado" } });
  Object.defineProperty(ED3_PAL, "@banquina", { enumerable: false, value: { ...ED3_PAL.p_ripio, arch: "banquina", banq: true, col: [167, 137, 108] } });
  // la de los cruces es la misma, pero la pista no la toma como borde propio
  Object.defineProperty(ED3_PAL, "@banquina2", { enumerable: false, value: { ...ED3_PAL["@banquina"], arch: "banquina2", banq: false } });
  // por clase de suelo: cerca, a media distancia y lejos (mosaicos cada vez más grandes)
  var AU_CLASE = { verde: ["@gramilla", "@pradera", "@lpasto"], seco: ["@gramilla", "@campo", "@lpasto"], ralo: ["@tierra", "@ralo", "@lralo"], bosque: ["@hojas", "@matas", "@lbosque"], roca: ["@roca", "@roca2", "@lroca"], pedregal: ["@gramilla", "@campo2", "@lcampo"], monte: ["@gramilla", "@matas", "@lmonte"] };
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
  /** ¿El cruce S pasa por encima de la pista en su punto k? El asfalto le gana al ripio; a otro asfalto, no. */
  var cxGana = (S, k) => {
    const P = ed3.world.road && ed3.world.road.sup;
    return S.sup === "asfalto" && (!P || P.ids[P.ix[k]] === "r");
  };
  /** Desvío: un asfalto dibujado desde el lugar donde la pista cambia entre asfalto y ripio es la continuación de ese asfalto.
      Devuelve por dónde entra (con la misma dirección que traía) o null si es un cruce común. */
  function cxDesvio(C, p) {
    const rd = ed3.world.road, P = rd && rd.sup;
    if (C.sup !== "asfalto" || !P) return null;
    const e = ed3Cerca(p[0][0], p[0][1]);
    if (!e) return null;
    let kN = -1, bd = 90 / rd.ds;
    for (let k = 1; k < rd.n; k++) if (P.ids[P.ix[k]] === "r" !== (P.ids[P.ix[k - 1]] === "r") && Math.abs(k - e.k) < bd) bd = Math.abs(k - e.k), kN = k;
    if (kN < 0) return null;
    // dir 1: el asfalto venía por la pista y sigue de largo; -1: viene de otro lado y la pista se le suma
    const dir = P.ids[P.ix[kN - 1]] !== "r" ? 1 : -1, id = P.ids[P.ix[dir > 0 ? kN - 1 : kN]], en = (m) => Math.max(0, Math.min(rd.n - 1, kN + Math.round(dir * m / rd.ds))), pt = (m) => [rd.x[en(m)], rd.z[en(m)]], a = pt(-7), o = pt(-2), tx = o[0] - a[0], tz = o[1] - a[1], l = Math.hypot(tx, tz) || 1;
    const q = p.slice(1).filter((c) => ((c[0] - o[0]) * tx + (c[1] - o[1]) * tz) / l > 10 || Math.hypot(c[0] - o[0], c[1] - o[1]) > 60);
    if (!q.length || ((q[0][0] - o[0]) * tx + (q[0][1] - o[1]) * tz) / l < 0.35 * Math.hypot(q[0][0] - o[0], q[0][1] - o[1])) return null;
    // sale en la misma dirección que traía la pista y dobla de a poco hacia el primer punto dibujado (Bézier)
    const L = Math.hypot(q[0][0] - o[0], q[0][1] - o[1]), u = q[1] || q[0], vx = q[1] ? u[0] - o[0] : q[0][0] - o[0], vz = q[1] ? u[1] - o[1] : q[0][1] - o[1], vl = Math.hypot(vx, vz) || 1, h = 0.38 * L, c1 = [o[0] + tx / l * h, o[1] + tz / l * h], c2 = [q[0][0] - vx / vl * h, q[0][1] - vz / vl * h], g = [];
    for (let i = 1, n = Math.max(2, Math.min(14, Math.round(L / 11))); i < n; i++) {
      const t = i / n, e = 1 - t;
      g.push([0, 1].map((j) => e * e * e * o[j] + 3 * e * e * t * c1[j] + 3 * e * t * t * c2[j] + t * t * t * q[0][j]));
    }
    return { p: [pt(-26), pt(-14), pt(-8), o, ...g, ...q], ini: o, s0: en(-2) * rd.ds, dir, id };
  }
  /** Eje y altura de cada cruce. Sobre la pista manda la altura de la pista; de ahí sale en rampa hasta el terreno. */
  function cxPerfil(C) {
    const w = ed3.world, b = w.bounds, rd = w.road, hw = rd ? rd.halfWidth : 0, H = w.heightNoMicro, asf = C.sup === "asfalto";
    const D = cxDesvio(C, C.p) || cxDesvio(C, [...C.p].reverse());
    let P = riCurva(D ? D.p : C.p);
    if (D) {
      // la curva se calcula con un pedazo de pista atrás, para salir derecho; ese pedazo no se dibuja
      let k0 = 0, bd = 1e9;
      for (let i = 0; i < Math.min(P.length, 60); i++) {
        const d = Math.hypot(P[i][0] - D.ini[0], P[i][1] - D.ini[1]);
        if (d < bd) bd = d, k0 = i;
      }
      P = P.slice(k0);
      C = { ...C, an: 2 * hw };
    }
    P = P.filter((q) => q[0] > b.xMin + 2 && q[0] < b.xMax - 2 && q[1] > b.zMin + 2 && q[1] < b.zMax - 2);
    const n = P.length, m = C.an / 2;
    if (n < 4) return null;
    const S = { ...C, n, desvio: !!D, s0: D ? D.s0 : 0, dir: D ? D.dir : 1, id: D ? D.id : "c_pav_gastado", x: new Float32Array(n), z: new Float32Array(n), tx: new Float32Array(n), tz: new Float32Array(n), y: new Float32Array(n), d: new Float32Array(n).fill(99) }, fijo = new Uint8Array(n), E = hw + (rd && rd.sup ? 7.5 : (rd ? rd.shoulder || 0 : 0) + 2.5), y0 = rd && (w.__ry0 || rd.y);
    for (let i = 0; i < n; i++) {
      const a = P[Math.max(0, i - 2)], c = P[Math.min(n - 1, i + 2)], l = Math.hypot(c[0] - a[0], c[1] - a[1]) || 1, e = rd && ed3Cerca(P[i][0], P[i][1]);
      S.x[i] = P[i][0], S.z[i] = P[i][1], S.tx[i] = (c[0] - a[0]) / l, S.tz[i] = (c[1] - a[1]) / l;
      if (e) S.d[i] = e.d;
      S.y[i] = H(P[i][0], P[i][1]);
      // 1: pista; 2: banquina y cuneta de la pista (se rellena entre un lado y el otro)
      fijo[i] = S.d[i] <= hw + (D ? m + 0.5 : 0.3) ? 1 : S.d[i] < E + (D ? m : 0) ? 2 : 0;
      if (fijo[i] === 1 && (D || cxGana(S, e.k))) S.y[i] = y0[e.k];
      // el borde del asfalto tiene un escalón: el cruce llega a ras de la cinta
      else if (fijo[i] === 1 && S.d[i] > hw - 0.3 && i) S.y[i] = fijo[i - 1] === 1 ? S.y[i - 1] : S.y[i];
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
    const y = Float32Array.from(S.y), V = asf ? 14 : 6;
    for (let v = 0; v < 3; v++) {
      const A = new Float64Array(n + 1);
      for (let i = 0; i < n; i++) A[i + 1] = A[i] + y[i];
      for (let i = 0; i < n; i++) if (fijo[i] !== 1) {
        const q = Math.min(V, i, n - 1 - i);
        y[i] = (A[i + q + 1] - A[i - q]) / (2 * q + 1);
      }
    }
    for (let v = 0; v < 2; v++) for (let q = 1; q < n; q++) {
      const i = v ? n - 1 - q : q, a = v ? i + 1 : i - 1;
      if (fijo[i] !== 1 && (S.d[i] < 60 || asf)) y[i] = Math.max(y[a] - 0.16, Math.min(y[a] + 0.16, y[i]));
    }
    S.y = y;
    return S;
  }
  /** Asfalto de un cruce más cercano a un punto: { S, k, d } o null. */
  function cxEn(x, z) {
    const w = ed3.world, L = (w.__cxS || []).filter((S) => S.sup === "asfalto");
    if (!L.length) return null;
    if (!w.__cxI || w.__cxI.L !== w.__cxS) {
      const I = w.__cxI = { L: w.__cxS, m: /* @__PURE__ */ new Map() };
      for (const S of L) for (let k = 0; k < S.n; k++) {
        const q = Math.floor(S.x[k] / 8) + ":" + Math.floor(S.z[k] / 8);
        I.m.has(q) ? I.m.get(q).push([S, k]) : I.m.set(q, [[S, k]]);
      }
    }
    let bd = 1e9, o = null;
    const a = Math.floor(x / 8), c = Math.floor(z / 8);
    for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) for (const q of w.__cxI.m.get(a + i + ":" + (c + j)) || []) {
      const d = (q[0].x[q[1]] - x) ** 2 + (q[0].z[q[1]] - z) ** 2;
      if (d < bd) bd = d, o = q;
    }
    if (!o) return null;
    const [S, k] = o, dx = x - S.x[k], dz = z - S.z[k], al = dx * S.tx[k] + dz * S.tz[k], f = Math.max(0, Math.min(S.n - 1, k + al));
    return { S, k, d: Math.hypot(-dx * S.tz[k] + dz * S.tx[k], k + al - f) };
  }
  /** ¿Ese punto de la pista queda debajo del asfalto que le pasa por encima? */
  function cxTapa(x, z, margen = 0.25) {
    const e = cxEn(x, z);
    if (!e || e.d > e.S.an / 2 - margen) return false;
    const c = ed3.world.road && ed3Cerca(x, z);
    return !c || cxGana(e.S, c.k);
  }
  /** Cinta de un cruce de asfalto. Filas cada "paso" metros; la textura sigue la numeración de la pista, así empalma con ella.
      fn(x, z, borde, gana) da la altura. Devuelve posiciones, uv, opacidad, caras y a qué tramo de textura va cada cara. */
  function cxCinta(S, largo, paso, fn) {
    const rd = ed3.world.road, hw = rd ? rd.halfWidth : 0, m = S.an / 2, A = m + CM_BORDE, q = Math.max(2, Math.round(largo / paso)), ps = largo / q, nl = Math.max(4, Math.round(2 * m / 0.66)), O = [-A, -m - 0.24, ...Array.from({ length: nl + 1 }, (_2, i) => (i / nl * 2 - 1) * (m - 0.02)), m + 0.24, A], N = O.length, B = { P: [], V: [], C: [], F: [], T: [] };
    const s1 = S.s0 + S.dir * (S.n - 1), n0 = S.dir > 0 ? Math.ceil(S.s0 / ps) : Math.floor(S.s0 / ps), n1 = S.dir > 0 ? Math.floor(s1 / ps) : Math.ceil(s1 / ps);
    let ant = null;
    for (let i = n0; S.dir > 0 ? i <= n1 : i >= n1; i += S.dir) {
      const f = Math.max(0, Math.min(S.n - 1.001, (i * ps - S.s0) * S.dir)), k = Math.floor(f), u = f - k, x = S.x[k] + (S.x[k + 1] - S.x[k]) * u, z = S.z[k] + (S.z[k + 1] - S.z[k]) * u, tx = S.tx[k], tz = S.tz[k], fila = O.map((o) => {
        const X = x - tz * o, Z = z + tx * o, c = rd && ed3Cerca(X, Z), g = !c || cxGana(S, c.k) || S.desvio && f < 5;
        return [X, fn(X, Z, Math.abs(o) > m + 0.5, g && !!c && c.d < hw + 1.5), Z, (1 - rlSS(m + 0.3, A - 0.02, Math.abs(o))) * (g ? 1 : rlSS(hw - 0.15, hw + 0.25, c.d))];
      });
      if (ant) {
        const t = Math.floor(Math.min(i, i - S.dir) / q), b = B.P.length / 3;
        for (const [fl, e] of [[ant, i - S.dir], [fila, i]]) fl.forEach((v, j) => {
          B.P.push(v[0], v[1], v[2]), B.C.push(v[3]);
          const o = (O[j] / A + 1) / 2;
          B.V.push(S.dir > 0 ? o : 1 - o, e / q - t);
        });
        for (let j = 1; j < N; j++) if (Math.max(ant[j - 1][3], ant[j][3], fila[j - 1][3], fila[j][3]) > 0 || j === 1 || j === N - 1) B.F.push([b + j - 1, b + j, b + N + j, b + N + j - 1]), B.T.push(cmOrden[(t % cmOrden.length + cmOrden.length) % cmOrden.length]);
      }
      ant = fila;
    }
    return B;
  }
  /** Cintas de asfalto de los cruces en la vista 3D. */
  async function cxCintas() {
    const w = ed3.world, L = w && ed3.g ? (w.__cxS || []).filter((S) => S.sup === "asfalto") : [], tk = ed3.cxTk = (ed3.cxTk || 0) + 1, r = w && w.road, st = r ? Math.max(1, Math.round((r.length > 7e3 ? 1 : 0.5) / r.ds)) : 1, N = [];
    for (const S of L) {
      const t = await cmTiras(S.id, 1024, S.an / 2), G = r ? Math.max(4, Math.round(t.largo / (r.ds * st))) * st * r.ds : t.largo;
      if (tk !== ed3.cxTk || ed3.world !== w || !ed3.g) return N.forEach((q) => (q.geometry.dispose(), q.material.dispose()));
      const B = cxCinta(S, G, 0.7, (x, z) => ed3H(x, z) + 0.045);
      cmMapas(t).forEach((mp, i) => {
        const I = [];
        B.F.forEach((f, k) => B.T[k] === i && I.push(f[0], f[1], f[3], f[1], f[2], f[3]));
        if (!I.length) return;
        const g = new BufferGeometry(), C = new Float32Array(B.C.length * 4).fill(1);
        B.C.forEach((v, k) => C[k * 4 + 3] = v);
        g.setAttribute("position", new BufferAttribute(new Float32Array(B.P), 3)), g.setAttribute("uv", new BufferAttribute(new Float32Array(B.V), 2)), g.setAttribute("color", new BufferAttribute(C, 4)), g.setIndex(I), g.computeVertexNormals();
        const q = new Mesh(g, new MeshStandardMaterial({ map: mp, roughness: 1, vertexColors: true, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -6, polygonOffsetUnits: -24, side: DoubleSide }));
        q.receiveShadow = true, q.renderOrder = 5;
        N.push(q);
      });
    }
    for (const m of ed3.cxMs || []) m.removeFromParent(), m.geometry.dispose(), m.material.dispose();
    ed3.cxMs = N;
    N.forEach((q) => ed3.g.add(q));
  }
  /** Las mismas cintas para RBR: una malla por cruce, con las texturas de pista. ds: paso de las filas de la pista exportada. */
  async function cxExport(files, J, ds, hf) {
    const L = (ed3.world.__cxS || []).filter((S) => S.sup === "asfalto"), R = expR3, O = [];
    for (const S of L) {
      const tira = await cmExport(files, S.an / 2, S.id), G = Math.max(2, Math.round(tira.metros / ds)) * ds;
      const B = cxCinta(S, G, 0.75, (x, z, borde, sobre) => hf(x, z) + (borde ? -0.06 : sobre ? 0.045 : 0.02)), v = [];
      for (let i = 0; i < B.P.length; i += 3) v.push(R(B.P[i]), R(-B.P[i + 2]), R(B.P[i + 1]));
      if (B.F.length) O.push({ v, f: B.F.flat(), uv: B.V.map((q) => +q.toFixed(4)), t: B.T, tira });
      await expYield();
    }
    if (!O.length) return 0;
    J.ramales = "ramales.json";
    files.push({ name: J.ramales, data: new TextEncoder().encode(JSON.stringify(O)) });
    return O.length;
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
      fn(i, j, Math.hypot(la, Math.max(0, Math.abs(k + al - f) - 0.01)), S.y[e] + (S.y[e + 1] - S.y[e]) * (f - e), x, z, k + al);
    }
  }
  /** Talla los cruces en su propia grilla (w.__cr). Se hace una vez por mundo, sobre el terreno sin editar. */
  function cxTallar() {
    const w = ed3.world, L = cxLista();
    w.__cr = null, w.__cxS = [], w.__cxC = [], w.__cxI = null;
    if (!L.length || !w.__esc) return;
    const f0 = w.__esc.f, b = w.bounds, rd = w.road, hw = rd ? rd.halfWidth : 0, H = w.heightNoMicro, G = /* @__PURE__ */ new Map();
    w.__esc.f = null;
    for (const C of L) {
      const S = cxPerfil(C);
      if (!S) continue;
      const m = S.an / 2, asf = S.sup === "asfalto", wv = CA_DEF.wl / 2;
      cxZona(S, m + (asf ? 13 : 9), RL_D, b.xMin, b.zMin, Math.floor((b.xMax - b.xMin) / RL_D) + 1, Math.floor((b.zMax - b.zMin) / RL_D) + 1, (i, j, d, y, x, z, al) => {
        const c = rd && ed3Cerca(x, z), g = c && cxGana(S, c.k);
        if (S.desvio && al < 0) return;
        if (c && c.d <= hw && !g) return;
        // el asfalto lleva su perfil; cerca de la pista no hay cuneta, porque los dos caminos se juntan
        const h = H(x, z), cu = asf ? c ? rlSS(hw + 3, hw + 9, c.d) : 1 : 0, t = y - (asf ? caPerfil(d, m, CA_DEF.cr, CA_DEF.dl * cu, wv) : 0.03 * Math.min(d, m)), D1 = m + (asf ? CA_BAN + 0.2 + (2 * wv + 0.1) * cu : 0.5), fu = c ? rlSS(hw, hw + 3, c.d) : 1, an = Math.max(1.6, Math.min(8, 1.8 * Math.abs(t - h)));
        const v0 = 1 - rlSS(D1, D1 + an, d), v1 = 1 - rlSS(m + 0.1, m + 1.8, d), v = (t - h) * (v1 + (v0 - v1) * fu) * (c && !g ? rlSS(hw, hw + 0.4, c.d) : 1), o = rlCelda(G, i, j);
        // donde se tocan dos cruces gana el que más mueve
        if (Math.abs(v) > Math.abs(o)) rlSuma(G, i, j, v - o);
      });
      for (let k = 0; k < S.n; k += Math.max(1, Math.round(m * 0.6))) w.__cxC.push({ x: S.x[k], z: S.z[k], r: m + (asf ? 2.4 : 1.2), q: "todo" });
      w.__cxS.push(S);
    }
    w.__cr = G.size ? G : null;
    w.__esc.f = G.size ? ed3DeltaO : f0;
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
    // alrededor de la roca, campo con rocas sueltas: así la zona rocosa no termina de golpe
    const ro = rfBorra(Float32Array.from(K, (k) => k === id("roca") ? 1 : 0), nx, nz, 22 / C);
    for (let p = 0; p < K.length; p++) if (ro[p] > 0.12 && K[p] !== id("roca") && K[p] !== id("bosque") && K[p] !== id("monte")) K[p] = id("pedregal");
    return { K, C, nx, nz, N };
  }
  function auPintar() {
    const w = ed3.world, rd = w.road, sup = rd && rd.sup, A = ed3.au;
    w.__au = null, w.__co = null;
    if (!A.tex && !sup && !(w.__cxS || []).length && !(A.cos && rd)) return;
    const M = ptMapa(), a = new Uint8Array(M.a.length), hw = rd ? rd.halfWidth : 0, b = w.bounds;
    if (A.tex) {
      const Q = auClases(), D = Q && ceMapa();
      if (Q) {
        const T = Q.N.map((k) => AU_CLASE[k].map((r) => ptId(r === "@gramilla" && A.pasto === "foto" ? "@foto" : r)));
        // ruido precalculado: los bordes entre clases y entre distancias salen irregulares
        const n = 256, n1 = suRuido(n, 16, 907, 4), n2 = suRuido(n, 16, 911, 4), ce = M.c;
        for (let j = 0; j < M.nz; j++) for (let i = 0; i < M.nx; i++) {
          const x = M.x0 + (i + 0.5) * ce, z = M.z0 + (j + 0.5) * ce, r = ((z * 2.7 | 0) & 255) * n + ((x * 2.7 | 0) & 255), r2 = ((z * 0.83 | 0) & 255) * n + ((x * 0.83 | 0) & 255), u = n1[r] - 0.5, v = n2[r2] - 0.5;
          const ci = Math.max(0, Math.min(Q.nx - 1, Math.round((x - b.xMin + u * 7 + v * 5) / Q.C))), cj = Math.max(0, Math.min(Q.nz - 1, Math.round((z - b.zMin + v * 7 - u * 5) / Q.C))), t = T[Q.K[cj * Q.nx + ci]];
          // distancia al camino
          const fx = Math.min(D.nx - 1.001, (x - D.x0) / D.c), fz = Math.min(D.nz - 1.001, (z - D.z0) / D.c), p = Math.floor(fx), q = Math.floor(fz), f = fx - p, g = fz - q, o = q * D.nx + p;
          let d = (D.D[o] * (1 - f) + D.D[o + 1] * f) * (1 - g) + (D.D[o + D.nx] * (1 - f) + D.D[o + D.nx + 1] * f) * g;
          // cerca del camino la distancia se mide de verdad: en tramos largos la grilla de distancias tiene cuadros de hasta 30 m.
          // El margen crece con el cuadro de pintura, para que el pasto no se meta en la pista
          if (d < hw + 3 + 1.5 * D.c) {
            const c = ed3Cerca(x, z);
            if (c && c.d < hw + 0.5 + Math.max(0, M.c - 0.5) * 0.7) continue;
            d = c ? c.d : Math.max(d, 24);
          }
          const k1 = rlSS(A.cerca * 0.65, A.cerca * 1.5, d + v * A.cerca * 0.9), k2 = rlSS(A.media * 0.75, A.media * 1.35, d + v * A.media * 0.5), k = (j * M.nx + i) * 4, m = Math.round(255 * (k2 > 0 ? k2 : k1)), i1 = k2 > 0 ? t[1] : t[0], i2 = k2 > 0 ? t[2] : t[1];
          if (i1 === i2) a[k] = i1, a[k + 1] = 255;
          else a[k] = i1, a[k + 1] = 255 - m, a[k + 2] = i2, a[k + 3] = m;
        }
      }
    }
    // cruces: tierra a los costados y la superficie elegida
    for (const S of w.__cxS || []) {
      const m = S.an / 2, asf = S.sup === "asfalto", i1 = ptId({ asfalto: "p_asfalto", ripio: "p_ripio", tierra: "p_tierra" }[S.sup]), i2 = ptId(asf ? "@banquina2" : "p_tierra"), bq = asf ? CA_BAN : 0.3;
      cxZona(S, m + bq + 2.2, M.c, M.x0 + M.c / 2, M.z0 + M.c / 2, M.nx, M.nz, (i, j, d, y, x, z, al) => {
        if (S.desvio && al < 0) return;
        const c = rd && ed3Cerca(x, z), g = c && cxGana(S, c.k), e = c ? rlSS(hw + 0.1, hw + 0.7, c.d) : 1, r = (rlFbm(x * 0.7, z * 0.7, 41) - 0.5) * (asf ? 0.6 : 1.1), o = (j * M.nx + i) * 4;
        const t = Math.round(255 * e * (1 - rlSS(m + bq, m + bq + 1.3, d + r)));
        t > 0 && ptPon(a, o, i2, t);
        const v = Math.round(255 * (g ? 1 : e) * (1 - rlSS(m - 0.35, m + (asf ? 0.1 : 0.5), d + (asf ? 0 : r))));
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
          // entre dos texeles de pista el peso se interpola: la cinta se pinta apenas más ancha y la recorta su propia malla
          // el pavimento de todo el tramo lo pone «Pista de todo el tramo»: así se puede cambiar desde el editor
          if (c.d < hw + 0.5 && !ids[sup.ix[c.k]]) continue;
          if (c.d < hw + 0.5) a[o * 4] = ids[sup.ix[c.k]], a[o * 4 + 1] = 255, a[o * 4 + 2] = a[o * 4 + 3] = 0;
          else {
            const v = Math.round(235 * (1 - rlSS(hw + CA_BAN - 0.5, hw + CA_BAN + 0.8, c.d + (rlFbm(x * 0.8, z * 0.8, 43) - 0.5) * 1.2)));
            v > 0 && ptPon(a, o * 4, rp, v);
          }
        }
      }
    }
    w.__au = a;
    coZona(null);
  }
  /** Costados del camino con desnivel (cortes, taludes): tierra con rocas donde el terreno es empinado y se aparta de la altura de
      la pista. Va en la pintura automática. caja = zona a rehacer (null = todo); w.__co guarda lo que había abajo. Devuelve si cambió algo. */
  function coZona(caja) {
    const w = ed3.world, a = w.__au, rd = w.road, A = ed3.au, M = w.__pt;
    if (!a || !rd || !M || !A.cos && !w.__co) return false;
    const V = new Uint32Array(a.buffer), P = new Uint32Array(M.a.buffer), co = w.__co = w.__co || /* @__PURE__ */ new Map(), b = w.bounds, H = w.heightNoMicro, hw = rd.halfWidth, D = A.cosD, m = hw + 0.4 + Math.max(0, M.c - 0.5) * 0.7, E = hw + D, c = caja || [b.xMin, b.xMax, b.zMin, b.zMax], g1 = Math.tan(A.cosP * Math.PI / 180), g2 = Math.tan(Math.min(80, A.cosP + 12) * Math.PI / 180);
    const antes = /* @__PURE__ */ new Map(), pon = (o, v) => {
      antes.has(o) || antes.set(o, V[o]);
      V[o] = v;
    };
    for (const [o, v] of co) {
      const x = M.x0 + (o % M.nx + 0.5) * M.c, z = M.z0 + (Math.floor(o / M.nx) + 0.5) * M.c;
      if (caja && (x < c[0] || x > c[1] || z < c[2] || z > c[3])) continue;
      pon(o, v), co.delete(o);
    }
    if (A.cos) {
      const id = ptId("@costado"), ya = /* @__PURE__ */ new Set(), fija = M.refs.map((r) => !!r && !(ED3_PAL[r] || {}).foto), st = Math.max(1, Math.round(3 / rd.ds)), R = E + 2;
      for (let k = 0; id && k < rd.n; k += st) {
        const X = rd.x[k], Z = rd.z[k];
        if (X < c[0] - R || X > c[1] + R || Z < c[2] - R || Z > c[3] + R) continue;
        const i0 = Math.max(1, Math.ceil((Math.max(c[0], X - R) - M.x0) / M.c - 0.5)), i1 = Math.min(M.nx - 2, Math.floor((Math.min(c[1], X + R) - M.x0) / M.c - 0.5)), j0 = Math.max(1, Math.ceil((Math.max(c[2], Z - R) - M.z0) / M.c - 0.5)), j1 = Math.min(M.nz - 2, Math.floor((Math.min(c[3], Z + R) - M.z0) / M.c - 0.5));
        for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
          const o = j * M.nx + i;
          if (ya.has(o)) continue;
          ya.add(o);
          const x = M.x0 + (i + 0.5) * M.c, z = M.z0 + (j + 0.5) * M.c, q = ed3Cerca(x, z);
          if (!q || q.d < m || q.d > E) continue;
          const h = H(x, z), al = rlSS(0.5, 1.2, Math.abs(h - rd.y[q.k]));
          if (!al) continue;
          const p = Math.hypot(H(x + 0.8, z) - H(x - 0.8, z), H(x, z + 0.8) - H(x, z - 0.8)) / 1.6, n = rlFbm(x * 0.35, z * 0.35, 53) - 0.5;
          // asfalto, banquina y cruces no se tapan
          if (p < g1 * 0.75 || a[o * 4 + 1] > 40 && fija[a[o * 4]] || a[o * 4 + 3] > 40 && fija[a[o * 4 + 2]]) continue;
          const v = Math.round(255 * al * rlSS(g1, g2, p * (1 + n * 0.5)) * rlSS(m, m + 0.8, q.d) * (1 - rlSS(E - 0.35 * D, E, q.d + n * 3)));
          if (v < 8) continue;
          co.set(o, V[o]), antes.has(o) || antes.set(o, V[o]);
          ptPon(a, o * 4, id, v);
        }
      }
    }
    // lo que está a la vista cambia solo donde no hay nada pintado a mano
    let hay = false;
    for (const [o, v] of antes) if (V[o] !== v) hay = true, P[o] === v && (P[o] = V[o]);
    return hay;
  }
  var coTodo = () => coZona(null);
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
      else if (/^cos/.test(k)) coZona(null), ed3.world.__jp = "x", rlTodo();
      else auTodo("tex");
    });
    if (k === "arb" || k === "dist") ed3Auto(), ed3Obst();
    if (k === "arb") ed3Msg(v ? auArb().length + " árboles ubicados según la foto." : "Volvieron los árboles del generador.");
    else if (k === "esp") ed3Msg("Especies cambiadas.");
    else if (k === "cos" && v && !(ed3.world.__co || []).size) ed3Msg("En este tramo no hay costados con esa pendiente.");
    else ed3Msg(k === "tex" && !v ? "Queda solo la foto satelital." : "Texturas actualizadas.");
  }
