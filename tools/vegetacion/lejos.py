#!/usr/bin/env python3
"""Vegetación para lo lejano: una foto de cada árbol, arbusto o pastizal del catálogo sobre dos láminas cruzadas (4 triángulos).
Todas comparten una sola textura. Agrega los objetos al archivo.  lejos.py <objetos.json>"""
import sys, json, base64, os, tempfile, math, io
import numpy as np, bpy, cv2
from PIL import Image
from mathutils import Vector
SAL = sys.argv[1]
J = json.load(open(SAL)); O_ = {o["id"]: o for o in J["obj"]}; tmp = tempfile.mkdtemp(); mats = {}
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene


def mat(M):
    if M["t"] in mats: return mats[M["t"]]
    f = os.path.join(tmp, M["t"] + ".webp"); open(f, "wb").write(base64.b64decode(J["tex"][M["t"]]))
    m = bpy.data.materials.new(M["t"]); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N, L = nt.nodes.new, nt.links.new
    t, v, mu, e, o = N("ShaderNodeTexImage"), N("ShaderNodeVertexColor"), N("ShaderNodeMix"), N("ShaderNodeEmission"), N("ShaderNodeOutputMaterial")
    t.image = bpy.data.images.load(f); t.image.alpha_mode = "CHANNEL_PACKED"; v.layer_name = "c"; mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1
    L(t.outputs[0], mu.inputs[6]); L(v.outputs[0], mu.inputs[7]); L(mu.outputs[2], e.inputs[0])
    if M["alfa"]:
        g, x, tr = N("ShaderNodeMath"), N("ShaderNodeMixShader"), N("ShaderNodeBsdfTransparent"); g.operation = "GREATER_THAN"; g.inputs[1].default_value = .4
        L(t.outputs[1], g.inputs[0]); L(g.outputs[0], x.inputs[0]); L(tr.outputs[0], x.inputs[1]); L(e.outputs[0], x.inputs[2]); L(x.outputs[0], o.inputs[0])
    else: L(e.outputs[0], o.inputs[0])
    mats[M["t"]] = m; return m


def poner(i, x=0, y=0, g=0, s=1, base=True):
    o = O_[i]; b = base64.b64decode(o["geo"]); k = 0; R = []
    for n, ((nv, ni), M) in enumerate(zip(o["partes"], o["mats"])):
        F = np.frombuffer(b, "<f4", nv * 9, k).reshape(-1, 9); k += nv * 36; I = np.frombuffer(b, "<u2", ni, k); k += ni * 2 + (2 if ni % 2 else 0)
        if not base and M["t"].startswith("a_base"): continue
        me = bpy.data.meshes.new("m"); q = I.reshape(-1, 3).astype(int); me.from_pydata([(a, -c, z) for a, z, c in F[:, :3].tolist()], [], q.tolist())
        me.uv_layers.new(name="u").data.foreach_set("uv", F[q.ravel(), 6:8].ravel()); c = F[q.ravel(), 8] ** 2.2
        me.color_attributes.new("c", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.stack([c, c, c, c * 0 + 1], 1).astype(np.float32).ravel()); me.materials.append(mat(M))
        ob = bpy.data.objects.new("o", me); ob.location = (x, y, 0); ob.rotation_euler = (0, 0, g); ob.scale = (s,) * 3; S.collection.objects.link(ob); R.append(ob)
    return R


S.render.engine = "CYCLES"; S.cycles.samples = 16; S.cycles.use_denoising = False; S.cycles.transparent_max_bounces = 400; S.cycles.max_bounces = 0
S.view_settings.view_transform = "Standard"; S.render.film_transparent = True; S.render.image_settings.color_mode = "RGBA"
S.world = bpy.data.worlds.new("w")
c = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", c); S.collection.objects.link(co); S.camera = co; c.type = "ORTHO"; c.clip_end = 500


def foto(obs, W, H, px, py):
    """Vista de frente de W x H metros, con el suelo en el borde de abajo."""
    S.render.resolution_x, S.render.resolution_y = px, py; c.ortho_scale = max(W, H)
    co.location = (0, -80, H / 2 + 2.5); co.rotation_euler = (Vector((0, 0, H / 2)) - co.location).to_track_quat("-Z", "Y").to_euler()
    f = os.path.join(tmp, "f.png"); S.render.filepath = f; bpy.ops.render.render(write_still=True)
    for o in obs: bpy.data.objects.remove(o)
    return cv2.imread(f, -1)


T = 2048
A = np.zeros((T, T, 4), np.uint8); C = {}
ARB = ["v_frondoso", "v_roble", "v_eucalipto", "v_alamo", "v_algarrobo", "v_espinillo", "v_otono", "v_seco", "v_abeto", "v_arbusto", "v_jarilla", "v_matorral"]


