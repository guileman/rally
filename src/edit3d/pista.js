  // src/edit3d/pista.js
  // Pista completa, de borde a borde, generada por ruido. De cada tipo salen 4 tramos distintos que empiezan y terminan
  // igual: se ponen uno tras otro en orden salteado y no se nota la repetición. ed3.pista guarda el id ("c_...").
  var CM = {
    c_ripio_fino: { nombre: "Ripio compactado", g: "Ripio", surf: 0, piso: "GRAVEL_FINE_SHALLOW", suelo: "GRAVEL" },
    c_ripio_suelto: { nombre: "Ripio suelto", g: "Ripio", surf: 0, piso: "GRAVEL_COARSE_DEEP", suelo: "GRAVEL" },
    c_ripio_tierra: { nombre: "Ripio con tierra", g: "Ripio", surf: 0, piso: "GRAVEL_MEDIUM_SHALLOW", otro: "DIRT_HARD", suelo: "GRAVEL" },
    c_ripio_gris: { nombre: "Ripio gris partido", g: "Ripio", surf: 0, piso: "GRAVEL_MEDIUM_SHALLOW", otro: "DIRT_HARD", suelo: "GRAVEL" },
    c_tierra: { nombre: "Tierra compactada", g: "Tierra", surf: 1, piso: "DIRT_HARD", suelo: "DIRT" },
    c_tierra_huellas: { nombre: "Tierra blanda con huellas", g: "Tierra", surf: 1, piso: "DIRT_SOFT", suelo: "DIRT" },
    c_tierra_calle: { nombre: "Calle de tierra", g: "Tierra", surf: 1, piso: "DIRT_HARD", suelo: "DIRT" },
    c_pav_nuevo: { nombre: "Pavimento nuevo", g: "Pavimento", surf: 4, piso: "TARMAC_FINE_CLEAN", suelo: "ASPHALT" },
    c_pav_gastado: { nombre: "Pavimento gastado", g: "Pavimento", surf: 4, piso: "TARMAC_MEDIUM_CLEAN", suelo: "ASPHALT" },
    c_pav_viejo: { nombre: "Pavimento viejo", g: "Pavimento", surf: 4, piso: "TARMAC_COARSE_SPRINKLED", otro: "GRAVEL_MEDIUM_SHALLOW", suelo: "ASPHALT" },
    c_pav_grava: { nombre: "Pavimento viejo sobre grava gris", g: "Pavimento", surf: 4, piso: "TARMAC_COARSE_SPRINKLED", otro: "GRAVEL_MEDIUM_SHALLOW", suelo: "ASPHALT" }
  };
  // adentro de los baches: sale de la pista de todo el tramo. No aparece en las listas de tipos
  Object.defineProperty(CM, "c_bache", { enumerable: false, get: () => {
    const B = CM[ed3.pista], pav = B && B.g === "Pavimento", t = !B && ed3.pista ? ed3.tex.get(ed3.pista) : null, sm = { ASPHALT: 1, ROCK: 1 }[t && t.suelo];
    return { nombre: "Bache", g: "Bache", surf: B && !pav ? B.surf : 0, piso: B && !pav ? B.piso : "GRAVEL_MEDIUM_SHALLOW", suelo: B && !pav ? B.suelo : t && !sm ? t.suelo : "GRAVEL" };
  } });
  // color medio del ripio y de la tierra de cada tipo
  var CM_TONO = {
    c_ripio_fino: [[178, 147, 115], [172, 134, 100]],
    c_ripio_suelto: [[172, 146, 118], [170, 130, 95]],
    c_ripio_tierra: [[174, 142, 110], [168, 128, 93]],
    c_ripio_gris: [[162, 157, 152], [182, 171, 161]],
    c_tierra: [[172, 140, 108], [168, 129, 95]],
    c_tierra_huellas: [[160, 128, 98], [152, 114, 82]],
    c_tierra_calle: [[160, 145, 138], [179, 164, 152]],
    c_pav_nuevo: [[168, 141, 113], [160, 122, 88]],
    c_pav_gastado: [[166, 140, 113], [158, 121, 88]],
    c_pav_viejo: [[158, 136, 112], [152, 120, 91]],
    c_pav_grava: [[134, 134, 134], [134, 131, 127]]
  };
  // piedras sueltas por metro cuadrado
  var CM_PIED = { c_ripio_fino: 60, c_ripio_suelto: 110, c_ripio_tierra: 70, c_tierra: 20, c_tierra_huellas: 12 };
  /** Piedras sueltas de 1 a 7 cm dibujadas una por una: contorno irregular, caras con luz y sombra al pie. Las que caen cerca
      de las puntas son las mismas en los 4 tramos, así ninguna queda cortada en la unión. */
  function cmPiedras(D, S, W, hw, va, id) {
    const n = Math.round(CM_PIED[id] * W * W), px = S / W, G5 = [[182, 167, 147], [196, 166, 133], [176, 136, 106], [230, 216, 194], [138, 121, 105]], P5 = [0.3, 0.62, 0.78, 0.92, 1];
    const tr = [];
    for (let i = 0; i < n; i++) {
      const h = (q) => rlHash(i, q, 700), u = h(1), punta = u < 0.12, s = punta ? 700 : 800 + va * 37, H = (q) => rlHash(i, q, s);
      const v = punta ? (H(2) - 0.5) * 0.12 : 0.06 + 0.88 * H(2), off = (H(3) - 0.5) * W;
      const w1 = 0.1 * Math.sin(6.2832 * (v + 0.13)) + 0.05 * Math.sin(6.2832 * (3 * v + 0.4)), w2 = 0.09 * Math.sin(6.2832 * (v + 0.3)) + 0.05 * Math.sin(6.2832 * (2 * v + 0.7)), hu = 1 - rlSS(0.2, 0.62, Math.min(Math.abs(off + 0.8 + w1), Math.abs(off - 0.8 + w2)));
      // las ruedas las corren al medio y a los bordes; además van en manchones
      const man = rlRuido(off * 0.9 + 40, v * 9 + (punta ? 0 : 20 + va * 13), 61);
      if (H(4) < hu * 0.82 || H(5) > 0.25 + 1.3 * man) continue;
      const g = H(6);
      tr.push([off, v, 0.007 + 0.032 * g * g * g + 0.005 * H(7), H(8) * 6.2832, 0.62 + 0.35 * H(9), H(10), H(11) * 6.2832, H(12) * 6.2832, H(13)]);
    }
    tr.sort((a, b) => a[2] - b[2]);
    for (const [off, v, r, g, as, ct, fa, fb, lu] of tr) {
      cmPiedra(D, S, (off / W + 0.5) * S, (1 - v) * S, r * px, g, as, G5[P5.findIndex((q) => ct <= q)], 0.86 + 0.28 * lu, fa, fb, 0.5, 1, 0);
    }
  }
  /** Dibuja una piedra: centro y radio en píxeles, giro, aplastado, color, luz, dos fases del contorno, sombra al pie, opacidad y
      cantidad de lados (0 = canto rodado). */
  function cmPiedra(D, S, X, Y, R, g, as, C, k0, fa, fb, som, op, lad, vol = 1) {
    const e = Math.ceil(R * 1.9 + 2), co = Math.cos(g), si = Math.sin(g), ca = Math.cos(fa), sa = Math.sin(fa), bo = Math.max(0.12, 1 / R), pa = lad ? 6.2832 / lad : 0;
    const cubre = (dx, dy) => {
      const a = (dx * co + dy * si) / R, b = (-dx * si + dy * co) / (R * as), t = Math.atan2(b, a), d = Math.hypot(a, b);
      if (!lad) return d / (1 + 0.13 * Math.sin(2 * t + fa) + 0.1 * Math.sin(3 * t + fb) + 0.05 * Math.sin(5 * t + fa + fb));
      const u = ((t + fb + 0.3 * Math.sin(t + fa) + 12.5664) % pa) - pa / 2;
      return d * Math.cos(u) / (1.12 * Math.cos(pa / 2) + 0.1 * Math.sin(2 * t + fa));
    };
    for (let y = Math.floor(Y - e); y <= Y + e; y++) for (let x = Math.max(0, Math.floor(X - e)); x <= Math.min(S - 1, X + e); x++) {
      const p = (((y % S) + S) % S * S + x) * 4, dx = x + 0.5 - X, dy = y + 0.5 - Y;
      if (dx * dx + dy * dy > e * e) continue;
      const d = cubre(dx, dy);
      if (som > 0) {
        const so = som * (1 - rlSS(0.75, 1.35, cubre(dx - R * 0.38, dy - R * 0.38)));
        if (so > 0) for (let c = 0; c < 3; c++) D[p + c] *= 1 - so;
      }
      if (d >= 1 + bo) continue;
      // luz desde arriba a la izquierda; una arista parte la piedra en dos caras
      const nx = dx / R, ny = dy / R, ar = nx * ca + ny * sa, l = k0 * (1.02 - vol * (0.3 * (nx + ny) * 0.7 + 0.16 * rlSS(0.1, 0.22, ar) + 0.16 * rlSS(0.7, 1, d))) * (0.93 + 0.14 * rlHash(x, y, 77)), al = op * (1 - rlSS(1 - bo, 1 + bo, d));
      for (let c = 0; c < 3; c++) D[p + c] += (C[c] * l - D[p + c]) * al;
    }
  }
  // cada tramo del ripio gris tiene su carácter: parejo, muy pedregoso, terroso y con la huella corrida
  var CM_GRIS = [0, 0.2, -0.2, 0.05];
  /** Cuánta piedra partida hay en un punto, 0..1: se junta en el medio y en los bordes, falta donde pisan las ruedas y va en
      manchones. ao = distancia al eje, hu = huella, n2 y n4 = ruidos del tramo. */
  var cmPartida = (ao, hw, hu, n2, n4, ca) => Math.max(0.12, Math.min(1, 0.6 + 0.25 * rlSS(hw * 0.6, hw * 0.95, ao) + 0.12 * (1 - rlSS(0.2, 0.5, ao)) - (0.44 - ca * 0.8) * hu + (n2 - 0.5) * 1.2 + (n4 - 0.5) * 0.8 + ca));
  /** Piedra partida gris incrustada en la tierra, de 5 mm a 5 cm, con algunas sueltas, blancas y pedacitos de ladrillo. */
  function cmPartido(D, S, W, hw, va, G, f2, f4, mk) {
    const px = S / W, PAL = [[130, 133, 137], [152, 152, 150], [110, 113, 118], [168, 163, 156], [90, 93, 98], [140, 122, 108], [232, 227, 220], [198, 124, 96]], PP = [0.3, 0.55, 0.74, 0.87, 0.93, 0.965, 0.992, 1];
    const n = Math.round(1900 * W * W), tr = [];
    for (let i = 0; i < n; i++) {
      const u = rlHash(i, 1, 900), punta = u < 0.12, s = punta ? 900 : 940 + va * 37, H = (q) => rlHash(i, q, s);
      const v = punta ? (H(2) - 0.5) * 0.12 : 0.06 + 0.88 * H(2), off = (H(3) - 0.5) * W, vm = (v + 1) % 1;
      const w1 = 0.1 * Math.sin(6.2832 * (v + 0.13)) + 0.05 * Math.sin(6.2832 * (3 * v + 0.4)), w2 = 0.09 * Math.sin(6.2832 * (v + 0.3)) + 0.05 * Math.sin(6.2832 * (2 * v + 0.7)), hu = 1 - rlSS(0.2, 0.62, Math.min(Math.abs(off + 0.8 + w1), Math.abs(off - 0.8 + w2)));
      const p = Math.min(G - 1, vm * G | 0) * G + Math.min(G - 1, (off / W + 0.5) * G | 0), de = mk ? mk[p] * 0.9 : cmPartida(Math.abs(off), hw, hu, f2[p], f4[p], CM_GRIS[va % 4] * cmVent(vm));
      if (H(4) > de) continue;
      const g = H(5), r = 0.003 + 0.0058 * H(6) + 0.015 * g * g * g * g;
      // las grandes y las de los manchones quedan sueltas arriba; el resto, tapadas a medias por el polvo
      tr.push([off, v, r, H(7), H(8), H(9), H(10), H(11), H(12), H(13) < 0.08 + 0.3 * de * de]);
    }
    tr.sort((a, b) => a[9] - b[9] || a[2] - b[2]);
    const C = [0, 0, 0];
    for (const [off, v, r, a, b, ct, fa, fb, lu, su] of tr) {
      const Q = PAL[PP.findIndex((q) => ct <= q)], po = su ? 0.05 : 0.12 + 0.4 * a, R = r * px;
      C[0] = Q[0] + (182 - Q[0]) * po, C[1] = Q[1] + (171 - Q[1]) * po, C[2] = Q[2] + (161 - Q[2]) * po;
      cmPiedra(D, S, (off / W + 0.5) * S, (1 - v) * S, R, a * 6.2832, 0.55 + 0.42 * b, C, 0.88 + 0.26 * lu, fa * 6.2832, fb * 6.2832, su ? 0.42 : 0.16, Math.min(1, R / 1.3), 4 + (b * 3 | 0), su ? 0.9 : 0.5);
    }
  }
  /** Piedritas incrustadas en la calle de tierra: blancas, grises, azuladas y pedacitos de ladrillo, casi al ras. */
  function cmEsquirlas(D, S, W, va) {
    const px = S / W, PAL = [[226, 224, 219], [186, 184, 182], [146, 148, 152], [104, 109, 117], [84, 88, 96], [186, 118, 98]], PP = [0.2, 0.4, 0.62, 0.82, 0.95, 1], tr = [];
    for (let i = 0, n = Math.round(60 * W * W); i < n; i++) {
      const punta = rlHash(i, 1, 1300) < 0.12, s = punta ? 1300 : 1340 + va * 37, H = (q) => rlHash(i, q, s), g = H(4);
      const v = punta ? (H(2) - 0.5) * 0.12 : 0.06 + 0.88 * H(2), off = (H(3) - 0.5) * W;
      // van en manchones
      if (H(5) > 0.3 + 1.1 * rlRuido(off * 0.8 + 30, v * 8 + (punta ? 0 : 20 + va * 13), 67)) continue;
      tr.push([off, v, 0.005 + 0.007 * H(6) + 0.022 * g ** 6, H(7), H(8), H(9), H(10), H(11), H(12)]);
    }
    tr.sort((a, b) => a[2] - b[2]);
    for (const [off, v, r, a, b, ct, fa, fb, lu] of tr) {
      const Q = PAL[PP.findIndex((q) => ct <= q)], po = 0.3 * lu, R = r * px, C = Q.map((q, c) => q + (CM_TONO.c_tierra_calle[1][c] - q) * po);
      cmPiedra(D, S, (off / W + 0.5) * S, (1 - v) * S, R, a * 6.2832, 0.5 + 0.45 * b, C, 0.96 + 0.1 * lu, fa * 6.2832, fb * 6.2832, 0.2, Math.min(1, R / 1.1), 4 + (b * 3 | 0), 0.45);
    }
  }
  var cmCorto = (n) => n.replace("Pavimento viejo sobre grava gris", "Pav. y grava").replace("Pavimento", "Pav.").replace("Tierra compactada", "Tierra firme").replace("Tierra blanda con huellas", "T. blanda").replace("Ripio compactado", "R. firme").replace("Ripio suelto", "R. suelto").replace("Ripio gris partido", "R. gris").replace("Ripio con tierra", "R. y tierra");
  var CM_NV = 4, CM_BORDE = 0.9, cmCache = /* @__PURE__ */ new Map();
  /** Qué tramo va en cada lugar: al azar, sin repetir el anterior ni el previo. */
  var cmOrden = (() => {
    const L = [0];
    for (let i = 1; i < 2048; i++) {
      let v = Math.floor(rlHash(i, 77, 5) * CM_NV);
      while (v === L[i - 1] || v === L[i - 2] && rlHash(i, 3, 9) < 0.75) v = (v + 1) % CM_NV;
      L.push(v);
    }
    return L;
  })();
  /** Mapa de ruido suave G x G, periódico a lo largo; nu, nv = celdas a lo ancho y a lo largo. */
  function cmRuido(G, nu, nv, s, oct = 3) {
    const F = new Float32Array(G * G);
    let amp = 1, tot = 0;
    for (let o = 0; o < oct; o++, nu *= 2, nv *= 2, amp *= 0.5) {
      tot += amp;
      const nU = Math.ceil(nu) + 3, T = new Float32Array(nU * nv);
      for (let j = 0; j < nv; j++) for (let i = 0; i < nU; i++) T[j * nU + i] = rlHash(i, j, s + o * 19);
      const SX = Float32Array.from({ length: G }, (_, x) => 0.45 * Math.sin(x / G * nu * 2.7 + s) + 0.3 * Math.sin(x / G * nu * 1.3 + 1.7 * s) + nv);
      for (let y = 0; y < G; y++) {
        const t = 6.2832 * y / G, d1 = 0.45 * Math.sin(t * Math.max(1, Math.round(nv * 0.6)) + s) + 0.3 * Math.sin(t * Math.max(1, Math.round(nv * 0.37)) + 2 * s);
        for (let x = 0; x < G; x++) {
          // coordenadas onduladas: sin esto el ruido de grilla se ve en cuadrados
          const x0 = x / G * nu, fx = Math.max(0, Math.min(nu + 0.99, x0 + d1 + 0.75)), fy = (y / G * nv + SX[x]) % nv, j = Math.floor(fy), v = fy - j, b = v * v * (3 - 2 * v), r0 = j % nv * nU, r1 = (j + 1) % nv * nU;
          const i = Math.floor(fx), u = fx - i, a = u * u * (3 - 2 * u);
          F[y * G + x] += amp * ((T[r0 + i] * (1 - a) + T[r0 + i + 1] * a) * (1 - b) + (T[r1 + i] * (1 - a) + T[r1 + i + 1] * a) * b);
        }
      }
    }
    for (let p = 0; p < F.length; p++) F[p] /= tot;
    return F;
  }
  /** Ventana: 0 en las dos puntas del tramo (donde todos son iguales), 1 en el medio. */
  var cmVent = (v) => rlSS(0, 0.14, v) * rlSS(0, 0.14, 1 - v);
  /** Ruido propio de cada tramo que en las puntas coincide con el de los demás. */
  function cmCampo(G, nu, nv, s, va, oct) {
    const A = cmRuido(G, nu, nv, s, oct), B = cmRuido(G, nu, nv, s + 101 * (va + 1), oct);
    for (let y = 0; y < G; y++) {
      const w = cmVent((y + 0.5) / G), n = 1 / Math.sqrt(w * w + (1 - w) * (1 - w));
      for (let x = 0; x < G; x++) {
        const p = y * G + x;
        A[p] = (A[p] * (1 - w) + B[p] * w - 0.5) * n + 0.5;
      }
    }
    return A;
  }
  /** Distancia (m) a la rajadura más cercana: bordes de celdas irregulares de "t" metros. */
  function cmGrietas(G, W, H, t, s, onda) {
    const nu = Math.ceil(W / t) + 1, nv = Math.max(2, Math.round(H / t)), th = H / nv, D = new Float32Array(G * G), o1 = cmRuido(G, W / t * 2.2, nv * 2, s + 5, 4), o2 = cmRuido(G, W / t * 2.2, nv * 2, s + 6, 4);
    const px = [], py = [];
    for (let j = 0; j < nv; j++) for (let i = -1; i <= nu; i++) px.push((i + 0.1 + 0.8 * rlHash(i + 9, j, s)) * t), py.push((j + 0.1 + 0.8 * rlHash(i + 9, j, s + 1)) * th);
    const nU = nu + 2;
    for (let y = 0; y < G; y++) for (let x = 0; x < G; x++) {
      const p = y * G + x, X = x / G * W + (o1[p] - 0.5) * onda * t, Y = y / G * H + (o2[p] - 0.5) * onda * t, ci = Math.floor(X / t), cj = Math.floor(Y / th);
      let a = 1e9, b = 1e9, ax = 0, ay = 0, bx = 0, by = 0;
      for (let j = cj - 1; j <= cj + 1; j++) for (let i = ci - 1; i <= ci + 1; i++) {
        if (i < -1 || i > nu) continue;
        const k = (j % nv + nv) % nv, q = k * nU + i + 1, sx = px[q] - X, sy = py[q] + (j - k) * th - Y, d = sx * sx + sy * sy;
        if (d < a) b = a, bx = ax, by = ay, a = d, ax = sx, ay = sy;
        else if (d < b) b = d, bx = sx, by = sy;
      }
      D[p] = b > 1e8 ? 9 : Math.abs((b - a) / (2 * Math.hypot(bx - ax, by - ay) + 1e-6));
    }
    return D;
  }
  /** Los 4 tramos de un tipo. Devuelve { cv: [lienzos], ancho, largo, mapa: [16x16 de "0"/"1"], color }. */
  function cmTiras(id, S, hw, nv = CM_NV) {
    const k = cmClave(id, S, hw, nv);
    if (!cmCache.has(k)) cmCache.set(k, id === "c_bache" ? cmBache(S, hw, nv) : cmHacer(id, S, hw, nv));
    return cmCache.get(k);
  }
  var cmClave = (id, S, hw, nv) => (id === "c_bache" ? id + ">" + (ed3.pista || settings.roadSurface) : id) + ":" + S + ":" + hw + ":" + nv + ":" + (PK.info || "");
  /** Color medio (0..255) de la calzada de todo el tramo, sin las banquinas. */
  async function cmTono(hw, S) {
    // para exportar sobre la pista original va gris: el importador le da el color que tiene el camino en cada lugar
    if (S === 2048 && !ed3.pista) return [158, 158, 158];
    const t = ed3.pista && ed3.tex.get(ed3.pista), m = [0, 0, 0];
    let c, x0 = 0, x1 = 256, n = 0;
    if (t) {
      c = document.createElement("canvas");
      c.width = c.height = 256;
      c.getContext("2d").drawImage(await createImageBitmap(t.blob), 0, 0, 256, 256);
    } else {
      const q = await cmTiras(CM[ed3.pista] ? ed3.pista : +settings.roadSurface === 1 ? "c_tierra" : "c_ripio_fino", 256, hw, 1), b = 256 * (1 - 1.5 * hw / q.ancho) / 2;
      c = q.cv[0], x0 = Math.round(b), x1 = Math.round(256 - b);
    }
    const D = c.getContext("2d").getImageData(0, 0, 256, 256).data;
    for (let y = 0; y < 256; y++) for (let x = x0; x < x1; x++, n++) for (let k = 0; k < 3; k++) m[k] += D[(y * 256 + x) * 4 + k];
    return m.map((q) => q / n);
  }
  /** Fondo de los baches: el color de la pista, más oscuro, con la piedra casi al doble de tamaño y cantos sueltos. */
  async function cmBache(S, hw, nvar) {
    const W = 2 * (hw + CM_BORDE), G = Math.min(1024, S), Sb = Math.min(1024, S), px = S / W, to = await cmTono(hw, S), C = await expCapa("gravelfino", 4, Sb), cvs = [], tot = [0, 0, 0], me = [0, 0, 0];
    for (let p = 0; p < C.F.length; p++) me[p % 3] += C.F[p] / (C.F.length / 3);
    const lu0 = (to[0] + to[1] + to[2]) / 3, lm = (me[0] + me[1] + me[2]) / 3, q = Math.max(1, Math.round(W / (C.m * 1.9))) * Sb / S;
    for (let va = 0; va < nvar; va++) {
      const f1 = cmCampo(G, W / 1.1, Math.round(W / 1.1), 611, va, 2), f2 = cmCampo(G, W / 0.6, Math.round(W / 0.6), 623, va, 3), cv = document.createElement("canvas");
      cv.width = cv.height = S;
      const cx = cv.getContext("2d"), im = cx.createImageData(S, S), D = im.data;
      for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
        const yy = S - 1 - y, g = (yy * G / S | 0) * G + (x * G / S | 0), a = (yy * q % Sb | 0) * Sb + (x * q % Sb | 0), b = ((yy * q + 0.37 * Sb) % Sb | 0) * Sb + ((x * q + 0.61 * Sb) % Sb | 0), t = rlSS(-0.14, 0.14, (f1[g] - 0.5) * 2.4 + (C.H[b] - C.H[a]) * 0.6), p = (y * S + x) * 4;
        // zonas con más humedad, más oscuras
        const os = (lu0 < 110 ? 0.78 : 0.6) - 0.16 * rlSS(0.4, 0.7, f2[g]), l = (C.F[a * 3] + C.F[a * 3 + 1] + C.F[a * 3 + 2]) / 3 * (1 - t) + (C.F[b * 3] + C.F[b * 3 + 1] + C.F[b * 3 + 2]) / 3 * t;
        for (let k = 0; k < 3; k++) D[p + k] = to[k] * os * (0.25 + 0.75 * l / lm);
        D[p + 3] = 255;
      }
      const tr = [], K = [0, 0, 0];
      for (let i = 0, n = Math.round(190 * W * W); i < n; i++) {
        const u = rlHash(i, 1, 640), punta = u < 0.12, s = punta ? 640 : 660 + va * 37, H = (e) => rlHash(i, e, s), g = H(4);
        tr.push([(H(3) - 0.5) * W, punta ? (H(2) - 0.5) * 0.12 : 0.06 + 0.88 * H(2), 0.012 + 0.012 * H(5) + 0.036 * g ** 4, H(6), H(7), H(8), H(9), H(10), H(11)]);
      }
      tr.sort((a, b) => a[2] - b[2]);
      for (const [off, v, r, a, b, c, fa, fb, lu] of tr) {
        // cada canto tira un poco al gris y queda más claro que el fondo, pero más oscuro que la pista
        const l = 0.56 + 0.34 * c, gr = (to[0] + to[1] + to[2]) / 3;
        for (let k = 0; k < 3; k++) K[k] = (to[k] * 0.78 + gr * 0.22) * l;
        cmPiedra(D, S, (off / W + 0.5) * S, (1 - v) * S, r * px, a * 6.2832, 0.6 + 0.35 * b, K, 0.88 + 0.26 * lu, fa * 6.2832, fb * 6.2832, 0.5, 1, c < 0.5 ? 0 : 5, 1);
      }
      for (let p = 0; p < S * S; p += 7) for (let k = 0; k < 3; k++) tot[k] += D[p * 4 + k];
      cx.putImageData(im, 0, 0);
      cvs.push(cv);
      await expYield();
    }
    const nt = Math.ceil(S * S / 7) * nvar;
    return { cv: cvs, ancho: W, largo: W, mapas: cvs.map(() => "0".repeat(256)), color: tot.map((x) => +(x / nt / 255).toFixed(4)), tono: to };
  }
  async function cmHacer(id, S, hw, nvar) {
    const A = hw + CM_BORDE, W = 2 * A, G = Math.min(1024, S), Sb = Math.min(1024, S), ss = rlSS, pav = CM[id].g === "Pavimento", nuevo = id === "c_pav_nuevo", grava = id === "c_pav_grava", viejo = id === "c_pav_viejo" || grava;
    const media = (C) => {
      const m = [0, 0, 0];
      for (let p = 0; p < C.F.length; p++) m[p % 3] += C.F[p];
      return m.map((x) => x / (C.F.length / 3));
    };
    const cap = async (kind, seed) => {
      const C0 = await expCapa(kind, seed, Sb), C = { ...C0, F: new Float32Array(C0.F.length) }, me = media(C0), lm = me[0] * 0.3 + me[1] * 0.59 + me[2] * 0.11;
      // ocres de camino serrano: el claro y oscuro sale de la textura, el color de esta tabla y queda parte del matiz de cada piedra
      const to = CM_TONO[id][kind === "dirt" ? 1 : 0];
      for (let p = 0; p < C.F.length; p += 3) {
        const l = (C0.F[p] * 0.3 + C0.F[p + 1] * 0.59 + C0.F[p + 2] * 0.11) / lm;
        for (let c = 0; c < 3; c++) C.F[p + c] = to[c] * (l + (C0.F[p + c] / me[c] - l) * (grava ? 0.2 : 0.7));
      }
      C.me = media(C);
      C.n = Math.max(1, Math.round(W / (C.m * (kind === "gravel" ? 1.6 : 1))));
      return C;
    };
    // asfalto: piedritas y poros por ruido, sin foto que se repita
    const asfalto = () => {
      const a = cmRuido(Sb, W / 0.022, Math.round(W / 0.022), 71, 1), F = new Float32Array(Sb * Sb * 3), H = new Float32Array(Sb * Sb), me = [0, 0, 0], con = nuevo ? 0.5 : viejo ? 0.95 : 0.8;
      for (let p = 0; p < H.length; p++) {
        const h1 = rlHash(p % Sb, p / Sb | 0, 91), h2 = rlHash(p % Sb, p / Sb | 0, 92), h = H[p] = a[p] * 0.6 + h1 * 0.4;
        let l = 100 * (1 + (h - 0.5) * con);
        if (h2 > 0.985) l *= nuevo ? 1.35 : 1.5;
        else if (h2 < 0.03) l *= 0.6;
        const q = (h1 - 0.5) * 5;
        F[p * 3] = l + q, F[p * 3 + 1] = l, F[p * 3 + 2] = l - q;
        for (let c = 0; c < 3; c++) me[c] += F[p * 3 + c] / H.length;
      }
      return { F, H, me, n: 1 };
    };
    const T = await cap("dirt", 3), R = await cap(id === "c_ripio_suelto" || grava ? "gravel" : "gravelfino", 4), Q = pav ? asfalto() : null;
    // tinte de la tierra parecido al del ripio, para que combinen
    const kt = R.me.map((x, c) => 0.6 * x / T.me[c] + 0.4), gris = pav ? (nuevo ? [66, 65, 64] : grava ? [98, 98, 99] : viejo ? [112, 109, 104] : [96, 96, 97]) : null;
    const o3 = [0, 0, 0], u3 = [0, 0, 0];
    // muestra de una capa en dos posiciones, elegidas por ruido y por la altura de las piedras: rompe la repetición de la foto
    let hOut = 0;
    const toma = (C, x, y, f, out, o) => {
      const q = C.n * Sb / S, a = ((y * q + o * 131 | 0) % Sb) * Sb + (x * q + o * 57 | 0) % Sb, b = ((y * q + 0.37 * Sb + o * 71 | 0) % Sb) * Sb + (x * q + 0.61 * Sb + o * 29 | 0) % Sb;
      const t = ss(-0.14, 0.14, (f - 0.5) * 2.4 + (C.H[b] - C.H[a]) * 0.6);
      hOut = C.H[a] * (1 - t) + C.H[b] * t;
      for (let c = 0; c < 3; c++) out[c] = C.F[a * 3 + c] * (1 - t) + C.F[b * 3 + c] * t;
    };
    const cvs = [], mapas = [], tot = [0, 0, 0];
    for (let va = 0; va < nvar; va++) {
      const f1 = cmCampo(G, W / 1.1, Math.round(W / 1.1), 11, va, 2), f2 = cmCampo(G, W / 2.2, Math.max(2, Math.round(W / 2.2)), 23, va, 4), f3 = cmCampo(G, W / 0.5, Math.round(W / 0.5), 37, va, 3), f4 = cmCampo(G, W / 3.5, 2, 53, va, 3);
      const calle0 = id === "c_tierra_calle", f5 = calle0 ? cmCampo(G, W / 0.3, 2, 67, va, 3) : null;
      let g1 = null, g2 = calle0 ? cmGrietas(G, W, W, 0.13, 400 + va * 31, 0.9) : null, g3 = null, corte = 1;
      if (pav && !nuevo) {
        await expYield();
        g1 = cmGrietas(G, W, W, 1.9, 300 + va * 31, 1.1);
        g2 = cmGrietas(G, W, W, 0.17, 400 + va * 31, 0.9);
        g3 = cmGrietas(G, W, W, 3.4, 500 + va * 31, 0.8);
      }
      if (viejo) {
        // el corte sale de la distribución real: el ripio cubre siempre el 20 % de la calzada
        const h = [];
        for (let y = 0; y < G; y += 4) for (let x = 0; x < G; x += 4) if (Math.abs((x / G - 0.5) * W) < hw) h.push(f2[y * G + x] * 0.8 + f3[y * G + x] * 0.2);
        h.sort((a, b) => a - b);
        corte = h[Math.floor(h.length * 0.8)];
      }
      // remiendos: rectángulos de asfalto más nuevo, lejos de las puntas
      const rem = [];
      if (pav && !nuevo && va % 2 === (viejo ? 0 : 1)) for (let i = viejo ? 2 : 0, n = i + 1; i < n; i++) rem.push([(rlHash(va, i, 62) - 0.5) * 1.3 * hw, W * (0.25 + 0.5 * rlHash(va, i, 63)), 0.35 + 0.7 * rlHash(va, i, 64), 0.4 + 0.9 * rlHash(va, i, 65)]);
      const cv = document.createElement("canvas");
      cv.width = cv.height = S;
      const cx = cv.getContext("2d"), im = cx.createImageData(S, S), D = im.data, cuenta = new Float32Array(256), mk = grava ? new Float32Array(G * G) : null, px1 = W / S;
      for (let y = 0; y < S; y++) {
        // la fila de arriba de la imagen es el final del tramo
        const v = 1 - (y + 0.5) / S, yy = S - 1 - y, sm = v * W, w1 = 0.1 * Math.sin(6.2832 * (v + 0.13)) + 0.05 * Math.sin(6.2832 * (3 * v + 0.4)), w2 = 0.09 * Math.sin(6.2832 * (v + 0.3)) + 0.05 * Math.sin(6.2832 * (2 * v + 0.7)), ve = cmVent(v);
        const gy = yy / S * G, j0 = Math.floor(gy), fy = gy - j0, r0 = j0 * G, r1 = (j0 + 1) % G * G;
        for (let x = 0; x < S; x++) {
          const off = ((x + 0.5) / S - 0.5) * W, ao = Math.abs(off), gx = x / S * G, i0 = Math.floor(gx), fx = gx - i0, i1 = Math.min(G - 1, i0 + 1);
          const a00 = (1 - fx) * (1 - fy), a10 = fx * (1 - fy), a01 = (1 - fx) * fy, a11 = fx * fy;
          const L = (F) => F[r0 + i0] * a00 + F[r0 + i1] * a10 + F[r1 + i0] * a01 + F[r1 + i1] * a11;
          const n1 = L(f1), n2 = L(f2), n3 = L(f3), n4 = L(f4), hu = 1 - ss(0.2, 0.62, Math.min(Math.abs(off + 0.8 + w1), Math.abs(off - 0.8 + w2)));
          let r, g, b;
          if (pav) {
            // banquina: tierra con ripio
            const bo = nuevo ? hw + 0.02 + (n3 - 0.5) * 0.05 : viejo ? hw - 0.12 + (n3 - 0.5) * 0.5 + (n2 - 0.5) * 0.7 : hw + (n3 - 0.5) * 0.22, fuera = ss(bo - 0.012, bo + 0.012, ao);
            const pr = viejo ? n2 * 0.8 + n3 * 0.2 : 0, rip = viejo ? ss(corte - 0.006, corte + 0.006, pr) : 0;
            r = g = b = 0;
            if (fuera < 1 && rip < 1) {
              toma(Q, x, yy, n1, o3, 0);
              const h = hOut, me = Q.me;
              let l = 1 + (n4 - 0.5) * (nuevo ? 0.12 : 0.3) + (n2 - 0.5) * (nuevo ? 0.06 : 0.18);
              // paso de las ruedas: pulido en el nuevo, más oscuro y liso en el gastado
              l *= 1 - hu * (nuevo ? 0.05 : 0.1);
              l *= 1 - 0.1 * ss(hw * 0.8, hw, ao);
              let ro = 0, gri = 0;
              for (const q of rem) {
                const d = Math.max(Math.abs(off - q[0]) - q[2], Math.abs(sm - q[1]) - q[3]) + (n3 - 0.5) * 0.05;
                const e = 1 - ss(-0.01, 0.01, d);
                l *= 1 - 0.17 * e;
                gri = Math.max(gri, 0.5 * (1 - ss(0.006, 0.02, Math.abs(d))));
                ro = Math.max(ro, e);
              }
              if (g1) {
                const an = viejo ? 0.011 : 0.006, da = L(g1), db = L(g2), dc = L(g3);
                // rajaduras largas, solo en algunos sectores
                const ma = ss(viejo ? 0.4 : 0.5, viejo ? 0.5 : 0.6, n2 * 0.5 + n1 * 0.5) * ve;
                gri = Math.max(gri, ma * (1 - ss(an, an + 2 * px1 + 0.004, da)) * (0.7 + 0.3 * n3));
                // piel de cocodrilo: donde pisan las ruedas y alrededor del ripio
                const mb = Math.max(ss(viejo ? 0.5 : 0.6, viejo ? 0.6 : 0.68, n2 * 0.6 + n4 * 0.4 + hu * 0.09), viejo ? ss(corte - 0.09, corte - 0.02, pr) : 0) * ve;
                gri = Math.max(gri, mb * 0.85 * (1 - ss(an * 0.45, an * 0.45 + 2 * px1, db)));
                // rajaduras selladas con brea
                const mc = ss(0.52, 0.58, n4) * ve * (viejo ? 0.6 : 1), br = mc * (1 - ss(0.022, 0.034, dc + (n3 - 0.5) * 0.02));
                l *= 1 - 0.55 * br;
              }
              l *= (1 - 0.78 * gri);
              r = o3[0] / me[0] * gris[0] * l, g = o3[1] / me[1] * gris[1] * l, b = o3[2] / me[2] * gris[2] * l;
              // polvo claro sobre el pavimento
              const po = nuevo ? 0.06 * ss(hw - 0.6, hw, ao) : (viejo ? 0.34 : 0.2) * ss(0.45, 0.8, n4 * 0.5 + n3 * 0.3 + 0.35 * ss(hw * 0.55, hw, ao));
              r += (R.me[0] * 0.8 - r) * po, g += (R.me[1] * 0.78 - g) * po, b += (R.me[2] * 0.74 - b) * po;
              // líneas blancas: continuas a los costados y cortada en el centro
              const suave = px1 * 0.8, lin = (d, an) => 1 - ss(an - suave, an + suave, d), p2 = W / Math.max(1, Math.round(W / 7)), ds = Math.abs((sm + p2 * 0.25) % p2 - p2 / 2);
              let li = Math.max(lin(Math.abs(ao - (hw - 0.28)), 0.06), lin(ao, 0.06) * lin(ds, Math.min(1.5, p2 * 0.24)));
              if (li > 0) {
                // el desgaste come primero lo que sobresale del asfalto
                const des = nuevo ? 0.03 : viejo ? 0.62 : 0.3, q = (h - 0.5) * 0.5 + n3 * 0.55 + n1 * 0.45;
                li *= nuevo ? 0.96 : 1 - ss(1 - des - 0.12, 1 - des + 0.12, q);
                li *= (1 - 0.92 * gri) * (1 - ro);
                const bl = (nuevo ? 232 : viejo ? 186 : 206) * (0.9 + 0.2 * h);
                r += (bl - r) * li, g += (bl - g) * li, b += (bl * 0.98 - b) * li;
              }
            }
            const m = Math.max(fuera, rip);
            if (m > 0) {
              toma(R, x, yy, n1, u3, 1);
              const hr = hOut, tt = ss(-0.12, 0.12, (fuera > 0.5 ? 0.25 + ss(hw + 0.2, hw + 0.8, ao) * 0.6 : 0.2) + (n3 - 0.5) * 0.8 - hr);
              toma(T, x, yy, n2, o3, 2);
              // el borde del pavimento roto proyecta una sombra fina
              const so = viejo && fuera < 1 ? 1 - 0.45 * (1 - ss(0, 0.03, pr - corte)) : 1;
              for (let c = 0; c < 3; c++) {
                const z = (u3[c] * (1 - tt) + o3[c] * kt[c] * tt) * so;
                c === 0 ? r = r * (1 - m) + z * m : c === 1 ? g = g * (1 - m) + z * m : b = b * (1 - m) + z * m;
              }
            }
            if (mk && m > 0.5) mk[(yy * G / S | 0) * G + (x * G / S | 0)] = 1;
            if (viejo && ao < hw) cuenta[(yy * 16 / S | 0) * 16 + (x * 16 / S | 0)] += m;
          } else {
            const suelto = id === "c_ripio_suelto", mezcla = id === "c_ripio_tierra", tierra = CM[id].g === "Tierra", fl = id === "c_tierra_huellas", calle = id === "c_tierra_calle", grisP = id === "c_ripio_gris";
            toma(R, x, yy, n1, u3, 1);
            const hr = hOut;
            toma(T, x, yy, 1 - n1, o3, 2);
            const ht = hOut, bo = ss(hw * 0.72, hw, ao);
            let t, l = 1 + (n4 - 0.5) * 0.22;
            if (grisP) {
              // arenilla gris entre las piedras y tierra clara y lisa en la huella; las piedras se dibujan después
              const de = cmPartida(ao, hw, hu, n2, n4, CM_GRIS[va % 4] * ve);
              t = ss(-0.14, 0.14, 0.62 - 0.62 * de + (n3 - 0.5) * 0.7 - (hr - 0.5) * 0.9);
              // la tierra apisonada es lisa: casi sin grietas ni terrones, con arena fina
              const gr = 0.94 + 0.12 * rlHash(x, y, 311 + va);
              for (let c = 0; c < 3; c++) o3[c] = (T.me[c] + (o3[c] - T.me[c]) * 0.28) * gr;
              l = 1 + (n4 - 0.5) * 0.14 + (n3 - 0.5) * 0.1 + 0.03 * hu;
              if (de < 0.42) cuenta[(yy * 16 / S | 0) * 16 + (x * 16 / S | 0)]++;
            } else if (calle) {
              // tierra gris rosada, lisa y apisonada, con vetas a lo largo; piedrita violácea suelta contra el pasto
              const gr = 0.955 + 0.09 * rlHash(x, y, 331 + va), ve1 = L(f5), ori = ss(hw * 0.84, hw * 1.06, ao + (n3 - 0.5) * 0.5 + (n2 - 0.5) * 0.7);
              for (let c = 0; c < 3; c++) o3[c] = (T.me[c] + (o3[c] - T.me[c]) * 0.34) * gr, u3[c] = R.me[c] + (u3[c] - R.me[c]) * 0.5;
              t = 1 - ss(-0.16, 0.16, ori * 0.95 - 0.42 + (hr - 0.5) * 0.9);
              l = 1 + (ve1 - 0.5) * 0.21 + (n2 - 0.5) * 0.12 + (n4 - 0.5) * 0.08 + 0.03 * hu;
              // rajaduras finas de barro seco, en algunos manchones
              l *= 1 - 0.2 * ss(0.5, 0.64, n1 * 0.6 + n4 * 0.4) * ve * (1 - ori) * (1 - ss(0.002, 0.004 + px1, L(g2)));
              // huella húmeda: una franja oscura y aterronada cerca del medio, y otra más corta en algunos tramos
              for (const [ce, on, an, fz] of [[0.55, w2, 0.12, 1 - 0.45 * (va % 2) * ve], [-0.95, w1, 0.07, va === 2 || va === 3 ? 0.75 * ve * ss(0.4, 0.55, n4) : 0]]) {
                if (!fz) continue;
                const d = Math.abs(off - ce + on * 0.6) - an * (1 + 0.2 * Math.sin(6.2832 * (v + 0.1))) + (n3 - 0.5) * 0.07, fr = fz * (1 - ss(-0.02, 0.025, d)) * (0.72 + 0.5 * ss(0.3, 0.6, n1));
                // a los lados de la franja la tierra queda más clara, lavada
                l *= 1 + 0.05 * ss(0.3, 0, d) * (1 - fr);
                l *= 1 - Math.min(0.5, fr * (0.21 + 0.55 * Math.max(-0.2, 0.5 - hr)));
              }
            } else if (!tierra) {
              // el ripio se junta en el medio y en los bordes; en la huella asoma la tierra
              t = ss(-0.12, 0.12, (suelto ? -0.3 + hu * 0.75 : mezcla ? 0.1 + hu * 0.5 : 0.02 + hu * 0.8) + (n2 - 0.5) * (mezcla ? 3.4 : 1.1) - hr * (suelto ? 0.8 : 1));
              l *= suelto ? 1.05 - 0.1 * hu : 1 + 0.07 * hu;
              if (mezcla && t > 0.5) cuenta[(yy * 16 / S | 0) * 16 + (x * 16 / S | 0)]++;
              l *= 1 - 0.12 * bo;
            } else {
              // piedras sueltas, pocas y agrupadas
              t = 1 - ss(-0.06, 0.06, hr - (fl ? 1 : 0.92) + (n3 - 0.5) * 0.35 + (n2 - 0.5) * 0.7 + bo * 0.25 - hu * 0.3);
              l *= fl ? 0.93 - 0.02 * hu : 1 + 0.08 * hu;
            }
            const q = tierra || grisP || calle ? [1, 1, 1] : kt;
            r = (u3[0] * (1 - t) + o3[0] * q[0] * t) * l, g = (u3[1] * (1 - t) + o3[1] * q[1] * t) * l, b = (u3[2] * (1 - t) + o3[2] * q[2] * t) * l;
            if (fl || calle) {
              // marcas de neumático del mismo color que la tierra: solo se ve el relieve del taco, y a tramos
              for (const [ce, w0, fa] of [[-0.8, w1, n2], [0.8, w2, 1 - n2], [-0.35, w2, n4 * 1.05 - 0.08], [1.15, w1, 0.92 - n4]]) {
                const dl = off - ce + w0 * (ce < 0 ? 1 : -1), ad = Math.abs(dl);
                if (ad > 0.16) continue;
                const n = Math.round(W / 0.07), t0 = v * n + ad * 7, ta = Math.abs((t0 % 1 + 1) % 1 - 0.5), ta2 = Math.abs(((t0 - 0.22) % 1 + 1) % 1 - 0.5), ma = (1 - ss(0.1, 0.13, ad)) * ss(0.42, 0.6, fa * 0.75 + n1 * 0.25), can = ss(0.012, 0.022, ad);
                // luz de un lado del taco y sombra del otro
                const oj = 1 + ma * ((ss(0.2, 0.3, ta) - ss(0.2, 0.3, ta2)) * 0.3 * can - 0.05 - 0.06 * (1 - can)) + 0.06 * Math.max(0, 1 - Math.abs(ad - 0.135) / 0.025) * ss(0.42, 0.6, fa * 0.75 + n1 * 0.25);
                const o = calle ? 1 + (oj - 1) * 0.35 : oj;
                r *= o, g *= o, b *= o;
              }
            }
          }
          const p = (y * S + x) * 4;
          D[p] = r, D[p + 1] = g, D[p + 2] = b, D[p + 3] = 255;
        }
        if ((y & 63) === 0) await expYield();
      }
      (mk || id === "c_ripio_gris") && cmPartido(D, S, W, hw, va, G, f2, f4, mk);
      id === "c_tierra_calle" && cmEsquirlas(D, S, W, va);
      CM_PIED[id] && cmPiedras(D, S, W, hw, va, id);
      for (let p = 0; p < S * S; p += 7) tot[0] += D[p * 4], tot[1] += D[p * 4 + 1], tot[2] += D[p * 4 + 2];
      cx.putImageData(im, 0, 0);
      cvs.push(cv);
      const cel = (S / 16) ** 2;
      mapas.push(Array.from(cuenta, (q) => q > cel * 0.45 ? 1 : 0).join(""));
    }
    const nt = Math.ceil(S * S / 7) * nvar;
    return { cv: cvs, ancho: W, largo: W, mapas, color: tot.map((x) => +(x / nt / 255).toFixed(4)) };
  }
  /** Miniaturas de los tipos de pista. */
  function cmMinis() {
    return ed3.cmMin = ed3.cmMin || (async () => {
      ed3.cmMini = {};
      for (const k in CM) {
        const t = await cmHacer(k, 256, 3.25, 1);
        ed3.cmMini[k] = t.cv[0].toDataURL("image/jpeg", 0.85);
        ed3.on && (ed3.tool === "pi" || ed3.tool === "tex") && ed3Ui();
      }
    })();
  }
  /** Tipos de pista usados con la brocha: [id de la pintura, tipo]. */
  var cmPintados = () => {
    const M = ed3.world && ed3.world.__pt;
    return M ? M.refs.map((q, i) => [i, q]).filter((q) => CM[q[1]] && (ed3.pt.some((T) => T.q === q[1]) || auPista(q[1]).length)) : [];
  };
  function cmMapas(t) {
    return t.map = t.map || t.cv.map((c) => {
      const q = new CanvasTexture(c);
      q.colorSpace = SRGBColorSpace;
      q.wrapT = RepeatWrapping;
      q.anisotropy = 8;
      return q;
    });
  }
  var CM_ROA = { value: -1 }, CM_SOBRE = { value: 0 };
  var CM_GLSL = `float cmPeso(int cual) {
  if (uPint.w < 0.5) return 0.0;
  vec2 pu = (vCmXZ - uPint.xy) / uPint.z - 0.5; ivec2 pb = ivec2(floor(pu)), ps = textureSize(tPint, 0); vec2 pf = fract(pu);
  // c: esta textura; s: las pistas pintadas que se dibujan después; pn: lo pintado que no es pista; pr: roca que asoma
  float c = 0.0, s = 0.0, pn = 0.0, pr = 0.0;
  for (int i = 0; i < 8; i++) {
    ivec2 o = ivec2(i & 1, (i >> 1) & 1), e = pb + o; if (e.x < 0 || e.y < 0 || e.x >= ps.x || e.y >= ps.y) continue;
    vec4 q = texelFetch(tPint, e, 0); vec2 t = i < 4 ? q.rg : q.ba;
    int id = int(t.r * 255.0 + 0.5); float w = t.g * (o.x == 1 ? pf.x : 1.0 - pf.x) * (o.y == 1 ? pf.y : 1.0 - pf.y);
    // la pintura automática del terreno nunca corta la pista
    if (w <= 0.0 || uPFo[id] > 0.0) continue;
    if (((uSobre >> id) & 1) == 1) { if (id == cual) c += w; else if (id > cual) s += w; }
    else if (id == uRoA) pr += w;
    else pn += w;
  }
  // la intensidad es la parte que ocupa cada una; la roca que asoma recorta por su relieve
  return cual == 0 ? max(clamp(pn / max(1.0 - s, 0.004), 0.0, 1.0), smoothstep(0.25, 0.9, pr)) : clamp(c / max(1.0 - s, 0.004), 0.0, 1.0);
}
`;
  /** Cintas de la pista, en el editor y en el simulador: la de todo el tramo (que se corta donde hay pintura) y una por cada
      tipo de pista pintado (que solo se ve donde se pintó). Van a lo largo del camino, así las líneas siguen las curvas. */
  async function cmVista() {
    if (ed3.world && ed3.world.__on && ed3.world.__on.size && ed3.world.__onB !== ondaBaja()) ondaVista();
    const id = CM[ed3.pista] ? ed3.pista : null, w = ed3.world, r = w && w.road, U = ed3Mat3D(), tk = ed3.cmTk = (ed3.cmTk || 0) + 1, pin = r ? cmPintados() : [];
    ed3.cmSig = pin.join();
    const saca = () => {
      for (const m of ed3.cmMs || []) m.removeFromParent(), m.geometry.dispose(), m.material.dispose();
      ed3.cmMs = [];
    };
    if (!id && !pin.length || !r || !ed3.g) {
      if (U && U.uCinta) U.uCinta.value.set(0, 0);
      return saca();
    }
    rlSuperficie();
    const nueva = id && (ed3.cmId !== id || !(ed3.cmMs || []).length);
    nueva && ed3Msg("Generando " + CM[id].nombre.toLowerCase() + "…");
    const capas = [];
    if (id) capas.push([0, await cmTiras(id, 1024, r.halfWidth)]);
    for (const [i, q] of pin) capas.push([i, await cmTiras(q, 1024, r.halfWidth)]);
    if (tk !== ed3.cmTk || ed3.world !== w || !ed3.g) return;
    nueva && ed3Msg(CM[id].nombre + " en todo el tramo.");
    const t = capas[0][1], A = t.ancho / 2, st = Math.max(1, Math.round((r.length > 7e3 ? 1 : 0.5) / r.ds)), fil = Math.max(4, Math.round(t.largo / (r.ds * st))), N = 15, B = t.cv.map(() => ({ P: [], V: [], C: [], I: [] }));
    const fila = (b, kk, v) => {
      const k = Math.min(r.n - 2, Math.floor(kk)), u = kk - k, a = Math.max(0, k - 2), e = Math.min(r.n - 1, k + 2), l = Math.hypot(r.x[e] - r.x[a], r.z[e] - r.z[a]) || 1, nx = -(r.z[e] - r.z[a]) / l, nz = (r.x[e] - r.x[a]) / l;
      for (let j = 0; j < N; j++) {
        const o = -A + 2 * A * j / (N - 1), x = r.x[k] + (r.x[k + 1] - r.x[k]) * u + nx * o, z = r.z[k] + (r.z[k + 1] - r.z[k]) * u + nz * o;
        b.P.push(x, ed3H(x, z) + 0.03, z), b.V.push(j / (N - 1), v), b.C.push(1, 1, 1, 1 - rlSS(r.halfWidth + 0.15, A - 0.02, Math.abs(o)));
      }
    };
    const nf = Math.ceil((r.n - 1) / st), kf = (i) => Math.min(r.n - 1, i * st);
    for (let i = 0, m = 0; i < nf; i += fil, m++) {
      const b = B[cmOrden[m % cmOrden.length]];
      for (let q = 0; q <= fil && i + q <= nf; q++) {
        // donde hay ondulado, filas de más para que la cinta siga cada onda
        const k0 = q ? kf(i + q - 1) : 0, k1 = kf(i + q), l = q ? ondaEn(k0 * r.ds, k1 * r.ds) : 0, n = l ? Math.ceil((k1 - k0) * r.ds / (l / 8)) : 1;
        for (let m2 = 1; m2 <= n; m2++) {
          fila(b, q ? k0 + (k1 - k0) * m2 / n : k1, q ? (q - 1 + m2 / n) / fil : 0);
          if (!q) continue;
          const c = b.P.length / 3 - N;
          for (let j = 1; j < N; j++) b.I.push(c + j - N - 1, c + j - N, c + j - 1, c + j - N, c + j, c + j - 1);
        }
      }
      if ((m & 15) === 0) await expYield();
    }
    if (tk !== ed3.cmTk || ed3.world !== w || !ed3.g) return;
    saca();
    ed3.cmId = id;
    if (U && U.uCinta) U.uCinta.value.set(A, id ? 1 : 0);
    CM_SOBRE.value = pin.reduce((a, q) => a | 1 << q[0], 0);
    const geos = B.map((b) => {
      if (!b.I.length) return null;
      const g = new BufferGeometry();
      g.setAttribute("position", new BufferAttribute(new Float32Array(b.P), 3));
      g.setAttribute("uv", new BufferAttribute(new Float32Array(b.V), 2));
      g.setAttribute("color", new BufferAttribute(new Float32Array(b.C), 4));
      g.setIndex(new BufferAttribute(new Uint32Array(b.I), 1));
      g.computeVertexNormals();
      return g;
    });
    for (const [pi, tt] of capas) geos.forEach((g, i) => {
      if (!g || pi && !(U && U.uPint)) return;
      const m = new MeshStandardMaterial({ map: cmMapas(tt)[i], roughness: 1, vertexColors: true, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: pi ? -5 : -4, polygonOffsetUnits: pi ? -20 : -16, side: DoubleSide });
      if (U && U.uPint) {
        const cual = { value: pi };
        m.onBeforeCompile = (s) => {
          s.uniforms.tPint = U.tPint, s.uniforms.uPint = U.uPint, s.uniforms.uPFo = U.uPFo, s.uniforms.uCual = cual, s.uniforms.uRoA = CM_ROA, s.uniforms.uSobre = CM_SOBRE;
          s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec2 vCmXZ;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvCmXZ = position.xz;");
          s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec2 vCmXZ;\nuniform highp sampler2D tPint;\nuniform vec4 uPint;\nuniform int uCual, uRoA, uSobre;\nuniform float uPFo[32];\n" + CM_GLSL).replace("#include <alphatest_fragment>", "diffuseColor.a *= uCual == 0 ? 1.0 - cmPeso(0) : cmPeso(uCual);\n#include <alphatest_fragment>");
        };
        m.customProgramCacheKey = () => "cmpista6";
      }
      const q = new Mesh(g, m);
      q.receiveShadow = true;
      q.renderOrder = pi ? 4 + pi / 100 : 3;
      ed3.g.add(q);
      ed3.cmMs.push(q);
    });
  }
  /** Los tramos de la pista para el .zip. */
  async function cmExport(files, hw, id = ed3.pista) {
    // la misma pista con el mismo ancho se guarda una sola vez (la usan la pista y los cruces de asfalto)
    const he = files.__cm = files.__cm || /* @__PURE__ */ new Map(), kh = id + ":" + hw;
    if (he.has(kh)) return { ...he.get(kh) };
    const ot = [...he.keys()].some((q) => q.startsWith(id + ":")) ? "_a" + Math.round(hw * 20) : "", P = CM[id], t = await cmTiras(id, 2048, hw), L = [];
    for (let i = 0; i < t.cv.length; i++) {
      const b = await new Promise((ok) => t.cv[i].toBlob(ok, "image/jpeg", 0.93)), f = "texturas/pista_" + id.slice(2) + ot + "_" + (i + 1) + ".jpg";
      files.push({ name: f, data: new Uint8Array(await b.arrayBuffer()) });
      L.push(f);
    }
    cmCache.delete(cmClave(id, 2048, hw, CM_NV));
    const sal = { file: L[0], tiras: L, mapas: t.mapas, orden: cmOrden.slice(0, 512).join(""), ancho: +t.ancho.toFixed(3), nombre: P.nombre + (ot && " " + ot.slice(2)), metros: +t.largo.toFixed(3), suelo: P.suelo, piso: P.piso, otro: P.otro || null, color: t.color, ...t.tono && !ed3.pista ? { sigue: true } : {} };
    he.set(kh, sal);
    return { ...sal };
  }
  ed3.cmHacer = cmHacer;
  ed3.cmTiras = cmTiras;
