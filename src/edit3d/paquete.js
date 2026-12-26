  // src/edit3d/paquete.js
  // Paquete de texturas reales (texturas_reales.rbrtex, CC0): se carga una vez y queda en el navegador. Reemplaza a las
  // texturas calculadas en el terreno del editor, en la paleta de pintura y en la exportación.
  var PK = { mats: null, info: "" };
  var PK_ALIAS = { gravelfino: "gravel", grueso: "gravel", wild: "grass" };
  function pkDb() {
    return new Promise((ok, no) => {
      const r = indexedDB.open("rbr-track-editor-paquete", 1);
      r.onupgradeneeded = () => r.result.createObjectStore("p");
      r.onsuccess = () => ok(r.result);
      r.onerror = () => no(r.error);
    });
  }
  function pkLeer(buf) {
    const u = new Uint8Array(buf), td = new TextDecoder();
    if (td.decode(u.subarray(0, 8)) !== "RBRTEX1\n") throw new Error("no es un paquete de texturas (.rbrtex)");
    const n = new DataView(buf).getUint32(8, true), J = JSON.parse(td.decode(u.subarray(12, 12 + n))), mats = /* @__PURE__ */ new Map();
    let o = 12 + n;
    for (const k in J.clases) {
      const c = J.clases[k], b = c.tam.map((t) => {
        const q = new Blob([u.subarray(o, o + t)], { type: "image/jpeg" });
        o += t;
        return q;
      });
      if (o > u.length) throw new Error("el paquete está incompleto");
      mats.set(k, { m: c.metros, b });
    }
    PK.mats = mats;
    PK.info = mats.size + " texturas · " + J.licencia;
    texJob.limpiar();
  }
  var pkListo = (async () => {
    try {
      const db = await pkDb(), b = await new Promise((ok, no) => {
        const r = db.transaction("p").objectStore("p").get("base");
        r.onsuccess = () => ok(r.result);
        r.onerror = () => no(r.error);
      });
      db.close();
      if (b) pkLeer(b);
    } catch (e) {
      console.warn("paquete de texturas:", e);
    }
  })();
  async function pkGuardar(f) {
    const b = f ? await f.arrayBuffer() : null;
    if (b) pkLeer(b);
    else PK.mats = null, texJob.limpiar();
    const db = await pkDb();
    await new Promise((ok, no) => {
      const t = db.transaction("p", "readwrite"), s = t.objectStore("p");
      b ? s.put(b, "base") : s.delete("base");
      t.oncomplete = ok;
      t.onerror = t.onabort = () => no(t.error);
    });
    db.close();
  }
  function pkMedia(d) {
    const m = [0, 0, 0];
    let n = 0;
    for (let p = 0; p < d.length; p += 28, n++) for (let c = 0; c < 3; c++) m[c] += Math.pow(d[p + c] / 255, 2.2);
    return m.map((x) => x / n);
  }
  async function pkPx(blob, S) {
    const im = await createImageBitmap(blob), cv = document.createElement("canvas");
    cv.width = cv.height = S;
    const cx = cv.getContext("2d", { willReadFrequently: true });
    cx.imageSmoothingQuality = "high";
    cx.drawImage(im, 0, 0, S, S);
    im.close();
    return cx.getImageData(0, 0, S, S).data;
  }
  /** Misma forma que makeGroundTexture, o null si el paquete no la tiene. */
  async function pkTex(kind, S) {
    const M = PK.mats && PK.mats.get(kind);
    if (!M) return null;
    const [c, n, a] = await Promise.all(M.b.map((b) => pkPx(b, S))), orh = new Uint8Array(S * S * 4), nm = new Uint8Array(S * S * 4), al = new Uint8Array(c.buffer);
    for (let p = 0; p < S * S * 4; p += 4) {
      orh[p] = a[p], orh[p + 1] = a[p + 1], orh[p + 2] = n[p + 2], orh[p + 3] = 255;
      const x = n[p] / 127.5 - 1, y = n[p + 1] / 127.5 - 1;
      nm[p] = n[p], nm[p + 1] = 255 - n[p + 1], nm[p + 2] = 127.5 * (1 + Math.sqrt(Math.max(0, 1 - x * x - y * y))), nm[p + 3] = 255;
    }
    const img = (d) => ({ width: S, height: S, data: d });
    return { albedo: img(al), normal: img(nm), orh: img(orh), mean: pkMedia(al), metersPerTile: M.m, real: true };
  }
  // ---- máscara de mezcla: 0..255 repartida pareja, así "peso 0,3" cubre el 30 % y respeta las piedras
  var PK_LIQ = { mud: "gravelfino", sand: "gravelfino" };
  async function pkMasc(kind, S) {
    // barro y arena llenan los huecos: su máscara es el relieve del ripio invertido
    const liq = PK_LIQ[kind], C = await expCapa(liq || kind, 4, S), H = C.H, N = 1024, h = new Uint32Array(N), out = new Uint8Array(S * S);
    for (let p = 0; p < H.length; p++) h[Math.min(N - 1, H[p] * (N - 1) | 0)]++;
    let s = 0;
    const cdf = new Float32Array(N);
    for (let i = 0; i < N; i++) cdf[i] = (s + h[i] / 2) / H.length, s += h[i];
    for (let p = 0; p < H.length; p++) {
      const v = cdf[Math.min(N - 1, H[p] * (N - 1) | 0)];
      out[p] = 255 * (liq ? 1 - v : v);
    }
    return out;
  }
