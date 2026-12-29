#!/usr/bin/env python3
"""Tramos de asfalto o ripio (con el perfil del asfalto: bombeo, escalón, banquina y cuneta) y cruces de caminos en el editor de mapa.
Va después de patch_tramo.py. Idempotente."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(path, encoding="utf-8").read()
if "/*CAM*/" in s:
    print("camino: ya aplicado"); sys.exit(0)

def r(a, b, n=1):
    global s
    assert s.count(a) == n, ("ancla", s.count(a), a[:110])
    s = s.replace(a, b)

# ---- atributo "su" del nodo: superficie desde ahí en adelante ("r" = ripio, o un tipo de pavimento)
r('''    const lim = { k: [0, 1.6], dl: [0, 1.2], dr: [0, 1.2], wl: [0.4, 3], wr: [0.4, 3], cr: [0, 0.12], pk: [-0.12, 0.12] };
    const out = {};
''', '''    const lim = { k: [0, 1.6], dl: [0, 2], dr: [0, 2], wl: [0.4, 5], wr: [0.4, 5], cr: [0, 0.15], pk: [-0.25, 0.25] };
    const out = {};
    if (typeof a.su === "string" && /^(r|c_pav_[a-z]{1,12})$/.test(a.su)) out.su = a.su; /*CAM*/
''')
r('''  var NODE_DEFAULTS = Object.freeze(''', '''  /** Pavimento elegido para todo el tramo, o "r". */
  function caBase() {
    try {
      const p = localStorage.getItem("rbrte.pista");
      return /^c_pav_/.test(p || "") ? p : "r";
    } catch {
      return "r";
    }
  }
  /** Superficie que sale de cada nodo: la suya o, si no tiene, la del anterior. */
  function caSuper(A, cerrado) {
    let u = caBase();
    if (cerrado) for (const a of A) if (a && a.su) u = a.su;
    return A.map((a) => u = a && a.su || u);
  }
  // perfil del asfalto: escalón del borde, su redondeo, ancho de la banquina y su caída
  var CA_ESC = 0.07, CA_RED = 0.25, CA_BAN = 2, CA_DEF = Object.freeze({ dl: 0.45, dr: 0.45, wl: 2.6, wr: 2.6, cr: 0.02 });
  /** Cuánto baja, respecto del eje, a q metros: cinta con bombeo, borde redondeado, banquina casi plana y cuneta curva. */
  function caPerfil(q, hw, cr, prof, medio) {
    let y = cr * (Math.sqrt(Math.min(q, hw) ** 2 + 0.04) - 0.2);
    if (q <= hw) return y;
    const e = Math.min(1, (q - hw) / CA_RED), b = hw + CA_BAN, t = (q - b - medio) / medio;
    y += CA_ESC * Math.sin(e * Math.PI / 2) + 0.02 * Math.max(0, Math.min(q, b) - hw - CA_RED);
    return t > -1 && t < 1 ? y + prof * (1 - t * t) : y;
  }
  /** Dónde empieza el talud, medido desde el borde de la cinta. */
  var caTalud = (medio) => CA_BAN + 2 * medio + 0.3;
  var NODE_DEFAULTS = Object.freeze(''')
r('''      this.path.reverse();
      for (const p of this.path) if (p.a) {''', '''      // la superficie vale "desde el nodo en adelante": al dar vuelta el sentido se corre un nodo
      const su = caSuper(this.path.map((p) => p.a), this._closed), hs = this.path.some((p) => p.a && p.a.su);
      this.path.reverse();
      if (hs) {
        const n = this.path.length, v = this.path.map((p, i) => su[((n - 2 - i) % n + n) % n]);
        this.path.forEach((p, i) => {
          const a = { ...p.a || {} };
          delete a.su;
          if (!i || v[i] !== v[i - 1]) i < n - 1 || this._closed ? a.su = v[i] : 0;
          Object.keys(a).length ? p.a = a : delete p.a;
        });
      }
      for (const p of this.path) if (p.a) {''')
# dibujo del asfalto en el mapa
r('''        for (const run of an.badMerc) {
          if (!run.length) continue;''', '''        // asfalto: línea gris con el centro blanco
        if (this.path.some((p) => p.a && p.a.su) || caBase() !== "r") {
          const su = caSuper(this.path.map((p) => p.a), this._closed), px = this.path.map((p) => this.lonLatToScreen(p.lon, p.lat)), ix = [];
          for (let q = 0, d = 0; q < px.length; q++) {
            let b = 1e9, k = d;
            for (let i2 = d; i2 < u.length; i2++) {
              const e = (u[i2][0] - px[q][0]) ** 2 + (u[i2][1] - px[q][1]) ** 2;
              if (e < b) b = e, k = i2;
              if (b < 0.3 && e > 25) break;
            }
            ix.push(d = k);
          }
          ctx.lineCap = "butt";
          for (let q = 0; q < px.length; q++) {
            if (su[q] === "r" || q === px.length - 1 && !this._closed) continue;
            const b = q + 1 < px.length ? ix[q + 1] : u.length - 1;
            for (const [co, an2, da] of [["#5b6470", 5.5, []], ["#f2f4f7", 1.3, [7, 6]]]) {
              ctx.beginPath();
              ctx.moveTo(u[ix[q]][0], u[ix[q]][1]);
              for (let i2 = ix[q] + 1; i2 <= b; i2++) ctx.lineTo(u[i2][0], u[i2][1]);
              ctx.strokeStyle = co, ctx.lineWidth = an2, ctx.setLineDash(da);
              ctx.stroke();
            }
          }
          ctx.setLineDash([]), ctx.lineCap = "round";
        }
        for (const run of an.badMerc) {
          if (!run.length) continue;''')
# ---- panel del nodo
r('''    const nodeVal = (a, key) => a && a[key] != null ? a[key] : NODE_DEF[key];
''', '''    const suDe = (i) => i >= 0 && i < mv.path.length ? caSuper(mv.path.map((p) => p.a), mv.closed)[i] : "r";
    const nodeVal = (a, key, su) => a && a[key] != null ? a[key] : (su ?? suDe(mv.selected)) !== "r" && CA_DEF[key] != null ? CA_DEF[key] : NODE_DEF[key];
''')
r('''        if (Math.abs(val - NODE_DEF[k2]) < 1e-6) delete a[k2];''', '''        if (Math.abs(val - nodeVal(null, k2)) < 1e-6) delete a[k2];''')
r('''mv.getPath().map((p) => a ? { ...p, a: { ...a } } : { lon: p.lon, lat: p.lat })''', '''mv.getPath().map((p) => {
          // la superficie de cada tramo no se copia: solo la forma
          const o = { ...a || {} };
          delete o.su;
          p.a && p.a.su && (o.su = p.a.su);
          return Object.keys(o).length ? { ...p, a: o } : { lon: p.lon, lat: p.lat };
        })''')
r('''    ui.nodeBox = h2(
      "div",
      { style: "display:flex;flex-direction:column;gap:6px" },
''', '''    ui.nodeSu = h2("select", { "aria-label": "Superficie desde este nodo", onchange: (e) => {
      const i2 = mv.selected;
      if (i2 < 0) return;
      const a = { ...mv.path[i2].a || {} };
      e.target.value ? a.su = e.target.value : delete a.su;
      mv.setNodeAttrs(i2, a);
    } }, h2("option", { value: "", text: "Sigue igual" }), h2("option", { value: "r", text: "Ripio / tierra" }), ["c_pav_nuevo", "c_pav_gastado", "c_pav_viejo", "c_pav_grava"].map((k) => h2("option", { value: k, text: "Asfalto: " + CM[k].nombre.replace("Pavimento ", "") })));
    ui.nodeSuTxt = h2("div", { class: "te-hint" });
    // desvío: la pista cambia de superficie en este nodo y el asfalto continúa como otro camino
    const desvio = (sale) => {
      const i2 = mv.selected, su = caSuper(mv.path.map((p) => p.a), mv.closed);
      if (i2 < 1 || i2 >= mv.path.length - 1) return say("Elegí un punto del medio del trazado, justo donde la pista deja o toma el asfalto.", "warn", 5e3);
      const pone = (i, v) => mv.setNodeAttrs(i, { ...mv.path[i].a || {}, su: v });
      if (sale) {
        // lo que venía antes es asfalto, desde el último punto donde se eligió la superficie
        if (su[i2 - 1] === "r") {
          let k = i2 - 1;
          while (k > 0 && !(mv.path[k].a && mv.path[k].a.su)) k--;
          pone(k, "c_pav_gastado");
        }
        pone(i2, "r");
      } else {
        su[i2 - 1] !== "r" && !(mv.path[0].a && mv.path[0].a.su) && pone(0, "r");
        su[i2] === "r" && pone(i2, "c_pav_gastado");
      }
      mv.select(i2);
      zui.desvio({ lon: mv.path[i2].lon, lat: mv.path[i2].lat }, sale);
    };
    ui.nodeD1 = h2("button", { class: "te-btn small", text: "↗ Sale del asfalto", title: "La pista se va al ripio en este punto y el asfalto sigue de largo", onclick: () => desvio(true) });
    ui.nodeD2 = h2("button", { class: "te-btn small", text: "↘ Entra al asfalto", title: "La pista viene del ripio y en este punto se suma a un asfalto que viene de otro lado", onclick: () => desvio(false) });
    ui.nodeBox = h2(
      "div",
      { style: "display:flex;flex-direction:column;gap:6px" },
      h2("div", { class: "te-sub", text: "Superficie desde este nodo" }),
      ui.nodeSu,
      ui.nodeSuTxt,
      h2("div", { class: "te-row" }, ui.nodeD1, ui.nodeD2),
''')
r('''      const forma = (at) => {
''', '''      const suN = suDe(i2);
      const forma = (at) => {
        if (suN !== "r") {
          const cr = nodeVal(at, "cr"), pk = nodeVal(at, "pk"), C = { l: [nodeVal(at, "dl"), nodeVal(at, "wl")], r: [nodeVal(at, "dr"), nodeVal(at, "wr")] };
          return (lat) => {
            const q = Math.abs(lat), [d2, w2] = C[lat < 0 ? "l" : "r"], x0 = caTalud(w2 / 2), t = Math.min(1, Math.max(0, (q - hw - x0) / 2.5));
            return (-caPerfil(q, hw, cr, d2, w2 / 2) - pk * Math.max(-hw - 1, Math.min(hw + 1, lat))) * (1 - t * t * (3 - 2 * t));
          };
        }
''')
r('''span = hw + Math.max(5.5, nodeVal(a, "wl") + 3, nodeVal(a, "wr") + 3)''', '''span = hw + Math.max(5.5, nodeVal(a, "wl") + 3, nodeVal(a, "wr") + 3) + (suN !== "r" ? 1.8 : 0)''')
r('''g.strokeStyle = "#e6dcc3", g.lineWidth = 7, linea(F2, -hw, hw), g.stroke();''', '''g.strokeStyle = suN !== "r" ? "#8d98a6" : "#e6dcc3", g.lineWidth = 7, linea(F2, -hw, hw), g.stroke();''')
r('''      const a = ok ? mv.path[i2].a : null;
      for (const key of Object.keys(NODE_RNG)) {''', '''      const a = ok ? mv.path[i2].a : null;
      ui.nodeSu.value = a && a.su || "";
      {
        const su = suDe(i2);
        ui.nodeSuTxt.textContent = !ok ? "" : su === "r" ? "De acá en adelante es ripio, hasta el próximo nodo donde lo cambies." : "De acá en adelante es asfalto (" + CM[su].nombre.replace("Pavimento ", "") + "), con escalón, banquina y cuneta, hasta el próximo nodo donde lo cambies.";
      }
      for (const key of Object.keys(NODE_RNG)) {''')
# ---- mundo
r('''        dL = fill3(vDl), dR = fill3(vDr),''', '''        {
          // asfalto: su forma va aparte, así el ripio queda como estaba
          const N0 = M.keepOrig.map((o2) => at0[o2] || null), S0 = caSuper(N0, p), nv = (key) => N0.map((q2) => q2 && q2[key] != null ? q2[key] : CA_DEF[key]);
          if (S0.some((q2) => q2 !== "r")) {
            const ids = [...new Set(S0)], b0 = new Float32Array(y), ix = new Uint8Array(y);
            let k2 = p ? nn - 1 : 0;
            for (let j2 = 0; j2 < y; j2++) {
              for (let q2 = 0; q2 < nn; q2++) if (jn[q2] === j2) k2 = q2;
              ix[j2] = ids.indexOf(S0[k2]), b0[j2] = S0[k2] === "r" ? 0 : 1;
            }
            // el perfil cambia en unos 8 metros
            const w2 = Math.max(1, Math.round(4 / b)), as2 = new Float32Array(y);
            for (let j2 = 0; j2 < y; j2++) {
              let t2 = 0;
              for (let q2 = -w2; q2 <= w2; q2++) t2 += b0[p ? ((j2 + q2) % (y - 1) + y - 1) % (y - 1) : clamp4(j2 + q2, 0, y - 1)];
              const u2 = t2 / (2 * w2 + 1);
              as2[j2] = u2 * u2 * (3 - 2 * u2);
            }
            AS = { as: as2, ix, ids, base: caBase(), dL: fill3(nv("dl")), dR: fill3(nv("dr")), wL: fill3(nv("wl").map((q2) => q2 / 2)), wR: fill3(nv("wr").map((q2) => q2 / 2)), cR: fill3(nv("cr")) };
          }
        }
        dL = fill3(vDl), dR = fill3(vDr),''')
r('''    let dA = false, dL = null,''', '''    let AS = null, dA = false, dL = null,''')
r('''      if (a.pipeline === "v2" || at0.some(''', '''      if (a.pipeline === "v2" || caBase() !== "r" || at0.some((q2) => q2 && q2.su) || at0.some(''')
r('''          Kt < 0 ? F[Bt] = xe : $[Bt] = xe;''', '''          AS && AS.as[Bt] > 0 && (xe = Math.max(xe, Math.min(mt, caTalud((Kt < 0 ? AS.wL : AS.wR)[Bt]) + 1.2)));
          Kt < 0 ? F[Bt] = xe : $[Bt] = xe;''')
r('''      let x0t = dA ? Math.min(nodoTalud(dpv, dwv), Kt - h3 - 0.8) : 0.6, _e =''', '''      let x0t = dA ? Math.min(nodoTalud(dpv, dwv), Kt - h3 - 0.8) : 0.6;
      if (AS) {
        const av = AS.as[Mt] + (AS.as[Yt] - AS.as[Mt]) * Nt;
        if (av > 0) {
          const da = ot < 0 ? AS.dL : AS.dR, wa = ot < 0 ? AS.wL : AS.wR, wv = wa[Mt] + (wa[Yt] - wa[Mt]) * Nt;
          const ma = K[Mt] + (K[Yt] - K[Mt]) * Nt - bnk * (ot > h3 + 1 ? h3 + 1 : ot < -h3 - 1 ? -h3 - 1 : ot) - caPerfil(Bt, h3, AS.cR[Mt] + (AS.cR[Yt] - AS.cR[Mt]) * Nt, da[Mt] + (da[Yt] - da[Mt]) * Nt, wv);
          me += (ma - me) * av, x0t += (Math.min(caTalud(wv), Kt - h3 - 0.8) - x0t) * av;
        }
      }
      let _e =''')
r('''    let jt = h3 + f, ce = jt + 2;
''', '''    // con asfalto la forma exacta llega hasta pasar la cuneta; con ripio, hasta la banquina, como siempre
    let jt = h3 + f, jA = AS ? 3.9 : 0, ce = jt + jA + 2;
''')
r('''      if (Kt < Dt && (Dt = Kt), Dt >= ce)
        return ot ? Mt + yt(F, $) * sampleGrid(H, F, $) : Mt;
''', '''      if (Kt < Dt && (Dt = Kt), Dt >= ce)
        return ot ? Mt + yt(F, $) * sampleGrid(H, F, $) : Mt;
      const jl = AS ? jt + jA * Math.min(1, 3 * AS.as[et2[2]]) : jt;
''')
i = s.index("      const jl = AS ?"); j = s.index("    let re = (F, $) => Et(F, $, true, true)", i)
seg = s[i:j]
for a, b, n in [("if (ot && Dt > jt) {", "if (ot && Dt > jl) {", 1), ("let Te = (Dt - jt) / 2;", "let Te = Math.min(1, (Dt - jl) / 2);", 1), ("if (Dt >= jt) return Mt + me;", "if (Dt >= jl) return Mt + me;", 1),
                ("(Dt - h3 - 0.3) / (jt - h3 - 0.3)", "(Dt - h3 - (jl - jt) - 0.3) / (jl - h3 - (jl - jt) - 0.3)", 1), ("gt.eval(et2[0], et2[1]) *", "gt.eval(et2[0], et2[1]) * (AS ? 1 - 0.9 * AS.as[et2[2]] : 1) *", 1), ("gt.eval(st[0], st[1]) *", "gt.eval(st[0], st[1]) * (AS ? 1 - 0.9 * AS.as[st[2]] : 1) *", 1)]:
    assert seg.count(a) == n, (seg.count(a), a); seg = seg.replace(a, b)
s = s[:i] + seg + s[j:]
r('''        if (ot <= h3) return a.roadSurface;
        if (ot <= h3 + 1)''', '''        if (AS && AS.as[pt[2]] > 0.5) {
          if (ot <= h3) return SURF.ASPHALT;
          if (ot <= h3 + CA_BAN) return SURF.GRAVEL;
        }
        if (ot <= h3) return a.roadSurface;
        if (ot <= h3 + 1)''')
r('''      embL: Float32Array.from(at),''', '''      sup: AS && { as: AS.as, ix: AS.ix, ids: AS.ids, base: AS.base },
      embL: Float32Array.from(at),''')
r('''qsel("#demInfo").textContent]);''', '''qsel("#demInfo").textContent, caBase() !== "r"]);''')
# ---- cruces: viajan en settings.zonas.lista con tipo "camino"
r('''      if (poly.length < 3) continue;
      const tipo = q.tipo === "terreno" ? "terreno" : "vegetacion";''', '''      if (poly.length < (q.tipo === "camino" ? 2 : 3)) continue;
      const tipo = q.tipo === "camino" ? "camino" : q.tipo === "terreno" ? "terreno" : "vegetacion";''')
r('''      if (poly.length > 3 && poly[0].lon === poly[poly.length - 1].lon''', '''      if (q.tipo !== "camino" && poly.length > 3 && poly[0].lon === poly[poly.length - 1].lon''')
r('''      if (tipo === "vegetacion") {
        zona.especie =''', '''      if (tipo === "camino") {
        zona.sup = /^(asfalto|ripio|tierra)$/.test(q.sup) ? q.sup : "tierra";
        zona.ancho = num(q.ancho, 2.5, 14, 5);
      } else if (tipo === "vegetacion") {
        zona.especie =''')
r('''  var ZUI_TER_DEF = ''', '''  var ZUI_CAM_DEF = { sup: "tierra", ancho: 5 }, ZUI_SUP = [["asfalto", "Asfalto"], ["ripio", "Ripio"], ["tierra", "Tierra"]];
  var ZUI_TER_DEF = ''')
# un cruce no cuenta como "zona vieja"
r('''        ui.zAviso.style.display = zuiSig() ? "" : "none";''', '''        {
          const z0 = zuiGet();
          ui.zAviso.style.display = z0.lista.some((q) => q.tipo !== "camino") || z0.modoConstrucciones !== "auto" || z0.modoVegetacion !== "auto" ? "" : "none";
        }''')
r('''fn: () => (zui.setAll(zonasDefault(), true), updateStatusPill()''', '''fn: () => (zui.setAll({ ...zonasDefault(), lista: zuiGet().lista.filter((q) => q.tipo === "camino") }, true), updateStatusPill()''')
r('''      const isRock = (z) =>''', '''      const esCam = (z) => z.tipo === "camino", minV = (t) => t === "camino" ? 2 : 3;
      const largoM = (z) => {
        const kx = 111320 * Math.cos(z.poly[0].lat * Math.PI / 180);
        let l = 0;
        for (let i2 = 1; i2 < z.poly.length; i2++) l += Math.hypot((z.poly[i2].lon - z.poly[i2 - 1].lon) * kx, (z.poly[i2].lat - z.poly[i2 - 1].lat) * 111320);
        return Math.round(l);
      };
      const isRock = (z) =>''')
r('''      const colors = (z) => z.tipo''', '''      const colors = (z) => esCam(z) ? { s: "#7fd0ff", f: "rgba(127,208,255,0)", t: "#d9f1ff" } : z.tipo''')
r('''        for (let i2 = 0; i2 < pts.length; i2++) {
          const a = pts[i2], b = pts[(i2 + 1) % pts.length];
          if (Math.hypot(a[0] - b[0], a[1] - b[1]) < 3 * r) continue;''', '''        for (let i2 = 0; i2 < pts.length - (esCam(z) ? 1 : 0); i2++) {
          const a = pts[i2], b = pts[(i2 + 1) % pts.length];
          if (Math.hypot(a[0] - b[0], a[1] - b[1]) < 3 * r) continue;''')
r('''        const pts = scr(z);
        let c = false;''', '''        const pts = scr(z);
        if (esCam(z)) {
          for (let i2 = 1; i2 < pts.length; i2++) {
            const [ax, ay] = pts[i2 - 1], dx = pts[i2][0] - ax, dy = pts[i2][1] - ay, t = Math.max(0, Math.min(1, ((x2 - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
            if (Math.hypot(ax + dx * t - x2, ay + dy * t - y) < 11) return true;
          }
          return false;
        }
        let c = false;''')
r('''      const describe = (z) => z.tipo''', '''      const describe = (z) => esCam(z) ? `${(ZUI_SUP.find((q) => q[0] === z.sup) || ZUI_SUP[2])[1]} · ${z.ancho} m de ancho · ${largoM(z)} m` : z.tipo''')
s = s.replace(''' · ${q.poly.length} vértices · ${fmtArea(areaM2(q))}${vegOff(q)''', '''${esCam(q) ? "" : ` · ${q.poly.length} vértices · ${fmtArea(areaM2(q))}`}${vegOff(q)''')
s = s.replace(''' · ${z.poly.length} vértices · ${fmtArea(areaM2(z))}${vegOff(z)''', '''${esCam(z) ? "" : ` · ${z.poly.length} vértices · ${fmtArea(areaM2(z))}`}${vegOff(z)''')
r('''h2("div", { class: "mt", text: `${describe(q)}''', '''h2("div", { class: "mt", text: `${describe(q)}''')
r('''text: "Todavía no hay zonas. Usá «+ Zona de vegetación» o «+ Zona de terreno» y marcá el polígono en el mapa."''', '''text: "Todavía no hay cruces."''')
r('''        if (z.tipo === "vegetacion") {
          kids.push(''', '''        if (esCam(z)) {
          kids.splice(2, 1);
          kids[0].children[1].textContent = "Camino seleccionado";
          kids.push(
            select2("Superficie", ZUI_SUP.map(([key, label2]) => ({ key, label: label2 })), z.sup, (v) => {
              z.sup = v;
              light();
            }),
            slider("Ancho", 2.5, 14, 0.5, z.ancho, (v) => v + " m", (v) => {
              z.ancho = v;
              light();
            }),
            h2("div", { class: "te-hint", text: "Arrastrá los puntos en el mapa; los intermedios agregan uno nuevo. La pista principal siempre queda por encima: el cruce se acomoda a su altura." })
          );
        } else if (z.tipo === "vegetacion") {
          kids.push(''')
r('''z.poly.length <= 3 ? "" : null''', '''z.poly.length <= minV(z.tipo) ? "" : null''')
r('''text: "Encuadrar", title: "Centra el mapa en la zona"''', '''text: "Encuadrar", title: "Centra el mapa ahí"''')
r('''text: "Borrar zona", onclick''', '''text: esCam(z) ? "Borrar cruce" : "Borrar zona", onclick''')
r('''ask(`¿Borrar la zona "${z.nombre}"?`, [{ label: "Borrar zona"''', '''ask(`¿Borrar ${esCam(z) ? "el camino" : "la zona"} "${z.nombre}"?`, [{ label: "Borrar"''')
r('''        cardZ.d.open = true;
        if (st.tool''', '''        cardC.d.open = true;
        if (st.tool''')
r('''        if (d.pts.length < 3) {
          say("Una zona''', '''        if (d.pts.length < minV(d.tipo)) {
          say(d.tipo === "camino" ? "Un camino necesita al menos 2 puntos." : "Una zona''')
r('''nombre: (d.tipo === "vegetacion" ? "Vegetación " : "Terreno ") + n,''', '''nombre: (d.tipo === "camino" ? "Cruce " : d.tipo === "vegetacion" ? "Vegetación " : "Terreno ") + n,''')
r('''        Object.assign(z, d.tipo === "vegetacion" ? ZUI_VEG_DEF : ZUI_TER_DEF);
        L.push(z);''', '''        Object.assign(z, d.tipo === "camino" ? ZUI_CAM_DEF : d.tipo === "vegetacion" ? ZUI_VEG_DEF : ZUI_TER_DEF);
        L.push(z);''')
r('''        else say(`Zona "${z.nombre}" creada.''', '''        else if (d.tipo === "camino") say("Cruce agregado. Elegí la superficie y el ancho en el panel, y volvé a generar el circuito.", "ok", 5e3);
        else say(`Zona "${z.nombre}" creada.''')
r('''        if (z.poly.length <= 3) return say("Una zona''', '''        if (z.poly.length <= minV(z.tipo)) return say(esCam(z) ? "Un camino necesita al menos 2 puntos. Para quitarlo usá «Borrar cruce»." : "Una zona''')
r('''          ui.zDrawMsg.textContent = `Dibujando''', '''          if (d.tipo === "camino") ui.zDrawMsg.textContent = `Marcá el camino que cruza, siguiéndolo en la foto (${d.pts.length} ${d.pts.length === 1 ? "punto" : "puntos"}). Terminá con doble clic o Enter. Para una esquina en T, empezá sobre la pista.`;
          else ui.zDrawMsg.textContent = `Dibujando''')
r('''          ui.zDrawOk.disabled = d.pts.length < 3;
          ui.zBar.firstChild.disabled = d.pts.length < 3;''', '''          ui.zDrawOk.disabled = ui.zBar.firstChild.disabled = d.pts.length < minV(d.tipo);
          ui.zDrawOk.textContent = ui.zBar.firstChild.textContent = d.tipo === "camino" ? "✓ Terminar" : "✓ Cerrar zona";''')
r('''        ui.zAddV.classList.toggle("on", !!d && d.tipo === "vegetacion");''', '''        ui.cAdd.classList.toggle("on", !!d && d.tipo === "camino");
        ui.cMap.classList.toggle("on", !!d && d.tipo === "camino");
        ui.zAddV.classList.toggle("on", !!d && d.tipo === "vegetacion");''')
r('''        ui.hint.textContent = Z.drawing ? "Zonas''', '''        ui.hint.textContent = Z.drawing && Z.drawing.tipo === "camino" ? "Cruce · clic: agregar punto · doble clic o Enter: terminar · ⌫: borrar el último · Esc: cancelar" : Z.drawing ? "Zonas''')
r('''              Z.lastClick = null;
              if (pts.length >= 3) finish();
              return true;''', '''              Z.lastClick = null;
              if (pts.length >= minV(Z.drawing.tipo)) finish();
              return true;''')
r('''            if (pts.length >= 3) {
              const [fx, fy]''', '''            if (pts.length >= 3 && Z.drawing.tipo !== "camino") {
              const [fx, fy]''')
r('''            if (p0 && Z.drawing.pts.length >= 3) {''', '''            if (p0 && Z.drawing.pts.length >= 3 && Z.drawing.tipo !== "camino") {''')
r('''        const sub = z.tipo === "vegetacion" ?''', '''        const sub = esCam(z) ? (ZUI_SUP.find((q) => q[0] === z.sup) || ZUI_SUP[2])[1] + " · " + z.ancho + " m" : z.tipo === "vegetacion" ?''')
r('''        pts.forEach(([px2, py2], i2) => i2 ? ctx.lineTo(px2, py2) : ctx.moveTo(px2, py2));
        ctx.closePath();
        ctx.globalAlpha = off ? 0.55 : 1;''', '''        pts.forEach(([px2, py2], i2) => i2 ? ctx.lineTo(px2, py2) : ctx.moveTo(px2, py2));
        if (esCam(z)) {
          // se dibuja con su ancho real
          ctx.lineJoin = ctx.lineCap = "round";
          const an = Math.max(4, z.ancho / mv.metersPerPixel());
          ctx.lineWidth = an + (sel ? 5 : 3), ctx.strokeStyle = sel ? c.s : "rgba(13,17,23,0.75)", ctx.stroke();
          ctx.lineWidth = an, ctx.strokeStyle = { asfalto: "#6a7480", ripio: "#b3a68d", tierra: "#a9794f" }[z.sup] || "#a9794f", ctx.stroke();
          ctx.lineWidth = 0;
        } else ctx.closePath();
        ctx.globalAlpha = off ? 0.55 : 1;''')
i = s.index("        ctx.globalAlpha = off ? 0.55 : 1;"); j = s.index("        ctx.setLineDash([]);\n        ctx.globalAlpha = 1;\n        label(", i)
s = s[:i] + "        if (!esCam(z)) {\n" + s[i:j] + "        }\n" + s[j:]
r('''              const a = pts[i2], b = pts[(i2 + 1) % pts.length];
              if (Math.hypot(a[0] - b[0], a[1] - b[1]) < 30) continue;''', '''              if (esCam(z) && i2 === pts.length - 1) break;
              const a = pts[i2], b = pts[(i2 + 1) % pts.length];
              if (Math.hypot(a[0] - b[0], a[1] - b[1]) < 30) continue;''')
r('''        ctx.save();
        if (pts.length >= 3) {''', '''        ctx.save();
        if (pts.length >= 3 && d.tipo !== "camino") {''')
r('''i2 === 0 && pts.length >= 3 ? 8 : 5''', '''i2 === 0 && pts.length >= 3 && d.tipo !== "camino" ? 8 : 5''')
s = s.replace('"Zonas · clic en una zona: elegirla', '(data().lista.every(esCam) ? "Cruces · clic en un camino: elegirlo · arrastrar un punto: moverlo · punto medio: agregar otro · Esc: soltar" : "Zonas · clic en una zona: elegirla', 1)
i = s.index('"Zonas · clic en una zona: elegirla'); j = s.index(";", i); s = s[:j] + ")" + s[j:]
# tarjeta propia
r('''      ui.zAviso = h2(
''', '''      ui.cAdd = h2("button", { class: "te-btn small primary", text: "＋ Dibujar un cruce", title: "Marcá en el mapa un camino que cruza la pista o sale de ella", onclick: () => startDraw("camino") });
      const cardC = card2(
        "Cruces de caminos",
        false,
        h2("div", { class: "te-hint", text: "Caminos que cruzan la pista o salen de ella. Se generan con su superficie y empalman a la altura de la pista." }),
        h2("div", { class: "te-row" }, ui.cAdd),
        ui.zDraw,
        ui.zList,
        ui.zForm
      );
      root.insertBefore(cardC.d, cardPista.d);
      ui.zAviso = h2(
''')
r('''      ui.mapTools.firstChild.appendChild(ui.mTools.zonas);
''', '''      ui.mapTools.firstChild.appendChild(ui.mTools.zonas);
      ui.cMap = h2("button", { class: "te-mapbtn", text: "Cruce", title: "Dibujar un camino que cruza la pista", onclick: () => Z.drawing ? cancelDraw() : startDraw("camino") });
      ui.mapTools.firstChild.appendChild(ui.cMap);
''')
r('''        cardZ.sumInfo.textContent =''', '''        cardC.sumInfo.textContent = ((n) => n ? n + (n === 1 ? " camino" : " caminos") : "")(z.lista.filter(esCam).length);
        cardZ.sumInfo.textContent =''')
r('''nt = z.lista.length - nv;''', '''nt = z.lista.length - nv - z.lista.filter(esCam).length;''')
r('''        /** Reemplaza todo settings.zonas''', '''        /** Empieza a dibujar el asfalto que continúa, enganchado al nodo p. */
        desvio(p, sale) {
          startDraw("camino");
          Z.drawing.pts.push({ lon: r7(p.lon), lat: r7(p.lat) });
          Z.drawing.ext = { sup: "asfalto", ancho: +Math.max(2.5, Math.min(14, st.roadWidth)).toFixed(1) };
          syncDraw();
          say(sale ? "Ahora marcá por dónde sigue el asfalto: tocá un par de puntos y terminá con Enter." : "Ahora marcá de dónde viene el asfalto: tocá un par de puntos, alejándote de la pista, y terminá con Enter.", "ok", 9e3);
          mv.requestRedraw();
        },
        /** Reemplaza todo settings.zonas''')
r('''        L.push(z);
        Z.drawing = null;''', '''        d.ext && Object.assign(z, d.ext, { nombre: z.nombre.replace("Cruce", "Asfalto que sigue") });
        L.push(z);
        Z.drawing = null;''')
open(path, "w", encoding="utf-8").write(s)
print("camino: OK")
