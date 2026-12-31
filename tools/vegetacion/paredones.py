#!/usr/bin/env python3
"""Paredones de granito serrano: bloques grandes de cantos redondeados, grietas profundas, líquenes, matas en las repisas y piedras al
pie. La forma es un campo de distancias (muro + celdas de Voronoi inclinadas + ruido) y el color se hornea en una textura por pieza.
Uso: paredones.py <carpeta con rock_08_d.jpg, rock_3_d.jpg, lichen_rock_d.jpg de Poly Haven (CC0)> <vegetacion.json> <salida.json> [--solo id] [--px 2048] [--ver carpeta]"""
import sys, os, json, math, base64, io
import numpy as np
import bpy
from mathutils import Vector
from PIL import Image
from scipy.spatial import cKDTree
from scipy.ndimage import zoom, map_coordinates
from skimage.measure import marching_cubes

PH, VEG, SAL = sys.argv[1:4]
op = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
PX, SOLO, VER = int(op("--px", 2048)), op("--solo", ""), op("--ver", "")
# id, nombre, largo, fondo, alto, semilla, bloque (m), punta (1 = redondeada en los extremos), piedras al pie, triángulos, px, módulo en línea
L = [("g_paredon", "Paredón de granito (14 m)", 14.5, 4.6, 7.4, 5, 3.2, 0, 9, 9000, 1, 11.6),
     ("g_paredon_2", "Paredón de granito, variante 2", 14.5, 4.6, 6.8, 71, 3.4, 0, 8, 9000, 1, 11.6),
     ("g_paredon_3", "Paredón de granito, variante 3", 14.5, 4.6, 7.9, 93, 3.0, 0, 9, 9000, 1, 11.6),
     ("g_paredon_alto", "Paredón alto con grietas (11 m)", 11.5, 5.0, 10.5, 12, 3.4, 0, 7, 9000, 1, 9.0),
     ("g_paredon_bajo", "Paredón bajo (10 m)", 10.5, 3.6, 3.9, 23, 2.3, 0, 7, 4500, 1, 8.2),
     ("g_punta", "Punta de paredón", 9.5, 7.5, 7.8, 31, 3.1, 1, 10, 6500, 1, 0),
     ("g_penon", "Peñón de granito", 5.6, 4.8, 4.6, 44, 2.6, 1, 5, 4500, 1, 0),
     ("g_derrumbe", "Bloques caídos", 6.5, 3.2, 1.5, 58, 0, 1, 15, 3200, .5, 0)]
SERIE = ["g_paredon", "g_paredon_2", "g_paredon_3"]   # en línea se van turnando, para que no se note la repetición
PASO = .075   # lado de la celda (m)


class Ruido:
    """Ruido suave en 3D: valores al azar en una grilla, con interpolación cúbica."""
    def __init__(s, r): s.v = r.standard_normal((40, 40, 40)).astype(np.float32)
    def __call__(s, P, esc, oct=1, caida=.5):
        t = 0; a = 1
        for o in range(oct):
            t = t + a * map_coordinates(s.v, [P[i] / esc * 2 ** o + 7.3 * o + 40 for i in range(3)], order=2, mode="grid-wrap"); a *= caida
        return t


ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def smax(a, b, k): h = np.clip(.5 + .5 * (a - b) / k, 0, 1); return b + (a - b) * h + k * h * (1 - h)
def smin(a, b, k): return -smax(-a, -b, k)


def celdas(P, r, tam, estira, caja):
    """Celdas de Voronoi: celda de cada punto, distancia a la unión con la vecina y cuál es la vecina."""
    lo, hi = np.array(caja[0]) - tam * 1.5, np.array(caja[1]) + tam * 1.5
    pasos = [np.arange(lo[i], hi[i], tam * estira[i]) for i in range(3)]
    G = np.stack(np.meshgrid(*pasos, indexing="ij"), -1).reshape(-1, 3)
    G = G + r.uniform(-.42, .42, G.shape) * tam * np.array(estira)
    e = 1 / np.array(estira)
    d, i = cKDTree(G * e).query((P.reshape(3, -1).T * e).astype(np.float32), k=2, workers=-1)
    s = np.linalg.norm((G[i[:, 0]] - G[i[:, 1]]) * e, axis=1)
    return i[:, 0].reshape(P.shape[1:]), i[:, 1].reshape(P.shape[1:]), ((d[:, 1] ** 2 - d[:, 0] ** 2) / (2 * s)).reshape(P.shape[1:]).astype(np.float32), len(G)


