  // src/edit3d/foto.js
  // Foto satelital fina. La foto del tramo es una sola imagen de hasta 4096 puntos: en 4 km queda a 1 m por punto. Acá se baja la
  // misma foto con más acercamiento, solo cerca del camino, partida en cuadros de 1024 puntos. No se guarda el color sino
  // cuánto más clara u oscura es cada parte que su entorno (un byte por punto, 128 = igual): multiplica a la foto de siempre, así no
  // hay costuras, no cambia el color ya corregido y ocupa la cuarta parte.
  var FI_N = 1024, FI_U = 1000, FI_B = 12, FI_MAX = 96, FI_TES = 1500;
  ed3.fi = { on: true, rbr: false, msg: "" };
  try {
    ed3.fi.on = localStorage.getItem("rbrte.fotofina") !== "no";
    ed3.fi.rbr = localStorage.getItem("rbrte.fotofinaRbr") === "si";
  } catch {
  }
  /** Cuadros de lado c que quedan a menos de R metros del camino, en orden de recorrido. */
  function fiCuadros(w, c, R) {
    const b = w.bounds, r = w.road, nx = Math.ceil((b.xMax - b.xMin) / c), nz = Math.ceil((b.zMax - b.zMin) / c), S = /* @__PURE__ */ new Set(), st = Math.max(1, Math.round(10 / r.ds));
    for (let k = 0; k < r.n; k += st) {
      const i0 = Math.max(0, Math.floor((r.x[k] - R - b.xMin) / c)), i1 = Math.min(nx - 1, Math.floor((r.x[k] + R - b.xMin) / c)), j0 = Math.max(0, Math.floor((r.z[k] - R - b.zMin) / c)), j1 = Math.min(nz - 1, Math.floor((r.z[k] + R - b.zMin) / c));
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) S.add(j * nx + i);
    }
    return { nx, nz, L: [...S] };
  }
  /** El mayor detalle que entra: primero se achica la franja junto al camino y después el acercamiento. null = no se gana nada. */
  function fiPlan(w, zMax, tope) {
    const lat = ed3Frame().to(0, 0)[1], base = w.ground.mPerPx;
    for (let z = zMax; z > 10; z--) {
      const m = tileMetersPerPixel(lat, z);
      if (m * 1.4 > base) return null;
      for (const R of [220, 160, 110, 75]) {
        const q = fiCuadros(w, FI_U * m, R);
        if (q.L.length <= tope && q.L.length * (FI_U / 256) ** 2 <= FI_TES) return { z, m, R, c: FI_U * m, ...q };
      }
    }
    return null;
  }
  /** Esri contesta con un cartel gris donde no tiene ese acercamiento; y si falla, el respaldo es una foto de 10 m. */
  function fiVacia(t) {
    if (!t || !t.data || t.src && !/esri|ortofoto/.test(t.src)) return true;
    let g = 0, n = 0, s = 0;
    for (let p = 0; p < t.data.length; p += 388, n++) {
      const a = t.data[p], b = t.data[p + 1], c = t.data[p + 2];
      s += b;
      if (Math.abs(a - b) < 5 && Math.abs(b - c) < 5) g++;
    }
    if (g < n * 0.97 || s / n < 150) return false;
    // gris parejo: casi todos los puntos del mismo valor
    const h = new Uint32Array(256);
    for (let p = 1; p < t.data.length; p += 388) h[t.data[p]]++;
    return Math.max(...[...h].map((v, i) => v + (h[i + 1] || 0) + (h[i - 1] || 0))) > n * 0.6;
  }
  var FI_LIN = Float32Array.from({ length: 256 }, (_2, i) => (i / 255) ** 2.2);
  /** Desenfoque gaussiano de una imagen cuadrada de lado N. */
  function fiBorra(A, N, s) {
    const r = Math.ceil(2.6 * s), K = [], B = new Float32Array(N * N), O = new Float32Array(N * N);
    let t = 0;
    for (let i = -r; i <= r; i++) K.push(Math.exp(-i * i / (2 * s * s))), t += K[K.length - 1];
    for (let i = 0; i < K.length; i++) K[i] /= t;
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      let v = 0;
      for (let i = -r; i <= r; i++) v += A[y * N + Math.max(0, Math.min(N - 1, x + i))] * K[i + r];
      B[y * N + x] = v;
    }
    for (let y = 0; y < N; y++) for (let i = -r; i <= r; i++) {
      const o = Math.max(0, Math.min(N - 1, y + i)) * N, k = K[i + r], p = y * N;
      for (let x = 0; x < N; x++) O[p + x] += B[o + x] * k;
    }
    return O;
  }
  /** Claridad de una tesela. Donde no hay ese acercamiento se agranda la del nivel anterior. null = tampoco está. */
  async function fiTesela(src, z, x, y, sig) {
    for (let d = 0; d < 2; d++) {
      const t = await guardedFetch((sg) => src.getSatTile(z - d, x >> d, y >> d, { signal: sg }), { signal: sig, timeoutMs: 3e4, retries: 1, label: "La foto fina" }).catch((e) => {
        if (e && e.name === "AbortError") throw e;
      });
      if (fiVacia(t)) continue;
      const D = t.data, L = (p) => 0.25 * FI_LIN[D[p * 4]] + 0.65 * FI_LIN[D[p * 4 + 1]] + 0.1 * FI_LIN[D[p * 4 + 2]], o = new Float32Array(65536);
      if (!d) for (let p = 0; p < 65536; p++) o[p] = L(p);
      else for (let v = 0; v < 256; v++) for (let u = 0; u < 256; u++) {
        const X = Math.min(254.99, (x & 1) * 128 + u / 2), Y = Math.min(254.99, (y & 1) * 128 + v / 2), i = X | 0, j = Y | 0, a = X - i, b = Y - j, p = j * 256 + i;
        o[v * 256 + u] = (L(p) * (1 - a) + L(p + 1) * a) * (1 - b) + (L(p + 256) * (1 - a) + L(p + 257) * a) * b;
      }
      return o;
    }
    return null;
  }
  /** Un cuadro: junta las teselas, las pasa a metros del tramo y se queda con el detalle que la foto de base no tiene. */
  async function fiCuadro(w, P, src, q, sig, T) {
    const b = w.bounds, g = w.ground, F = ed3Frame(), i = q % P.nx, j = Math.floor(q / P.nx), M = Math.ceil(2.6 * 0.7 * g.mPerPx / P.m) + 1, N = FI_N + 2 * M, x0 = b.xMin + i * P.c - (FI_B + M - 0.5) * P.m, z0 = b.zMin + j * P.c - (FI_B + M - 0.5) * P.m;
    const X = new Float64Array(N), Y = new Float64Array(N);
    for (let k = 0; k < N; k++) X[k] = lonLatToTile(F.to(x0 + k * P.m, 0)[0], 0, P.z)[0] * 256 - 0.5, Y[k] = lonLatToTile(0, F.to(0, z0 + k * P.m)[1], P.z)[1] * 256 - 0.5;
    const a0 = Math.floor(X[0]) >> 8, a1 = Math.floor(X[N - 1]) + 1 >> 8, c0 = Math.floor(Y[0]) >> 8, c1 = Math.floor(Y[N - 1]) + 1 >> 8, W = (a1 - a0 + 1) * 256, H = (c1 - c0 + 1) * 256, L = new Float32Array(W * H).fill(-1), pid = [];
    for (let y = c0; y <= c1; y++) for (let x = a0; x <= a1; x++) pid.push((async () => {
      const k = x + ":" + y;
      // las teselas del borde las usan dos cuadros: se guardan ya en claridad
      T.has(k) || T.set(k, fiTesela(src, P.z, x, y, sig));
      const t = await T.get(k);
      if (!t) return 0;
      for (let v = 0; v < 256; v++) L.set(t.subarray(v * 256, v * 256 + 256), ((y - c0) * 256 + v) * W + (x - a0) * 256);
      return 1;
    })());
    const ok = (await Promise.all(pid)).reduce((a, v) => a + v, 0);
    if (!ok) return null;
    await expYield();
    const A = new Float32Array(N * N), O = new Uint8Array(FI_N * FI_N).fill(128), nada = new Uint8Array(N * N);
    let me = 0, nm = 0, t0 = performance.now();
    // se trabaja de a ratos cortos para no trabar la vista
    const resp = async (y) => {
      if ((y & 31) === 0 && performance.now() - t0 > 20) await expYield(), t0 = performance.now();
    };
    for (let y = 0; y < N; y++) {
      await resp(y);
      const fy = Y[y] - c0 * 256, v0 = Math.max(0, Math.min(H - 2, Math.floor(fy))), v = fy - v0;
      for (let x = 0; x < N; x++) {
        const fx = X[x] - a0 * 256, u0 = Math.max(0, Math.min(W - 2, Math.floor(fx))), u = fx - u0, o = v0 * W + u0, p = L[o], q2 = L[o + 1], r = L[o + W], s = L[o + W + 1];
        if (p < 0 || q2 < 0 || r < 0 || s < 0) nada[y * N + x] = 1;
        else me += A[y * N + x] = (p * (1 - u) + q2 * u) * (1 - v) + (r * (1 - u) + s * u) * v, nm++;
      }
    }
    if (!nm) return null;
    me /= nm;
    for (let p = 0; p < A.length; p++) nada[p] && (A[p] = me);
    const S = fiBorra(A, N, 0.7 * g.mPerPx / P.m);
    await expYield();
    // claridad de la foto de base (corregida) en cada punto, para saber dónde el generador sacó un árbol o una sombra: ahí el detalle no va
    const cl = (x, z) => {
      const p = (Math.max(0, Math.min(g.height - 1, Math.floor((z - b.zMin) / (b.zMax - b.zMin) * g.height))) * g.width + Math.max(0, Math.min(g.width - 1, Math.floor((x - b.xMin) / (b.xMax - b.xMin) * g.width)))) * 4;
      return 0.25 * FI_LIN[g.data[p]] + 0.65 * FI_LIN[g.data[p + 1]] + 0.1 * FI_LIN[g.data[p + 2]];
    }, D = new Float32Array(FI_N * FI_N), mu = [];
    for (let y = 0; y < FI_N; y++) for (let x = (await resp(y), 0); x < FI_N; x++) {
      const v = D[y * FI_N + x] = Math.log((cl(x0 + (x + M) * P.m, z0 + (y + M) * P.m) + 4e-3) / (S[(y + M) * N + x + M] + 4e-3));
      if ((x & 15) + (y & 15) === 0) mu.push(v);
    }
    mu.sort((p, r) => p - r);
    const md = mu[mu.length >> 1];
    for (let y = 0; y < FI_N; y++) for (let x = (await resp(y), 0); x < FI_N; x++) {
      const p = y * FI_N + x, o = (y + M) * N + x + M;
      if (nada[o]) continue;
      const r = Math.max(0.3, Math.min(3, (A[o] + 4e-3) / (S[o] + 4e-3))), k = 1 - rlSS(0.45, 1, Math.abs(D[p] - md));
      O[p] = Math.round(127.5 * Math.sqrt(1 + (r - 1) * k));
    }
    return O;
  }
  /** Baja la foto fina del tramo abierto. La primera vez puede tardar uno o dos minutos: se ve de a poco y no frena al editor. */
  function fiCarga(w) {
    if (!w || !w.road || !w.ground || !w.ground.data || !w.__te || w.__te.syn || !ed3.fi.on) return Promise.resolve(null);
    if (w.__fiP) return w.__fiP;
    return w.__fiP = (async () => {
      const src = effSource(), inf = src && src.info || {};
      if (!src || inf.synthetic || !ed3Frame().geo || ed3.world !== w) return null;
      for (const o of fiMundos) if (o !== w) fiSuelta(o);
      fiMundos.add(w);
      const ac = w.__fiAc = new AbortController(), sig = ac.signal, F = ed3Frame(), r = w.road;
      let zM = Math.min(19, inf.maxSatZoom || 19), P = null;
      // se prueba en varios puntos del camino si la foto llega a ese acercamiento
      for (; zM > 14; zM--) {
        P = fiPlan(w, zM, currentQuality === "bajo" ? FI_MAX / 2 : FI_MAX);
        if (!P) break;
        zM = P.z;
        let hay = 0;
        const n = 6, V = await Promise.all(Array.from({ length: n }, (_2, i) => {
          const k = Math.min(r.n - 1, Math.round((i + 0.5) / n * r.n)), g = F.to(r.x[k], r.z[k]), t = lonLatToTile(g[0], g[1], zM);
          return guardedFetch((sg) => src.getSatTile(zM, Math.floor(t[0]), Math.floor(t[1]), { signal: sg }), { signal: sig, timeoutMs: 3e4, retries: 1 }).then((q) => !fiVacia(q), () => false);
        }));
        for (const v of V) hay += v;
        if (hay * 2 >= n) break;
        P = null;
      }
      if (!P) return fiDice(w, "La foto de este tramo ya está al máximo detalle disponible (" + w.ground.mPerPx.toFixed(2).replace(".", ",") + " m por punto)."), null;
      const fi = { ...P, ix: new Uint8Array(P.nx * P.nz), a: new Uint8Array(FI_N * FI_N * P.L.length), n: 0, base: w.ground.mPerPx }, T = /* @__PURE__ */ new Map();
      w.__fi = fi;
      let h = 0, malas = 0, t0 = performance.now();
      await runPool(P.L, 3, async (q) => {
        const O = await fiCuadro(w, P, src, q, sig, T);
        h++;
        if (O) {
          fi.a.set(O, fi.n * FI_N * FI_N);
          fi.tx && fi.tx.addLayerUpdate(fi.n);
          fi.ix[q] = ++fi.n;
        } else malas++;
        fiDice(w, "Bajando la foto fina: " + Math.round(h / P.L.length * 100) + " %");
        if (performance.now() - t0 > 12e3) t0 = performance.now(), fiVista();
        // las teselas de los cuadros viejos ya no hacen falta
        if (T.size > 400) for (const k of [...T.keys()].slice(0, T.size - 300)) T.delete(k);
      }, sig);
      if (!fi.n) return w.__fi = null, w.__fiP = null, fiDice(w, "No se pudo bajar la foto fina; queda la de siempre."), null;
      fi.lista = true;
      fiVista();
      fiDice(w, "Foto fina: " + Math.round(P.m * 100) + " cm por punto hasta " + P.R + " m del camino (la de base tiene " + Math.round(fi.base * 100) + " cm)." + (malas ? " Faltaron " + malas + " de " + P.L.length + " cuadros." : ""));
      return fi;
    })().catch((e) => {
      if (!e || e.name !== "AbortError") console.warn("foto fina:", e), fiDice(w, "No se pudo bajar la foto fina; queda la de siempre.");
      w.__fiP = null;
      return null;
    });
  }
  var fiMundos = /* @__PURE__ */ new Set();
  function fiDice(w, t) {
    if (ed3.world !== w) return;
    ed3.fi.msg = t;
    const e = document.querySelector("#ed3fi");
    if (e) e.textContent = t;
  }
  /** Libera la memoria de la foto fina de un tramo que ya no se usa. */
  function fiSuelta(w) {
    if (!w) return;
    w.__fiAc && w.__fiAc.abort();
    w.__fi && w.__fi.tx && (w.__fi.tx.dispose(), w.__fi.tn.dispose());
    w.__fi = w.__fiP = w.__fiAc = null;
    fiMundos.delete(w);
  }
  function fiVista() {
    const U = ed3Mat3D(), f = ed3.world && ed3.world.__fi;
    if (!U || !U.uFi) return;
    if (!f || !f.n || !ed3.fi.on) return void (U.uFi.value.w = 0);
    if (!f.tx) {
      const t = f.tx = new DataArrayTexture(f.a, FI_N, FI_N, f.a.length / (FI_N * FI_N));
      t.format = RedFormat;
      t.minFilter = LinearMipmapLinearFilter, t.magFilter = LinearFilter;
      t.generateMipmaps = true, t.anisotropy = 8;
      const x = f.tn = new DataTexture(f.ix, f.nx, f.nz, RedFormat, UnsignedByteType);
      x.minFilter = x.magFilter = NearestFilter, x.unpackAlignment = 1;
    }
    f.tx.needsUpdate = f.tn.needsUpdate = true;
    U.tFi.value = f.tx, U.tFiX.value = f.tn;
    U.uFi.value.set(ed3.world.bounds.xMin, ed3.world.bounds.zMin, 1 / f.c, 1);
  }
  function fiPrende(v) {
    ed3.fi.on = v;
    try {
      localStorage.setItem("rbrte.fotofina", v ? "si" : "no");
    } catch {
    }
    if (v) fiCarga(ed3.world), fiVista();
    else fiSuelta(ed3.world), fiDice(ed3.world, ""), fiVista();
    ed3Ui();
  }
  /** Foto fina para RBR. Allá el color del suelo va en los vértices, cada varios metros: estos cuadros llevan el resto del detalle
      de la foto, en gris, y se usan lejos del camino como textura de abajo. */
  async function fiExport(files, J) {
    if (!ed3.fi.on || !ed3.fi.rbr) return 0;
    const w = ed3.world, f = await fiCarga(w), g = w.ground, b = w.bounds;
    if (!f || !f.n) return 0;
    const N = 1024, B = 32, U = N - 2 * B, claro = 0.7, V = (p) => {
      let q = 0;
      for (let c = 0; c < 3; c++) q += g.data[p + c] * [0.3, 0.59, 0.11][c];
      return q / 255;
    };
    let k = 1, G = null;
    for (; k < 9; k *= 2) {
      const c = U * f.m * k, nx = Math.ceil((b.xMax - b.xMin) / c), S = /* @__PURE__ */ new Set();
      f.ix.forEach((v, q) => {
        if (!v) return;
        const X = q % f.nx * f.c, Z = Math.floor(q / f.nx) * f.c;
        for (let j = Math.floor(Z / c); j <= Math.floor((Z + f.c - 0.01) / c); j++) for (let i = Math.floor(X / c); i <= Math.floor((X + f.c - 0.01) / c); i++) i < nx && j * c < b.zMax - b.zMin && S.add(j * nx + i);
      });
      G = { c, nx, L: [...S] };
      if (S.size <= 48) break;
    }
    const m = f.m * k, tiles = [], mg = g.mPerPx, sig = Math.max(1.5, 0.5 * Math.max(J.terrain.dx, J.terrain.dy));
    // detalle de la foto de base que tampoco entra en los vértices
    const lee = (x, z) => {
      const X = Math.max(0, Math.min(g.width - 1.001, (x - b.xMin) / mg - 0.5)), Z = Math.max(0, Math.min(g.height - 1.001, (z - b.zMin) / (b.zMax - b.zMin) * g.height - 0.5)), i = X | 0, j = Z | 0, u = X - i, v = Z - j, p = (j * g.width + i) * 4;
      return (V(p) * (1 - u) + V(p + 4) * u) * (1 - v) + (V(p + g.width * 4) * (1 - u) + V(p + g.width * 4 + 4) * u) * v;
    }, fino = (x, z) => {
      const X = (x - b.xMin) / f.c, Z = (z - b.zMin) / f.c, i = Math.floor(X), j = Math.floor(Z), n = i < 0 || j < 0 || i >= f.nx || j >= f.nz ? 0 : f.ix[j * f.nx + i];
      return n ? f.a[(n - 1) * FI_N * FI_N + (FI_B + Math.floor((Z - j) * FI_U)) * FI_N + FI_B + Math.floor((X - i) * FI_U)] / 127.5 : 1;
    };
    // la foto de base borrosa como la ven los vértices, calculada en una grilla de 1 punto cada "sig" metros
    for (const q of G.L) {
      const i = q % G.nx, j = Math.floor(q / G.nx), x0 = b.xMin + i * G.c - B * m, z0 = b.zMin + j * G.c - B * m, e = Math.max(1, Math.floor(mg / m)), n = Math.ceil(N / e) + 2, A = new Float32Array(n * n), px = new Uint8Array(N * N);
      for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) A[y * n + x] = lee(x0 + (x - 0.5) * e * m, z0 + (y - 0.5) * e * m);
      const S = fiBorra(A, n, Math.max(0.6, sig / (e * m)));
      const bi = (F, X, Y) => {
        const a = X | 0, c = Y | 0, u = X - a, v = Y - c, p = c * n + a;
        return (F[p] * (1 - u) + F[p + 1] * u) * (1 - v) + (F[p + n] * (1 - u) + F[p + n + 1] * u) * v;
      };
      for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
        let v = 0;
        for (let c = 0; c < k; c++) for (let a = 0; a < k; a++) v += fino(x0 + (x + (a + 0.5) / k) * m, z0 + (y + (c + 0.5) / k) * m);
        const X = (x + 0.5) / e + 0.5, Y = (y + 0.5) / e + 0.5, r = v / (k * k) * (bi(A, X, Y) + 0.02) / (bi(S, X, Y) + 0.02);
        px[y * N + x] = Math.max(0, Math.min(255, 255 * claro * Math.max(0.35, r > 1.25 ? 1.25 + (r - 1.25) * 0.5 : r)));
      }
      const n0 = "texturas/foto_" + i + "_" + j + ".jpg";
      files.push({ name: n0, data: await expGris(px, N) });
      tiles.push([i, j, n0]);
      await expYield();
    }
    J.fotoFina = { lado: G.c, paso: m, puntos: N, borde: B, x0: b.xMin, z0: b.zMin, claro, desde: 40, hasta: 70, mezcla: 0.5, tiles };
    return tiles.length;
  }
