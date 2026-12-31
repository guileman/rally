// src/export/rbr.js
  // Exporta el mundo generado (terreno, textura, camino, casas, árboles) a una carpeta .zip
  // lista para Blender (y de ahí al addon "RBR Track Exporter" de Richard Burns Rally).
  // Coordenadas de salida (Blender): X = este, Y = norte (= -z del simulador), Z = arriba (= y del simulador).
  var EXP_PY = __EXP_PY__;
  var EXP_AUTO = __EXP_AUTO__;
  var EXP_BAT = __EXP_BAT__;
  var EXP_README = __EXP_README__;
  var EXP_HELP = __EXP_HELP__;
  var EXP_SURF = [
    ["GRAVEL", "grava", [176, 160, 128]],
    ["DIRT", "tierra", [140, 104, 70]],
    ["GRASS", "pasto", [110, 160, 70]],
    ["FOREST", "bosque", [34, 90, 44]],
    ["ASPHALT", "asfalto", [64, 64, 72]],
    ["MUD", "barro", [92, 70, 50]],
    ["WATER", "agua", [40, 100, 190]],
    ["SAND", "arena", [226, 206, 140]],
    ["ROCK", "roca", [140, 140, 140]]
  ];
  var expCrcT = null;
  function expCrc32(u8) {
    if (!expCrcT) {
      expCrcT = new Uint32Array(256);
      for (let n = 0; n < 256; n++) {
        let c = n;
        for (let k = 0; k < 8; k++) c = c & 1 ? 3988292384 ^ c >>> 1 : c >>> 1;
        expCrcT[n] = c >>> 0;
      }
    }
    let c = 4294967295;
    for (let i = 0; i < u8.length; i++) c = expCrcT[(c ^ u8[i]) & 255] ^ c >>> 8;
    return (c ^ 4294967295) >>> 0;
  }
  function expZip(files) {
    const enc = new TextEncoder(), parts = [], cen = [];
    let off = 0;
    const d = new Date();
    const dt = (d.getHours() << 11 | d.getMinutes() << 5 | d.getSeconds() >> 1) & 65535;
    const dd = (d.getFullYear() - 1980 << 9 | d.getMonth() + 1 << 5 | d.getDate()) & 65535;
    for (const f of files) {
      const nb = enc.encode(f.name), data = f.data, crc = expCrc32(data);
      const h = new DataView(new ArrayBuffer(30));
      h.setUint32(0, 67324752, true);
      h.setUint16(4, 20, true);
      h.setUint16(6, 2048, true);
      h.setUint16(10, dt, true);
      h.setUint16(12, dd, true);
      h.setUint32(14, crc, true);
      h.setUint32(18, data.length, true);
      h.setUint32(22, data.length, true);
      h.setUint16(26, nb.length, true);
      parts.push(new Uint8Array(h.buffer), nb, data);
      const c = new DataView(new ArrayBuffer(46));
      c.setUint32(0, 33639248, true);
      c.setUint16(4, 20, true);
      c.setUint16(6, 20, true);
      c.setUint16(8, 2048, true);
      c.setUint16(12, dt, true);
      c.setUint16(14, dd, true);
      c.setUint32(16, crc, true);
      c.setUint32(20, data.length, true);
      c.setUint32(24, data.length, true);
      c.setUint16(28, nb.length, true);
      c.setUint32(42, off, true);
      cen.push(new Uint8Array(c.buffer), nb);
      off += 30 + nb.length + data.length;
    }
    let cs = 0;
    for (const p of cen) cs += p.length;
    const e = new DataView(new ArrayBuffer(22));
    e.setUint32(0, 101010256, true);
    e.setUint16(8, files.length, true);
    e.setUint16(10, files.length, true);
    e.setUint32(12, cs, true);
    e.setUint32(16, off, true);
    return new Blob([...parts, ...cen, new Uint8Array(e.buffer)], { type: "application/zip" });
  }
  function expPow2(n, cap) {
    let p = Math.pow(2, Math.round(Math.log2(Math.max(16, n))));
    return Math.max(16, Math.min(cap, p));
  }
  var expYieldT = 0;
  async function expYield() {
    const t = performance.now();
    if (t - expYieldT > 40) {
      expYieldT = t;
      await new Promise((r) => setTimeout(r, 0));
      expYieldT = performance.now();
    }
  }
  async function expRgbaToPng(rgba, w, h) {
    const cv = document.createElement("canvas");
    cv.width = w;
    cv.height = h;
    cv.getContext("2d").putImageData(new ImageData(rgba, w, h), 0, 0);
    const blob = await new Promise((r) => cv.toBlob(r, "image/png"));
    return new Uint8Array(await blob.arrayBuffer());
  }
  async function expTexturePng(ground, W, H) {
    const src = document.createElement("canvas");
    src.width = ground.width;
    src.height = ground.height;
    src.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(ground.data.buffer.slice(ground.data.byteOffset, ground.data.byteOffset + ground.data.byteLength)), ground.width, ground.height), 0, 0);
    const dst = document.createElement("canvas");
    dst.width = W;
    dst.height = H;
    const c = dst.getContext("2d");
    c.imageSmoothingEnabled = true;
    c.imageSmoothingQuality = "high";
    c.drawImage(src, 0, 0, W, H);
    const blob = await new Promise((r) => dst.toBlob(r, "image/png"));
    return new Uint8Array(await blob.arrayBuffer());
  }
  var expR3 = (v) => Math.round(v * 1e3) / 1e3;
  // Exporta el mundo. Devuelve { blob, filename, stats }.
  /** Capa del simulador con luz rasante y oclusión pintadas (RBR no usa mapas de normales). */
  async function expCapa(kind, seed, S) {
    const r = await texJob("makeGroundTexture", kind, S, seed), a = r.albedo.data, nm = r.normal.data, orh = r.orh.data, F = new Float32Array(S * S * 3), H = new Float32Array(S * S);
    for (let p = 0; p < S * S; p++) {
      const q = p * 4, lz = Math.max(0.35, 1 + 0.65 * (nm[q] / 127.5 - 1) - 0.4 * (nm[q + 1] / 127.5 - 1)) * (0.55 + 0.45 * orh[q] / 255);
      H[p] = orh[q + 2] / 255;
      for (let c = 0; c < 3; c++) F[p * 3 + c] = a[q + c] * lz;
    }
    // se emparejan las manchas grandes: son las que delatan la repetición de lejos
    const K = 8, B = new Float32Array(K * K), q = S / K;
    let tot = 0;
    for (let p = 0; p < S * S; p++) {
      const l = F[p * 3] + F[p * 3 + 1] + F[p * 3 + 2];
      B[((p / S | 0) / q | 0) * K + ((p % S) / q | 0)] += l / (q * q);
      tot += l / (S * S);
    }
    for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
      const fx = x / q - 0.5 + K, fy = y / q - 0.5 + K, i = fx | 0, j = fy | 0, u = fx - i, v = fy - j, b = (a2, b2) => B[(b2 % K) * K + a2 % K];
      const l = (b(i, j) * (1 - u) + b(i + 1, j) * u) * (1 - v) + (b(i, j + 1) * (1 - u) + b(i + 1, j + 1) * u) * v, k = 1 + 0.85 * (tot / l - 1), p = (y * S + x) * 3;
      F[p] *= k, F[p + 1] *= k, F[p + 2] *= k;
    }
    return { F, H, S, m: r.metersPerTile || 2, real: !!r.real };
  }
  async function expGris(g, S) {
    const cv = document.createElement("canvas");
    cv.width = cv.height = S;
    const cx = cv.getContext("2d"), im = cx.createImageData(S, S);
    for (let p = 0; p < S * S; p++) im.data[p * 4] = im.data[p * 4 + 1] = im.data[p * 4 + 2] = g[p], im.data[p * 4 + 3] = 255;
    cx.putImageData(im, 0, 0);
    const b = await new Promise((ok) => cv.toBlob(ok, "image/jpeg", 0.85));
    return new Uint8Array(await b.arrayBuffer());
  }
  /** Texturas repetibles (las mismas del simulador), con el relieve pintado, y el mapa de mezcla pasto/roca/bosque. */
  async function expSuelo(world, files) {
    const v2 = world.v2 && world.v2.splat ? world.v2 : ensureV2(world), sp = v2.splat, n = sp.nx * sp.nz, dry = v2.dry, rk = v2.rockiness && (v2.rockiness.c || v2.rockiness);
    let sd = 0, sg = 0;
    const px = new Uint8ClampedArray(n * 4);
    for (let q = 0; q < n; q++) {
      const g = sp.w[q * 4], r = sp.w[q * 4 + 2], f = sp.w[q * 4 + 3], t = rk && rk.length === n ? Math.max(0, Math.min(1, (rk[q] / 255 - 0.25) / 0.5)) : 0;
      if (dry) sd += g * dry[q], sg += g * 255;
      px[q * 4] = g * (1 - 0.85 * t);
      px[q * 4 + 1] = Math.max(r * 0.8, 230 * t);
      px[q * 4 + 2] = f * (1 - 0.85 * t);
      px[q * 4 + 3] = 255;
    }
    const out = { mezcla: { file: "texturas/mezcla_suelo.png", nx: sp.nx, nz: sp.nz, paso: sp.dx, x0: sp.x0, z0: sp.z0 }, claro: 0.7 };
    files.push({ name: out.mezcla.file, data: await expRgbaToPng(px, sp.nx, sp.nz) });
    const tierra = world.options && world.options.roadSurface === SURF.DIRT, S = 1024;
    const capa = (kind, seed) => expCapa(kind, seed, S), media = (F) => {
      const m = [0, 0, 0];
      for (let p = 0; p < F.length; p++) m[p % 3] += F[p];
      return m.map((x) => x / (F.length / 3));
    }, pinta = async (nombre, F, N, k, croma) => {
      // k: factor por canal; croma: cuánta variación de color se conserva (el resto queda solo como claro/oscuro)
      const cv = document.createElement("canvas");
      cv.width = cv.height = N;
      const cx = cv.getContext("2d"), im = cx.createImageData(N, N);
      for (let p = 0; p < N * N; p++) {
        const r = F[p * 3] * k[0], g = F[p * 3 + 1] * k[1], b = F[p * 3 + 2] * k[2], l = (r + g + b) / 3;
        im.data[p * 4] = l + (r - l) * croma;
        im.data[p * 4 + 1] = l + (g - l) * croma;
        im.data[p * 4 + 2] = l + (b - l) * croma;
        im.data[p * 4 + 3] = 255;
      }
      cx.putImageData(im, 0, 0);
      const b = await new Promise((ok) => cv.toBlob(ok, "image/jpeg", 0.92));
      files.push({ name: nombre, data: new Uint8Array(await b.arrayBuffer()) });
      return nombre;
    }, G = 255 * out.claro, neutro = (m) => m.map((x) => G / x), frac = (m) => m.map((x) => +(x / 255).toFixed(4));
    // máscaras de mezcla en gris (ver pkMasc)
    const gris = async (nombre, kind) => {
      files.push({ name: nombre, data: await expGris(await pkMasc(kind, S), S) });
      return nombre;
    };
    let suelta = null;
    for (const [id, kind, seed, croma] of [["tierra", "dirt", 3, 0.8], ["pasto", sg && sd / sg > 0.5 ? "dryGrass" : "grass", 1, 0.3], ["bosque", "forestFloor", 5, 0.6], ["roca", "rock", 6, 0.7]]) {
      const C = await capa(kind, seed), m = media(C.F), l = (m[0] + m[1] + m[2]) / 3;
      if (id === "tierra") suelta = C;
      if (id === "roca") out.piedra = { file: await pinta("texturas/fino_piedra.jpg", C.F, S, [112 / l, 112 / l, 112 / l], 0.8), metros: +(C.m * (C.real ? 1.15 : 1.5)).toFixed(2) };
      // mosaico de 8 m armado por ruido (suelo.js): conserva los colores propios respecto de su promedio
      const U = await suHacer(id, 2048, kind === "dryGrass"), mu = media(U.F), g8 = new Uint8Array(U.S * U.S), mf = "texturas/masc_" + id + ".jpg";
      for (let p = 0; p < g8.length; p++) g8[p] = Math.max(0, Math.min(255, U.M[p] * 255));
      files.push({ name: mf, data: await expGris(g8, U.S) });
      out[id] = { file: await pinta("texturas/fino_" + id + ".jpg", U.F, U.S, neutro(mu), 0.9), metros: U.m, color: frac(mu), masc: mf, proc: true, doble: true };
      await expYield();
    }
    // pista: un cuadrado del ancho del camino, con ripio a escala real y dos huellas compactadas donde asoma la tierra
    const N = 2048, an = 2 * world.road.halfWidth, R = await capa("gravelfino", 4), nr = Math.max(1, Math.round(an / R.m)), nt = Math.max(1, Math.round(an / 3)), F = new Float32Array(N * N * 3);
    const mt = media(suelta.F), mr = media(R.F), kt = mr.map((x, c) => (tierra ? 0.55 : 0.75) * x / mt[c] + (tierra ? 0.45 : 0.25)), T2 = Math.PI * 2, ss = (a, b, x) => (x = Math.max(0, Math.min(1, (x - a) / (b - a))), x * x * (3 - 2 * x));
    for (let y = 0; y < N; y++) {
      const v = y / N, w1 = 0.1 * Math.sin(T2 * (v + 0.13)) + 0.05 * Math.sin(T2 * (3 * v + 0.4)), w2 = 0.09 * Math.sin(T2 * (v + 0.3)) + 0.05 * Math.sin(T2 * (2 * v + 0.7));
      for (let x = 0; x < N; x++) {
        const off = (x / N - 0.5) * an, d = Math.min(Math.abs(off + 0.8 + w1), Math.abs(off - 0.8 + w2)), hu = 1 - ss(0.2, 0.62, d), p = (y * N + x) * 3;
        const ir = ((y * nr / N * S | 0) % S) * S + (x * nr / N * S | 0) % S, it = ((y * nt / N * S | 0) % S) * S + (x * nt / N * S | 0) % S;
        // en la huella solo asoman las piedras más altas
        const t = ss(-0.12, 0.12, (tierra ? 0.35 : 0.05) + hu * (tierra ? 0.8 : 0.75) - R.H[ir]), borde = 1 - 0.14 * ss(an * 0.36, an * 0.5, Math.abs(off)), lz = borde * (1 + 0.07 * hu);
        for (let c = 0; c < 3; c++) F[p + c] = (R.F[ir * 3 + c] * (1 - t) + suelta.F[it * 3 + c] * kt[c] * t) * lz;
      }
      if ((y & 127) === 0) await expYield();
    }
    const mp = media(F);
    out.pista = { file: await pinta("texturas/fino_pista.jpg", F, N, neutro(mp), 0.8), metros: an, color: frac(mp) };
    return out;
  }
  async function exportWorldRBR(world, o = {}, progress = () => {
  }) {
    const name = (o.name || "tramo").replace(/[^A-Za-z0-9_-]+/g, "_") || "tramo";
    if (typeof ed3Load === "function" && o.editor !== false) await ed3Load(world), riAlDia();
    const b = world.bounds, road = world.road;
    const hf = typeof world.heightNoMicro === "function" ? world.heightNoMicro : world.height;
    const spanX = b.xMax - b.xMin, spanZ = b.zMax - b.zMin;
    const warnings = [];
    let step = o.step;
    if (!(step > 0)) step = Math.max(2, Math.ceil(Math.sqrt(spanX * spanZ / (o.maxVerts || 3e5)) * 2) / 2);
    const nx = Math.max(2, Math.round(spanX / step) + 1), nz = Math.max(2, Math.round(spanZ / step) + 1);
    const dx = spanX / (nx - 1), dz = spanZ / (nz - 1);
    const files = [];
    expYieldT = performance.now();
    // ---- camino: muestras para costado/hundimiento
    const L = road.length, closed = !!road.closed;
    const hw = road.halfWidth, shoulder = road.shoulder || 0, E = hw + shoulder;
    const at = (s) => {
      const f = Math.min(Math.max(s / road.ds, 0), road.n - 1), i = Math.min(road.n - 2, Math.floor(f)), u = f - i;
      return { x: road.x[i] + (road.x[i + 1] - road.x[i]) * u, z: road.z[i] + (road.z[i + 1] - road.z[i]) * u, y: road.y[i] + (road.y[i + 1] - road.y[i]) * u };
    };
    const tang = (s) => {
      const a = at(s - 1.5), c = at(s + 1.5);
      const tx = c.x - a.x, tz = c.z - a.z, l = Math.hypot(tx, tz) || 1;
      return [tx / l, tz / l];
    };
    // ---- terreno
    progress(0.02, "Muestreando el terreno…");
    const H = new Float32Array(nx * nz);
    // El terreno usa la altura verdadera del simulador (bombeo, peralte, cunetas, taludes y lo esculpido). Donde hace
    // falta detalle (junto a la pista, relieve esculpido, bordes de pintura) cada celda se divide en n x n.
    const cinta = o.roadMesh === false ? 0 : 1, W2 = hw + 1.4, puentes = world.bridges || [];
    const cell = 24, bucket = /* @__PURE__ */ new Map(), stride = Math.max(1, Math.round(0.5 / road.ds));
    for (let k = 0; k < road.n; k += stride) {
      const key = Math.floor(road.x[k] / cell) * 65536 + Math.floor(road.z[k] / cell);
      let a = bucket.get(key);
      a || bucket.set(key, a = []);
      a.push(k);
    }
    const cerca = (x, z) => {
      const ci = Math.floor(x / cell), cj = Math.floor(z / cell);
      let bd = 576;
      for (let a = -1; a <= 1; a++) for (let c = -1; c <= 1; c++) {
        const L2 = bucket.get((ci + a) * 65536 + cj + c);
        if (L2) for (const k of L2) {
          const d = (road.x[k] - x) ** 2 + (road.z[k] - z) ** 2;
          if (d < bd) bd = d;
        }
      }
      return Math.sqrt(bd);
    };
    let sunk = 0;
    for (let j = 0; j < nz; j++) {
      const z = b.zMin + j * dz;
      for (let i = 0; i < nx; i++) H[j * nx + i] = hf(b.xMin + i * dx, z);
      if ((j & 15) === 0) {
        progress(0.02 + 0.2 * j / nz);
        await expYield();
      }
    }
    // qué celdas se refinan, y cuánto: cada una se divide en 1, 2, 4 u 8 según lo cerca que está del camino, lo que se
    // pierde de relieve y si por ahí pasa el borde de una textura pintada. Así los cerros pintados no le sacan malla a la pista.
    const nc = (nx - 1) * (nz - 1), Lm = Math.max(dx, dz), nMax = Lm / 8 >= 0.3 ? 8 : Lm / 4 >= 0.3 ? 4 : 2, Zc = E + 2.5, suya = typeof ed3Delta === "function" && ed3.world === world, pin = suya ? ptVer : () => null, dl = suya ? ed3Delta : () => 0;
    const lado = (s) => {
      let n = 1;
      while (n < nMax && Lm / n > s) n *= 2;
      return n;
    };
    const dist = new Float32Array(nc), err = [new Float32Array(nc), new Float32Array(nc), new Float32Array(nc)], bor = new Uint8Array(nc), niv = new Uint8Array(nc), DM = suya && typeof ceMapa === "function" ? ceMapa() : null, D9 = new Float32Array(81);
    for (let j = 0; j < nz - 1; j++) {
      for (let i = 0; i < nx - 1; i++) {
        const c = j * (nx - 1) + i, x0 = b.xMin + i * dx, z0 = b.zMin + j * dz, x = x0 + dx / 2, z = z0 + dz / 2;
        let d = cerca(x, z);
        if (d >= 24 && DM) d = Math.max(24, DM.D[Math.min(DM.nz - 1, Math.max(0, Math.round((z - DM.z0) / DM.c - 0.5))) * DM.nx + Math.min(DM.nx - 1, Math.max(0, Math.round((x - DM.x0) / DM.c - 0.5)))]);
        dist[c] = d;
        if (!suya) continue;
        let hay = false;
        const P0 = pin(x, z), id0 = P0 ? P0[0] : 0, w0 = P0 ? P0[1] : 0;
        for (let v = 0; v < 5; v++) for (let u = 0; u < 5; u++) {
          const px = x0 + u / 4 * dx, pz = z0 + v / 4 * dz, q = bor[c] ? null : pin(px, pz);
          if (!bor[c] && ((q ? q[0] : 0) !== id0 || Math.abs((q ? q[1] : 0) - w0) > 0.15)) bor[c] = 1;
          if (D9[v * 18 + u * 2] = dl(px, pz)) hay = true;
        }
        if (!hay) continue;
        for (let v = 0; v < 9; v++) for (let u = 0; u < 9; u++) if (u & 1 || v & 1) D9[v * 9 + u] = dl(x0 + u / 8 * dx, z0 + v / 8 * dz);
        for (let e = 0; e < 3; e++) {
          // cuánto se aparta el relieve de una malla de 1, 2 o 4 divisiones
          const p = 8 >> e;
          let m = 0;
          for (let v = 0; v < 9; v++) for (let u = 0; u < 9; u++) {
            const a = Math.min(8 - p, u - u % p), f = Math.min(8 - p, v - v % p), s = (u - a) / p, t = (v - f) / p, k = f * 9 + a;
            m = Math.max(m, Math.abs(D9[v * 9 + u] - (D9[k] * (1 - s) + D9[k + p] * s) * (1 - t) - (D9[k + p * 9] * (1 - s) + D9[k + p * 9 + p] * s) * t));
          }
          err[e][c] = m;
        }
      }
      if ((j & 15) === 0) {
        progress(0.22 + 0.2 * j / nz);
        await expYield();
      }
    }
    const tope = { liviana: 22e4, alta: 85e4 }[o.malla] || 45e4;
    let nf = 0, nv = 0, caras = 0;
    for (let k = 1, q = 1, v = 0; v < 30; v++, k *= 1.3, q *= 0.88) {
      nf = nv = caras = 0;
      for (let c = 0; c < nc; c++) {
        const d = dist[c], tol = k * (0.035 + 3e-3 * Math.max(0, d - 8));
        let n = cinta && d < Zc + 0.7 * Lm || d < 14 * q ? lado(0.95) : 1;
        if (err[0][c] > tol) n = Math.max(n, 2);
        if (err[1][c] > tol) n = Math.max(n, 4);
        if (err[2][c] > tol) n = Math.max(n, 8);
        if (bor[c]) n = Math.max(n, d < 35 * q ? lado(0.5) : d < 80 * q ? lado(0.95) : d < 160 * q ? lado(1.9) : 1);
        n = Math.min(n, nMax), niv[c] = n;
        if (n > 1) nf++, nv += (n + 1) * (n + 1), caras += n * n;
      }
      if (caras <= tope) break;
    }
    const nEn = (i, j) => i >= 0 && j >= 0 && i < nx - 1 && j < nz - 1 ? niv[j * (nx - 1) + i] : 1;
    const FB = new ArrayBuffer(8 + nf * 8 + nv * 4), FI = new Int32Array(FB), FF = new Float32Array(FB), finoEn = /* @__PURE__ */ new Map();
    // -1: cada celda trae su propia división
    FI[0] = nf, FI[1] = -1;
    let fo = 2;
    const tapa = suya && typeof cxTapa === "function" && (world.__cxS || []).some((S) => S.sup === "asfalto") ? cxTapa : () => false;
    const W1 = cinta ? W2 - 1 : 0, alt = (x, z) => {
      const h = hf(x, z);
      // debajo de la cinta de la pista el terreno se hunde para no asomar
      return W1 > 0 && (cerca(x, z) < W1 || tapa(x, z, 0.55)) ? (sunk++, h - 0.3) : h;
    };
    // las esquinas son las mismas para las cuatro celdas que se tocan
    const esq = (i, j) => nEn(i - 1, j - 1) > 1 && nEn(i, j - 1) > 1 && nEn(i - 1, j) > 1 && nEn(i, j) > 1 ? alt(b.xMin + i * dx, b.zMin + j * dz) : H[j * nx + i];
    /** Altura en un borde de celda (de la esquina a a la esquina c), con m divisiones: las de la celda vecina más gruesa. */
    const enBorde = (ia, ja, ic, jc, m, t) => {
      const f = t * m, k = Math.min(m - 1, Math.floor(f)), s = f - k, y = (q) => q === 0 ? esq(ia, ja) : q === m ? esq(ic, jc) : alt(b.xMin + (ia + (ic - ia) * q / m) * dx, b.zMin + (ja + (jc - ja) * q / m) * dz);
      return s < 1e-6 ? y(k) : s > 1 - 1e-6 ? y(k + 1) : y(k) * (1 - s) + y(k + 1) * s;
    };
    for (let j = 0; j < nz - 1; j++) {
      for (let i = 0; i < nx - 1; i++) {
        const N = nEn(i, j);
        if (N < 2) continue;
        FI[fo++] = j * (nx - 1) + i;
        FI[fo++] = N;
        finoEn.set(j * (nx - 1) + i, [fo, N]);
        const mi = Math.min(N, nEn(i - 1, j)), md = Math.min(N, nEn(i + 1, j)), ma = Math.min(N, nEn(i, j - 1)), mb = Math.min(N, nEn(i, j + 1));
        for (let v = 0; v <= N; v++) for (let u = 0; u <= N; u++) FF[fo++] = u === 0 ? enBorde(i, j, i, j + 1, mi, v / N) : u === N ? enBorde(i + 1, j, i + 1, j + 1, md, v / N) : v === 0 ? enBorde(i, j, i + 1, j, ma, u / N) : v === N ? enBorde(i, j + 1, i + 1, j + 1, mb, u / N) : alt(b.xMin + (i + u / N) * dx, b.zMin + (j + v / N) * dz);
      }
      if ((j & 15) === 0) {
        progress(0.42 + 0.15 * j / nz);
        await expYield();
      }
    }
    files.push({ name: "terreno_fino.bin", data: new Uint8Array(FB) });
    // altura de la malla exportada en un punto
    const malla = (x, z) => {
      const fx = Math.min(nx - 1.0001, Math.max(0, (x - b.xMin) / dx)), fz = Math.min(nz - 1.0001, Math.max(0, (z - b.zMin) / dz)), i = Math.floor(fx), j = Math.floor(fz), o2 = finoEn.get(j * (nx - 1) + i);
      const bi = (a, c, d, e, u, v) => (a * (1 - u) + c * u) * (1 - v) + (d * (1 - u) + e * u) * v;
      if (o2 == null) return bi(H[j * nx + i], H[j * nx + i + 1], H[(j + 1) * nx + i], H[(j + 1) * nx + i + 1], fx - i, fz - j);
      const N = o2[1], V1 = N + 1, gx = (fx - i) * N, gz = (fz - j) * N, p = Math.min(N - 1, Math.floor(gx)), q = Math.min(N - 1, Math.floor(gz)), k = o2[0] + q * V1 + p;
      return bi(FF[k], FF[k + 1], FF[k + V1], FF[k + V1 + 1], gx - p, gz - q);
    };
    files.push({ name: "terreno_alturas.f32", data: new Uint8Array(H.buffer) });
    // ---- textura
    progress(0.34, "Preparando la textura satelital…");
    let texInfo = null;
    if (world.ground && world.ground.data) {
      const g = world.ground, cap = o.texSize || 4096;
      const tw = expPow2(g.width, cap), th = expPow2(g.height, cap);
      files.push({ name: "textura_suelo.png", data: await expTexturePng(g, tw, th) });
      texInfo = { file: "textura_suelo.png", width: tw, height: th, mPerPx: +(Math.max(spanX / tw, spanZ / th)).toFixed(3) };
    } else warnings.push("El mundo no trae textura de suelo.");
    // ---- mapa de superficies
    progress(0.5, "Generando el mapa de superficies…");
    const sw = expPow2(texInfo ? texInfo.width / 2 : 1024, 2048), sh = expPow2(texInfo ? texInfo.height / 2 : 1024, 2048);
    const sg = world.surfaceGrid;
    const surfAt = typeof world.surface === "function" ? (x, z) => world.surface(x, z) : sg && sg.ids ? (x, z) => {
      const i = Math.min(sg.nx - 1, Math.max(0, Math.round((x - sg.x0) / sg.dx))), j = Math.min(sg.nz - 1, Math.max(0, Math.round((z - sg.z0) / sg.dx)));
      return sg.ids[j * sg.nx + i];
    } : null;
    if (surfAt) {
      const px = new Uint8ClampedArray(sw * sh * 4), cnt = new Float64Array(EXP_SURF.length);
      for (let j = 0; j < sh; j++) {
        const z = b.zMin + (j + 0.5) / sh * spanZ;
        for (let i = 0; i < sw; i++) {
          const x = b.xMin + (i + 0.5) / sw * spanX, id = surfAt(x, z) | 0, c = (EXP_SURF[id] || EXP_SURF[0])[2], p = (j * sw + i) * 4;
          px[p] = c[0];
          px[p + 1] = c[1];
          px[p + 2] = c[2];
          px[p + 3] = 255;
          cnt[id] = (cnt[id] || 0) + 1;
        }
        await expYield();
      }
      files.push({ name: "superficies_color.png", data: await expRgbaToPng(px, sw, sh) });
    }
    // ---- camino de alta resolución (cinta)
    progress(0.62, "Construyendo el camino…");
    let roadMesh = null;
    if (o.roadMesh !== false) {
      // sección real: cada columna copia la altura del simulador; el borde se clava en el terreno
      const lado = Math.max(4, Math.round(W2 / 0.62)), LA = Array.from({ length: 2 * lado + 1 }, (q, m) => -W2 + 2 * W2 * m / (2 * lado));
      if (road.sup) {
        // con asfalto se agregan columnas en el borde de la cinta, al pie del escalón y donde la textura se espeja
        for (const e of [hw - 0.02, hw + 0.24, hw + CM_BORDE]) for (const q of [-1, 1]) {
          const m = LA.findIndex((x) => Math.abs(x - q * e) < 0.12 && Math.abs(x) < W2 - 0.01);
          m < 0 ? LA.push(q * e) : LA[m] = q * e;
        }
        LA.sort((a, b) => a - b);
      }
      const M = LA.length, ds = Math.max(0.75, L * M * 2 / 26e4), ns = Math.max(2, Math.ceil(L / ds) + 1), v = [], f = [], uvm = [];
      const mic = typeof world.groundHeight === "function" ? (x, z) => {
        let a = 0;
        for (const [p, q] of [[0, 0], [0.3, 0], [-0.3, 0], [0, 0.3], [0, -0.3]]) a += world.groundHeight(x + p, z + q) - hf(x + p, z + q);
        return Math.max(-0.08, Math.min(0.08, a / 5));
      } : () => 0;
      for (let k = 0; k < ns; k++) {
        const s = Math.min(L, k * L / (ns - 1)), p = at(s), t = tang(s), nxv = -t[1], nzv = t[0], ri = Math.min(road.n - 1, Math.round(s / road.ds));
        const pu = puentes.length && puentes.some((q) => ri >= q.i0 && ri <= q.i1), t2 = tang(Math.min(L, s + 2)), t1 = tang(Math.max(0, s - 2)), giro = Math.asin(Math.max(-1, Math.min(1, t1[0] * t2[1] - t1[1] * t2[0]))) / 4, Rm = Math.abs(giro) > 1e-3 ? 0.9 / Math.abs(giro) : 1e9;
        for (let m = 0; m < M; m++) {
          let off = LA[m];
          const o1 = off, a = Math.abs(off);
          if (a > Rm && off * giro > 0) off = Math.sign(off) * Rm;
          const x = p.x + nxv * off, z = p.z + nzv * off;
          let y;
          if (pu) y = p.y - 0.035 * a + 0.02;
          else if (m === 0 || m === M - 1) y = malla(x, z) - 0.05;
          else {
            y = hf(x, z) + 0.025 + (a < hw ? mic(x, z) : 0);
            if (a > W1 - 0.3) y = Math.max(y, malla(x, z) + 0.02);
            // por acá pasa el asfalto que sigue de largo: la pista queda debajo
            if (tapa(x, z, 0.3)) y -= 0.06;
          }
          v.push(expR3(x), expR3(-z), expR3(y));
          uvm.push(expR3(o1), expR3(s));
        }
        if (k > 0) for (let m = 0; m < M - 1; m++) {
          const a = (k - 1) * M + m, c = k * M + m;
          f.push(a, a + 1, c + 1, c);
        }
        if ((k & 127) === 0) await expYield();
      }
      roadMesh = { file: "camino.json", vertices: v.length / 3, quads: f.length / 4, filas: ns };
      files.push({ name: "camino.json", data: new TextEncoder().encode(JSON.stringify({ v, f, uv: uvm })) });
    }
    // ---- driveline (extendida antes del inicio y después de la llegada)
    progress(0.72, "Trazando la driveline…");
    // el camino ya trae hasta 50 m planos en cada punta (S0 = largada, S1 = llegada); la driveline completa 50 m antes y 150 después
    const S0 = closed ? 0 : road.s0 || 0, S1 = closed ? L : road.s1 ?? L, LT = S1 - S0, PRE = Math.max(0, 50 - S0), POST = Math.max(20, 150 - (L - S1)), DS = 4;
    const ptAt = (s) => {
      if (s >= 0 && s <= L) return at(s);
      let sw2 = s;
      if (closed) {
        sw2 = (s % L + L) % L;
        return at(sw2);
      }
      const e = s < 0 ? at(0) : at(L), t = s < 0 ? tang(0) : tang(L), d = s < 0 ? s : s - L;
      const x = Math.min(b.xMax - 2, Math.max(b.xMin + 2, e.x + t[0] * d)), z = Math.min(b.zMax - 2, Math.max(b.zMin + 2, e.z + t[1] * d));
      // la extensión sigue a la altura del camino (el terreno cerca se adapta a él), nunca a la del terreno natural
      return { x, z, y: Math.max(e.y, hf(x, z)) };
    };
    const ss = [];
    for (let s = -PRE; s < -0.5; s += DS) ss.push(s);
    for (let s = 0; s < L; s += DS) ss.push(s);
    ss.push(L);
    for (let s = L + DS; s <= L + POST + 1e-6; s += DS) ss.push(s);
    // un punto justo en la largada y otro en la llegada
    for (const q of [S0, S1]) {
      let k = 0;
      for (let i = 1; i < ss.length; i++) if (Math.abs(ss[i] - q) < Math.abs(ss[k] - q)) k = i;
      ss[k] = q;
    }
    const pts = ss.map((s) => {
      const p = ptAt(s);
      return [expR3(p.x), expR3(-p.z), expR3(p.y + 0.05)];
    });
    const nearest = (s) => {
      let bi = 0, bd = 1 / 0;
      for (let i = 0; i < ss.length; i++) {
        const dd = Math.abs(ss[i] - s);
        if (dd < bd) {
          bd = dd;
          bi = i;
        }
      }
      return bi;
    };
    const events = [["inicio", S0], ["parcial_1", S0 + LT / 3], ["parcial_2", S0 + 2 * LT / 3], ["llegada", S1], ["fin_del_tramo", L + POST]].map(([n, s]) => ({ name: n, dist: +s.toFixed(1), index: nearest(s) }));
    const t0 = tang(S0), c0 = ptAt(S0 - 8);
    const car = { pos: [expR3(c0.x), expR3(-c0.z), expR3(Math.max(c0.y, hf(c0.x, c0.z)) + 0.4)], dir: [expR3(t0[0]), expR3(-t0[1])], yawDeg: +(Math.atan2(-t0[1], t0[0]) * 180 / Math.PI).toFixed(2) };
    if (!closed && (S0 < 45 || L - S1 < 45)) warnings.push("No hubo lugar para los 50 m planos de " + (S0 < 45 ? "la largada (quedaron " + Math.round(S0) + " m)" : "") + (S0 < 45 && L - S1 < 45 ? " y " : "") + (L - S1 < 45 ? "la llegada (quedaron " + Math.round(L - S1) + " m)" : "") + ": se cruzan con el camino o con el borde del mapa.");
    if (closed) warnings.push("El circuito es cerrado: en Richard Burns Rally el tramo va de punta a punta. Se exportó una sola vuelta.");
    // ---- casas
    progress(0.8, "Exportando casas y árboles…");
    let bFile = null, nB = 0, fuera = () => false;
    if (typeof ed3Load === "function") {
      await ed3Load(world);
      if (ed3Bor().length || ed3.au.arb) fuera = ed3Quitado; // borrado con la brocha del editor 3D
    }
    if (o.buildings !== false && world.buildings && world.buildings.length) {
      const arr = [];
      for (const bd of world.buildings) {
        if (fuera("obj", bd.cx, bd.cz, bd.w, bd.d, bd.yaw)) continue;
        let fp;
        if (bd.poly && bd.poly.length >= 3) fp = bd.poly.map((p) => [p[0], p[1]]);
        else {
          const c = Math.cos(bd.yaw), s = -Math.sin(bd.yaw), hw2 = bd.w / 2, hd = bd.d / 2;
          fp = [[bd.cx + c * hw2 - s * hd, bd.cz + s * hw2 + c * hd], [bd.cx - c * hw2 - s * hd, bd.cz - s * hw2 + c * hd], [bd.cx - c * hw2 + s * hd, bd.cz - s * hw2 - c * hd], [bd.cx + c * hw2 + s * hd, bd.cz + s * hw2 - c * hd]];
        }
        let q = fp.map((p) => [expR3(p[0]), expR3(-p[1])]), area = 0;
        for (let i = 0; i < q.length; i++) {
          const p = q[i], r = q[(i + 1) % q.length];
          area += p[0] * r[1] - r[0] * p[1];
        }
        if (area < 0) q.reverse();
        const z0 = (bd.y != null ? bd.y : hf(bd.cx, bd.cz)) - 0.3, hgt = (bd.wallH || 5) + (bd.roofH || 0) * 0.5;
        arr.push({ fp: q, z0: expR3(z0), z1: expR3(z0 + 0.3 + hgt) });
      }
      nB = arr.length;
      bFile = "casas.json";
      files.push({ name: bFile, data: new TextEncoder().encode(JSON.stringify(arr)) });
    }
    // ---- árboles (reducidos: RBR no soporta decenas de miles de objetos sueltos)
    let tFile = null, nT = 0;
    const tr = world.vegetation && world.vegetation.trees, maxT = o.maxTrees == null ? 1500 : o.maxTrees;
    if (tr && tr.count && maxT > 0) {
      const k = Math.max(1, Math.ceil(tr.count / maxT));
      const rows = ["x,y,z,escala,tipo"];
      for (let i = 0; i < tr.count; i += k) {
        if (!(tr.x[i] >= b.xMin - 5 && tr.x[i] <= b.xMax + 5 && tr.z[i] >= b.zMin - 5 && tr.z[i] <= b.zMax + 5)) continue; // árboles quitados: coordenadas fuera del área
        if (fuera("veg", tr.x[i], tr.z[i])) continue;
        rows.push([expR3(tr.x[i]), expR3(-tr.z[i]), expR3(tr.y[i]), expR3(tr.scale[i]), tr.kind[i]].join(","));
        nT++;
      }
      tFile = "arboles.csv";
      files.push({ name: tFile, data: new TextEncoder().encode(rows.join("\n")) });
    }
    // ---- piedras (las más grandes primero; se modelan como geometría en Blender)
    let rFile = null, nR = 0;
    const maxR = o.maxRocks == null ? 800 : o.maxRocks;
    if (maxR > 0) {
      let rk = null;
      try {
        rk = world.v2 && world.v2.rocks || ensureV2(world).rocks;
      } catch (err) {
        warnings.push("No se pudieron obtener las piedras: " + err.message);
      }
      if (rk && rk.count) {
        const idx = [];
        for (let i = 0; i < rk.count; i++) if (rk.size[i] >= 0.3 && !fuera("piedras", rk.x[i], rk.z[i])) idx.push(i);
        idx.sort((a, b) => rk.size[b] - rk.size[a]);
        const rows = ["x,y,z,tamano,giro,aplastada,hundida,variante"];
        for (const i of idx.slice(0, maxR)) {
          rows.push([expR3(rk.x[i]), expR3(-rk.z[i]), expR3(rk.y[i]), expR3(rk.size[i]), expR3(rk.rot[i]), expR3(rk.squash[i]), expR3(rk.sink[i]), rk.variant[i]].join(","));
          nR++;
        }
        rFile = "piedras.csv";
        files.push({ name: rFile, data: new TextEncoder().encode(rows.join("\n")) });
        if (idx.length > nR) warnings.push("Se exportaron las " + nR + " piedras más grandes de " + idx.length + ".");
      }
    }
    if (world.bridges && world.bridges.length) warnings.push("Hay " + world.bridges.length + " puente(s): el terreno exportado no incluye el tablero; modelalos aparte.");
    // ---- texturas finas del suelo: la foto satelital da el color (por vértice en Blender) y estas dan el detalle
    let suelo = null;
    if (o.detailTex !== false) {
      progress(0.87, "Texturas finas del suelo y de la pista…");
      await expYield();
      try {
        suelo = await expSuelo(world, files);
      } catch (err) {
        warnings.push("No se pudieron generar las texturas finas: " + err.message);
      }
    }
    // ---- stage.json
    const blockCells = Math.max(8, Math.round(200 / Math.max(dx, dz)));
    const J = {
      format: "simulador-rally/rbr-export/1",
      name,
      generado: (/* @__PURE__ */ new Date()).toISOString(),
      coordinates: "Blender: X este, Y norte (= -z del simulador), Z arriba; metros",
      bounds: { xMin: expR3(b.xMin), xMax: expR3(b.xMax), yMin: expR3(-b.zMax), yMax: expR3(-b.zMin) },
      terrain: { file: "terreno_alturas.f32", fino: "terreno_fino.bin", celdasFinas: nf, carasFinas: caras, dtype: "float32 little-endian", nx, nz, dx: expR3(dx), dy: expR3(dz), xMin: expR3(b.xMin), yMax: expR3(-b.zMin), rowOrder: "fila 0 = norte", blockCells, minZ: expR3(H.reduce((a, c) => Math.min(a, c), 1 / 0)), maxZ: expR3(H.reduce((a, c) => Math.max(a, c), -1 / 0)) },
      texture: texInfo,
      surfaceMap: { file: "superficies_color.png", width: sw, height: sh, legend: EXP_SURF.map((s, i) => ({ id: i, name: s[0], nombre: s[1], rgb: s[2] })) },
      road: { length0: expR3(L), length: expR3(LT), halfWidth: hw, shoulder, closed, tipo: world.options && world.options.roadSurface === SURF.DIRT ? "DIRT" : "GRAVEL" },
      roadMesh,
      sueloFino: suelo,
      driveline: { points: pts, spacing: DS, extensionBefore: PRE, extensionAfter: POST, events },
      carLocation: car,
      buildingsFile: bFile,
      treesFile: tFile,
      rocksFile: rFile,
      warnings
    };
    let ed = { objetos: 0, piedras: 0, vegetacion: 0 };
    if (o.editor !== false) {
      progress(0.88, "Agregando tus objetos y texturas…");
      ed = await ed3Export(world, files, J);
      progress(0.9, "Cielo y cerros lejanos…");
      await ceExport(files, J);
      progress(0.92, "Horneando la luz (rebotes y cielo)…");
      await expYield();
      if (!await lzExport(world, files, J)) LZ.si && warnings.push("No se pudo hornear la luz global en esta placa de video; en Blender se usa la luz simple.");
    }
    if (o.trackId > 0) J.trackId = o.trackId | 0;
    if (o.aspecto) J.aspecto = o.aspecto;
    files.push({ name: "EXPORTAR_A_RBR.bat", data: new TextEncoder().encode(EXP_BAT.replace(/\r?\n/g, "\r\n")) });
    files.push({ name: "exportar_a_rbr.py", data: new TextEncoder().encode(EXP_AUTO) });
    files.push({ name: "stage.json", data: new TextEncoder().encode(JSON.stringify(J)) });
    files.push({ name: "importar_en_blender.py", data: new TextEncoder().encode(EXP_PY) });
    files.push({ name: "LEEME.md", data: new TextEncoder().encode(EXP_README) });
    progress(0.92, "Empaquetando…");
    const blob = expZip(files.map((f) => ({ name: name + "/" + f.name, data: f.data })));
    progress(1, "Listo");
    return {
      blob,
      filename: name + "_blender_rbr.zip",
      stats: { step: +Math.max(dx, dz).toFixed(2), vertices: nx * nz, blocks: Math.ceil((nx - 1) / blockCells) * Math.ceil((nz - 1) / blockCells), sunkVertices: sunk, texture: texInfo && texInfo.width + "x" + texInfo.height, driveline: pts.length, houses: nB, trees: nT + ed.vegetacion, rocks: nR + ed.piedras, objects: ed.objetos, length: L, sizeMB: +(blob.size / 1048576).toFixed(1), warnings }
    };
  }
  // Genera y descarga el .zip sin arrancar la simulación (lo llama generate() con el botón "Generar circuito y exportar").
  async function expOnlyFlow(o, e) {
    setLoadProgress(0.9, "Exportando el circuito…");
    await nextTick();
    try {
      e && e.dispose && e.dispose();
    } catch {
    }
    const res = await exportWorldRBR(o, { name: "circuito_" + (/* @__PURE__ */ new Date()).toISOString().slice(0, 10), step: +window.__expStep || 0, texSize: 4096, maxTrees: 1500, maxRocks: 800, roadMesh: true, buildings: true }, (f, m) => setLoadProgress(0.9 + 0.1 * f, "Exportando: " + m));
    const a = document.createElement("a");
    a.href = URL.createObjectURL(res.blob);
    a.download = res.filename;
    document.body.appendChild(a);
    a.click();
    setTimeout(() => {
      URL.revokeObjectURL(a.href);
      a.remove();
    }, 4e3);
    const st = res.stats;
    setLoadProgress(1, "Listo: " + res.filename + " (" + st.sizeMB + " MB) \xB7 malla " + st.step + " m, " + st.vertices.toLocaleString() + " v\xE9rtices \xB7 textura " + st.texture + " \xB7 " + st.houses + " casas \xB7 " + st.trees + " \xE1rboles \xB7 " + st.rocks + " piedras \xB7 " + st.objects + " objetos" + (st.warnings.length ? " \xB7 \u26A0 " + st.warnings.join(" ") : ""));
    qsel("#btnLoadBack").style.display = "";
    window.__lastExport = res;
  }
  // ---- interfaz
  function initExportUi() {
    const $ = (s) => document.querySelector(s), dlg = $("#expDlg");
    if (!dlg) return;
    const gen = $("#btnGenerate"), ge = $("#btnGenerateExp");
    if (gen && ge) {
      const sync = () => {
        ge.disabled = gen.disabled;
      };
      sync();
      new MutationObserver(sync).observe(gen, { attributes: true, attributeFilter: ["disabled"] });
      ge.addEventListener("click", () => {
        window.__expOnly = true;
        gen.click();
        window.__expOnly = false;
      });
    }
    const hb = $("#btnHelp"), hf = $("#helpFrame");
    if (hb && hf) {
      hb.addEventListener("click", () => {
        if (!hf.srcdoc) hf.srcdoc = EXP_HELP;
        showScreen("screenHelp");
      });
      const ho = $("#helpOpen");
      ho && ho.addEventListener("click", () => {
        window.open(URL.createObjectURL(new Blob([EXP_HELP], { type: "text/html" })), "_blank");
      });
    }
    let busy = false, wasPaused = false;
    // Track ID: vacío = uno fijo según el nombre (nunca 0: RBR no carga el tramo 0 y se cierra al largar)
    const idAuto = () => {
      let h = 2166136261;
      for (const c of ($("#expName").value || "tramo").trim()) h = Math.imul(h ^ c.codePointAt(0), 16777619) >>> 0;
      return 5001 + h % 900;
    }, idDe = () => {
      const v = Math.round(+$("#expId").value);
      return v >= 1 && v <= 9999 ? v : idAuto();
    }, idVer = () => $("#expId").placeholder = "automático: " + idAuto();
    if ($("#expId")) $("#expName").addEventListener("input", idVer), idVer();
    const open = () => {
      const g = window.__rally && window.__rally.game;
      if (!g || !g.world) return;
      wasPaused = g.paused;
      g.paused = true;
      $("#expInfo").textContent = "";
      dlg.classList.add("on");
    };
    const close = () => {
      if (busy) return;
      dlg.classList.remove("on");
      const g = window.__rally && window.__rally.game;
      if (g && !wasPaused && !$("#pause").classList.contains("on")) g.paused = false;
    };
    for (const id of ["#btnExport", "#btnExport2"]) {
      const b = $(id);
      b && b.addEventListener("click", () => {
        open();
        b.blur();
      });
    }
    $("#expClose").addEventListener("click", close);
    $("#expGo").addEventListener("click", async () => {
      if (busy) return;
      const g = window.__rally && window.__rally.game;
      if (!g) return;
      busy = true;
      $("#expGo").disabled = true;
      const info = $("#expInfo");
      try {
        const res = await exportWorldRBR(g.world, {
          name: ($("#expName").value || "tramo").trim(),
          trackId: idDe(),
          malla: $("#expMalla") ? $("#expMalla").value : "", aspecto: $("#expBri") ? { brillo: +$("#expBri").value, saturacion: +$("#expSat").value, detalle: +$("#expDet").value } : null,
          step: +$("#expStep").value || 0,
          texSize: +$("#expTex").value || 4096,
          maxTrees: +$("#expTrees").value,
          maxRocks: +$("#expRocks").value,
          roadMesh: $("#expRoad").checked,
          buildings: $("#expHouses").checked
        }, (f, m) => {
          info.textContent = Math.round(f * 100) + " % · " + m;
        });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(res.blob);
        a.download = res.filename;
        document.body.appendChild(a);
        a.click();
        setTimeout(() => {
          URL.revokeObjectURL(a.href);
          a.remove();
        }, 4e3);
        const s = res.stats;
        info.textContent = "Listo: " + res.filename + " (" + s.sizeMB + " MB) · malla " + s.step + " m, " + s.vertices.toLocaleString() + " vértices en " + s.blocks + " bloques · textura " + s.texture + " · driveline " + s.driveline + " puntos · " + s.houses + " casas · " + s.trees + " árboles · " + s.rocks + " piedras · " + s.objects + " objetos" + (s.warnings.length ? " · ⚠ " + s.warnings.join(" ") : "");
        window.__lastExport = res;
      } catch (e) {
        console.error(e);
        info.textContent = "Error: " + (e && e.message ? e.message : e);
      }
      busy = false;
      $("#expGo").disabled = false;
    });
  }
  document.readyState === "loading" ? window.addEventListener("DOMContentLoaded", initExportUi) : initExportUi();

