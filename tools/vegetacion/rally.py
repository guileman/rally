#!/usr/bin/env python3
"""Objetos típicos de un tramo de rally: se modelan, se hornea textura + luz (Cycles) y salen livianos.
Uso: rally.py <carpeta ambientcg> <salida.json> [id ...] [--px 1024]"""
import sys, os, glob, math, json, base64, io, tempfile
import numpy as np, bpy
from mathutils import Vector, Matrix, Euler
from PIL import Image, ImageDraw, ImageFont, ImageFilter
ACG, SAL = sys.argv[1:3]
PX = int(sys.argv[sys.argv.index("--px") + 1]) if "--px" in sys.argv else 1024
SOLO = [a for a in sys.argv[3:] if a.startswith("w_")]
TMP = tempfile.mkdtemp()
F1 = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
F1 = F1 if os.path.exists(F1) else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
R = {"tex": {}, "obj": []}
r = np.random.default_rng(5)


def letra(t): return ImageFont.truetype(F1, t)
def texto(im, xy, s, t, c):
    ImageDraw.Draw(im).text(xy, s, font=letra(t), fill=c, anchor="mm")
def lona(im, f=.05):
    """Arrugas suaves y suciedad: la lona impresa no es un color plano."""
    a = np.asarray(im.convert("RGBA")).astype(np.float32); h, w = a.shape[:2]
    n = np.asarray(Image.fromarray((r.random((9, 21)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)).astype(np.float32) / 255 - .5
    m = r.normal(0, 1, (h, w)).astype(np.float32)
    a[..., :3] *= (1 + n[..., None] * f * 4 + m[..., None] * f * .22)
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))
def guardar(k, im, q=84):
    b = io.BytesIO(); im.save(b, "WEBP", quality=q, method=6, exact=True); R["tex"][k] = base64.b64encode(b.getvalue()).decode(); return k


# ------------------------------------------------------------------ escena y materiales
def nueva():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S = bpy.context.scene; S.render.engine = "CYCLES"; S.cycles.samples = 48; S.cycles.max_bounces = 4
    S.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; b = w.node_tree.nodes["Background"]; b.inputs[0].default_value = (.86, .93, 1, 1); b.inputs[1].default_value = .78
    l = bpy.data.lights.new("s", "SUN"); l.energy = 2.7; l.angle = .3; l.color = (1, .95, .87); o = bpy.data.objects.new("s", l); S.collection.objects.link(o); o.rotation_euler = Vector((.45, -.55, .85)).to_track_quat("Z", "Y").to_euler()
    return S


