#!/usr/bin/env python3
"""Agrega el editor 3D (biblioteca, insertar/mover, brochas, texturas propias) y los datos de exportación automática.
Uso: python3 tools/patch_edit3d.py [index.html]  (después de patch_export / zonas / fondo, idempotente)"""
import sys, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def leer_js():
    """edit3d.js con los objetos incluidos (src/edit3d/objetos/*.glb) embebidos en base64."""
    import base64, hashlib, json
    pre = []
    for ident, arch, nombre, col, radio in (("pre_pino", "pino_juego", "Pino", "arbol", 0.15), ("pre_casa_galeria", "casa_galeria", "Casa con galería", "edificio", 0.25),
                                            ("pre_casa_ladrillo", "casa_ladrillo", "Casa de ladrillo", "edificio", 0.25)):
        b = open(os.path.join(ROOT, "src/edit3d/objetos", arch + ".glb"), "rb").read()
        pre.append({"id": ident, "nombre": nombre, "col": col, "radio": radio, "ver": hashlib.sha1(b).hexdigest()[:8], "b64": base64.b64encode(b).decode()})
    # vegetación y rocas armadas con tools/vegetacion (fotos de ambientCG, CC0)
    V = json.load(open(os.path.join(ROOT, "src/edit3d/objetos/vegetacion.json"), encoding="utf-8"))
    Y = json.load(open(os.path.join(ROOT, "src/edit3d/objetos/rally.json"), encoding="utf-8"))   # tools/vegetacion/rally.py
    V["tex"].update(Y["tex"])
    V["obj"] += Y["obj"]
    Y = json.load(open(os.path.join(ROOT, "src/edit3d/objetos/paredones.json"), encoding="utf-8"))   # tools/vegetacion/paredones.py (Poly Haven, CC0)
    V["tex"].update(Y["tex"])
    V["obj"] += Y["obj"]
    for o in V["obj"]:
        h = hashlib.sha1((o["geo"] + "".join(V["tex"][m["t"]] for m in o["mats"]) + json.dumps([o["dim"], o["cat"], o["suelo"]] + [o.get(k) for k in ("mira", "linea", "somb", "patas", "col") if o["cat"] in ("largada", "borde", "campo", "publico")] + [o[k] for k in ("caja", "linea", "serie") if o.get("caja") and k in o])).encode()).hexdigest()[:8]
        pre.append({**o, "ver": h})
    js = open(os.path.join(ROOT, "src/edit3d/edit3d.js"), encoding="utf-8").read()
    js += open(os.path.join(ROOT, "src/edit3d/relieve.js"), encoding="utf-8").read()
    js += open(os.path.join(ROOT, "src/edit3d/paquete.js"), encoding="utf-8").read()
    js += open(os.path.join(ROOT, "src/edit3d/pista.js"), encoding="utf-8").read()
    js += open(os.path.join(ROOT, "src/edit3d/tramo.js"), encoding="utf-8").read()
    js += open(os.path.join(ROOT, "src/edit3d/suelo.js"), encoding="utf-8").read()
    js += open(os.path.join(ROOT, "src/edit3d/cielo.js"), encoding="utf-8").read()
    js += open(os.path.join(ROOT, "src/edit3d/rocas.js"), encoding="utf-8").read()
    js += open(os.path.join(ROOT, "src/edit3d/auto.js"), encoding="utf-8").read()
    js += open(os.path.join(ROOT, "src/edit3d/rio.js"), encoding="utf-8").read()
    js += open(os.path.join(ROOT, "src/edit3d/foto.js"), encoding="utf-8").read()
    js += open(os.path.join(ROOT, "src/edit3d/paredon.js"), encoding="utf-8").read()
    js += open(os.path.join(ROOT, "src/edit3d/ondas.js"), encoding="utf-8").read()
    assert js.count("__ED3_PRE__") == 1
    F = {"foto_gramilla": base64.b64encode(open(os.path.join(ROOT, "src/edit3d/fotos/pasto_gramilla.webp"), "rb").read()).decode()}
    F["granito"] = base64.b64encode(open(os.path.join(ROOT, "src/edit3d/fotos/granito.webp"), "rb").read()).decode()   # tools/vegetacion/granito.py
    for t in ("rocky_terrain_02", "rocky_terrain_03", "rocks_ground_02", "rocks_ground_05", "marble_cliff_06"):
        for q in ("", "_h"):
            F["foto_" + t + q] = base64.b64encode(open(os.path.join(ROOT, "src/edit3d/fotos/" + t + q + ".webp"), "rb").read()).decode()
    js = js.replace("__ED3_FOTO__", json.dumps(F))
    return js.replace("__ED3_PTX__", json.dumps(V["tex"])).replace("__ED3_PRE__", json.dumps(pre, ensure_ascii=False))


f = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(f, encoding="utf-8").read()
if "/*ED3-BEGIN*/" in s:
    s = re.sub(r"  /\*ED3-BEGIN\*/.*?/\*ED3-END\*/\n", lambda m: "  /*ED3-BEGIN*/\n" + leer_js() + "  /*ED3-END*/\n", s, flags=re.S)
    open(f, "w", encoding="utf-8").write(s); print("OK editor 3D (actualizado)"); sys.exit()


def rep(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:120])
    s = s.replace(a, b)


js = leer_js()
rep("  // src/main.js\n", "  /*ED3-BEGIN*/\n" + js + "  /*ED3-END*/\n  // src/main.js\n")
# datos del tramo que necesita el editor (traza, marco geográfico y zonas)
# foto satelital original y dirección del sol, para sacar las rocas
rep("o(\"albedo\");", "o(\"albedo\"), Le.foto = { sat: i2.sat, sun: an.sun };")
rep("if (__eo) { await expOnlyFlow(o, e); }", "rfFoto(o);\n      o.__te = { path: i2, frame: n.frame, zonas: zonasClone(ov ? ov.zonas || null : settings.zonas) };\n      if (__eo) { await expOnlyFlow(o, e); }")
# bucle, teclado y mouse
rep("    if (t.replay) return replayFrame(i2, t);\n", "    if (t.replay) return replayFrame(i2, t);\n    if (t.edit3d) return ed3Tick(i2, t);\n")
rep("if (!game || game.replay) return;\n    const t = actionOf(i2.code);", "if (!game || game.replay || game.edit3d) return;\n    const t = actionOf(i2.code);")
rep("if (!game || ev.button !== 0) return;\n      last =", "if (!game || game.edit3d || ev.button !== 0) return;\n      last =")
rep("  function stopGame() {\n    if (game) {\n", "  function stopGame() {\n    if (game) {\n      ed3Exit();\n")
# al empezar: cargar lo que ya estaba puesto en este tramo
rep("bindLookMouse(game.scene.renderer.domElement), initPace()", "ed3Load(i2).then(() => game && game.world === i2 && (ed3Sync(), ed3Ground(), riVista(), ed3Auto(), ed3Obst(), prVer(), ondaVista(), fiCarga(i2))).catch((x2) => console.error(x2)), bindLookMouse(game.scene.renderer.domElement), initPace()")
# relieve: la altura del mundo suma lo esculpido
rep("    function Et(F, $, it, ot) {\n", "    const __esc = { f: null };\n    function Et(F, $, it, ot) {\n      return __esc.f ? Et0(F, $, it, ot) + __esc.f(F, $) : Et0(F, $, it, ot);\n    }\n    function Et0(F, $, it, ot) {\n")
rep("      heightNoMicro: Gt,\n", "      heightNoMicro: Gt,\n      __esc,\n")
rep("        if (near) continue;\n        const y = w.height(x2, z);", "        if (near || w.__noPasto && w.__noPasto(x2, z)) continue;\n        const y = w.height(x2, z);")
# texturas reales del paquete en lugar de las calculadas
rep("  function texJob(fn, ...args) {\n", """  function texJob(fn, ...args) {
    if (fn === "makeGroundTexture" && typeof pkListo !== "undefined") {
      const kp = "pk:" + args[0] + ":" + args[1];
      let q = cache.get(kp);
      if (!q) {
        q = pkListo.then(() => pkTex(args[0], args[1])).catch((e) => (console.warn("textura del paquete " + args[0] + ":", e), null)).then((r) => r || texJob0(fn, PK_ALIAS[args[0]] || args[0], ...args.slice(1)));
        cache.set(kp, q);
      }
      return q;
    }
    return texJob0(fn, ...args);
  }
  texJob.limpiar = () => cache.clear();
  function texJob0(fn, ...args) {
""")
# tipo de pista al generar
rep("""<option value="0">Ripio</option><option value="1">Tierra</option></select>';\n""", """<option value="0">Según el mapa: ripio</option><option value="1">Según el mapa: tierra</option>' + ["Ripio", "Tierra", "Pavimento"].map((g) => '<optgroup label="' + g + '">' + Object.keys(CM).filter((k) => CM[k].g === g).map((k) => '<option value="' + k + '">' + CM[k].nombre + "</option>").join("") + "</optgroup>").join("") + "</select>";\n""")
rep("    t.value = String(settings.roadSurface | 0);\n", "    t.value = String(settings.roadSurface | 0);\n    try {\n      const p = localStorage.getItem(\"rbrte.pista\");\n      CM[p] && (t.value = p);\n    } catch {\n    }\n")
rep("      settings.roadSurface = parseInt(t.value, 10) || 0;\n", "      const cm = CM[t.value];\n      settings.roadSurface = cm ? cm.surf === 1 ? 1 : 0 : parseInt(t.value, 10) || 0;\n      try {\n        cm ? localStorage.setItem(\"rbrte.pista\", t.value) : localStorage.removeItem(\"rbrte.pista\");\n      } catch {\n      }\n")
# pintura en el sombreador del terreno
rep("      tLayB: { value: texs.layB },\n", "      tLayB: { value: texs.layB },\n      tPint: { value: ED3_T0() },\n      tPLay: { value: ED3_T1() },\n      uPint: { value: new Vector4() },\n      uPSc: { value: new Array(32).fill(0.3) },\n      uPFo: { value: new Array(32).fill(0) },\n      uPena: { value: 0 },\n      tCer: { value: ED3_T0() },\n      uCer: { value: new Vector4() },\n      tFi: { value: ED3_T1() },\n      tFiX: { value: ED3_T0() },\n      uFi: { value: new Vector4() },\n      uCerS: { value: 0 },\n      uCinta: { value: new Vector2() },\n")
rep("  function makeCoarseSampler(c) {\n", "  var ED3_T0 = () => { const t = new DataTexture(new Uint8Array(4), 1, 1, RGBAFormat); t.needsUpdate = true; return t; }, ED3_T1 = () => { const t = new DataArrayTexture(new Uint8Array(4), 1, 1, 1); t.needsUpdate = true; return t; };\n  function makeCoarseSampler(c) {\n")
rep("  vec3 macro = texture2D(tAlb, (xz - uAlbXf.xy) * uAlbXf.zw).rgb;\n", """  vec3 macro = texture2D(tAlb, (xz - uAlbXf.xy) * uAlbXf.zw).rgb;
  // foto fina por cuadros: multiplica, 0.5 = igual (src/edit3d/foto.js)
  float fiL = 1.0;
  if (uFi.w > 0.0) {
    vec2 fc = (xz - uFi.xy) * uFi.z, fk = floor(fc);
    ivec2 fz = textureSize(tFiX, 0);
    vec2 fdx = dFdx(xz) * uFi.z * 0.9765625, fdy = dFdy(xz) * uFi.z * 0.9765625;
    if (fk.x >= 0.0 && fk.y >= 0.0 && fk.x < float(fz.x) && fk.y < float(fz.y)) {
      float fl = floor(texelFetch(tFiX, ivec2(fk), 0).r * 255.0 + 0.5);
      if (fl > 0.5) fiL = textureGrad(tFi, vec3((fc - fk) * 0.9765625 + 0.01171875, fl - 1.0), fdx, fdy).r * 2.0;
    }
    fiL *= fiL;
  }
""")
rep("  float roadAll = 1.0 - smoothstep(hw + sh * 0.25 + en, hw + sh * 0.7 + en, a);\n", "  float roadAll = 1.0 - smoothstep(hw + sh * 0.25 + en, hw + sh * 0.7 + en, a);\n  macro *= mix(fiL, 1.0, roadAll);\n")
rep("uniform sampler2D tAlb, tSplat, tAux;\nuniform highp sampler2DArray tLayA, tLayB;\n", "uniform sampler2D tAlb, tSplat, tAux;\nuniform highp sampler2DArray tLayA, tLayB, tPLay;\nuniform mediump sampler2DArray tFi;\nuniform highp sampler2D tFiX;\nuniform vec4 uFi;\nuniform highp sampler2D tPint;\nuniform vec4 uPint;\nuniform float uPSc[32];\nuniform float uPFo[32];\nuniform float uPena;\nuniform sampler2D tCer;\nuniform vec4 uCer;\nuniform float uCerS;\nuniform vec2 uCinta;\n")
# las laderas se ven de roca a partir de los 48 grados; a los 60, roca pura (suelo.js) con su color propio
rep("max(smoothstep(0.82, 0.62, Ng.y), smoothstep(0.25, 0.75, AUX.a))", "max(smoothstep(0.68, 0.5, Ng.y), smoothstep(0.25, 0.75, AUX.a))")
rep("  diffuseColor.rgb = col;\n  tRough = mix(0.92", """  float pinK = 0.0, pinE = 0.0;
  vec3 fotoC = macro;
  if (uCerS > 0.0) {
    // cerros lejanos: monte visto de lejos, con la sombra de las copas ya dibujada
    float ce = texture2D(tCer, (xz - uCer.xy) * uCer.zw).r * (1.0 - roadAll);
    pinE = ce;
    if (ce > 0.004) {
      vec4 mc = textureGrad(tPLay, vec3(xz * uCerS, 30.0), pdx * uCerS, pdy * uCerS);
      float ck = smoothstep(-0.12, 0.12, ce * 1.3 - 1.15 + mc.a);
      col = mix(col, mc.rgb * (0.78 + 0.3 * tvn(xz * 0.021) + 0.14 * tvn(xz * 0.09)), ck);
      pinK = ck;
    }
  }
  float penR = 0.0;
  float penK = uPena * (1.0 - roadAll) * smoothstep(0.66, 0.5, Ng.y + (tvn(xz * 0.7) - 0.5) * 0.06);
  if (penK > 0.0) {
    vec3 b3 = pow(abs(Ng), vec3(4.0)); float ex = b3.x / max(b3.x + b3.z, 1e-4);
    vec4 r1 = textureGrad(tPLay, vec3(wp.zy * 0.125, 31.0), vec2(pdx.y, wyx) * 0.125, vec2(pdy.y, wyy) * 0.125), r2 = textureGrad(tPLay, vec3(wp.xy * 0.125 + 0.37, 31.0), vec2(pdx.x, wyx) * 0.125, vec2(pdy.x, wyy) * 0.125);
    if (pinE > 0.0) {
      // lejos, la roca va cuatro veces más grande para que no se note que se repite
      r1 = mix(r1, textureGrad(tPLay, vec3(wp.zy * 0.03125, 31.0), vec2(pdx.y, wyx) * 0.03125, vec2(pdy.y, wyy) * 0.03125), pinE);
      r2 = mix(r2, textureGrad(tPLay, vec3(wp.xy * 0.03125 + 0.37, 31.0), vec2(pdx.x, wyx) * 0.03125, vec2(pdy.x, wyy) * 0.03125), pinE);
    }
    vec4 rc = mix(r2, r1, smoothstep(0.35, 0.65, ex));
    float pt = mix(1.1, -0.1, penK);
    float rk = smoothstep(pt - 0.15, pt + 0.15, rc.a);
    col = mix(col, rc.rgb * (0.75 + 0.3 * tvn(xz * 0.11) + 0.15 * tvn(wp.xy * 0.5)), rk);
    pinK = max(pinK, rk); penR = rk;
  }
  if (uPint.w > 0.5) {
    vec2 pu = (xz - uPint.xy) / uPint.z - 0.5; ivec2 pb = ivec2(floor(pu)), ps = textureSize(tPint, 0); vec2 pf = fract(pu);
    vec3 an = abs(Ng); vec2 q = xz, qx = pdx, qy = pdy;
    if (an.y < 0.6) { if (an.x > an.z) { q = wp.zy; qx = vec2(pdx.y, wyx); qy = vec2(pdy.y, wyy); } else { q = wp.xy; qx = vec2(pdx.x, wyx); qy = vec2(pdy.x, wyy); } }
    vec4 pc4 = vec4(0.0); float pw = 0.0, ps1 = 0.0;
    // cuánto tapa acá la cinta de la pista: los tipos de pista pintados (escala negativa) se ven en su propia cinta
    float cin = uCinta.x > 0.0 ? 1.0 - smoothstep(hw + 0.15, uCinta.x - 0.02, a) : 0.0;
    // al lado de la cinta, el pavimento se filtra un poco entre texeles: ahí manda la banquina, si la hay
    vec4 fl4 = vec4(0.0); float flw = 0.0; bool orilla = uCinta.x > 0.0 && a < hw + 2.6;
    for (int i = 0; i < 8; i++) {
      ivec2 o = ivec2(i & 1, (i >> 1) & 1), e = pb + o;
      if (e.x < 0 || e.y < 0 || e.x >= ps.x || e.y >= ps.y) continue;
      vec4 tq = texelFetch(tPint, e, 0); vec2 t = i < 4 ? tq.rg : tq.ba;
      // la pintura automática no tapa la pista ni la roca de las laderas (salvo la de los costados, que marca 0,0001); la hecha a mano sí
      float fo1 = uPFo[int(t.r * 255.0 + 0.5)];
      if (fo1 > 0.0) t.g *= (fo1 > 0.001 ? 1.0 - penR : 1.0) * smoothstep(hw + 0.1, hw + 0.8, a);
      float w = t.g * (o.x == 1 ? pf.x : 1.0 - pf.x) * (o.y == 1 ? pf.y : 1.0 - pf.y);
      if (w > 0.0) { int id = int(t.r * 255.0 + 0.5); float s = uPSc[id]; bool filt = s < 0.0 && orilla; if (s < 0.0) { ps1 += w * cin; w *= 1.0 - cin; s = -s; } vec4 tx = textureGrad(tPLay, vec3(q * s, float(id)), qx * s, qy * s);
        // texturas automáticas: el dibujo es de la textura y el color, en su mayor parte, el de la foto en ese lugar
        if (uPFo[id] > 0.0) tx.rgb *= mix(vec3(1.0), clamp(fotoC / max(textureLod(tPLay, vec3(0.5, 0.5, float(id)), 12.0).rgb, vec3(0.02)), 0.25, 2.5), uPFo[id]);
        if (filt) { fl4 += w * tx; flw += w; } else { pc4 += w * tx; pw += w; } }
    }
    if (flw > 0.0) { float kf = smoothstep(0.01, 0.1, pw); pc4 += fl4 * (1.0 - kf); pw += flw * (1.0 - kf); ps1 += flw * kf; }
    if (pw > 0.0) {
      vec3 pc = pc4.rgb / pw;
      // la intensidad manda; el relieve de la textura solo la acentúa un poco: primero asoman las partes altas
      float p1 = clamp(pw / max(1.0 - ps1, 0.004), 0.0, 1.0);
      float pk = clamp(p1 + (pc4.a / pw - 0.5) * 1.6 * p1 * (1.0 - p1), 0.0, 1.0);
      // debajo de la cinta de la pista va entera: la que se abre es la cinta
      pk = mix(pk, smoothstep(0.0, 0.04, p1), cin * uCinta.y);
      col = mix(col, pc * (0.8 + 0.25 * tvn(xz * 0.19) + 0.15 * tvn(xz * 0.63)), pk);
      pinK = max(pinK, pk);
    }
  }
  diffuseColor.rgb = col;
  tRough = mix(0.92""")
