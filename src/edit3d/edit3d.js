// src/edit3d/edit3d.js
  // Editor 3D: biblioteca propia de texturas y objetos, insertar / mover, brochas (piedras y vegetación) y repetir a lo
  // largo del camino. Trabaja sobre el mundo ya generado; la escena se guarda en este navegador (IndexedDB) y
  // exportWorldRBR la agrega al .zip con ed3Export().
  var ED3_SUELOS = [["GRAVEL", "Grava"], ["DIRT", "Tierra"], ["GRASS", "Pasto"], ["FOREST", "Bosque"], ["ASPHALT", "Asfalto"], ["MUD", "Barro"], ["SAND", "Arena"], ["ROCK", "Roca"]];
  var ED3_COLS = [["ninguna", "Ninguna (se atraviesa)"], ["arbol", "Árbol (tronco)"], ["arbusto", "Arbusto (frena suave)"], ["poste", "Poste"], ["roca", "Roca"], ["barrera", "Barrera / caja"], ["edificio", "Edificio (malla exacta)"]];
  var ED3_VEG = { _arbol: { nombre: "Árbol simple", alto: 10, kind: 0 }, _arbusto: { nombre: "Arbusto simple", alto: 2, kind: 3 } };
  var ED3_RMAX = 60, ED3_MAXR = 10000, ED3_MAXO = 20000, ED3_MAXL = 40000;
  var ed3 = { world: null, on: false, items: [], undo: [], redo: [], lib: new Map(), tex: new Map(), pista: null, piedras: null, zonas: {}, bor: [], zl: [], sel: null, tool: "sel", ref: null, nid: 1, meshes: new Map(), key: null, loaded: null };
  // ---- almacenamiento
  function ed3Db() {
    if (ed3.dbp) return ed3.dbp;
    return ed3.dbp = new Promise((ok) => {
      try {
        const r = indexedDB.open("rbr-track-editor", 1);
        r.onupgradeneeded = () => ["lib", "tex", "scene"].forEach((n) => r.result.createObjectStore(n, { keyPath: "id" }));
        r.onsuccess = () => ok(r.result);
        r.onerror = r.onblocked = () => ok(null);
      } catch {
        ok(null);
      }
    });
  }
  async function ed3Tx(store, mode, fn) {
    const db = await ed3Db();
    if (!db) {
      if (mode === "readwrite") ed3Msg("⚠ Este navegador no permite guardar: los cambios se pierden al cerrar.");
      return null;
    }
    return new Promise((ok) => {
      const tx = db.transaction(store, mode);
      let rq;
      try {
        rq = fn(tx.objectStore(store));
      } catch (e) {
        console.error(e);
        ed3Msg("⚠ No se pudo guardar: " + e.message);
        return ok(null);
      }
      tx.oncomplete = () => ok(rq && rq.result);
      tx.onerror = tx.onabort = () => {
        ed3Msg("⚠ No se pudo guardar (" + (tx.error && tx.error.message || "sin espacio") + ").");
        ok(null);
      };
    });
  }
  var ed3Put = (st, o) => ed3Tx(st, "readwrite", (s) => s.put(o));
  var ed3Del = (st, id) => ed3Tx(st, "readwrite", (s) => s.delete(id));
  var ed3All = (st) => ed3Tx(st, "readonly", (s) => s.getAll()).then((a) => a || []);
  var ed3Id = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  // ---- marco geográfico: la escena se guarda en lon/lat para que sobreviva a cambios en la traza
  function ed3Frame() {
    const f = ed3.world.__te && ed3.world.__te.frame;
    if (!f || !isFinite(f.lon0) || !isFinite(f.lat0)) return { to: (x, z) => [x, z], from: (a, b) => [a, b], geo: false };
    const kx = f.kx || 6378137 * Math.cos(f.lat0 * Math.PI / 180) * Math.PI / 180, kz = f.kz || 6378137 * Math.PI / 180;
    return { to: (x, z) => [f.lon0 + x / kx, f.lat0 - z / kz], from: (a, b) => [(a - f.lon0) * kx, -(b - f.lat0) * kz], geo: true };
  }
  function ed3Key(w) {
    const p = w.__te && w.__te.path;
    return p ? "t-" + fnv1a(JSON.stringify(p, (k, v) => typeof v === "number" ? +v.toFixed(6) : v)) : "test";
  }
  function ed3Save() {
    clearTimeout(ed3.st);
    ed3.dirty = true;
    ed3.st = setTimeout(ed3SaveNow, 500);
  }
  async function ed3SaveNow() {
    if (!ed3.dirty || !ed3.world) return;
    clearTimeout(ed3.st);
    ed3.dirty = false;
    const F = ed3Frame();
    await ed3Put("scene", { id: ed3.key, geo: F.geo, at: Date.now(), p0: ed3.world.__te && ed3.world.__te.path ? [ed3.world.__te.path[0].lon, ed3.world.__te.path[0].lat] : null, pista: ed3.pista, piedras: ed3.piedras, zonas: ed3.zonas, rf: rfGuarda(F), au: ed3.au, cie: ed3.cie || null, rio: ed3.rio.map((R) => ({ ...R, p: R.p.map((q) => [...F.to(q[0], q[1]), q[2] ?? 1]) })), pr: ed3Trz((x, z) => F.to(x, z), ed3.pr).tz, ...ed3Trz((x, z) => F.to(x, z), ed3.tz, ed3.pt), bor: ed3.bor.map((c) => {
      const [x, z] = F.to(c.x, c.z);
      return { ...c, x, z };
    }), items: ed3.items.map((t) => {
      const [a, b] = F.to(t.x, t.z);
      return { ...t, x: a, z: b };
    }) });
  }
  var ed3Trz = (fn, tz, pt) => {
    const q = (L) => (L || []).map((T) => ({ ...T, p: T.p.map((p) => fn(p[0], p[1])) }));
    return { tz: q(tz), pt: q(pt) };
  };
  // ---- objetos incluidos con el programa: se agregan a la biblioteca una sola vez (si los borrás, no vuelven)
  var ED3_PRE = __ED3_PRE__, ED3_PTX = __ED3_PTX__;
  var ED3_CATS = [["arboles", "Árboles", 1.2, 14], ["arbustos", "Arbustos", 4, 10], ["pastos", "Pastos y hojas", 25, 6], ["lejos", "Vegetación lejana (liviana)", 1.2, 35], ["rocas", "Rocas", 2, 8], ["paredones", "Paredones de roca", 0.2, 20], ["largada", "Largada y controles", 0.5, 6], ["borde", "Borde del camino", 2, 6], ["campo", "Campo", 1, 8], ["publico", "Público", 4, 10], ["casas", "Construcciones", 0.2, 20], ["tuyos", "Tuyos", 2, 12]];
  var ED3_MIX = [["Pastizal", 28, 7, ["v_pasto_seco", "v_pasto_espigas", "v_paja"]], ["Pradera", 26, 7, ["v_pasto_verde", "v_pasto_espigas", "v_arbusto"]], ["Monte", 9, 14, ["v_algarrobo", "v_espinillo", "v_jarilla", "v_ramas", "v_pasto_seco"]], ["Bosque", 6, 18, ["v_frondoso", "v_roble", "v_arbusto", "v_matorral", "v_pasto_verde", "v_hojas"]], ["Eucaliptal", 5, 16, ["v_eucalipto", "v_pasto_seco"]], ["Pedregal", 6, 9, ["v_roca", "v_laja", "v_grupo_rocas", "v_paja", "v_piedritas"]], ["Sierra", 24, 7, ["v_serrano", "v_serrano_mata", "v_serrano_verde", "v_pasto_seco"]], ["Lejos: monte", 3, 40, ["l_algarrobo", "l_espinillo", "l_jarilla", "l_matorral", "l_arbustal", "l_pasto_mixto"]], ["Lejos: bosque", 3, 40, ["l_frondoso", "l_roble", "l_abeto", "l_arbusto", "l_pasto_verde"]], ["Lejos: pastizal", 5, 45, ["l_pasto_seco", "l_pasto_serrano", "l_pasto_mixto", "l_arbustal"]]];
  var ED3_PESO = { arboles: 1, arbustos: 2, pastos: 7, lejos: 1, rocas: 1.2, casas: 0.2, tuyos: 1 };
  var ed3Cat = (o) => o.cat || (o.id === "pre_pino" ? "arboles" : /^pre_casa/.test(o.id) ? "casas" : "tuyos");
  /** Objeto incluido en formato propio (geometría + texturas WebP), sin pasar por el importador. */
  function ed3PreDir(p, h) {
    const bin = (b) => Uint8Array.from(atob(b), (c) => c.charCodeAt(0)), B = bin(p.geo).buffer, partes = [];
    let k = 0;
    p.partes.forEach(([nv, ni], m) => {
      const F = new Float32Array(B, k, nv * 9), I = new Uint16Array(B, k + nv * 36, ni), P = { mat: m, pos: new Float32Array(nv * 3), nor: new Float32Array(nv * 3), uv: new Float32Array(nv * 2), som: new Float32Array(nv), idx: new Uint32Array(I) };
      for (let i = 0; i < nv; i++) {
        P.pos.set(F.subarray(i * 9, i * 9 + 3), i * 3);
        P.nor.set(F.subarray(i * 9 + 3, i * 9 + 6), i * 3);
        P.uv.set(F.subarray(i * 9 + 6, i * 9 + 8), i * 2);
        P.som[i] = F[i * 9 + 8];
      }
      partes.push(P);
      k += nv * 36 + (ni + ni % 2) * 2;
    });
    const o = { id: p.id, ver: p.ver, nombre: h ? h.nombre : p.nombre, cat: p.cat, suelo: p.suelo, sep: p.sep, dens: p.dens, pincel: p.pincel, peso: p.peso, linea: p.linea, mira: p.mira, centrar: p.centrar, somb: p.somb, patas: p.patas, caja: p.caja, serie: p.serie, col: h ? h.col : p.col, radio: h ? h.radio : p.radio, esc: h ? h.esc : 1, cap: h ? h.cap : 0, dim: p.dim, thumb: p.thumb, partes, mats: p.mats.map((m) => ({ color: [1, 1, 1], op: 1, tex: new Blob([bin(ED3_PTX[m.t])], { type: "image/webp" }), alfa: !!m.alfa, hoja: !!m.alfa && !p.somb, tk: p.cat === "lejos" ? m.t : void 0 })) };
    o.tris = partes.reduce((s, q) => s + q.idx.length / 3, 0);
    return o;
  }
  function ed3Pre() {
    return ed3.pre = ed3.pre || (async () => {
      let no = [];
      try {
        no = JSON.parse(localStorage.getItem("rbrte.preNo") || "[]");
      } catch {
      }
      for (const p of ED3_PRE) {
        const h = ed3.lib.get(p.id);
        if (no.includes(p.id) || h && h.ver === p.ver) continue;
        try {
          if (p.geo) {
            const o = ed3PreDir(p, h);
            h && ed3Free(h);
            ed3.lib.set(o.id, o);
            await ed3Put("lib", ed3Clean(o));
            continue;
          }
          const f = new File([Uint8Array.from(atob(p.b64), (c) => c.charCodeAt(0))], p.nombre + ".glb");
          await ed3AddObj([f], { id: p.id, ver: p.ver, col: h ? h.col : p.col, radio: h ? h.radio : p.radio, esc: h ? h.esc : 1 });
        } catch (e) {
          console.error("objeto incluido", p.id, e);
        }
      }
    })();
  }
  /** Carga biblioteca + escena guardada para este mundo (idempotente por mundo). */
  function ed3Load(world) {
    if (ed3.world === world && ed3.loaded) return ed3.loaded;
    if (ed3.dirty) ed3SaveNow();
    ed3.world = world;
    ed3.items = [];
    ed3.undo = [];
    ed3.redo = [];
    ed3.sel = null;
    ed3.piedras = null;
    // tipo de pista elegido al generar (vale mientras el tramo no tenga uno propio)
    try {
      const p = localStorage.getItem("rbrte.pista");
      ed3.pista = CM[p] ? p : null;
    } catch {
      ed3.pista = null;
    }
    ed3.zonas = {};
    ed3.cie = null;
    ed3.rio = [];
    ed3.riNu = ed3.riS = ed3.riN = null;
    ed3.bor = [];
    ed3.tz = [];
    ed3.pr = [];
    ed3.prA = null;
    ed3.pt = [];
    ed3.au = { ...AU_DEF };
    ed3.tr = null;
    ed3.rd = null;
    ed3.key = ed3Key(world);
    ed3.zl = ed3Zonas(world);
    return ed3.loaded = (async () => {
      const [L, T, S] = await Promise.all([ed3All("lib"), ed3All("tex"), ed3All("scene")]);
      for (const o of L) ed3.lib.has(o.id) || ed3.lib.set(o.id, o);
      for (const o of T) ed3.tex.has(o.id) || ed3.tex.set(o.id, o);
      await ed3Pre();
      const F = ed3Frame(), b = world.bounds;
      let sc = S.find((s) => s.id === ed3.key);
      if (!sc && F.geo) {
        // la traza cambió: se busca la última escena guardada en este mismo lugar
        const pts = (s) => s.items.concat(s.bor || [], ...[...s.tz || [], ...s.pt || [], ...s.rio || [], ...s.pr || []].map((T) => T.p.map((p) => ({ x: p[0], z: p[1] })))), near = S.filter((s) => s.geo && (pts(s).length ? true : s.p0 && ((q) => q[0] > b.xMin && q[0] < b.xMax && q[1] > b.zMin && q[1] < b.zMax)(F.from(s.p0[0], s.p0[1]))) && pts(s).filter((t) => {
          const [x, z] = F.from(t.x, t.z);
          return x > b.xMin && x < b.xMax && z > b.zMin && z < b.zMax;
        }).length >= pts(s).length * 0.6).sort((p, q) => q.at - p.at);
        sc = near[0];
        if (sc) ed3.aviso = "Se recuperaron los objetos de una versión anterior de este tramo.";
      }
      if (!sc || sc.geo !== F.geo) {
        // tramo nuevo: texturas y árboles según la foto desde el arranque
        const zo = world.__te && world.__te.zonas, foto = !!world.__esc && F.geo;
        ed3.au = { ...AU_DEF, tex: foto && !!(world.ground && world.ground.data), arb: foto && !(zo && zo.modoVegetacion === "manual") };
        if (foto) auTodo(), auArboles();
        return;
      }
      ed3.au = { ...AU_DEF, ...sc.au };
      ed3.pista = ed3.tex.has(sc.pista) || CM[sc.pista] ? sc.pista : null;
      ed3.piedras = ed3.tex.has(sc.piedras) ? sc.piedras : null;
      ed3.zonas = sc.zonas || {};
      ed3.cie = sc.cie || null;
      ed3.rio = (sc.rio || []).map((R) => ({ ...R, p: R.p.map((q) => [...F.from(q[0], q[1]), q[2] ?? 1]) }));
      ed3.bor = (sc.bor || []).map((c) => {
        const [x, z] = F.from(c.x, c.z);
        return { ...c, x, z };
      });
      Object.assign(ed3, ed3Trz((x, z) => F.from(x, z), sc.tz, sc.pt));
      ed3.pr = ed3Trz((x, z) => F.from(x, z), sc.pr).tz;
      rfCarga(F, sc.rf);
      ed3.pt = ed3.pt.flatMap(rlBaches);
      world.__esc ? auTodo() : rlTodo();
      ed3.items = sc.items.map((t) => {
        const [x, z] = F.from(t.x, t.z);
        return { ...t, x, z, i: ed3.nid++ };
      }).filter((t) => t.x > b.xMin && t.x < b.xMax && t.z > b.zMin && t.z < b.zMax && (t.k !== "o" || ed3.lib.has(t.ref)));
    })();
  }
  // ---- geometría auxiliar
  var ed3H = (x, z) => (ed3.world.groundHeight || ed3.world.height)(x, z);
  function ed3Road(x, z) {
    // distancia al eje del camino (99 si está a más de 24 m)
    const r = ed3.world.road;
    if (!r) return 99;
    if (!ed3.rd) {
      ed3.rd = new Map();
      const st = Math.max(1, Math.round(1 / r.ds));
      for (let k = 0; k < r.n; k += st) {
        const q = Math.floor(r.x[k] / 24) + ":" + Math.floor(r.z[k] / 24);
        ed3.rd.has(q) ? ed3.rd.get(q).push(k) : ed3.rd.set(q, [k]);
      }
    }
    let d = 576;
    const a = Math.floor(x / 24), c = Math.floor(z / 24);
    for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) for (const k of ed3.rd.get(a + i + ":" + (c + j)) || []) d = Math.min(d, (r.x[k] - x) ** 2 + (r.z[k] - z) ** 2);
    return d < 576 ? Math.sqrt(d) : 99;
  }
  function ed3Zonas(w) {
    const te = w.__te, l = te && te.zonas && te.zonas.lista;
    if (!Array.isArray(l)) return [];
    const F = ed3Frame(), out = [];
    if (!F.geo) return [];
    l.forEach((z, i) => {
      if (!z || z.tipo !== "terreno" || !Array.isArray(z.poly) || z.poly.length < 3) return;
      out.push({ id: String(z.id != null ? z.id : i), nombre: z.nombre || "Zona " + (i + 1), poly: z.poly.map((p) => F.from(+p.lon, +p.lat)) });
    });
    return out;
  }
  function ed3W(P, x, z) {
    // peso 0..1 del polígono con borde suave de 4 m
    let ins = false, d2 = 1 / 0;
    for (let i = 0, j = P.length - 1; i < P.length; j = i++) {
      const a = P[i], b = P[j];
      if (a[1] > z !== b[1] > z && x < (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) + a[0]) ins = !ins;
      const ux = b[0] - a[0], uz = b[1] - a[1], t = Math.max(0, Math.min(1, ((x - a[0]) * ux + (z - a[1]) * uz) / (ux * ux + uz * uz || 1)));
      d2 = Math.min(d2, (a[0] + ux * t - x) ** 2 + (a[1] + uz * t - z) ** 2);
    }
    const s = Math.max(0, Math.min(1, ((ins ? 1 : -1) * Math.sqrt(d2) + 2) / 4));
    return s * s * (3 - 2 * s);
  }
  // ---- texturas de la biblioteca
  var ed3Pow = (n, cap) => Math.max(16, Math.min(cap, 2 ** Math.round(Math.log2(Math.max(16, n)))));
  function ed3Canvas(img, cap) {
    const w = img.naturalWidth || img.videoWidth || img.width, h = img.naturalHeight || img.height, cv = document.createElement("canvas");
    cv.width = ed3Pow(w, cap);
    cv.height = ed3Pow(h, cap);
    const c = cv.getContext("2d", { willReadFrequently: true });
    c.imageSmoothingQuality = "high";
    c.drawImage(img, 0, 0, cv.width, cv.height);
    return cv;
  }
  var ed3Blob = (cv, t, q) => new Promise((r) => cv.toBlob(r, t, q));
  function ed3HasAlpha(cv) {
    const d = cv.getContext("2d").getImageData(0, 0, cv.width, cv.height).data;
    let n = 0;
    for (let i = 3; i < d.length; i += 4) if (d[i] < 200) n++;
    return n > d.length / 4 * 2e-3;
  }
  async function ed3AddTex(file) {
    const bmp = await createImageBitmap(file).catch(() => null);
    if (!bmp) throw new Error("No se pudo leer " + file.name + ". Usá JPG o PNG.");
    const cv = ed3Canvas(bmp, 2048), o = { id: ed3Id(), nombre: file.name.replace(/\.[^.]+$/, ""), metros: 4, suelo: "GRAVEL", w: cv.width, h: cv.height, blob: await ed3Blob(cv, "image/png"), thumb: ed3Canvas(cv, 128).toDataURL("image/jpeg", 0.8), orig: bmp.width + "×" + bmp.height };
    ed3.tex.set(o.id, o);
    await ed3Put("tex", ed3Clean(o));
    return o;
  }
  var ed3Clean = (o) => {
    const c = { ...o };
    for (const k in c) if (k[0] === "_") delete c[k];
    return c;
  };
  function ed3Map(o) {
    if (o._map) return o._map;
    const t = o._map = new Texture();
    t.wrapS = t.wrapT = RepeatWrapping;
    t.colorSpace = SRGBColorSpace;
    t.anisotropy = 8;
    const im = new Image();
    o._p = new Promise((ok) => {
      im.onerror = ok;
      im.onload = () => {
        t.image = im;
        t.needsUpdate = true;
        URL.revokeObjectURL(im.src);
        ok();
      };
    });
    im.src = URL.createObjectURL(o.blob);
    return t;
  }
  // ---- importar un modelo 3D (glb, gltf, obj, fbx, stl, dae, 3mf, ply, 3ds) a un formato propio y simple
  async function ed3AddObj(files, fijo) {
    const r0 = await parseCarFiles(files), root = r0;
    root.updateMatrixWorld(true);
    const parts = /* @__PURE__ */ new Map(), v = new Vector3(), nm = new Matrix3(), box = new Box3();
    const ms = [];
    root.traverse((m) => m.isMesh && m.geometry && m.geometry.attributes.position && ms.push(m));
    const mats = [];
    for (const m of ms) {
      const mt = Array.isArray(m.material) ? m.material[0] : m.material;
      let P = parts.get(mt);
      if (!P) {
        const c = mt.color ? mt.color.clone() : new Color(16777215);
        c.convertLinearToSRGB();
        const M = { color: [c.r, c.g, c.b], op: mt.transparent ? mt.opacity : 1, tex: null, alfa: false };
        const im = mt.map && mt.map.image;
        if (im && (im.width || im.naturalWidth)) {
          let cv;
          if (im.data && !(im instanceof HTMLImageElement)) {
            const q = document.createElement("canvas");
            q.width = im.width;
            q.height = im.height;
            q.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(im.data), im.width, im.height), 0, 0);
            cv = ed3Canvas(q, 1024);
          } else cv = ed3Canvas(im, 1024);
          M.alfa = (mt.transparent || mt.alphaTest > 0 || !/^gl/.test(root.userData.meshcarFormat || "")) && ed3HasAlpha(cv);
          M.tex = await ed3Blob(cv, M.alfa ? "image/png" : "image/jpeg", 0.92);
        }
        parts.set(mt, P = { pos: [], nor: [], uv: [], idx: [], mat: mats.length, flip: !!(mt.map && mt.map.flipY === false), map: mt.map });
        mats.push(M);
      }
      let g = m.geometry;
      if (!g.attributes.normal) g.computeVertexNormals();
      const p = g.attributes.position, n = g.attributes.normal, u = g.attributes.uv, b0 = P.pos.length / 3;
      nm.getNormalMatrix(m.matrixWorld);
      if (P.map && P.map.matrixAutoUpdate) P.map.updateMatrix();
      const uv = new Vector2();
      for (let i = 0; i < p.count; i++) {
        v.fromBufferAttribute(p, i).applyMatrix4(m.matrixWorld);
        box.expandByPoint(v);
        P.pos.push(v.x, v.y, v.z);
        v.fromBufferAttribute(n, i).applyMatrix3(nm).normalize();
        P.nor.push(v.x, v.y, v.z);
        if (u) {
          uv.fromBufferAttribute(u, i);
          P.map && uv.applyMatrix3(P.map.matrix);
          P.uv.push(uv.x, P.flip ? 1 - uv.y : uv.y);
        } else P.uv.push(0, 0);
      }
      const neg = m.matrixWorld.determinant() < 0, ix = g.index, nt = (ix ? ix.count : p.count) / 3 | 0;
      for (let t = 0; t < nt; t++) {
        const a = ix ? ix.getX(t * 3) : t * 3, b = ix ? ix.getX(t * 3 + 1) : t * 3 + 1, c = ix ? ix.getX(t * 3 + 2) : t * 3 + 2;
        P.idx.push(b0 + a, b0 + (neg ? c : b), b0 + (neg ? b : c));
      }
    }
    if (!parts.size) throw new Error("El archivo no tiene mallas.");
    const o = { id: ed3Id(), nombre: files[0].name.replace(/\.[^.]+$/, ""), mats, partes: [...parts.values()].map((P) => ({ mat: P.mat, pos: new Float32Array(P.pos), nor: new Float32Array(P.nor), uv: new Float32Array(P.uv), idx: new Uint32Array(P.idx) })), col: "ninguna", radio: 0.25, cap: 0, esc: 1 };
    o.tris = o.partes.reduce((s, p) => s + p.idx.length / 3, 0);
    if (o.tris > 8e3) o.cap = 8e3;
    ed3Center(o);
    fijo && Object.assign(o, fijo);
    fijo && ed3Free(o);
    o.avisos = r0.userData && r0.userData.meshcarWarnings || [];
    o.thumb = await ed3Thumb(o);
    ed3.lib.set(o.id, o);
    await ed3Put("lib", ed3Clean(o));
    return o;
  }
  /** Apoya el modelo en y=0 y lo centra en x,z. Deja las dimensiones (sin escala) en o.dim. */
  function ed3Center(o) {
    const a = [1 / 0, 1 / 0, 1 / 0], b = [-1 / 0, -1 / 0, -1 / 0];
    for (const p of o.partes) for (let i = 0; i < p.pos.length; i++) {
      const k = i % 3;
      p.pos[i] < a[k] && (a[k] = p.pos[i]);
      p.pos[i] > b[k] && (b[k] = p.pos[i]);
    }
    const c = [(a[0] + b[0]) / 2, a[1], (a[2] + b[2]) / 2];
    for (const p of o.partes) for (let i = 0; i < p.pos.length; i++) p.pos[i] -= c[i % 3];
    o.dim = [b[0] - a[0], b[1] - a[1], b[2] - a[2]].map((q) => Math.max(q, 1e-3));
  }
  async function ed3Tumbar(o) {
    // gira el modelo 90° sobre X (modelos con Z hacia arriba)
    for (const p of o.partes) for (const q of [p.pos, p.nor]) for (let i = 0; i < q.length; i += 3) {
      const y = q[i + 1], z = q[i + 2];
      q[i + 1] = z;
      q[i + 2] = -y;
    }
    ed3Center(o);
    ed3Free(o);
    o.thumb = await ed3Thumb(o);
  }
  function ed3Free(o) {
    if (o._g) o._g.forEach((g) => {
      g.geo.dispose();
      g.mat.dispose();
    });
    o._g = null;
    for (const [k, m] of ed3.meshes) if (k.startsWith("o:" + o.id)) {
      m.removeFromParent();
      m.dispose();
      ed3.meshes.delete(k);
    }
  }
  var ed3MT = /* @__PURE__ */ new WeakMap(), ed3TK = {};
  function ed3Geos(o) {
    if (o._g) return o._g;
    return o._g = o.partes.map((p) => {
      const g = new BufferGeometry(), M = o.mats[p.mat];
      g.setAttribute("position", new BufferAttribute(p.pos, 3));
      g.setAttribute("normal", new BufferAttribute(p.nor, 3));
      g.setAttribute("uv", new BufferAttribute(p.uv, 2));
      g.setIndex(new BufferAttribute(p.idx, 1));
      const m = new MeshStandardMaterial({ roughness: M.hoja ? 1 : 0.9, metalness: 0, side: DoubleSide });
      if (p.som) {
        const c = new Float32Array(p.som.length * 3);
        for (let i = 0; i < c.length; i++) c[i] = Math.pow(p.som[i / 3 | 0], 2.2);
        g.setAttribute("color", new BufferAttribute(c, 3));
        m.vertexColors = true;
      }
      if (M.hoja) {
        // hojas: las dos caras reciben la misma luz
        m.onBeforeCompile = (s) => {
          s.fragmentShader = s.fragmentShader.replace("#include <normal_fragment_begin>", ShaderChunk.normal_fragment_begin.replace("gl_FrontFacing ? 1.0 : - 1.0", "1.0"));
        };
        m.customProgramCacheKey = () => "ed3hoja";
        m.userData.hoja = true;
        m.color.multiplyScalar(0.72);
      }
      m.color.setRGB(M.color[0], M.color[1], M.color[2], SRGBColorSpace);
      if (M.tex) {
        // la vegetación lejana comparte una sola textura
        ed3MT.has(M) || ed3MT.set(M, M.tk ? ed3TK[M.tk] = ed3TK[M.tk] || { blob: M.tex } : { blob: M.tex });
        m.map = ed3Map(ed3MT.get(M));
      }
      if (M.alfa) m.alphaTest = M.hoja ? 0.33 : 0.4;
      else if (M.op < 1) m.transparent = true, m.opacity = M.op;
      return { geo: g, mat: m };
    });
  }
  async function ed3Thumb(o) {
    let r;
    try {
      ed3Geos(o);
      await Promise.all(o.mats.map((M) => ed3MT.has(M) && ed3MT.get(M)._p));
      r = new WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
      r.setSize(128, 128, false);
      r.outputColorSpace = SRGBColorSpace;
      const s = new Scene(), c = new PerspectiveCamera(35, 1, 0.01, 1e5), k = Math.hypot(...o.dim);
      s.add(new HemisphereLight(16777215, 7829367, 2.5));
      for (const g of ed3Geos(o)) {
        const m = g.mat.clone();
        if (m.map) m.map = m.map.clone(), m.map.needsUpdate = true;
        s.add(new Mesh(g.geo, m));
      }
      c.position.set(k, k * 0.75, k * 1.15);
      c.lookAt(0, o.dim[1] / 2, 0);
      r.render(s, c);
      return r.domElement.toDataURL("image/png");
    } catch {
      return "";
    } finally {
      r && (r.dispose(), r.forceContextLoss && r.forceContextLoss());
    }
  }
  // ---- dibujo de los ítems (InstancedMesh por pieza)
  function ed3VegGeo(id) {
    ed3.vg = ed3.vg || {};
    if (ed3.vg[id]) return ed3.vg[id];
    const A = [];
    if (id === "_arbusto") {
      const g = new ConeGeometry(1, 1.7, 7);
      g.translate(0, 1.15, 0);
      A.push([g, 2705944]);
    } else {
      const t = new CylinderGeometry(0.18, 0.18, 3.5, 5), c = new ConeGeometry(2.2, 7, 7);
      t.translate(0, 1.75, 0);
      c.translate(0, 6.5, 0);
      A.push([t, 5060894], [c, 2705944]);
    }
    return ed3.vg[id] = A.map(([geo, c]) => ({ geo, mat: new MeshStandardMaterial({ color: c, roughness: 1 }) }));
  }
  function ed3RockMat() {
    const t = ed3.piedras && ed3.tex.get(ed3.piedras), id = t ? t.id + ":" + t.metros : "";
    if (ed3.rm && ed3.rmId === id) return ed3.rm;
    ed3.rmId = id;
    const m = new MeshStandardMaterial({ color: t ? 16777215 : 9077632, roughness: 1, flatShading: true });
    if (t) {
      const mp = ed3Map(t);
      m.onBeforeCompile = (s) => {
        s.uniforms.tRk = { value: mp };
        s.uniforms.uRk = { value: 1 / t.metros };
        s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vRkP; varying vec3 vRkN;").replace("#include <project_vertex>", "{ mat4 im = mat4(1.0);\n#ifdef USE_INSTANCING\n im = instanceMatrix;\n#endif\n vRkP = (modelMatrix * im * vec4(transformed, 1.0)).xyz; vRkN = mat3(modelMatrix) * mat3(im) * objectNormal; }\n#include <project_vertex>");
        s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nuniform sampler2D tRk; uniform float uRk; varying vec3 vRkP; varying vec3 vRkN;").replace("#include <map_fragment>", "{ vec3 w = pow(abs(normalize(vRkN)), vec3(4.0)); w /= w.x + w.y + w.z; diffuseColor.rgb = texture2D(tRk, vRkP.zy * uRk).rgb * w.x + texture2D(tRk, vRkP.xz * uRk).rgb * w.y + texture2D(tRk, vRkP.xy * uRk).rgb * w.z; }").replace("#include <color_fragment>", "");
      };
      m.customProgramCacheKey = () => "ed3rock";
    }
    ed3.rm = m;
    return m;
  }
  var ed3M = null, ed3N = null, ed3Q = null, ED3_UP = new Vector3(0, 1, 0), ED3_EJE = new Vector3(0, 0, 1);
  function ed3Mat(t, out) {
    const o = ed3M = ed3M || new Object3D();
    if (t.k === "r") {
      o.scale.set(t.s, t.s * t.sq, t.s);
      o.position.set(t.x, ed3H(t.x, t.z) + t.s * t.sq * (1 - 2 * t.sk), t.z);
    } else {
      const s = t.s * (t.k === "o" ? ed3.lib.get(t.ref).esc : 1);
      o.scale.set(s, s, s);
      o.position.set(t.x, ed3H(t.x, t.z) + (t.dy || 0), t.z);
    }
    o.rotation.set(0, t.ry, 0);
    // tramos de cinta, vallas y alambrado: inclinados con la pendiente
    if (t.pe) o.quaternion.multiply((ed3Q = ed3Q || new Quaternion()).setFromAxisAngle(ED3_EJE, t.pe));
    if (t.k === "o" && ed3.lib.get(t.ref).suelo) {
      // pastos, arbustos y rocas acompañan la pendiente
      const e = 0.8, n = ed3N = ed3N || new Vector3(), q = ed3Q = ed3Q || new Quaternion();
      n.set(ed3H(t.x - e, t.z) - ed3H(t.x + e, t.z), 2 * e, ed3H(t.x, t.z - e) - ed3H(t.x, t.z + e)).normalize();
      if (n.y < 0.77) n.y = 0, n.setLength(0.638), n.y = 0.77;
      o.quaternion.premultiply(q.setFromUnitVectors(ED3_UP, n));
    }
    o.updateMatrix();
    out && out.copy(o.matrix);
    return o.matrix;
  }
  function ed3Sync() {
    const sc = game && game.scene && game.scene.scene;
    if (!sc || game.world !== ed3.world) return;
    if (!ed3.g || ed3.g.parent !== sc) {
      ed3.g && ed3.g.removeFromParent();
      ed3.g = new Group();
      ed3.g.name = "editor3d";
      sc.add(ed3.g);
      ed3.meshes.clear();
    }
    // los arcos propios reemplazan a los del simulador
    const ga = game.scene.gates && game.scene.gates.group;
    if (ga) ga.visible = !ed3.items.some((t) => t.ref === "w_largada" || t.ref === "w_llegada");
    const B = /* @__PURE__ */ new Map();
    for (const t of ed3.items) {
      const k = t.k === "r" ? "r:" + t.va : t.k + ":" + t.ref;
      B.has(k) ? B.get(k).push(t) : B.set(k, [t]);
    }
    const use = /* @__PURE__ */ new Set();
    for (const [k, L] of B) {
      let G2;
      if (k[0] === "r") {
        ed3.rg = ed3.rg || {};
        const v = +k.slice(2);
        G2 = [{ geo: ed3.rg[v] || (ed3.rg[v] = buildRockGeometry(v, 1)), mat: ed3RockMat() }];
      } else G2 = k[0] === "v" ? ed3VegGeo(k.slice(2)) : ed3Geos(ed3.lib.get(k.slice(2)));
      G2.forEach((g, i) => {
        const mk = k + "#" + i;
        use.add(mk);
        let m = ed3.meshes.get(mk);
        if (!m || m.instanceMatrix.count < L.length) {
          m && (m.removeFromParent(), m.dispose());
          m = new InstancedMesh(g.geo, g.mat, Math.max(16, Math.ceil(L.length * 1.5)));
          m.frustumCulled = false;
          m.castShadow = true;
          // las fotos de las hojas ya traen su sombra: sin esto la copa se oscurece dos veces
          m.receiveShadow = !g.mat.userData.hoja;
          ed3.g.add(m);
          ed3.meshes.set(mk, m);
        }
        m.material = g.mat;
        for (let j = 0; j < L.length; j++) m.setMatrixAt(j, ed3Mat(L[j]));
        m.count = L.length;
        m.instanceMatrix.needsUpdate = true;
      });
    }
    for (const [k, m] of ed3.meshes) use.has(k) || (m.count = 0);
    ed3SelBox();
    ed3Count();
  }
  function ed3Dim(t) {
    if (t.k === "r") return [t.s * 2, t.s * 2 * t.sq, t.s * 2];
    if (t.k === "v") return (t.ref === "_arbusto" ? [2, 2, 2] : [4.4, 10, 4.4]).map((q) => q * t.s);
    const o = ed3.lib.get(t.ref);
    return o.dim.map((q) => q * t.s * o.esc);
  }
  function ed3SelBox() {
    if (!ed3.g) return;
    if (!ed3.box) {
      ed3.box = new LineSegments(new EdgesGeometry(new BoxGeometry(1, 1, 1)), new LineBasicMaterial({ color: 16766720, depthTest: false, transparent: true }));
      ed3.box.renderOrder = 50;
      ed3.ring = new LineLoop(new BufferGeometry(), new LineBasicMaterial({ color: 5030655, depthTest: false, transparent: true }));
      ed3.ring.renderOrder = 50;
      ed3.ring.frustumCulled = false;
      ed3.ring.geometry.setAttribute("position", new BufferAttribute(new Float32Array(64 * 3), 3));
    }
    ed3.box.parent !== ed3.g && ed3.g.add(ed3.box, ed3.ring);
    const t = ed3.on && ed3.items.find((q) => q.i === ed3.sel);
    ed3.box.visible = !!t;
    if (t) {
      const d = ed3Dim(t);
      ed3.box.scale.set(d[0], d[1], d[2]);
      ed3.box.position.set(t.x, ed3H(t.x, t.z) + (t.k === "r" ? t.s * t.sq * (1 - 2 * t.sk) : (t.dy || 0) + d[1] / 2), t.z);
      ed3.box.rotation.set(0, t.ry, 0);
    }
  }
  // ---- texturas aplicadas: cinta del camino y zonas
  function ed3Ground() {
    if (!ed3.g) return;
    for (const m of ed3.gm || []) {
      m.removeFromParent();
      m.geometry.dispose();
      m.material.dispose();
    }
    ed3.gm = [];
    cmVista();
    cxCintas();
    const w = ed3.world, r = w.road, mk = (P, U, I, C, map, off) => {
      const g = new BufferGeometry();
      g.setAttribute("position", new BufferAttribute(new Float32Array(P), 3));
      g.setAttribute("uv", new BufferAttribute(new Float32Array(U), 2));
      C && g.setAttribute("color", new BufferAttribute(new Float32Array(C), 4));
      g.setIndex(new BufferAttribute(new Uint32Array(I), 1));
      g.computeVertexNormals();
      const m = new Mesh(g, new MeshStandardMaterial({ map, roughness: 1, vertexColors: !!C, transparent: !!C, depthWrite: !C, polygonOffset: true, polygonOffsetFactor: off, polygonOffsetUnits: off * 4 }));
      m.receiveShadow = true;
      m.renderOrder = -off;
      ed3.g.add(m);
      ed3.gm.push(m);
    };
    const t = ed3.pista && ed3.tex.get(ed3.pista);
    if (t && r) {
      const P = [], U = [], I = [], E = r.halfWidth + (r.shoulder || 0) * 0.5, st = Math.max(1, Math.round(1 / r.ds)), N = 7;
      let c = 0;
      for (let k = 0; k < r.n; k += st, c++) {
        const a = Math.max(0, k - 2), b = Math.min(r.n - 1, k + 2), l = Math.hypot(r.x[b] - r.x[a], r.z[b] - r.z[a]) || 1, nx = -(r.z[b] - r.z[a]) / l, nz = (r.x[b] - r.x[a]) / l;
        for (let j = 0; j < N; j++) {
          const o = -E + 2 * E * j / (N - 1), x = r.x[k] + nx * o, z = r.z[k] + nz * o;
          P.push(x, w.height(x, z) + 0.05, z);
          U.push(o / t.metros, k * r.ds / t.metros);
          if (c && j) {
            const q = c * N + j;
            I.push(q - N - 1, q - 1, q - N, q - N, q - 1, q);
          }
        }
      }
      // cara hacia arriba según el sentido de la normal lateral
      for (let q = 0; q < I.length; q += 3) [I[q + 1], I[q + 2]] = [I[q + 2], I[q + 1]];
      mk(P, U, I, null, ed3Map(t), -4);
      ed3.gm[ed3.gm.length - 1].material.side = DoubleSide;
    }
    for (const Z of ed3.zl) {
      const t2 = ed3.tex.get(ed3.zonas[Z.id]);
      if (!t2) continue;
      const xs = Z.poly.map((p) => p[0]), zs = Z.poly.map((p) => p[1]), x0 = Math.max(w.bounds.xMin, Math.min(...xs) - 3), x1 = Math.min(w.bounds.xMax, Math.max(...xs) + 3), z0 = Math.max(w.bounds.zMin, Math.min(...zs) - 3), z1 = Math.min(w.bounds.zMax, Math.max(...zs) + 3);
      if (x1 <= x0 || z1 <= z0) continue;
      const d = Math.max(1.5, Math.sqrt((x1 - x0) * (z1 - z0) / 6e4)), nx = Math.ceil((x1 - x0) / d) + 1, nz = Math.ceil((z1 - z0) / d) + 1, E = r ? r.halfWidth + 0.5 : 0, P = [], U = [], C = [], I = [];
      for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
        const x = x0 + i * d, z = z0 + j * d;
        let a = ed3W(Z.poly, x, z);
        if (a > 0 && r) a *= Math.max(0, Math.min(1, (ed3Road(x, z) - E) / 1.5));
        P.push(x, ed3H(x, z) + 0.03, z);
        U.push(x / t2.metros, -z / t2.metros);
        C.push(1, 1, 1, a);
        if (i && j) {
          const q = j * nx + i;
          if (C[q * 4 + 3] + C[(q - 1) * 4 + 3] + C[(q - nx) * 4 + 3] + C[(q - nx - 1) * 4 + 3] > 0) I.push(q - nx - 1, q - 1, q - nx, q - nx, q - 1, q);
        }
      }
      mk(P, U, I, C, ed3Map(t2), -2);
    }
    // piedras generadas automáticamente: misma textura que elijas
    const R = game && game.scene && game.scene.rocks;
    if (R && R.inst) {
      R._ed0 = R._ed0 || R.mat;
      const nm = ed3.piedras ? ed3RockMat() : R._ed0;
      for (const p of R.inst) for (const m of p) m.material = nm;
      R.mat = nm;
    }
  }
  // ---- cambios con deshacer
  var ed3Snap = () => JSON.stringify([ed3.items, ed3.pista, ed3.piedras, ed3.zonas, ed3.bor, ed3.tz, ed3.pt, ed3.cie, ed3.rio, ed3.au, ed3.pr]);
  function ed3Do(fn) {
    const a = ed3Snap();
    fn();
    ed3Commit(a);
  }
  function ed3Commit(before) {
    if (before === ed3Snap()) return;
    ed3.undo.push(before);
    ed3.undo.length > 60 && ed3.undo.shift();
    ed3.redo = [];
    ed3Sync();
    (ed3.rio.length || (ed3.riG || []).length) && riVer();
    ed3.pr.length + (ed3.prG ? ed3.prG.size : 0) && prVer();
    ed3Save();
    ed3Ui();
  }
  function ed3Undo(rev) {
    const A = rev ? ed3.redo : ed3.undo, B = rev ? ed3.undo : ed3.redo;
    if (!A.length) return;
    B.push(ed3Snap());
    const au0 = JSON.stringify(ed3.au);
    [ed3.items, ed3.pista, ed3.piedras, ed3.zonas, ed3.bor, ed3.tz, ed3.pt, ed3.cie, ed3.rio, ed3.au = ed3.au, ed3.pr = []] = JSON.parse(A.pop());
    if (!riSel() || (ed3.riN ?? 0) >= riSel().p.length) ed3.riN = null;
    ed3.items = ed3.items.filter((t) => t.k !== "o" || ed3.lib.has(t.ref));
    JSON.stringify(ed3.au) !== au0 && ed3.world.__esc && auPintar(), ed3.world.__jp = "x";
    rlTodo();
    ed3Sync();
    ed3Ground();
    ed3Auto();
    riVer();
    prVer();
    riNodos();
    ceVista();
    ed3Save();
    ed3Ui();
  }
  var ed3In = (x, z) => {
    const b = ed3.world.bounds;
    return x > b.xMin + 1 && x < b.xMax - 1 && z > b.zMin + 1 && z < b.zMax - 1;
  };
  function ed3New(ref, x, z, s = 1, ry = 0) {
    return { i: ed3.nid++, k: ref[0] === "_" ? "v" : "o", ref, x, z, dy: 0, ry, s };
  }
  // ---- rayos: terreno (marcha + bisección) y objetos (caja orientada)
  function ed3Ray(ev) {
    const cv = game.scene.renderer.domElement, r = cv.getBoundingClientRect(), R = ed3.rc = ed3.rc || new Raycaster();
    R.setFromCamera(new Vector2((ev.clientX - r.left) / r.width * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1), game.scene.camera);
    return R.ray;
  }
  function ed3Hit(ray) {
    const o = ray.origin, d = ray.direction;
    let t0 = 0, st = 0.5;
    for (let t = 0; t < 4e3; ) {
      const x = o.x + d.x * t, y = o.y + d.y * t, z = o.z + d.z * t;
      if (ed3In(x, z) && y <= ed3H(x, z)) {
        let a = t0, b = t;
        for (let i = 0; i < 20; i++) {
          const m = (a + b) / 2;
          o.y + d.y * m <= ed3H(o.x + d.x * m, o.z + d.z * m) ? b = m : a = m;
        }
        return { x: o.x + d.x * b, z: o.z + d.z * b, t: b };
      }
      t0 = t;
      t += st;
      st = Math.min(8, st * 1.04);
    }
    return null;
  }
  function ed3Pick(ray) {
    const g = ed3Hit(ray), lim = g ? g.t + 1.5 : 4e3, q = new Vector3(), dir = new Vector3();
    let best = null, bt = lim;
    for (const t of ed3.items) {
      const D = ed3Dim(t), y0 = ed3H(t.x, t.z) + (t.k === "r" ? 0 : t.dy || 0);
      const c = Math.cos(-t.ry), s = Math.sin(-t.ry);
      q.set(ray.origin.x - t.x, ray.origin.y - y0, ray.origin.z - t.z);
      const rad = Math.hypot(...D);
      const pr = -(q.x * ray.direction.x + q.y * ray.direction.y + q.z * ray.direction.z);
      if (pr < -rad || q.lengthSq() - pr * pr > rad * rad) continue;
      const rx = q.x * c + q.z * s, rz = -q.x * s + q.z * c;
      q.x = rx, q.z = rz;
      dir.set(ray.direction.x * c + ray.direction.z * s, ray.direction.y, -ray.direction.x * s + ray.direction.z * c);
      const lo = [-D[0] / 2 - 0.1, -0.1, -D[2] / 2 - 0.1], hi = [D[0] / 2 + 0.1, D[1], D[2] / 2 + 0.1], O = [q.x, q.y, q.z], V = [dir.x, dir.y, dir.z];
      let a = 0, b = bt;
      for (let k = 0; k < 3; k++) {
        const i = 1 / (V[k] || 1e-9), u = (lo[k] - O[k]) * i, w = (hi[k] - O[k]) * i;
        a = Math.max(a, Math.min(u, w));
        b = Math.min(b, Math.max(u, w));
      }
      if (a <= b && a < bt) bt = a, best = t;
    }
    return best;
  }
  // ---- brochas
  var ED3_SEP = { arboles: 3, arbustos: 1.3, pastos: 0.7, lejos: 3, rocas: 1.8, casas: 12, tuyos: 1 }, ed3CatDe = (id) => ED3_VEG[id] ? id === "_arbol" ? "arboles" : "arbustos" : ed3Cat(ed3.lib.get(id));
  /** Vegetación liviana para lo lejano: tiene su propio límite. */
  var ed3Lejos = (t) => t.k === "o" && ed3CatDe(t.ref) === "lejos";
  /** Objeto a colocar: el elegido o, con mezcla, uno al azar (más pasto que árboles). */
  function ed3Azar() {
    const L = ed3.mezcla ? [...ed3.mz].filter((id) => ED3_VEG[id] || ed3.lib.has(id)) : [];
    if (!L.length) return ed3.ref;
    const W = L.map((id) => (ed3.lib.get(id)?.peso || ED3_PESO[ed3CatDe(id)] || 1) * (ed3.mzp[id] ?? 1));
    let r = Math.random() * W.reduce((a, b) => a + b, 0);
    for (let i = 0; i < L.length; i++) if ((r -= W[i]) <= 0) return L[i];
    return L[0];
  }
  function ed3Brush(x, z) {
    const u = ed3.br, R = u.radio;
    const roca = u.que === "piedras", tot = ed3.items.filter((t) => t.k === "r" === roca && !ed3Lejos(t)).length;
    let nl = roca ? 0 : ed3.items.filter(ed3Lejos).length;
    const cer = ed3.items.filter((t) => t.k === "r" === roca && Math.hypot(t.x - x, t.z - z) < R + 4);
    // objetos: cuenta lo puesto en este trazo; así se puede pintar monte sobre pasto
    let hay = cer.filter((t) => (roca || t.i >= (ed3.n0 || 0)) && Math.hypot(t.x - x, t.z - z) <= R).length, obj = Math.max(1, Math.round(u.dens * Math.PI * R * R / 100));
    const hw = ed3.world.road ? ed3.world.road.halfWidth + 0.6 : 0;
    let n = tot;
    for (let k = 0; k < obj * 6 && hay < obj; k++) {
      const ref = roca ? null : ed3Azar() || "_arbol", lej = !roca && ed3CatDe(ref) === "lejos", max = roca ? ED3_MAXR : lej ? ED3_MAXL : ED3_MAXO;
      if ((lej ? nl : n) >= max) {
        ed3Msg("Límite de " + max + " alcanzado.");
        break;
      }
      const a = Math.random() * 6.2832, r = R * Math.sqrt(Math.random()), px = x + r * Math.cos(a), pz = z + r * Math.sin(a);
      if (!ed3In(px, pz)) continue;
      const s = u.min + (u.max - u.min) * Math.pow(Math.random(), roca ? 2 : 1), rad = roca ? s / 2 : 0;
      if (u.evitar && ed3Road(px, pz) < hw + rad) continue;
      const dm = roca ? s * 0.45 : 0.5 / Math.sqrt(u.dens / 100);
      const ct = roca ? null : ed3CatDe(ref), sep = roca ? 0 : Math.max((ed3.lib.get(ref)?.sep || ED3_SEP[ct] || 2.5) * s, u.que !== "piedras" && !ed3.mezcla ? dm : 0);
      if (cer.some((t) => {
        const d = Math.hypot(t.x - px, t.z - pz);
        return roca ? d < dm + t.s * 0.45 : d < (ed3CatDe(t.ref) === ct ? sep : ct === "pastos" || ed3CatDe(t.ref) === "pastos" ? 0.35 : 1);
      })) continue;
      const t = roca ? { i: ed3.nid++, k: "r", va: Math.random() * 4 | 0, x: px, z: pz, ry: Math.random() * 6.2832, s: s / 2, sq: 0.55 + Math.random() * 0.4 * u.vari, sk: Math.max(0, Math.min(0.8, u.hund + (Math.random() - 0.5) * 0.2 * u.vari)), c: s >= u.colMin } : ed3New(ref, px, pz, s, ed3Orienta(ref, px, pz) ?? Math.random() * 6.2832);
      ed3.items.push(t);
      cer.push(t);
      hay++;
      lej ? nl++ : n++;
    }
    ed3Sync();
  }
  // ---- borrar: lo puesto a mano se quita de la lista; lo que generó el mapa se oculta con círculos guardados (ed3.bor)
  function ed3Toca(c, x, z, w, d, yaw) {
    // el centro cae en el círculo, o el centro del círculo cae sobre la planta del objeto
    const dx = c.x - x, dz = c.z - z;
    if (dx * dx + dz * dz <= c.r * c.r) return true;
    if (!w) return false;
    const a = Math.cos(yaw), b = -Math.sin(yaw);
    return Math.abs(dx * a + dz * b) <= w / 2 && Math.abs(-dx * b + dz * a) <= d / 2;
  }
  var ed3Tipo = (t) => t.k === "r" || t.k === "o" && /^(rocas|paredones)$/.test(ed3.lib.get(t.ref).cat) ? "piedras" : t.k === "v" || /^(arb|pas|lej)/.test(ed3.lib.get(t.ref).cat || "") || /^arb/.test(ed3.lib.get(t.ref).col) ? "veg" : "obj";
  var ed3Es = (c, tipo) => c.q === "todo" || c.q === tipo;
  /** Círculos borrados a mano más el cauce de los ríos. */
  var ed3Bor = () => ed3.world ? ed3.bor.concat(ed3.world.__riC || [], ed3.world.__cxC || []) : ed3.bor;
  function ed3Quitado(tipo, x, z, w, d, yaw) {
    return tipo === "veg" && auTapa(x, z) || ed3Bor().some((c) => ed3Es(c, tipo) && ed3Toca(c, x, z, w, d, yaw));
  }
  /** Marca lo generado por el mapa que tocan los círculos L; devuelve cuántos elementos nuevos quedaron ocultos. */
  function ed3Mask(L, todo) {
    const w = ed3.world, V = w.v2, T = V && V.trees || w.vegetation && w.vegetation.trees || { count: 0 }, R = V && V.rocks || { count: 0 }, B = w.buildings || [];
    let q = w.__q;
    if (!q || todo || q.a.length !== T.count || q.p.length !== R.count) q = w.__q = { T, R, B, a: new Uint8Array(T.count), p: new Uint8Array(R.count), c: new Uint8Array(B.length) };
    let n = 0;
    if (todo && ed3.au.arb) for (let i = 0; i < T.count; i++) auTapa(T.x[i], T.z[i]) && (q.a[i] = 1);
    for (const c of L) {
      const r2 = c.r * c.r, pts = (P, m) => {
        for (let i = 0; i < P.count; i++) if (!m[i] && (P.x[i] - c.x) ** 2 + (P.z[i] - c.z) ** 2 <= r2) m[i] = 1, n++;
      };
      ed3Es(c, "veg") && pts(T, q.a);
      ed3Es(c, "piedras") && pts(R, q.p);
      ed3Es(c, "obj") && B.forEach((b, i) => {
        if (!q.c[i] && ed3Toca(c, b.cx, b.cz, b.w, b.d, b.yaw)) q.c[i] = 1, n++;
      });
    }
    return n;
  }
  /** Lleva las marcas a la vista. Sin argumento recalcula todo (cargar, deshacer); con un círculo aplica solo ese. */
  function ed3Auto(c) {
    const w = ed3.world, S = game && game.world === w && game.scene;
    if (!S) return;
    if (!c && !ed3Bor().length && !w.__q && !ed3.au.arb) return;
    c || ed3Mask(ed3Bor(), true);
    const T = S.trees, R = S.rocks, q = w.__q;
    if (T && !T.ready || R && !R.ready) {
      clearTimeout(ed3.qt);
      ed3.qt = setTimeout(() => ed3Auto(), 400);
      return;
    }
    if (T && T.sx && T.t.count === q.a.length) {
      const o = T.__o = T.__o || { sx: T.sx.slice(), sy: T.sy.slice() };
      for (let i = 0; i < q.a.length; i++) T.sx[i] = q.a[i] ? 0 : o.sx[i], T.sy[i] = q.a[i] ? 0 : o.sy[i];
      if (c) {
        if (ed3Es(c, "veg")) for (const m of T.impChunks) {
          if (Math.hypot(m.userData.c.x - c.x, m.userData.c.z - c.z) > m.userData.r + c.r) continue;
          const A = m.geometry.attributes.iA.array, b = m.geometry.attributes.iB;
          for (let i = 0; i < A.length; i += 4) if ((A[i] - c.x) ** 2 + (A[i + 2] - c.z) ** 2 <= c.r * c.r) b.array[i] = b.array[i + 1] = 0;
          b.needsUpdate = true;
        }
      } else {
        for (const m of T.impChunks) m.removeFromParent(), m.geometry.dispose();
        T._buildImpostorChunks();
      }
      T._last.set(1e9, 0, 0);
    }
    if (R && R.cy && R.r.count === q.p.length) {
      const o = R.__o = R.__o || R.cy.slice();
      for (let i = 0; i < q.p.length; i++) R.cy[i] = q.p[i] ? -1e5 : o[i];
      R._last.set(1e9, 0, 0);
    }
    const nc = q.c.reduce((a, b) => a + b, 0), B = S.buildings;
    if (B && nc !== (B.__nc || 0)) {
      const N = new BuildingsRenderer({ bounds: w.bounds, buildings: w.buildings.filter((b, i) => !q.c[i]) }, B.wallMat.map, B.roofMat.map);
      N.viewDistance = B.viewDistance;
      N.__nc = nc;
      B.group.parent.add(N.group);
      B.dispose();
      S.buildings = N;
    }
  }
  function ed3Erase(x, z) {
    const u = ed3.bo, c = { x, z, r: u.radio, q: u.que }, n = ed3.items.length;
    ed3.items = ed3.items.filter((t) => {
      if (!ed3Es(c, ed3Tipo(t))) return true;
      const D = t.k === "o" ? ed3Dim(t) : [0, 0, 0];
      return !ed3Toca(c, t.x, t.z, D[0], D[2], t.ry);
    });
    if (ed3.items.length !== n) ed3.sel = null, ed3Sync();
    if (u.que === "todo" || u.que === "piedras") prBorra(x, z, u.radio);
    if (u.auto && ed3Mask([c]) > 0) ed3.bor.push(c), ed3Auto(c);
  }
  // rueda = tamaño de la brocha (con Ctrl sigue siendo zoom)
  var ed3Bru = () => ({ br: ed3.br, bo: ed3.bo, re: ed3.re, pi: ed3.pi, pa: ed3.pa })[ed3.tool] || null;
  function ed3Wheel(ev) {
    const u = ed3.on && ed3Bru();
    if (!u || ev.ctrlKey || ev.metaKey) return;
    ev.preventDefault();
    ev.stopImmediatePropagation();
    const d = Math.max(-100, Math.min(100, (ev.deltaY || ev.deltaX) * (ev.deltaMode ? 33 : 1))) / 100;
    if (ed3.wr == null || Math.abs(ed3.wr - u.radio) > 0.26) ed3.wr = u.radio;
    ed3.wr = Math.max(1, Math.min(ED3_RMAX, ed3.wr - d * Math.max(0.5, ed3.wr * 0.12)));
    u.radio = Math.round(ed3.wr * 2) / 2;
    const i = document.querySelector("#ed3body input[aria-label=Radio]");
    if (i) i.value = u.radio, i.nextSibling.textContent = u.radio + " m";
    ed3Ring(ed3Hit(ed3Ray(ev)));
  }
  /** Punto más cercano del eje: s = metros sobre el eje (la largada está en road.s0), lat = metros al costado (+ derecha). */
  function ed3Prox(x, z) {
    const r = ed3.world.road;
    if (!r) return null;
    let k = 0, d = 1 / 0;
    for (let i = 0; i < r.n; i++) {
      const q = (r.x[i] - x) ** 2 + (r.z[i] - z) ** 2;
      if (q < d) d = q, k = i;
    }
    const e = ed3Punto(k * r.ds, 0);
    return { s: k * r.ds, lat: -(x - r.x[k]) * e.tz + (z - r.z[k]) * e.tx, tx: e.tx, tz: e.tz, x: r.x[k], z: r.z[k] };
  }
  /** Punto a `s` metros de la largada y `lat` metros al costado del eje. Antes de 0 y después del final sigue derecho. */
  function ed3Punto(s, lat) {
    const r = ed3.world.road, f = Math.max(0, Math.min(r.n - 1.001, s / r.ds)), i = Math.floor(f), u = f - i, a = Math.max(0, i - 1), b = Math.min(r.n - 1, i + 2);
    let tx = r.x[b] - r.x[a], tz = r.z[b] - r.z[a];
    const l = Math.hypot(tx, tz) || 1, ex = s - f * r.ds;
    tx /= l, tz /= l;
    const j = Math.min(r.n - 1, i + 1), m = Math.abs(ex) > r.ds ? ex : 0;
    return { x: r.x[i] + (r.x[j] - r.x[i]) * u + tx * m - tz * lat, z: r.z[i] + (r.z[j] - r.z[i]) * u + tz * m + tx * lat, tx, tz };
  }
  /** Giro para que el frente mire al auto que viene ("frente") o a la pista ("camino"). null: sin preferencia. */
  function ed3Orienta(ref, x, z, az = Math.random()) {
    const o = ed3.lib.get(ref), p = o && o.mira && ed3Prox(x, z);
    if (!p) return null;
    if (o.mira === "frente") return Math.atan2(-p.tx, -p.tz);
    return Math.atan2(p.x - x, p.z - z) + (az - 0.5) * (o.cat === "publico" ? 0.4 : 0);
  }
  /** Los arcos se agrandan si el camino es más ancho que la luz entre patas. */
  var ed3EscArco = (ref) => ed3.lib.get(ref)?.patas ? Math.max(1, (ed3.world.road.halfWidth + 0.3) / 4.3) : 1;
  function ed3Guia(x, z) {
    const A = ed3.lnA, B = x == null ? null : ed3Prox(x, z);
    if (!ed3.guia) {
      const g = new BufferGeometry();
      g.setAttribute("position", new BufferAttribute(new Float32Array(400 * 3), 3));
      ed3.guia = new LineSegments(g, new LineBasicMaterial({ color: 16766720, depthTest: false, transparent: true }));
      ed3.guia.renderOrder = 999;
      ed3.guia.frustumCulled = false;
    }
    ed3.guia.visible = !!(A && B);
    if (!A || !B) return;
    ed3.guia.parent !== ed3.g && ed3.g.add(ed3.guia);
    const a = ed3.guia.geometry.attributes.position, lat = ed3LatLinea(A.lat);
    for (let i = 0; i < 400; i++) {
      const q = ed3Punto(A.s + (B.s - A.s) * ((i >> 1) + (i & 1)) / 200, lat);
      a.setXYZ(i, q.x, ed3H(q.x, q.z) + 0.4, q.z);
    }
    a.needsUpdate = true;
  }
  /** Lo que ocupa una pieza grande (paredón) desde su centro hacia la pista, con sus piedras al pie. */
  var ed3Fondo = (ref) => {
    const o = ed3.lib.get(ref);
    return o && o.caja ? (o.caja[1] + o.caja[3] + 0.6) * (o.esc || 1) : 0;
  };
  var ed3LatLinea = (lat) => (lat < 0 ? -1 : 1) * Math.max(Math.abs(lat), ed3.world.road.halfWidth + 0.35 + ed3Fondo(ed3.ref));
  function ed3LineaToque(x, z) {
    if (!ed3Azar()) return ed3Msg("Elegí primero un objeto de la biblioteca.");
    const p = ed3Prox(x, z);
    if (!p || Math.abs(p.lat) > 40) return ed3Msg("Tocá más cerca del camino.");
    if (!ed3.lnA) {
      ed3.lnA = p;
      ed3Msg("Inicio marcado. Ahora tocá dónde termina.");
      return ed3Ui();
    }
    const A = ed3.lnA;
    ed3.lnA = null;
    ed3Guia();
    ed3Linea(Math.min(A.s, p.s), Math.max(A.s, p.s), ed3LatLinea(A.lat));
    ed3Ui();
  }
  /** Objetos seguidos entre s0 y s1. Los que son un módulo (cinta, valla...) se encadenan punta con punta siguiendo curvas y pendientes. */
  function ed3Linea(s0, s1, lat) {
    const u = ed3.al, N = [], ref = ed3Azar(), o = ed3.lib.get(ref), m = o && o.linea ? o.linea * (o.esc || 1) : 0;
    for (const L of u.lado === "ambos" ? [lat, -lat] : [lat]) {
      if (m) {
        let a = ed3Punto(s0, L), s = s0;
        for (;;) {
          let b = null;
          for (let q = s + 0.1; q < s + m * 3 + 1; q += 0.05) {
            const p = ed3Punto(q, L);
            if (Math.hypot(p.x - a.x, p.z - a.z) >= m) {
              b = p, s = q;
              break;
            }
          }
          if (!b || s > s1 + m * 0.5) break;
          const x = (a.x + b.x) / 2, z = (a.z + b.z) / 2, h0 = ed3H(a.x, a.z), h1 = ed3H(b.x, b.z), sr = o.serie && o.serie.filter((k) => ed3.lib.has(k)), t = ed3New(sr && sr.length ? sr[(Math.max(0, sr.indexOf(ref)) + N.length) % sr.length] : ref, x, z, 1, -Math.atan2(b.z - a.z, b.x - a.x) + (L < 0 ? 0 : Math.PI));
          t.dy = +((h0 + h1) / 2 - ed3H(x, z)).toFixed(3);
          t.pe = +(Math.atan2(h1 - h0, m) * (L < 0 ? 1 : -1)).toFixed(4);
          ed3In(x, z) && N.push(t);
          a = b;
        }
      } else for (let s = s0; s <= s1 + 1e-6; s += Math.max(0.3, u.paso)) {
        const p = ed3Punto(s, L), id = ed3Azar();
        if (!ed3In(p.x, p.z)) continue;
        N.push(ed3New(id, p.x, p.z, 1, u.azar ? Math.random() * 6.2832 : (ed3Orienta(id, p.x, p.z) ?? -Math.atan2(p.tz, p.tx) + (L < 0 ? Math.PI : 0)) + u.giro * Math.PI / 180));
      }
    }
    const hay = ed3.items.filter((t) => t.k !== "r" && !ed3Lejos(t)).length;
    if (hay + N.length > ED3_MAXO) return ed3Msg("Serían " + (hay + N.length) + " objetos; el máximo es " + ED3_MAXO + ".");
    if (!N.length) return ed3Msg("El tramo marcado es más corto que el objeto.");
    ed3Do(() => ed3.items.push(...N));
    ed3Msg(N.length + " colocados.");
  }
  /** Arcos y señales en su lugar. Si se repite, reemplaza lo que puso antes. */
  function ed3Largada() {
    const r = ed3.world.road, S0 = r.s0 || 0, L = r.s1 ?? r.length, e = r.halfWidth, N = [], pon = (id, s, lat) => {
      const p = ed3Punto(s, lat);
      if (!ed3.lib.has(id) || !ed3In(p.x, p.z)) return;
      const t = ed3New(id, p.x, p.z, ed3EscArco(id), ed3Orienta(id, p.x, p.z) ?? 0);
      t.au = 1;
      N.push(t);
    };
    pon("w_largada", S0, 0);
    pon("w_senal_largada", S0, e + 2.9);
    pon("w_carpa", S0 + 4, -(e + 5));
    L - S0 > 160 && [1, -1].forEach((q) => pon("w_senal_meta_aviso", L - 100, q * (e + 1.3)));
    r.closed || pon("w_llegada", L, 0);   // en un circuito cerrado es el mismo arco
    [1, -1].forEach((q) => pon("w_senal_meta", L - (r.closed ? 6 : 1), q * (e + 2.9)));
    if (!r.closed) pon("w_senal_stop", L + 30, e + 1.3), pon("w_carpa", L + 33, -(e + 5)), pon("w_senal_fin", L + 45, e + 1.3);
    ed3Do(() => ed3.items = ed3.items.filter((t) => !t.au).concat(N));
    ed3Msg(N.length + " objetos en la largada y la llegada.");
  }
  function ed3Along() {
    const u = ed3.al, r = ed3.world.road, ref = ed3Azar();
    if (!ref) return ed3Msg("Elegí primero un objeto de la biblioteca.");
    const D = ed3Dim(ed3New(ref, 0, 0)), S0 = r.s0 || 0, L = (r.s1 ?? r.length) - S0, a = S0 + Math.max(0, L * u.desde / 100), b = S0 + Math.min(L, L * u.hasta / 100), paso = Math.max(0.3, u.paso), N = [];
    if (ed3.lib.get(ref)?.linea && !ed3.mezcla) return ed3Linea(a, b, (r.halfWidth + Math.max(0.35, u.dist) + ed3Fondo(ref)) * (u.lado === "izq" ? -1 : 1));
    for (let s = a; s <= b + 1e-6; s += paso) for (const lado of u.lado === "ambos" ? [-1, 1] : [u.lado === "izq" ? -1 : 1]) {
      const k = Math.min(r.n - 2, Math.max(1, Math.round(s / r.ds))), tx = r.x[k + 1] - r.x[k - 1], tz = r.z[k + 1] - r.z[k - 1], l = Math.hypot(tx, tz) || 1, off = (r.halfWidth + u.dist + ed3Fondo(ref)) * lado, x = r.x[k] - tz / l * off, z = r.z[k] + tx / l * off;
      if (!ed3In(x, z) || ed3Road(x, z) < r.halfWidth + Math.min(u.dist, 0.2) - 0.3) continue;
      const id = ed3Azar();
      let ry = (ed3Orienta(id, x, z) ?? -Math.atan2(tz, tx) + (lado < 0 ? Math.PI : 0)) + u.giro * Math.PI / 180;
      if (u.azar) ry = Math.random() * 6.2832;
      N.push(ed3New(id, x, z, 1, ry));
    }
    const hay = ed3.items.filter((t) => t.k !== "r" && !ed3Lejos(t)).length;
    if (hay + N.length > ED3_MAXO) return ed3Msg("Serían " + (hay + N.length) + " objetos; el máximo es " + ED3_MAXO + ". Aumentá la separación.");
    ed3Do(() => ed3.items.push(...N));
    ed3Msg(N.length + " objetos colocados" + (D[0] > paso * 1.3 ? ". Ojo: el objeto es más largo que la separación." : "."));
  }
  // ---- colisión dentro del simulador: se suman a los obstáculos del mundo
  function ed3Obst() {
    const w = ed3.world;
    if (!w.obstacles || !w.obstacles.data) return;
    w.__ob0 = w.__ob0 || w.obstacles;
    const o0 = w.__ob0, L = [], fuera = /* @__PURE__ */ new Set();
    if (ed3Bor().length || ed3.au.arb) {
      ed3Mask(ed3Bor(), true);
      const q = w.__q, f = Math.fround;
      q.a.forEach((v, i) => v && fuera.add("0:" + f(q.T.x[i]) + ":" + f(q.T.z[i])));
      q.p.forEach((v, i) => v && fuera.add("0:" + f(q.R.x[i]) + ":" + f(q.R.z[i])));
      q.c.forEach((v, i) => v && fuera.add("1:" + f(q.B[i].cx) + ":" + f(q.B[i].cz)));
    }
    for (let i = 0; i < o0.count; i++) {
      const d = o0.data, k = i * 8, dy = ed3Delta(d[k + 1], d[k + 2]);
      if (fuera.size && fuera.has(d[k] + ":" + d[k + 1] + ":" + d[k + 2])) continue;
      L.push({ type: d[k], cx: d[k + 1], cz: d[k + 2], a: d[k + 3], b: d[k + 4], yaw: d[k + 5], yBase: d[k + 6] + dy, yTop: d[k + 7] + dy });
    }
    for (const t of ed3.items) {
      const D = ed3Dim(t), y = ed3H(t.x, t.z);
      if (t.k === "r") t.c && L.push({ type: 0, cx: t.x, cz: t.z, a: t.s * 0.85, b: t.s * 0.85, yaw: 0, yBase: y, yTop: y + D[1] * (1 - t.sk) });
      else {
        const o = t.k === "o" ? ed3.lib.get(t.ref) : { col: t.ref === "_arbol" ? "arbol" : "arbusto", radio: 0.25, esc: 1 };
        if (o.col === "ninguna" || o.col === "arbusto") continue;
        if (o.patas) {
          // arcos: solo chocan las patas
          const c = Math.cos(t.ry), z = Math.sin(t.ry);
          for (const [px, pz, a, b] of o.patas) L.push({ type: 1, cx: t.x + (px * c + pz * z) * t.s, cz: t.z + (-px * z + pz * c) * t.s, a: a * t.s, b: b * t.s, yaw: -t.ry, yBase: y, yTop: y + D[1] });
          continue;
        }
        if (o.caja) {
          const c = Math.cos(t.ry), z = Math.sin(t.ry), [px, pz, a, b] = o.caja.map((v) => v * (o.esc || 1) * t.s);
          L.push({ type: 1, cx: t.x + px * c + pz * z, cz: t.z - px * z + pz * c, a, b, yaw: -t.ry, yBase: y + (t.dy || 0), yTop: y + (t.dy || 0) + D[1] });
          continue;
        }
        const c = o.col === "arbol" || o.col === "poste", q = o.radio * t.s;
        L.push({ type: c ? 0 : 1, cx: t.x, cz: t.z, a: c ? q : D[0] / 2, b: c ? q : D[2] / 2, yaw: -t.ry, yBase: y + (t.dy || 0), yTop: y + (t.dy || 0) + D[1] });
      }
    }
    for (const o of prObjetos()) for (const [x, z, a, b, t] of o.cajas) {
      const y = ed3H(o.x + x, o.z + z);
      L.push({ type: 1, cx: o.x + x, cz: o.z + z, a, b, yaw: 0, yBase: y - 0.5, yTop: y + t });
    }
    w.obstacles = buildObstacleGrid(L, w.bounds);
  }
  // ---- exportación: archivos extra para el .zip
  async function ed3Export(world, files, J) {
    await ed3Load(world);
    const R = expR3, usar = /* @__PURE__ */ new Set(), info = { objetos: 0, piedras: 0, vegetacion: 0 };
    const tx = async (id) => {
      const t = id && ed3.tex.get(id);
      if (!t) return null;
      const f = "texturas/" + t.id + ".png";
      if (!usar.has(f)) usar.add(f), files.push({ name: f, data: new Uint8Array(await t.blob.arrayBuffer()) });
      return { file: f, nombre: t.nombre, metros: t.metros, suelo: t.suelo };
    };
    const T = { pista: CM[ed3.pista] && world.road ? await cmExport(files, world.road.halfWidth) : await tx(ed3.pista), piedras: await tx(ed3.piedras), zonas: [] };
    for (const Z of ed3.zl) {
      const q = await tx(ed3.zonas[Z.id]);
      q && T.zonas.push({ ...q, zona: Z.nombre, poly: Z.poly.map((p) => [R(p[0]), R(-p[1])]) });
    }
    J.texturas = T;
    info.pintadas = await ptExport(files, J, tx);
    info.fotoFina = await fiExport(files, J);
    info.rios = await riExport(files, J);
    if (J.roadMesh && J.roadMesh.filas) info.ramales = await cxExport(files, J, J.road.length0 / (J.roadMesh.filas - 1), world.heightNoMicro);
    const rk = ed3.items.filter((t) => t.k === "r"), vg = ed3.items.filter((t) => t.k === "v"), ob = ed3.items.filter((t) => t.k === "o"), pr = {};
    // paredones pintados: cada cuadro va como un objeto más, apoyado a su altura exacta
    await prVer();
    for (const o of prObjetos()) pr[o.id] = o, ob.push({ k: "o", ref: o.id, x: o.x, z: o.z, y: o.y, ry: 0, s: 1 });
    info.paredones = Object.keys(pr).length;
    if (rk.length) {
      info.piedras = rk.length;
      J.piedrasPintadas = "piedras_pintadas.csv";
      files.push({ name: J.piedrasPintadas, data: new TextEncoder().encode(["x,y,z,tamano,giro,aplastada,hundida,variante,colision", ...rk.map((t) => [R(t.x), R(-t.z), R(ed3H(t.x, t.z)), R(t.s), R(t.ry), R(t.sq), R(t.sk), t.va, t.c ? 1 : 0].join(","))].join("\n")) });
    }
    if (vg.length) {
      info.vegetacion = vg.length;
      J.vegetacionPintada = "vegetacion_pintada.csv";
      files.push({ name: J.vegetacionPintada, data: new TextEncoder().encode(["x,y,z,escala,tipo", ...vg.map((t) => [R(t.x), R(-t.z), R(ed3H(t.x, t.z)), R(t.s * (t.ref === "_arbol" ? 10 / 12 : 1)), ED3_VEG[t.ref].kind].join(","))].join("\n")) });
    }
    if (ob.length) {
      info.objetos = ob.length - info.paredones;
      const ids = [...new Set(ob.map((t) => t.ref))], O = [], lj = {};
      for (const id of ids) {
        const o = pr[id] || ed3.lib.get(id), base = "objetos/" + id;
        let nv = 0, ni = 0;
        for (const p of o.partes) nv += p.pos.length / 3, ni += p.idx.length;
        const som = o.partes.every((p) => p.som), buf = new ArrayBuffer(nv * 32 + ni * 4 + (som ? nv * 4 : 0)), F = new Float32Array(buf, 0, nv * 8), I = new Uint32Array(buf, nv * 32, ni), partes = [];
        let v = 0, i = 0;
        for (const p of o.partes) {
          const n = p.pos.length / 3;
          partes.push({ v0: v, nv: n, i0: i, ni: p.idx.length, mat: p.mat });
          for (let k = 0; k < n; k++) F.set([p.pos[k * 3] * o.esc, -p.pos[k * 3 + 2] * o.esc, p.pos[k * 3 + 1] * o.esc, p.nor[k * 3], -p.nor[k * 3 + 2], p.nor[k * 3 + 1], p.uv[k * 2], p.uv[k * 2 + 1]], (v + k) * 8);
          I.set(p.idx, i);
          som && new Float32Array(buf, nv * 32 + ni * 4 + v * 4, n).set(p.som);
          v += n;
          i += p.idx.length;
        }
        files.push({ name: base + ".bin", data: new Uint8Array(buf) });
        const mats = [];
        for (let k = 0; k < o.mats.length; k++) {
          const M = o.mats[k];
          let f = null;
          if (M.tk && lj[M.tk]) f = lj[M.tk];
          else if (M.tex) f = base + "_" + k + (M.tex.type === "image/webp" ? ".webp" : M.alfa ? ".png" : ".jpg"), files.push({ name: f, data: new Uint8Array(await M.tex.arrayBuffer()) }), M.tk && (lj[M.tk] = f);
          mats.push({ color: M.color.map(R), op: R(M.op), tex: f, alfa: M.alfa });
        }
        O.push({ id, nombre: o.nombre, bin: base + ".bin", nv, ni, partes, mats, sombra: som, suelo: !!o.suelo, lejos: o.cat === "lejos", fijo: o.fijo, colision: o.col, radio: o.radio, sombras: o.somb, maxTris: o.cap | 0, dim: o.dim.map((q) => R(q * o.esc)) });
        await expYield();
      }
      J.objetos = "objetos.json";
      files.push({ name: J.objetos, data: new TextEncoder().encode(JSON.stringify({ objetos: O, instancias: ob.map((t) => [ids.indexOf(t.ref), R(t.x), R(-t.z), R(t.dy || 0), +t.ry.toFixed(4), R(t.s), R(t.y ?? ed3H(t.x, t.z)), t.pe || 0]) })) });
    }
    return info;
  }
  // ---- copia de seguridad (biblioteca + escena) en un solo archivo .rbrte
  async function ed3Backup() {
    const E = tmEmpaque();
    await ed3SaveNow();
    const D = { f: "rbrte/1", lib: await E.enc([...ed3.lib.values()]), tex: await E.enc([...ed3.tex.values()]), scene: await ed3All("scene") };
    tmBajar(E.blob(D), "rbr-track-editor-" + (/* @__PURE__ */ new Date()).toISOString().slice(0, 10) + ".rbrte");
  }
  async function ed3Restore(file) {
    const { D, dec } = await tmDesempacar(file);
    for (const o of dec(D.lib)) ed3.lib.set(o.id, o), await ed3Put("lib", o);
    for (const o of dec(D.tex)) ed3.tex.set(o.id, o), await ed3Put("tex", o);
    const hay = new Set((await ed3All("scene")).map((s) => s.id));
    let act = false;
    for (const s of D.scene) if (!hay.has(s.id) || s.id === ed3.key && !ed3.items.length && !ed3.bor.length && !ed3.tz.length && !ed3.pt.length && !ed3.pr.length) await ed3Put("scene", s), act = act || s.id === ed3.key;
    if (act) {
      ed3.loaded = null;
      const w = ed3.world;
      ed3.world = null;
      ed3.dirty = false;
      await ed3Load(w);
      ed3Sync();
      ed3Ground();
      ed3Auto();
    }
    ed3Ui();
    ed3Msg("Copia cargada: " + D.lib.length + " objetos y " + D.tex.length + " texturas.");
  }
  // ---- modo edición
  async function ed3Enter() {
    const g = game;
    if (!g || g.xr || g.replay || ed3.on) return;
    await ed3Load(g.world);
    if (game !== g) return;
    ed3.on = true;
    ptMinis();
    g.edit3d = true;
    for (const k in keys) keys[k] = false;
    try {
      g.audio.setMuted(true);
    } catch {
    }
    qsel("#screenGame").classList.add("ed3on");
    const cv = g.scene.renderer.domElement, c = g.scene.camera, p = g.vehicle.state;
    const oc = ed3.oc = new OrbitControls(c, cv);
    oc.minDistance = 3;
    oc.maxDistance = 900;
    oc.maxPolarAngle = 1.52;
    oc.screenSpacePanning = false;
    oc.zoomToCursor = true;
    oc.target.set(p.x, ed3H(p.x, p.z), p.z);
    c.position.set(p.x - 22, oc.target.y + 24, p.z + 22);
    c.up.set(0, 1, 0);
    c.fov = 55;
    c.updateProjectionMatrix();
    ed3.wm = {};
    cv.addEventListener("pointerdown", ed3Down, true);
    cv.addEventListener("wheel", ed3Wheel, { capture: true, passive: false });
    window.addEventListener("pointermove", ed3Move, true);
    window.addEventListener("pointerup", ed3Up, true);
    window.addEventListener("pointercancel", ed3Up, true);
    ed3Tool(ed3.tool);
    ed3Sync();
    ed3Ground();
    riVista();
    ceVista();
    if (ed3.aviso) ed3Msg(ed3.aviso), ed3.aviso = null;
  }
  function ed3Exit() {
    if (!ed3.on) return;
    ed3.on = false;
    ed3.riNu = null;
    riNodos();
    ed3SaveNow();
    const cv = game && game.scene.renderer.domElement;
    if (cv) {
      cv.removeEventListener("pointerdown", ed3Down, true);
      cv.removeEventListener("wheel", ed3Wheel, true);
      cv.style.cursor = "";
    }
    window.removeEventListener("pointermove", ed3Move, true);
    window.removeEventListener("pointerup", ed3Up, true);
    window.removeEventListener("pointercancel", ed3Up, true);
    ed3.oc && ed3.oc.dispose();
    ed3.oc = null;
    qsel("#screenGame").classList.remove("ed3on");
    if (game) {
      game.edit3d = false;
      game.last = performance.now();
      ed3Obst();
      ed3SelBox();
      ed3.ring && (ed3.ring.visible = false);
      ed3Fantasma(null);
      try {
        game.audio.setMuted(qsel("#chkMute").checked);
      } catch {
      }
    }
  }
  function ed3Tick(t, g) {
    const dt = clampMain((t - g.last) / 1e3, 0, 0.05), oc = ed3.oc, c = g.scene.camera, w = ed3.wm;
    g.last = t;
    const f = (w.KeyW || w.ArrowUp ? 1 : 0) - (w.KeyS || w.ArrowDown ? 1 : 0), s = (w.KeyD || w.ArrowRight ? 1 : 0) - (w.KeyA || w.ArrowLeft ? 1 : 0);
    if (f || s) {
      const dx = oc.target.x - c.position.x, dz = oc.target.z - c.position.z, l = Math.hypot(dx, dz) || 1, v = dt * Math.max(12, c.position.distanceTo(oc.target)) * (w.ShiftLeft ? 2.5 : 1), mx = (dx / l * f - dz / l * s) * v, mz = (dz / l * f + dx / l * s) * v;
      oc.target.x += mx, oc.target.z += mz, c.position.x += mx, c.position.z += mz;
    }
    const b = ed3.world.bounds, tx = Math.max(b.xMin, Math.min(b.xMax, oc.target.x)), tz = Math.max(b.zMin, Math.min(b.zMax, oc.target.z)), ty = ed3H(tx, tz);
    c.position.x += tx - oc.target.x, c.position.z += tz - oc.target.z;
    const dy = (ty - oc.target.y) * Math.min(1, dt * 6);
    oc.target.set(tx, oc.target.y + dy, tz);
    c.position.y += dy;
    oc.update();
    if (ed3In(c.position.x, c.position.z)) c.position.y = Math.max(c.position.y, ed3H(c.position.x, c.position.z) + 1.2);
    // si se mueve la cámara con el cursor quieto, el objeto por insertar sigue debajo del cursor
    if (ed3.tool === "ins" && ed3.faE && ed3.faH) {
      c.updateMatrixWorld();
      const k = c.matrixWorld.elements.join();
      if (k !== ed3.faK) ed3.faK = k, ed3Fantasma(ed3Hit(ed3Ray(ed3.faE)));
    }
    g.focus.copy(oc.target);
    g.scene.update(dt, g.focus);
    g.scene.render();
  }
  function ed3Msg(m) {
    const e = document.getElementById("ed3msg");
    if (!e) return;
    e.textContent = m;
    clearTimeout(ed3.mt);
    ed3.mt = setTimeout(() => e.textContent = "", 7e3);
  }
  function ed3Down(ev) {
    if (!ed3.on || ev.button !== 0) return;
    if (ev.pointerType === "touch" && ed3.ptr != null) return;
    const ray = ed3Ray(ev), h = ed3Hit(ray);
    ed3.down = { x: ev.clientX, y: ev.clientY, mv: false };
    if (ed3.tool === "ri") {
      const n = h ? riNodoEn(h) : -1;
      if (n < 0) return;
      ed3.riN = n;
      ed3.ptr = ev.pointerId;
      ed3.a0 = ed3Snap();
      ed3.riD = true;
      riNodos();
      return ev.stopImmediatePropagation();
    }
    if (ed3Bru()) {
      if (!h) return;
      ed3.ptr = ev.pointerId;
      ed3.a0 = ed3Snap();
      ed3.stroke = h;
      ed3.n0 = ed3.nid;
      ed3.prE = null;
      ed3.tool === "bo" ? ed3Erase(h.x, h.z) : ed3.tool === "br" ? ed3Brush(h.x, h.z) : ed3.tool === "pa" ? prIni(h) : ed3TrazoIni(h);
      ev.stopImmediatePropagation();
    } else if (ed3.tool === "sel") {
      const t = ed3Pick(ray);
      if (!t) return;
      if (ed3.sel !== t.i) ed3.sel = t.i, ed3SelBox(), ed3Ui();
      ed3.ptr = ev.pointerId;
      ed3.a0 = ed3Snap();
      ed3.drag = h ? { t, dx: t.x - h.x, dz: t.z - h.z } : null;
      ev.stopImmediatePropagation();
    }
  }
  function ed3Move(ev) {
    if (!ed3.on) return;
    if (ed3.down && Math.hypot(ev.clientX - ed3.down.x, ev.clientY - ed3.down.y) > 4) ed3.down.mv = true;
    if (ed3.riD && ed3.ptr === ev.pointerId) {
      const h = ed3.down && ed3.down.mv && ed3Hit(ed3Ray(ev)), q = riNod()[ed3.riN];
      if (h && q && ed3In(h.x, h.z)) q[0] = +h.x.toFixed(2), q[1] = +h.z.toFixed(2), riNodos();
      return ev.stopImmediatePropagation();
    }
    if (ed3Bru()) {
      if (ed3.ptr == null && ev.target !== game.scene.renderer.domElement) {
        ed3.ring && (ed3.ring.visible = false);
        return;
      }
      const h = ed3Hit(ed3Ray(ev));
      ed3Ring(h);
      if (h && ed3.ptr === ev.pointerId && ed3.tr) ed3TrazoMover(h);
      else if (ed3.tool === "pa") h && ed3.ptr === ev.pointerId && prMover(h);
      else if (h && ed3.ptr === ev.pointerId && Math.hypot(h.x - ed3.stroke.x, h.z - ed3.stroke.z) > ed3Bru().radio * 0.35) ed3.stroke = h, ed3.tool === "bo" ? ed3Erase(h.x, h.z) : ed3Brush(h.x, h.z);
    } else if (ed3.ptr === ev.pointerId && ed3.drag && ed3.down.mv) {
      const h = ed3Hit(ed3Ray(ev)), t = ed3.items.find((q) => q.i === ed3.drag.t.i);
      if (h && t && ed3In(h.x + ed3.drag.dx, h.z + ed3.drag.dz)) delete t.rio, t.x = h.x + ed3.drag.dx, t.z = h.z + ed3.drag.dz, ed3Sync();
    }
    if (ed3.tool === "ins") {
      const q = ed3.faE = ev.target === game.scene.renderer.domElement && !ev.buttons && ev.pointerType !== "touch" ? { clientX: ev.clientX, clientY: ev.clientY } : null;
      ed3Fantasma(q && ed3Hit(ed3Ray(q)));
    }
    if (ed3.tool === "al" && ed3.lnA && !(ed3.down && ed3.down.mv)) {
      const h = ed3Hit(ed3Ray(ev));
      h && ed3Guia(h.x, h.z);
    }
    if (ed3.ptr === ev.pointerId) ev.stopImmediatePropagation();
  }
  function ed3Up(ev) {
    if (!ed3.on) return;
    const d = ed3.down;
    ed3.down = null;
    if (ed3.ptr === ev.pointerId) {
      ed3.ptr = null;
      ed3.drag = null;
      if (ed3.riD) {
        ed3.riD = false;
        if (d && d.mv && !ed3.riNu) riCambio(riSel());
        // tocar el último nodo mientras se dibuja termina el río
        else if (ed3.riNu && !(d && d.mv) && ed3.riN === ed3.riNu.p.length - 1 && ed3.riN > 0) return riTerminar();
        ed3Commit(ed3.a0);
        return ed3Ui();
      }
      ed3TrazoFin();
      prFin();
      ed3Commit(ed3.a0);
      return;
    }
    if (!d || d.mv || ev.button !== 0 || ev.target !== game.scene.renderer.domElement) return;
    if (ed3.tool === "ri") riToque(ed3Hit(ed3Ray(ev)));
    else if (ed3.tool === "ins") {
      const h = ed3Hit(ed3Ray(ev));
      if (!ed3.ref) return ed3Msg("Elegí un objeto de la biblioteca.");
      if (h) ed3Do(() => {
        // queda igual a como se veía en la vista previa; el próximo sale con otro azar
        const t = { ...ed3Coloca(h), i: ed3.nid++ };
        ed3.items.push(t);
        ed3.sel = t.i;
        ed3.fa.az = Math.random();
        ed3Fantasma(null);
      });
    } else if (ed3.tool === "al") {
      const h = ed3Hit(ed3Ray(ev));
      h && ed3LineaToque(h.x, h.z);
    } else if (ed3.tool === "sel") ed3.sel = null, ed3SelBox(), ed3Ui();
  }
  function ed3Ring(h) {
    if (!ed3.ring) return;
    ed3.ring.visible = !!h;
    if (!h) return;
    const a = ed3.ring.geometry.attributes.position, R = (ed3Bru() || ed3.br).radio;
    ed3.ring.material.color.set({ bo: 16731469, re: 16757560, pi: 9031574, pa: 13421772 }[ed3.tool] || 5030655);
    for (let i = 0; i < 64; i++) {
      const x = h.x + R * Math.cos(i / 64 * 6.2832), z = h.z + R * Math.sin(i / 64 * 6.2832);
      a.setXYZ(i, x, ed3H(x, z) + 0.15, z);
    }
    a.needsUpdate = true;
  }
  function ed3KeyDown(e) {
    if (!ed3.on || /INPUT|SELECT|TEXTAREA/.test(e.target.tagName) && e.target.type !== "range") return;
    if (qsel("#expDlg").classList.contains("on")) return;
    const t = ed3.items.find((q) => q.i === ed3.sel), c = e.ctrlKey || e.metaKey, fa = ed3.tool === "ins" && ed3.faG && ed3.faG.visible, ch = (fn) => fa ? (fn(fa_), ed3Fantasma()) : t && ed3Do(() => (delete t.rio, fn(t))), fa_ = { get ry() {
      return ed3.fa.g;
    }, set ry(v) {
      ed3.fa.g = v;
    }, get s() {
      return ed3.fa.s;
    }, set s(v) {
      ed3.fa.s = Math.max(0.1, Math.min(5, v));
    }, get dy() {
      return ed3.fa.dy;
    }, set dy(v) {
      ed3.fa.dy = v;
    } };
    let used = true;
    if (c && e.code === "KeyZ") ed3Undo(e.shiftKey);
    else if (c && e.code === "KeyY") ed3Undo(true);
    else if (c && e.code === "KeyD") ed3Dup();
    else if (ed3.tool === "ri" && (e.code === "Enter" || e.code === "NumpadEnter") && ed3.riNu) riTerminar();
    else if (ed3.tool === "ri" && e.code === "Escape" && ed3.riNu) ed3.riNu = null, ed3.riN = null, riNodos(), ed3Ui();
    else if (ed3.tool === "ri" && (e.code === "Delete" || e.code === "Backspace")) riQuitarNodo();
    else if (e.code === "Delete" || e.code === "Backspace") ed3Borrar();
    else if (e.code === "KeyQ") ch((q) => q.ry += 0.0873);
    else if (e.code === "KeyE") ch((q) => q.ry -= 0.0873);
    else if (e.code === "PageUp") ch((q) => q.k !== "r" && (q.dy = (q.dy || 0) + 0.1));
    else if (e.code === "PageDown") ch((q) => q.k !== "r" && (q.dy = (q.dy || 0) - 0.1));
    else if (e.key === "+") ch((q) => q.s *= 1.05);
    else if (e.key === "-") ch((q) => q.s /= 1.05);
    else if (e.code === "Escape") ed3.tool !== "sel" ? ed3Tool("sel") : ed3.sel != null ? (ed3.sel = null, ed3SelBox(), ed3Ui()) : 0;
    else if (!c && /^(Key[WASD]|Arrow|Shift)/.test(e.code)) ed3.wm[e.code] = 1;
    else used = false;
    if (used) e.preventDefault(), e.stopImmediatePropagation();
  }
  function ed3Dup() {
    const t = ed3.items.find((q) => q.i === ed3.sel);
    t && ed3Do(() => {
      const n = { ...t, i: ed3.nid++, x: t.x + Math.max(1, ed3Dim(t)[0]) };
      ed3In(n.x, n.z) || (n.x = t.x);
      ed3.items.push(n);
      ed3.sel = n.i;
    });
  }
  function ed3Borrar() {
    ed3.sel != null && ed3Do(() => {
      ed3.items = ed3.items.filter((q) => q.i !== ed3.sel);
      ed3.sel = null;
    });
  }
  // ---- panel
  ed3.mz = new Set();
  // cuánto sale de cada uno en la mezcla: 0,3 poco · 1 normal · 3 mucho
  ed3.mzp = {};
  ed3.mezcla = false;
  ed3.br = { que: "piedras", radio: 6, dens: 12, min: 0.3, max: 1.5, hund: 0.3, vari: 1, evitar: true, colMin: 0.5 };
  ed3.bo = { que: "todo", radio: 6, auto: true };
  ed3.lnA = null;
  ed3.al = { lado: "der", dist: 2, paso: 10, desde: 0, hasta: 100, giro: 0, azar: false };
  var ED3_VERDE = ["arboles", "arbustos", "pastos", "lejos"];
  function ed3Tool(t) {
    if (ed3.riNu && t !== "ri") riTerminar();
    // Vegetación y Piedras son la misma brocha con distinta carga
    if (t === "ve" || t === "br") {
      const u = ed3.br, ant = u.que;
      ed3.brG = ed3.brG || { veg: { radio: 7, dens: 25, min: 0.8, max: 1.25 }, piedras: { radio: 6, dens: 12, min: 0.3, max: 1.5 }, obj: { radio: 10, dens: 1, min: 0.9, max: 1.1 } };
      const q = t === "ve" ? "veg" : ant === "obj" ? "obj" : "piedras";
      ed3BrQue(q);
      t = "br";
    } else ed3.mezcla = ed3.tool === "br" ? false : ed3.mezcla;
    ed3.tool = t;
    // en Camino la biblioteca arranca mostrando lo que va al borde
    if (t === "al" && !ed3.fc) ed3.fc = "borde", ed3.fcA = true;
    else if (t !== "al" && ed3.fcA) ed3.fc === "borde" && (ed3.fc = ""), ed3.fcA = false;
    ed3.lnA = null;
    ed3.guia && (ed3.guia.visible = false);
    if (ed3.oc) {
      const left = ed3Bru() ? null : MOUSE.PAN;
      ed3.oc.mouseButtons = { LEFT: left, MIDDLE: MOUSE.DOLLY, RIGHT: MOUSE.ROTATE };
      ed3.oc.touches = { ONE: ed3Bru() ? null : TOUCH.PAN, TWO: TOUCH.DOLLY_ROTATE };
    }
    ed3.ring && (ed3.ring.visible = false);
    riNodos();
    ed3Fantasma(null);
    ed3Ui();
  }
  /** Cambia la carga de la brocha: cada una recuerda su tamaño, densidad y modo. */
  function ed3BrQue(q) {
    const u = ed3.br, G = ed3.brG, K = ["radio", "dens", "min", "max"];
    if (u.que !== q) {
      for (const k of K) G[u.que][k] = u[k];
      G[u.que].mez = ed3.mezcla, G[u.que].ref = ed3.ref;
      Object.assign(u, Object.fromEntries(K.map((k) => [k, G[q][k]])), { que: q });
      ed3.mezcla = !!G[q].mez;
      if (G[q].ref) ed3.ref = G[q].ref;
    } else if (ed3.tool !== "br") ed3.mezcla = !!G[q].mez;
    // que siempre haya algo elegido para empezar a pintar
    const c = ed3.ref && (ED3_VEG[ed3.ref] || ed3.lib.has(ed3.ref)) ? ed3CatDe(ed3.ref) : "", ve = ED3_VERDE.includes(c);
    if (q === "veg" && !ve) ed3.ref = ed3.lib.has("v_pasto_verde") ? "v_pasto_verde" : "_arbusto";
    if (q === "obj" && (!c || ve)) ed3.ref = ed3.lib.has("v_roca") ? "v_roca" : ed3.ref;
    if (ed3.fc && ED3_VERDE.includes(ed3.fc) !== (q === "veg")) ed3.fc = "";
  }
  function ed3Count() {
    const e = document.getElementById("ed3cnt");
    if (!e) return;
    const r = ed3.items.filter((t) => t.k === "r").length, o = ed3.items.length - r;
    let tr = r * 20;
    for (const t of ed3.items) if (t.k === "o") {
      const l = ed3.lib.get(t.ref);
      tr += l.cap ? Math.min(l.cap, l.tris) : l.tris;
    } else if (t.k === "v") tr += 15;
    for (const q of prObjetos()) tr += q.tris;
    e.textContent = o + " objetos · " + r + " piedras · " + (tr > 1e3 ? Math.round(tr / 1e3) + " mil" : tr) + " triángulos" + (tr > 15e5 ? " ⚠ pesado: puede bajar la fluidez en RBR" : "");
    e.style.color = tr > 15e5 ? "var(--warn,#ffa24c)" : "";
  }
  function ed3Ui() {
    const box = document.getElementById("ed3body");
    if (!box || !ed3.on) return;
    document.querySelectorAll("#ed3tabs button").forEach((b) => b.classList.toggle("on", b.dataset.t === (ed3.tool === "br" && ed3.br.que === "veg" ? "ve" : ed3.tool)));
    document.getElementById("ed3undo").disabled = !ed3.undo.length;
    document.getElementById("ed3redo").disabled = !ed3.redo.length;
    const E = (t, p = {}, ...c) => {
      const e = document.createElement(t);
      for (const k in p) k === "style" ? e.style.cssText = p[k] : k in e ? e[k] = p[k] : e.setAttribute(k, p[k]);
      e.append(...c.filter((q) => q != null && q !== false));
      return e;
    };
    const num = (lab, o, k, min, max, step, un, cb) => {
      const v = E("output", { textContent: +(+o[k]).toFixed(2) + un }), i = E("input", { type: "range", min, max, step, value: o[k], "aria-label": lab });
      i.oninput = () => {
        o[k] = +i.value;
        v.textContent = +(+o[k]).toFixed(2) + un;
        cb && cb(false);
      };
      i.onchange = () => cb && cb(true);
      return E("label", { className: "ed3r" }, E("span", { textContent: lab }), i, v);
    };
    const sel = (lab, L, v, cb) => {
      const s = E("select", { "aria-label": lab }, ...L.map(([a, b]) => E("option", { value: a, textContent: b })));
      s.value = v;
      s.onchange = () => cb(s.value);
      return E("label", { className: "ed3r" }, E("span", { textContent: lab }), s);
    };
    const auNum = (lab, k, min, max, step, un) => {
      const o = { v: ed3.au[k] };
      return num(lab, o, "v", min, max, step, un, (fin) => fin && auCambia(k, o.v));
    };
    const chk = (lab, o, k, cb) => {
      const i = E("input", { type: "checkbox", checked: o[k] });
      i.onchange = () => cb ? cb(i.checked) : (o[k] = i.checked, ed3Ui());
      return E("label", { className: "ed3c" }, i, lab);
    };
    const btn = (t, f, c = "btn small", dis) => E("button", { className: c, textContent: t, onclick: f, disabled: !!dis });
    const hint = (t) => E("div", { className: "hint", textContent: t });
    const H = (t) => E("h4", { textContent: t });
    const pick = (acc, mult, fn) => {
      const i = E("input", { type: "file", accept: acc, multiple: mult });
      i.onchange = async () => {
        if (!i.files.length) return;
        ed3Msg("Cargando…");
        try {
          await fn([...i.files]);
        } catch (e) {
          console.error(e);
          ed3Msg("⚠ " + (e.message || e));
        }
        ed3Ui();
      };
      i.click();
    };
    const upd = async (st, o) => ed3Put(st, ed3Clean(o));
    const nom = (o, st) => {
      const i = E("input", { type: "text", value: o.nombre, "aria-label": "Nombre" });
      i.onchange = () => (o.nombre = i.value.trim() || o.nombre, upd(st, o), ed3Ui());
      return E("label", { className: "ed3r" }, E("span", { textContent: "Nombre" }), i);
    };
    const lib = (veg) => {
      const mz = veg && ed3.mezcla, S2 = ed3.mz, act = (id) => mz ? S2.has(id) : ed3.ref === id, C2 = [];
      const toca = (id, c) => () => {
        ed3.ref = id;
        if (mz) S2.has(id) ? S2.delete(id) : S2.add(id);
        else if (veg === true) {
          const q = ED3_CATS.find((e) => e[0] === c);
          const o = ed3.lib.get(id), k = o && o.dens ? id : c;
          if (ed3.bc !== k) ed3.br.dens = o && o.dens || q[2], ed3.br.radio = o && o.pincel || q[3];
          ed3.bc = k;
        }
        ed3Ui();
      };
      const G2 = {};
      for (const id in ED3_VEG) (G2[id === "_arbol" ? "arboles" : "arbustos"] ||= []).push([id, ED3_VEG[id].nombre, null]);
      for (const o of ed3.lib.values()) (G2[ed3Cat(o)] ||= []).push([o.id, o.nombre, o.thumb]);
      const cats = veg === true ? ED3_CATS.filter((c) => ED3_VERDE.includes(c[0]) === (ed3.br.que === "veg")) : ED3_CATS;
      for (const [c, n] of cats) {
        if (!G2[c] || ed3.fc && ed3.fc !== c) continue;
        const g = E("div", { className: "ed3g" });
        // los simples (cono) van al final
        for (const [id, nom2, th] of G2[c].sort((a, b) => (a[2] ? 0 : 1) - (b[2] ? 0 : 1))) g.append(E("button", { className: act(id) ? "on" : "", title: nom2, onclick: toca(id, c) }, th ? E("img", { src: th, alt: "", loading: "lazy" }) : E("i", { textContent: id === "_arbol" ? "🌲" : "🌿" }), E("span", { textContent: nom2 })));
        const ids = G2[c].filter((q) => q[2]).map((q) => q[0]), to = ids.length && ids.every((id) => S2.has(id));
        C2.push(H(n), mz && ids.length > 1 && E("div", { className: "ed3b" }, btn(to ? "Desmarcar todos" : "Marcar todos", () => {
          for (const id of ids) to ? S2.delete(id) : S2.add(id);
          if (veg === true && !to && S2.size === ids.length) {
            const q = ED3_CATS.find((e) => e[0] === c);
            ed3.br.dens = q[2], ed3.br.radio = q[3];
          }
          ed3Ui();
        })), g);
      }
      const mixs = E("div", { className: "ed3b" }, ...ED3_MIX.filter(([n]) => veg !== true || n === "Pedregal" === (ed3.br.que === "obj")).map(([n, d, r, L]) => btn(n, () => {
        ed3.mezcla = true;
        ed3.mz = new Set(L.filter((id) => ed3.lib.has(id)));
        ed3.mzp = {};
        if (veg === true) ed3.br.dens = d, ed3.br.radio = r;
        ed3Ui();
      })));
      // lo marcado, con cuánto sale de cada uno
      const N3 = [[0.3, "Poco"], [1, "Normal"], [3, "Mucho"]], marc = mz && S2.size ? E("div", { className: "ed3m" }, ...[...S2].filter((id) => ED3_VEG[id] || ed3.lib.has(id)).map((id) => {
        const o = ed3.lib.get(id), n = o ? o.nombre : ED3_VEG[id].nombre, s = E("select", { "aria-label": "Cantidad de " + n }, ...N3.map(([a, b]) => E("option", { value: a, textContent: b })));
        s.value = ed3.mzp[id] ?? 1;
        s.onchange = () => ed3.mzp[id] = +s.value;
        return E("div", {}, o && o.thumb ? E("img", { src: o.thumb, alt: "" }) : E("i", { textContent: "🌿" }), E("span", { textContent: n }), s, E("button", { textContent: "✕", title: "Quitar " + n, onclick: () => (S2.delete(id), ed3Ui()) }));
      })) : null;
      if (veg === true) return [E("div", { className: "ed3s" }, ...[[false, "Un solo tipo"], [true, "Varios al azar"]].map(([v, t]) => E("button", { textContent: t, className: mz === v ? "on" : "", onclick: () => {
        if (v && !S2.size && ed3.ref) S2.add(ed3.ref);
        ed3.mezcla = v;
        ed3Ui();
      } }))), hint(mz ? S2.size ? "Se reparten al azar entre los marcados, con giro y tamaño distintos. Tocá abajo para marcar o desmarcar." : "Marcá abajo los que querés mezclar, o elegí una mezcla armada." : "Pintando: " + (ed3.lib.get(ed3.ref)?.nombre || ED3_VEG[ed3.ref]?.nombre || "elegí uno abajo") + "."), mz && mixs, mz && marc, sel("Mostrar", [["", "Todo"], ...cats.map((c) => [c[0], c[1]])], ed3.fc || "", (v) => (ed3.fc = v, ed3Ui())), ...C2.filter(Boolean), ...mz ? [] : ficha()];
      return [H("Biblioteca de objetos"), btn("＋ Cargar objeto 3D", () => pick(SUPPORTED_EXT.map((e) => "." + e).concat([".mtl", ".bin", ".png", ".jpg", ".jpeg"]).join(","), true, async (f) => {
        const o = await ed3AddObj(f);
        ed3.ref = o.id;
        ed3Msg("Cargado: " + o.nombre + ". Revisá el tamaño" + (o.avisos.length ? ". ⚠ " + o.avisos.join(" ") : "."));
      }), "btn small primary"), veg && chk("Mezclar varios", ed3, "mezcla"), mz && hint(S2.size ? "Marcados: " + S2.size + ". Se reparten al azar, con más pasto que árboles. Tocá para marcar o desmarcar." : "Tocá los objetos que querés mezclar o elegí una mezcla armada."), mz && mixs, sel("Mostrar", [["", "Todo"], ...ED3_CATS.map((c) => [c[0], c[1]])], ed3.fc || "", (v) => (ed3.fc = v, ed3Ui())), ...C2, ...mz ? [] : ficha()];
    };
    const ficha = () => {
      const o = ed3.lib.get(ed3.ref);
      if (!o) return [];
      const dm = o.dim.map((q) => q * o.esc), a = E("input", { type: "number", min: 0.01, step: 0.1, value: +dm[1].toFixed(2), "aria-label": "Alto en metros" });
      a.onchange = () => {
        const v = +a.value;
        if (v > 0) o.esc = v / o.dim[1], upd("lib", o), ed3Sync(), ed3Ui();
      };
      const n = ed3.items.filter((t) => t.ref === o.id).length;
      return [H("Ficha: " + o.nombre), nom(o, "lib"), E("label", { className: "ed3r" }, E("span", { textContent: "Alto real (m)" }), a), hint("Medidas: " + dm.map((q) => q.toFixed(2)).join(" × ") + " m (ancho × alto × largo) · " + Math.round(o.tris).toLocaleString() + " triángulos"), sel("Colisión", ED3_COLS, o.col, (v) => (o.col = v, upd("lib", o), ed3Ui())), (o.col === "arbol" || o.col === "poste") && num("Radio tronco", o, "radio", 0.05, 1.5, 0.05, " m", (f) => f && upd("lib", o)), sel("Triángulos en RBR", [[0, "Todos"], [2e4, "20 000"], [8e3, "8 000"], [3e3, "3 000"], [1e3, "1 000"], [300, "300"]], o.cap, (v) => (o.cap = +v, upd("lib", o), ed3Count())), o.tris > 8e3 && !o.cap && hint("⚠ Modelo pesado: elegí una versión más liviana para RBR."), E("div", { className: "ed3b" }, btn("Enderezar (90°)", async () => (await ed3Tumbar(o), upd("lib", o), ed3Sync(), ed3Ui())), btn("Eliminar de la biblioteca", () => {
        if (ed3.delId !== o.id) return ed3.delId = o.id, ed3Msg("Tocá de nuevo para eliminarlo" + (n ? " (también se quitan " + n + " colocados y no se puede deshacer)" : "") + ".");
        ed3Free(o);
        ed3.items = ed3.items.filter((t) => t.ref !== o.id);
        ed3.lib.delete(o.id);
        if (ED3_PRE.some((p) => p.id === o.id)) try {
          localStorage.setItem("rbrte.preNo", JSON.stringify([...new Set(JSON.parse(localStorage.getItem("rbrte.preNo") || "[]")).add(o.id)]));
        } catch {
        }
        ed3Del("lib", o.id);
        ed3.ref = null;
        ed3.sel = null;
        ed3.undo = [];
        ed3.redo = [];
        ed3Sync();
        ed3Save();
        ed3Ui();
      }))];
    };
    const C = [];
    if (ed3.tool === "sel") {
      const t = ed3.items.find((q) => q.i === ed3.sel);
      if (!t) C.push(hint("Tocá un objeto para seleccionarlo y arrastralo para moverlo."), hint("Cámara: arrastrar = desplazar · botón derecho = girar · rueda = acercar · W A S D = moverse."), btn("＋ Insertar objeto", () => ed3Tool("ins"), "btn small primary"));
      else {
        const a0 = ed3Snap(), done = (f) => f ? ed3Commit(ed3.p0 || a0) || (ed3.p0 = null) : (ed3.p0 = ed3.p0 || a0, ed3Sync()), G2 = { g: ((t.ry * 180 / Math.PI) % 360 + 360) % 360 };
        C.push(H(t.k === "r" ? "Piedra" : t.k === "v" ? ED3_VEG[t.ref].nombre : ed3.lib.get(t.ref).nombre), num("Giro", G2, "g", 0, 360, 1, "°", (f) => (t.ry = G2.g * Math.PI / 180, done(f))), num(t.k === "r" ? "Radio" : "Escala", t, "s", 0.1, t.k === "r" ? 4 : 5, 0.05, t.k === "r" ? " m" : "×", done), t.k === "r" ? num("Enterrada", t, "sk", 0, 0.8, 0.05, "", done) : num("Altura", t, "dy", -5, 10, 0.05, " m", done), E("div", { className: "ed3b" }, btn("Duplicar", ed3Dup), btn("Borrar", ed3Borrar), btn("Listo", () => (ed3.sel = null, ed3SelBox(), ed3Ui()))), hint("Teclas: Q/E girar · +/− escala · RePág/AvPág altura · Ctrl+D duplicar · Supr borrar · Ctrl+Z deshacer"));
      }
    } else if (ed3.tool === "ins") C.push(hint(ed3.ref ? "El objeto acompaña al cursor: tocá el terreno para dejarlo ahí. Q/E lo giran, +/− cambian el tamaño y RePág/AvPág la altura." : "Elegí un objeto y tocá el terreno para colocarlo."), ...lib());
    else if (ed3.tool === "br") {
      const u = ed3.br;
      const LB = u.que === "piedras" ? [] : lib(true);
      // primero qué se pinta (un tipo o varios) y después las medidas
      if (u.que === "veg" && ed3.world.__esc && ed3.world.v2 && ed3.world.v2.trees) {
        const a = ed3.au;
        C.push(H("Árboles según la foto"), chk("Ubicarlos automáticamente", a, "arb", (v) => auCambia("arb", v)));
        if (a.arb) C.push(sel("Especies", Object.entries(AU_ESP).map(([k, q]) => [k, q[0]]), a.esp, (v) => auCambia("esp", v)), auNum("Hasta", "dist", 30, 400, 10, " m"), hint(auArb().length + " árboles donde la foto muestra copas, con su tamaño. Más allá quedan los del generador. Se mueven y borran como cualquier objeto; cambiar especies o distancia los vuelve a armar."));
      }
      u.que === "veg" ? C.push(H("Brocha de vegetación"), ...LB.splice(0, 2)) : C.push(sel("Brocha de", [["piedras", "Piedras"], ["obj", "Rocas y objetos de la biblioteca"]], u.que, (v) => (ed3BrQue(v), ed3Ui())));
      C.push(num("Radio", u, "radio", 1, ED3_RMAX, 0.5, " m"));
      C.push(num("Densidad", u, "dens", 0.2, 60, 0.2, " /100 m²"), num("Tamaño mínimo", u, "min", 0.1, 5, 0.1, u.que === "piedras" ? " m" : "×", () => u.max = Math.max(u.max, u.min)), num("Tamaño máximo", u, "max", 0.1, 6, 0.1, u.que === "piedras" ? " m" : "×", () => u.min = Math.min(u.min, u.max)));
      if (u.que === "piedras") C.push(num("Enterradas", u, "hund", 0, 0.7, 0.05, ""), num("Variación", u, "vari", 0, 1, 0.1, ""), num("Chocan desde", u, "colMin", 0.1, 6, 0.1, " m"));
      C.push(chk("No pintar sobre el camino", u, "evitar"), hint(u.que === "piedras" ? "Las piedras más chicas que «Chocan desde» son decorativas. La textura se elige en la pestaña Texturas." : "Arrastrá con el botón izquierdo sobre el terreno para pintar."));
      if (u.que !== "piedras") C.push(...LB);
      C.push(hint("Botón izquierdo = pintar · rueda = tamaño de la brocha · Ctrl + rueda = acercar · derecho = girar · W A S D = moverse."));
    } else if (ed3.tool === "pa") {
      const u = ed3.pa, q = u.o === "quita";
      C.push(H("Paredones de roca"), sel("Acción", [["pinta", "Pintar roca"], ["quita", "Quitar roca"]], u.o, (v) => (u.o = v, ed3Ui())));
      if (!q) C.push(sel("Forma", Object.entries(PR_FORMAS), u.f, (v) => u.f = v));
      C.push(num("Radio", u, "radio", 1.5, ED3_RMAX, 0.5, " m"));
      if (!q) C.push(num("Altura", u, "h", 1, 20, 0.5, " m"), sel("Bloques", [["chicos", "Chicos"], ["medianos", "Medianos"], ["grandes", "Grandes"]], u.b, (v) => u.b = v), num("Grietas", u, "g", 0, 1, 0.05, ""), chk("Matas en las repisas", u, "m"), chk("Sacar árboles y piedras de abajo", u, "limpia"));
      C.push(E("div", { id: "ed3pr", style: "color:var(--accent,#4cc2ff);font-size:12px;min-height:16px" }), hint(q ? "Pasá la brocha por la roca que sobra: se corta ahí mismo." : "Arrastrá sobre el terreno: la pared sigue lo que pintás y se apoya en la ladera. Mientras pintás se ve un borrador; al soltar se arma con detalle. No invade la pista."), hint("Botón izquierdo = pintar · rueda = tamaño de la brocha · Ctrl + rueda = acercar · derecho = girar · W A S D = moverse."));
      if (ed3.pr.length) C.push(btn("Quitar todos los pintados", () => ed3Do(() => ed3.pr = [])));
    } else if (ed3.tool === "bo") {
      const u = ed3.bo;
      C.push(sel("Borrar", [["todo", "Todo"], ["piedras", "Piedras"], ["veg", "Árboles y arbustos"], ["obj", "Casas y objetos"]], u.que, (v) => u.que = v), num("Radio", u, "radio", 1, ED3_RMAX, 0.5, " m"), chk("Borrar también lo que generó el mapa", u, "auto"), hint("Pasá la brocha roja por la base de lo que querés quitar. Con Ctrl+Z vuelve."), hint("Botón izquierdo = borrar · rueda = tamaño de la brocha · Ctrl + rueda = acercar · derecho = girar · W A S D = moverse."));
      if (ed3.bor.length) C.push(btn("Recuperar todo lo del mapa", () => (ed3Do(() => ed3.bor = []), ed3Auto(), ed3Ui())));
    } else if (ed3.tool === "re") {
      if (ed3.world.__riSucio) C.push(btn("🌊 Actualizar el río", riActualizar, "btn small primary"), hint("El relieve cambió cerca del río. Seguí esculpiendo tranquilo y actualizalo al final."));
      const u = ed3.re, sb = u.o === "s" || u.o === "b", er = u.o === "e", ro = ED3_ROCAS.has(u.f);
      // cada erosión arranca con su medida; al salir vuelven las de antes
      const eros = (o) => {
        if (o === "o") u.g0 = u.g0 || [u.h, u.radio], [u.h, u.radio] = [0.05, ed3.world.road ? Math.ceil(ed3.world.road.halfWidth * 1.6) : 6];
        else if (o === "e") u.g0 = u.g0 || [u.h, u.radio], [u.radio, u.h] = ED3_EROS[u.e].slice(2);
        else if (u.g0) [u.h, u.radio] = u.g0, u.g0 = null;
      };
      C.push(sel("Acción", [["s", "Subir"], ["b", "Bajar / excavar"], ["e", "Erosión por agua"], ["o", "Ondulado de ripio (serrucho)"], ["a", "Aplanar"], ["u", "Suavizar"], ["f", "Rocas según la foto"]], u.o, (v) => (eros(u.o = v), ed3Ui())));
      if (u.o === "f") {
        const f = ed3.fo, SO = [[-1, "Automático"], [0, "Norte"], [45, "Noreste"], [90, "Este"], [135, "Sudeste"], [180, "Sur"], [225, "Sudoeste"], [270, "Oeste"], [315, "Noroeste"]];
        C.push(sel("Color de la roca", [["gris", "Gris"], ["roja", "Rojiza o marrón (como la tierra)"]], f.tipo, (v) => f.tipo = v), num("Cuánto detecta", f, "sens", 0, 1, 0.05, ""), num("Altura", f, "h", 0.2, 10, 0.1, " m"), num("Hasta", f, "dist", 15, RF_MAX, 5, " m del camino"), num("Textura de roca", f, "tex", 0, 1, 0.05, ""), sel("El sol viene del", SO, f.sol, (v) => f.sol = +v), E("div", { className: "ed3b" }, btn(ed3.foT ? "Buscando…" : rfHay() ? "Volver a generar" : "🪨 Generar rocas", rfGenerar, "btn small primary", !!ed3.foT), rfHay() && !ed3.foT && btn("Quitar todas", rfQuitar)), hint("Busca en la foto satelital las zonas con roca y les da volumen según sus luces y sombras. No toca la pista. Si las rocas quedan hundidas en vez de salidas, cambiá de dónde viene el sol."));
        if (rfHay()) C.push(H("Quitar las que sobren"), num("Radio", u, "radio", 1, ED3_RMAX, 0.5, " m"), hint("Pasá la brocha sobre lo que no era roca (una huella, una sombra): vuelve al terreno original. Lo que esculpiste vos no cambia."));
        else C.push(hint("Después de generar vas a poder borrar con la brocha las que sobren."));
      } else if (u.o === "o") {
        C.push(sel("Hacer", [["p", "Ondas en la pista"], ["a", "Ondas en pista y banquina"], ["q", "Quitar las ondas"]], u.od, (v) => (u.od = v, ed3Ui())), num("Radio", u, "radio", 1, ED3_RMAX, 0.5, " m"));
        if (u.od !== "q") C.push(num("Altura", u, "h", 0.01, 0.2, 0.01, " m"), num("Separación", u, "ol", 0.4, 5, 0.1, " m"), num("Irregularidad", u, "oi", 0, 1, 0.05, ""));
        C.push(hint(u.od === "q" ? "Pasá la brocha por el camino: las ondas desaparecen y lo demás no cambia." : "Pasá la brocha por el camino: las crestas salen cruzadas a la pista. La altura va de valle a cresta y la separación, de cresta a cresta. Otra pasada no suma; si cambiás la separación, vale la última."), hint("Rueda = tamaño · Ctrl + rueda = acercar · derecho = girar · Ctrl+Z deshace."));
      } else {
      C.push(sel("Mueve", [["t", "Solo el terreno"], ["p", "La pista (todo el ancho)"], ["a", "Terreno y pista juntos"]], u.d, (v) => (u.d = v, ed3Ui())));
      if (sb) C.push(sel("Forma", Object.entries(ED3_FORMAS), u.f, (v) => {
        // las rocas que asoman son bajas y van sobre la pista
        if (v === "aflora") u.h0 = u.f === v ? u.h0 : u.h, u.h = 0.15, u.d === "t" && (u.d = "p"), u.radio = Math.min(u.radio, 4), u.o = "s";
        else if (u.f === "aflora") u.h = u.h0 || 2;
        u.f = v, ed3Ui();
      }), u.f === "aflora" ? num("Altura", u, "h", 0.03, 0.6, 0.01, " m") : num(u.o === "s" ? "Altura" : "Profundidad", u, "h", 0.1, 25, 0.1, " m"));
      if (er) C.push(sel("Forma", Object.entries(ED3_EROS).map(([k, q]) => [k, q[0]]), u.e, (v) => (u.e = v, eros("e"), ed3Ui())), num(ED3_EROS[u.e][1] === "s" ? "Altura" : "Profundidad", u, "h", 0.05, u.e === "surcos" ? 1.5 : 25, 0.05, " m"));
      C.push(num("Radio", u, "radio", 1, ED3_RMAX, 0.5, " m"));
      if (er) C.push(chk("Pintar tierra erosionada", u, "lava"));
      if (u.o === "s" && ro) C.push(chk("Pintar textura de roca", u, "roca"));
      C.push(hint(er ? ED3_EROS[u.e][4] : sb && /escalon|terrazas/.test(u.f) ? "Arrastrá: el desnivel queda a la derecha del trazo, y a la izquierda el suelo no cambia." : u.f === "aflora" && sb ? "Lajas irregulares que sobresalen del suelo, con su textura. «La pista» = solo sobre el camino; «Terreno y pista juntos» = también en la banquina. Pasá la brocha de a poco: más de 20 cm frena el auto." : { t: "El nivel de la pista no cambia: el relieve empieza en la banquina.", p: er || ED3_TRAZO.has(u.f) ? "Se marca solo sobre el camino, sin tocar los costados." : "La pista sube o baja pareja en todo su ancho, con taludes a los costados. Sirve para lomos, saltos y vados.", a: "Mueve todo lo que toca la brocha, incluida la pista." }[u.d]), hint(u.o === "a" ? "Lleva todo a la altura del punto donde empezás." : ro && sb && !ED3_FIJAS.has(u.f) ? "Un clic = una roca. Arrastrando, cada golpe deja una distinta." : "Dentro de un mismo trazo la altura no se acumula; para subir más, pasá otra vez."), hint("Rueda = tamaño · Ctrl + rueda = acercar · derecho = girar · Ctrl+Z deshace."));
      }
    } else if (ed3.tool === "pi") {
      cmMinis();
      if (ed3.world.__esc) {
        const u = ed3.au;
        C.push(H("Terreno según la foto"), chk("Texturas automáticas", u, "tex", (v) => auCambia("tex", v)));
        const cs = chk("Rocas en los costados con desnivel", u, "cos", (v) => auCambia("cos", v)), csn = u.cos ? [auNum("Desde", "cosP", 10, 60, 1, "° de pendiente"), auNum("Hasta", "cosD", 3, 18, 1, " m del camino")] : [];
        if (u.tex) C.push(sel("Pasto cerca", [["gramilla", "Gramilla corta"], ["foto", "Gramilla con hojas (foto)"]], u.pasto || "gramilla", (v) => auCambia("pasto", v)), auNum("Fina hasta", "cerca", 5, 40, 1, " m"), auNum("Media hasta", "media", 25, 150, 5, " m"), auNum("Color de la foto", "tinte", 0, 1, 0.05, ""), hint("Elige pasto, tierra, monte o roca según la foto y usa tres tamaños de textura: fina cerca del camino, media después y grande a lo lejos. Lo que pintes a mano queda encima; «Quitar pintura» vuelve a esto."));
        C.push(cs, ...csn);
      }
      if (ed3.world.ground && ed3.world.__te) C.push(chk("Foto satelital fina", ed3.fi, "on", fiPrende), Object.assign(hint(ed3.fi.msg), { id: "ed3fi" }));
      if (ed3.fi.on && ed3.world.ground && ed3.world.__te) C.push(chk("Foto fina también en RBR (exportación más pesada)", ed3.fi, "rbr", (v) => {
        try {
          localStorage.setItem("rbrte.fotofinaRbr", v ? "si" : "no");
        } catch {
        }
      }));
      const gp = E("div", { className: "ed3g" }), bp = (id, n, im) => gp.append(E("button", { className: (ed3.pista || "") === id ? "on" : "", title: n, onclick: () => (ed3Do(() => ed3.pista = id || null), ed3Ground(), ed3Ui()) }, im ? E("img", { src: im, alt: "" }) : E("i", { textContent: id ? "…" : "🛰" }), E("span", { textContent: cmCorto(n) })));
      bp("", "Original");
      for (const k in CM) bp(k, CM[k].nombre, ed3.cmMini && ed3.cmMini[k]);
      const u = ed3.pi, g = E("div", { className: "ed3g" }), b1 = (id, n, im) => g.append(E("button", { className: u.q === id ? "on" : "", title: n, onclick: () => (u.q = id, ed3Ui(), CM[id] && ed3.world.road && cmTiras(id, 1024, ed3.world.road.halfWidth)) }, im ? E("img", { src: im, alt: "" }) : E("i", { textContent: id === "baches" ? "🕳" : id === "borrar" ? "🧽" : "…" }), E("span", { textContent: cmCorto(n) })));
      for (const k in CM) b1(k, CM[k].nombre, ed3.cmMini && ed3.cmMini[k]);
      for (const k in ED3_PAL) b1(k, ED3_PAL[k].nombre, ed3.mini && ed3.mini[k]);
      b1("baches", "Baches");
      for (const t of ed3.tex.values()) b1(t.id, t.nombre, t.thumb);
      b1("borrar", "Quitar pintura");
      C.push(H("Pista de todo el tramo"), gp, H("Pintar encima con otra textura"), sel("Pinta", [["p", "Solo la pista"], ["t", "Solo el terreno"], ["a", "Todo"]], u.d, (v) => u.d = v), num("Radio", u, "radio", 1, ED3_RMAX, 0.5, " m"), u.q === "baches" ? num("Cantidad", u, "dens", 0.1, 1, 0.05, "") : num("Intensidad", u, "op", 0.05, 1, 0.05, ""), H("Textura"), g, CM[u.q] && hint("Los tipos de pista se pintan solo sobre el camino y siguen su dirección, con las líneas en su lugar."), hint(u.q === "baches" ? "Hace pozos de verdad, de hasta 11 cm. En el camino toman el color de la pista de todo el tramo, más oscuro y con piedras más grandes; en el campo quedan con barro." : "Las tuyas se cargan en la pestaña Texturas y aparecen acá. Cada una lleva su agarre."), hint("Rueda = tamaño · Ctrl + rueda = acercar · derecho = girar · Ctrl+Z deshace."));
    } else if (ed3.tool === "al") {
      const u = ed3.al, o = ed3.lib.get(ed3.ref);
      C.push(btn("🏁 Armar largada y llegada", ed3Largada, "btn small primary"), H("Entre dos puntos"), hint(!ed3.ref ? "Elegí un objeto de la biblioteca, abajo." : ed3.lnA ? "Ahora tocá dónde termina." : "Tocá al costado del camino dónde empieza «" + (o ? o.nombre : "el objeto") + "» y después dónde termina. " + (o && o.linea ? "Se arma seguido, con las curvas y la pendiente." : "Se repite cada " + u.paso + " m.")));
      ed3.lnA && C.push(btn("Cancelar", () => (ed3.lnA = null, ed3Guia(), ed3Ui())));
      C.push(...lib("al"), H("O por porcentaje del tramo"), sel("Lado", [["der", "Derecho"], ["izq", "Izquierdo"], ["ambos", "Ambos"]], u.lado, (v) => u.lado = v), num("Al borde", u, "dist", 0, 20, 0.25, " m"), num("Cada", u, "paso", 0.5, 100, 0.5, " m"), num("Desde", u, "desde", 0, 100, 1, " %"), num("Hasta", u, "hasta", 0, 100, 1, " %"), num("Giro", u, "giro", 0, 360, 5, "°"), chk("Giro al azar", u, "azar"), btn("Colocar a lo largo del camino", ed3Along, "btn small primary"));
    } else if (ed3.tool === "ri") {
      const R = riSel(), N = ed3.riNu;
      C.push(H("Ríos y arroyos"));
      if (ed3.world.__riSucio) C.push(btn("🌊 Actualizar el río", riActualizar, "btn small primary"), hint("El relieve cambió cerca del río: el cauce y el agua todavía son los de antes."));
      if (N) C.push(hint(N.p.length ? "Seguí tocando el terreno para agregar nodos (" + N.p.length + "). Podés arrastrar los que ya pusiste." : "Tocá el terreno donde empieza el río y seguí marcando su recorrido."), E("div", { className: "ed3b" }, btn("Terminar río (Enter)", riTerminar, "btn small primary", N.p.length < 2), btn("Cancelar", () => (ed3.riNu = null, ed3.riN = null, riNodos(), ed3Ui()))));
      else C.push(btn("＋ Dibujar un río", riNuevo, "btn small primary"));
      if (!N && ed3.rio.length) C.push(sel("Río", [["", "— elegí uno —"], ...ed3.rio.map((q, i) => [q.i, "Río " + (i + 1)])], ed3.riS || "", (v) => (ed3.riS = v || null, ed3.riN = null, riNodos(), ed3Ui())));
      if (!N && !R) C.push(hint(ed3.rio.length ? "Elegí un río de la lista o tocándolo en el terreno." : "Se dibuja con nodos, como el camino. Al terminar talla el cauce, pinta el lecho, pone el agua y reparte piedras. El agua corre sola de lo alto a lo bajo."));
      if (!N && R) {
        const u = riDe(R), q = u.rq, pon = (fn) => ed3Do(() => (fn(R), ed3.riU = { ...riDe(R), p: void 0 }, riCambio(R))), nu = (n, k, a, b, p, un = " m") => num(n, u, k, a, b, p, un, (f) => f && pon((r) => r[k] = u[k])), nq = (n, k, a, b, p, un = " m") => num(n, q, k, a, b, p, un, (f) => f && pon((r) => r.rq = { ...q })), li = (n, L, k) => sel(n, L, u[k], (v) => pon((r) => r[k] = v));
        const nd = ed3.riN != null && R.p[ed3.riN];
        if (nd) {
          const o = { a: +(u.an * (nd[2] ?? 1)).toFixed(1) };
          C.push(H("Nodo " + (ed3.riN + 1) + " de " + R.p.length), num("Ancho acá", o, "a", 0.5, 60, 0.5, " m", (f) => f && pon((r) => r.p[ed3.riN][2] = +(o.a / u.an).toFixed(3))), btn("Quitar nodo (Supr)", riQuitarNodo));
        }
        C.push(H("Cauce"), nu("Ancho", "an", 1, 60, 0.5), nu("Irregular", "irr", 0, 1, 0.05, ""), nu("Profundidad", "pr", 0.1, 4, 0.1), nu("Ancho de orilla", "ori", 1, 25, 0.5), nu("Hundido", "hun", 0, 4, 0.1), li("Lecho", RI_LECHO, "lecho"), li("Si cruza el camino", [["abajo", "Pasa por debajo"], ["vado", "Vado: el camino baja al agua"]], "cruce"));
        C.push(H("Agua"), li("Color", Object.entries(RI_TONO).map(([k, v]) => [k, v[0]]), "tono"), nu("Opacidad", "op", 0.2, 0.95, 0.05, ""), nu("Espuma", "esp", 0, 1, 0.05, ""), nu("Velocidad", "vel", 0, 4, 0.1, " m/s"));
        const G2 = E("div", { className: "ed3g" }), T2 = [...riTipos(), ...[...ed3.lib.values()].filter((o) => ed3Cat(o) === "tuyos")], act = new Set(q.refs || riTipos().map((o) => o.id)), on = E("input", { type: "checkbox", checked: q.on });
        for (const o of T2) G2.append(E("button", { className: act.has(o.id) ? "on" : "", title: o.nombre, onclick: () => (act.has(o.id) ? act.delete(o.id) : act.add(o.id), pon((r) => r.rq = { ...q, refs: [...act] })) }, o.thumb ? E("img", { src: o.thumb, alt: "" }) : E("i", { textContent: "🪨" }), E("span", { textContent: o.nombre })));
        on.onchange = () => pon((r) => r.rq = { ...q, on: on.checked });
        C.push(H("Piedras al azar"), E("label", { className: "ed3c" }, on, "Repartir piedras de la biblioteca"));
        if (q.on) C.push(sel("Distribución", RI_DIS, q.dis, (v) => pon((r) => r.rq = { ...q, dis: v })), nq("Cantidad", "dens", 0, 40, 1, " /100 m²"), nq("Tamaño mínimo", "min", 0.1, 3, 0.1), nq("Tamaño máximo", "max", 0.2, 6, 0.1), G2, btn("Repartir de nuevo", () => pon((r) => r.rq = { ...q, s: q.s + 1 })), hint(ed3.items.filter((t) => t.rio === R.i).length + " piedras en este río. Si movés una a mano, queda fija donde la dejes."));
        C.push(hint("Arrastrá los nodos para cambiar el recorrido; tocá el río para agregar uno."), btn("Borrar río", () => ed3Do(() => (ed3.rio = ed3.rio.filter((x) => x !== R), ed3.riS = ed3.riN = null, riCambio(null)))));
      }
      C.push(hint("En RBR el agua se mueve, deja ver el fondo y brilla con el sol, pero no refleja el paisaje: el cielo ya va dibujado en la textura."));
    } else if (ed3.tool === "ci") {
      const u = ceDe(), pon = (k, v) => ed3Do(() => ed3.cie = { ...ceDe(), [k]: v }), lis = (k) => (v) => (pon(k, v), ceVista()), nm = (n, k, a, b, p) => num(n, u, k, a, b, p, " m", (f) => f && (pon(k, u[k]), ceVista()));
      C.push(H("Cielo y neblina en RBR"), sel("Nubes", Object.entries(CE_NUB), u.nub, lis("nub")), sel("Neblina", Object.entries(CE_NIE).map(([k, q]) => [k, q[0]]), u.nie, lis("nie")));
      if (u.nie === "medida") C.push(nm("Empieza a", "ini", 0, 1000, 10), nm("Tapa todo a", "fin", 100, 6000, 50));
      if (u.nie !== "no") C.push(sel("Color", [["auto", "Según la hora"], ["azul", "Azulada"], ["gris", "Gris"], ["calida", "Cálida, de polvo"]], u.tono, lis("tono")));
      C.push(nm("Se ve hasta", "vis", 300, 6000, 100), hint("En RBR el cielo depende de la hora que elijas al largar: mañana, mediodía, tarde o nublado. Con «Según la hora» cada una lleva sus nubes. El cielo del editor es solo una idea."), hint("«Se ve hasta» es la distancia de dibujo de RBR: más allá, los cerros se cortan. Si el juego pierde fluidez, bajala y poné neblina que tape antes."));
      C.push(H("Cerros lejanos"), sel("Textura", Object.entries(CE_CER), u.cer, lis("cer")), u.cer && nm("Desde", "desde", 40, 400, 10), hint(u.cer ? "Se pinta sola en lo que está en alto o en pendiente, a partir de esa distancia del camino. Lo que pintes a mano y las laderas de roca quedan encima." : "Pinta los cerros como monte visto de lejos, con las copas y sus sombras."), sel("Plantar con", [["monte", "Monte"], ["bosque", "Bosque"], ["pastizal", "Pastizal"]], u.con, lis("con")), btn("Plantar las crestas a la vista", ceCrestas, "btn small primary"), hint("Busca los bordes de los cerros que se ven desde el camino y los llena de vegetación liviana; en las laderas pone poca."));
    } else if (ed3.tool === "tex") {
      const LP = [["", "— original —"], ...Object.keys(CM).map((k) => [k, CM[k].nombre]), ...[...ed3.tex.values()].map((t) => [t.id, t.nombre])], L = [["", "— original —"]].concat([...ed3.tex.values()].map((t) => [t.id, t.nombre])), ap = (fn) => (ed3Do(fn), ed3Ground(), ed3Sync());
      const pk = async (f) => {
        try {
          await pkGuardar(f);
          ed3.pl = ed3.minis = null;
          ptMinis();
          ptVista();
          ed3Msg(f ? "Paquete cargado. Volvé a generar el tramo para verlo en todo el terreno." : "Paquete quitado.");
        } catch (e) {
          ed3Msg("No se pudo cargar: " + e.message);
        }
        ed3Ui();
      };
      C.push(H("Texturas reales"), hint(PK.mats ? "Paquete cargado: " + PK.info + "." : "Cargá una sola vez el archivo texturas_reales.rbrtex. Queda guardado en este navegador."), btn(PK.mats ? "Quitar paquete" : "Cargar paquete (.rbrtex)", () => PK.mats ? pk(null) : pick(".rbrtex", false, (f) => pk(f[0])), PK.mats ? "btn small" : "btn small primary"), H("Tus texturas"));
      C.push(btn("＋ Cargar textura (JPG o PNG)", () => pick("image/png,image/jpeg,image/webp", true, async (f) => {
        for (const q of f) ed3.tid = (await ed3AddTex(q)).id;
        ed3Msg("Textura cargada. Poné cuántos metros cubre.");
      }), "btn small primary"), H("Aplicar"), sel("Pista", LP, ed3.pista || "", (v) => ap(() => ed3.pista = v || null)), sel("Piedras", L, ed3.piedras || "", (v) => ap(() => ed3.piedras = v || null)), ...ed3.zl.map((Z) => sel(Z.nombre, L, ed3.zonas[Z.id] || "", (v) => ap(() => v ? ed3.zonas[Z.id] = v : delete ed3.zonas[Z.id]))));
      if (!ed3.zl.length) C.push(hint("Para texturar otras partes del suelo, pintalas con la brocha de la pestaña Pintar."));
      const g = E("div", { className: "ed3g" });
      for (const t of ed3.tex.values()) g.append(E("button", { className: ed3.tid === t.id ? "on" : "", title: t.nombre, onclick: () => (ed3.tid = t.id, ed3Ui()) }, E("img", { src: t.thumb, alt: "" }), E("span", { textContent: t.nombre })));
      C.push(H("Biblioteca de texturas"), g);
      const t = ed3.tex.get(ed3.tid);
      if (t) C.push(E("div", { className: "ed3t", style: "background-image:url(" + t.thumb + ")", title: "Así se repite" }), nom(t, "tex"), num("Cubre", t, "metros", 0.5, 30, 0.5, " m", (f) => f && (upd("tex", t), ed3Ground(), ed3Sync())), sel("Tipo de suelo", ED3_SUELOS, t.suelo, (v) => (t.suelo = v, upd("tex", t))), hint("El tipo de suelo define el agarre en RBR. Original " + t.orig + ", se usa " + t.w + "×" + t.h + "."), btn("Eliminar textura", () => {
        if (ed3.delId !== t.id) return ed3.delId = t.id, ed3Msg("Tocá de nuevo para eliminarla (no se puede deshacer).");
        if (ed3.pista === t.id) ed3.pista = null;
        if (ed3.piedras === t.id) ed3.piedras = null;
        ed3.pt = ed3.pt.filter((T) => T.q !== t.id);
        rlTodo();
        for (const k in ed3.zonas) ed3.zonas[k] === t.id && delete ed3.zonas[k];
        ed3.tex.delete(t.id);
        ed3Del("tex", t.id);
        ed3.undo = [];
        ed3.redo = [];
        ed3.tid = null;
        ed3Save();
        ed3Ground();
        ed3Sync();
        ed3Ui();
      }));
      C.push(H("Copia de seguridad"), hint("Para guardar solo este tramo usá 💾, arriba. Tus objetos y texturas se guardan en este navegador. Hacé una copia para no perderlos o para pasarlos a otra PC."), E("div", { className: "ed3b" }, btn("Guardar copia", ed3Backup), btn("Abrir copia", () => pick(".rbrte", false, (f) => ed3Restore(f[0])))));
    }
    const y = box.scrollTop;
    box.replaceChildren(...C.filter(Boolean));
    box.scrollTop = ed3.lt === ed3.tool ? y : 0;
    ed3.lt = ed3.tool;
    ed3Count();
  }
  function ed3Init() {
    const $ = (i) => document.getElementById(i);
    if (!$("ed3")) return;
    $("btnEdit3d").onclick = () => ($("btnEdit3d").blur(), ed3Enter());
    $("ed3out").onclick = ed3Exit;
    $("ed3undo").onclick = () => ed3Undo(false);
    $("ed3redo").onclick = () => ed3Undo(true);
    $("ed3exp").onclick = () => $("btnExport").click();
    $("ed3min").onclick = () => $("ed3").classList.toggle("min");
    document.querySelectorAll("#ed3tabs button").forEach((b) => b.onclick = () => ($("ed3").classList.remove("min"), ed3Tool(b.dataset.t)));
    window.addEventListener("keydown", ed3KeyDown, true);
    window.addEventListener("keyup", (e) => ed3.wm && delete ed3.wm[e.code], true);
    window.addEventListener("blur", () => ed3.wm = {});
    window.addEventListener("pagehide", ed3SaveNow);
    $("ed3").addEventListener("pointerdown", (e) => e.stopPropagation());
    window.__ed3 = ed3;
  }
  document.readyState === "loading" ? window.addEventListener("DOMContentLoaded", ed3Init) : ed3Init();