def mat(tex=None, col=(1, 1, 1), esc=1., sucio=.25, eje=None):
    m = bpy.data.materials.new("m"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N, K = nt.nodes.new, nt.links.new
    d, o = N("ShaderNodeBsdfDiffuse"), N("ShaderNodeOutputMaterial"); K(d.outputs[0], o.inputs[0]); tc = N("ShaderNodeTexCoord")
    mu = N("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1; mu.inputs[7].default_value = (*col, 1); mu.clamp_result = False
    if tex:
        mp = N("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (esc,) * 3; K(tc.outputs["Object"], mp.inputs[0])
        if eje: mp.inputs["Rotation"].default_value = eje
        def im(q):
            t = N("ShaderNodeTexImage"); t.image = bpy.data.images.load(glob.glob(os.path.join(ACG, tex, "*_%s.jpg" % q))[0], check_existing=True); t.projection = "BOX"; t.projection_blend = .2; K(mp.outputs[0], t.inputs[0]); return t
        c, n = im("Color"), im("NormalGL"); n.image.colorspace_settings.name = "Non-Color"
        K(c.outputs[0], mu.inputs[6]); bw, bp = N("ShaderNodeRGBToBW"), N("ShaderNodeBump"); K(c.outputs[0], bw.inputs[0]); K(bw.outputs[0], bp.inputs["Height"]); bp.inputs["Distance"].default_value = .012 / esc; bp.inputs["Strength"].default_value = .7; K(bp.outputs[0], d.inputs["Normal"])
    else: mu.inputs[6].default_value = (1, 1, 1, 1)
    nz, cr, m2 = N("ShaderNodeTexNoise"), N("ShaderNodeMapRange"), N("ShaderNodeMix"); nz.inputs["Scale"].default_value = 3.5; nz.inputs["Detail"].default_value = 8; K(tc.outputs["Object"], nz.inputs["Vector"])
    cr.inputs[1].default_value = .35; cr.inputs[2].default_value = .7; cr.inputs[3].default_value = 1; cr.inputs[4].default_value = 1 - sucio; K(nz.outputs[0], cr.inputs[0])
    m2.data_type = "RGBA"; m2.blend_type = "MULTIPLY"; m2.inputs[0].default_value = 1; K(mu.outputs[2], m2.inputs[6]); K(cr.outputs[0], m2.inputs[7]); K(m2.outputs[2], d.inputs[0])
    return m


class Obj:
    def __init__(s): s.H, s.L = [], {}      # H: piezas a hornear; L: láminas con textura propia {clave: [(4 puntos, uv, sombra)]}

    def malla(s, V, F, m, suave=False, M=None):
        me = bpy.data.meshes.new("p"); me.from_pydata([tuple(v) for v in V], [], F); me.materials.append(m)
        o = bpy.data.objects.new("p", me); bpy.context.scene.collection.objects.link(o)
        if M is not None: me.transform(M)
        if suave: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        import bmesh
        b = bmesh.new(); b.from_mesh(me)
        if all(e.is_manifold for e in b.edges) and b.calc_volume(signed=True) < 0: bmesh.ops.reverse_faces(b, faces=b.faces[:]); b.to_mesh(me)
        b.free(); s.H.append(o); return o

    def caja(s, dx, dy, dz, p, m, rot=(0, 0, 0), sin=()):
        x, y, z = dx / 2, dy / 2, dz / 2
        V = [(a * x, b * y, c * z) for c in (-1, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        F = {"ab": (3, 2, 1, 0), "ar": (4, 5, 6, 7), "fr": (0, 1, 5, 4), "de": (1, 2, 6, 5), "at": (2, 3, 7, 6), "iz": (3, 0, 4, 7)}
        return s.malla(V, [f for k, f in F.items() if k not in sin], m, M=Matrix.Translation(p) @ Euler(rot).to_matrix().to_4x4())

    def tubo(s, P, rad, m, n=6, tapas=True, cerrado=False, cuad=None):
        P = [Vector(p) for p in P]; V, F = [], []; k = len(P); ant = None
        for i, p in enumerate(P):
            d = (P[(i + 1) % k] - P[i - 1]) if cerrado else (P[min(i + 1, k - 1)] - P[max(i - 1, 0)]); d.normalize()
            a = d.cross(Vector((0, 1, 0)) if abs(d.y) < .9 else Vector((1, 0, 0))).normalized() if ant is None else (ant - d * ant.dot(d)).normalized()
            ant = a; b = d.cross(a); ra = rad[i] if hasattr(rad, "__len__") else rad
            for j in range(n):
                g = (j + .5) / n * 2 * math.pi; c, z = math.cos(g), math.sin(g)
                if cuad: c, z = [math.copysign(abs(q) ** cuad, q) for q in (c, z)]
                V.append(p + a * c * ra + b * z * ra)
        for i in range(k if cerrado else k - 1):
            for j in range(n):
                q, w = i * n, ((i + 1) % k) * n; F.append((q + j, q + (j + 1) % n, w + (j + 1) % n, w + j))
        if tapas and not cerrado: F += [tuple(range(n))[::-1], tuple(range((k - 1) * n, k * n))]
        return s.malla(V, F, m, suave=n > 5)

    def torno(s, perfil, n, m, p=(0, 0, 0), M=None, tapas=False):
        """perfil = [(radio, z)]"""
        V = [(ra * math.cos(j / n * 2 * math.pi), ra * math.sin(j / n * 2 * math.pi), z) for ra, z in perfil for j in range(n)]; k = len(perfil)
        F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(k - 1) for j in range(n)]
        if tapas: F += [tuple(range(n))[::-1], tuple(range((k - 1) * n, k * n))]
        return s.malla(V, F, m, True, Matrix.Translation(p) @ (M or Matrix()))

    def lamina(s, k, Q, uv=((0, 0), (1, 0), (1, 1), (0, 1)), som=(1, 1, 1, 1)): s.L.setdefault(k, []).append(([Vector(q) for q in Q], uv, som))

    def cartel(s, k, w, h, p, giro=0, dos=None, som=.96):
        """Cara impresa vertical que mira a -y (girada `giro`), con dorso opcional."""
        M = Matrix.Translation(p) @ Matrix.Rotation(giro, 4, "Z"); w, h = w / 2, h / 2
        s.lamina(k, [M @ Vector(q) for q in ((-w, 0, -h), (w, 0, -h), (w, 0, h), (-w, 0, h))], som=(som,) * 4)
        if dos: s.lamina(dos, [M @ Vector(q) for q in ((w, .004, -h), (-w, .004, -h), (-w, .004, h), (w, .004, h))], som=(som * .85,) * 4)

    def salir(s, ident, nombre, col="ninguna", radio=.2, cat="rally", suelo=0, px=None, piso=True, q=82, **mas):
        partes, mats, geo = [], [], b""; todo = []
        def parte(F, I, k, alfa):
            nonlocal geo
            F, I = np.array(F, "<f4"), np.array(I, "<u2"); partes.append([len(F), len(I)]); mats.append(dict(t=k, alfa=int(alfa))); todo.append(F[:, :3]); geo += F.tobytes() + I.tobytes() + (b"\0\0" if len(I) % 2 else b"")
        if s.H:
            S = bpy.context.scene; px = px or PX
            if piso:
                p = bpy.data.meshes.new("s"); p.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)]); p.materials.append(mat(None, (.2, .17, .12), sucio=0)); S.collection.objects.link(bpy.data.objects.new("s", p))
            bpy.ops.object.select_all(action="DESELECT")
            for o in s.H: o.select_set(True)
            o = bpy.context.view_layer.objects.active = s.H[0]
            if len(s.H) > 1: bpy.ops.object.join()
            bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.004); bpy.ops.object.mode_set(mode="OBJECT")
            im = bpy.data.images.new("b", px, px)
            for m in o.data.materials: t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = im; m.node_tree.nodes.active = t
            S.render.bake.margin = 6; bpy.ops.object.bake(type="COMBINED")
            a = np.empty(px * px * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(px, px, 4)[::-1, :, :3]
            k = guardar("w_" + ident, Image.fromarray((a.clip(0, 1) * 255).astype(np.uint8)), q)
            me = o.data; me.calc_loop_triangles(); uv = me.uv_layers.active.data; V, I, H = [], [], {}
            for tr in me.loop_triangles:
                for li, vi in zip(tr.loops, tr.vertices):
                    c, n, u = me.vertices[vi].co, me.corner_normals[li].vector, uv[li].uv; key = (vi, round(u[0], 5), round(u[1], 5), round(n[0], 2), round(n[2], 2))
                    if key not in H: H[key] = len(V); V.append((c.x, c.z, -c.y, n.x, n.z, -n.y, u[0], u[1], 1.))
                    I.append(H[key])
            parte(V, I, k, 0)
        for k, L in s.L.items():
            V, I = [], []
            for Q, uv, so in L:
                n = (Q[1] - Q[0]).cross(Q[-1] - Q[0]).normalized(); b = len(V)
                for q, u, z in zip(Q, uv, so): V.append((q.x, q.z, -q.y, n.x, n.z, -n.y, u[0], u[1], z))
                I += [b, b + 1, b + 2, b, b + 2, b + 3]
            parte(V, I, k, k.startswith("a_"))
        P = np.concatenate(todo); mn, mx = P.min(0), P.max(0)
        R["obj"].append(dict(id=ident, nombre=nombre, cat=cat, col=col, radio=radio, suelo=suelo, dim=[round(float(v), 3) for v in (mx[0] - mn[0], mx[1], mx[2] - mn[2])], mats=mats, partes=partes, geo=base64.b64encode(geo).decode(), **mas))
        print("## %-26s %4d tri  %s" % (nombre, sum(p[1] for p in partes) // 3, R["obj"][-1]["dim"]), flush=True)


OBJ = {}
def obj(f): OBJ[f.__name__] = f; return f


# ------------------------------------------------------------------ largada, llegada y controles
def cuadros(im, x0, y0, x1, y1, n, a=(245, 245, 245), b=(18, 18, 20)):
    d = ImageDraw.Draw(im); l = (y1 - y0) / n
    for j in range(n):
        for i in range(int((x1 - x0) / l + .99)): d.rectangle([x0 + i * l, y0 + j * l, min(x1, x0 + (i + 1) * l), y0 + (j + 1) * l], fill=a if (i + j) % 2 else b)


def arco(ident, nombre, txt, base, vivo, bandera):
    nueva(); O = Obj(); ra = .52; A, H = 4.9, 5.0
    P = [(-A, 0, .02), (-A, 0, 1.3), (-A, 0, 2.7), (-A, 0, H - 1.5)] + [(-A + 1.5 - 1.5 * math.cos(g), 0, H - 1.5 + 1.5 * math.sin(g)) for g in (.4, .8, 1.2)] + [(-A + 1.5, 0, H), (-1.6, 0, H), (1.6, 0, H)]
    P += [(-x, y, z) for x, y, z in P[:8][::-1]]
    b, v = mat(None, base, sucio=.18), mat(None, vivo, sucio=.18)
    O.tubo(P[2:-2], ra, b, 12, False, cuad=.62)
    for s in (0, -3): O.tubo(P[s:s + 3] if s == 0 else P[-3:], [ra * 1.12, ra * 1.08, ra], v, 12, True, cuad=.62)
    for x in (-A, A):
        for y in (-1.5, 1.5): O.tubo([(x + math.copysign(.5, x), y * .2, 3.3), (x + math.copysign(1.5, x), y * 1.1, 0)], .012, mat(None, (.8, .8, .8)), 3, False)
        O.caja(1.5, 1.35, .10, (x, 0, .05), mat("Rubber004", (.9, .9, .9), 1.5))
    im = Image.new("RGB", (2048, 288), tuple(int(255 * c ** .45) for c in base)); d = ImageDraw.Draw(im)
    if bandera: cuadros(im, 0, 0, 330, 288, 4); cuadros(im, 1718, 0, 2048, 288, 4)
    else:
        for i in range(5):
            for q in (0, 1): x = 60 + i * 54 if q == 0 else 1988 - i * 54; s = 1 if q == 0 else -1; d.polygon([(x, 40), (x + 30 * s, 40), (x + 90 * s, 144), (x + 30 * s, 248), (x, 248), (x + 60 * s, 144)], fill=(255, 205, 20))
    texto(im, (1024, 146), txt, 220, (255, 255, 255)); k = guardar("p_" + ident, lona(im))
    for g in (0, math.pi): O.cartel(k, 6.9, .97, (0, -.545 if g == 0 else .545, H), g)
    im = Image.new("RGB", (192, 768), tuple(int(255 * c ** .45) for c in vivo)); t = Image.new("RGBA", (768, 192), (0, 0, 0, 0)); texto(t, (384, 98), "RALLY", 150, (255, 255, 255)); t = t.rotate(90, expand=True).resize((180, 720)); im.paste(t, (6, 24), t); k = guardar("p_%s_b" % ident, lona(im))
    for x in (-A, A):
        for g in (0, math.pi): O.cartel(k, .56, 2.0, (x, -.565 if g == 0 else .565, 1.55), g)
    O.salir(ident, nombre, "edificio", px=1024)
@obj
def w_largada(): arco("w_largada", "Arco de largada", "LARGADA", (.02, .09, .33), (.85, .45, .01), False)
@obj
def w_llegada(): arco("w_llegada", "Arco de llegada", "META", (.52, .015, .015), (.03, .03, .035), True)


def senal(fondo, tipo):
    n = 512; im = Image.new("RGB", (n, n), (235, 235, 232)); d = ImageDraw.Draw(im); d.rectangle([14, 14, n - 14, n - 14], fill=fondo); N = (15, 15, 17)
    if tipo == "reloj":
        d.ellipse([106, 122, 406, 422], outline=N, width=26); d.rectangle([238, 72, 274, 122], fill=N); d.rectangle([206, 58, 306, 84], fill=N); d.line([256, 272, 256, 176], fill=N, width=22); d.line([256, 272, 330, 316], fill=N, width=22); d.ellipse([238, 254, 274, 290], fill=N)
    elif tipo in ("cuadros", "bandera"):
        d.line([120, 80, 120, 440], fill=N, width=20)
        P = [(130 + x, 100 + 22 * math.sin(x / 270 * 6.28)) for x in range(0, 271, 6)]
        if tipo == "bandera": d.polygon(P + [(x, y + 190) for x, y in P[::-1]], fill=N)
        else:
            for i in range(6):
                for j in range(4):
                    a, b = P[int(i * 45 / 6)], P[int((i + 1) * 45 / 6)]; d.polygon([(a[0], a[1] + j * 48), (b[0], b[1] + j * 48), (b[0], b[1] + j * 48 + 48), (a[0], a[1] + j * 48 + 48)], fill=N if (i + j) % 2 else (245, 245, 245))
    elif tipo == "stop":
        d.polygon([(256 + 205 * math.cos(math.pi / 8 + k * math.pi / 4), 256 + 205 * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)], fill=(245, 245, 245)); d.polygon([(256 + 188 * math.cos(math.pi / 8 + k * math.pi / 4), 256 + 188 * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)], fill=fondo); texto(im, (256, 258), "STOP", 112, (245, 245, 245))
    else:
        for k in (-1, 0, 1): d.line([150 + k * 62, 400 + k * 14, 362 + k * 62, 112 + k * 14], fill=N, width=26)
    return im


SEN = [("w_control_aviso", "Control: aviso (amarillo)", (250, 200, 10), "reloj"), ("w_control", "Control horario (rojo)", (205, 22, 22), "reloj"), ("w_senal_largada", "Señal de largada", (205, 22, 22), "bandera"),
       ("w_senal_meta_aviso", "Aviso de meta (amarillo)", (250, 200, 10), "cuadros"), ("w_senal_meta", "Meta lanzada (rojo)", (205, 22, 22), "cuadros"), ("w_senal_stop", "STOP", (205, 22, 22), "stop"), ("w_senal_fin", "Fin de control", (222, 196, 150), "fin")]
def hacer_senal(i, n, c, t):
    nueva(); O = Obj(); g = mat("Metal032", (.75, .75, .72), 1.)
    k = guardar("p_" + i, lona(senal(c, t), .025)); D = guardar("p_dorso", Image.new("RGB", (32, 32), (150, 152, 150)))
    O.cartel(k, .8, .8, (0, -.03, 1.55), 0, D)
    for x in (-.28, .28): O.tubo([(x, 0, .03), (x, 0, 1.93)], .018, g, 5); O.tubo([(x, -.38, .02), (x, .38, .02)], .018, g, 4)
    O.tubo([(-.28, 0, .5), (.28, 0, .5)], .014, g, 4); O.caja(.55, .22, .11, (0, .2, .07), mat("Fabric030", (.9, .75, .5), 2.))
    O.salir(i, n, "ninguna", px=256)
for q in SEN: OBJ[q[0]] = lambda q=q: hacer_senal(*q)


@obj
def w_carpa():
    nueva(); O = Obj(); g = mat("Metal032", (.8, .8, .8), 1.); t = mat("Fabric030", (1.1, 1.7, 5.2), 1.5, .2); w = mat("Fabric030", (6.5, 6.5, 6.4), 1.5, .2)
    a, h, H = 1.5, 2.15, 3.05
    for x in (-a, a):
        for y in (-a, a): O.tubo([(x, y, 0), (x, y, h)], .025, g, 5, False); O.caja(.16, .16, .02, (x, y, .01), g)
    C = [(-a, -a, h), (a, -a, h), (a, a, h), (-a, a, h)]; M = [(-a * .5, -a * .5, h + .34), (a * .5, -a * .5, h + .34), (a * .5, a * .5, h + .34), (-a * .5, a * .5, h + .34)]
    V = C + M + [(0, 0, H)] + [(x * 1.03, y * 1.03, h - .3) for x, y, _ in C]
    O.malla(V, [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)] + [(4 + i, 4 + (i + 1) % 4, 8) for i in range(4)] , t)
    O.malla(V, [(9 + i, 9 + (i + 1) % 4, (i + 1) % 4, i) for i in range(4)], w)
    O.malla([(-a, a, 0), (a, a, 0), (a, a, h), (-a, a, h)], [(0, 1, 2, 3)], w)
    O.caja(1.8, .7, .04, (0, -.75, .74), mat("Concrete048", (1.1, 1.1, 1.1), 1.)); 
    for x in (-.8, .8):
        for y in (-1.02, -.48): O.tubo([(x, y, 0), (x, y, .72)], .016, g, 4, False)
    O.caja(.36, .30, .22, (.45, -.75, .87), mat(None, (.05, .05, .06)))
    for x in (-.5, .35): O.caja(.42, .42, .04, (x, .1, .45), mat(None, (.05, .16, .5))); O.caja(.42, .04, .45, (x, .3, .72), mat(None, (.05, .16, .5))); O.caja(.36, .36, .43, (x, .1, .215), mat(None, (.12, .12, .12)))
    im = Image.new("RGB", (1024, 104), (18, 44, 120)); texto(im, (512, 53), "CONTROL HORARIO", 74, (255, 255, 255)); k = guardar("p_carpa", lona(im)); O.cartel(k, 2.9, .28, (0, -1.58, h - .15))
    O.salir("w_carpa", "Carpa de cronometraje", "edificio")


# ------------------------------------------------------------------ borde del camino
@obj
def w_cinta():
    nueva(); O = Obj(); m = mat("Wood066", (1.6, 1.75, 1.9), 3.)
    O.tubo([(-2.5, 0, -.25), (-2.49, .01, 1.12)], .022, m, 5); O.tubo([(2.5, 0, -.25), (2.51, .015, 1.10)], .022, m, 5)
    im = Image.new("RGBA", (1024, 64), (245, 245, 242, 255)); d = ImageDraw.Draw(im)
    for i in range(-1, 9): d.polygon([(i * 128, 64), (i * 128 + 64, 64), (i * 128 + 104, 0), (i * 128 + 40, 0)], fill=(215, 20, 25, 255))
    k = guardar("p_cinta", lona(im.convert("RGB"), .05)); n = 10
    for z0, fl in ((.98, .13), (.58, .17)):
        P = [(-2.5 + 5 * i / n, -.025 + .02 * math.sin(i * 1.7), z0 - fl * (1 - (2 * i / n - 1) ** 2)) for i in range(n + 1)]
        for i in range(n):
            a, b = P[i], P[i + 1]; ta, tb = .014 * math.sin(i * 2.1), .014 * math.sin((i + 1) * 2.1); s0, s1 = .84 + .15 * math.sin(i * 1.3), .84 + .15 * math.sin((i + 1) * 1.3)
            O.lamina(k, [(a[0], a[1] - ta, a[2] - .037), (b[0], b[1] - tb, b[2] - .037), (b[0], b[1] + tb, b[2] + .037), (a[0], a[1] + ta, a[2] + .037)], ((i / n * 2, 0), ((i + 1) / n * 2, 0), ((i + 1) / n * 2, 1), (i / n * 2, 1)), (s0, s1, s1, s0))
    O.salir("w_cinta", "Cinta con estacas", "ninguna", px=256, linea=5)


def paja(esc=1.1, eje=None):
    """Paja: techo de paja escaneado + fibras finas de ruido estirado."""
    m = mat("ThatchedRoof001A", (2.9, 2.25, 1.08), esc, .35, eje); nt = m.node_tree; N, K = nt.nodes.new, nt.links.new
    d = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfDiffuse"); ant = d.inputs[0].links[0].from_socket
    tc = N("ShaderNodeTexCoord"); x = N("ShaderNodeMix"); x.data_type = "RGBA"; x.blend_type = "MULTIPLY"; x.inputs[0].default_value = 1; x.clamp_result = False; ult = None
    for rot, e in (((.5, .3, .2), (9, 130, 130)), ((-.4, .9, .7), (110, 11, 120)), ((.2, -.5, 1.3), (12, 100, 110))):
        mp, nz, mr = N("ShaderNodeMapping"), N("ShaderNodeTexNoise"), N("ShaderNodeMapRange"); mp.inputs["Rotation"].default_value = rot; mp.inputs["Scale"].default_value = e; nz.inputs["Scale"].default_value = 1; nz.inputs["Detail"].default_value = 2
        K(tc.outputs["Object"], mp.inputs[0]); K(mp.outputs[0], nz.inputs["Vector"]); K(nz.outputs[0], mr.inputs[0]); mr.inputs[1].default_value = .38; mr.inputs[2].default_value = .66; mr.inputs[3].default_value = .62; mr.inputs[4].default_value = 1.3
        if ult is None: ult = mr.outputs[0]
        else: q = N("ShaderNodeMath"); q.operation = "MULTIPLY"; K(ult, q.inputs[0]); K(mr.outputs[0], q.inputs[1]); ult = q.outputs[0]
    K(ant, x.inputs[6]); K(ult, x.inputs[7]); K(x.outputs[2], d.inputs[0]); return m
@obj
def w_fardo_redondo():
    nueva(); O = Obj(); M = Matrix.Rotation(math.pi / 2, 4, "X"); w = .6
    O.torno([(.60, -w), (.655, -w + .06), (.67, -w * .4), (.665, w * .4), (.655, w - .06), (.60, w)], 22, paja(1.0, (0, 0, 0)), (0, 0, .64), M)
    # caras: espiral de paja enrollada
    m = paja(1.4); nt = m.node_tree; N, K = nt.nodes.new, nt.links.new; wv = N("ShaderNodeTexWave"); wv.wave_type = "RINGS"; wv.rings_direction = "Y"; wv.inputs["Scale"].default_value = 3.1; wv.inputs["Distortion"].default_value = 4; wv.inputs["Detail"].default_value = 9; wv.inputs["Detail Scale"].default_value = 2.5; tc = N("ShaderNodeTexCoord"); mp = N("ShaderNodeMapping"); mp.inputs["Location"].default_value = (0, 0, -.64); K(tc.outputs["Object"], mp.inputs[0]); K(mp.outputs[0], wv.inputs["Vector"])
    d = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfDiffuse"); ant = d.inputs[0].links[0].from_socket; x = N("ShaderNodeMix"); x.data_type = "RGBA"; x.blend_type = "MULTIPLY"; x.inputs[0].default_value = .38; K(ant, x.inputs[6]); K(wv.outputs[0], x.inputs[7]); K(x.outputs[2], d.inputs[0])
    for s in (-1, 1): O.torno([(.60, w), (.35, w + .015), (.02, w + .0)], 22, m, (0, 0, .64), Matrix.Rotation(math.pi / 2 * s, 4, "X"))
    O.salir("w_fardo_redondo", "Fardo redondo", "arbusto", .6)
def fardo(O, L, a, h, p, giro=0, m=None):
    M = Matrix.Translation(p) @ Matrix.Rotation(giro, 4, "Z"); c = .035; V, F = [], []
    for x, q in ((-L / 2, c), (-L / 2 + c, 0), (0, -.012), (L / 2 - c, 0), (L / 2, c)):
        y, z = a / 2 - q, h / 2 - q; V += [(x, -y, -z), (x, y, -z), (x, y, z), (x, -y, z)]
    for i in range(4): F += [(i * 4 + j, i * 4 + (j + 1) % 4, i * 4 + 4 + (j + 1) % 4, i * 4 + 4 + j) for j in range(4)]
    F += [(0, 1, 2, 3)[::-1], (16, 17, 18, 19)]; O.malla(V, F, m or paja(1.6, (0, math.pi / 2, 0)), M=M)
    hilo = mat(None, (.10, .16, .45))
    for y in (-a * .25, a * .25): O.tubo([M @ Vector(q) for q in ((-L / 2 - .003, y, -h / 2), (-L / 2 - .003, y, h / 2 - .02), (-L / 2 + .04, y, h / 2 + .004), (L / 2 - .04, y, h / 2 + .004), (L / 2 + .003, y, h / 2 - .02), (L / 2 + .003, y, -h / 2))], .007, hilo, 3, False)
@obj
def w_fardo_grande(): nueva(); O = Obj(); fardo(O, 2.2, .9, .85, (0, 0, .42)); O.salir("w_fardo_grande", "Fardo rectangular grande", "barrera")
@obj
def w_fardos():
    nueva(); O = Obj(); m = paja(1.8, (0, math.pi / 2, 0))
    for i in range(3): fardo(O, 1.0, .46, .38, (-1.04 + i * 1.04, .02 * (-1) ** i, .185), .04 * (i - 1), m)
    for i in range(2): fardo(O, 1.0, .46, .38, (-.5 + i * 1.03, .02, .56), .05 - .09 * i, m)
    O.salir("w_fardos", "Hilera de fardos chicos", "arbusto", .5)


@obj
def w_valla():
    nueva(); O = Obj(); g = mat("Metal032", (1.25, 1.22, 1.15), 1., .3); L, H = 1.12, 1.08
    O.tubo([(-L, 0, .16), (-L, 0, H - .09), (-L + .09, 0, H), (L - .09, 0, H), (L, 0, H - .09), (L, 0, .16)], .019, g, 6, False); O.tubo([(-L, 0, .18), (L, 0, .18)], .016, g, 5, False)
    for i in range(1, 17): x = -L + 2 * L * i / 17; O.tubo([(x, 0, .18), (x, 0, H)], .008, g, 3, False)
    for x in (-.75, .75): O.tubo([(x, -.32, .01), (x, -.24, .05), (x, 0, .18), (x, .24, .05), (x, .32, .01)], .016, g, 4, False)
    O.salir("w_valla", "Valla metálica", "barrera", linea=2.3)


@obj
def w_hormigon():
    nueva(); O = Obj(); L = 1.0
    Pf = [(.30, 0), (.30, .08), (.17, .30), (.09, .80), (-.09, .80), (-.17, .30), (-.30, .08), (-.30, 0)]; c = mat("Concrete034", (.80, .78, .74), .8, .4); n = len(Pf)
    ro, bl = mat("Concrete034", (.80, .05, .04), .8, .45), mat("Concrete034", (1.05, 1.05, 1.02), .8, .4)
    X = [-L, -.6, -.2, .2, .6, L]
    for q in range(5):
        V = [(x, y, z) for x in X[q:q + 2] for y, z in Pf]; O.malla(V, [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(1, n - 2)], ro if q % 2 == 0 else bl); O.malla(V, [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in (0, n - 2)], c)
    V = [(x, y, z) for x in (-L, L) for y, z in Pf]; O.malla(V, [tuple(range(n))[::-1], tuple(range(n, 2 * n))], c)
    O.salir("w_hormigon", "Bloque de hormigón", "barrera", linea=2.05)


@obj
def w_neumaticos():
    nueva(); O = Obj(); gm, bl, ro = mat("Rubber004", (1.5, 1.5, 1.5), 3., .3), mat("Rubber004", (30, 30, 29), 3., .45), mat("Rubber004", (28, 1.8, 1.4), 3., .45); ra, h = .32, .205
    for x, y in ((-.66, 0), (0, .03), (.66, -.02)):
        for k in range(4):
            dx, dy = r.normal(0, .012, 2); z = k * h + .004
            m = gm if k in (0, 2) else (bl if (round(x * 2) + k) % 4 else ro)
            O.torno([(ra - .055, z + .004), (ra, z + .04), (ra, z + .165), (ra - .035, z + .197)] + ([(.235, z + .2), (.19, z + .165), (.19, z + .02)] if k == 3 else [(.24, z + .2)]), 14, m, (x + dx, y + dy, 0))
    O.salir("w_neumaticos", "Barrera de neumáticos", "arbusto", .4, linea=2.0)


def flecha(ident, nombre, s):
    nueva(); O = Obj(); im = Image.new("RGB", (768, 512), (200, 16, 20)); d = ImageDraw.Draw(im)
    for i in range(3): x = 70 + i * 220; d.polygon([(x, 40), (x + 110, 40), (x + 240, 256), (x + 110, 472), (x, 472), (x + 130, 256)], fill=(246, 246, 244))
    d.rectangle([0, 0, 767, 511], outline=(246, 246, 244), width=12)
    if s < 0: im = im.transpose(Image.FLIP_LEFT_RIGHT)
    k = guardar("p_" + ident, lona(im, .03)); D = guardar("p_dorso", Image.new("RGB", (32, 32), (150, 152, 150))); O.cartel(k, 1.2, .8, (0, -.045, 1.0), 0, D); m = mat("Wood066", (1.4, 1.5, 1.6), 3.)
    for x in (-.42, .42): O.caja(.07, .05, 1.6, (x, 0, .65), m)
    O.salir(ident, nombre, "ninguna", px=256)
@obj
def w_flecha_der(): flecha("w_flecha_der", "Flecha de curva derecha", 1)
@obj
def w_flecha_izq(): flecha("w_flecha_izq", "Flecha de curva izquierda", -1)


@obj
def w_banderas():
    nueva(); O = Obj(); g = mat(None, (.08, .08, .09)); C = [((16, 58, 150), (255, 205, 20)), ((200, 20, 24), (255, 255, 255)), ((245, 180, 10), (20, 20, 24))]
    n = 9
    im0 = Image.new("RGBA", (256 * 3, 1024), (0, 0, 0, 0))
    for q, (f, t) in enumerate(C):
        im = Image.new("RGB", (256, 1024), f); d = ImageDraw.Draw(im); tt = Image.new("RGBA", (900, 220), (0, 0, 0, 0)); texto(tt, (450, 112), "RALLY", 200, t); tt = tt.rotate(90, expand=True); im.paste(tt, (22, 70), tt); d.polygon([(0, 1024), (0, 940), (256, 850), (256, 1024)], fill=t)
        mk = Image.new("L", (256, 1024), 0); P = [(8, 1016), (8, 210)] + [(8 + 238 * math.sin(a) ** 1.3, 210 - 200 * math.sin(a * .98) ** .8 + 0) for a in np.linspace(.05, 1.0, 8)] + [(200, 20), (232, 60), (246, 130), (246, 930)]; ImageDraw.Draw(mk).polygon(P, fill=255); im = lona(im, .05).convert("RGB"); im.putalpha(mk.filter(ImageFilter.GaussianBlur(1))); im0.paste(im, (256 * q, 0))
    k = guardar("a_banderas", im0)
    for q in range(3):
        x0 = (q - 1) * 1.5; W, H = .75, 3.0; O.tubo([(x0, 0, 0), (x0, 0, 2.6), (x0 + .08, 0, 3.0), (x0 + .32, 0, 3.32), (x0 + .55, 0, 3.4)], [.018, .015, .012, .009, .006], g, 5); O.torno([(.22, 0), (.20, .06), (.05, .08)], 10, g, (x0, 0, 0))
        for i in range(n):
            a, b = i / n, (i + 1) / n; ya, yb = [.10 * math.sin(t * 4.2 + q) * t for t in (a, b)]; sa, sb = [.86 + .14 * math.cos(t * 4.2 + q) for t in (a, b)]
            O.lamina(k, [(x0 + a * W, ya, .42), (x0 + b * W, yb, .42), (x0 + b * W, yb, .42 + H), (x0 + a * W, ya, .42 + H)], (((q + a) / 3, 0), ((q + b) / 3, 0), ((q + b) / 3, 1), ((q + a) / 3, 1)), (sa, sb, sb, sa))
    O.salir("w_banderas", "Banderas publicitarias", "ninguna", px=256)


# ------------------------------------------------------------------ campo
@obj
def w_alambrado():
    nueva(); O = Obj(); m = mat("Bark001", (.75, .68, .6), 1.6, .3); f = mat("Wood066", (1.1, 1.2, 1.35), 2.5)
    for x, a in ((-3, .075), (0, .06), (3, .075)): O.tubo([(x, 0, -.3), (x + .01, .01, .6), (x + .02, 0, 1.32)], [a, a * .95, a * .88], m, 7)
    for x in (-2, -1, 1, 2): O.caja(.035, .03, 1.02, (x, 0, .72), f)
    im = Image.new("RGBA", (1024, 64), (120, 118, 112, 0)); d = ImageDraw.Draw(im); d.line([0, 32, 1024, 32], fill=(150, 148, 142, 255), width=16)
    for i in range(12): x = 40 + i * 85; d.line([x - 14, 8, x + 14, 56], fill=(120, 112, 100, 255), width=9); d.line([x + 14, 8, x - 14, 56], fill=(120, 112, 100, 255), width=9)
    k = guardar("a_alambre", im); 
    for z in (.28, .5, .72, .96, 1.2):
        for a, b in ((-3, 0), (0, 3)): O.lamina(k, [(a, -.02, z - .016), (b, -.02, z - .016), (b, -.02, z + .016), (a, -.02, z + .016)], ((0, 0), (2, 0), (2, 1), (0, 1)))
    O.salir("w_alambrado", "Alambrado rural", "ninguna", px=512, linea=6)
@obj
def w_tranquera():
    nueva(); O = Obj(); m = mat("Planks012", (1.9, 1.75, 1.6), .5, .35); t = mat("Bark001", (.7, .62, .55), 1.6); L = 1.75
    for x in (-L - .16, L + .16): O.tubo([(x, 0, -.3), (x, 0, 1.55)], [.13, .12], t, 9)
    for z in (.28, .52, .78, 1.05, 1.30): O.caja(2 * L, .035, .11, (0, 0, z), m)
    for x in (-L + .05, 0, L - .05): O.caja(.10, .04, 1.16, (x, -.037, .79), m)
    for s in (-1, 1): O.caja(math.hypot(L, 1.02), .035, .09, (s * L / 2, .036, .79), m, (0, s * math.atan2(1.02, L), 0))
    O.salir("w_tranquera", "Tranquera", "barrera")


# ------------------------------------------------------------------ gente
def persona(q, comisario=False):
    """Figura 3D sencilla fotografiada de frente."""
    S = nueva(); S.cycles.samples = 40; S.render.film_transparent = True; S.cycles.use_denoising = True
    g = np.random.default_rng(40 + q); O = Obj()
    ropa = [(.55, .03, .03), (.03, .10, .40), (.06, .06, .07), (.55, .55, .52), (.05, .22, .10), (.75, .42, .04), (.28, .30, .33), (.35, .07, .22), (.06, .30, .42), (.45, .36, .22)]
    pant = [(.035, .05, .11), (.05, .05, .055), (.26, .21, .14), (.07, .10, .17)]; piel = [(.52, .30, .20), (.42, .23, .14), (.60, .37, .26), (.30, .16, .09)]; pelo = [(.03, .02, .015), (.10, .05, .025), (.02, .02, .02), (.28, .18, .08)]
    def tela(c): m = mat("Fabric030", tuple(3.6 * x + .02 for x in c), 5., .3); nt = m.node_tree; b = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeBump"); nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 7; nz.inputs["Detail"].default_value = 3; nz.inputs["Distortion"].default_value = 1.5; b2 = nt.nodes.new("ShaderNodeBump"); b2.inputs["Distance"].default_value = .07; b2.inputs["Strength"].default_value = .8; nt.links.new(nz.outputs[0], b2.inputs["Height"]); nt.links.new(b2.outputs[0], b.inputs["Normal"]); return m
    J, P, K = tela((.85, .22, .01) if comisario else ropa[q % 10]), tela(pant[g.integers(4)]), mat(None, piel[g.integers(4)], sucio=.05); Z = mat(None, (.04, .035, .03) if g.random() < .6 else (.5, .5, .5)); C = mat(None, pelo[g.integers(4)], sucio=.4)
    h = g.uniform(.94, 1.06); fl = g.uniform(.9, 1.2); ab = g.uniform(.085, .13); 
    def piel_(pts, rad, m, sub=2):
        """Volumen continuo sobre un esqueleto (modificador Skin)."""
        me = bpy.data.meshes.new("k"); me.from_pydata([Vector(p) * h for p in pts], [(i, i + 1) for i in range(len(pts) - 1)], []); o = bpy.data.objects.new("k", me); S.collection.objects.link(o); bpy.context.view_layer.objects.active = o
        o.modifiers.new("s", "SKIN"); 
        for v, ra in zip(me.skin_vertices[0].data, rad): v.radius = (ra if hasattr(ra, "__len__") else (ra, ra))
        me.skin_vertices[0].data[0].use_root = True; md = o.modifiers.new("d", "SUBSURF"); md.levels = md.render_levels = sub; me.materials.append(m); return o
    def cuerpo(P, E, rad, m, sub=2):
        """Volumen continuo con ramas (modificador Skin): P puntos, E aristas."""
        me = bpy.data.meshes.new("k"); me.from_pydata([Vector(p) * h for p in P], E, []); o = bpy.data.objects.new("k", me); S.collection.objects.link(o); bpy.context.view_layer.objects.active = o
        o.modifiers.new("s", "SKIN").use_smooth_shade = True
        for v, ra in zip(me.skin_vertices[0].data, rad): v.radius = (ra if hasattr(ra, "__len__") else (ra, ra))
        me.skin_vertices[0].data[0].use_root = True; md = o.modifiers.new("d", "SUBSURF"); md.levels = md.render_levels = sub; me.materials.append(m); return o
    pose = 4 if comisario else g.integers(5); sep = g.uniform(.10, .17)
    pi = [(s * (sep + .015), -.03 * (s > 0) * g.random(), .0) for s in (-1, 1)]
    PP = [(0, .01, 1.02), (0, .01, .93)]; EE = [(0, 1)]; RR = [(.165 * fl, .118 * fl), (.17 * fl, .125 * fl)]
    for s, p in zip((-1, 1), pi):
        k = len(PP); PP += [(s * .092, .008, .82), (s * (.092 + sep) / 2, -.02, .50), (p[0], p[1] + .02, .14), (p[0], p[1] + .02, .05)]; EE += [(1, k), (k, k + 1), (k + 1, k + 2), (k + 2, k + 3)]; RR += [.098 * fl, .072 * fl, .062, .068]
        piel_([(p[0], p[1] + .07, .05), (p[0], p[1] - .02, .055), (p[0] + s * .02, p[1] - .15, .035), (p[0] + s * .025, p[1] - .20, .03)], [.052, .055, .05, .035], Z)
    cuerpo(PP, EE, RR, P)
    PP = [(0, .012, 1.16), (0, .012, .985), (0, .012, .93), (0, .016, 1.33), (0, .02, 1.43), (0, .02, 1.50)]; EE = [(0, 1), (1, 2), (0, 3), (3, 4), (4, 5)]; RR = [(.165 * fl, .125 * fl), (.178 * fl, .132 * fl), (.176 * fl, .13 * fl), (.175 * fl, .13 * fl), (.12, .09), (.066, .062)]
    for s in (-1, 1):
        ho = (s * .20 * fl, .018, 1.405)
        if pose == 0: co, ma = (s * .275 * fl, .035, 1.14), (s * .27, -.06, .89)
        elif pose == 1: co, ma = (s * (.36 + .05 * g.random()), -.05, 1.55), (s * (.27 + .1 * g.random()), -.12, 1.83)
        elif pose == 2: co, ma = (s * .27 * fl, -.12, 1.19), (s * .055, -.31, 1.46)
        elif pose == 3: co, ma = (s * .27 * fl, -.05, 1.14), (-s * .10, -.21, 1.19)
        else: co, ma = ((s * .275 * fl, .035, 1.14), (s * .27, -.06, .89)) if s < 0 else ((s * .40, -.06, 1.27), (s * .62, -.13, 1.45))
        k = len(PP); c_, m_ = np.array(co), np.array(ma); PP += [ho, tuple((np.array(ho) + c_) / 2), co, tuple(c_ + (m_ - c_) * .55), tuple(c_ + (m_ - c_) * .97)]; EE += [(3, k), (k, k + 1), (k + 1, k + 2), (k + 2, k + 3), (k + 3, k + 4)]; RR += [.082, .066, .058, .052, .050]
        d = Vector(ma) - Vector(co); d.normalize(); q0 = Vector(ma); piel_([tuple(q0 - d * .05), tuple(q0 + d * .02), tuple(q0 + d * .085)], [.034, .045, .030], K, 2)
    cuerpo(PP, EE, RR, J)
    if pose == 2: O.caja(.15, .02, .08, Vector((0, -.34, 1.47)) * h, mat(None, (.02, .02, .02)))
    piel_([(0, .02, 1.40), (0, .01, 1.50), (0, .0, 1.60)], [.06, .056, .056], K, 2)
    def bola(p, e, m): bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=Vector(p) * h, segments=24, ring_count=16); o = bpy.context.object; o.scale = e; o.data.materials.append(m); bpy.ops.object.shade_smooth()
    bola((0, -.01, 1.635), (.076, .092, .112), K); bola((0, -.098, 1.625), (.013, .018, .018), K)
    for s in (-1, 1): bola((s * .077, .0, 1.63), (.012, .02, .028), K); bola((s * .028, -.092, 1.652), (.011, .006, .006), mat(None, (.03, .02, .02), sucio=0))
    bola((0, -.09, 1.585), (.024, .008, .005), mat(None, (.30, .09, .07), sucio=0))
    if comisario or g.random() < .45: m = tela((.85, .22, .01) if comisario else ropa[(q * 3 + 1) % 10]); bola((0, .005, 1.685), (.086, .102, .075), m); bola((0, -.115, 1.69), (.062, .062, .010), m)
    else: bola((0, .022, 1.665), (.083, .092, .102), C)
    if comisario:
        im = mat(None, (.85, .85, .80), sucio=.1)
        for z in (1.02, 1.16): bpy.ops.mesh.primitive_cylinder_add(radius=1, depth=.045, location=(0, .005, z * h), vertices=28, end_fill_type="NOTHING"); o = bpy.context.object; o.scale = (.185 * fl, .148 * fl, 1); o.data.materials.append(im)
        O.tubo([(.62 * h, -.12, 1.30), (.62 * h, -.12, 2.02)], .011, mat(None, (.5, .4, .25)), 6); O.malla([(.62 * h + .42 * i / 6, -.12 + .05 * math.sin(i), 1.98 - .30 * j - .03 * i / 6) for i in range(7) for j in (0, 1)], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(6)], mat(None, (.9, .62, .01), sucio=.1))
    c = bpy.data.cameras.new("c"); c.type = "ORTHO"; c.ortho_scale = 2.2; o = bpy.data.objects.new("c", c); S.collection.objects.link(o); S.camera = o; a = g.uniform(-.5, .5); o.location = (math.sin(a) * 6, -math.cos(a) * 6, 1.09 + .5); o.rotation_euler = (Vector((0 if not comisario else .15, 0, 1.075)) - o.location).to_track_quat("-Z", "Y").to_euler()
    S.render.resolution_x = 256 if not comisario else 384; S.render.resolution_y = 512; S.render.resolution_percentage = 100; S.render.image_settings.file_format = "PNG"; S.render.image_settings.color_mode = "RGBA"; f = os.path.join(TMP, "p%d.png" % q); S.render.filepath = f; bpy.ops.render.render(write_still=True)
    return Image.open(f).convert("RGBA")