def forma(r, lx, ly, lz, tam, punta, npied):
    m = 1.6
    ej = [np.arange(-lx / 2 - m, lx / 2 + m, PASO), np.arange(-ly / 2 - m - 1.2, ly / 2 + m, PASO), np.arange(-1.3, lz + 1.0, PASO)]
    P = np.stack(np.meshgrid(*ej, indexing="ij")).astype(np.float32); x, y, z = P; R = Ruido(r)
    if tam:
        # muro: frente casi vertical, apenas echado hacia atrás, y arriba irregular
        W = np.stack([x + .45 * R(P, 2.6, 2), y + .45 * R(P + 31, 2.6, 2), z + .45 * R(P + 77, 2.6, 2)])
        U = np.stack([W[0] + .42 * W[2], W[1], W[2] - .22 * W[0]])   # fracturas inclinadas
        c = np.abs(U).reshape(3, -1).max(1)
        a, b, d, n = celdas(U, r, tam, (.85, 1.0, 1.35), (-c, c))
        of = r.uniform(-1, 1, n) ** 3 * .5 + r.uniform(-.1, .1, n)
        if punta:
            q = np.sqrt((x / (lx / 2)) ** 2 + (y / (ly / 2)) ** 2 + 1e-6); cuerpo = (q - 1 + .10 * np.clip(z / lz, 0, 1.2) ** 2) * min(lx, ly) / 2 + .22 * R(P + 11, 3.5)
        else:
            fr = -ly / 2 + .07 * z + .5 * R(P * np.array([1, 0, .35], np.float32)[:, None, None, None] + 11, 3.6)
            cuerpo = smax(fr - y, y - ly / 2 - .4 * R(P + 50, 3.) + .16 * z, .5)
            cuerpo = smax(cuerpo, np.abs(x) - lx / 2 + .25 * R(P + 90, 2.) + .05 * z, .6)
        techo = z - lz * (1 - (.10 if not punta else .16) * (1 + R(np.stack([x, y, x * 0]) + 5, 3.2)) - .10 * ss(-ly / 2, ly / 2, y))
        S0 = smax(cuerpo, techo, .9); S = S0 + of[a]
        # uniones: cantos redondeados y grieta; unas quedan casi cerradas y otras bien abiertas
        h = np.abs(np.sin((np.minimum(a, b) * 127.1 + np.maximum(a, b) * 311.7)) * 43758.5) % 1
        ab = np.where(h < .4, .12 + .3 * h, .24 + 1.35 * (h - .4) ** 1.2); rad = .75 * ab; k = np.clip(rad - d, 0, None)
        S = S + (rad - np.sqrt(np.clip(rad ** 2 - k ** 2, 0, None))) * .8 + .8 * ab * np.exp(-(d / (.05 + .07 * ab)) ** 2)
        # fracturas chicas, solo en algunas partes
        a2, b2, d2, n2 = celdas(U + 3.3, r, tam * .36, (.8, 1.0, 1.5), (-c - 4, c + 4))
        f = ss(-.1, .9, R(P + 140, 2.4)); k = np.clip(.16 - d2, 0, None)
        S = S + f * (r.uniform(-.09, .09, n2)[a2] + (.16 - np.sqrt(np.clip(.16 ** 2 - k ** 2, 0, None))) * .8 + .10 * np.exp(-(d2 / .05) ** 2))
        S = smin(S, S0 + .55, .25)   # corazón macizo: las grietas no lo atraviesan ni quedan lajas sueltas
    else: S = np.full(x.shape, 9., np.float32)
    # piedras sueltas al pie
    for i in range(npied):
        t = r.uniform(.22, .55) if tam else (r.uniform(.75, 1.15) if i < 5 else r.uniform(.25, .55))
        an = r.uniform(0, 6.28)
        c = (r.uniform(-.44, .44) * lx, -ly / 2 - r.uniform(-.1, .9), t * .25) if tam and not punta else ((lx / 2 + .4) * math.cos(an), (ly / 2 + .4) * math.sin(an), t * .25) if tam else ((i - 2) * .2 * lx + r.uniform(-.3, .3), r.uniform(-.25, .25) * ly, t * .35) if i < 5 else (r.uniform(-.5, .5) * lx, r.uniform(-.55, .55) * ly, t * .3)
        w = 2.2 * t; I = tuple(slice(max(0, int((c[j] - w - ej[j][0]) / PASO)), max(1, int((c[j] + w - ej[j][0]) / PASO))) for j in range(3))
        q = np.stack([P[j][I] - c[j] for j in range(3)]); e = r.uniform(.75, 1.3, 3) * t; e[2] *= .8
        s = (np.sqrt(((q / e[:, None, None, None]) ** 2).sum(0)) - 1) * e.min()
        for _ in range(7):
            v = r.normal(0, 1, 3); v /= np.linalg.norm(v); s = smax(s, (q * v[:, None, None, None]).sum(0) - t * r.uniform(.55, .85), .10 * t + .03)
        S[I] = smin(S[I], s, .04) if tam else np.minimum(S[I], s)
    lej = np.abs(R(P + 400, 1.5, 3, .6))   # lomos y surcos: superficie comida por el tiempo
    S = S + .05 * lej + .05 * R(P + 200, 1.1, 3, .5) + .016 * R(P + 300, .22, 2)
    S[:, :, 0] = 1; S[0] = S[-1] = 1; S[:, 0] = S[:, -1] = 1; S[:, :, -1] = 1
    V, F, _, _ = marching_cubes(S.astype(np.float32), 0, spacing=(PASO,) * 3)
    V += np.array([e[0] for e in ej])
    # fuera los pedazos sueltos que no apoyan en el suelo o son migajas
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    q = coo_matrix((np.ones(len(F)), (F[:, 0], F[:, 1])), (len(V),) * 2) + coo_matrix((np.ones(len(F)), (F[:, 1], F[:, 2])), (len(V),) * 2)
    nc, et = connected_components(q, False); ct = np.bincount(et); zm = np.full(nc, 99.); np.minimum.at(zm, et, V[:, 2]); ok = (ct > 250) & (zm < .1)
    F = F[ok[et[F[:, 0]]]]; us, F = np.unique(F, return_inverse=True); V = V[us]; F = F.reshape(-1, 3)
    T = V[F]; vol = np.einsum("ij,ij->i", T[:, 0], np.cross(T[:, 1], T[:, 2])).sum()
    return V, F if vol > 0 else F[:, ::-1]


