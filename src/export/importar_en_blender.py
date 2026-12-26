# -*- coding: utf-8 -*-
"""
Importa en Blender el tramo exportado por RBR Track Editor.

Uso: abrí Blender (3.1 / 3.2 recomendado para el addon "RBR Track Exporter"),
pestaña Scripting > Abrir este archivo > Run Script.
También: blender --python importar_en_blender.py

Crea: bloques de terreno (Geom Blocks candidatos), camino de alta resolución,
material con la foto satelital, curva Bezier "Driveline", empty "CarLocation",
marcadores de eventos, casas (cajas) y árboles (marcadores).
Sistema de coordenadas: X este, Y norte, Z arriba, en metros.
"""
import bpy
import json
import math
import os
import array

try:
    import numpy as np
except Exception:  # pragma: no cover
    np = None

# Si el script no encuentra la carpeta sola, escribí acá la ruta de la carpeta descomprimida.
CARPETA = ""

# Pasos que no se pudieron completar (los muestra la exportación automática).
FALLAS = []


def carpeta():
    """Busca la carpeta que contiene stage.json (junto al script, junto al .blend o en CARPETA)."""
    cands = []
    if CARPETA:
        cands.append(CARPETA)
    try:
        for t in bpy.data.texts:
            if t.filepath:
                cands.append(os.path.dirname(bpy.path.abspath(t.filepath)))
    except Exception:
        pass
    try:
        cands.append(os.path.dirname(os.path.abspath(__file__)))
    except NameError:
        pass
    try:
        if bpy.data.filepath:
            cands.append(os.path.dirname(bpy.data.filepath))
    except Exception:
        pass
    cands.append(os.getcwd())
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "stage.json")):
            return c
    raise RuntimeError(
        "No encuentro stage.json. Editá CARPETA al comienzo del script con la ruta de la carpeta "
        "descomprimida (por ejemplo CARPETA = r\"E:\\PROYECTOS\\RBR\\tramo1\\tramo\"). Busqué en: " + " | ".join(cands))


def cargar_json(d, nombre):
    with open(os.path.join(d, nombre), "r", encoding="utf-8") as f:
        return json.load(f)


def asignar_uv(me, J):
    """UV planar: la textura cubre exactamente el área exportada (arriba de la imagen = norte)."""
    b = J["bounds"]
    sx = b["xMax"] - b["xMin"]
    sy = b["yMax"] - b["yMin"]
    uvl = me.uv_layers.new(name="UVMap")
    n = len(me.loops)
    if np is not None:
        vi = np.empty(n, dtype=np.int32)
        me.loops.foreach_get("vertex_index", vi)
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        uv = np.empty((n, 2), dtype=np.float32)
        uv[:, 0] = (co[vi, 0] - b["xMin"]) / sx
        uv[:, 1] = (co[vi, 1] - b["yMin"]) / sy
        uvl.data.foreach_set("uv", uv.reshape(-1))
    else:
        for li, lp in enumerate(me.loops):
            c = me.vertices[lp.vertex_index].co
            uvl.data[li].uv = ((c.x - b["xMin"]) / sx, (c.y - b["yMin"]) / sy)


def crear_objeto(nombre, me, col, mat=None, suave=True):
    me.update()
    if mat is not None:
        me.materials.append(mat)
    if suave:
        try:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        except Exception:
            pass
    ob = bpy.data.objects.new(nombre, me)
    col.objects.link(ob)
    return ob


def material_suelo(d, J):
    m = bpy.data.materials.new("suelo_satelital")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.join(d, J["texture"]["file"]), check_existing=True)
    tex.location = (-380, 300)
    if bsdf is not None:
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 1.0
    return m