rep("  vec2 nxy = dN * nrmF * max(k, roadAll * detF);\n", "  vec2 nxy = dN * nrmF * max(k, roadAll * detF) * (1.0 - pinK * 0.8);\n")
# ondulado del ripio: el terreno común va apenas abajo de la malla fina, y el camino exportado lleva más filas
rep('return sp < 0.45 ? this.hFine : sp < 1.9 ? this.hMid : this.coarse;', 'return sp < 1.9 ? ondaTerr(sp < 0.45 ? this.hFine : this.hMid) : ondaTerr(this.coarse, true);')
rep('v = [], f = [], uvm = [];\n      const mic =', 'v = [], f = [], uvm = [], SS = suya ? ondaFilas(L, ns, M) : Array.from({ length: ns }, (q, k) => Math.min(L, k * L / (ns - 1)));\n      const mic =')
rep('for (let k = 0; k < ns; k++) {\n        const s = Math.min(L, k * L / (ns - 1)), p = at(s)', 'for (let k = 0; k < SS.length; k++) {\n        const s = SS[k], p = at(s)')
rep('quads: f.length / 4, filas: ns };', 'quads: f.length / 4, filas: ns, paso: SS.length > ns ? L / (ns - 1) : void 0 };')
# línea fantasma: donde la distancia al eje salta de la banda izquierda (-) a "lejos" (+) pasaba por 0 y dibujaba un camino finito
rep("  float off = vRoad.x, a = abs(off), sR = vRoad.y;\n", "  float off = length(gOff) < 2.5 ? vRoad.x : 50.0, a = abs(off), sR = vRoad.y;\n")
css = """#ed3{user-select:none;position:absolute;right:0;top:0;bottom:0;width:min(330px,88vw);z-index:40;background:#0f151cf2;border-left:1px solid var(--line);display:none;flex-direction:column;font-size:13px}
.ed3on #ed3{display:flex}.ed3on .hud{display:none!important}#ed3 h4{margin:12px 0 6px;font-size:13px}#ed3 header{display:flex;gap:6px;align-items:center;padding:8px 10px;border-bottom:1px solid var(--line)}#ed3 header b{flex:1}
#ed3tabs{display:grid;grid-template-columns:repeat(4,1fr);border-bottom:1px solid var(--line)}#ed3tabs button{background:none;border:0;color:inherit;padding:9px 0;font-size:11.5px;cursor:pointer;border-bottom:2px solid transparent}#ed3tabs button.on{border-color:var(--accent,#4cc2ff);background:#1a2530}
#ed3body{flex:1;overflow:auto;padding:10px;display:flex;flex-direction:column;gap:7px}#ed3body>*{flex:none}#ed3 footer{padding:7px 10px;border-top:1px solid var(--line);font-size:12px}#ed3msg{color:var(--warn,#ffa24c);min-height:0}
.ed3r{display:grid;grid-template-columns:104px 1fr auto;gap:8px;align-items:center}.ed3r input,.ed3r select{min-width:0;width:100%;box-sizing:border-box}.ed3r output{min-width:52px;text-align:right;font-variant-numeric:tabular-nums}.ed3r select,.ed3r input[type=text],.ed3r input[type=number]{grid-column:2/4}.ed3c{display:flex;gap:8px;align-items:center}
.ed3s{display:flex;margin:6px 0;border:1px solid var(--line);border-radius:8px;overflow:hidden}.ed3s button{flex:1;background:#18212b;border:0;color:inherit;padding:8px;cursor:pointer;font:inherit}.ed3s button.on{background:#1f6fa8;color:#fff}.ed3m>div{display:flex;align-items:center;gap:6px;margin:3px 0;font-size:12px}.ed3m img,.ed3m i{width:26px;height:26px;object-fit:contain}.ed3m span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.ed3m button{background:none;border:0;color:inherit;cursor:pointer;padding:4px 6px}.ed3g{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}.ed3g button{background:#18212b;border:1px solid var(--line);border-radius:7px;color:inherit;padding:3px;cursor:pointer;min-width:0}.ed3g button.on{border-color:var(--accent,#4cc2ff);background:#1d3345}.ed3g img,.ed3g i{display:block;width:100%;aspect-ratio:1;object-fit:contain;font-size:30px;font-style:normal;line-height:1.9}.ed3g span{display:block;font-size:10.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ed3b{display:flex;gap:6px;flex-wrap:wrap}.ed3t{height:120px;border-radius:7px;background-size:60px 60px}
@media(max-width:700px){#ed3{top:auto;left:0;width:auto;height:52vh;border-left:0;border-top:1px solid var(--line)}#ed3.min{height:auto}#ed3.min #ed3body,#ed3.min footer{display:none}}@media(min-width:701px){#ed3min{display:none}}
"""
i = s.index("</style>")
s = s[:i] + css + s[i:]
rep('  <button class="hud panel" id="btnExport"', """  <button class="hud panel" id="btnEdit3d" title="Insertar y mover objetos, pintar piedras y vegetación, cambiar texturas" style="top:224px;left:14px;padding:4px 10px;font-size:12px;pointer-events:auto;cursor:pointer;color:inherit">✏ Editar en 3D</button>
  <div id="ed3"><header><b>Editar en 3D</b><button class="btn small" id="ed3undo" title="Deshacer (Ctrl+Z)" aria-label="Deshacer">↶</button><button class="btn small" id="ed3redo" title="Rehacer (Ctrl+Y)" aria-label="Rehacer">↷</button><button class="btn small" id="ed3save" title="Guardar el tramo completo en un archivo (trazado, relieve, objetos y texturas)" aria-label="Guardar tramo completo">💾</button><button class="btn small" id="ed3exp">📦 Exportar</button><button class="btn small primary" id="ed3out">Listo</button><button class="btn small" id="ed3min" aria-label="Achicar panel">▾</button></header>
    <div id="ed3tabs"><button data-t="sel">Mover</button><button data-t="ins">Insertar</button><button data-t="ve">Vegetación</button><button data-t="br">Piedras</button><button data-t="pa">Paredones</button><button data-t="bo">Borrar</button><button data-t="re">Relieve</button><button data-t="pi">Pintar</button><button data-t="al">Camino</button><button data-t="ri">Ríos</button><button data-t="tex">Texturas</button><button data-t="ci">Cielo</button></div>
    <div id="ed3body"></div><footer><div id="ed3msg" role="status"></div><div id="ed3cnt"></div></footer></div>
  <button class="hud panel" id="btnExport\"""")
# exportación automática: Track ID en el diálogo
rep('    <label>Resolución de la malla <select id="expStep">', '    <label>Detalle de malla junto a la pista <select id="expMalla"><option value="liviana">liviana</option><option value="" selected>normal</option><option value="alta">alta (PC potente)</option></select></label>\n    <label>Track ID de RBR <input type="number" id="expId" min="1" max="9999" placeholder="automático"></label>\n    <label>Brillo en RBR <select id="expBri"><option value="0.8">más oscuro</option><option value="1" selected>normal</option><option value="1.2">más claro</option></select></label>\n    <label>Colores en RBR <select id="expSat"><option value="0.75">suaves</option><option value="1" selected>normales</option><option value="1.3">intensos</option></select></label>\n    <label>Sombras y detalle en RBR <select id="expDet"><option value="0">sin sombras</option><option value="0.6">suaves</option><option value="1" selected>normales</option><option value="1.35">marcadas</option></select></label>\n    <label>Resolución de la malla <select id="expStep">')
open(f, "w", encoding="utf-8").write(s)
print("OK editor 3D")