def sangrar(im):
    a = np.asarray(im).copy(); m = a[..., 3] > 40; b = Image.fromarray(np.where(m[..., None], a[..., :3], 0).astype(np.uint8)); w = Image.fromarray((m * 255).astype(np.uint8)); ac, aw = np.zeros(a.shape[:2] + (3,)), np.zeros(a.shape[:2] + (1,))
    for q in (2, 5, 12, 30): x, y = np.asarray(b.filter(ImageFilter.GaussianBlur(q))).astype(float), np.asarray(w.filter(ImageFilter.GaussianBlur(q))).astype(float)[..., None] / 255; k = (aw < .02) & (y > .02); ac = np.where(k, x / np.maximum(y, .02), ac); aw = np.where(k, 1, aw)
    a[..., :3] = np.where(m[..., None], a[..., :3], ac.clip(0, 255)); return Image.fromarray(a)
_g = {}
def gente():
    if not _g:
        im = Image.new("RGBA", (256 * 8, 1024), (0, 0, 0, 0))
        for q in range(16): im.paste(persona(q), (q % 8 * 256, q // 8 * 512))
        _g["k"] = guardar("a_gente", sangrar(im), 86)
    return _g["k"]
def grupo(ident, nombre, L):
    k = gente(); nueva(); O = Obj()
    for q, x, y, g in L:
        M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(g, 4, "Z"); u, v = (q % 8) / 8, 1 - (q // 8 + 1) / 2; e = .002
        O.lamina(k, [M @ Vector(p) for p in ((-.55, 0, -.03), (.55, 0, -.03), (.55, 0, 2.17), (-.55, 0, 2.17))], ((u + e, v + e), (u + .125 - e, v + e), (u + .125 - e, v + .5 - e), (u + e, v + .5 - e)))
    O.salir(ident, nombre, "ninguna", radio=.3)
@obj
def w_publico(): grupo("w_publico", "Público: grupo de 9", [(i, -2.6 + .65 * i + .1 * math.sin(i * 5), .25 * math.sin(i * 2.3) + (.5 if i % 2 else 0), .35 * math.sin(i * 1.7)) for i in range(9)])
@obj
def w_publico_chico(): grupo("w_publico_chico", "Público: grupo de 4", [(q, -.95 + .62 * i, .2 * math.sin(i * 2.3), .4 * math.sin(i * 1.9 + 1)) for i, q in enumerate((9, 12, 10, 14))])
@obj
def w_comisario():
    k = guardar("a_comisario", sangrar(persona(20, True)), 88); nueva(); O = Obj(); O.lamina(k, [(-.825 + .15, 0, -.03), (.825 + .15, 0, -.03), (.825 + .15, 0, 2.17), (-.825 + .15, 0, 2.17)]); O.salir("w_comisario", "Comisario con bandera", "ninguna", radio=.3)


for n, f in OBJ.items():
    if SOLO and n not in SOLO: continue
    f()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rally_datos import completar
json.dump(completar(R), open(SAL, "w"), ensure_ascii=False)
print("total %.1f MB" % (os.path.getsize(SAL) / 1e6), {k: len(v) * 3 // 4096 for k, v in R["tex"].items()})
