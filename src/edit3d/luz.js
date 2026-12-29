  // src/edit3d/luz.js
  // Luz global horneada. Un trazador de caminos en la placa de video recorre el relieve, los árboles y las construcciones:
  // desde cada punto del suelo salen rayos al azar, rebotan hasta tres veces y se promedia lo que traen. El resultado queda en
  // una textura (luz que rebota, cuánto cielo se ve, sombra del sol y altura del suelo) que después solo se lee.
  // Al final, el acabado de la imagen: resplandor, viñeta y grano.
  LZ.si = (() => { try { return localStorage.getItem("rbrte.luz") !== "no"; } catch { return true; } })();
  var LZ_VERT = "out vec2 vU; void main() { vU = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }";
  var LZ_FRAG = `precision highp float; precision highp int;
layout(location = 0) out vec4 o0; layout(location = 1) out vec4 o1;
uniform sampler2D tH, tO, tA, tP0, tP1;
uniform vec4 uXf, uAlb; uniform vec3 uSol, uEs, uEc; uniform float uC, uTope, uN; uniform ivec2 uT;
uint sem;
float az() { sem = sem * 747796405u + 2891336453u; uint w = ((sem >> ((sem >> 28u) + 4u)) ^ sem) * 277803737u; w = (w >> 22u) ^ w; return float(w >> 8u) / 16777216.0; }
float cel(ivec2 p) { return texelFetch(tH, clamp(p, ivec2(0), uT - 1), 0).r; }
float alt(vec2 g) { g -= 0.5; vec2 f = fract(g); ivec2 i = ivec2(floor(g)); return mix(mix(cel(i), cel(i + ivec2(1, 0)), f.x), mix(cel(i + ivec2(0, 1)), cel(i + 1), f.x), f.y); }
vec3 nor(vec2 g) { return normalize(vec3(alt(g - vec2(1, 0)) - alt(g + vec2(1, 0)), 2.0 * uC, alt(g - vec2(0, 1)) - alt(g + vec2(0, 1)))); }
// recorre el rayo: 0 = llega al cielo, 1 = suelo, 2 = copa, 3 = construcción
int traza(vec3 o, vec3 d, int pasos, out vec3 h) {
  float t = uC * (0.35 + 0.5 * az()), s;
  for (int i = 0; i < pasos; i++) {
    vec3 p = o + d * t; vec2 g = (p.xz - uXf.xy) / uC;
    if (p.y > uTope || g.x < 0.0 || g.y < 0.0 || g.x >= float(uT.x) || g.y >= float(uT.y)) return 0;
    s = max(uC * 0.8, t * 0.09);
    if (p.y < alt(g)) { h = p; return 1; }
    vec4 c = texelFetch(tO, ivec2(g), 0);
    if (c.z > 0.0 && p.y < c.x && p.y > c.y) { if (c.z > 5.0) { h = p; return 3; } if (az() > exp(-c.z * s)) { h = p; return 2; } }
    t += s;
  }
  return 0;
}
vec3 coseno(vec3 n) { float a = 6.2831853 * az(), z = 2.0 * az() - 1.0, r = sqrt(max(0.0, 1.0 - z * z)); return normalize(n + 0.999 * vec3(r * cos(a), z, r * sin(a))); }
vec3 haciaSol() { return normalize(uSol + 0.012 * (vec3(az(), az(), az()) * 2.0 - 1.0)); }
void main() {
  ivec2 q = ivec2(gl_FragCoord.xy); vec2 g = vec2(q) + 0.5 + (vec2(az(), az()) - 0.5) * 0.0;
  sem = uint(q.x) * 1973u + uint(q.y) * 9277u * 7u + uint(uN) * 26699u + 1u; az(); az();
  g += vec2(az(), az()) - 0.5;
  vec3 n = nor(g), o = vec3(uXf.x + g.x * uC, alt(g) + 0.12, uXf.y + g.y * uC) + n * 0.12, h, luz = vec3(0.0), th = vec3(1.0), p = o;
  float cielo = 0.0, sol = traza(o, haciaSol(), 56, h) == 0 ? 1.0 : 0.0;
  for (int b = 0; b < 3; b++) {
    int k = traza(p, coseno(n), b == 0 ? 52 : 34, h);
    if (k == 0) { if (b == 0) cielo = 1.0; else luz += th * uEc; break; }
    if (k == 2) { th *= vec3(0.055, 0.085, 0.03); luz += th * (0.35 * uEs + 0.5 * uEc); break; }
    if (k == 3) { th *= 0.4; luz += th * (0.3 * uEs + 0.5 * uEc); break; }
    vec2 e = (h.xz - uXf.xy) / uC; n = nor(e); p = vec3(h.x, alt(e) + 0.12, h.z) + n * 0.12;
    vec3 a = texture(tA, (h.xz - uAlb.xy) * uAlb.zw).rgb; th *= min(a * 1.15, vec3(0.7));
    vec3 s = haciaSol(), x; float l = max(0.0, dot(n, s));
    if (l > 0.0 && traza(p, s, 34, x) == 0) luz += th * uEs * l;
  }
  luz = min(luz, uEs);
  o0 = texelFetch(tP0, q, 0) + vec4(luz, cielo); o1 = texelFetch(tP1, q, 0) + vec4(sol, 0.0, 0.0, 1.0);
}`;
  // promedio y filtro que respeta los quiebres del relieve
  var LZ_FIN = `precision highp float;
out vec4 o0; uniform sampler2D tP0, tP1, tH; uniform int uCapa; uniform float uC, uBase; uniform ivec2 uT;
void main() {
  ivec2 q = ivec2(gl_FragCoord.xy); float h = texelFetch(tH, q, 0).r, w = 0.0; vec4 s = vec4(0.0);
  int R = uCapa == 0 ? 2 : 1;
  for (int j = -R; j <= R; j++) for (int i = -R; i <= R; i++) {
    ivec2 e = clamp(q + ivec2(i, j), ivec2(0), uT - 1); float n = max(texelFetch(tP1, e, 0).a, 1.0);
    float k = exp(-float(i * i + j * j) * (uCapa == 0 ? 0.28 : 0.7)) * exp(-abs(texelFetch(tH, e, 0).r - h) / (uC * 1.2));
    s += k * (uCapa == 0 ? texelFetch(tP0, e, 0) : texelFetch(tP1, e, 0)) / n; w += k;
  }
  o0 = uCapa == 0 ? s / w : vec4(s.r / w, h - uBase, 0.0, 1.0);
}`;
  var lzTri = () => {
    const g = new BufferGeometry();
    g.setAttribute("position", new BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    g.setAttribute("uv", new BufferAttribute(new Float32Array([0, 0, 2, 0, 0, 2]), 2));
    const m = new Mesh(g), s = new Scene();
    m.frustumCulled = false, s.add(m);
    return { m, s, c: new OrthographicCamera(-1, 1, 1, -1, 0, 1), g };
  };
  function lzPinta(r, tri, mat, rt, capa = 0) {
    const a = r.getRenderTarget(), ac = r.autoClear, sh = r.shadowMap.autoUpdate;
    r.autoClear = false, r.shadowMap.autoUpdate = false;
    r.setRenderTarget(rt, capa);
    tri.m.material = mat;
    r.render(tri.s, tri.c);
    r.setRenderTarget(a), r.autoClear = ac, r.shadowMap.autoUpdate = sh;
  }
  var lzSirve = (r) => !!(r.extensions && r.extensions.has("EXT_color_buffer_float"));
  /** Lo que tapa la luz además del relieve: por celda, techo, piso y densidad (más de 5 = macizo). */
  function lzTapas(w, nx, nz, c, x0, z0, H) {
    const O = new Float32Array(nx * nz * 4), copa = (x, z, r, y1, y0, d) => {
      const i0 = Math.max(0, Math.floor((x - r - x0) / c)), i1 = Math.min(nx - 1, Math.floor((x + r - x0) / c)), j0 = Math.max(0, Math.floor((z - r - z0) / c)), j1 = Math.min(nz - 1, Math.floor((z + r - z0) / c));
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
        const q = Math.hypot(x0 + (i + 0.5) * c - x, z0 + (j + 0.5) * c - z) / r;
        if (q > 1 && r > c * 0.7) continue;
        const o = (j * nx + i) * 4, m = (y1 + y0) / 2, k = Math.sqrt(Math.max(0.05, 1 - q * q)), a = m + (y1 - m) * k, b = m - (m - y0) * k;
        if (O[o + 2] > 5) continue;
        const dd = r < c * 0.7 ? d * Math.min(1, r * r * 3 / (c * c)) : d;
        O[o] = O[o + 2] ? Math.max(O[o], a) : a, O[o + 1] = O[o + 2] ? Math.min(O[o + 1], b) : b, O[o + 2] = Math.max(O[o + 2], dd);
      }
    }, T = w.v2 && w.v2.trees || { count: 0 }, suyos = typeof ed3 !== "undefined" && ed3.world === w, h = w.groundHeight || w.height;
    if (!(suyos && ed3.au.arb)) for (let i = 0; i < T.count; i++) {
      const x = T.x[i], z = T.z[i], r = Math.max(0.5, T.radius[i]), k = T.kind[i];
      if (suyos && ed3Quitado("veg", x, z)) continue;
      const y = h(x, z), al = k >= 2 ? r * 1.5 : k === 1 ? r * 4.2 : r * 3;
      copa(x, z, r, y + al, y + (k >= 2 ? 0 : al * 0.3), 0.45);
    }
    const caja = (x, z, a, b, g, y0, y1) => {
      const R = Math.hypot(a, b) / 2, co = Math.cos(g), se = Math.sin(g);
      for (let j = Math.max(0, Math.floor((z - R - z0) / c)); j <= Math.min(nz - 1, Math.floor((z + R - z0) / c)); j++) for (let i = Math.max(0, Math.floor((x - R - x0) / c)); i <= Math.min(nx - 1, Math.floor((x + R - x0) / c)); i++) {
        const dx = x0 + (i + 0.5) * c - x, dz = z0 + (j + 0.5) * c - z;
        if (Math.abs(dx * co - dz * se) > a / 2 || Math.abs(dx * se + dz * co) > b / 2) continue;
        const o = (j * nx + i) * 4;
        O[o] = Math.max(O[o + 2] > 5 ? O[o] : -1e9, y1), O[o + 1] = y0 - 1, O[o + 2] = 9;
      }
    };
    for (const B of w.buildings || []) if (!(suyos && ed3Quitado("obj", B.cx, B.cz, B.w, B.d, B.yaw))) caja(B.cx, B.cz, B.w, B.d, B.yaw, h(B.cx, B.cz), (B.y != null ? B.y : h(B.cx, B.cz)) + (B.wallH || 5) + (B.roofH || 0) * 0.5);
    if (suyos) for (const t of ed3.items) {
      if (t.k === "r") continue;
      const o = ed3.lib.get(t.ref), y = h(t.x, t.z);
      if (!o || !o.dim) {
        t.k === "v" && copa(t.x, t.z, 2.6 * t.s, y + 10 * t.s, y + 3 * t.s, 0.45);
        continue;
      }
      const e = (o.esc || 1) * t.s, a = o.dim[0] * e, b = o.dim[2] * e, al = o.dim[1] * e;
      if (al < 0.8 || o.suelo) continue;
      if (o.col === "arbol" || o.col === "arbusto" || t.k === "v") copa(t.x, t.z, Math.max(a, b) * 0.46, y + al, y + (al > 3 ? al * 0.28 : 0), al > 3 ? 0.45 : 0.7);
      else if (o.col === "edificio" && Math.min(a, b) > 2) caja(t.x, t.z, a, b, t.g || 0, y, y + al * 0.85);
    }
    return O;
  }
  /** Prepara el horno para un mundo. lado: puntos del lado más largo; ms: tiempo de cálculo seguido antes de ceder. */
  async function lzHorno(r, w, dir, lado, ms, sigue = () => true) {
    const b = w.bounds, LX = b.xMax - b.xMin, LZz = b.zMax - b.zMin, c = Math.max(0.6, Math.max(LX, LZz) / lado), nx = Math.max(8, Math.floor(LX / c)), nz = Math.max(8, Math.floor(LZz / c)), H = new Float32Array(nx * nz), hf = w.heightNoMicro || w.groundHeight || w.height;
    let t0 = performance.now(), tope = -1e9, base = 1e9;
    for (let j = 0; j < nz; j++) {
      for (let i = 0; i < nx; i++) {
        const y = H[j * nx + i] = hf(b.xMin + (i + 0.5) * c, b.zMin + (j + 0.5) * c);
        y > tope && (tope = y), y < base && (base = y);
        if ((i & 63) === 63 && performance.now() - t0 > ms) {
          await expYield();
          if (!sigue()) return null;
          t0 = performance.now();
        }
      }
    }
    const O = lzTapas(w, nx, nz, c, b.xMin, b.zMin, H);
    for (let i = 0; i < O.length; i += 4) O[i + 2] && O[i] > tope && (tope = O[i]);
    const flo = (d, f) => {
      const t = new DataTexture(d, nx, nz, f, FloatType);
      t.minFilter = t.magFilter = NearestFilter, t.needsUpdate = true;
      return t;
    }, at = computeAtmosphere(dir), al = w.v2.albedo, tA = makeImageTexture(al, { srgb: true, mips: true }), mpp = al.mPerPx;
    const rt = () => {
      const t = new WebGLRenderTarget(nx, nz, { count: 2, type: FloatType, format: RGBAFormat, minFilter: NearestFilter, magFilter: NearestFilter, depthBuffer: false });
      return t;
    };
    const K = { r, w, nx, nz, c, base, n: 0, franja: 0, tH: flo(H, RedFormat), tO: flo(O, RGBAFormat), tA, A: rt(), B: rt(), tri: lzTri(), es: at.sunColor.map((q) => q * SUN_E), ec: at.ambient.map((q) => q * SUN_E), dir: dir.clone() };
    K.U = { tH: { value: K.tH }, tO: { value: K.tO }, tA: { value: tA }, tP0: { value: null }, tP1: { value: null }, uXf: { value: new Vector4(b.xMin, b.zMin, 0, 0) }, uAlb: { value: new Vector4(al.x0 - 0.5 * mpp, al.z0 - 0.5 * mpp, 1 / (al.width * mpp), 1 / (al.height * mpp)) }, uSol: { value: K.dir }, uEs: { value: new Vector3(...K.es) }, uEc: { value: new Vector3(...K.ec) }, uC: { value: c }, uTope: { value: tope + 0.5 }, uN: { value: 0 }, uT: { value: new Vector2(nx, nz) } };
    K.mt = new ShaderMaterial({ glslVersion: GLSL3, vertexShader: LZ_VERT, fragmentShader: LZ_FRAG, uniforms: K.U, depthTest: false, depthWrite: false, blending: NoBlending, toneMapped: false });
    K.F = { tP0: { value: null }, tP1: { value: null }, tH: { value: K.tH }, uCapa: { value: 0 }, uC: { value: c }, uBase: { value: base }, uT: K.U.uT };
    K.mf = new ShaderMaterial({ glslVersion: GLSL3, vertexShader: LZ_VERT, fragmentShader: LZ_FIN, uniforms: K.F, depthTest: false, depthWrite: false, blending: NoBlending, toneMapped: false });
    const a = r.getRenderTarget(), cc = new Color(), ca = r.getClearAlpha();
    r.getClearColor(cc), r.setClearColor(0, 0);
    for (const t of [K.A, K.B]) r.setRenderTarget(t), r.clear(true, false, false);
    r.setRenderTarget(a), r.setClearColor(cc, ca);
    return K;
  }
  /** Una franja de una muestra. Devuelve true cuando se completó la muestra en todo el mapa. */
  function lzPaso(K, franjas) {
    const a = Math.floor(K.franja * K.nz / franjas), e = Math.floor((K.franja + 1) * K.nz / franjas);
    K.U.tP0.value = K.A.textures[0], K.U.tP1.value = K.A.textures[1], K.U.uN.value = K.n;
    K.B.scissorTest = true, K.B.scissor.set(0, a, K.nx, e - a);
    lzPinta(K.r, K.tri, K.mt, K.B);
    if (++K.franja < franjas) return false;
    K.franja = 0, K.n++;
    [K.A, K.B] = [K.B, K.A];
    return true;
  }
  /** Pasa lo acumulado a la textura que leen los materiales. */
  function lzCierra(K, dst) {
    dst = dst || new WebGLArrayRenderTarget(K.nx, K.nz, 2, { type: HalfFloatType, format: RGBAFormat, minFilter: LinearFilter, magFilter: LinearFilter, depthBuffer: false });
    K.F.tP0.value = K.A.textures[0], K.F.tP1.value = K.A.textures[1];
    for (let i = 0; i < 2; i++) K.F.uCapa.value = i, lzPinta(K.r, K.tri, K.mf, dst, i);
    return dst;
  }
  function lzLibera(K) {
    if (!K) return;
    for (const t of [K.tH, K.tO, K.tA, K.A, K.B, K.mt, K.mf, K.tri.g]) t.dispose();
  }
  var lzLado = () => currentQuality === "alto" ? 1536 : currentQuality === "bajo" ? 512 : 1024, LZ_N = 144;
  function lzApaga() {
    LZ.on = 0, LZ.tx = null;
    LZ.tk = (LZ.tk || 0) + 1;
    lzLibera(LZ.K), LZ.K = null, LZ.arma = false;
    LZ.rt && LZ.rt.dispose(), LZ.rt = null, LZ.w = null, LZ.rend = null;
  }
  /** Hay que rehacer la luz (cambió el relieve, un objeto…). Espera a que se deje de editar. */
  var lzSucio = () => { LZ.pide = performance.now() + 1500; };
  /** Se llama en cada cuadro del simulador o del editor. */
  function lzCuadro(S) {
    const r = S.renderer, w = S.world, ya = performance.now();
    if (!LZ.si || !w || LZ.falla) return LZ.w && lzApaga();
    if (LZ.w !== w || LZ.rend !== r) {
      lzApaga();
      if (!lzSirve(r)) return void (LZ.falla = true);
      LZ.w = w, LZ.rend = r, LZ.pide = ya + 1200;
    }
    LZ.D = S._q.shadowDistance;
    if (LZ.dir && !LZ.dir.equals(S._sunDir) && !LZ.pide) LZ.pide = ya + 600;
    // primero termina de cargar lo del editor: los árboles y objetos también tapan la luz
    if (LZ.pide && ya > LZ.pide && !LZ.arma && ed3.world === w) {
      LZ.pide = 0, LZ.arma = true, LZ.dir = S._sunDir.clone();
      lzLibera(LZ.K), LZ.K = null;
      const tk = LZ.tk;
      lzHorno(r, w, LZ.dir, lzLado(), 5, () => LZ.tk === tk).then((K) => {
        if (LZ.tk !== tk) return lzLibera(K);
        LZ.K = K, LZ.arma = false, LZ.t0 = performance.now();
      }).catch((e) => (console.error("Luz global", e), LZ.falla = true));
    }
    const K = LZ.K;
    if (!K) return;
    // manejando va de a poquito, para no quitarle cuadros al juego; en el editor, más rápido
    const f = Math.max(1, Math.round(K.nx * K.nz / (S.fijo || (ed3.on ? 26e4 : 11e4))));
    if (!lzPaso(K, f)) return;
    if (K.n === 12 || K.n === 40 || K.n >= LZ_N) {
      const nu = !LZ.rt || LZ.rt.width !== K.nx || LZ.rt.height !== K.nz;
      nu && LZ.rt && LZ.rt.dispose();
      LZ.rt = lzCierra(K, nu ? null : LZ.rt);
      const b = w.bounds;
      LZ.tx = LZ.rt.texture, LZ.xf = [b.xMin, b.zMin, 1 / (K.nx * K.c), 1 / (K.nz * K.c)], LZ.base = K.base, LZ.on = 1;
    }
    if (K.n >= LZ_N) LZ.ms = Math.round(performance.now() - LZ.t0), lzLibera(K), LZ.K = null;
  }
  /** Luz indirecta para RBR: 8 bits por canal, donde 128 es la de un campo abierto. */
  async function lzExport(world, files, J) {
    if (!LZ.si) return false;
    let r = LZ.rend && LZ.w === world ? LZ.rend : null, mio = null, K = null, rt = null;
    try {
      if (!r) r = mio = new WebGLRenderer({ antialias: false });
      if (!lzSirve(r)) return false;
      const S = game && game.world === world ? game.scene._sunDir : null, v = world.v2 && world.v2.sun, dir = S ? S.clone() : (() => {
        const p = TIME_OF_DAY_PRESETS.dia, a = v && v.reliable ? v.az + Math.PI / 2 : p.az * Math.PI / 180, e = v && v.reliable ? v.el : p.el * Math.PI / 180;
        return new Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), -Math.cos(a) * Math.cos(e));
      })();
      K = await lzHorno(r, world, dir, LZ.ladoExp || 1024, 40);
      const f = Math.max(1, Math.round(K.nx * K.nz / 26e4)), px = new Uint8Array(4);
      while (K.n < (LZ.nExp || LZ_N)) {
        // el pixel leído obliga a esperar a la placa: así no se amontona trabajo y no se cuelga
        if (lzPaso(K, f) && K.n % 2 === 0) await expYield();
        r.getContext().readPixels(0, 0, 1, 1, 6408, 5121, px);
      }
      rt = new WebGLRenderTarget(K.nx, K.nz, { type: FloatType, format: RGBAFormat, minFilter: NearestFilter, magFilter: NearestFilter, depthBuffer: false });
      K.F.tP0.value = K.A.textures[0], K.F.tP1.value = K.A.textures[1], K.F.uCapa.value = 0;
      lzPinta(r, K.tri, K.mf, rt);
      const B = new Float32Array(K.nx * K.nz * 4), o = new Uint8Array(K.nx * K.nz * 3);
      r.readRenderTargetPixels(rt, 0, 0, K.nx, K.nz, B);
      for (let i = 0; i < K.nx * K.nz; i++) for (let e = 0; e < 3; e++) o[i * 3 + e] = Math.max(0, Math.min(255, Math.round(128 * (B[i * 4 + 3] + B[i * 4 + e] / K.ec[e]))));
      files.push({ name: "luz_global.bin", data: o });
      J.luzGlobal = { file: "luz_global.bin", nx: K.nx, ny: K.nz, celda: K.c, xMin: world.bounds.xMin, yMax: -world.bounds.zMin, plano: 128, muestras: K.n, rebotes: 3 };
      return true;
    } catch (e) {
      console.error("Luz global", e);
      return false;
    } finally {
      lzLibera(K), rt && rt.dispose();
      mio && (mio.dispose(), mio.forceContextLoss());
    }
  }
  // ---- acabado
  var LZ_BAJA = "in vec2 vU; out vec4 o0; uniform sampler2D t; uniform vec2 uP; uniform float uCorte; void main() { vec3 s = vec3(0.0); float w = 0.0; for (int j = 0; j < 2; j++) for (int i = 0; i < 2; i++) { vec3 c = min(texture(t, vU + uP * (vec2(i, j) * 2.0 - 1.0)).rgb, vec3(60.0)); float l = max(c.r, max(c.g, c.b)); if (uCorte > 0.0) c *= smoothstep(uCorte * 0.6, uCorte * 1.8, l); float k = 1.0 / (1.0 + l); s += c * k; w += k; } o0 = vec4(s / w, 1.0); }";
  var LZ_SUBE = "in vec2 vU; out vec4 o0; uniform sampler2D t, tB; uniform vec2 uP; void main() { vec3 s = texture(t, vU).rgb * 4.0; for (int i = 0; i < 4; i++) { float a = float(i) * 1.5707963; vec2 d = vec2(cos(a), sin(a)); s += 2.0 * texture(t, vU + uP * d).rgb + texture(t, vU + uP * (d + vec2(-d.y, d.x))).rgb; } o0 = vec4(texture(tB, vU).rgb + s / 16.0, 1.0); }";
  var LZ_COMP = `varying vec2 vU; uniform sampler2D t, tB; uniform float uB, uT, uA; uniform vec3 uG; // exposición, contraste, color
void main() {
  vec3 c = texture2D(t, vU).rgb + texture2D(tB, vU).rgb * uB;
  vec2 d = (vU - 0.5) * vec2(mix(1.0, uA, 0.5), 1.0);
  c *= uG.x * (1.0 - 0.36 * smoothstep(0.35, 1.05, length(d)));
  gl_FragColor = vec4(c, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  float r = fract(sin(dot(gl_FragCoord.xy + mod(uT * 61.0, 97.0), vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
  vec3 f = clamp(gl_FragColor.rgb, 0.0, 1.0);
  f = mix(f, f * f * (3.0 - 2.0 * f), uG.y);
  float l = dot(f, vec3(0.3, 0.6, 0.1));
  gl_FragColor.rgb = max(mix(vec3(l), f, uG.z), 0.0);
  gl_FragColor.rgb += r * 0.022 * (1.0 - 0.6 * l);
}`;
  /** Dibuja la escena en una imagen con toda la gama de luz y le da el acabado. Devuelve false si hay que dibujar como siempre. */
  function lzAcabado(S) {
    const r = S.renderer;
    if (!LZ.si || LZ.falla || S._qName === "bajo" || r.xr.isPresenting || !lzSirve(r)) return false;
    const v = r.getDrawingBufferSize(new Vector2()), W = v.x, H = v.y;
    let P = S._lz;
    if (!P || P.W !== W || P.H !== H || P.ms !== S._q.msaa) {
      P && P.libera();
      const mk = (w, h, o = {}) => new WebGLRenderTarget(Math.max(1, w), Math.max(1, h), { type: HalfFloatType, format: RGBAFormat, minFilter: LinearFilter, magFilter: LinearFilter, depthBuffer: false, ...o }), ms = (vs, fs, u, g) => new ShaderMaterial({ glslVersion: g ? GLSL3 : null, vertexShader: vs, fragmentShader: fs, uniforms: u, depthTest: false, depthWrite: false, blending: NoBlending });
      const N = 5, D = [], Q = [];
      for (let i = 0; i < N; i++) D.push(mk(W >> i + 1, H >> i + 1)), i < N - 1 && Q.push(mk(W >> i + 1, H >> i + 1));
      P = S._lz = { W, H, ms: S._q.msaa, D, Q, tri: lzTri(), rt: mk(W, H, { depthBuffer: true, samples: S._q.msaa !== false ? 4 : 0 }), ub: { t: { value: null }, uP: { value: new Vector2() }, uCorte: { value: 0 } }, us: { t: { value: null }, tB: { value: null }, uP: { value: new Vector2() } }, uc: { t: { value: null }, tB: { value: null }, uB: { value: 0.1 }, uT: { value: 0 }, uA: { value: W / H }, uG: { value: LZ.g = LZ.g || new Vector3(1.5, 0.42, 1.1) } } };
      P.mb = ms(LZ_VERT, LZ_BAJA, P.ub, 1), P.mu = ms(LZ_VERT, LZ_SUBE, P.us, 1), P.mc = ms("varying vec2 vU; void main() { vU = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }", LZ_COMP, P.uc);
      P.libera = () => [...D, ...Q, P.rt, P.mb, P.mu, P.mc, P.tri.g].forEach((q) => q.dispose());
    }
    const a = r.getRenderTarget();
    r.setRenderTarget(P.rt), r.clear(), r.render(S.scene, S.camera), r.setRenderTarget(a);
    let t = P.rt.texture, w = W, h = H;
    P.D.forEach((d, i) => {
      // solo resplandece lo que pasa el blanco de la pantalla
      P.ub.t.value = t, P.ub.uP.value.set(0.5 / w, 0.5 / h), P.ub.uCorte.value = i ? 0 : 0.9 / r.toneMappingExposure;
      lzPinta(r, P.tri, P.mb, d);
      t = d.texture, w = d.width, h = d.height;
    });
    for (let i = P.Q.length - 1; i >= 0; i--) {
      P.us.t.value = t, P.us.tB.value = P.D[i].texture, P.us.uP.value.set(1 / w, 1 / h);
      lzPinta(r, P.tri, P.mu, P.Q[i]);
      t = P.Q[i].texture, w = P.Q[i].width, h = P.Q[i].height;
    }
    P.uc.t.value = P.rt.texture, P.uc.tB.value = t, P.uc.uT.value = S.time % 100;
    lzPinta(r, P.tri, P.mc, null);
    return true;
  }
