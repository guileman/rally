#!/usr/bin/env python3
"""Forma del nodo: rangos más amplios, dibujo del perfil con altura exagerada y comparación con el valor por defecto,
y cunetas/peralte que llegan enteros al terreno. Va después de patch_largada.py. Idempotente."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(path, encoding="utf-8").read()
if "/*FN*/" in s:
    print("nodo: ya aplicado"); sys.exit(0)

def r(a, b, n=1):
    global s
    assert s.count(a) == n, ("ancla", s.count(a), a[:90])
    s = s.replace(a, b)

# rangos
r('cr: [0, 10, 0.5, "Bombeo"', '/*FN*/cr: [0, 15, 0.5, "Bombeo"')
r('pk: [-10, 10, 0.5, "Peralte"', 'pk: [-25, 25, 0.5, "Peralte"')
for k in ("dl", "dr"):
    r(k + ': [0, 1.2, 0.05, "Profundidad"', k + ': [0, 2, 0.05, "Profundidad"')
for k in ("wl", "wr"):
    r(k + ': [0.4, 3, 0.1, "Ancho"', k + ': [0.4, 5, 0.1, "Ancho"')
# dibujo
r('h2("canvas", { width: "300", height: "96", style: "width:100%;max-width:300px;', 'h2("canvas", { width: "600", height: "320", role: "img", "aria-label": "Perfil del camino en el nodo", style: "width:100%;max-width:340px;')
a = s.index("    function drawNodeSection() {"); b = s.index("    function syncNodeCard() {")
s = s[:a] + '''    function drawNodeSection() {
      const cv = ui.nodeCv, g = cv.getContext("2d"), W = cv.width, H = cv.height;
      g.clearRect(0, 0, W, H);
      const i2 = mv.selected, a = i2 >= 0 && mv.path[i2] ? mv.path[i2].a : null;
      const hw = st.roadWidth / 2;
      // altura (m, + arriba) a "lat" metros del eje; at = forma del nodo
      const forma = (at) => {
        const cr = nodeVal(at, "cr"), pk = nodeVal(at, "pk"), C = { l: [nodeVal(at, "dl"), nodeVal(at, "wl")], r: [nodeVal(at, "dr"), nodeVal(at, "wr")] };
        return (lat) => {
          const q = Math.abs(lat), [d2, w2] = C[lat < 0 ? "l" : "r"], w = w2 / 2, lp = Math.max(-hw - 1, Math.min(hw + 1, lat));
          let y = -cr * (Math.sqrt(lat * lat + 0.04) - 0.2) - pk * lp;
          const ae = (q - hw - w) / w;
          if (ae > -1 && ae < 1) y -= d2 * 0.5 * (1 + Math.cos(Math.PI * ae));
          const x0 = nodoTalud(d2, w), x1 = Math.max(3, nodoAncho(d2, w)), t = Math.min(1, Math.max(0, (q - hw - x0) / (x1 - x0)));
          return y * (1 - t * t * (3 - 2 * t));
        };
      };
      const F2 = forma(a), F0 = forma(null), span = hw + Math.max(5.5, nodeVal(a, "wl") + 3, nodeVal(a, "wr") + 3), sc = W / 2 / span, X = (lat) => W / 2 + lat * sc, P = [];
      let lo = 0, hi = 0;
      for (let i = 0; i <= 240; i++) {
        const lat = -span + 2 * span * i / 240, y = F2(lat);
        P.push([lat, y]);
        lo = Math.min(lo, y), hi = Math.max(hi, y);
      }
      // altura exagerada hasta 6 veces; se achica solo si no entra
      const top = 62, bot = H - 34, esc = Math.min(6 * sc, (bot - top) / Math.max(0.3, hi - lo)), alto = (hi - lo) * esc, y0 = top + (bot - top - alto) / 2 + hi * esc, Y = (y) => y0 - y * esc;
      const linea = (f, d, h) => {
        g.beginPath();
        for (let i = 0; i <= 120; i++) {
          const lat = d + (h - d) * i / 120;
          i ? g.lineTo(X(lat), Y(f(lat))) : g.moveTo(X(lat), Y(f(lat)));
        }
      };
      linea(F2, -span, span);
      g.lineTo(W, H), g.lineTo(0, H), g.closePath();
      g.fillStyle = "#3a4a35", g.fill();
      // nivel del eje y forma por defecto
      g.setLineDash([4, 8]), g.lineWidth = 1.5, g.strokeStyle = "#55677d";
      g.beginPath(), g.moveTo(0, Y(0)), g.lineTo(W, Y(0)), g.stroke();
      if (a) g.setLineDash([10, 7]), g.lineWidth = 2.5, g.strokeStyle = "#ffb454", linea(F0, -span, span), g.stroke();
      g.setLineDash([]);
      g.strokeStyle = "#e6dcc3", g.lineWidth = 7, linea(F2, -hw, hw), g.stroke();
      const cm = (v) => (v > 0.005 ? "+" : v < -0.005 ? "−" : "") + Math.abs(Math.round(v * 100)) + " cm";
      g.textAlign = "center", g.font = "600 21px system-ui", g.fillStyle = "#dfe8f3";
      g.fillText("izq. " + cm(F2(-hw)), X(-hw), 28), g.fillText("der. " + cm(F2(hw)), X(hw), 28);
      g.strokeStyle = "#dfe8f3", g.lineWidth = 1;
      for (const q of [-hw, hw]) g.beginPath(), g.moveTo(X(q), 36), g.lineTo(X(q), Y(F2(q)) - 6), g.stroke();
      g.font = "19px system-ui", g.fillStyle = "#b9c7d8", g.textAlign = "left";
      g.fillText("altura ×" + (esc / sc).toFixed(esc / sc < 3 ? 1 : 0), 8, H - 10);
      if (a) g.fillStyle = "#ffb454", g.textAlign = "right", g.fillText("- - por defecto", W - 8, H - 10);
    }
''' + s[b:]
r("  /*LL-BEGIN*/\n", '''  /** Cuneta marcada: el talud arranca después de ella (si no, el terreno la rellena). Con la cuneta chica por defecto no cambia nada. */
  function nodoTalud(prof, medio) {
    const q = Math.max(0, Math.min(1, (prof - 0.1) / 0.3));
    return 0.6 + Math.max(0, 1.7 * medio - 0.6) * q;
  }
  /** Ancho mínimo, desde el borde del camino, para que entren la cuneta y su talud. */
  function nodoAncho(prof, medio) {
    return prof > 0.1 ? Math.min(10, 1.7 * medio + Math.min(1, (prof - 0.1) / 0.3) * (1 + 1.2 * prof)) : 0;
  }
  /*LL-BEGIN*/
''')
# terreno
r("let xe = f, me = K[Bt] - a.roadCrown * h3;", "let xe = f, me = K[Bt] - a.roadCrown * h3 - (dA ? Kt * pK[Bt] * (h3 + 1) : 0);")
r("          Kt < 0 ? F[Bt] = xe : $[Bt] = xe;", "          dA && (xe = Math.max(xe, nodoAncho((Kt < 0 ? dL : dR)[Bt], (Kt < 0 ? wL : wR)[Bt])));\n          Kt < 0 ? F[Bt] = xe : $[Bt] = xe;")
r("- bnk * ot, ae = (Bt - h3 - dwv) / dwv;", "- bnk * (ot > h3 + 1 ? h3 + 1 : ot < -h3 - 1 ? -h3 - 1 : ot), ae = (Bt - h3 - dwv) / dwv;")
r("let _e = (Bt - h3 - 0.6) / (Kt - h3 - 0.6);", "let x0t = dA ? Math.min(nodoTalud(dpv, dwv), Kt - h3 - 0.8) : 0.6, _e = (Bt - h3 - x0t) / (Kt - h3 - x0t);")
open(path, "w", encoding="utf-8").write(s)
print("nodo: OK")