def guarda(n, im, x, y, W, H):
    h, w = im.shape[:2]; A[y:y + h, x:x + w] = im; al = im[:, :, 3] > 40
    xs, ys = np.where(al.any(0))[0], np.where(al.any(1))[0]; a, b, t = max(0, xs[0] - 2), min(w, xs[-1] + 3), max(0, ys[0] - 2)
    if W == 8: a, b = 0, w     # los pastizales van enteros: se usan por mitades
    # recorte: x izquierda, x derecha y alto en metros; u, v en la textura (v hacia arriba)
    C[n] = dict(x0=a / w * W - W / 2, x1=b / w * W - W / 2, h=(h - t) / h * H, u0=(x + a) / T, u1=(x + b) / T, v0=1 - (y + h - 1) / T, v1=1 - (y + t) / T)


for k, i in enumerate(ARB):
    d = O_[i]["dim"]; W = max(d[0] * 1.04, d[1] * 1.03)
    guarda(i, foto(poner(i), W, W, 404, 404), k % 5 * 408 + 2, k // 5 * 408 + 2, W, W)
r = np.random.default_rng(3)
for k, (n, L) in enumerate({"seco": ["v_pasto_seco", "v_pasto_espigas", "v_paja"], "verde": ["v_pasto_verde"], "serrano": ["v_serrano_verde", "v_pasto_seco", "v_pasto_verde", "v_serrano_verde", "v_pasto_espigas"], "mixto": ["v_pasto_verde", "v_pasto_seco", "v_pasto_verde", "v_pasto_espigas"]}.items()):
    obs = []
    for q in range(30):
        obs += poner(L[r.integers(len(L))], (-2 if q % 2 else 2) + r.uniform(-1, 1) * r.uniform(.3, .75), r.uniform(-1.5, 1.5), r.uniform(0, 6.28), r.uniform(.7, 1.05), False)
    guarda(n, foto(obs, 8, 2, 1020, 252), k % 2 * 1024 + 2, 1226 + k // 2 * 256 + 2, 8, 2)
    # el mismo pasto visto desde arriba: tapa el suelo entre las láminas cuando la ladera mira al camino
    t = np.array(Image.open(io.BytesIO(base64.b64decode(J["tex"]["a_base_" + {"seco": "pasto_seco", "verde": "pasto_verde", "serrano": "serrano", "mixto": "pasto_espigas"}[n]]))).convert("RGBA"))[:, :, [2, 1, 0, 3]]
    A[1742:2042, k * 304 + 2:k * 304 + 302] = cv2.resize(t, (300, 300), interpolation=cv2.INTER_AREA)
    C["b_" + n] = ((k * 304 + 2) / T, 1 - 2042 / T, 300 / T)

# el color de las hojas sigue por la zona transparente: sin bordes oscuros de lejos
m = (A[:, :, 3] > 60).astype(np.float32); col = A[:, :, :3].astype(np.float32); niv = [(col * m[..., None], m)]
while min(niv[-1][1].shape) > 2:
    p, q = niv[-1]; niv.append((cv2.resize(p, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), cv2.resize(q, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)))
ac = niv[-1][0] / np.maximum(niv[-1][1], 1e-4)[..., None]
for p, q in niv[-2::-1]:
    ac = cv2.resize(ac, (q.shape[1], q.shape[0]), interpolation=cv2.INTER_LINEAR); ac = np.where(q[..., None] > .02, p / np.maximum(q, 1e-4)[..., None], ac)
al = A[:, :, 3]; g = cv2.GaussianBlur(cv2.dilate(al, np.ones((3, 3))), (0, 0), .8)
A[:, :, :3] = ac.clip(0, 255); A[:, :, 3] = np.maximum(al, (g * .85).astype(np.uint8))
b = io.BytesIO(); Image.fromarray(A[:, :, [2, 1, 0, 3]]).save(b, "WEBP", quality=74, method=6, exact=True, alpha_quality=70)
J["tex"]["a_lejos"] = base64.b64encode(b.getvalue()).decode()
Image.open(b).save(os.path.join(tmp, "atlas.png"))
OBJ = []


def lamina(P, n, x, z, g, s, hund=.04, parte=1):
    q = dict(C[n])
    if parte < 1:
        a = parte * r.integers(round(1 / parte)); du, dx = q["u1"] - q["u0"], q["x1"] - q["x0"]
        q["u0"] += du * a; q["u1"] = q["u0"] + du * parte; q["x0"], q["x1"] = -dx * parte / 2, dx * parte / 2
    ca, sa = math.cos(g), math.sin(g); b = len(P["v"]); fl = -1 if r.random() < .5 else 1
    for u, v, t in ((q["u0"], q["v0"], 0), (q["u1"], q["v0"], 0), (q["u1"], q["v1"], 1), (q["u0"], q["v1"], 1)):
        a = (q["x0"] if u == q["u0"] else q["x1"]) * s * fl; y = t * q["h"] * s - hund * q["h"] * s
        P["v"].append((x + a * ca, y, z + a * sa, 0, 1, 0, u, v, 1.))
    P["i"] += [b, b + 1, b + 2, b, b + 2, b + 3]


def objeto(i, nombre, P, mini, suelo=0, **mas):
    F = np.array(P["v"], "<f4"); I = np.array(P["i"], "<u2"); a, b_ = F[:, :3].min(0), F[:, :3].max(0)
    OBJ.append(dict(id=i, nombre=nombre, cat="lejos", col="ninguna", radio=.2, dim=[round(float(q), 3) for q in (b_[0] - a[0], b_[1], b_[2] - a[2])], mats=[dict(t="a_lejos", alfa=1)], partes=[[len(F), len(I)]], geo=base64.b64encode(F.tobytes() + I.tobytes() + (b"\0\0" if len(I) % 2 else b"")).decode(), thumb=mini, suelo=suelo, **mas))
    print("%-24s %3d triángulos %s" % (nombre, len(I) // 3, OBJ[-1]["dim"]))


def nuevo(): return dict(v=[], i=[])


def mini(L):
    """Miniatura: los recortes de la lista, uno al lado del otro."""
    fs = []
    for n in L:
        q = C[n]; fs.append(A[int((1 - q["v1"]) * T):int((1 - q["v0"]) * T), int(q["u0"] * T):int(q["u1"] * T)])
    H = max(f.shape[0] for f in fs); im = np.zeros((H, sum(f.shape[1] for f in fs), 4), np.uint8); x = 0
    for f in fs: im[H - f.shape[0]:, x:x + f.shape[1]] = f; x += f.shape[1]
    e = 124 / max(im.shape[:2]); im[im[:, :, 3] < 8] = 0
    im = cv2.resize(im, None, fx=e, fy=e, interpolation=cv2.INTER_AREA); M = np.zeros((128, 128, 4), np.uint8); y, x = 126 - im.shape[0], (128 - im.shape[1]) // 2; M[y:y + im.shape[0], x:x + im.shape[1]] = im
    return "data:image/webp;base64," + base64.b64encode(cv2.imencode(".webp", M, [cv2.IMWRITE_WEBP_QUALITY, 82])[1]).decode()


for i in ARB:
    P = nuevo(); chico = i in ("v_arbusto", "v_jarilla", "v_matorral")
    lamina(P, i, 0, 0, .3, 1); lamina(P, i, 0, 0, .3 + math.pi / 2, 1)
    objeto("l_" + i[2:], O_[i]["nombre"] + " (lejos)", P, mini([i]), sep=1.6 if chico else 3.5, dens=8 if chico else 1.2, pincel=20 if chico else 35)
# manchones que cubren mucho terreno con pocos triángulos; se inclinan con la ladera
P = nuevo()
for k in range(10):
    a = 1 + k * 2.4; d = 5 * math.sqrt((k + .3) / 10); h = r.uniform(0, 3.14); s = r.uniform(.75, 1.15)
    for w in (0, math.pi / 2): lamina(P, ARB[9 + k % 3], math.cos(a) * d, math.sin(a) * d, h + w, s, .08)
objeto("l_arbustal", "Arbustal (manchón)", P, mini(ARB[9:12]), suelo=1, sep=6, dens=1.4, pincel=35, peso=2)
for i, nom, n in (("l_pasto_seco", "Pastizal seco (manchón)", "seco"), ("l_pasto_verde", "Pasto verde (manchón)", "verde"), ("l_pasto_serrano", "Pasto serrano (manchón)", "serrano"), ("l_pasto_mixto", "Pasto mixto (manchón)", "mixto")):
    P = nuevo(); u, v, w = C["b_" + n]; R = 4.4
    P["v"] += [(0, .16, 0, 0, 1, 0, u + w / 2, v + w / 2, 1.)] + [(a * R, -.12, b * R, 0, 1, 0, u + w * (.5 + a / 2), v + w * (.5 - b / 2), 1.) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    P["i"] += [0, 2, 1, 0, 3, 2, 0, 4, 3, 0, 1, 4]
    for k in range(11):
        a = k * 2.4; d = 2.9 * math.sqrt((k + .2) / 11)
        lamina(P, n, math.cos(a) * d, math.sin(a) * d, k * 1.1 + r.uniform(-.2, .2), r.uniform(.8, 1.1), .08, .5)
    objeto(i, nom, P, mini([n]), suelo=1, sep=3.2, dens=6, pincel=30, peso=5)
N = {o["id"] for o in OBJ}; J["obj"] = [o for o in J["obj"] if o["id"] not in N] + OBJ
json.dump(J, open(SAL, "w"), ensure_ascii=False)
print("atlas %d KB" % (len(b.getvalue()) // 1024), os.path.join(tmp, "atlas.png"))
