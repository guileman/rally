  // ---------------------------------------------------------------------------------------------------------------
  // Ondulado del ripio (serrucho): ondas cruzadas al camino. En la grilla de relieve (0,5 m) no entran, así que ahí solo
  // se guarda el ALTO pintado en cada lugar (w.__on); la onda se calcula exacta en cada punto con el avance por el eje.
  // ---------------------------------------------------------------------------------------------------------------
  // 1 = se está armando el terreno común: queda apenas más abajo y la onda la dibuja una malla fina aparte
  var ON_TERR = 0;
  /** Avance por el eje (m) y distancia al costado, continuos también en las curvas. */
  function ondaAv(x, z) {
    const c = ed3Cerca(x, z), r = ed3.world.road;
    if (!c) return null;
    const st = Math.max(1, Math.round(1 / r.ds)), T = (k) => {
      const a = Math.max(0, k - 1), b = Math.min(r.n - 1, k + 1), l = Math.hypot(r.x[b] - r.x[a], r.z[b] - r.z[a]) || 1, tx = (r.x[b] - r.x[a]) / l, tz = (r.z[b] - r.z[a]) / l, dx = x - r.x[k], dz = z - r.z[k];
      return [dx * tx + dz * tz, dz * tx - dx * tz];
    };
    const [a, l] = T(c.k), k2 = Math.max(0, Math.min(r.n - 1, c.k + (a < 0 ? -st : st)));
    if (k2 === c.k) return [c.k * r.ds + a, l];
    const b = Math.abs(T(k2)[0]), u = Math.abs(a) / (Math.abs(a) + b || 1);
    return [(c.k + (k2 - c.k) * u) * r.ds, l];
  }
  /** Altura de la onda en un punto (suma sobre el terreno). */
  function rlOnda(x, z) {
    const O = ed3.world && ed3.world.__on;
    if (!O || !O.size) return 0;
    let y = 0, v = null;
    for (const L of O.values()) {
      const a = rlLee(L.G, x, z);
      if (a < 1e-4) continue;
      if (ON_TERR) {
        y -= 0.6 * a + 0.05 * Math.min(1, a / 0.01);
        continue;
      }
      v = v || ondaAv(x, z);
      if (!v) return y;
      const [s, l] = v, f = s / L.l + L.i * 0.9 * (rlRuido(s / (5 * L.l) + 11, l / 2.5 + 50, 7) - 0.5);
      y += a / 2 * (1 - 0.6 * L.i * rlRuido(s / (4 * L.l) + 31, l / 3 + 50, 8)) * Math.sin(f * 6.283185);
    }
    return y;
  }
  /** Lo que se suma a la altura del mundo: relieve esculpido más ondulado. */
  var ed3DeltaO = (x, z) => ed3Delta(x, z) + rlOnda(x, z);
  /** Un golpe de la brocha. Entre pasadas queda el alto mayor; donde se pinta otra separación, manda la última. */
  function rlOndaPunto(T, st, x, z) {
    const w = ed3.world, b = w.bounds, rd = w.road, hw = rd ? rd.halfWidth : 0, O = w.__on = w.__on || /* @__PURE__ */ new Map(), c0 = ed3Cerca(x, z);
    if (!c0 || c0.d > hw + T.r + 1) return null;
    let L = null;
    if (T.o !== "q") {
      const k = T.l + "|" + T.i;
      L = O.get(k);
      L || O.set(k, L = { l: T.l, i: T.i, G: /* @__PURE__ */ new Map() });
    }
    const i0 = Math.max(1, Math.floor((x - T.r - b.xMin) / RL_D)), i1 = Math.min((b.xMax - b.xMin) / RL_D - 1, Math.ceil((x + T.r - b.xMin) / RL_D)), j0 = Math.max(1, Math.floor((z - T.r - b.zMin) / RL_D)), j1 = Math.min((b.zMax - b.zMin) / RL_D - 1, Math.ceil((z + T.r - b.zMin) / RL_D)), ex = T.d === "a" ? 0.8 : 0;
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const px = b.xMin + i * RL_D, pz = b.zMin + j * RL_D, u = Math.hypot(px - x, pz - z) / T.r;
      if (u >= 1) continue;
      const c = ed3Cerca(px, pz), k = j * 65536 + i, q = c ? (1 - rlSS(0.6, 1, u)) * (L ? 1 - rlSS(hw - 0.2 + ex, hw + 0.5 + ex, c.d) : 1) : 0, o = st.get(k) || 0;
      if (q <= o) continue;
      st.set(k, q);
      for (const M of O.values()) {
        const a = rlCelda(M.G, i, j);
        if (M === L) T.h * q > a && rlSuma(M.G, i, j, T.h * q - a);
        else if (a) rlSuma(M.G, i, j, -a * (q - o) / (1 - o));
      }
    }
    return [x - T.r, x + T.r, z - T.r, z + T.r];
  }
  /** Menor separación entre ondas en un pedazo del eje, de s0 a s1 (0 = no hay ondas). */
  function ondaEn(s0, s1) {
    const w = ed3.world, O = w && w.__on, r = w && w.road;
    if (!O || !O.size || !r) return 0;
    let m = 0;
    for (const s of [s0, (s0 + s1) / 2, s1]) {
      const k = Math.max(0, Math.min(r.n - 2, Math.round(s / r.ds))), l = Math.hypot(r.x[k + 1] - r.x[k], r.z[k + 1] - r.z[k]) || 1, nx = -(r.z[k + 1] - r.z[k]) / l, nz = (r.x[k + 1] - r.x[k]) / l;
      for (const q of [0, -0.45, 0.45, -0.9, 0.9]) for (const L of O.values()) if ((!m || L.l < m) && rlLee(L.G, r.x[k] + nx * q * r.halfWidth, r.z[k] + nz * q * r.halfWidth) > 2e-3) m = L.l;
    }
    return m;
  }
  /** Filas del camino exportado: las de siempre, más las que hacen falta para dibujar cada onda. */
  function ondaFilas(L, ns, M) {
    const ds = L / (ns - 1), V = Array.from({ length: ns - 1 }, (q, k) => ondaEn(k * ds, (k + 1) * ds)), n = (e) => V.map((l) => l ? Math.max(1, Math.ceil(ds / (l / e))) : 1);
    let e = 8, N = n(e);
    // en tramos muy largos, menos filas por onda (nunca menos de 5)
    while (e > 5 && N.reduce((a, b) => a + b - 1, 0) * M > 16e4) N = n(e -= 0.5);
    const S = [];
    N.forEach((m, k) => {
      for (let q = 0; q < m; q++) S.push((k + q / m) * ds);
    });
    S.push(L);
    return S;
  }
  // ---- lo que se ve: una malla fina por cada pedazo de 16 m de camino con ondas, con el mismo material del terreno
  function ondaVista(caja) {
    const w = ed3.world, r = w && w.road, S = game && game.world === w && game.scene, T = S && S.terrain;
    if (!T || !r || !T.road) return;
    const B = T.__on = T.__on || /* @__PURE__ */ new Map(), P = 16, baja = w.__onB = ondaBaja();
    if (!(w.__on && w.__on.size) && !B.size) return;
    for (let i = 0; i * P < r.length; i++) {
      const s0 = i * P, s1 = Math.min(r.length, s0 + P);
      if (caja) {
        const k = Math.min(r.n - 1, Math.round((s0 + s1) / 2 / r.ds)), R = P / 2 + r.halfWidth + 3;
        if (r.x[k] + R < caja[0] || r.x[k] - R > caja[1] || r.z[k] + R < caja[2] || r.z[k] - R > caja[3]) continue;
      }
      const o = B.get(i);
      o && (o.removeFromParent(), o.geometry.dispose(), B.delete(i));
      let l = 0;
      for (let s = s0; s < s1; s += 0.5) {
        const q = ondaEn(s, Math.min(s1, s + 0.5));
        if (q && (!l || q < l)) l = q;
      }
      if (!l) continue;
      const nf = Math.ceil((s1 - s0) / Math.min(0.25, l / 8)), A = r.halfWidth + 1.2, hay = [], nc = Math.ceil(2 * A / 0.35), W = nc + 1, n = (nf + 1) * W, pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), rod = new Float32Array(n * 2), idx = [], q4 = new Float64Array(8), e = 0.06;
      let hint = -1;
      for (let f = 0; f <= nf; f++) {
        const s = Math.min(r.n - 1.001, (s0 + (s1 - s0) * f / nf) / r.ds), k = Math.floor(s), u = s - k, a = Math.max(0, k - 1), b = Math.min(r.n - 1, k + 2), x0 = r.x[k] + (r.x[k + 1] - r.x[k]) * u, z0 = r.z[k] + (r.z[k + 1] - r.z[k]) * u;
        // dirección suavizada, para que las filas giren parejo en las curvas
        const ax = (r.x[k + 1] - r.x[a]) * (1 - u) + (r.x[b] - r.x[k]) * u, az = (r.z[k + 1] - r.z[a]) * (1 - u) + (r.z[b] - r.z[k]) * u, m = Math.hypot(ax, az) || 1;
        for (let c = 0; c < W; c++) {
          const d = -A + 2 * A * c / nc, x = x0 - az / m * d, z = z0 + ax / m * d, v = f * W + c, y = T.hFine(x, z), gx = (T.hFine(x + e, z) - y) / e, gz = (T.hFine(x, z + e) - y) / e, g = Math.hypot(gx, 1, gz);
          pos[v * 3] = x, pos[v * 3 + 1] = y + baja, pos[v * 3 + 2] = z;
          nor[v * 3] = -gx / g, nor[v * 3 + 1] = 1 / g, nor[v * 3 + 2] = -gz / g;
          // solo donde hay ondas: al costado, los bordes de la banquina los sigue dibujando el terreno común
          hay.push(ondaHay(x, z));
          T.road.queryFrom(x, z, c ? hint : -1, q4);
          hint = q4[2] >= 0 ? q4[2] : -1;
          rod[v * 2] = q4[0], rod[v * 2 + 1] = q4[1];
          if (f && c && hay[v] && hay[v - 1] && hay[v - W] && hay[v - W - 1]) idx.push(v - W - 1, v - W, v - 1, v - W, v, v - 1);
        }
      }
      if (!idx.length) continue;
      const g = new BufferGeometry();
      g.setAttribute("position", new BufferAttribute(pos, 3));
      g.setAttribute("normal", new BufferAttribute(nor, 3));
      g.setAttribute("aRoad", new BufferAttribute(rod, 2));
      g.setIndex(idx);
      g.computeBoundingSphere();
      const M = new Mesh(g, T.material);
      M.receiveShadow = true;
      M.matrixAutoUpdate = false;
      T.group.add(M);
      B.set(i, M);
    }
  }
  /** Con una cinta de pista encima, la malla baja unos centímetros para no asomar por ella. */
  var ondaBaja = () => CM[ed3.pista] || cmPintados().length ? -0.03 : 0.004;
  var ondaHay = (x, z) => {
    for (const L of ed3.world.__on.values()) if (rlLee(L.G, x, z) > 4e-3) return true;
    return false;
  };
  /** El terreno común se arma sin la onda y un poco más abajo, para que no tape a la malla fina. */
  var ondaTerr = (f, lejos) => (x, z) => {
    ON_TERR = 1;
    try {
      // el terreno de lejos sale de una grilla aparte, que no conoce las ondas: baja lo mismo para no dejar un escalón
      return f(x, z) + (lejos && ed3.world && game && game.world === ed3.world ? rlOnda(x, z) : 0);
    } finally {
      ON_TERR = 0;
    }
  };
  // ---------------------------------------------------------------------------------------------------------------
  // Insertar: el objeto elegido acompaña al cursor, ya orientado y apoyado donde va a quedar.
  // ---------------------------------------------------------------------------------------------------------------
  /** Dónde y cómo queda el objeto elegido si se toca en h. El azar se guarda: lo que se ve es lo que se coloca. */
  function ed3Coloca(h) {
    const v = ed3.fa = ed3.fa && ed3.fa.ref === ed3.ref ? ed3.fa : { ref: ed3.ref, az: Math.random(), g: 0, s: 1, dy: 0 };
    const o = ed3.lib.get(ed3.ref), c = o?.centrar && ed3Prox(h.x, h.z);
    let p = c && Math.abs(c.lat) < 14 ? ed3Punto(c.s, 0) : h;
    const fo = o?.caja && ed3.world.road && ed3Prox(p.x, p.z), le = fo ? ed3LatLinea(fo.lat) : 0;
    // un paredón puesto junto a la pista se corre hasta que no la pisa
    if (fo && Math.abs(fo.lat) < Math.abs(le)) p = ed3Punto(fo.s, le);
    return { i: -1, k: ed3.ref[0] === "_" ? "v" : "o", ref: ed3.ref, x: p.x, z: p.z, dy: v.dy, ry: (ed3Orienta(ed3.ref, p.x, p.z, v.az) ?? (o?.suelo ? v.az * 6.2832 : 0)) + v.g, s: ed3EscArco(ed3.ref) * v.s };
  }
  function ed3Fantasma(h) {
    const G = ed3.faG;
    if (h !== void 0) ed3.faH = h;
    h = ed3.faH;
    const ve = !!(h && ed3.on && ed3.tool === "ins" && ed3.ref && ed3.g && (ed3.ref[0] === "_" || ed3.lib.has(ed3.ref)) && ed3In(h.x, h.z));
    if (!ve) {
      if (G) G.visible = false;
      return;
    }
    const t = ed3Coloca(h), P = ed3.ref[0] === "_" ? ed3VegGeo(ed3.ref) : ed3Geos(ed3.lib.get(ed3.ref));
    let g = G;
    if (!g || g.userData.P !== P || g.parent !== ed3.g) {
      g && g.removeFromParent();
      g = ed3.faG = new Group();
      g.userData.P = P;
      for (const q of P) {
        const m = new Mesh(q.geo, q.mat);
        m.castShadow = true;
        m.receiveShadow = !q.mat.userData.hoja;
        g.add(m);
      }
      const l = new LineSegments(new EdgesGeometry(new BoxGeometry(1, 1, 1)), new LineBasicMaterial({ color: 5030655, transparent: true, opacity: 0.8 }));
      l.name = "caja";
      g.add(l);
      ed3.g.add(g);
    }
    g.visible = true;
    ed3Mat(t).decompose(g.position, g.quaternion, g.scale);
    const d = ed3Dim(t), l = g.children[g.children.length - 1];
    l.scale.set(d[0] / g.scale.x, d[1] / g.scale.y, d[2] / g.scale.z);
    l.position.set(0, d[1] / 2 / g.scale.y, 0);
  }
