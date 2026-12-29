#!/usr/bin/env python3
"""Luz global horneada y acabado de imagen (src/edit3d/luz.js). Uso: python3 tools/patch_luz.py [index.html]  (después de patch_edit3d y patch_camino)"""
import sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(path, encoding="utf-8").read()


def r(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:120])
    s = s.replace(a, b)


# los materiales leen la textura de luz: las variables se cargan en cada programa, como la exposición
r('''          p_uniforms.setValue(_gl, "toneMappingExposure", _this.toneMappingExposure);
''', '''          p_uniforms.setValue(_gl, "toneMappingExposure", _this.toneMappingExposure);
          if (p_uniforms.map.tLuz) {
            const lz = LZ.on && LZ.rend === _this;
            p_uniforms.setValue(_gl, "tLuz", lz ? LZ.tx : LZ.nada, textures);
            p_uniforms.setValue(_gl, "uLuzXf", LZ.xf);
            LZ.p[0] = lz ? 1 : 0, LZ.p[1] = LZ.D, LZ.p[2] = LZ.base;
            p_uniforms.setValue(_gl, "uLuzP", LZ.p);
          }
''')
r('''    chunksInstalled = true;
''', '''    chunksInstalled = true;
    LZ.nada = new DataArrayTexture(new Uint8Array(8), 1, 1, 2);
    LZ.nada.needsUpdate = true;
    ShaderChunk.aomap_pars_fragment += `
#if defined( STANDARD ) || defined( LAMBERT )
uniform mediump sampler2DArray tLuz;
uniform vec4 uLuzXf;
uniform vec4 uLuzP; // prendida, distancia de las sombras en vivo, altura base
#endif
float lzK = 0.0;`;
    ShaderChunk.aomap_fragment += `
#if defined( STANDARD ) || defined( LAMBERT )
if (uLuzP.x > 0.5) {
  vec3 lzW = cameraPosition + (vec4(-vViewPosition, 0.0) * viewMatrix).xyz;
  vec2 lzU = (lzW.xz - uLuzXf.xy) * uLuzXf.zw, lzB = min(lzU, 1.0 - lzU);
  lzK = smoothstep(0.0, 0.03, min(lzB.x, lzB.y));
  if (lzK > 0.0) {
    vec4 lzA = texture(tLuz, vec3(lzU, 0.0)), lzC = texture(tLuz, vec3(lzU, 1.0));
    // lo horneado vale a ras del suelo: hacia arriba se va perdiendo
    float lzH = lzK * (1.0 - smoothstep(0.6, 8.0, lzW.y - uLuzP.z - lzC.g));
    float lzV = mix(1.0, lzA.a, lzH);
    reflectedLight.indirectDiffuse = reflectedLight.indirectDiffuse * lzV + lzH * lzA.rgb * diffuseColor.rgb * RECIPROCAL_PI;
    reflectedLight.indirectSpecular *= lzV;
    float lzS = mix(1.0, lzC.r, lzH * smoothstep(uLuzP.y * 0.75, uLuzP.y, length(vViewPosition)));
    reflectedLight.directDiffuse *= lzS;
    reflectedLight.directSpecular *= lzS;
  }
}
#endif`;
''')
r("  function installAtmosphereChunks() {", '''  function installAtmosphereChunks() {''')
# donde hay luz horneada, la sombra estimada del monte ya no hace falta
r("float aoT = tAO * (1.0 - 0.42 * tCanopy);", "float aoT = tAO * (1.0 - 0.42 * tCanopy * (1.0 - lzK));")
r("float cs = mix(1.0, 1.0 - 0.72 * tCanopy, tFarShadow);", "float cs = mix(1.0, 1.0 - 0.72 * tCanopy, tFarShadow * (1.0 - lzK));")
r('''      this._updateEnv();
      this.renderer.render(this.scene, this.camera);
''', '''      this._updateEnv();
      lzCuadro(this);
      if (!lzAcabado(this)) this.renderer.render(this.scene, this.camera);
''')
# cuando se guarda algo en el editor, se rehace la luz
r('''    ed3.dirty = true;
    ed3.st = setTimeout(ed3SaveNow, 500);''', '''    ed3.dirty = true;
    lzSucio();
    ed3.st = setTimeout(ed3SaveNow, 500);''')
r('<label class="chk"><input type="checkbox" id="chkMute"> Silenciar</label>', '<label class="chk"><input type="checkbox" id="chkMute"> Silenciar</label><label class="chk" title="Calcula una vez cómo rebota la luz en el tramo y la guarda. Se completa en unos segundos después de entrar."><input type="checkbox" id="chkLuz"> Luz realista</label>')
r('''  qsel("#selQuality").value = currentQuality;
''', '''  qsel("#selQuality").value = currentQuality;
  qsel("#chkLuz").checked = LZ.si;
  qsel("#chkLuz").addEventListener("change", (e) => {
    LZ.si = e.target.checked;
    try {
      localStorage.setItem("rbrte.luz", LZ.si ? "si" : "no");
    } catch {
    }
  });
''')
i = s.index("  var RallyScene = class {")
s = s[:i] + open(os.path.join(ROOT, "src/edit3d/luz.js"), encoding="utf-8").read() + s[i:]
# el estado va antes que todo: lo lee el motor
i = s.index("  var ShaderChunk = ")
s = s[:i] + "  var LZ = { on: 0, tx: null, nada: null, rend: null, xf: [0, 0, 1, 1], p: [0, 100, 0, 0], D: 100, base: 0 };\n" + s[i:]
open(path, "w", encoding="utf-8").write(s)
print("luz: OK")
