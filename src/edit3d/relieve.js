  // src/edit3d/relieve.js
  // Relieve y pintura con brochas. Se guardan los TRAZOS (no el resultado): ed3.tz (relieve) y ed3.pt (pintura). El
  // relieve se evalúa en una grilla dispersa de 0,5 m que se suma a la altura del mundo (world.__esc.f); la pintura, en un
  // mapa (textura, peso) que usa el sombreador del terreno. Así deshacer, guardar y exportar parten siempre de lo mismo.
  var RL_D = 0.5, RL_N = 32;
  var ED3_FORMAS = { loma: "Loma suave", meseta: "Meseta (cima plana)", pico: "Pico", escarpa: "Cerro rocoso", redonda: "Roca redondeada", angulosa: "Roca angulosa", capas: "Roca en capas", aflora: "Roca que asoma en el camino", escalon: "Escalón / talud (a un lado)", terrazas: "Terrazas (a un lado)", ondulado: "Ondulado irregular" };
  // Erosión por agua: [nombre, sube o baja, radio, alto, ayuda]
  var ED3_EROS = {
    carcava: ["Cárcava (zanjón de paredes altas)", "b", 6, 2.5, "Zanjón sinuoso de paredes casi verticales, con entradas de agua a los costados. Arrastrá desde donde nace, ladera arriba, hacia abajo: se ensancha y se hace más hondo en el camino."],
    surcos: ["Surcos de escurrimiento", "b", 6, 0.35, "Varios canalitos paralelos que se juntan y se separan. Arrastrá en el sentido de la pendiente. Con 10 a 15 cm sirve para un camino lavado por la lluvia: elegí «La pista»."],
    cauce: ["Cauce de arroyo seco", "b", 9, 1.6, "Lecho ancho y casi plano, con bancos de arena, barrancas a los costados y un albardón bajo. Arrastrá a lo largo del arroyo."],
    barranca: ["Barranca comida por el agua", "s", 14, 5, "Pared con entrantes y derrumbe al pie. Sube el terreno a la derecha del trazo; a la izquierda queda el bajo."],
    quebradas: ["Cerro con quebradas", "s", 20, 9, "Un clic = un cerro surcado por quebradas que bajan desde la cima y se ramifican. Arrastrando sale una cadena."]
  };
  // formas que siguen el trazo: necesitan una dirección
  var ED3_TRAZO = /* @__PURE__ */ new Set(["carcava", "surcos", "cauce", "barranca", "escalon", "terrazas"]);
  /** Forma a lo largo del trazo. l = metros al costado (derecha positiva), s = metros recorridos, r = radio, z = semilla. */
  function rlLargo(f, l, s, r, z) {
    const N = (x, k) => rlRuido(x + 50, k * 17.3 + 0.5, z), y = l / r, cre = (x, k) => 1 - Math.abs(2 * N(x, k) - 1);
    if (f === "carcava") {
      const L = l - r * 0.5 * (N(s / (r * 1.7), 3) - 0.5), d = L < 0 ? 10 : 20, ri = cre(s / (r * 0.5), d), W = r * (0.36 + 0.2 * N(s / (r * 0.9), d + 1) + 0.36 * ri * ri * ri * ri) * (0.45 + 0.55 * rlSS(0, r * 3, s)), x = Math.abs(L) / W;
      // pared parada arriba, derrumbe al pie y canal en el fondo
      return x >= 1 ? 0 : (0.62 * (1 - rlSS(0.74, 1, x)) + 0.38 * (1 - Math.min(1, x / 0.8))) * (0.4 + 0.6 * rlSS(0, r * 4, s)) * (0.9 + 0.2 * N(s / (r * 0.4), 5));
    }
    if (f === "surcos") {
      const P = Math.max(1.7, r / 3.5), q = l / P + 1.5 * (rlRuido(s / (P * 3.2) + 9, l / (P * 2.2) + 40, z) - 0.5), i = Math.floor(q), c = Math.abs(q - i - 0.5) * 2;
      return (1 - rlSS(0.05, 0.85, c)) * (0.35 + 0.65 * N(s / (P * 5), 30 + i)) * (1 - rlSS(0.6, 1, Math.abs(y) + 0.25 * (N(s / r, 7) - 0.5)));
    }
    if (f === "cauce") {
      const L = l - r * 0.5 * (N(s / (r * 2.2), 3) - 0.5), W = r * (0.58 + 0.2 * N(s / (r * 1.1), L < 0 ? 11 : 12)), x = Math.abs(L) / W;
      if (x > 1) return x < 1.45 ? -0.09 * Math.sin((x - 1) / 0.45 * Math.PI) : 0;
      return (1 - rlSS(0.7, 1, x)) * (0.82 + 0.18 * (1 - x)) - 0.3 * rlSS(0.52, 0.72, rlFbm(s / (r * 0.8) + 30, L / (r * 0.3) + 60, z)) * (1 - rlSS(0.45, 0.7, x));
    }
    if (f === "barranca") {
      const ri = cre(s / (r * 0.38), 4), e = r * (0.3 * ri * ri * ri + 0.16 * (N(s / (r * 0.9), 5) - 0.5)), q = (l - e) / r;
      if (q < 0) return 0.2 * Math.max(0, 1 + q / 0.2) ** 1.5 * (0.6 + 0.8 * N(s / (r * 0.25), 6));
      return Math.max(0.2, rlSS(-0.03, 0.1, q)) * (0.92 + 0.16 * (rlFbm(s / (r * 0.4), l / (r * 0.4) + 70, z) - 0.5)) * (1 - rlSS(0.4, 1, y));
    }
    if (f === "escalon") return rlSS(-0.16, 0.16, y) * (1 - rlSS(0.45, 1, y));
    // terrazas: cuatro escalones y bajada suave por atrás
    const t = Math.max(0, Math.min(3.999, (y + 0.1 * (N(s / r, 8) - 0.5)) / 0.6 * 4)), e = Math.floor(t);
    return y <= 0 ? 0 : (e + rlSS(0, 0.3, t - e)) / 4 * (1 - rlSS(0.65, 1, y));
  }
  var ED3_ROCAS = /* @__PURE__ */ new Set(["escarpa", "redonda", "angulosa", "capas", "aflora"]), ED3_FIJAS = /* @__PURE__ */ new Set(["escarpa", "aflora"]);
  // lugares del paquete de texturas del editor: 0 vacío, los dos últimos son del monte lejano y de la roca de las laderas
  var ED3_CAPA = 31;
  var ED3_PAL = {
    p_asfalto: { nombre: "Asfalto", kind: "asphalt", suelo: "ASPHALT", surf: 4, metros: 1.6 },
    p_roto: { nombre: "Asfalto roto", kind: "roto", suelo: "ASPHALT", surf: 4, metros: 5 },
    p_fino: { nombre: "Ripio fino", kind: "gravelfino", suelo: "GRAVEL", surf: 0, metros: 3 },
    p_grueso: { nombre: "Ripio grueso", kind: "grueso", suelo: "GRAVEL", surf: 0, metros: 2 },
    p_ripio: { nombre: "Ripio", kind: "gravel", suelo: "GRAVEL", surf: 0, metros: 1.8 },
    p_tierra: { nombre: "Tierra", kind: "dirt", suelo: "DIRT", surf: 1, metros: 3 },
    p_barro: { nombre: "Barro", kind: "mud", suelo: "MUD", surf: 5, metros: 3, croma: 0.55, luz: 0.8 },
    p_arena: { nombre: "Arena", kind: "sand", suelo: "SAND", surf: 7, metros: 3 },
    p_pasto: { nombre: "Pasto", kind: "grass", suelo: "GRASS", surf: 2, metros: 2.4 },
    p_gramilla: { nombre: "Gramilla corta", kind: "dryGrass", suelo: "GRASS", surf: 2, metros: 8, su: "gramilla" },
    p_foto: { nombre: "Gramilla con hojas (foto)", kind: "dryGrass", suelo: "GRASS", surf: 2, metros: 6, su: "foto_gramilla" },
    p_silvestre: { nombre: "Pasto silvestre", kind: "wild", suelo: "GRASS", surf: 2, metros: 2.4 },
    p_seco: { nombre: "Pasto seco", kind: "dryGrass", suelo: "GRASS", surf: 2, metros: 2.4 },
    p_hojas: { nombre: "Hojarasca", kind: "forestFloor", suelo: "FOREST", surf: 3, metros: 3 },
    p_roca: { nombre: "Roca", kind: "rock", suelo: "ROCK", surf: 8, metros: 8, su: "roca" },
    p_aflora: { nombre: "Roca en el camino", kind: "rock", suelo: "ROCK", surf: 8, metros: 4, su: "foto_rocks_ground_05" },
    p_capas: { nombre: "Roca en capas", kind: "rock", suelo: "ROCK", surf: 8, metros: 8.14, su: "foto_marble_cliff_06" },
    p_costado: { nombre: "Tierra con rocas (costados)", kind: "rock", suelo: "ROCK", surf: 8, metros: 3, su: "foto_rocks_ground_02" },
    p_rocosa: { nombre: "Campo con rocas (de lejos)", kind: "grass", suelo: "GRASS", surf: 2, metros: 90, su: "foto_rocky_terrain_02" },
    p_rocosa2: { nombre: "Terreno rocoso (de lejos)", kind: "rock", suelo: "ROCK", surf: 8, metros: 90, su: "foto_rocky_terrain_03" },
    p_erosion: { nombre: "Tierra erosionada", kind: "dirt", suelo: "DIRT", surf: 1, metros: 8, su: "erosion" },
    p_lecho: { nombre: "Lecho de río", kind: "grueso", suelo: "GRAVEL", surf: 0, metros: 8, su: "lecho" },
    p_campo: { nombre: "Gramilla (media distancia)", kind: "dryGrass", suelo: "GRASS", surf: 2, metros: 24, su: "campo" },
    p_matas: { nombre: "Pasto en matas (media distancia)", kind: "dryGrass", suelo: "GRASS", surf: 2, metros: 24, su: "matas" },
    p_pajonal: { nombre: "Pajonal (media distancia)", kind: "dryGrass", suelo: "GRASS", surf: 2, metros: 24, su: "pajonal" },
    p_ralo: { nombre: "Pasto ralo con tierra (media distancia)", kind: "dryGrass", suelo: "GRASS", surf: 2, metros: 24, su: "ralo" },
    p_pradera: { nombre: "Pradera (media distancia)", kind: "dryGrass", suelo: "GRASS", surf: 2, metros: 24, su: "pradera" },
    p_monte_serrano: { nombre: "Monte serrano (de lejos)", kind: "grass", suelo: "GRASS", surf: 2, metros: 64, su: "monte_serrano" },
    p_monte_bosque: { nombre: "Bosque (de lejos)", kind: "forestFloor", suelo: "FOREST", surf: 3, metros: 64, su: "monte_bosque" },
    p_monte_pasto: { nombre: "Pastizal (de lejos)", kind: "dryGrass", suelo: "GRASS", surf: 2, metros: 64, su: "monte_pasto" }
  };
  ed3.tz = [];
  ed3.pt = [];
  ed3.re = { od: "p", ol: 1, oi: 0.3, o: "s", e: "carcava", lava: true, d: "t", f: "loma", radio: 8, h: 2, roca: true };
  ed3.pi = { q: "p_asfalto", d: "p", radio: 4, op: 1, dens: 0.5 };
  var rlSS = (a, b, x) => (x = Math.max(0, Math.min(1, (x - a) / (b - a))), x * x * (3 - 2 * x));
  var rlHash = (a, b, c) => {
    let h = Math.imul(a | 0, 374761393) ^ Math.imul(b | 0, 668265263) ^ Math.imul(c | 0, 2147483647 - 58);
    h = Math.imul(h ^ h >>> 13, 1274126177);
    return ((h ^ h >>> 16) >>> 0) / 4294967296;
  };
  var rlRuido = (x, z, s) => {
    const i = Math.floor(x), j = Math.floor(z), u = x - i, v = z - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v);
    return (rlHash(i, j, s) * (1 - a) + rlHash(i + 1, j, s) * a) * (1 - b) + (rlHash(i, j + 1, s) * (1 - a) + rlHash(i + 1, j + 1, s) * a) * b;
  };
  var rlFbm = (x, z, s) => rlRuido(x, z, s) * 0.55 + rlRuido(x * 2.1, z * 2.1, s + 7) * 0.3 + rlRuido(x * 4.3, z * 4.3, s + 13) * 0.15;
  /** Punto del eje más cercano (hasta 24 m): {k, d} o null. */
  function ed3Cerca(x, z) {
    ed3Road(x, z);
    const r = ed3.world.road, a = Math.floor(x / 24), c = Math.floor(z / 24);
    if (!r || !ed3.rd) return null;
    let bd = 576, bk = -1;
    for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) for (const k of ed3.rd.get(a + i + ":" + (c + j)) || []) {
      const d = (r.x[k] - x) ** 2 + (r.z[k] - z) ** 2;
      if (d < bd) bd = d, bk = k;
    }
    return bk < 0 ? null : { k: bk, d: Math.sqrt(bd) };
  }
  // ---- grilla de relieve
  function rlCelda(G, i, j) {
    const c = G.get((i >> 5) * 65536 + (j >> 5));
    return c ? c[(j & 31) * RL_N + (i & 31)] : 0;
  }
  function rlSuma(G, i, j, v) {
    const k = (i >> 5) * 65536 + (j >> 5);
    let c = G.get(k);
    c || G.set(k, c = new Float32Array(RL_N * RL_N));
    c[(j & 31) * RL_N + (i & 31)] += v;
  }
  /** Lo esculpido con las brochas más el cauce de los ríos. */
  function ed3Delta(x, z) {
    const w = ed3.world;
    return w ? rlLee(w.__rl, x, z) + (w.__rio ? rlLee(w.__rio, x, z) : 0) + (w.__cr ? rlLee(w.__cr, x, z) : 0) : 0;
  }
  function rlLee(G, x, z) {
    if (!G || !G.size) return 0;
    const b = ed3.world.bounds, fx = (x - b.xMin) / RL_D, fz = (z - b.zMin) / RL_D, i = Math.floor(fx), j = Math.floor(fz);
    if (i < 0 || j < 0) return 0;
    const u = fx - i, v = fz - j, c = G.get((i >> 5) * 65536 + (j >> 5)), p = i & 31, q = j & 31;
    if (p < 31 && q < 31) {
      if (!c) return 0;
      const o = q * RL_N + p;
      return (c[o] * (1 - u) + c[o + 1] * u) * (1 - v) + (c[o + RL_N] * (1 - u) + c[o + RL_N + 1] * u) * v;
    }
    return (rlCelda(G, i, j) * (1 - u) + rlCelda(G, i + 1, j) * u) * (1 - v) + (rlCelda(G, i, j + 1) * (1 - u) + rlCelda(G, i + 1, j + 1) * u) * v;
  }
  /** Altura 0..1 de una forma; dx,dz en radios. s = semilla del golpe. */
  function rlForma(f, dx, dz, s) {
    const u = Math.hypot(dx, dz);
    if (u >= 1.25) return 0;
    if (f === "meseta") return 1 - rlSS(0.62, 1, u);
    if (f === "pico") return u < 1 ? Math.pow(1 - u, 1.35) : 0;
    if (f === "redonda") {
      const q = u * (0.86 + 0.42 * rlRuido(dx * 1.6 + 9, dz * 1.6 + 5, s));
      return q < 1 ? Math.pow(1 - q * q, 0.55) * (0.9 + 0.2 * rlFbm(dx * 3 + 3, dz * 3, s + 3)) : 0;
    }
    if (f === "angulosa") {
      // intersección de planos inclinados: caras rectas y aristas vivas
      let h = 1 + 0.35 * (rlHash(s, 1, 5) - 0.5) * dx + 0.35 * (rlHash(s, 2, 5) - 0.5) * dz;
      const n = 6 + (rlHash(s, 3, 5) * 3 | 0), g = rlHash(s, 4, 5) * 6.28;
      for (let i = 0; i < n; i++) {
        const a = g + (i + 0.55 * rlHash(s, i, 7)) / n * 6.2832, lim = 0.62 + 0.36 * rlHash(s, i, 9), m = 1.3 + 3.2 * rlHash(s, i, 11);
        h = Math.min(h, (lim - (dx * Math.cos(a) + dz * Math.sin(a))) * m);
      }
      return Math.max(0, h);
    }
    if (f === "capas") {
      const q = 1 - u * (0.8 + 0.45 * rlRuido(dx * 1.7 + 4, dz * 1.7 + 8, s));
      if (q <= 0) return 0;
      const t = Math.min(0.999, Math.pow(q, 0.6)) * 4, e = Math.floor(t);
      return (e + rlSS(0, 0.3, t - e)) / 4;
    }
    if (f === "quebradas") {
      // quebradas que bajan de la cima; a media ladera se abren en otras más chicas
      const v = u * (0.88 + 0.3 * rlRuido(dx * 1.4 + 9, dz * 1.4 + 5, s));
      if (v >= 1) return 0;
      const a = Math.atan2(dz, dx), n = 5 + (rlHash(s, 3, 5) * 3 | 0), g = rlHash(s, 4, 5) * 6.28, w = 1.7 * (rlRuido(dx * 2.6 + 20, dz * 2.6 + 20, s + 1) - 0.5), k1 = 1 - Math.abs(Math.sin(a * n / 2 + g + w)), k2 = 1 - Math.abs(Math.sin(a * n + g * 2 + 2.1 * w + 0.8));
      return Math.pow(1 - v, 0.95) * (1 - 0.62 * rlSS(0.06, 0.5, v) * k1 * k1 - 0.34 * rlSS(0.3, 0.65, v) * k2 * k2) + 0.03 * (1 - v) * (rlRuido(dx * 9, dz * 9, s + 2) - 0.5);
    }
    const w = u < 1 ? (1 + Math.cos(Math.PI * u)) / 2 : 0;
    return w;
  }
  /** Baches: red irregular fija en el mundo, así el hueco (relieve) y la mancha (pintura) coinciden. 0..1 */
  function rlBache(x, z, dens) {
    let m = 0;
    const C = 1.9, i0 = Math.floor(x / C), j0 = Math.floor(z / C);
    for (let i = i0 - 1; i <= i0 + 1; i++) for (let j = j0 - 1; j <= j0 + 1; j++) {
      if (rlHash(i, j, 71) > dens) continue;
      const r = 0.5 + 0.55 * rlHash(i, j, 72), cx = (i + 0.2 + 0.6 * rlHash(i, j, 73)) * C, cz = (j + 0.2 + 0.6 * rlHash(i, j, 74)) * C;
      const u = Math.hypot(x - cx, z - cz) / r;
      if (u < 1) m = Math.max(m, (1 - rlSS(0.35, 1, u)) * (0.6 + 0.4 * rlHash(i, j, 75)));
    }
    return m;
  }
  /** Lajas que asoman: piezas irregulares fijas en el mundo, cada una con su altura e inclinación. 0..1 */
  function rlLosa(x, z, s) {
    const C = 1.8, X = x / C + (rlRuido(x * 0.9, z * 0.9, s + 41) - 0.5) * 0.9, Z = z / C + (rlRuido(x * 0.9, z * 0.9, s + 42) - 0.5) * 0.9, i0 = Math.floor(X), j0 = Math.floor(Z);
    let a = 9, b = 9, k = 0, ax = 0, az = 0;
    for (let i = i0 - 1; i <= i0 + 1; i++) for (let j = j0 - 1; j <= j0 + 1; j++) {
      const u = X - i - 0.15 - 0.7 * rlHash(i, j, s + 43), v = Z - j - 0.15 - 0.7 * rlHash(i, j, s + 44), d = Math.hypot(u, v);
      if (d < a) b = a, a = d, k = i * 7919 + j, ax = u, az = v;
      else if (d < b) b = d;
    }
    const h = rlHash(k, 1, s + 45), g = rlHash(k, 2, s + 46) * 6.2832;
    if (h < 0.4) return 0;
    return Math.max(0, Math.min(1, (0.35 + 0.65 * (h - 0.4) / 0.6) * rlSS(0.02, 0.3, b - a) * (1 + 0.6 * (ax * Math.cos(g) + az * Math.sin(g)))));
  }
  /** Aplica un punto de un trazo de relieve. st guarda lo ya aplicado en el trazo (dentro de un trazo no se acumula). */
  function rlPunto(T, st, x, z, n) {
    if (T.o === "x") return rfBorrar(T, x, z);
    if (T.f === "ondas") return rlOndaPunto(T, st, x, z);
    const w = ed3.world, b = w.bounds, G = w.__rl, rd = w.road, hw = rd ? rd.halfWidth : 0, E = hw + (rd ? rd.shoulder || 0 : 0), pista = T.d === "p" && T.f !== "baches" && T.f !== "aflora" && !ED3_TRAZO.has(T.f);
    let cx = x, cz = z, R = T.r * 1.25, ux = 0, uz = 0, lg = 0;
    const tz = ED3_TRAZO.has(T.f) && T.o !== "a" && T.o !== "u";
    if (tz) {
      // necesita dos puntos: el tramo va del anterior a este
      if (!n) return st.s = 0, [x, x, z, z];
      const a = T.p[n - 1];
      ux = x - a[0], uz = z - a[1], lg = Math.hypot(ux, uz) || 1e-3, ux /= lg, uz /= lg, R += lg;
      st.d = st.d || /* @__PURE__ */ new Map();
    }
    if (pista) {
      const c = ed3Cerca(x, z);
      if (!c || c.d > E + T.r) return null;
      cx = rd.x[c.k], cz = rd.z[c.k], R = T.r + E + 7;
    }
    const s = (T.s | 0) + n * 101, esc = ED3_ROCAS.has(T.f) && !ED3_FIJAS.has(T.f) ? 0.75 + 0.45 * rlHash(s, 5, 5) : 1, g = rlHash(s, 6, 5) * 6.2832, co = Math.cos(g), si = Math.sin(g);
    const i0 = Math.max(1, Math.floor((cx - R - b.xMin) / RL_D)), i1 = Math.min((b.xMax - b.xMin) / RL_D - 1, Math.ceil((cx + R - b.xMin) / RL_D)), j0 = Math.max(1, Math.floor((cz - R - b.zMin) / RL_D)), j1 = Math.min((b.zMax - b.zMin) / RL_D - 1, Math.ceil((cz + R - b.zMin) / RL_D));
    const base = w.heightNoMicro, cam = T.o === "u" ? [] : null, sg = T.o === "b" ? -1 : 1;
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const px = b.xMin + i * RL_D, pz = b.zMin + j * RL_D;
      let dx = (px - cx) / T.r, dz = (pz - cz) / T.r, m = 1;
      if (T.d !== "a" && rd) {
        const c = ed3Cerca(px, pz);
        if (T.d === "t") {
          if (c) m = rlSS(hw + 1.2, hw + 4.5, c.d);
        } else if (!c) continue;
        else if (pista) {
          // todo el ancho de la pista sube parejo: cuenta la distancia a lo largo, no al costado
          m = 1 - rlSS(E, E + 6.5, c.d);
          dx = (rd.x[c.k] - cx) / T.r, dz = (rd.z[c.k] - cz) / T.r;
        } else m = 1 - rlSS(hw - 0.2, hw + 0.5, c.d);
      }
      if (m <= 0) continue;
      const k = j * 65536 + i;
      if (T.o === "a" || T.o === "u") {
        const q = rlForma("meseta", dx, dz, 0) * m;
        if (q <= 0) continue;
        if (cam) {
          const D = Math.max(1, T.r * 0.22), av = (base(px + D, pz) + base(px - D, pz) + base(px, pz + D) + base(px, pz - D)) / 4;
          cam.push(i, j, (av - base(px, pz)) * q * 0.55);
        } else {
          const o = st.get(k) || 0;
          if (q > o) st.set(k, q), rlSuma(G, i, j, (T.y - base(px, pz)) * (q - o) / (1 - o));
        }
        continue;
      }
      let q;
      if (tz) {
        // manda el tramo más cercano; en las puntas la forma se apaga
        const a = T.p[n - 1], ex = px - a[0], ez = pz - a[1], t = ex * ux + ez * uz, c = Math.max(0, Math.min(lg, t)), D = Math.hypot(ex - ux * c, ez - uz * c);
        if (D > T.r * 1.2) continue;
        const D0 = st.d.get(k);
        if (D0 !== void 0 && D0 <= D) continue;
        st.d.set(k, D);
        q = rlLargo(T.f, ez * ux - ex * uz < 0 ? -D : D, st.s + c, T.r, T.s) * (1 - rlSS(0, T.r * 0.6, Math.abs(t - c))) * (1 - rlSS(1, 1.2, D / T.r)) * m;
        const o = st.get(k) || 0;
        st.set(k, q), rlSuma(G, i, j, sg * T.h * (q - o));
        continue;
      }
      if (T.f === "ondulado") q = rlSS(0.25, 0.75, rlFbm(px / (T.r * 0.38), pz / (T.r * 0.38), T.s)) * (1 - rlSS(0.55, 1, Math.hypot(dx, dz)));
      else if (T.f === "baches") q = Math.hypot(dx, dz) < 1 ? rlBache(px, pz, T.n) : 0;
      else if (T.f === "aflora") q = rlLosa(px, pz, T.s) * (1 - rlSS(0.55, 1, Math.hypot(dx, dz) + (rlRuido(px * 0.6, pz * 0.6, 19) - 0.5) * 0.4));
      else {
        if (esc !== 1 || ED3_ROCAS.has(T.f)) {
          const a = (dx * co - dz * si) / esc, c = (dx * si + dz * co) / esc;
          dx = a, dz = c;
        }
        q = rlForma(T.f, dx, dz, s) * (T.f === "escarpa" || esc === 1 ? 1 : esc);
        if (T.f === "escarpa" && q > 0) {
          const e = 1 - Math.abs(2 * rlFbm(px * 0.16, pz * 0.16, T.s) - 1);
          q *= 0.35 + 0.75 * e * e + 0.16 * (rlRuido(px * 0.9, pz * 0.9, T.s + 5) - 0.5);
        }
      }
      q *= m;
      const o = st.get(k) || 0;
      if (q > o) st.set(k, q), rlSuma(G, i, j, sg * T.h * (q - o));
    }
    if (tz) st.s += lg;
    if (cam) for (let c = 0; c < cam.length; c += 3) rlSuma(G, cam[c], cam[c + 1], cam[c + 2]);
    return [cx - R, cx + R, cz - R, cz + R];
  }
  // ---- pintura
  function ptMapa() {
    const w = ed3.world, b = w.bounds;
    if (w.__pt) return w.__pt;
    const c = Math.max(0.5, Math.max(b.xMax - b.xMin, b.zMax - b.zMin) / 4096), nx = Math.ceil((b.xMax - b.xMin) / c), nz = Math.ceil((b.zMax - b.zMin) / c);
    return w.__pt = { c, nx, nz, x0: b.xMin, z0: b.zMin, a: new Uint8Array(nx * nz * 4), refs: [null] };
  }
  function ptId(ref) {
    const M = ptMapa();
    let i = M.refs.indexOf(ref);
    if (i < 0) {
      if (M.refs.length > ED3_CAPA - 2) return ed3Msg("Hasta " + (ED3_CAPA - 2) + " texturas pintadas por tramo."), 0;
      i = M.refs.push(ref) - 1;
    }
    return i;
  }
  /** Pone una textura en un punto del mapa con intensidad v (0..255). Cada punto guarda dos texturas y qué parte ocupa cada una;
      lo que falta hasta 255 es el suelo original. Lo que ya había se achica en proporción, así repasar no acumula. id 0 = quitar. */
  function ptPon(a, o, id, v) {
    let i1 = a[o], c1 = a[o + 1], i2 = a[o + 2], c2 = a[o + 3];
    if (!id) {
      const s = c1 + c2, f = s > 255 - v ? (255 - v) / s : 1;
      a[o + 1] = c1 * f, a[o + 3] = c2 * f;
      return;
    }
    const c = c1 && i1 === id ? c1 : c2 && i2 === id ? c2 : 0;
    if (v <= c) return;
    const f = (255 - v) / (255 - c);
    if (c1 && i1 === id) c1 = v, c2 *= f;
    else if (c2 && i2 === id) c2 = v, c1 *= f;
    else if (!c1) i1 = id, c1 = v, c2 *= f;
    else if (!c2) i2 = id, c2 = v, c1 *= f;
    else {
      // tercera textura: queda afuera la que menos se ve, y su lugar se reparte entre las otras dos
      c1 *= f, c2 *= f;
      const m = Math.min(c1, c2), t = c1 + c2 + v;
      if (v < m) return;
      if (c1 <= c2) i1 = id, c1 = v;
      else i2 = id, c2 = v;
      const g = t / (c1 + c2);
      c1 *= g, c2 *= g;
    }
    c1 = Math.round(c1), c2 = Math.min(255 - c1, Math.round(c2));
    a[o] = i1, a[o + 1] = c1, a[o + 2] = i2, a[o + 3] = c2;
  }
  function ptPunto(T, x, z) {
    const M = ptMapa(), rd = ed3.world.road, hw = rd ? rd.halfWidth : 0, R = T.r * 1.2, id = T.q ? ptId(T.q) : 0;
    if (T.q && !id) return null;
    const i0 = Math.max(0, Math.floor((x - R - M.x0) / M.c)), i1 = Math.min(M.nx - 1, Math.ceil((x + R - M.x0) / M.c)), j0 = Math.max(0, Math.floor((z - R - M.z0) / M.c)), j1 = Math.min(M.nz - 1, Math.ceil((z + R - M.z0) / M.c));
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const px = M.x0 + (i + 0.5) * M.c, pz = M.z0 + (j + 0.5) * M.c, u = Math.hypot(px - x, pz - z) / T.r;
      let v;
      if (T.f === "baches") {
        v = 0;
        // en tramos grandes el punto de pintura es más ancho que un bache: se mira en varios lugares para no saltearlo
        const e = M.c > 0.6 ? M.c / 3 : 0;
        if (u < 1) for (let a = e ? -1 : 0; a <= (e ? 1 : 0); a++) for (let b = e ? -1 : 0; b <= (e ? 1 : 0); b++) v = Math.max(v, Math.min(1, rlBache(px + a * e, pz + b * e, T.n) * 1.5));
        v = rlSS(0.15, 0.6, v);
      }
      else if (T.f === "aflora") v = rlSS(0.02, 0.2, rlLosa(px, pz, T.s)) * (1 - rlSS(0.6, 1, u + (rlRuido(px * 0.6, pz * 0.6, 19) - 0.5) * 0.4));
      else if (ED3_ROCAS.has(T.f)) v = 1 - rlSS(0.6, 0.95, u + (rlFbm(px * 0.5, pz * 0.5, 31) - 0.5) * 0.7);
      else v = 1 - rlSS(0.66, 1, u + (rlFbm(px * 0.8, pz * 0.8, 17) - 0.5) * 0.45);
      if (v > 0 && T.d !== "a" && rd) {
        const c = ed3Cerca(px, pz), d = c ? c.d : 99;
        v *= T.d === "p" ? 1 - rlSS(hw - 0.1, hw + 0.7, d) : rlSS(hw + 0.3, hw + 1.6, d);
      }
      // borde firme, y adentro del trazo pareja la intensidad elegida
      if (T.f !== "baches" && T.f !== "aflora" && (CM[T.q] || ED3_ROCAS.has(T.f))) v = rlSS(0.15, 0.6, v);
      v = Math.round(v * (T.a == null ? 1 : T.a) * 255);
      if (v <= 0) continue;
      const o = (j * M.nx + i) * 4, au = ed3.world.__au;
      // quitar pintura devuelve lo que hay por defecto en ese lugar
      if (!id && au) {
        if (v > 127) for (let q = 0; q < 4; q++) M.a[o + q] = au[o + q];
      } else ptPon(M.a, o, id, v);
    }
    return true;
  }
  function ptVer(x, z) {
    // [id, peso 0..1] de la textura que más se ve en un punto
    const M = ed3.world && ed3.world.__pt;
    if (!M) return null;
    const i = Math.floor((x - M.x0) / M.c), j = Math.floor((z - M.z0) / M.c);
    if (i < 0 || j < 0 || i >= M.nx || j >= M.nz) return null;
    const o = (j * M.nx + i) * 4, P = (q) => ED3_PAL[M.refs[M.a[q]]] || {}, fo = (q) => M.a[q + 1] && P(q).foto && !P(q).mano ? 0 : M.a[q + 1], k = fo(o + 2) > fo(o) ? o + 2 : o;
    // lo pintado solo, según la foto, no cuenta: no cambia el agarre ni saca el pasto
    return fo(k) ? [M.a[k], M.a[k + 1] / 255] : null;
  }
  /** Imagen repetible de una textura de la paleta (o de la biblioteca), como lienzo de S px. */
  async function ptLienzo(ref, S) {
    const cv = await ptLienzo0(ref, S), P = ED3_PAL[ref];
    if (P && P.cro) {
      // menos color propio: así manda el de la foto (el pasto de estas texturas es muy verde para una sierra seca)
      const cx = cv.getContext("2d"), im = cx.getImageData(0, 0, S, S), D = im.data;
      for (let p = 0; p < D.length; p += 4) {
        const l = 0.35 * D[p] + 0.5 * D[p + 1] + 0.15 * D[p + 2];
        for (let c = 0; c < 3; c++) D[p + c] = l + (D[p + c] - l) * P.cro;
      }
      cx.putImageData(im, 0, 0);
    }
    if (P && P.col) {
      // mismo dibujo, llevado a otro color medio
      const cx = cv.getContext("2d"), im = cx.getImageData(0, 0, S, S), D = im.data, m = [0, 0, 0];
      for (let p = 0; p < D.length; p += 4) for (let c = 0; c < 3; c++) m[c] += D[p + c] / (S * S);
      for (let p = 0; p < D.length; p += 4) for (let c = 0; c < 3; c++) D[p + c] *= P.col[c] / Math.max(1, m[c]);
      cx.putImageData(im, 0, 0);
    }
    return cv;
  }
  async function ptLienzo0(ref, S) {
    const cv = document.createElement("canvas"), P = ED3_PAL[ref], cx = (cv.width = cv.height = S, cv.getContext("2d"));
    if (CM[ref]) {
      // solo se ve por debajo de la cinta, en la transición
      cx.drawImage((await cmTiras(ref, 256, 3.25, 1)).cv[0], 0, 0, S, S);
      return cv;
    }
    if (!P) {
      const t = ed3.tex.get(ref);
      if (t) {
        const im = await createImageBitmap(t.blob);
        cx.drawImage(im, 0, 0, S, S);
      } else cx.fillStyle = "#888", cx.fillRect(0, 0, S, S);
      return cv;
    }
    if (P.su) return cx.putImageData((await suLienzo(P.su, S)).im, 0, 0), cv;
    const im = cx.createImageData(S, S);
    if (P.kind === "roto") {
      const A = await expCapa("asphalt", 2, S), R = await expCapa("gravel", 4, S), per = (x, y, f, s) => {
        // ruido periódico
        const X = x * f, Y = y * f, i = Math.floor(X), j = Math.floor(Y), u = X - i, v = Y - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v), H = (p, q) => rlHash((p % f + f) % f, (q % f + f) % f, s);
        return (H(i, j) * (1 - a) + H(i + 1, j) * a) * (1 - b) + (H(i, j + 1) * (1 - a) + H(i + 1, j + 1) * a) * b;
      };
      for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
        const u = x / S, v = y / S, n = per(u, v, 4, 3) * 0.5 + per(u, v, 9, 4) * 0.3 + per(u, v, 27, 5) * 0.2, k = rlSS(0.52, 0.56, n), bo = 1 - 0.45 * Math.max(0, 1 - Math.abs(n - 0.53) / 0.025), gr = 1 - 0.5 * Math.max(0, 1 - Math.abs(per(u, v, 7, 9) - 0.5) / 0.012);
        const a = (((y * 3) % S) * S + (x * 3) % S) * 3, r = (((y * 4) % S) * S + (x * 4) % S) * 3, p = (y * S + x) * 4;
        for (let c = 0; c < 3; c++) im.data[p + c] = (A.F[a + c] * (1 - k) * gr + R.F[r + c] * k) * bo;
        im.data[p + 3] = 255;
      }
    } else {
      const C = await expCapa(P.kind, 4, S), cr = C.real ? 1 : P.croma || 1, lu = C.real ? 1 : P.luz || 1;
      for (let p = 0; p < S * S; p++) {
        const l = (C.F[p * 3] + C.F[p * 3 + 1] + C.F[p * 3 + 2]) / 3;
        for (let c = 0; c < 3; c++) im.data[p * 4 + c] = (l + (C.F[p * 3 + c] - l) * cr) * lu;
        im.data[p * 4 + 3] = 255;
      }
    }
    cx.putImageData(im, 0, 0);
    return cv;
  }
  async function ptMasc(ref, S, D) {
    const P = ED3_PAL[ref];
    if (P && P.su) return (await suLienzo(P.su, S)).G;
    if (P) return pkMasc(P.kind === "roto" ? "asphalt" : P.kind, S);
    // textura propia sin mapa de altura: lo claro se toma como alto
    const h = new Uint32Array(256), c = new Float32Array(256), G = new Uint8Array(S * S), l = (p) => (D[p * 4] + D[p * 4 + 1] + D[p * 4 + 2]) / 3 | 0;
    for (let p = 0; p < S * S; p++) h[l(p)]++;
    for (let i = 0, s = 0; i < 256; s += h[i++]) c[i] = (s + h[i] / 2) / (S * S);
    for (let p = 0; p < S * S; p++) G[p] = 255 * c[l(p)];
    return G;
  }
  var ptMetros = (ref) => CM[ref] ? 8.3 : ED3_PAL[ref] ? ED3_PAL[ref].metros : (ed3.tex.get(ref) || { metros: 3 }).metros;
  /** Miniaturas de la paleta (una sola vez). */
  function ptMinis() {
    return ed3.minis = ed3.minis || (async () => {
      ed3.mini = {};
      for (const k in ED3_PAL) ed3.mini[k] = (await ptLienzo(k, 256)).toDataURL("image/jpeg", 0.8), ed3.on && ed3.tool === "pi" && ed3Ui();
    })();
  }
  // ---- vista: terreno del simulador
  function ed3Mat3D() {
    const S = game && game.world === ed3.world && game.scene;
    return S && S.groundMat ? S.groundMat.userData.uniforms : null;
  }
  async function ptVista() {
    const U = ed3Mat3D(), M = ed3.world && ed3.world.__pt;
    if (!U || !U.uPint) return;
    const S = 512;
    if (!ed3.pl) {
      const t = new DataArrayTexture(new Uint8Array(S * S * 4 * (ED3_CAPA + 1)).fill(128), S, S, ED3_CAPA + 1);
      t.colorSpace = SRGBColorSpace;
      t.wrapS = t.wrapT = RepeatWrapping;
      t.generateMipmaps = true;
      t.minFilter = LinearMipmapLinearFilter;
      t.magFilter = LinearFilter;
      t.anisotropy = 8;
      ed3.pl = { t, r: [] };
    }
    const capa = async (i, ref) => {
      const cv = await ptLienzo(ref, S), D = cv.getContext("2d").getImageData(0, 0, S, S).data, G = await ptMasc(ref, S, D);
      for (let p = 0; p < S * S; p++) D[p * 4 + 3] = G[p];
      ed3.pl.t.image.data.set(D, i * S * S * 4);
      ed3.pl.t.needsUpdate = true;
    };
    ed3.pl.capa = capa;
    // roca de las laderas de más de 60 grados: ocupa siempre la última capa
    if (!ed3.pl.pe) ed3.pl.pe = capa(ED3_CAPA, "p_roca");
    ed3.pl.pe.then(() => {
      U.tPLay.value = ed3.pl.t;
      U.uPena.value = 1;
    });
    if (!M || !ed3.pt.length && !ed3.rio.length && !ed3.world.__au) {
      U.uPint.value.w = 0;
      ed3.cmSig && cmVista();
      return;
    }
    if (cmPintados().join() !== (ed3.cmSig || "")) cmVista();
    if (!M.tx) {
      const t = M.tx = new DataTexture(M.a, M.nx, M.nz, RGBAFormat, UnsignedByteType);
      t.minFilter = t.magFilter = NearestFilter;
      t.generateMipmaps = false;
      t.unpackAlignment = 1;
    }
    M.tx.needsUpdate = true;
    for (let i = 1; i < M.refs.length; i++) {
      const m = ptMetros(M.refs[i]);
      U.uPSc.value[i] = (CM[M.refs[i]] ? -1 : 1) / m;
      U.uPFo.value[i] = (ED3_PAL[M.refs[i]] || {}).foto ? Math.max(2e-3, ed3.au.tinte) : M.refs[i] === "@costado" ? 1e-4 : 0;
      const k = M.refs[i] === "c_bache" ? "c_bache" + ed3.pista : M.refs[i];
      if (ed3.pl.r[i] === k) continue;
      ed3.pl.r[i] = k;
      await capa(i, M.refs[i]);
    }
    if (ed3.world.__pt !== M) return;
    U.tPint.value = M.tx;
    U.tPLay.value = ed3.pl.t;
    CM_ROA.value = M.refs.indexOf("p_aflora");
    U.uPint.value.set(M.x0, M.z0, M.c, 1);
  }
  /** Rehace las mallas del terreno que toca la caja q=[x0,x1,z0,z1] (null = todo). */
  function rlVista(q) {
    const w = ed3.world, c = w.coarse;
    w.__c0 = w.__c0 || Float32Array.from(c.h);
    const b = q || [w.bounds.xMin, w.bounds.xMax, w.bounds.zMin, w.bounds.zMax];
    const i0 = Math.max(0, Math.floor((b[0] - c.x0) / c.dx)), i1 = Math.min(c.nx - 1, Math.ceil((b[1] - c.x0) / c.dx)), j0 = Math.max(0, Math.floor((b[2] - c.z0) / c.dx)), j1 = Math.min(c.nz - 1, Math.ceil((b[3] - c.z0) / c.dx));
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) c.h[j * c.nx + i] = w.__c0[j * c.nx + i] + ed3Delta(c.x0 + i * c.dx, c.z0 + j * c.dx);
    const S = game && game.world === w && game.scene, T = S && S.terrain;
    if (!T) return;
    const vis = new Set(T._vis.slice(0, T._visN)), toca = (t) => t.x0 < b[1] + 1 && t.x0 + t.size > b[0] - 1 && t.z0 < b[3] + 1 && t.z0 + t.size > b[2] - 1;
    for (const [k, m] of T._proxy) m.removeFromParent(), T._proxy.delete(k);
    for (const t of [...T.tiles.values()]) {
      if (!toca(t)) continue;
      T._freeTile(t);
      T.tiles.delete(T._key(t.L, t.ix, t.iz));
      if (t === T.root) T.root = T._buildTile(t.L, t.ix, t.iz);
      else if (vis.has(t)) T._buildTile(t.L, t.ix, t.iz);
    }
    T._visN = 0;
    ondaVista(q);
  }
  /** Lo que se apoya en el suelo sigue al relieve: eje del camino, árboles, piedras, casas, pasto y objetos. */
  function rlApoyos() {
    const w = ed3.world, r = w.road, V = w.v2;
    if (r) {
      w.__ry0 = w.__ry0 || Float32Array.from(r.y);
      for (let k = 0; k < r.n; k++) r.y[k] = w.__ry0[k] + ed3Delta(r.x[k], r.z[k]);
    }
    for (const P of [V && V.trees, V && V.rocks, w.vegetation && w.vegetation.trees]) if (P && P.count && P.y) {
      P.__y0 = P.__y0 || Float32Array.from(P.y);
      for (let i = 0; i < P.count; i++) P.y[i] = P.__y0[i] + ed3Delta(P.x[i], P.z[i]);
    }
    let cs = false;
    for (const h of w.buildings || []) {
      if (h.y == null) continue;
      h.__y0 = h.__y0 == null ? h.y : h.__y0;
      const y = h.__y0 + ed3Delta(h.cx, h.cz);
      if (y !== h.y) h.y = y, cs = true;
    }
    const S = game && game.world === w && game.scene;
    if (!S) return;
    if (S.trees && S.trees.ready && S.trees.impChunks) {
      for (const m of S.trees.impChunks) m.removeFromParent(), m.geometry.dispose();
      S.trees._buildImpostorChunks();
      S.trees._last.set(1e9, 0, 0);
    }
    const R = S.rocks;
    if (R && R.cy && R.r.y) {
      const q = w.__q, o = new Float32Array(R.r.count);
      for (let i = 0; i < o.length; i++) o[i] = R.r.y[i] + R.hy[i] * (1 - 2 * (R.r.sink ? R.r.sink[i] : 0.3)), R.cy[i] = q && q.p[i] ? -1e5 : o[i];
      R.__o = o;
      R._last.set(1e9, 0, 0);
    }
    if (cs && S.buildings) S.buildings.__nc = -1, ed3Mask([]), ed3Auto({ q: "nada", x: 0, z: 0, r: 0 });
    if (S.grass && S.grass.cells) S.grass.cells.clear(), S.grass._last.set(1e9, 0, 0);
  }
  /** Rehace relieve y pintura desde los trazos (cargar, deshacer). */
  function rlTodo() {
    const w = ed3.world;
    if (!w.__esc) return;
    const jz = JSON.stringify(ed3.tz), jr = riClave(), jp = JSON.stringify(ed3.pt), rz = jz !== (w.__jz || "[]"), rr = jr !== (w.__jr || "[]");
    let q = null;
    if (rz) {
      w.__jz = jz;
      w.__rl = /* @__PURE__ */ new Map();
      w.__rf = null;
      w.__on = null;
      w.__esc.f = ed3DeltaO;
      for (const T of ed3.tz) {
        if (T.f === "foto") rfRelieve(T);
        const st = /* @__PURE__ */ new Map();
        T.p.forEach((p, n) => rlPunto(T, st, p[0], p[1], n));
      }
    }
    if (rz || rr) {
      // el cauce se talla sobre lo esculpido. Si solo cambió el relieve no se rehace: tarda, y para eso está «Actualizar el río»
      q = (rr || ed3.rio.length && !w.__rio) && (ed3.rio.length || w.__riC0) ? riTallar() : null;
      if (rz || q) rlVista(rz ? null : q), rlApoyos();
      riMira();
    }
    // los costados con desnivel dependen del relieve
    const cs = (rz || q) && coTodo();
    if (rr || q || cs || jp !== (w.__jp || "[]")) {
      w.__jr = jr;
      w.__jp = jp;
      if (w.__pt) w.__au ? w.__pt.a.set(w.__au) : w.__pt.a.fill(0);
      riPintar();
      for (const T of ed3.pt) if (T.f === "foto") rfPinta(T);
      else for (const p of T.p) ptPunto(T, p[0], p[1]);
      rlSuperficie();
      const S = game && game.world === w && game.scene;
      if (S && S.grass && S.grass.cells) S.grass.cells.clear(), S.grass._last.set(1e9, 0, 0);
    }
    ptVista();
  }
  /** El agarre del simulador sigue a la pintura. */
  function rlSuperficie() {
    const w = ed3.world;
    if (!w.__s0 && typeof w.surface === "function") {
      w.__s0 = w.surface;
      const N = { GRAVEL: 0, DIRT: 1, GRASS: 2, FOREST: 3, ASPHALT: 4, MUD: 5, SAND: 7, ROCK: 8 };
      w.surface = (x, z) => {
        const q = ed3.world === w && ptVer(x, z);
        if (q && q[1] > 0.5) {
          const r = w.__pt.refs[q[0]], P = ED3_PAL[r] || CM[r] || ed3.tex.get(r);
          if (P) return P.surf != null ? P.surf : N[P.suelo] ?? 0;
        }
        const cm = ed3.world === w && CM[ed3.pista];
        if (cm && w.road) {
          const c = ed3Cerca(x, z);
          if (c && c.d <= w.road.halfWidth + 0.1) return cm.surf;
        }
        return w.__s0(x, z);
      };
      w.__noPasto = (x, z) => {
        const q = ed3.world === w && ptVer(x, z), r = q && w.__pt.refs[q[0]];
        return q && q[1] > 0.4 && !/pasto|seco|hojas|silv|matas|pajonal|pradera|rocosa$/.test(r);
      };
    }
  }
  // ---- trazo en curso
  /** Un trazo de baches: en el camino toma la textura de la pista y en el campo queda barro. */
  function rlBaches(T) {
    if (T.f !== "baches" || T.q !== "p_barro" || T.d === "t" || !ed3.world.road) return [T];
    const c = { ...T, q: "c_bache", d: "p" };
    return T.d === "a" ? [c, { ...T, d: "t" }] : [c];
  }
  var rlPaso = (T) => T.f === "baches" ? 0.5 : ED3_ROCAS.has(T.f) && !ED3_FIJAS.has(T.f) || T.f === "quebradas" ? 0.85 : 0.25;
  function ed3TrazoIni(h) {
    if (!ed3.world.__esc) return ed3Msg("El relieve y la pintura funcionan en tramos generados desde el mapa.");
    const P = [[+h.x.toFixed(2), +h.z.toFixed(2)]], s = Math.random() * 1e6 | 0;
    ed3.tr = { st: /* @__PURE__ */ new Map(), L: [], n: 0, caja: null, t: 0 };
    ed3.world.__rl = ed3.world.__rl || /* @__PURE__ */ new Map();
    ed3.world.__esc.f = ed3DeltaO;
    rlSuperficie();
    if (ed3.tool === "re" && ed3.re.o === "f") {
      if (!rfHay()) return ed3.tr = null, ed3Msg("Primero tocá «Generar rocas». Después, con la brocha quitás las que sobren.");
      const r = ed3.re.radio;
      ed3.tz.push(ed3.tr.re = { o: "x", d: "t", f: "quita", r, h: 0, s, p: P });
      ed3.pt.push(ed3.tr.pi = { q: null, d: "t", f: "quita", r, p: P, a: 1 });
    } else if (ed3.tool === "re" && ed3.re.o === "o") {
      const u = ed3.re, q = u.od === "q";
      if (!ed3.world.road) return ed3.tr = null, ed3Msg("El ondulado necesita un camino.");
      ed3.tz.push(ed3.tr.re = q ? { o: "q", d: "p", f: "ondas", r: u.radio, h: 0, s, p: P } : { o: "s", d: u.od, f: "ondas", r: u.radio, h: u.h, l: u.ol, i: u.oi, s, p: P });
    } else if (ed3.tool === "re") {
      const u = ed3.re, er = u.o === "e", T = { o: er ? ED3_EROS[u.e][1] : u.o, d: u.d, f: er ? u.e : u.o === "s" || u.o === "b" ? u.f : "meseta", r: u.radio, h: u.h, s, p: P };
      if (u.o === "a") T.y = +ed3.world.heightNoMicro(h.x, h.z).toFixed(3);
      ed3.tz.push(T), ed3.tr.re = T;
      if (er && u.lava) ed3.pt.push(ed3.tr.pi = { q: "p_erosion", d: u.d === "p" ? "p" : u.d, r: +(T.r * { carcava: 0.85, surcos: 0.95, cauce: 0.9, barranca: 0.75, quebradas: 0.95 }[u.e]).toFixed(2), a: u.e === "surcos" ? 0.6 : 0.9, p: P });
      if (u.o === "s" && ED3_ROCAS.has(T.f) && u.roca) ed3.pt.push(ed3.tr.pi = { q: T.f === "aflora" ? "p_aflora" : T.f === "capas" ? "p_capas" : "p_roca", d: u.d, f: T.f, s, r: T.f === "aflora" ? T.r : +(T.r * 1.08).toFixed(2), p: P });
    } else {
      const u = ed3.pi, ba = u.q === "baches";
      if (ba) ed3.tz.push(ed3.tr.re = { o: "b", d: u.d, f: "baches", n: u.dens, r: u.radio, h: 0.11, s, p: P });
      const T = { q: u.q === "borrar" ? null : u.q, d: CM[u.q] ? "p" : u.d, r: u.radio, p: P, a: u.op };
      if (ba) {
        const L = rlBaches({ ...T, q: "p_barro", a: 1, f: "baches", n: u.dens });
        ed3.pt.push(...L);
        ed3.tr.pi = L[0], ed3.tr.p2 = L[1];
      } else ed3.pt.push(ed3.tr.pi = T);
    }
    ed3TrazoPunto(P[0]);
  }
  function ed3TrazoPunto(p) {
    const t = ed3.tr;
    if (t.re) {
      const c = rlPunto(t.re, t.st, p[0], p[1], t.n);
      if (c) t.caja = t.caja ? [Math.min(t.caja[0], c[0]), Math.max(t.caja[1], c[1]), Math.min(t.caja[2], c[2]), Math.max(t.caja[3], c[3])] : c;
      else if (!t.n) ed3Msg(t.re.f === "ondas" ? "Pasá la brocha sobre el camino." : "Para mover la pista, pasá la brocha sobre el camino.");
    }
    t.pi && ptPunto(t.pi, p[0], p[1]);
    t.p2 && ptPunto(t.p2, p[0], p[1]);
    t.n++;
    if (performance.now() - t.t > 90) ed3TrazoVer();
    else t.pend = t.pend || setTimeout(ed3TrazoVer, 100);
  }
  function ed3TrazoVer() {
    const t = ed3.tr;
    if (!t) return;
    clearTimeout(t.pend);
    t.pend = 0;
    if (t.caja) {
      const a = t.caja, b = t.co;
      rlVista(a), t.caja = null;
      t.co = b ? [Math.min(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.max(a[3], b[3])] : a;
    }
    t.pi && ptVista();
    t.t = performance.now();
  }
  function ed3TrazoMover(h) {
    const t = ed3.tr, T = t && (t.re || t.pi);
    if (!T) return;
    const u = T.p[T.p.length - 1], paso = Math.max(0.4, T.r * rlPaso(T));
    let d = Math.hypot(h.x - u[0], h.z - u[1]), x = u[0], z = u[1];
    for (let n = 0; d >= paso && n < 60; n++) {
      x += (h.x - x) * paso / d, z += (h.z - z) * paso / d;
      const p = [+x.toFixed(2), +z.toFixed(2)];
      T.p.push(p);
      ed3TrazoPunto(p);
      d = Math.hypot(h.x - x, h.z - z);
    }
  }
  function ed3TrazoFin() {
    const t = ed3.tr;
    if (!t) return;
    ed3TrazoVer();
    ed3.tr = null;
    const w = ed3.world;
    w.__jz = JSON.stringify(ed3.tz);
    w.__jp = JSON.stringify(ed3.pt);
    // si se esculpió cerca de un río, queda avisado: el cauce se rehace con el botón
    if (t.re && riMira()) ed3Msg("El relieve cambió cerca del río. Cuando termines, tocá «Actualizar el río».");
    if (t.re) rlApoyos(), t.co && coZona(t.co) && ptVista(), ed3Ground();
    else {
      const S = game && game.scene;
      if (S && S.grass && S.grass.cells) S.grass.cells.clear(), S.grass._last.set(1e9, 0, 0);
    }
  }
  /** Mapa de pintura para el .zip */
  async function ptExport(files, J, tx) {
    const M = ed3.world.__pt;
    if (!M || !ed3.pt.length && !ed3.rio.length && !ed3.world.__au) return 0;
    const us = new Set();
    for (let i = 0; i < M.a.length; i += 2) M.a[i + 1] > 8 && us.add(M.a[i]);
    if (!us.size) return 0;
    const lista = [];
    for (const k of [0, 2]) {
      const px = new Uint8ClampedArray(M.nx * M.nz * 4);
      for (let i = 0; i < px.length; i += 4) px[i] = M.a[i + k + 1] > 8 ? M.a[i + k] : 0, px[i + 1] = M.a[i + k + 1] > 8 ? M.a[i + k + 1] : 0, px[i + 3] = 255;
      files.push({ name: k ? "pintura_2.png" : "pintura.png", data: await expRgbaToPng(px, M.nx, M.nz) });
    }
    // textura "neutra" (media gris) y su color aparte: en RBR el color por vértice es común a las dos texturas de la mezcla
    const claro = 0.62;
    for (const i of us) {
      const ref = M.refs[i], S = ED3_PAL[ref] && ED3_PAL[ref].su ? 2048 : 1024;
      if (CM[ref]) {
        // tipo de pista: lleva sus tramos y se apoya a lo largo del camino
        if (ed3.world.road) lista.push({ ...await cmExport(files, ed3.world.road.halfWidth, ref), id: i });
        continue;
      }
      const P = ED3_PAL[ref], t = P ? null : await tx(ref);
      if (!P && !t) continue;
      const cv = await ptLienzo(ref, S), cx = cv.getContext("2d"), im = cx.getImageData(0, 0, S, S), D = im.data, m = [0, 0, 0], n = P ? P.arch || ref.slice(2) : "u" + i;
      const masc = await ptMasc(ref, S, D);
      for (let p2 = 0; p2 < D.length; p2 += 4) for (let c = 0; c < 3; c++) m[c] += D[p2 + c];
      for (let c = 0; c < 3; c++) m[c] = Math.max(8, m[c] / (S * S));
      // un canal muy claro no puede pasar de 1 en el vértice: se deja más clara la textura
      const cl = Math.max(claro, Math.max(...m) / 255);
      for (let p2 = 0; p2 < D.length; p2 += 4) for (let c = 0; c < 3; c++) D[p2 + c] = D[p2 + c] * cl * 255 / m[c];
      cx.putImageData(im, 0, 0);
      const b = await new Promise((ok) => cv.toBlob(ok, "image/jpeg", 0.92)), f = "texturas/pintura_" + n + ".jpg", fm = "texturas/mascp_" + n + ".jpg";
      files.push({ name: f, data: new Uint8Array(await b.arrayBuffer()) }, { name: fm, data: await expGris(masc, S) });
      lista.push({ id: i, nombre: P ? n : t.nombre, file: f, metros: P ? P.metros : t.metros, suelo: P ? P.suelo : t.suelo, masc: fm, ...P && P.foto ? { foto: ed3.au.tinte } : {}, ...P && P.banq ? { banq: true } : {}, ...P && P.su ? { proc: true, doble: true } : {}, color: m.map((x) => +(x / 255 / cl).toFixed(4)) });
    }
    J.pintura = { file: "pintura.png", file2: "pintura_2.png", nx: M.nx, nz: M.nz, paso: M.c, x0: M.x0, z0: M.z0, lista };
    return lista.length;
  }