def malla(n, V, F):
    m = bpy.data.meshes.new(n); m.vertices.add(len(V)); m.vertices.foreach_set("co", V.astype(np.float32).ravel()); m.loops.add(len(F) * 3); m.loops.foreach_set("vertex_index", F.astype(np.int32).ravel()); m.polygons.add(len(F)); m.polygons.foreach_set("loop_start", np.arange(len(F), dtype=np.int32) * 3)
    m.update(calc_edges=True); m.validate(); o = bpy.data.objects.new(n, m); bpy.context.scene.collection.objects.link(o); m.shade_smooth(); return o


def material(sem):
    mt = bpy.data.materials.new("granito"); mt.use_nodes = True; nt = mt.node_tree; nt.nodes.clear(); N, K = nt.nodes.new, nt.links.new
    tc = N("ShaderNodeTexCoord"); ge = N("ShaderNodeNewGeometry")
    def img(f, esc):
        mp, t, bw = N("ShaderNodeMapping"), N("ShaderNodeTexImage"), N("ShaderNodeRGBToBW"); mp.inputs["Scale"].default_value = (esc,) * 3; mp.inputs["Location"].default_value = (sem * .37,) * 3; mp.inputs["Rotation"].default_value = (.3, .2, .5)
        K(tc.outputs["Object"], mp.inputs[0]); t.image = bpy.data.images.load(os.path.join(PH, f)); t.projection = "BOX"; t.projection_blend = .35; K(mp.outputs[0], t.inputs[0]); K(t.outputs[0], bw.inputs[0]); return bw.outputs[0]
    def ruido(e, d=6, dis=0.):
        n = N("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = e; n.inputs["Detail"].default_value = d; n.inputs["Distortion"].default_value = dis; n.inputs["Roughness"].default_value = .62; K(tc.outputs["Object"], n.inputs["Vector"]); return n.outputs[0]
    def rampa(v, a, b, c=0., d=1.):
        m = N("ShaderNodeMapRange"); m.interpolation_type = "SMOOTHSTEP"; m.inputs[1].default_value, m.inputs[2].default_value, m.inputs[3].default_value, m.inputs[4].default_value = a, b, c, d; K(v, m.inputs[0]); return m.outputs[0]
    def cuenta(o, a, b):
        m = N("ShaderNodeMath"); m.operation = o
        for i, q in enumerate((a, b)):
            if isinstance(q, (int, float)): m.inputs[i].default_value = q
            else: K(q, m.inputs[i])
        return m.outputs[0]
    def mez(f, a, b, tipo="MIX"):
        m = N("ShaderNodeMix"); m.data_type = "RGBA"; m.blend_type = tipo
        for i, q in ((0, f), (6, a), (7, b)):
            if isinstance(q, (int, float)): m.inputs[i].default_value = q
            elif isinstance(q, tuple): m.inputs[i].default_value = (*q, 1)
            else: K(q, m.inputs[i])
        return m.outputs[2]
    g1, g2, gl = img("rock_08_d.jpg", .55), img("rock_3_d.jpg", .8), img("lichen_rock_d.jpg", .5)
    grano = cuenta("MULTIPLY_ADD" if 0 else "ADD", cuenta("MULTIPLY", g1, 1.5), cuenta("MULTIPLY", g2, 1.6))
    # gris cálido, con zonas más pardas y otras más oscuras (escurrimientos de agua)
    col = mez(rampa(ruido(.35), .4, .62), (.27, .25, .215), (.30, .25, .19))
    col = mez(1., col, grano, "MULTIPLY")
    col = mez(rampa(ruido(.5, 8, .8), .52, .68, 0, .55), col, (.055, .052, .047))
    # líquenes: manchones claros irregulares, más chicos y nítidos encima
    man = cuenta("MULTIPLY", rampa(ruido(.55, 14), .44, .62), rampa(ruido(3.2, 14), .47, .60))
    col = mez(cuenta("MULTIPLY", man, .75), col, (.44, .435, .375))
    col = mez(cuenta("MULTIPLY", cuenta("MULTIPLY", rampa(ruido(8., 10), .575, .64), rampa(ruido(.8, 6), .40, .58)), .85), col, (.47, .465, .41))
    col = mez(cuenta("MULTIPLY", cuenta("MULTIPLY", rampa(ruido(2.2, 9, .5), .60, .67), rampa(ruido(14., 4), .45, .6)), .5), col, (.33, .27, .08))
    # tierra y pasto corto en repisas; la parte de abajo toma el color del suelo
    sx = N("ShaderNodeSeparateXYZ"); K(ge.outputs["Normal"], sx.inputs[0]); sp = N("ShaderNodeSeparateXYZ"); K(tc.outputs["Object"], sp.inputs[0])
    rep = cuenta("MULTIPLY", rampa(sx.outputs[2], .72, .93), rampa(ruido(1.1, 8), .46, .58))
    col = mez(cuenta("MULTIPLY", rep, .85), col, mez(rampa(ruido(9., 6), .4, .6), (.10, .095, .035), (.20, .165, .075)))
    col = mez(rampa(cuenta("ADD", sp.outputs[2], cuenta("MULTIPLY", ruido(2.), .5)), .15, .75, .75, 0), col, (.17, .135, .085))
    b = N("ShaderNodeBump"); b.inputs["Strength"].default_value = .8; b.inputs["Distance"].default_value = .05; K(cuenta("ADD", grano, cuenta("MULTIPLY", ruido(5., 12), 1.6)), b.inputs["Height"])
    d, o = N("ShaderNodeBsdfDiffuse"), N("ShaderNodeOutputMaterial"); K(col, d.inputs[0]); K(b.outputs[0], d.inputs["Normal"]); K(d.outputs[0], o.inputs[0]); return mt


Vg = json.load(open(VEG, encoding="utf-8")); MATAS = []
for i in ("v_serrano_mata", "v_pasto_seco", "v_arbusto"):
    o = next(q for q in Vg["obj"] if q["id"] == i); nv, ni = o["partes"][0]; B = base64.b64decode(o["geo"]); MATAS.append((o["mats"][0]["t"], np.frombuffer(B, "<f4", nv * 9).reshape(-1, 9), np.frombuffer(B, "<u2", ni, nv * 36).astype(int), o["dim"][1]))
R = {"tex": {}, "obj": []}
if SOLO and os.path.exists(SAL): R = json.load(open(SAL, encoding="utf-8")); R["obj"] = [o for o in R["obj"] if o["id"] not in SOLO.split(",")]
for ident, nombre, lx, ly, lz, sem, tam, punta, npied, ntri, fpx, linea in L:
    if SOLO and ident not in SOLO.split(","): continue
    bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.render.engine = "CYCLES"; S.cycles.samples = 24; S.cycles.max_bounces = 2; px = int(PX * fpx)
    # luz de cielo pareja con un sol muy difuso: la pieza se puede girar sin que la sombra quede al revés
    w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.93, .96, 1, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 1.25
    l = bpy.data.lights.new("s", "SUN"); l.energy = 1.5; l.angle = 1.2; l.color = (1, .95, .87); lo = bpy.data.objects.new("s", l); S.collection.objects.link(lo); lo.rotation_euler = Vector((.15, -.45, .85)).to_track_quat("Z", "Y").to_euler()
    r = np.random.default_rng(sem); V, F = forma(r, lx, ly, lz, tam, punta, npied); alto = malla("alto", V, F); alto.data.materials.append(material(sem))
    bajo = alto.copy(); bajo.data = alto.data.copy(); S.collection.objects.link(bajo); bajo.data.materials.clear(); bpy.context.view_layer.objects.active = bajo; bajo.select_set(True)
    # lo que queda bajo tierra no hace falta detallado
    md = bajo.modifiers.new("d", "DECIMATE"); md.ratio = ntri / len(F); bpy.ops.object.modifier_apply(modifier="d")
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.003); bpy.ops.object.mode_set(mode="OBJECT")
    p = bpy.data.meshes.new("p"); p.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)]); po = bpy.data.objects.new("p", p); S.collection.objects.link(po); g = bpy.data.materials.new("g"); g.use_nodes = True; g.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.2, .17, .11, 1); p.materials.append(g)
    img = bpy.data.images.new("b", px, px); mb = bpy.data.materials.new("b"); mb.use_nodes = True; ti = mb.node_tree.nodes.new("ShaderNodeTexImage"); ti.image = img; mb.node_tree.nodes.active = ti; bajo.data.materials.append(mb)
    bajo.visible_shadow = bajo.visible_diffuse = False; alto.select_set(True); bpy.context.view_layer.objects.active = bajo
    S.render.bake.use_selected_to_active = True; S.render.bake.cage_extrusion = .22; S.render.bake.max_ray_distance = .6; S.render.bake.margin = 10; bpy.ops.object.bake(type="COMBINED")
    a = np.empty(px * px * 4, np.float32); img.pixels.foreach_get(a); a = a.reshape(px, px, 4)[::-1, :, :3]; a = 1.42 * a / (1 + .42 * a ** 1.5); a = a.clip(0, 1); b = io.BytesIO(); Image.fromarray((a * 255).astype(np.uint8)).save(b, "WEBP", quality=74, method=6); k = "r_" + ident; R["tex"][k] = base64.b64encode(b.getvalue()).decode()
    me = bajo.data; me.calc_loop_triangles(); uv = me.uv_layers.active.data; Q, I, H = [], [], {}
    for tr in me.loop_triangles:
        if max(me.vertices[v].co.z for v in tr.vertices) < -1.2: continue
        for li, vi in zip(tr.loops, tr.vertices):
            c = me.vertices[vi].co; n = me.corner_normals[li].vector; q = uv[li].uv; key = (vi, round(q[0], 5), round(q[1], 5))
            if key not in H: H[key] = len(Q); Q.append((c.x, c.z, -c.y, n.x, n.z, -n.y, q[0], q[1], 1.))
            I.append(H[key])
    partes, mats, geo = [], [], b""
    def parte(F, I, k, alfa):
        global geo
        F, I = np.array(F, "<f4"), np.array(I, "<u2"); partes.append([len(F), len(I)]); mats.append(dict(t=k, alfa=alfa)); geo += F.tobytes() + I.tobytes() + (b"\0\0" if len(I) % 2 else b"")
    parte(Q, I, k, 0); C = np.array(Q)
    # matas: en repisas y grietas del frente, y al pie
    no = np.empty(len(V) * 3, np.float32); alto.data.vertices.foreach_get("normal", no); no = no.reshape(-1, 3)
    ap = np.flatnonzero((no[:, 2] > .3) & (V[:, 2] > .4) & (V[:, 2] < lz * .93) & ((V[:, 1] < ly * .1) | bool(punta))); nm = int(lx * (2.4 if tam else .8)); pe = (no[ap, 2] - .25) ** 1.5; D = {}
    for j in (r.choice(ap, min(nm, len(ap)), replace=False, p=pe / pe.sum()) if len(ap) else []):
        t, G, J, al = MATAS[r.choice(3, p=(.5, .4, .1))]; e = r.uniform(.35, .75) / al * (1.5 if t == "a_arbusto" else 1); an = r.uniform(0, 6.28); c, s = math.cos(an), math.sin(an); v = V[j]
        X = G.copy(); X[:, 0], X[:, 2] = (G[:, 0] * c + G[:, 2] * s) * e + v[0], (-G[:, 0] * s + G[:, 2] * c) * e - v[1]; X[:, 1] = G[:, 1] * e + v[2] - .05; X[:, 3], X[:, 5] = G[:, 3] * c + G[:, 5] * s, -G[:, 3] * s + G[:, 5] * c
        f, i = D.setdefault(t, ([], [])); i.extend((J + sum(len(q) for q in f)).tolist()); f.append(X)
    for t, (f, i) in D.items(): parte(np.concatenate(f), i, t, 1)
    fr = V[(V[:, 2] > .3) & (V[:, 2] < lz)]; mn, mx = C[:, :3].min(0), C[:, :3].max(0)
    # caja para el simulador: el cuerpo, sin las piedras sueltas del pie
    q = V[(V[:, 2] > max(.7, lz * .25))]; cj = [round(float(v), 2) for v in ((q[:, 0].min() + q[:, 0].max()) / 2, -(q[:, 1].min() + q[:, 1].max()) / 2, np.ptp(q[:, 0]) / 2, np.ptp(q[:, 1]) / 2)]
    o = dict(id=ident, nombre=nombre, cat="paredones", col="edificio", radio=.3, suelo=0, dim=[round(float(v), 3) for v in (mx[0] - mn[0], mx[1], mx[2] - mn[2])], mats=mats, partes=partes, geo=base64.b64encode(geo).decode(), caja=cj, somb=[["caja", cj[0], -cj[1], round(cj[2] * 1.9, 2), round(cj[3] * 1.8, 2), 0, round(lz * .9, 2), .95]])
    if ident in SERIE: o["serie"] = SERIE
    if linea: o["linea"] = linea
    if not punta: o["mira"] = "camino"
    R["obj"].append(o); json.dump(R, open(SAL, "w"), ensure_ascii=False)
    print("##", nombre, len(I) // 3, "tri", [q[1] // 3 for q in partes[1:]], len(b.getvalue()) // 1024, "KB", a[a.sum(-1) > .02].mean(0), o["dim"], cj, flush=True)
    if VER:
        # vista de control: la pieza liviana con su textura, como se va a ver
        alto.hide_render = True; bajo.visible_shadow = bajo.visible_diffuse = True; n = mb.node_tree.nodes; em = n.new("ShaderNodeEmission"); mb.node_tree.links.new(ti.outputs[0], em.inputs[0]); mb.node_tree.links.new(em.outputs[0], next(q for q in n if q.bl_idname == "ShaderNodeOutputMaterial").inputs[0])
        cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); S.collection.objects.link(co); S.camera = co; cam.lens = 32; dd = max(lx, lz * 1.35) * 1.15
        for q, (cx, cy, cz) in enumerate(((-.35 * dd, -dd, lz * .3 + .6), (.75 * dd, -.7 * dd, lz * .55))):
            co.location = (cx, cy, cz); co.rotation_euler = (Vector((0, 0, lz * .46)) - co.location).to_track_quat("-Z", "Y").to_euler(); S.render.resolution_x, S.render.resolution_y = 900, 640; S.cycles.samples = 8; S.view_settings.view_transform = "Standard"; S.render.filepath = os.path.join(VER, "%s_%d.png" % (ident, q)); bpy.ops.render.render(write_still=True)
