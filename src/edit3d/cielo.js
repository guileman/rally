  // src/edit3d/cielo.js
  // Cielo, neblina y distancia visible en RBR; textura de monte para los cerros lejanos y plantación de crestas.
  var CE_DEF = { nub: "auto", nie: "suave", ini: 300, fin: 2600, tono: "auto", vis: 3000, cer: "", desde: 80, con: "monte" };
  var ceDe = () => ({ ...CE_DEF, ...ed3.cie || {} });
  var CE_NUB = { auto: "Según la hora (variadas)", despejado: "Despejado", pocas: "Pocas nubes", nubes: "Nubes sueltas", cubierto: "Cubierto", tormenta: "Tormenta" };
  // cobertura del cielo del editor, para tener una idea
  var CE_COB = { auto: 0.42, despejado: 0.2, pocas: 0.36, nubes: 0.5, cubierto: 0.78, tormenta: 0.95 };
  var CE_NIE = { no: ["Sin neblina"], suave: ["Suave, a lo lejos", 300, 2600], media: ["Media", 100, 1300], densa: ["Densa", 5, 450], medida: ["A medida"] };
  var CE_CER = { "": "Como está", monte_serrano: "Monte serrano (arbustos y pasto seco)", monte_bosque: "Bosque cerrado", monte_pasto: "Pastizal con arbustos", rocosa: "Campo con rocas", rocosa2: "Terreno rocoso" };
  var CE_M = 64, ceM = (cer) => ED3_PAL["p_" + cer].metros;
  /** Vegetación vista de lejos en un mosaico de 64 m: copas con su lado claro, su lado oscuro y la sombra que tiran al lado. */
  async function suMonte(clase, S) {
    const c0 = {
      monte_bosque: { n: 420, r0: 1.5, r1: 4.3, alto: 1.5, man: 0, su: [[74, 72, 44], [104, 96, 60]], co: [[70, 88, 42], [104, 116, 58], [84, 94, 40], [122, 118, 62]] },
      monte_serrano: { n: 900, r0: 0.6, r1: 2.5, alto: 1.1, man: 1, su: [[160, 142, 98], [120, 122, 72]], co: [[82, 94, 52], [112, 114, 68], [96, 98, 50], [134, 122, 78]] },
      monte_pasto: { n: 330, r0: 0.4, r1: 1.7, alto: 0.95, man: 1.6, su: [[178, 160, 108], [134, 138, 80]], co: [[90, 100, 56], [116, 116, 70], [104, 104, 56], [140, 126, 82]] }
    }[clase], N = Math.min(S, 2048), px = N / CE_M, H = new Float32Array(N * N), K = new Uint16Array(N * N), G = 512, k = G / N, a = suRuido(G, 5, 911, 4), b = suRuido(G, 40, 919, 3), d3 = suRuido(G, 128, 929, 2), ss = rlSS;
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) H[y * N + x] = 0.35 * b[(y * k | 0) * G + (x * k | 0)];
    for (let i = 1; i <= c0.n; i++) {
      const cx = rlHash(i, 1, 940) * N, cy = rlHash(i, 2, 940) * N, u = rlHash(i, 3, 940);
      // manchones: donde el ruido es bajo quedan claros
      if (c0.man && rlHash(i, 4, 940) > ss(0.36, 0.62, a[(cy * k | 0) * G + (cx * k | 0)] + 0.12 - 0.05 * c0.man)) continue;
      const r = (c0.r0 + (c0.r1 - c0.r0) * u * u) * px, h = c0.alto * r / px * (0.85 + 0.4 * rlHash(i, 5, 940)), e = Math.ceil(r * 1.35), f1 = rlHash(i, 6, 940) * 6.28, f2 = rlHash(i, 7, 940) * 6.28;
      for (let y = Math.floor(cy - e); y <= cy + e; y++) for (let x = Math.floor(cx - e); x <= cx + e; x++) {
        const dx = x - cx, dy = y - cy, d = Math.hypot(dx, dy) / r;
        if (d > 1.35) continue;
        const t = Math.atan2(dy, dx), p = (y % N + N) % N * N + (x % N + N) % N, q = ((p / N | 0) * k | 0) * G + ((p % N) * k | 0), w = d / (1 + 0.13 * Math.sin(3 * t + f1) + 0.09 * Math.sin(5 * t + f2)) + (b[q] - 0.5) * 0.5;
        if (w >= 1) continue;
        const z = h * Math.sqrt(1 - Math.max(0, w) ** 2) * (0.82 + 0.36 * d3[q]) + 0.3;
        if (z > H[p]) H[p] = z, K[p] = i;
      }
    }
    await expYield();
    const F = new Float32Array(S * S * 3), M = new Float32Array(S * S), st = Math.max(1, Math.round(0.4 * px)), at = (x, y) => H[(y + N) % N * N + (x + N) % N], pa = Math.max(1, Math.round(px * 0.12));
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const p = y * N + x, h = H[p], q = (y * k | 0) * G + (x * k | 0);
      const gx = (at(x + pa, y) - at(x - pa, y)) * px / (2 * pa), gy = (at(x, y + pa) - at(x, y - pa)) * px / (2 * pa), l = Math.max(0, (0.5 * gx + 0.5 * gy + 0.72) / Math.sqrt(1 + gx * gx + gy * gy));
      // sombra que tira la copa vecina: el sol viene de arriba a la izquierda
      let so = 0;
      for (let j = 1; j < 10; j++) so = Math.max(so, H[(y - j * st + N * 4) % N * N + (x - j * st + N * 4) % N] - h - j * 0.44);
      const lu = (0.42 + 0.78 * l) * (1 - 0.6 * ss(0, 0.5, so)) * (0.86 + 0.28 * d3[q]), i = K[p];
      let c;
      if (i) {
        const f = rlHash(i, 8, 940) * 2.999, A = c0.co[f | 0], B = c0.co[(f | 0) + 1], u = f % 1, v = 0.85 + 0.3 * rlHash(i, 9, 940);
        c = [0, 1, 2].map((e) => (A[e] + (B[e] - A[e]) * u) * v);
      } else {
        const u = ss(0.3, 0.7, a[q] + (b[q] - 0.5) * 0.6);
        c = [0, 1, 2].map((e) => c0.su[0][e] + (c0.su[1][e] - c0.su[0][e]) * u);
      }
      F[p * 3] = c[0] * lu, F[p * 3 + 1] = c[1] * lu, F[p * 3 + 2] = c[2] * lu;
      M[p] = 0.5 + 0.5 * Math.min(1, h / 3);
    }
    return { F, M, S, m: CE_M };
  }
  /** Dónde va el monte lejano: lejos del camino y en lo que se levanta o tiene pendiente. También guarda alturas y distancias. */
  function ceMapa() {
    const w = ed3.world, r = w.road, b = w.bounds, c = Math.max(4, Math.max(b.xMax - b.xMin, b.zMax - b.zMin) / 512), nx = Math.ceil((b.xMax - b.xMin) / c) + 1, nz = Math.ceil((b.zMax - b.zMin) / c) + 1, C = ceDe(), clave = [C.desde, ed3.tz.length, nx, nz, r ? r.n : 0].join();
    if (w.__ce && w.__ce.k === clave) return w.__ce;
    const H = new Float32Array(nx * nz), V = new Int32Array(nx * nz).fill(-1), W = new Uint8Array(nx * nz), D = new Float32Array(nx * nz).fill(1e4), A = new Float32Array(nx * nz);
    for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) H[j * nx + i] = ed3H(Math.min(b.xMax - 0.5, b.xMin + i * c), Math.min(b.zMax - 0.5, b.zMin + j * c));
    if (r) {
      // muestra más cercana del camino: se propaga de celda en celda, ida y vuelta
      const d2 = (p, k) => (b.xMin + p % nx * c - r.x[k]) ** 2 + (b.zMin + (p / nx | 0) * c - r.z[k]) ** 2, ve = (p, q) => {
        if (V[q] >= 0 && (V[p] < 0 || d2(p, V[q]) < d2(p, V[p]))) V[p] = V[q];
      };
      for (let k = 0; k < r.n; k += Math.max(1, Math.round(2 / r.ds))) {
        const i = Math.round((r.x[k] - b.xMin) / c), j = Math.round((r.z[k] - b.zMin) / c);
        if (i >= 0 && j >= 0 && i < nx && j < nz) V[j * nx + i] = k;
      }
      for (let v = 0; v < 2; v++) {
        for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
          const p = j * nx + i;
          i && ve(p, p - 1), j && ve(p, p - nx), i && j && ve(p, p - nx - 1), j && i < nx - 1 && ve(p, p - nx + 1);
        }
        for (let j = nz - 1; j >= 0; j--) for (let i = nx - 1; i >= 0; i--) {
          const p = j * nx + i;
          i < nx - 1 && ve(p, p + 1), j < nz - 1 && ve(p, p + nx), i < nx - 1 && j < nz - 1 && ve(p, p + nx + 1), i && j < nz - 1 && ve(p, p + nx - 1);
        }
      }
      for (let p = 0; p < V.length; p++) if (V[p] >= 0) D[p] = Math.sqrt(d2(p, V[p])), A[p] = H[p] - r.y[V[p]];
    }
    for (let j = 1; j < nz - 1; j++) for (let i = 1; i < nx - 1; i++) {
      const p = j * nx + i, pe = Math.hypot(H[p + 1] - H[p - 1], H[p + nx] - H[p - nx]) / (2 * c), x = i * c, z = j * c;
      const q = rlSS(C.desde, C.desde * 1.35 + 15, D[p]) * Math.max(rlSS(5, 14, A[p]), rlSS(0.13, 0.28, pe));
      W[p] = 255 * rlSS(0.3, 0.7, q + (rlFbm(x / 45, z / 45, 77) - 0.5) * 0.55 * (q > 0.02 ? 1 : 0));
    }
    // los bordes del mapa siguen a la fila de al lado
    for (let i = 0; i < nx; i++) W[i] = W[nx + i], W[(nz - 1) * nx + i] = W[(nz - 2) * nx + i];
    for (let j = 0; j < nz; j++) W[j * nx] = W[j * nx + 1], W[j * nx + nx - 1] = W[j * nx + nx - 2];
    return w.__ce = { k: clave, c, nx, nz, H, D, A, W, x0: b.xMin, z0: b.zMin };
  }
  /** Lleva al editor la neblina, las nubes y el monte lejano. */
  async function ceVista() {
    const S = game && game.world === ed3.world && game.scene, C = ceDe();
    if (!S) return;
    const no = C.nie === "no", fin = C.nie === "medida" ? C.fin : (CE_NIE[C.nie] || CE_NIE.suave)[2];
    if (S.fog) {
      S.fog.__d0 ??= S.fog.near;
      // sin tocar nada queda la del simulador
      S.fog.near = ed3.cie ? no ? 2e-5 : 1.5 / fin : S.fog.__d0;
      if (ed3.cie) S.fog.far = C.vis;
      // en el editor se ve hasta donde se verá en RBR
      if (S.terrain && ed3.on && ed3.cie) S.terrain.viewDistance = C.vis;
    }
    if (S.sky && S.sky.uniforms) S.sky.uniforms.uCloudCover.value = CE_COB[C.nub] ?? 0.42;
    if (S.camera && S.camera.far < C.vis * 1.1) S.camera.far = C.vis * 1.1, S.camera.updateProjectionMatrix();
    const U = ed3Mat3D();
    if (!U || !U.uCerS) return;
    if (!C.cer || !ed3.world.road) return void (U.uCerS.value = 0);
    const T = ceMapa();
    if (!T.tx) {
      T.tx = new DataTexture(T.W, T.nx, T.nz, RedFormat, UnsignedByteType);
      T.tx.minFilter = T.tx.magFilter = LinearFilter;
      T.tx.unpackAlignment = 1;
      T.tx.needsUpdate = true;
    }
    await ptVista();
    if (!ed3.pl) return;
    if (ed3.pl.ce !== C.cer) {
      ed3.pl.ce = C.cer;
      await ed3.pl.capa(ED3_CAPA - 1, "p_" + C.cer);
    }
    U.tCer.value = T.tx;
    U.uCer.value.set(T.x0 - T.c / 2, T.z0 - T.c / 2, 1 / (T.nx * T.c), 1 / (T.nz * T.c));
    U.tPLay.value = ed3.pl.t;
    U.uCerS.value = 1 / ceM(C.cer);
  }
  async function ceExport(files, J) {
    const C = ceDe();
    J.cielo = C;
    if (!C.cer || !ed3.world.road) return;
    const T = ceMapa(), px = new Uint8ClampedArray(T.nx * T.nz * 4), S = 2048;
    let hay = 0;
    for (let i = 0; i < T.W.length; i++) px[i * 4] = T.W[i], px[i * 4 + 3] = 255, hay += T.W[i] > 20;
    if (!hay) return;
    const L = await suLienzo(ED3_PAL["p_" + C.cer].su, S), D = new Uint8ClampedArray(L.im.data), m = [0, 0, 0], G = 0.62 * 255, cv = document.createElement("canvas");
    for (let p = 0; p < D.length; p += 4) for (let c = 0; c < 3; c++) m[c] += D[p + c] / (S * S);
    for (let p = 0; p < D.length; p += 4) for (let c = 0; c < 3; c++) D[p + c] = D[p + c] * G / m[c];
    cv.width = cv.height = S;
    cv.getContext("2d").putImageData(new ImageData(D, S, S), 0, 0);
    const b = await new Promise((ok) => cv.toBlob(ok, "image/jpeg", 0.92));
    files.push({ name: "cerros.png", data: await expRgbaToPng(px, T.nx, T.nz) }, { name: "texturas/fino_monte.jpg", data: new Uint8Array(await b.arrayBuffer()) }, { name: "texturas/masc_monte.jpg", data: await expGris(L.G, S) });
    J.cerros = { file: "cerros.png", paso: T.c, x0: T.x0 - T.c / 2, z0: T.z0 - T.c / 2, tex: { file: "texturas/fino_monte.jpg", masc: "texturas/masc_monte.jpg", metros: ceM(C.cer), claro: 0.62, color: m.map((x) => +(x / 255).toFixed(4)), proc: true, doble: true } };
  }
  /** Planta las crestas que se recortan contra el cielo o contra el cerro de atrás, vistas desde el camino, y algo en las laderas a la vista. */
  async function ceCrestas() {
    const w = ed3.world, r = w.road, C = ceDe(), T = ceMapa(), mix = (ED3_MIX.find((q) => q[0] === "Lejos: " + C.con) || ED3_MIX.find((q) => q[0] === "Lejos: monte"))[3].filter((id) => ed3.lib.has(id));
    if (!r || !mix.length) return ed3Msg("Hace falta un tramo con camino.");
    const libre = ED3_MAXL - ed3.items.filter(ed3Lejos).length, b = w.bounds, R = Math.min(C.vis, 2500), ocu = /* @__PURE__ */ new Set(), nuevos = [], alt = mix.filter((id) => !/pasto/.test(id)), arb = alt.length && C.con !== "pastizal" ? alt : mix;
    const h = (F, x, z) => {
      const u = (x - T.x0) / T.c, v = (z - T.z0) / T.c, i = Math.min(T.nx - 2, Math.max(0, u | 0)), j = Math.min(T.nz - 2, Math.max(0, v | 0)), a = u - i, e = v - j, p = j * T.nx + i;
      return (F[p] * (1 - a) + F[p + 1] * a) * (1 - e) + (F[p + T.nx] * (1 - a) + F[p + T.nx + 1] * a) * e;
    };
    for (const t of ed3.items) if (ed3Lejos(t)) ocu.add(Math.floor(t.x / 4) + ":" + Math.floor(t.z / 4));
    const pone = (x, z, cel, L) => {
      const k = Math.floor(x / cel) + ":" + Math.floor(z / cel) + (cel > 4 ? "g" : "");
      if (nuevos.length >= libre || ocu.has(k)) return;
      ocu.add(k);
      x += (Math.random() - 0.5) * cel * 0.9, z += (Math.random() - 0.5) * cel * 0.9;
      if (!ed3In(x, z) || h(T.D, x, z) < Math.max(40, C.desde * 0.6) || h(T.A, x, z) < 4) return;
      const pe = Math.hypot(h(T.H, x + 3, z) - h(T.H, x - 3, z), h(T.H, x, z + 3) - h(T.H, x, z - 3)) / 6;
      if (pe > 1.2) return;
      const ref = L[Math.random() * L.length | 0];
      nuevos.push(ed3New(ref, x, z, 0.75 + Math.random() * 0.6, Math.random() * 6.2832));
    };
    const ojos = Math.min(70, Math.max(6, Math.round(r.length / 50))), AZ = 240;
    for (let e = 0; e < ojos; e++) {
      const k = Math.round((r.n - 1) * e / (ojos - 1)), ex = r.x[k], ez = r.z[k], ey = r.y[k] + 1.6;
      let ant = null;
      for (let a = 0; a <= AZ; a++) {
        const ca = Math.cos(a / AZ * 6.28319), sa = Math.sin(a / AZ * 6.28319);
        let mx = -9, rm = 0, sub = false, ult = null;
        for (let d = 45; d < R; d += 5 + d * 0.01) {
          const x = ex + ca * d, z = ez + sa * d;
          if (x < b.xMin + 2 || x > b.xMax - 2 || z < b.zMin + 2 || z > b.zMax - 2) break;
          const an = (h(T.H, x, z) - ey) / d;
          if (an > mx) {
            mx = an, rm = d, sub = true;
            if (Math.random() < 0.03) pone(x, z, 13, mix);
          } else if (sub && an < mx - 3e-3) sub = false, ult = [ex + ca * rm, ez + sa * rm, rm], pone(ult[0], ult[1], 4, arb);
        }
        // une la cresta con la del rayo anterior
        if (ult && ant && Math.abs(ult[2] - ant[2]) < 40) {
          const L = Math.hypot(ult[0] - ant[0], ult[1] - ant[1]), n = Math.min(12, L / 4.5 | 0);
          for (let i = 1; i < n; i++) Math.random() < 0.8 && pone(ant[0] + (ult[0] - ant[0]) * i / n, ant[1] + (ult[1] - ant[1]) * i / n, 4, arb);
        }
        ant = ult;
      }
      if (e % 6 === 5) ed3Msg("Buscando crestas… " + Math.round(100 * e / ojos) + " %"), await expYield();
    }
    if (ed3.world !== w) return;
    ed3Do(() => ed3.items.push(...nuevos));
    ed3Msg(nuevos.length ? nuevos.length + " plantas en las crestas" + (nuevos.length >= libre ? " (se llegó al límite de " + ED3_MAXL + ")" : "") + ". Ctrl+Z las saca." : "No hay cerros a la vista desde el camino.");
  }
