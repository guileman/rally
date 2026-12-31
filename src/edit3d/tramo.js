  // src/edit3d/tramo.js
  // Tramo completo: guardar y abrir en un archivo (trazado + relieve + objetos + texturas), y circuito generado que queda
  // listo en memoria. TM.gen = { sig, world, closed, track }; TM.juego = escena apartada para volver a entrar al instante.
  var TM = { gen: null, juego: null };
  // ---- empaquetado común (copia de seguridad y tramo)
  function tmEmpaque() {
    const bl = [], enc = async (v) => {
      if (v instanceof Blob) return { $b: bl.push(new Uint8Array(await v.arrayBuffer())) - 1, t: v.type };
      if (ArrayBuffer.isView(v)) return { $a: bl.push(new Uint8Array(v.buffer, v.byteOffset, v.byteLength)) - 1, c: v.constructor.name };
      if (Array.isArray(v)) return Promise.all(v.map(enc));
      if (v && typeof v === "object") {
        const o = {};
        for (const k in v) if (k[0] !== "_" || k in ED3_VEG) o[k] = await enc(v[k]);
        return o;
      }
      return v;
    };
    return { enc, blob: (D) => {
      D.n = bl.map((b) => b.byteLength);
      const h = new TextEncoder().encode(JSON.stringify(D));
      return new Blob([new Uint32Array([h.byteLength]), h, ...bl]);
    } };
  }
  async function tmDesempacar(file) {
    const B = await file.arrayBuffer();
    let D, n = 0;
    try {
      n = new DataView(B).getUint32(0, true);
      D = JSON.parse(new TextDecoder().decode(new Uint8Array(B, 4, n)));
    } catch {
    }
    if (!D || D.f !== "rbrte/1") throw new Error("No es un archivo de RBR Track Editor.");
    const of = [];
    let p = 4 + n;
    for (const q of D.n) of.push([p, q]), p += q;
    if (p > B.byteLength) throw new Error("El archivo está incompleto.");
    const C = { Float32Array, Uint32Array }, dec = (v) => {
      if (Array.isArray(v)) return v.map(dec);
      if (v && typeof v === "object") {
        if ("$b" in v) return new Blob([B.slice(of[v.$b][0], of[v.$b][0] + of[v.$b][1])], { type: v.t });
        if ("$a" in v && C[v.c]) return new C[v.c](B.slice(of[v.$a][0], of[v.$a][0] + of[v.$a][1]));
        const o = {};
        for (const k in v) o[k] = dec(v[k]);
        return o;
      }
      return v;
    };
    return { D, dec };
  }
  function tmBajar(blob, nombre) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = nombre;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4e3);
  }
  // ---- escena 3D que corresponde a un trazado
  var tmClave = (pts) => ed3Key({ __te: { path: pts.map((p) => ({ lon: p.lon, lat: p.lat })) } });
  /** La edición 3D guardada para esos puntos; si se movió algún nodo, la última hecha en el mismo lugar. */
  function tmEscena(S, pts) {
    const k = tmClave(pts), s = S.find((q) => q.id === k);
    if (s) return s;
    const X = pts.map((p) => p.lon), Y = pts.map((p) => p.lat), m = 0.004, b = [Math.min(...X) - m, Math.max(...X) + m, Math.min(...Y) - m, Math.max(...Y) + m], en = (x, y) => x > b[0] && x < b[1] && y > b[2] && y < b[3];
    return S.filter((q) => {
      if (!q.geo) return false;
      const P = tmPuntos(q);
      return P.length ? P.filter((p) => en(p[0], p[1])).length > P.length * 0.6 : !!q.p0 && en(q.p0[0], q.p0[1]);
    }).sort((p, q) => q.at - p.at)[0] || null;
  }
  var tmPuntos = (s) => [...s.items.map((t) => [t.x, t.z]), ...(s.bor || []).map((t) => [t.x, t.z]), ...[...s.tz || [], ...s.pt || [], ...s.rio || [], ...s.pr || []].flatMap((T) => T.p)];
  var tmHay = (s) => !!s && !!(s.items.length || s.pista || s.piedras || (s.tz || []).length || (s.pt || []).length || (s.bor || []).length || s.cie || (s.rio || []).length || (s.pr || []).length);
  /** "3D: 34 objetos, relieve, pintura, pavimento nuevo" */
  function tmResumen(s) {
    if (!tmHay(s)) return "";
    const o = s.items.filter((t) => t.k !== "r").length, r = s.items.length - o;
    return "3D: " + [o && o + (o === 1 ? " objeto" : " objetos"), r && r + (r === 1 ? " piedra" : " piedras"), (s.tz || []).length && "relieve", (s.pt || []).length && "pintura", (s.rio || []).length && "ríos", (s.pr || []).length && "paredones", s.pista && (CM[s.pista] ? CM[s.pista].nombre.toLowerCase() : "pista propia")].filter(Boolean).join(", ");
  }
  // ---- guardar y abrir
  var TM_AJ = ["roadWidth", "margin", "verticalExaggeration", "roughnessScale", "vegetationDensity", "maxRoadGrade", "seed", "roadSurface", "mountainRelief", "demLimpieza", "laps"];
  /** Baja el tramo entero: trazado, ajustes, edición 3D y los objetos y texturas que usa. Devuelve un resumen. */
  async function tmGuardar(track) {
    if (!track || !track.points || track.points.length < 2) throw new Error("Dibujá al menos 2 puntos antes de guardar.");
    await ed3SaveNow();
    const [L, T, S] = await Promise.all([ed3All("lib"), ed3All("tex"), ed3All("scene")]), s0 = tmEscena(S, track.points), sc = s0 ? { ...s0, id: tmClave(track.points) } : null, E = tmEmpaque();
    const ro = new Set(), rt = new Set();
    if (sc) {
      for (const t of sc.items) t.k === "o" && ro.add(t.ref);
      for (const q of [sc.pista, sc.piedras, ...Object.values(sc.zonas || {}), ...(sc.pt || []).map((t) => t.q)]) q && rt.add(q);
    }
    const lib = L.filter((o) => ro.has(o.id)), tex = T.filter((o) => rt.has(o.id)), aj = {};
    for (const k of TM_AJ) aj[k] = settings[k];
    if (track.roadWidth) aj.roadWidth = track.roadWidth;
    try {
      aj.pista = localStorage.getItem("rbrte.pista");
    } catch {
    }
    const nombre = (track.name || "").trim() || "tramo", { id, ...tr } = track;
    const D = { f: "rbrte/1", tramo: { ...tr, name: nombre }, ajustes: aj, lib: await E.enc(lib), tex: await E.enc(tex), scene: sc ? [sc] : [] }, blob = E.blob(D);
    tmBajar(blob, (nombre.replace(/[\\/:*?"<>|]+/g, "_").trim() || "tramo") + ".rbrtramo");
    return "Tramo guardado en un archivo (" + (blob.size / 1048576).toFixed(1) + " MB)" + (tmHay(sc) ? ". " + tmResumen(sc) + "." : ". Todavía no tiene edición 3D.");
  }
  /** Lee un archivo. Devuelve { tramo, conflicto, aplicar(usarArchivo) }: "conflicto" si acá hay una edición 3D más nueva del mismo tramo. */
  async function tmLeer(file) {
    const { D, dec } = await tmDesempacar(file), S = await ed3All("scene"), sc = (D.scene || []).map((s) => dec(s)), t = D.tramo || null, loc = t && sc[0] && S.find((s) => s.id === sc[0].id);
    return { tramo: t, resumen: sc[0] && t ? tmResumen(sc[0]) : "", objetos: D.lib.length, texturas: D.tex.length, conflicto: !!(loc && tmHay(loc) && loc.at > sc[0].at + 1e3), aplicar: async (pisar) => {
      tmOlvidar();
      const hl = new Set((await ed3All("lib")).map((o) => o.id)), ht = new Set((await ed3All("tex")).map((o) => o.id)), hs = new Set(S.map((s) => s.id));
      for (const o of dec(D.lib)) if (!hl.has(o.id)) ed3.lib.set(o.id, o), await ed3Put("lib", o);
      for (const o of dec(D.tex)) if (!ht.has(o.id)) ed3.tex.set(o.id, o), await ed3Put("tex", o);
      for (const s of sc) if (t ? pisar || !hs.has(s.id) : !hs.has(s.id)) await ed3Put("scene", s);
      if (t && D.ajustes) tmAjustes(D.ajustes);
      ed3.world = null;
      ed3.loaded = null;
      ed3.dirty = false;
      clearTimeout(ed3.st);
    } };
  }
  function tmAjustes(a) {
    a = alAjustes({ ...a });
    for (const k of TM_AJ) if (typeof a[k] === "number" && isFinite(a[k])) settings[k] = a[k];
    try {
      a.pista && CM[a.pista] ? localStorage.setItem("rbrte.pista", a.pista) : localStorage.removeItem("rbrte.pista");
    } catch {
    }
    saveSettings();
    document.querySelectorAll("#genRows .row[data-key]").forEach((r) => {
      const v = settings[r.dataset.key];
      if (typeof v !== "number") return;
      r.querySelector("input[type=range]").value = v;
      const n = r.querySelector("input[type=number]");
      n.value = +(r.dataset.key === "maxRoadGrade" ? v * 100 : v).toFixed(2);
    });
    const s = qsel("#selRoadSurface");
    if (s) s.value = a.pista && CM[a.pista] ? a.pista : String(settings.roadSurface | 0);
  }
  // ---- circuito generado
  /** Todo lo que cambia el resultado de generar. Si es igual, no hace falta volver a hacerlo. */
  function tmSig(pts, closed, zonas, ancho) {
    const a = {}, i = effSource() && effSource().info || {};
    for (const k of TM_AJ) if (k !== "laps") a[k] = settings[k];
    a.roadWidth = ancho || settings.roadWidth;
    const z = zonas && (zonas.lista && zonas.lista.length || zonas.modoConstrucciones === "ninguna" || zonas.modoVegetacion === "manual") ? zonas : 0;
    return JSON.stringify([pts.map((p) => [+p.lon.toFixed(7), +p.lat.toFixed(7), p.a || 0]), !!closed, z, a, i.attribution || i.name || "", qsel("#ortoInfo").textContent, qsel("#demInfo").textContent]);
  }
  var tmSigMapa = () => mapView ? tmSig(mapView.getPath(), mapView.closed, settings.zonas) : "";
  var tmListo = () => !!TM.gen && TM.gen.sig === tmSigMapa();
  /** Libera la escena apartada (la memoria de video). El circuito generado sigue disponible. */
  function tmSoltar() {
    const J = TM.juego;
    if (!J) return;
    TM.juego = null;
    const g = game;
    game = J;
    stopGame();
    game = g;
  }
  function tmOlvidar() {
    tmSoltar();
    TM.gen = null;
    tmUi();
  }
  /** Sale del simulador sin destruirlo, para volver a entrar al instante. */
  function tmApartar() {
    const g = game;
    if (!g || g.free || g.xr || !TM.gen || TM.gen.world !== g.world) return stopGame();
    ed3Exit();
    ed3SaveNow();
    cancelAnimationFrame(g.raf);
    try {
      g.pace && g.pace.reset();
    } catch {
    }
    try {
      g.audio && g.audio.setMuted(true);
    } catch {
    }
    qsel("#btnVR").style.display = "none";
    game = null;
    window.__rally = null;
    TM.juego = g;
  }
  /** Entra al circuito ya generado: a conducir o al editor 3D. */
  async function tmEntrar(editar) {
    const G = TM.gen;
    if (!G || TM.ent) return;
    TM.ent = true;
    try {
      if (TM.juego && TM.juego.world === G.world) {
        showScreen("screenGame");
        game = TM.juego;
        TM.juego = null;
        game.paused = false;
        game.laps = game.closed ? settings.laps : 1;
        resetRun();
        try {
          game.audio.setMuted(qsel("#chkMute").checked);
        } catch {
        }
        window.__rally = { game, keys };
        game.last = performance.now();
        game.raf = requestAnimationFrame(gameLoop);
      } else {
        showScreen("screenLoad");
        qsel("#loadErr").style.display = qsel("#btnLoadBack").style.display = "none";
        setLoadProgress(0.9, "Construyendo la escena 3D…");
        const e = new EngineAudio();
        e.setMuted(true);
        try {
          e.resume();
        } catch {
        }
        await nextTick();
        await startGame(G.world, G.closed, e);
      }
      if (editar) await ed3Enter();
    } catch (e) {
      console.error(e);
      qsel("#loadErr").textContent = "No se pudo abrir el circuito: " + (e && e.message || e);
      qsel("#loadErr").style.display = qsel("#btnLoadBack").style.display = "block";
    } finally {
      TM.ent = false;
    }
  }
  /** Exporta el circuito ya generado, con sus opciones por defecto. */
  async function tmExportar() {
    showScreen("screenLoad");
    qsel("#loadErr").style.display = qsel("#btnLoadBack").style.display = "none";
    setLoadProgress(0.9, "Exportando el circuito…");
    try {
      await expOnlyFlow(TM.gen.world, null);
    } catch (e) {
      console.error(e);
      qsel("#loadErr").textContent = "No se pudo exportar: " + (e && e.message || e);
      qsel("#loadErr").style.display = qsel("#btnLoadBack").style.display = "block";
    }
  }
  function tmUi() {
    const b = qsel("#btnGenerate"), c = qsel("#btnDrive"), d = qsel("#btnMap3d"), e = qsel("#btnGenerateExp"), n = qsel("#genNote");
    if (!b || !c) return;
    if (TM.solo) return void (b.textContent = "Generar y exportar");
    const ok = tmListo(), hay = !!TM.gen && TM.gen.lugar === "map";
    c.disabled = d.disabled = !ok;
    b.textContent = ok ? "✓ Circuito generado" : hay ? "Volver a generar" : "Generar circuito";
    b.classList.toggle("primary", !ok);
    c.classList.toggle("primary", ok);
    e.textContent = ok ? "📦 Exportar a RBR" : "📦 Generar y exportar a RBR";
    n.textContent = b.disabled ? "" : ok ? "Listo para conducir, editar o exportar." : hay ? "Cambiaste el trazado o los ajustes: volvé a generar para verlos." : "Conducir y Editar en 3D se activan al generar.";
  }
  function tmInit() {
    if (!qsel("#btnDrive")) return;
    qsel("#btnDrive").addEventListener("click", () => tmListo() && tmEntrar(false));
    qsel("#btnMap3d").addEventListener("click", () => tmListo() && tmEntrar(true));
    let t = 0;
    const ui = () => (clearTimeout(t), t = setTimeout(tmUi, 60));
    for (const ev of ["input", "change", "click"]) qsel("#screenMap").addEventListener(ev, ui);
    new MutationObserver(ui).observe(qsel("#btnGenerate"), { attributes: true, attributeFilter: ["disabled"] });
    qsel("#ed3save").onclick = async () => {
      try {
        ed3Msg("Guardando…");
        ed3Msg(await tmGuardar(TM.gen && ed3.world === TM.gen.world ? TM.gen.track : null));
      } catch (e) {
        ed3Msg("⚠ " + (ed3.world && !TM.gen ? "La pista de prueba no se puede guardar como tramo." : e.message));
      }
    };
    tmUi();
  }
  document.readyState === "loading" ? window.addEventListener("DOMContentLoaded", tmInit) : setTimeout(tmInit, 0);