def construir_terreno(d, J, col, mat):
    T = J["terrain"]
    nx, nz = T["nx"], T["nz"]
    dx, dy = T["dx"], T["dy"]
    x0, ytop = T["xMin"], T["yMax"]
    h = array.array("f")
    with open(os.path.join(d, T["file"]), "rb") as f:
        h.frombytes(f.read())
    if len(h) != nx * nz:
        raise RuntimeError("terreno_alturas.f32 no coincide con stage.json (%d != %d)" % (len(h), nx * nz))
    bc = max(2, int(T["blockCells"]))
    objs = []
    # celdas finas (junto a la pista, relieve esculpido, bordes de pintura): cada una dividida en N x N
    fino, N = {}, 1
    if T.get("fino") and np is not None:
        crudo = np.fromfile(os.path.join(d, T["fino"]), dtype="<i4")
        nf, N = int(crudo[0]), int(crudo[1])
        q = crudo[2:].reshape(nf, 1 + (N + 1) ** 2)
        alt = q[:, 1:].copy().view("<f4").reshape(nf, N + 1, N + 1)
        fino = {int(c): alt[k] for k, c in enumerate(q[:, 0])}
    for bj in range(0, nz - 1, bc):
        for bi in range(0, nx - 1, bc):
            i1 = min(bi + bc, nx - 1)
            j1 = min(bj + bc, nz - 1)
            w = i1 - bi + 1
            hh = j1 - bj + 1
            verts = []
            for j in range(bj, j1 + 1):
                y = ytop - j * dy
                base = j * nx
                for i in range(bi, i1 + 1):
                    verts.append((x0 + i * dx, y, h[base + i]))
            faces = []
            finos = {}

            def vert(gi, gj, z):
                """Vértice en la grilla fina (índices globales); los de las esquinas son los de la grilla gruesa."""
                if gi % N == 0 and gj % N == 0:
                    k = (gj // N - bj) * w + gi // N - bi
                    if verts[k][2] != z:   # hundido bajo la pista: también baja la esquina
                        verts[k] = (verts[k][0], verts[k][1], min(verts[k][2], z))
                    return k
                k = finos.get((gi, gj))
                if k is None:
                    k = finos[(gi, gj)] = len(verts)
                    verts.append((x0 + gi / N * dx, ytop - gj / N * dy, z))
                return k
            for j in range(hh - 1):
                for i in range(w - 1):
                    a = j * w + i
                    A = fino.get((bj + j) * (nx - 1) + bi + i)
                    if A is None:
                        faces.append((a, a + w, a + w + 1, a + 1))
                        continue
                    A = A.tolist()
                    K = [[vert((bi + i) * N + u, (bj + j) * N + v, A[v][u]) for u in range(N + 1)] for v in range(N + 1)]
                    for v in range(N):
                        for u in range(N):
                            faces.append((K[v][u], K[v + 1][u], K[v + 1][u + 1], K[v][u + 1]))
            me = bpy.data.meshes.new("GeomBlock_%d_%d" % (bj // bc, bi // bc))
            me.from_pydata(verts, [], faces)
            asignar_uv(me, J)
            ob = crear_objeto(me.name, me, col, mat)
            ob["rbr_tipo"] = "geom_block"
            objs.append(ob)
    return objs


def construir_camino(d, J, col, mat):
    r = J.get("roadMesh")
    if not r:
        return None
    R = cargar_json(d, r["file"])
    v = R["v"]
    verts = [(v[k], v[k + 1], v[k + 2]) for k in range(0, len(v), 3)]
    f = R["f"]
    faces = [tuple(f[k:k + 4]) for k in range(0, len(f), 4)]
    me = bpy.data.meshes.new("camino")
    me.from_pydata(verts, [], faces)
    asignar_uv(me, J)
    ob = crear_objeto("camino", me, col, mat)
    ob["rbr_tipo"] = "camino"
    return ob


def construir_driveline(J, col):
    D = J["driveline"]
    pts = D["points"]
    cu = bpy.data.curves.new("Driveline", "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for bp, (x, y, z) in zip(sp.bezier_points, pts):
        bp.co = (x, y, z)
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    ob = bpy.data.objects.new("Driveline", cu)
    col.objects.link(ob)
    return ob


def _altura_suelo(x, y, col):
    """Altura mas alta entre terreno y camino en (x, y); evita que el auto nazca bajo el suelo."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    mejor = -1e9
    for o in col.objects:
        if o.type != "MESH" or not o.name.startswith(("GeomBlock", "camino")):
            continue
        me = o.data
        me.calc_loop_triangles()
        mw = o.matrix_world
        V = [mw @ v.co for v in me.vertices]
        T = [tuple(t.vertices) for t in me.loop_triangles]
        h = BVHTree.FromPolygons(V, T).ray_cast(Vector((x, y, 5000.0)), Vector((0, 0, -1)))
        if h[0] is not None:
            mejor = max(mejor, h[0].z)
    return mejor if mejor > -1e8 else -1e9


def construir_marcadores(J, col):
    C = J["carLocation"]
    e = bpy.data.objects.new("CarLocation", None)
    e.empty_display_type = "ARROWS"
    e.empty_display_size = 2.0
    e.location = tuple(C["pos"])
    e.location.z = max(e.location.z, _altura_suelo(e.location.x, e.location.y, col) + 0.3)
    # el eje Y local del empty mira hacia donde arranca el auto
    e.rotation_euler = (0.0, 0.0, math.atan2(-C["dir"][0], C["dir"][1]))
    col.objects.link(e)
    D = J["driveline"]
    for ev in D["events"]:
        p = D["points"][ev["index"]]
        m = bpy.data.objects.new("Evento_" + ev["name"], None)
        m.empty_display_type = "PLAIN_AXES"
        m.empty_display_size = 4.0
        m.location = tuple(p)
        col.objects.link(m)


def construir_casas(d, J, col):
    nombre = J.get("buildingsFile")
    if not nombre:
        return None
    B = cargar_json(d, nombre)
    verts, faces = [], []
    for b in B:
        fp = b["fp"]
        z0, z1 = b["z0"], b["z1"]
        n = len(fp)
        k = len(verts)
        for (x, y) in fp:
            verts.append((x, y, z0))
        for (x, y) in fp:
            verts.append((x, y, z1))
        for i in range(n):
            j = (i + 1) % n
            faces.append((k + i, k + j, k + n + j, k + n + i))
        faces.append(tuple(range(k + n, k + 2 * n)))
    if not verts:
        return None
    me = bpy.data.meshes.new("casas")
    me.from_pydata(verts, [], faces)
    me.update()
    me.validate()
    ob = bpy.data.objects.new("casas", me)
    col.objects.link(ob)
    ob["rbr_tipo"] = "casas_referencia"
    return ob


def _bvh_suelo(col):
    from mathutils.bvhtree import BVHTree
    V, T = [], []
    for o in col.objects:
        if o.type == "MESH" and o.name.startswith(("GeomBlock", "camino")):
            me = o.data
            me.calc_loop_triangles()
            k = len(V)
            mw = o.matrix_world
            V += [mw @ v.co for v in me.vertices]
            T += [tuple(k + i for i in t.vertices) for t in me.loop_triangles]
    return BVHTree.FromPolygons(V, T) if T else None


def construir_arboles(d, J, col):
    """Arboles reales: tronco + copa de bajo poliedro, agrupados por celda de 100 m, con material RBR
    (OBJECT_BLOCK), colision TREE (arboles) o BUSH (arbustos)."""
    archivos = [J[k] for k in ("treesFile", "vegetacionPintada") if J.get(k)]
    if not archivos:
        return []
    from mathutils import Vector
    import numpy as np
    B = J["bounds"]
    bv = _bvh_suelo(col)
    alturas = {0: 12.0, 1: 9.0, 2: 10.0, 3: 2.0}
    celdas = {}
    puntos = []
    for nombre in archivos:
        with open(os.path.join(d, nombre), "r", encoding="utf-8") as f:
            next(f, None)
            for linea in f:
                p = linea.strip().split(",")
                if len(p) < 5:
                    continue
                x, y, z, s, kind = float(p[0]), float(p[1]), float(p[2]), float(p[3]), int(float(p[4]))
                if not (B["xMin"] - 5 <= x <= B["xMax"] + 5 and B["yMin"] - 5 <= y <= B["yMax"] + 5):
                    continue  # arboles quitados por zonas: vienen con coordenadas fuera del area
                if bv:
                    h = bv.ray_cast(Vector((x, y, 5000.0)), Vector((0, 0, -1)))
                    if h[0] is not None:
                        z = h[0].z - 0.1
                arbusto = kind == 3
                celdas.setdefault((int((x - B["xMin"]) // 100), int((y - B["yMin"]) // 100), arbusto), []).append((x, y, z, s, kind))
                puntos.append((x, y, z, s, kind))
    # textura: corteza (arriba) y hojas (abajo)
    rng = np.random.default_rng(7)
    px = np.zeros((64, 64, 4), np.float32)
    ruido = rng.random((64, 64, 1)).astype(np.float32)
    px[32:, :, :3] = np.array([0.30, 0.20, 0.12]) * (0.7 + 0.6 * ruido[32:])
    px[:32, :, :3] = np.array([0.16, 0.36, 0.14]) * (0.6 + 0.8 * ruido[:32])
    px[:, :, 3] = 1.0
    img = bpy.data.images.new("arbol.png", 64, 64, alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = os.path.join(d, "arbol.png")
    img.file_format = "PNG"
    img.save()
    objs = []
    for (cx, cy, arbusto), lst in celdas.items():
        V, F, UV = [], [], []
        for (x, y, z, s, kind) in lst:
            hh = alturas.get(kind, 8.0) * s
            if arbusto:
                tr0, tr1, base, rc = 0, 0, 0.15 * hh, 0.5 * hh
            else:
                tr0, tr1, base, rc = 0, 0.35 * hh, max(1.9, 0.3 * hh), 0.22 * hh
            if tr1 > 0:
                rt = max(0.12, 0.018 * hh)
                k = len(V)
                for a in range(4):
                    t = a * math.pi / 2
                    V.append((x + rt * math.cos(t), y + rt * math.sin(t), z))
                    V.append((x + rt * math.cos(t), y + rt * math.sin(t), z + tr1))
                for a in range(4):
                    b = (a + 1) % 4
                    F.append((k + 2 * a, k + 2 * b, k + 2 * b + 1, k + 2 * a + 1))
                    UV += [(0.2, 0.9), (0.4, 0.9), (0.4, 0.6), (0.2, 0.6)]
            k = len(V)
            n = 7
            for a in range(n):
                t = a * 2 * math.pi / n
                V.append((x + rc * math.cos(t), y + rc * math.sin(t), z + base))
            V.append((x, y, z + hh))
            for a in range(n):
                F.append((k + a, k + (a + 1) % n, k + n))
                UV += [(0.2, 0.4), (0.4, 0.4), (0.3, 0.1)]
        me = bpy.data.meshes.new("arboles_%d_%d%s" % (cx, cy, "_arb" if arbusto else ""))
        me.from_pydata(V, [], F)
        me.update()
        uvl = me.uv_layers.new(name="UVMap")
        i = 0
        for poly in me.polygons:
            for li in poly.loop_indices:
                uvl.data[li].uv = UV[i]
                i += 1
        ob = bpy.data.objects.new(me.name, me)
        col.objects.link(ob)
        ob["rbr_tipo"] = "arboles"
        objs.append(ob)
    print("Arboles reales: %d objetos, %d arboles/arbustos" % (len(objs), len(puntos)))
    colisiones_arboles(J, col, puntos)
    return objs


def material_arboles(objs):
    """Material RBR (OBJECT_BLOCK) con la textura de corteza/hojas."""
    tmod = _rbr_modulo("shaders.texture")
    if tmod is None or not objs:
        return
    img = next(i for i in reversed(bpy.data.images) if i.name.startswith("arbol.png"))
    tree = tmod.setup_texture_node_tree(bpy.context, "arbol", False)
    for n in tree.nodes:
        if n.bl_idname == "ShaderNodeTexImage":
            n.image = img
    m = bpy.data.materials.new("rbr_arbol")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    sh = nt.nodes.new("ShaderNodeRBR")
    sh.mesh_type = "OBJECT_BLOCK"
    sh.object_block_type = "BOTH"
    tx = nt.nodes.new("ShaderNodeRBRTexture")
    tx.node_tree = tree
    tx.location = (-450, 0)
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.location = (-700, 0)
    uv.uv_map = "UVMap"
    nt.links.new(uv.outputs["UV"], tx.inputs["UV"])
    nt.links.new(tx.outputs["RBR Texture Color"], sh.inputs["Texture"])
    nt.links.new(tx.outputs["RBR Texture Alpha"], sh.inputs["Texture Alpha"])
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (350, 0)
    nt.links.new(sh.outputs["Surface"], out.inputs["Surface"])
    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(m)


def construir_piedras(d, J, col, mat):
    """Piedras como geometría real (icosaedros irregulares, aplastados y semienterrados). Comparten el
    material del suelo, así que el addon RBR las exporta con colisión junto con el terreno."""
    archivos = [J[k] for k in ("rocksFile", "piedrasPintadas") if J.get(k)]
    if not archivos:
        return []
    from mathutils import Vector
    bv = _bvh_suelo(col)
    t = (1.0 + math.sqrt(5.0)) / 2.0
    base = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
            (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    nrm = math.sqrt(1 + t * t)
    base = [(a / nrm, b / nrm, c / nrm) for a, b, c in base]
    tri = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
           (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10),
           (8, 6, 7), (9, 8, 1)]
    G = {1: ([], []), 0: ([], [])}   # con colisión / decorativas
    for nombre in archivos:
        with open(os.path.join(d, nombre), "r", encoding="utf-8") as f:
            next(f, None)
            for linea in f:
                p = linea.strip().split(",")
                if len(p) < 8:
                    continue
                x, y, z, s, giro, apl, hund = [float(q) for q in p[:7]]
                var = int(float(p[7]))
                verts, faces = G[int(p[8]) if len(p) > 8 else 1]
                h = bv.ray_cast(Vector((x, y, 5000.0)), Vector((0, 0, -1))) if bv else (None,)
                if h[0] is not None:
                    z = h[0].z
                k = len(verts)
                cg, sg = math.cos(giro), math.sin(giro)
                for i, (a, b, c) in enumerate(base):
                    r = s * (0.78 + 0.34 * (((i * 7 + var * 13 + 5) * 2654435761) % 1000) / 1000.0)
                    lx, ly, lz = a * r, b * r * 0.85, c * r * apl
                    verts.append((x + lx * cg - ly * sg, y + lx * sg + ly * cg, z + lz + s * apl * (1 - 2 * hund)))
                for a, b, c in tri:
                    faces.append((k + a, k + b, k + c))
    obs = []
    for choca, (verts, faces) in G.items():
        if not verts:
            continue
        nom = "piedras" if choca else "piedras_decorativas"
        me = bpy.data.meshes.new(nom)
        me.from_pydata(verts, [], faces)
        ob = crear_objeto(nom, me, col, mat, suave=False)
        asignar_uv(me, J)
        ob["rbr_tipo"] = "piedras"
        ob["rbr_choca"] = choca
        obs.append(ob)
        print("Piedras%s: %d" % ("" if choca else " decorativas", len(faces) // 20))
    return obs


# ---------------------------------------------------------------- editor 3D: texturas, piedras y objetos propios
def _colision(nombre, verts, faces, fisica, tam="MEDIUM"):
    """Malla de colisión de RBR (Static Shape Collision): cerrada, simple, hasta 30 vértices. Se comparte entre copias."""
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(verts, [], faces)
    me.update()
    if hasattr(me, "rbr_mesh_settings"):
        s = me.rbr_mesh_settings
        s.mesh_type = "STATIC_SHAPE_COLLISION"
        s.collision_physics.physics = fisica
        s.collision_physics.size = tam
    return me


def _prisma(r, z0, z1, n=6):
    v = [(r * math.cos(a * 2 * math.pi / n), r * math.sin(a * 2 * math.pi / n), z) for z in (z0, z1) for a in range(n)]
    f = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    f += [(a, (a + 1) % n, n + (a + 1) % n, n + a) for a in range(n)]
    return v, f


def _caja(dx, dy, z0, z1):
    x, y = dx / 2, dy / 2
    v = [(-x, -y, z0), (x, -y, z0), (x, y, z0), (-x, y, z0), (-x, -y, z1), (x, -y, z1), (x, y, z1), (-x, y, z1)]
    return v, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


def _oculta(ob):
    """Las colisiones se exportan pero molestan a la vista: se dibujan en alambre."""
    ob.display_type = "WIRE"
    ob["rbr_tipo"] = "colision"


def _imagen(d, archivo, nombre):
    img = bpy.data.images.load(os.path.join(d, archivo), check_existing=True)
    img.name = nombre
    w, h = img.size
    p = [max(16, min(2048, 2 ** round(math.log2(max(16, q))))) for q in (w, h)]
    if tuple(p) != (w, h):
        img.scale(*p)
    if archivo.lower().endswith(".webp"):
        # el addon trabaja con PNG
        img.filepath_raw = os.path.join(d, archivo[:-5] + ".png")
        img.file_format = "PNG"
        img.save()
    return img


def _limpio(t):
    import re
    import unicodedata
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9_]+", "_", t)[:32].strip("_") or "sin_nombre"


FISICO = {"GRAVEL": "GRAVEL_MEDIUM_SHALLOW", "DIRT": "DIRT_MEDIUM", "GRASS": "GRASS_MEDIUM", "FOREST": "GRASS_SOFT",
          "ASPHALT": "TARMAC_MEDIUM_CLEAN", "WATER": "WATER_SURFACE", "MUD": "DIRT_SOFT", "SAND": "DIRT_SOFT", "ROCK": "ROUGH_VERYROUGH"}


def _arbol_textura(nombre, img, suelo=None, camino=False, formato="DXT1"):
    """Textura RBR (grupo de nodos del addon) con una sola imagen y, si es suelo, su material físico."""
    tmod = _rbr_modulo("shaders.texture")
    tree = tmod.setup_texture_node_tree(bpy.context, nombre, camino, texture_format=formato)
    for n in tree.nodes:
        if n.bl_idname == "ShaderNodeTexImage":
            n.image = img
    if suelo:
        MID = _rbr_modulo("types").MaterialId
        g = [getattr(MID, FISICO[suelo] if suelo == "WATER" else FISICO[suelo] + "_" + h).value for h in ("DRY", "DAMP", "WET")]
        _rbr_modulo("ffi").set_material_maps(tree, {p: [[g[p // 3]] * 16 for _ in range(16)] for p in range(9)})
    return tree


def _material(nombre, tree=None, color=None, tipo="GEOM_BLOCK", colision=False, uv="UVMap", capa="NEAR"):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    sh = nt.nodes.new("ShaderNodeRBR")
    sh.mesh_type = tipo
    if tipo == "GEOM_BLOCK":
        sh.geom_block_type = capa
        sh.is_geom_block_collision = colision
        k = ("Texture 1", "Texture 1 Alpha")
    else:
        sh.object_block_type = "BOTH"
        k = ("Texture", "Texture Alpha")
    if tree is not None:
        tx = nt.nodes.new("ShaderNodeRBRTexture")
        tx.name = "RBR Texture"
        tx.node_tree = tree
        tx.location = (-450, 0)
        u = nt.nodes.new("ShaderNodeUVMap")
        u.uv_map = uv
        u.location = (-700, 0)
        nt.links.new(u.outputs["UV"], tx.inputs["UV"])
        nt.links.new(tx.outputs["RBR Texture Color"], sh.inputs[k[0]])
        nt.links.new(tx.outputs["RBR Texture Alpha"], sh.inputs[k[1]])
    if color is not None:
        sh.inputs["Color"].default_value = (color[0], color[1], color[2], 1.0)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (350, 0)
    nt.links.new(sh.outputs["Surface"], out.inputs["Surface"])
    return m


def _material_suelo(nombre, t1, uv1, t2=None, uv2=None):
    """GEOM_BLOCK con color por vértice (atributo "suelo": rgb = tinte, alfa = cuánto se ve la segunda textura)."""
    m = _material(nombre, t1, colision=True, uv=uv1)
    nt = m.node_tree
    sh = next(q for q in nt.nodes if q.bl_idname == "ShaderNodeRBR")
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_type = "GEOMETRY"
    at.attribute_name = "suelo"
    at.location = (-450, -650)
    nt.links.new(at.outputs["Color"], sh.inputs["Color"])
    if t2 is not None:
        tx = nt.nodes.new("ShaderNodeRBRTexture")
        tx.name = "RBR Texture 2"
        tx.node_tree = t2
        tx.location = (-450, -350)
        u = nt.nodes.new("ShaderNodeUVMap")
        u.uv_map = uv2
        u.location = (-700, -350)
        nt.links.new(u.outputs["UV"], tx.inputs["UV"])
        nt.links.new(tx.outputs["RBR Texture Color"], sh.inputs["Texture 2"])
        nt.links.new(tx.outputs["RBR Texture Alpha"], sh.inputs["Texture 2 Alpha"])
        nt.links.new(at.outputs["Alpha"], sh.inputs["Blend"])
    return m


def _pixeles(ruta):
    """Imagen como matriz [fila desde el NORTE, columna, rgb] 0..1 en sRGB."""
    im = bpy.data.images.load(ruta, check_existing=False)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1, :, :3].copy()


def _bilineal(A, fx, fy):
    h, w = A.shape[:2]
    fx = np.clip(fx, 0, w - 1.001)
    fy = np.clip(fy, 0, h - 1.001)
    i, j = fx.astype(int), fy.astype(int)
    u, v = (fx - i)[:, None], (fy - j)[:, None]
    i1, j1 = np.minimum(i + 1, w - 1), np.minimum(j + 1, h - 1)
    return (A[j, i] * (1 - u) + A[j, i1] * u) * (1 - v) + (A[j1, i] * (1 - u) + A[j1, i1] * u) * v


def _coords(me):
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    return co.reshape(-1, 3), vi


def _capa(me, nombre, uv):
    (me.uv_layers.get(nombre) or me.uv_layers.new(name=nombre)).data.foreach_set("uv", uv.astype(np.float32).ravel())


ASPECTO = {"brillo": 1.0, "saturacion": 1.0, "niebla": 1.0}


def _revelar(c):
    """Color propio de una textura -> color en pantalla. Imita la luz del simulador (cielo y sol), que apaga un poco el color:
    RBR no ilumina el suelo, así que ese efecto tiene que ir en el tinte."""
    c = np.asarray(c, np.float32)
    l = c @ np.array([0.3, 0.59, 0.11], np.float32)
    c = l[..., None] + (c - l[..., None]) * (0.84 * ASPECTO["saturacion"])
    return np.clip(c * np.array([0.90, 0.90, 0.93], np.float32), 0, 1)


def _propio(own, foto):
    """Color propio de la textura con un 30 % del matiz de la foto satelital (misma cuenta que el simulador). Todo lineal."""
    lu = np.array([0.2126, 0.7152, 0.0722], np.float32)
    lm, ld = np.maximum(foto @ lu, 1e-3)[:, None], np.maximum(own @ lu, 1e-3)
    ld = ld[:, None] if own.ndim > 1 else ld
    return own * (0.7 + 0.3 * (foto / lm) / np.maximum(own / ld, 0.05)), lm / ld


def _tinte(me, c):
    a = me.color_attributes.get("suelo") or me.color_attributes.new(name="suelo", type="FLOAT_COLOR", domain="CORNER")
    a.data.foreach_set("color", np.clip(c, 0, 1).astype(np.float32).ravel())


def _ruido(X, Y, paso, semilla):
    """Ruido suave 0..1 con manchas de "paso" metros."""
    fx, fy = X / paso, Y / paso
    i, j = np.floor(fx).astype(np.int64), np.floor(fy).astype(np.int64)
    u, v = fx - i, fy - j
    u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)

    def h(a, b):
        q = (a * 374761393 + b * 668265263 + semilla * 982451653) & 0xFFFFFFFF
        q = ((q ^ (q >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((q ^ (q >> 16)) & 0xFFFF) / 65535.0
    return (h(i, j) * (1 - u) + h(i + 1, j) * u) * (1 - v) + (h(i, j + 1) * (1 - u) + h(i + 1, j + 1) * u) * v


def _manchas(X, Y, semilla):
    return 0.5 * _ruido(X, Y, 23.0, semilla) + 0.3 * _ruido(X, Y, 8.0, semilla + 1) + 0.2 * _ruido(X, Y, 3.1, semilla + 2)


def _escalon(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class _Niveles:
    """Segunda textura del suelo. El motor de RBR mezcla con alfa de vértice x alfa de la textura: la textura lleva en su alfa
    un relieve suave para que en los bordes asomen primero las partes altas. Es la misma versión en todas las caras: si cambiara
    de una cara a otra, en el juego se vería el borde recto de la malla."""

    PISO = 0.72   # alfa de las partes bajas

    def __init__(self, d):
        self.d = d
        self.trees = {}
        self.mats = {}

    def arbol(self, n, archivo, masc, suelo):
        if n in self.trees:
            return self.trees[n]
        if not masc:
            self.trees[n] = _arbol_textura(n, _imagen(self.d, archivo, n), suelo)
            return self.trees[n]
        g = _pixeles(os.path.join(self.d, masc))[:, :, 0]
        S = g.shape[0]
        im = bpy.data.images.load(os.path.join(self.d, archivo), check_existing=False)
        if tuple(im.size) != (S, S):
            im.scale(S, S)
        px = np.empty(S * S * 4, np.float32)
        im.pixels.foreach_get(px)
        bpy.data.images.remove(im)
        px = px.reshape(S, S, 4)
        px[:, :, 3] = self.PISO + (1 - self.PISO) * _escalon(0.3, 0.7, g[::-1])
        nom = n + "_mezcla"
        nu = bpy.data.images.new(nom, S, S, alpha=True)
        nu.alpha_mode = "CHANNEL_PACKED"
        nu.pixels.foreach_set(px.ravel())
        nu.filepath_raw = os.path.join(self.d, "texturas", nom + ".png")
        nu.file_format = "PNG"
        nu.save()
        bpy.data.images.remove(nu)
        self.trees[n] = _arbol_textura(nom, _imagen(self.d, "texturas/" + nom + ".png", nom), suelo, formato="DXT5")
        return self.trees[n]

    def aplicar(self, me, sel, idx, t1, uv1, suf, n, archivo, masc, suelo):
        """Caras "sel": segunda textura n. El peso es el alfa por esquina."""
        if not sel.any():
            return
        k = (suf, n)
        m = self.mats.get(k)
        if m is None:
            m = self.mats[k] = _material_suelo("rbr_%s_%s" % k, t1, uv1, self.arbol(n, archivo, masc, suelo), "UVsuelo2")
        i = me.materials.find(m.name)
        if i < 0:
            me.materials.append(m)
            i = len(me.materials) - 1
        idx[sel] = i


def _coser(obs, solos=()):
    """Donde se tocan caras con distinta segunda textura, su peso baja a 0 y queda la textura de base, que es la misma en
    las dos: así no se nota el borde de la malla. "solos": materiales de una sola textura (no se les toca el alfa)."""
    D, K, F = [], [], []
    ids = {}
    for ob in obs:
        me = ob.data
        co, vi = _coords(me)
        mi = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", mi)
        nom = [m.name if m else "" for m in me.materials] or [""]
        q = np.array([ids.setdefault(n, len(ids)) for n in nom], np.int64)[mi]
        D.append((me, vi, q))
        K.append(np.rint(co[vi][:, :2] * 200).astype(np.int64))
        F.append(np.repeat(q, 4))
    if not D:
        return 0
    K, F = np.concatenate(K), np.concatenate(F)
    _, inv = np.unique(K[:, 0] * (1 << 32) + K[:, 1], return_inverse=True)
    inv = inv.ravel()
    n = int(inv.max()) + 1
    lo, hi = np.full(n, 1 << 30), np.full(n, -1)
    np.minimum.at(lo, inv, F)
    np.maximum.at(hi, inv, F)
    choca = (lo != hi)[inv].reshape(-1, 4)
    # las caras vecinas a la unión también bajan, para que el cambio no quede en una sola fila
    cerca = np.zeros(n, bool)
    cerca[inv.reshape(-1, 4)[choca.any(1)].ravel()] = True
    tope = np.where(choca.ravel(), 0.0, np.where(cerca[inv], 0.6, 1.0))
    solo = {ids[x] for x in solos if x in ids}
    if solo:
        tope[np.isin(F, list(solo))] = 1.0
    k = 0
    for me, vi, q in D:
        c = np.empty(len(vi) * 4, np.float32)
        at = me.color_attributes["suelo"]
        at.data.foreach_get("color", c)
        c = c.reshape(-1, 4)
        c[:, 3] = np.minimum(c[:, 3], tope[k:k + len(vi)])
        _tinte(me, c)
        me.update()
        k += len(vi)
    return int(choca.any(1).sum())


class _Pintura:
    """Lo pintado con la brocha: textura y peso por punto."""

    def __init__(self, d, J):
        self.P = J.get("pintura")
        self.claro = (J.get("sueloFino") or {}).get("claro", 0.62)
        if self.P:
            a = _pixeles(os.path.join(d, self.P["file"]))
            self.id = np.rint(a[:, :, 0] * 255).astype(np.int32)
            self.w = a[:, :, 1]
            self.tex = {t["id"]: t for t in self.P["lista"]}
            self.d = d

    def ver(self, X, Y):
        """(id del texel, peso) en cada punto; el peso se interpola entre los texeles de esa misma textura."""
        P = self.P
        fx, fy = (X - P["x0"]) / P["paso"] - 0.5, (-Y - P["z0"]) / P["paso"] - 0.5
        i, j = np.floor(fx).astype(int), np.floor(fy).astype(int)
        u, v = fx - i, fy - j
        c = []
        for a, b, k in ((0, 0, (1 - u) * (1 - v)), (1, 0, u * (1 - v)), (0, 1, (1 - u) * v), (1, 1, u * v)):
            p, q = np.clip(i + a, 0, P["nx"] - 1), np.clip(j + b, 0, P["nz"] - 1)
            c.append((self.id[q, p], self.w[q, p] * k))
        return c

    def aplicar(self, me, co, vi, base, uv1, suf, niveles):
        """Pone la textura pintada como segunda textura en las caras que la llevan."""
        if not self.P or not self.tex:
            return 0
        C = self.ver(co[:, 0], co[:, 1])
        ids = [k for k in self.tex if any(((q == k) & (w > 0)).any() for q, w in C)]
        if not ids:
            return 0
        n4 = vi.reshape(-1, 4)
        W = np.stack([sum(np.where(q == k, w, 0) for q, w in C) for k in ids])   # [textura, vértice]
        fw = W[:, n4].sum(-1)
        g = fw.argmax(0)
        hay = fw.max(0) > 0.05
        if not hay.any():
            return 0
        antes = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", antes)
        uv = np.empty(len(vi) * 2, np.float32)
        me.uv_layers["UVsuelo2"].data.foreach_get("uv", uv)
        c = np.empty(len(vi) * 4, np.float32)
        me.color_attributes["suelo"].data.foreach_get("color", c)
        uv, c, h4, g4 = uv.reshape(-1, 2), c.reshape(-1, 4), np.repeat(hay, 4), np.repeat(g, 4)
        w = np.clip(W[g4, vi], 0, 1)
        met = np.array([self.tex[k]["metros"] for k in ids], np.float32)[g4]
        P = co[vi]
        q2 = P[:, :2].copy()
        tri = P.reshape(-1, 4, 3)
        nor = np.abs(np.cross(tri[:, 2] - tri[:, 0], tri[:, 3] - tri[:, 1]))
        nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
        for eje in (0, 1):   # paredes de roca: proyección lateral
            f = np.repeat((nor[:, 2] < 0.6) & (nor[:, eje] >= nor[:, 1 - eje]), 4)
            q2[f] = P[f][:, [1 - eje, 2]]
        uv[h4] = (q2 / met[:, None])[h4]
        tono = (0.88 + 0.24 * _manchas(co[:, 0], co[:, 1], 40))[vi]
        cl = self.claro
        # el tinte sale de todo lo pintado en ese punto, sea cual sea la textura de la cara: es continuo entre caras
        Wv = np.clip(W, 0, 1)[:, vi]
        su = Wv.sum(0)
        pr = np.stack([_revelar(np.array(self.tex[k].get("color", (1, 1, 1))) * cl) / cl for k in ids]).astype(np.float32)
        t = np.clip(tono[:, None] * (np.tensordot(Wv, pr, axes=(0, 0)) / np.maximum(su, 1e-6)[:, None]), 0, 1)
        su = np.clip(su, 0, 1)[:, None]
        c[:, :3] = c[:, :3] * (1 - su) + t * su
        c[h4, 3] = w[h4]
        _capa(me, "UVsuelo2", uv)
        idx = antes.copy()
        for k, i in enumerate(ids):
            f = hay & (g == k)
            if not f.any():
                continue
            t = self.tex[i]
            niveles.aplicar(me, f, idx, base, uv1, suf, "pintura_" + _limpio(t["nombre"]), t["file"], t.get("masc"), t["suelo"])
        _tinte(me, c)
        me.polygons.foreach_set("material_index", idx)
        at = me.attributes.get("pintada") or me.attributes.new("pintada", "INT", "FACE")
        at.data.foreach_set("value", hay.astype(np.int32))
        me.update()
        return int(hay.sum())


def suelo_fino(d, J, bloques, camino):
    """Suelo y pista con texturas repetibles: el color sale de la foto satelital (por vértice) y el detalle, de
    texturas de pocos metros. Terreno: tierra de base + pasto, roca u hojarasca según la zona. Pista: ripio con
    huellas que se funde en tierra en la banquina."""
    G = J.get("sueloFino")
    if not G or np is None or _rbr_modulo("ffi") is None:
        return False
    B, claro = J["bounds"], G["claro"]
    foto = _pixeles(os.path.join(d, J["texture"]["file"]))
    # promedio en celdas de ~1,5 m para que cada vértice represente su entorno
    k = max(1, int(round(1.5 / J["texture"]["mPerPx"])))
    fh, fw = foto.shape[0] // k, foto.shape[1] // k
    foto = foto[:fh * k, :fw * k].reshape(fh, k, fw, k, 3).mean((1, 3))
    color = lambda X, Y: _bilineal(foto, (X - B["xMin"]) / (B["xMax"] - B["xMin"]) * fw - 0.5, (B["yMax"] - Y) / (B["yMax"] - B["yMin"]) * fh - 0.5)
    M = G["mezcla"]
    mez = _pixeles(os.path.join(d, M["file"]))
    lin = lambda x: np.clip(np.asarray(x, np.float32), 0, 1) ** 2.2
    hw, sh = J["road"]["halfWidth"], J["road"].get("shoulder") or 3.0
    cp, ct = lin(G["pista"]["color"]), lin(G["tierra"]["color"])
    cc = np.stack([lin(G[q]["color"]) for q in ("pasto", "roca", "bosque")])
    # eje del camino, para saber a qué distancia queda cada punto
    eje_c = None
    if camino is not None:
        R0 = cargar_json(d, J["roadMesh"]["file"])
        u0, v0 = np.abs(np.array(R0["uv"], np.float32).reshape(-1, 2)[:, 0]), np.array(R0["v"], np.float32).reshape(-1, 3)[:, :2]
        eje_c = v0[u0 <= max(0.35, float(u0.min()) + 0.01)]

    def lejos(X, Y, tope):
        """Distancia al eje del camino, recortada en "tope"."""
        D = np.full(len(X), tope, np.float32)
        if eje_c is None or not len(eje_c):
            return D
        for a in range(0, len(eje_c), 24):
            E0 = eje_c[a:a + 24]
            lo, hi = E0.min(0) - tope, E0.max(0) + tope
            f = np.flatnonzero((X > lo[0]) & (X < hi[0]) & (Y > lo[1]) & (Y < hi[1]))
            if len(f):
                D[f] = np.minimum(D[f], np.sqrt((X[f, None] - E0[:, 0]) ** 2 + (Y[f, None] - E0[:, 1]) ** 2).min(1))
        return D

    def pinta(X, Y, dist_c, W=None):
        """Color del suelo como en el simulador: cerca del camino manda el color del ripio y la tierra; lejos, la foto."""
        m = lin(color(X, Y))
        ripio = _propio(cp, m)[0]
        gris = (ripio @ np.array([0.2126, 0.7152, 0.0722], np.float32))[:, None] * np.array([1.06, 1.0, 0.9])
        pista = (ripio * 0.84 + gris * 0.16) * 1.12
        borde = _propio((cp + ct) / 2, m)[0]
        q = _escalon(hw - 1.2, hw + 0.6, dist_c)[:, None]
        cam = pista * (1 - q) + borde * q
        if W is None:
            suelo = m
        else:
            t = np.clip(1 - W.sum(1), 0, 1)[:, None]
            own = (W @ cc + t * ct) / np.maximum(W.sum(1)[:, None] + t, 1e-3)
            o, kl = _propio(own, m)
            suelo = m * 0.9 + o * kl * 0.1
        q = _escalon(hw + 0.25 * sh, hw + 1.1 * sh, dist_c)[:, None]
        return _revelar(np.clip(cam * (1 - q) + suelo * q, 0, 1) ** (1 / 2.2))
    img = {q: _imagen(d, G[q]["file"], "fino_" + q) for q in ("tierra", "pista")}
    CL = (("pasto", "GRASS"), ("roca", "ROCK"), ("bosque", "FOREST"))
    base = _arbol_textura("suelo_tierra", img["tierra"], "DIRT")
    niv = _Niveles(d)
    # clases con física propia (agua, asfalto, barro, arena): misma tierra, otro agarre
    sm = J["surfaceMap"]
    sup = _pixeles(os.path.join(d, sm["file"]))
    leg = {c["name"]: np.array(c["rgb"], np.float32) / 255 for c in sm["legend"]}
    esp = [c for c in ("WATER", "ASPHALT", "MUD", "SAND") if c in leg]
    dist = lambda P, c: (np.abs(P - leg[c]).max(-1) < 0.03)
    metros = np.array([G[q]["metros"] for q, _ in CL], np.float32)
    extra = {}
    pint = _Pintura(d, J)
    npin = 0
    for ob in bloques:
        me = ob.data
        co, vi = _coords(me)
        n4 = vi.reshape(-1, 4)
        W = _bilineal(mez, (co[:, 0] - M["x0"]) / M["paso"], (-co[:, 1] - M["z0"]) / M["paso"])
        # las laderas empinadas son roca
        nor = np.empty(len(me.vertices) * 3, np.float32)
        me.vertex_normals.foreach_get("vector", nor)
        nor = nor.reshape(-1, 3)
        emp = np.clip((0.82 - nor[:, 2]) / 0.2, 0, 1)
        W = W * (1 - emp)[:, None]
        W[:, 1] += emp
        cara = W[n4].sum(1).argmax(-1)
        cl = np.repeat(cara, 4)
        w = W[vi]
        propio = w[np.arange(len(vi)), cl]
        otro = np.where(np.arange(3)[None] == cl[:, None], 0, w).max(1)
        # en el límite entre dos clases la mezcla llega a 0 y se ve la tierra de base: no hay costuras
        mz = np.clip((propio - otro) * 1.5, 0, 1)
        # manchones: la tierra asoma entre el pasto, la hojarasca y la roca, y el tono cambia de un lugar a otro
        a, e = _manchas(co[:, 0], co[:, 1], 11), _manchas(co[:, 0], co[:, 1], 23)
        mz = mz * (0.25 + 0.75 * _escalon(0.3, 0.52, a))[vi]
        tono = (0.88 + 0.24 * e)[:, None] * (1 + (a[:, None] - 0.5) * np.array([0.05, 0.01, -0.05]))
        P = co[vi]
        c = np.ones((len(vi), 4), np.float32)
        c[:, :3] = (pinta(co[:, 0], co[:, 1], lejos(co[:, 0], co[:, 1], hw + 1.2 * sh), W) / claro * tono)[vi]
        c[:, 3] = mz
        _capa(me, "UVsuelo", P[:, :2] / G["tierra"]["metros"])
        uv2 = P[:, :2].copy()
        nc = np.abs(nor[n4].mean(1))
        for eje in (0, 1):   # paredes: proyección lateral para que la roca no se estire
            f = np.repeat((nc[:, 2] < 0.6) & (nc[:, eje] >= nc[:, 1 - eje]) & (cara == 1), 4)
            uv2[f] = P[f][:, [1 - eje, 2]]
        _capa(me, "UVsuelo2", uv2 / metros[cl][:, None])
        _tinte(me, c)
        cen = co[n4].mean(1)
        fx = np.clip(((cen[:, 0] - B["xMin"]) / (B["xMax"] - B["xMin"]) * sup.shape[1]).astype(int), 0, sup.shape[1] - 1)
        fy = np.clip(((B["yMax"] - cen[:, 1]) / (B["yMax"] - B["yMin"]) * sup.shape[0]).astype(int), 0, sup.shape[0] - 1)
        q = sup[fy, fx]
        idx = cara.astype(np.int32)
        me.materials.clear()
        for k, (q0, f0) in enumerate(CL):
            niv.aplicar(me, cara == k, idx, base, "UVsuelo", "suelo", "suelo_" + q0, G[q0]["file"], G[q0].get("masc"), f0)
        for e in esp:
            h = dist(q, e)
            if h.any():
                if e not in extra:
                    extra[e] = _material_suelo("rbr_suelo_" + e.lower(), _arbol_textura("suelo_" + e.lower(), img["tierra"], e), "UVsuelo")
                me.materials.append(extra[e])
                idx[h] = len(me.materials) - 1
                c[np.repeat(h, 4), 3] = 1
        _tinte(me, c)
        me.polygons.foreach_set("material_index", idx)
        me.update()
        npin += pint.aplicar(me, co, vi, base, "UVsuelo", "suelo", niv)
    if camino is not None:
        R = cargar_json(d, J["roadMesh"]["file"])
        me = camino.data
        co, vi = _coords(me)
        uv = np.array(R["uv"], np.float32).reshape(-1, 2)
        propia = (J.get("texturas") or {}).get("pista")
        if propia:
            n = "pista_" + _limpio(propia["nombre"])
            t1 = _arbol_textura(n, _imagen(d, propia["file"], n), propia["suelo"], camino=True)
            u1 = uv / propia["metros"]
        else:
            g = "DIRT" if J["road"].get("tipo") == "DIRT" else "GRAVEL"
            t1 = _arbol_textura("suelo_camino", img["pista"], g, camino=True)
            u1 = np.stack([0.5 + uv[:, 0] / (2 * hw), uv[:, 1] / (2 * hw)], 1)
        ab = np.abs(uv[:, 0])
        E = max(float(ab.max()), hw + 0.1)
        b = np.clip((ab - hw) / (0.75 * (E - hw)), 0, 1)
        sat = pinta(co[:, 0], co[:, 1], ab)
        centro = np.ones(3) * claro if propia else sat
        c = np.ones((len(vi), 4), np.float32)
        c[:, :3] = ((centro * (1 - b[:, None]) + sat * b[:, None]) / claro)[vi]
        # la pista también varía: tramos con la tierra más a la vista, zonas húmedas y secas
        s1, o1 = uv[:, 1], uv[:, 0]
        a, e = _manchas(s1, o1 * 1.6 + 50, 5), _manchas(s1 * 0.6, o1 + 90, 9)
        tie = _escalon(0.46, 0.68, a) * (0.0 if propia else 0.75)
        c[:, 3] = np.maximum(b, tie)[vi]
        c[:, :3] *= ((0.88 + 0.24 * e)[:, None] * (1 + (a[:, None] - 0.5) * np.array([0.05, 0.0, -0.05])))[vi]
        _capa(me, "UVpista", u1[vi])
        _capa(me, "UVsuelo2", co[vi, :2] / G["tierra"]["metros"])
        me.materials.clear()
        idx = np.zeros(len(me.polygons), np.int32)
        niv.aplicar(me, idx == 0, idx, t1, "UVpista", "pista", "suelo_banquina", G["tierra"]["file"], G["tierra"].get("masc"), "GRAVEL")
        _tinte(me, c)
        me.polygons.foreach_set("material_index", idx)
        me.update()
        npin += pint.aplicar(me, co, vi, t1, "UVpista", "pista", niv)
    cos = _coser(bloques, [m.name for m in extra.values()]) + (_coser([camino]) if camino is not None else 0)
    print("Uniones entre texturas suavizadas: %d caras" % cos)
    if pint.P:
        print("Pintura: %d caras, texturas: %s" % (npin, ", ".join(t["nombre"] for t in pint.tex.values())))
    T = J.setdefault("texturas", {})
    if not T.get("piedras"):
        T["piedras"] = {"file": G["piedra"]["file"], "nombre": "roca", "metros": G["piedra"]["metros"], "suelo": "ROCK"}
    print("Suelo fino: foto satelital como color y texturas de %.1f a %.1f m (%s)." % (min(metros.min(), G["tierra"]["metros"]), 2 * J["road"]["halfWidth"], "pista propia" if (J.get("texturas") or {}).get("pista") else "pista de ripio"))
    return True


def _peso_zona(P, X, Y):
    """Peso 0..1 dentro del polígono con borde suave de 4 m (igual que en el editor)."""
    ins = np.zeros(X.shape, bool)
    d2 = np.full(X.shape, 1e18)
    for i in range(len(P)):
        ax, ay = P[i]
        bx, by = P[i - 1]
        with np.errstate(divide="ignore", invalid="ignore"):
            cr = ((ay > Y) != (by > Y)) & (X < (bx - ax) * (Y - ay) / ((by - ay) or 1e-12) + ax)
        ins ^= cr
        ux, uy = bx - ax, by - ay
        t = np.clip(((X - ax) * ux + (Y - ay) * uy) / ((ux * ux + uy * uy) or 1.0), 0, 1)
        d2 = np.minimum(d2, (ax + ux * t - X) ** 2 + (ay + uy * t - Y) ** 2)
    s = np.clip((np.where(ins, 1, -1) * np.sqrt(d2) + 2) / 4, 0, 1)
    return s * s * (3 - 2 * s)


def aplicar_texturas(d, J, bloques, camino, piedras, fino=False):
    """Texturas cargadas en el editor: pista, piedras y zonas de terreno (mezcladas con la foto satelital)."""
    T = J.get("texturas") or {}
    if _rbr_modulo("ffi") is None or np is None:
        return
    p = T.get("pista")
    if p and camino is not None and not fino:
        R = cargar_json(d, J["roadMesh"]["file"])
        me = camino.data
        vi = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", vi)
        uvv = np.array(R["uv"], np.float32).reshape(-1, 2) / p["metros"]
        lay = me.uv_layers.new(name="UVpista")
        lay.data.foreach_set("uv", uvv[vi].ravel())
        n = "pista_" + _limpio(p["nombre"])
        m = _material("rbr_" + n, _arbol_textura(n, _imagen(d, p["file"], n), p["suelo"], camino=True), colision=True, uv="UVpista")
        me.materials.clear()
        me.materials.append(m)
        print("Textura de la pista:", p["nombre"])
    p = T.get("piedras")
    if p:
        n = "piedras_" + _limpio(p["nombre"])
        tree = _arbol_textura(n, _imagen(d, p["file"], n), p["suelo"])
        for ob in piedras:
            me = ob.data
            choca = ob.get("rbr_choca", 1)
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            vi = np.empty(len(me.loops), np.int32)
            me.loops.foreach_get("vertex_index", vi)
            tri = co[vi].reshape(-1, 3, 3)
            nor = np.abs(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]))
            eje = nor.argmax(1)
            a, b = np.array([1, 0, 0])[eje], np.array([2, 2, 1])[eje]
            k = np.arange(len(tri))
            uv = np.stack([tri[k[:, None], np.arange(3)[None], a[:, None]], tri[k[:, None], np.arange(3)[None], b[:, None]]], -1) / p["metros"]
            lay = me.uv_layers.new(name="UVpiedra")
            lay.data.foreach_set("uv", uv.astype(np.float32).ravel())
            me.materials.clear()
            me.materials.append(_material("rbr_" + n + ("" if choca else "_deco"), tree, colision=bool(choca), uv="UVpiedra"))
        print("Textura de las piedras:", p["nombre"])
    zonas = T.get("zonas") or []
    if zonas and bloques and bloques[0].data.materials:
        base = bloques[0].data.materials[0]
        mats = []
        for z in zonas:
            n = "zona_" + _limpio(z["zona"] + "_" + z["nombre"])
            if fino:
                t1 = next(q for q in base.node_tree.nodes if q.name == "RBR Texture").node_tree
                mats.append(_material_suelo("rbr_" + n, t1, "UVsuelo", _arbol_textura(n, _imagen(d, z["file"], "img_" + n), z["suelo"]), "UVsuelo2"))
                continue
            m = base.copy()
            m.name = "rbr_" + n
            nt = m.node_tree
            sh = next(q for q in nt.nodes if q.bl_idname == "ShaderNodeRBR")
            tx = nt.nodes.new("ShaderNodeRBRTexture")
            tx.name = "RBR Texture 2"
            tx.node_tree = _arbol_textura(n, _imagen(d, z["file"], "img_" + n), z["suelo"])
            tx.location = (-450, -350)
            u = nt.nodes.new("ShaderNodeUVMap")
            u.uv_map = "UVzona"
            u.location = (-700, -350)
            at = nt.nodes.new("ShaderNodeAttribute")
            at.attribute_type = "GEOMETRY"
            at.attribute_name = "mezcla"
            at.location = (-450, -650)
            nt.links.new(u.outputs["UV"], tx.inputs["UV"])
            nt.links.new(tx.outputs["RBR Texture Color"], sh.inputs["Texture 2"])
            nt.links.new(tx.outputs["RBR Texture Alpha"], sh.inputs["Texture 2 Alpha"])
            nt.links.new(at.outputs["Alpha"], sh.inputs["Blend"])
            mats.append(m)
        nb = 0
        for ob in bloques:
            me = ob.data
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            W = np.stack([_peso_zona(z["poly"], co[:, 0], co[:, 1]) for z in zonas])
            if not (W > 0).any():
                continue
            vi = np.empty(len(me.loops), np.int32)
            me.loops.foreach_get("vertex_index", vi)
            q = vi.reshape(-1, 4)
            fw = W[:, q].sum(-1)
            # si dos zonas se pisan, manda la última de la lista (como en el editor)
            gana = np.where((fw > 2).any(0), len(zonas) - 1 - (fw[::-1] > 2).argmax(0), fw.argmax(0))
            hay = fw.max(0) > 0
            at = me.attributes.get("pintada")
            if at is not None:   # lo pintado con la brocha queda encima de las zonas
                pin = np.empty(len(me.polygons), np.int32)
                at.data.foreach_get("value", pin)
                hay &= pin == 0
            idx = np.where(hay, gana + 1, 0)
            zl = np.repeat(gana, 4)
            met = np.array([z["metros"] for z in zonas], np.float32)[zl]
            if fino:
                antes = np.empty(len(me.polygons), np.int32)
                me.polygons.foreach_get("material_index", antes)
                uv = np.empty(len(vi) * 2, np.float32)
                me.uv_layers["UVsuelo2"].data.foreach_get("uv", uv)
                c = np.empty(len(vi) * 4, np.float32)
                me.color_attributes["suelo"].data.foreach_get("color", c)
                uv, c, h4 = uv.reshape(-1, 2), c.reshape(-1, 4), np.repeat(hay, 4)
                w = W[zl, vi][h4]
                uv[h4] = (co[vi, :2] / met[:, None])[h4]
                c[h4, :3] = c[h4, :3] * (1 - w[:, None]) + w[:, None]
                c[h4, 3] = w
                _capa(me, "UVsuelo2", uv)
                _tinte(me, c)
                k0 = len(me.materials)
                for m in mats:
                    me.materials.append(m)
                me.polygons.foreach_set("material_index", np.where(hay, k0 + gana, antes).astype(np.int32))
                me.update()
                nb += 1
                continue
            me.uv_layers.new(name="UVzona").data.foreach_set("uv", (co[vi, :2] / met[:, None]).astype(np.float32).ravel())
            c = np.ones((len(vi), 4), np.float32)
            c[:, 3] = np.where(np.repeat(hay, 4), W[zl, vi], 0)
            me.color_attributes.new(name="mezcla", type="FLOAT_COLOR", domain="CORNER").data.foreach_set("color", c.ravel())
            for m in mats:
                me.materials.append(m)
            me.polygons.foreach_set("material_index", idx.astype(np.int32))
            me.update()
            nb += 1
        print("Zonas con textura propia: %d en %d bloques" % (len(zonas), nb))


def colisiones_arboles(J, col, puntos):
    """Tronco invisible para cada árbol y zona blanda para cada arbusto."""
    me = None
    na = 0
    for (x, y, z, s, kind) in puntos:
        if kind == 3:
            ob = bpy.data.objects.new("blando_arbusto", None)
            ob.empty_display_type = "SPHERE"
            ob.empty_display_size = 1.0
            ob.scale = (0.8 * s, 0.8 * s, 0.9 * s)
            ob.location = (x, y, z + 0.8 * s)
            if hasattr(ob, "rbr_object_settings"):
                ob.rbr_object_settings.soft_collision = True
                ob.rbr_object_settings.collision_physics.physics = "BUSH"
        else:
            if me is None:
                me = _colision("col_tronco", *_prisma(0.22, -0.3, 4.0), "TREE")
            ob = bpy.data.objects.new("col_tronco", me)
            ob.location = (x, y, z)
            ob.scale = (s, s, s)
        col.objects.link(ob)
        _oculta(ob)
        na += 1
    print("Colisiones de vegetación:", na)


def construir_objetos(d, J, col):
    """Objetos cargados en el editor 3D: malla + material RBR + colisión, una copia enlazada por instancia."""
    if not J.get("objetos") or np is None:
        return
    from mathutils import Quaternion, Vector
    D = cargar_json(d, J["objetos"])
    rbr = _rbr_modulo("shaders.texture") is not None
    bv = _bvh_suelo(col)
    modelos = []
    for O in D["objetos"]:
        with open(os.path.join(d, O["bin"]), "rb") as f:
            b = f.read()
        F = np.frombuffer(b, "<f4", O["nv"] * 8).reshape(-1, 8)
        I = np.frombuffer(b, "<u4", O["ni"], O["nv"] * 32)
        som = np.frombuffer(b, "<f4", O["nv"], O["nv"] * 32 + O["ni"] * 4) if O.get("sombra") else None
        nom = _limpio(O["nombre"])
        mats = []
        for k, M in enumerate(O["mats"]):
            n = "%s_%d" % (nom, k)
            if M["tex"]:
                img = _imagen(d, M["tex"], n)
            else:
                img = bpy.data.images.new(n, 16, 16)
                img.pixels.foreach_set(np.tile(np.array(M["color"] + [M["op"]], np.float32), 256))
                img.filepath_raw = os.path.join(d, "objetos", n + ".png")
                img.file_format = "PNG"
                img.save()
            if rbr:
                alfa = M["alfa"] or M["op"] < 0.99
                exacta = O["colision"] == "edificio"
                tr = _arbol_textura(n, img, "ROCK" if exacta and not alfa else None, formato="DXT5" if alfa else "DXT1")
                mats.append(_material("rbr_" + n, tr, color=M["color"] if M["tex"] else None, tipo="OBJECT_BLOCK" if alfa else "GEOM_BLOCK",
                                      colision=exacta and not alfa, capa="NEAR" if exacta else "ANY"))
            else:
                m = bpy.data.materials.new(n)
                m.use_nodes = True
                ti = m.node_tree.nodes.new("ShaderNodeTexImage")
                ti.image = img
                m.node_tree.links.new(ti.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
                mats.append(m)
        fcs, mi = [], []
        for P in O["partes"]:
            q = I[P["i0"]:P["i0"] + P["ni"]].reshape(-1, 3).astype(np.int64) + P["v0"]
            q = q[(q[:, 0] != q[:, 1]) & (q[:, 1] != q[:, 2]) & (q[:, 0] != q[:, 2])]
            fcs.append(q)
            mi.append(np.full(len(q), P["mat"], np.int32))
        q = np.concatenate(fcs)
        mi = np.concatenate(mi)
        me = bpy.data.meshes.new(nom)
        me.vertices.add(len(F))
        me.vertices.foreach_set("co", F[:, :3].astype(np.float32).ravel())
        me.loops.add(len(q) * 3)
        me.loops.foreach_set("vertex_index", q.astype(np.int32).ravel())
        me.polygons.add(len(q))
        me.polygons.foreach_set("loop_start", np.arange(len(q), dtype=np.int32) * 3)
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", mi)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", F[q.ravel(), 6:8].astype(np.float32).ravel())
        if som is not None:
            # sombra propia de la copa o de la mata: color por vértice, que RBR multiplica por la textura
            s4 = np.ones((len(q) * 3, 4), np.float32)
            s4[:, :3] = som[q.ravel()][:, None]
            me.color_attributes.new(name="sombra", type="FLOAT_COLOR", domain="CORNER").data.foreach_set("color", s4.ravel())
            for m in mats if rbr else ():
                nt = m.node_tree
                at = nt.nodes.new("ShaderNodeAttribute")
                at.attribute_type = "GEOMETRY"
                at.attribute_name = "sombra"
                at.location = (-450, 300)
                nt.links.new(at.outputs["Color"], next(n for n in nt.nodes if n.bl_idname == "ShaderNodeRBR").inputs["Color"])
        me.update(calc_edges=True)
        me.normals_split_custom_set_from_vertices(F[:, 3:6].tolist())
        if O["maxTris"] and len(q) > O["maxTris"]:
            tmp = bpy.data.objects.new("tmp", me)
            col.objects.link(tmp)
            md = tmp.modifiers.new("liviano", "DECIMATE")
            md.ratio = O["maxTris"] / len(q)
            me2 = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            bpy.data.objects.remove(tmp)
            bpy.data.meshes.remove(me)
            me2.name = nom
            me = me2
            print("%s: %d -> %d triángulos" % (O["nombre"], len(q), len(me.polygons)))
        dx, alto, dy = O["dim"]
        c, cm = O["colision"], None
        if c in ("arbol", "poste"):
            cm = _colision("col_" + nom, *_prisma(max(0.05, O["radio"]), -0.3, min(alto, 6.0)), "TREE" if c == "arbol" else "METAL_POLE")
        elif c in ("roca", "barrera"):
            cm = _colision("col_" + nom, *_caja(dx * (0.85 if c == "roca" else 1), dy * (0.85 if c == "roca" else 1), -0.3, alto * (0.9 if c == "roca" else 1)), "ROCK" if c == "roca" else "METAL_BARRIER", "LARGE" if c == "roca" and max(dx, dy) > 1.5 else "MEDIUM")
        modelos.append((O, me, cm))
    n = nc = 0
    for (k, x, y, dz, giro, s, z) in D["instancias"]:
        O, me, cm = modelos[k]
        h = bv.ray_cast(Vector((x, y, 5000.0)), Vector((0, 0, -1))) if bv else (None, None)
        z = (h[0].z if h[0] is not None else z) + dz
        for m, q in ((me, False), (cm, True)):
            if m is None:
                continue
            ob = bpy.data.objects.new(m.name, m)
            ob.location = (x, y, z)
            if O.get("suelo") and h[1] is not None:
                nr = h[1].copy() if h[1].z > 0 else -h[1]
                if nr.z < 0.77:
                    nr.z = 0
                    nr = nr.normalized() * 0.638 + Vector((0, 0, 0.77))
                ob.rotation_euler = (Vector((0, 0, 1)).rotation_difference(nr) @ Quaternion((0, 0, 1), giro)).to_euler()
            else:
                ob.rotation_euler = (0, 0, giro)
            ob.scale = (s, s, s)
            col.objects.link(ob)
            if q:
                _oculta(ob)
                nc += 1
            else:
                ob["rbr_tipo"] = "objeto"
        if O["colision"] == "arbusto":
            dx, alto, dy = O["dim"]
            ob = bpy.data.objects.new("blando_" + me.name, None)
            ob.empty_display_type = "SPHERE"
            ob.empty_display_size = 1.0
            ob.scale = (dx * s / 2, dy * s / 2, alto * s / 2)
            ob.location = (x, y, z + alto * s / 2)
            ob.rotation_euler = (0, 0, giro)
            if hasattr(ob, "rbr_object_settings"):
                ob.rbr_object_settings.soft_collision = True
                ob.rbr_object_settings.collision_physics.physics = "BUSH"
            col.objects.link(ob)
            _oculta(ob)
            nc += 1
        n += 1
    print("Objetos del editor: %d (%d modelos), %d colisiones" % (n, len(modelos), nc))


def configurar_rbr(J, bloques, camino, img, extras=()):
    """Si está instalado el addon RBR Track Exporter: arma el material RBR (Geom Block cercano con colisión,
    textura RBR con la foto satelital), asigna Driveline y CarLocation y el nombre del tramo."""
    import sys
    import importlib
    base = next((k for k in sys.modules if k.split(".")[-1] == "rbr_track_exporter"), None)
    if base is None or not hasattr(bpy.types.Scene, "rbr_scene_settings"):
        print("Addon RBR Track Exporter no encontrado: se omite la configuración RBR (queda el material común).")
        return False
    try:
        tmod = importlib.import_module(base + ".shaders.texture")
        tree = tmod.setup_texture_node_tree(bpy.context, "suelo_satelital", False)
        for n in tree.nodes:
            if n.bl_idname == "ShaderNodeTexImage":
                n.image = img
        m = bpy.data.materials.new("rbr_suelo")
        m.use_nodes = True
        nt = m.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        sh = nt.nodes.new("ShaderNodeRBR")
        sh.mesh_type = "GEOM_BLOCK"
        sh.geom_block_type = "NEAR"
        sh.is_geom_block_collision = True
        tx = nt.nodes.new("ShaderNodeRBRTexture")
        tx.node_tree = tree
        tx.location = (-450, 0)
        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.location = (-700, 0)
        uv.uv_map = "UVMap"
        nt.links.new(uv.outputs["UV"], tx.inputs["UV"])
        nt.links.new(tx.outputs["RBR Texture Color"], sh.inputs["Texture 1"])
        nt.links.new(tx.outputs["RBR Texture Alpha"], sh.inputs["Texture 1 Alpha"])
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (350, 0)
        nt.links.new(sh.outputs["Surface"], out.inputs["Surface"])
        for o in list(bloques) + ([camino] if camino else []) + [e for e in extras if e]:
            o.data.materials.clear()
            o.data.materials.append(m)
        deco = [e for e in extras if not e.get("rbr_choca", 1)]
        if deco:
            m0 = m.copy()
            m0.name = "rbr_suelo_deco"
            for n in m0.node_tree.nodes:
                if n.bl_idname == "ShaderNodeRBR":
                    n.is_geom_block_collision = False
            for e in deco:
                e.data.materials.clear()
                e.data.materials.append(m0)
        st = bpy.context.scene.rbr_scene_settings
        # los de este tramo (si ya habia otro importado, Blender los renombra con .001)
        propios = bloques[0].users_collection[0].objects
        st.driveline = next(o for o in propios if o.name.startswith("Driveline"))
        st.car_location = next(o for o in propios if o.name.startswith("CarLocation"))
        st.track_name = J["name"][:40]
        st.surface = "GRAVEL"
        st.track_id = id_libre(J)
        print("Addon RBR configurado: material RBR, Driveline, CarLocation y Track ID %d asignados. Falta elegir la carpeta de exportación." % st.track_id)
        return True
    except Exception as e:
        FALLAS.append("configuración del addon: %r" % e)
        print("No se pudo configurar el addon RBR automáticamente:", repr(e))
        return False


def configurar_superficies(d, J, camino):
    """Superficies físicas de RBR por zona. Lee superficies_color.png (clase de suelo de cada punto del mapa) y arma
    en la textura del terreno una grilla de regiones (9x9 regiones de 16x16 celdas, ~14 m por celda) con el material
    físico de RBR que corresponde (grava, tierra, pasto, bosque, asfalto, barro, agua, arena, roca) y para cada
    humedad (seco / húmedo / mojado). El camino usa una textura propia, marcada como camino y toda de grava."""
    import sys
    import importlib
    base = next((k for k in sys.modules if k.split(".")[-1] == "rbr_track_exporter"), None)
    sm = J.get("surfaceMap") or {}
    ruta = os.path.join(d, sm.get("file", "superficies_color.png"))
    if base is None or not os.path.exists(ruta):
        return False
    try:
        import numpy as np
        MID = importlib.import_module(base + ".types").MaterialId
        tmod = importlib.import_module(base + ".shaders.texture")
        ffi = importlib.import_module(base + ".ffi")
        bloques = [o for o in (camino.users_collection[0].objects if camino is not None else bpy.data.objects) if o.name.startswith("GeomBlock")]
        if not bloques or not bloques[0].data.materials:
            return False
        mat = bloques[0].data.materials[0]
        nodo = next((n for n in mat.node_tree.nodes if n.name == "RBR Texture"), None)
        if nodo is None:
            return False
        tree = nodo.node_tree
        img = next((n.image for n in tree.nodes if n.bl_idname == "ShaderNodeTexImage" and n.image), None)
        # clases de suelo por pixel (la fila 0 de la imagen de Blender es el SUR, igual que v de la UV)
        sim = bpy.data.images.load(ruta, check_existing=False)
        w, h = sim.size
        a = np.empty(w * h * 4, np.float32)
        sim.pixels.foreach_get(a)
        a = a.reshape(h, w, 4)[:, :, :3] * 255.0
        bpy.data.images.remove(sim)
        pal = np.array([c["rgb"] for c in sm["legend"]], np.float32)
        ids = [c["id"] for c in sm["legend"]]
        cls = np.array(ids)[np.argmin(((a[:, :, None, :] - pal[None, None]) ** 2).sum(-1), axis=2)]

        def mid(*nombres):
            return [getattr(MID, n).value for n in nombres]
        tab = {0: mid("GRAVEL_MEDIUM_SHALLOW_DRY", "GRAVEL_MEDIUM_SHALLOW_DAMP", "GRAVEL_MEDIUM_SHALLOW_WET"),
               1: mid("DIRT_MEDIUM_DRY", "DIRT_MEDIUM_DAMP", "DIRT_MEDIUM_WET"),
               2: mid("GRASS_MEDIUM_DRY", "GRASS_MEDIUM_DAMP", "GRASS_MEDIUM_WET"),
               3: mid("GRASS_SOFT_DRY", "GRASS_SOFT_DAMP", "GRASS_SOFT_WET"),
               4: mid("TARMAC_MEDIUM_CLEAN_DRY", "TARMAC_MEDIUM_CLEAN_DAMP", "TARMAC_MEDIUM_CLEAN_WET"),
               5: mid("DIRT_SOFT_DRY", "DIRT_SOFT_DAMP", "DIRT_SOFT_WET"),
               6: [MID.WATER_SURFACE.value] * 3,
               7: mid("DIRT_SOFT_DRY", "DIRT_SOFT_DAMP", "DIRT_SOFT_WET"),
               8: mid("ROUGH_VERYROUGH_DRY", "ROUGH_VERYROUGH_DAMP", "ROUGH_VERYROUGH_WET")}
        NT = 9
        NC = NT * 16
        ix = np.arange(NC * 16) * w // (NC * 16)
        iy = np.arange(NC * 16) * h // (NC * 16)   # la imagen puede no ser cuadrada
        c2 = cls[np.ix_(iy, ix)].reshape(NC, 16, NC, 16).transpose(0, 2, 1, 3).reshape(NC, NC, 256)
        cnt = np.stack([(c2 == k).sum(-1) for k in range(9)], -1).astype(np.float32)
        for k in (0, 4):   # el camino (6-8 m) es más fino que una celda: grava/asfalto cuentan solo si dominan la celda
            cnt[..., k] = np.where(cnt[..., k] >= 128, cnt[..., k], 0)
        dom = np.where(cnt.sum(-1) > 0, cnt.argmax(-1), 1)
        internal = tree.nodes["internal"]
        internal.material_maps.clear()
        for ti in range(NT):
            for tj in range(NT):
                mm = internal.material_maps.add()
                mm._init()
                mm.position_1 = (tj / NT, ti / NT)
                mm.position_2 = ((tj + 1) / NT, (ti + 1) / NT)
                sub = dom[ti * 16:(ti + 1) * 16, tj * 16:(tj + 1) * 16]
                for pidx in range(9):
                    g = mm.maps[pidx]
                    wet = pidx // 3
                    for i in range(16):
                        cols = g.rows[i].cols
                        for j in range(16):
                            cols[j].material_id = tab[int(sub[i, j])][wet]
        # textura propia para el camino (superficie de camino, grava)
        if camino is not None and img is not None:
            rt = tmod.setup_texture_node_tree(bpy.context, "suelo_camino", True)
            for n in rt.nodes:
                if n.bl_idname == "ShaderNodeTexImage":
                    n.image = img
            g = mid("GRAVEL_MEDIUM_SHALLOW_DRY", "GRAVEL_MEDIUM_SHALLOW_DAMP", "GRAVEL_MEDIUM_SHALLOW_WET")
            ffi.set_material_maps(rt, {p: [[g[p // 3]] * 16 for _ in range(16)] for p in range(9)})
            m2 = mat.copy()
            m2.name = "rbr_camino"
            for n in m2.node_tree.nodes:
                if n.name == "RBR Texture":
                    n.node_tree = rt
            camino.data.materials.clear()
            camino.data.materials.append(m2)
        print("Superficies RBR por zona: grilla de %dx%d celdas (~%.0f m); camino aparte (grava)." % (NC, NC, (J["bounds"]["xMax"] - J["bounds"]["xMin"]) / NC))
        return True
    except Exception as e:
        FALLAS.append("superficies: %r" % e)
        print("No se pudieron asignar las superficies por zona:", repr(e))
        return False


def _rbr_modulo(nombre):
    import sys
    import importlib
    base = next((k for k in sys.modules if k.split(".")[-1] == "rbr_track_exporter"), None)
    return importlib.import_module(base + "." + nombre) if base else None


def _dist_acumulada(pts):
    acc = [0.0]
    for a, b in zip(pts, pts[1:]):
        acc.append(acc[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return acc


def _notas_del_copiloto(pts, acc, Id):
    """Detecta las curvas del trazado (en planta) y devuelve [(distancia, id de nota)].
    Clasifica por el radio mínimo de cada curva (hairpin, 90, K, medium, fast, easy) y avisa unos metros antes."""
    paso = 4.0
    L = acc[-1]
    n = int(L // paso) + 1
    xs, ys, k = [], [], 0
    for i in range(n):
        s = i * paso
        while k < len(acc) - 2 and acc[k + 1] < s:
            k += 1
        u = (s - acc[k]) / max(1e-6, acc[k + 1] - acc[k])
        xs.append(pts[k][0] + (pts[k + 1][0] - pts[k][0]) * u)
        ys.append(pts[k][1] + (pts[k + 1][1] - pts[k][1]) * u)
    if n < 8:
        return []
    th = [math.atan2(ys[i + 1] - ys[i], xs[i + 1] - xs[i]) for i in range(n - 1)]
    for i in range(1, len(th)):   # desenrollar el ángulo
        d = th[i] - th[i - 1]
        th[i] -= 2 * math.pi * round(d / (2 * math.pi))
    m = len(th)
    w = 3   # curvatura con ventana de +-3 pasos (24 m)
    kap = []
    for i in range(m):
        a, b = max(0, i - w), min(m - 1, i + w)
        kap.append((th[b] - th[a]) / max(paso, (b - a) * paso))   # rad/m, positivo = izquierda
    notas = []
    i = 0
    while i < m:
        if abs(kap[i]) < 1.0 / 160.0:
            i += 1
            continue
        sg = 1 if kap[i] > 0 else -1
        j = i
        while j < m and kap[j] * sg > 1.0 / 220.0:
            j += 1
        ang = abs(th[min(j, m - 1)] - th[i])
        rmin = 1.0 / max(abs(kap[q]) for q in range(i, max(i + 1, j)))
        if math.degrees(ang) >= 12.0:
            if rmin < 10:
                nm = "HAIRPIN"
            elif rmin < 16:
                nm = "%s90" % ("LEFT" if sg > 0 else "RIGHT")
            elif rmin < 26:
                nm = "K"
            elif rmin < 45:
                nm = "MEDIUM"
            elif rmin < 80:
                nm = "FAST"
            else:
                nm = "EASY"
            lado = "LEFT" if sg > 0 else "RIGHT"
            nid = {"HAIRPIN": "NOTE_HAIRPIN" + lado, "LEFT90": "NOTE_LEFT90", "RIGHT90": "NOTE_RIGHT90",
                   "K": "NOTE_K" + lado, "MEDIUM": "NOTE_MEDIUM" + lado, "FAST": "NOTE_FAST" + lado,
                   "EASY": "NOTE_EASY" + lado}[nm]
            notas.append((max(0.0, i * paso - 30.0), getattr(Id, nid).value))
        i = max(j, i + 1)
    # no pisar notas: separación mínima de 15 m
    out = []
    for loc, nid in notas:
        if out and loc - out[-1][0] < 15.0:
            loc = out[-1][0] + 15.0
        out.append((loc, nid))
    return out


def configurar_extras(d, J, sol=None):
    """Con el addon RBR: eventos (inicio, parciales, llegada, fin), notas del copiloto por curvatura, brake wall
    (polígono cerrado alrededor del área), zona de registro, juegos de tinte (mañana/mediodía/tarde/nublado),
    tipos de superficie seco/húmedo/mojado y un clima por cada juego de tinte."""
    scn = bpy.context.scene
    if not hasattr(scn, "rbr_scene_settings"):
        return False
    try:
        Id = _rbr_modulo("types").PacenoteId
        S = scn.rbr_scene_settings
        dl = bpy.context.scene.rbr_scene_settings.driveline or bpy.data.objects.get("Driveline")
        D = J["driveline"]
        pts = D["points"]
        acc = _dist_acumulada(pts)
        L = acc[-1]
        cs = dl.data.rbr_curve_settings
        ev = {e["name"]: acc[e["index"]] for e in D["events"]}
        cs.event_start = ev.get("inicio", 0.0)
        cs.event_split_1 = ev.get("parcial_1", L / 3)
        cs.event_split_2 = ev.get("parcial_2", 2 * L / 3)
        cs.event_finish = ev.get("llegada", L - 40)
        cs.event_end_of_stage = ev.get("fin_del_tramo", L - 5)
        # notas del copiloto solo dentro del tramo cronometrado
        while len(cs.pacenotes):
            cs.pacenotes.remove(0)
        n = 0
        for loc, nid in _notas_del_copiloto(pts, acc, Id):
            if cs.event_start < loc < cs.event_finish:
                pn = cs.pacenotes.add()
                pn.location = loc
                pn.pacenote_id = nid
                n += 1
        cs.update_sorted_pacenotes()
        # brake wall: polígono cerrado (Z=0) a 10 m del borde del terreno
        b = J["bounds"]
        m = 10.0
        cu = bpy.data.curves.new("BrakeWall", "CURVE")
        cu.dimensions = "3D"
        sp = cu.splines.new("POLY")
        sp.points.add(3)
        for pt, (x, y) in zip(sp.points, [(b["xMin"] + m, b["yMin"] + m), (b["xMax"] - m, b["yMin"] + m),
                                          (b["xMax"] - m, b["yMax"] - m), (b["xMin"] + m, b["yMax"] - m)]):
            pt.co = (x, y, 0.0, 1.0)
        sp.use_cyclic_u = True
        bw = bpy.data.objects.new("BrakeWall", cu)
        col = (dl.users_collection[0] if dl and dl.users_collection else scn.collection)
        col.objects.link(bw)
        S.brake_wall = bw
        # zona de registro: esfera alrededor de la largada
        C = J["carLocation"]
        rz = bpy.data.objects.new("RegistrationZone", None)
        rz.empty_display_type = "SPHERE"
        rz.location = tuple(C["pos"])
        rz.scale = (25.0, 25.0, 25.0)
        col.objects.link(rz)
        S.registration_zone = rz
        # superficies, tintes y clima
        S.surface_type_dry = S.surface_type_damp = S.surface_type_wet = True
        S.tint_set_morning = S.tint_set_noon = S.tint_set_evening = S.tint_set_overcast = True
        sol = sol or bpy.data.objects.get("Sol")
        climas = [("MORNING", "morning", "CLEAR"), ("NOON", "noon", "PART_CLOUD"),
                  ("EVENING", "evening", "PART_CLOUD"), ("OVERCAST", "overcast", "HEAVY_CLOUD")]
        for ts, nombre, cielo in climas:
            try:
                S.active_tint_set = ts
            except Exception:
                continue
            ws = S.get_active_weathers()
            if len(ws) == 0:
                bpy.ops.rbr.add_world_weather_sky()
                ws = S.get_active_weathers()
            w = bpy.data.worlds.new("RBR_" + nombre)
            ws[0].world = w
            st = w.rbr_world_settings
            st.sky = cielo
            if sol is not None:
                st.sun = sol
            # neblina suave (por defecto el addon la deja apagada)
            # color de neblina, inicio, fin, Rayleigh y saturación del cielo (con 0 el cielo es solo color de neblina)
            col_f, f0, f1, ray, sat_c = {"morning": ((0.64, 0.73, 0.84), 300, 2600, 0.08, 0.35), "noon": ((0.62, 0.73, 0.86), 400, 3200, 0.10, 0.40),
                                         "evening": ((0.80, 0.68, 0.58), 250, 2200, 0.08, 0.30), "overcast": ((0.66, 0.69, 0.73), 150, 1400, 0.05, 0.15)}[nombre]
            nb = ASPECTO["niebla"]
            st.use_fog = nb > 0.02
            st.fog_color = col_f
            st.fog_start = min(1000.0, f0 / max(nb, 0.1))
            st.fog_end = min(10000.0, f1 / max(nb, 0.1))
            # atmósfera dentro del rango de los tramos del juego (con los valores por defecto del addon la imagen sale lavada)
            st.inscattering = 0.14
            st.rayleigh_multiplier = ray
            st.skybox_saturation = sat_c
            st.auto_balance = False
            st.terrain_reflectance_multiplier = 0.02 * 0.92 * ASPECTO["brillo"]
        S.active_tint_set = "MORNING"
        print("Extras RBR: eventos, %d notas del copiloto, brake wall, zona de registro, 4 climas, seco/húmedo/mojado." % n)
        return True
    except Exception as e:
        import traceback
        traceback.print_exc()
        FALLAS.append("eventos, notas y clima: %r" % e)
        print("No se pudieron configurar los extras RBR:", repr(e))
        return False



def id_libre(J):
    """Track ID del tramo. Nunca 0: con 0 el juego no carga el tramo y se cierra al largar. Evita los que usa otro tramo."""
    import re
    import zlib
    usados = {}
    for clave in bpy.context.preferences.addons.keys():
        if clave.split(".")[-1] != "rbr_track_exporter":
            continue
        for x in bpy.context.preferences.addons[clave].preferences.export_directories:
            c = bpy.path.abspath(x.directory) if x.directory else ""
            for n in os.listdir(c) if c and os.path.isdir(c) else []:
                m = re.match(r"(?:track-)?(\d+)[-_]", n, re.I)
                if m:
                    usados.setdefault(int(m.group(1)), set()).add(n.lower())
    tid = int(J.get("trackId") or 0) or 5001 + zlib.crc32(J["name"].encode("utf-8")) % 900
    while usados.get(tid, set()) - {("%d-%s" % (tid, J["name"][:40])).lower()}:
        tid = tid + 1 if tid < 9999 else 5001
    return tid


def main():
    d = carpeta()
    J = cargar_json(d, "stage.json")
    ASPECTO.update(J.get("aspecto") or {})
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    col = bpy.data.collections.new("Tramo_" + J["name"])
    bpy.context.scene.collection.children.link(col)
    mat = material_suelo(d, J)
    bloques = construir_terreno(d, J, col, mat)
    camino = construir_camino(d, J, col, mat)
    construir_driveline(J, col)
    construir_marcadores(J, col)
    construir_casas(d, J, col)
    _arb = construir_arboles(d, J, col)
    try:
        material_arboles(_arb)
    except Exception as e:
        FALLAS.append('material de los árboles: %r' % e)
        print('Material de arboles no asignado:', repr(e))
    piedras = construir_piedras(d, J, col, mat)
    configurar_rbr(J, bloques, camino, mat.node_tree.nodes["Image Texture"].image if mat.node_tree.nodes.get("Image Texture") else None, piedras)
    fino = False
    try:
        fino = suelo_fino(d, J, bloques, camino)
    except Exception as e:
        import traceback
        traceback.print_exc()
        FALLAS.append("suelo fino: %r" % e)
    if not fino:
        configurar_superficies(d, J, camino)
    for paso, fn in (("texturas", lambda: aplicar_texturas(d, J, bloques, camino, piedras, fino)), ("objetos", lambda: construir_objetos(d, J, col))):
        try:
            fn()
        except Exception as e:
            import traceback
            traceback.print_exc()
            FALLAS.append("%s: %r" % (paso, e))
    sol = bpy.data.objects.new("Sol", bpy.data.lights.new("Sol", "SUN"))
    sol.rotation_euler = (math.radians(50), 0.0, math.radians(120))
    col.objects.link(sol)
    configurar_extras(d, J, sol)
    # Visor: planos de recorte amplios (si no, al alejarse el terreno de 2 km se corta) y encuadre de todo el tramo.
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            if area.type != "VIEW_3D":
                continue
            for sp in area.spaces:
                if sp.type == "VIEW_3D":
                    sp.clip_start = 1.0
                    sp.clip_end = 50000.0
            try:
                reg = [r for r in area.regions if r.type == "WINDOW"][0]
                with bpy.context.temp_override(window=win, area=area, region=reg):
                    bpy.ops.view3d.view_all(center=False)
            except Exception:
                pass
    print("== Tramo importado: %d bloques de terreno; largo %.0f m; driveline %d puntos ==" % (
        len(bloques), J["road"]["length"], len(J["driveline"]["points"])))
    for adv in J.get("warnings", []):
        print("AVISO:", adv)


main()
