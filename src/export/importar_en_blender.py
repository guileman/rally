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
import re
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


# malla -> vértices apoyados en el borde de una celda más gruesa: (vértice, extremo, extremo), posición
RECTAS = {}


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
        if N == -1:
            # cada celda con su propia división (2, 4 u 8): se numeran todas sobre la grilla de 8
            N, p, g = 8, 2, crudo.view("<f4")
            for _ in range(nf):
                c, n = int(crudo[p]), int(crudo[p + 1])
                fino[c] = g[p + 2:p + 2 + (n + 1) ** 2].reshape(n + 1, n + 1)
                p += 2 + (n + 1) ** 2
            crudo = None
    if T.get("fino") and np is not None and crudo is not None:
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
            rectas = []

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
                    n = len(A) - 1
                    e = N // n
                    K = [[vert((bi + i) * N + u * e, (bj + j) * N + v * e, A[v][u]) for u in range(n + 1)] for v in range(n + 1)]
                    # en el borde con una celda más gruesa hay vértices de más: van sobre la recta entre los de ella
                    for vj, vi, borde in ((bj + j, bi + i - 1, [K[v][0] for v in range(n + 1)]), (bj + j, bi + i + 1, [K[v][n] for v in range(n + 1)]),
                                          (bj + j - 1, bi + i, K[0]), (bj + j + 1, bi + i, K[n])):
                        if not (0 <= vj < nz - 1 and 0 <= vi < nx - 1):
                            continue
                        q = fino.get(vj * (nx - 1) + vi)
                        s = n // (len(q) - 1 if q is not None else 1)
                        for k in range(n + 1):
                            if s > 1 and k % s:
                                rectas.append((borde[k], borde[k - k % s], borde[k - k % s + s], k % s / s))
                    for v in range(n):
                        for u in range(n):
                            faces.append((K[v][u], K[v + 1][u], K[v + 1][u + 1], K[v][u + 1]))
            me = bpy.data.meshes.new("GeomBlock_%d_%d" % (bj // bc, bi // bc))
            me.from_pydata(verts, [], faces)
            if rectas:
                q = np.array(rectas, np.float64)
                RECTAS[me.name] = (q[:, :3].astype(np.int64), q[:, 3].astype(np.float32))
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
        if n:
            lx, ly = [p[0] for p in fp], [p[1] for p in fp]
            i = max(range(n), key=lambda q: math.hypot(lx[q] - lx[q - 1], ly[q] - ly[q - 1]))
            g = math.atan2(ly[i] - ly[i - 1], lx[i] - lx[i - 1])
            a = [x * math.cos(g) + y * math.sin(g) for x, y in fp]
            b_ = [-x * math.sin(g) + y * math.cos(g) for x, y in fp]
            ma, mb = (min(a) + max(a)) / 2, (min(b_) + max(b_)) / 2
            SOMBRAS.append(("caja", ma * math.cos(g) - mb * math.sin(g), ma * math.sin(g) + mb * math.cos(g), max(a) - min(a), max(b_) - min(b_), z1 - z0, g))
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
                q = alturas.get(kind, 8.0) * s
                SOMBRAS.append(("copa", x, y, 0.45 * q, 0.5 * q, 0.45 * q, 0.85, 0) if arbusto else ("copa", x, y, 0.62 * q, 0.22 * q, 0.36 * q, 0.85, max(0.12, 0.018 * q)))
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
                if s > 0.25:
                    SOMBRAS.append(("copa", x, y, s * 0.35, s * 0.95, s * apl * 0.8, 1.0, 0))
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


def _arbol_tira(d, tira, i):
    """Textura RBR de un tramo de pista (una sola vez, aunque se use de base y pintada)."""
    n = "pista_%s_%d" % (_limpio(tira["nombre"]), i + 1)
    if n not in _TIRAS:
        _TIRAS[n] = _arbol_textura(n, _imagen(d, tira["tiras"][i], n), camino=True)
        _piso_pista(_TIRAS[n], tira, i)
    return _TIRAS[n]


_TIRAS = {}


def _piso_pista(tree, tira, i):
    """Piso físico de un tramo de pista: una grilla de 16x16 (medio metro por celda) con el pavimento o el ripio que se ve ahí."""
    MID = _rbr_modulo("types").MaterialId
    ids = [[getattr(MID, "%s_%s" % (p or tira["piso"], h)).value for h in ("DRY", "DAMP", "WET")] for p in (tira["piso"], tira.get("otro"))]
    g = tira["mapas"][i]
    _rbr_modulo("ffi").set_material_maps(tree, {p: [[ids[int(g[f * 16 + c])][p // 3] for c in range(16)] for f in range(16)] for p in range(9)})


def _material(nombre, tree=None, color=None, tipo="GEOM_BLOCK", colision=False, uv="UVMap", capa="ANY"):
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


ASPECTO = {"brillo": 1.0, "saturacion": 1.0, "detalle": 1.0}
# lo que se elige en la pestaña Cielo del editor
CIELO = {"nub": "auto", "nie": "suave", "ini": 300, "fin": 2600, "tono": "auto", "vis": 3000}
NUBES = {"auto": ("CLEAR02", "CLOUDED02", "PARTLY_CLOUDED02", "OVERCAST02"), "despejado": ("CLEAR02",) * 4, "pocas": ("PARTLY_CLOUDED02",) * 4,
         "nubes": ("CLOUDED02",) * 4, "cubierto": ("OVERCAST02",) * 4, "tormenta": ("PRECIPITATION_PC",) * 4}


def _revelar(c):
    """Color propio de una textura -> color en pantalla. Imita la luz del simulador (cielo y sol), que apaga un poco el color:
    RBR no ilumina el suelo, así que ese efecto tiene que ir en el tinte."""
    c = np.asarray(c, np.float32)
    l = c @ np.array([0.3, 0.59, 0.11], np.float32)
    c = l[..., None] + (c - l[..., None]) * (0.84 * ASPECTO["saturacion"])
    return np.clip(c * np.array([0.90, 0.90, 0.93], np.float32), 0, 1)


def _tope(c):
    """El color por vértice no puede pasar de 1: si un canal se pasa, baja todo el color y así no cambia el tono (antes los suelos claros salían grises)."""
    return c / np.maximum(1.0, c.max(-1, keepdims=True))


def _propio(own, foto):
    """Color propio de la textura con un 30 % del matiz de la foto satelital (misma cuenta que el simulador). Todo lineal."""
    lu = np.array([0.2126, 0.7152, 0.0722], np.float32)
    lm, ld = np.maximum(foto @ lu, 1e-3)[:, None], np.maximum(own @ lu, 1e-3)
    ld = ld[:, None] if own.ndim > 1 else ld
    return own * (0.7 + 0.3 * (foto / lm) / np.maximum(own / ld, 0.05)), lm / ld


def _eje(me, caras, v):
    """Anota con qué eje se proyecta la textura en esas caras (0 = desde arriba)."""
    a = me.attributes.get("eje") or me.attributes.new("eje", "INT", "FACE")
    x = np.empty(len(me.polygons), np.int32)
    a.data.foreach_get("value", x)
    x[caras] = v
    a.data.foreach_set("value", x)


def _tinte(me, c):
    a = me.color_attributes.get("suelo") or me.color_attributes.new(name="suelo", type="FLOAT_COLOR", domain="CORNER")
    a.data.foreach_set("color", np.clip(c, 0, 1).astype(np.float32).ravel())


def _escalon(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- ruidos y funciones procedurales
# RBR no ejecuta shaders propios: todo esto se calcula al exportar y queda grabado en la malla, en los colores por
# vértice, en las texturas y en la textura de luz.
SOMBRAS = []      # lo que proyecta sombra: ("copa", x, y, altura del centro, radio, medio alto, densidad, radio del tronco) o ("caja", x, y, dx, dy, alto, giro) o ("mata", x, y, radio)


def _azar(i, j, s):
    q = (i * 374761393 + j * 668265263 + s * 982451653) & 0xFFFFFFFF
    q = ((q ^ (q >> 13)) * 1274126177) & 0xFFFFFFFF
    return (q ^ (q >> 16)) & 0xFFFF


def _perlin(X, Y, paso, s):
    """Ruido de gradiente (Perlin), aprox. -1..1."""
    fx, fy = np.asarray(X, np.float32) / paso, np.asarray(Y, np.float32) / paso
    i, j = np.floor(fx).astype(np.int64), np.floor(fy).astype(np.int64)
    u, v = (fx - i).astype(np.float32), (fy - j).astype(np.float32)
    a, b = u * u * u * (u * (u * 6 - 15) + 10), v * v * v * (v * (v * 6 - 15) + 10)

    def g(p, q, du, dv):
        t = (_azar(i + p, j + q, s) * (2 * math.pi / 65536)).astype(np.float32)
        return np.cos(t) * du + np.sin(t) * dv
    return 1.5 * ((g(0, 0, u, v) * (1 - a) + g(1, 0, u - 1, v) * a) * (1 - b) + (g(0, 1, u, v - 1) * (1 - a) + g(1, 1, u - 1, v - 1) * a) * b)


def _fbm(X, Y, paso, s, octavas=4, crestas=False):
    """Suma fractal de ruido Perlin. crestas=True: multifractal con crestas (ridged), 0..1; si no, aprox. -1..1."""
    r, amp, tot = 0.0, 1.0, 0.0
    for o in range(octavas):
        n = _perlin(X + 17.3 * o, Y - 9.1 * o, paso / 2.03 ** o, s + o)
        r = r + amp * ((1 - np.minimum(np.abs(n) * 1.6, 1)) ** 2 if crestas else n)
        tot += amp
        amp *= 0.5
    return r / tot * (1.0 if crestas else 1.35)


def _deformado(X, Y, paso, s, fuerza=0.6, octavas=4):
    """FBM con las coordenadas deformadas por otro ruido (domain warping): manchas de borde irregular, como las de verdad."""
    a, b = _fbm(X, Y, paso * 1.3, s + 50, 2), _fbm(X + 31.7, Y + 12.9, paso * 1.3, s + 60, 2)
    return _fbm(X + a * paso * fuerza, Y + b * paso * fuerza, paso, s, octavas)


def _celdas(X, Y, paso, s):
    """Ruido celular (Worley / Voronoi): distancia a la semilla más cercana y a la segunda, en unidades de celda."""
    fx, fy = np.asarray(X, np.float32) / paso, np.asarray(Y, np.float32) / paso
    i, j = np.floor(fx).astype(np.int64), np.floor(fy).astype(np.int64)
    d1 = np.full(fx.shape, 9.0, np.float32)
    d2 = d1.copy()
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            px = i + a + 0.12 + 0.76 * _azar(i + a, j + b, s) / 65536.0
            py = j + b + 0.12 + 0.76 * _azar(i + a, j + b, s + 7) / 65536.0
            d = np.sqrt((fx - px) ** 2 + (fy - py) ** 2).astype(np.float32)
            d2 = np.minimum(d2, np.maximum(d, d1))
            d1 = np.minimum(d1, d)
    return d1, d2


def _manchas(X, Y, semilla):
    """Manchas grandes e irregulares, 0..1."""
    return np.clip(0.5 + 0.28 * _deformado(X, Y, 21.0, semilla), 0, 1)


def _caja_blur(A, r):
    """Promedio en un cuadrado de lado 2r+1 (dos pasadas: casi gaussiano)."""
    r = int(max(1, r))
    for _ in range(2):
        for eje in (0, 1):
            n = A.shape[eje]
            B = np.pad(A, [(r + 1, r) if e == eje else (0, 0) for e in (0, 1)], mode="edge")
            c = np.cumsum(B, axis=eje, dtype=np.float64)
            A = ((np.take(c, np.arange(2 * r + 1, n + 2 * r + 1), axis=eje) - np.take(c, np.arange(0, n), axis=eje)) / (2 * r + 1)).astype(np.float32)
    return A


def _sin_repetir(d, G, clave, semilla):
    """Mosaico estocástico: arma una textura del doble de lado con pedazos de la original corridos al azar por celdas de
    Voronoi (sin rotar: llevan la luz pintada). La mezcla conserva el contraste y sigue el relieve. Suma micro detalle."""
    if G.get("doble") or not G.get("file"):
        return
    A = _pixeles(os.path.join(d, G["file"]))
    S = A.shape[0]
    if A.shape[1] != S or S > 1024 or S < 128:
        return
    M = None
    if G.get("masc"):
        M = _pixeles(os.path.join(d, G["masc"]))[:, :, 0]
        if M.shape != (S, S):
            M = None
    N, r = 2 * S, np.random.default_rng(100 + semilla)
    alt = M if M is not None else A.mean(-1)
    ej = (np.arange(N, dtype=np.float32) + 0.5) / N
    PX, PY = np.meshgrid(ej, ej)
    K = 4
    d1 = np.full((N, N), 9.0, np.float32)
    d2, i1, i2 = d1.copy(), np.zeros((N, N), np.int16), np.zeros((N, N), np.int16)
    for q in range(K * K):
        sx, sy = (q % K + 0.5 + r.uniform(-.32, .32)) / K, (q // K + 0.5 + r.uniform(-.32, .32)) / K
        ax, ay = np.abs(PX - sx), np.abs(PY - sy)
        ax, ay = np.minimum(ax, 1 - ax), np.minimum(ay, 1 - ay)
        D = np.sqrt(ax * ax + ay * ay) * K
        c1 = D < d1
        c2 = ~c1 & (D < d2)
        d2 = np.where(c1, d1, np.where(c2, D, d2))
        i2 = np.where(c1, i1, np.where(c2, q, i2)).astype(np.int16)
        d1 = np.where(c1, D, d1)
        i1 = np.where(c1, q, i1).astype(np.int16)
    ox, oy = r.integers(0, S, K * K), r.integers(0, S, K * K)
    iy, ix = np.mgrid[0:N, 0:N]
    a1 = ((iy + oy[i1]) % S, (ix + ox[i1]) % S)
    a2 = ((iy + oy[i2]) % S, (ix + ox[i2]) % S)
    # peso de la primera: 0.5 en la frontera entre celdas y 1 hacia adentro; gana la parte más alta del relieve
    w = np.clip(0.5 + (d2 - d1) * 2.2 + (alt[a1] - alt[a2]) * 0.55 * np.clip(1 - (d2 - d1) * 2.5, 0, 1), 0, 1)
    w = (w * w * (3 - 2 * w))[..., None]
    m = A.mean((0, 1))
    n = np.sqrt(w * w + (1 - w) * (1 - w))
    R = m + (w * (A[a1] - m) + (1 - w) * (A[a2] - m)) / n
    # micro detalle: realce fino y grano de alta frecuencia
    L = R.mean(-1)
    R = R * np.clip(1 + 0.35 * (L - _caja_blur(L, 1)) / np.maximum(L, 0.1) + r.normal(0, 0.02, L.shape), 0.7, 1.3)[..., None].astype(np.float32)

    def guarda(nom, X):
        im = bpy.data.images.new(nom, N, N)
        p = np.ones((N, N, 4), np.float32)
        p[:, :, :3] = np.clip(X[::-1], 0, 1) if X.ndim == 3 else np.clip(X[::-1], 0, 1)[..., None]
        im.pixels.foreach_set(p.ravel())
        im.filepath_raw = os.path.join(d, "texturas", nom + ".png")
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)
        return "texturas/" + nom + ".png"
    G["file"] = guarda(_limpio(clave) + "_x2", R)
    if M is not None:
        w = w[..., 0]
        G["masc"] = guarda(_limpio(clave) + "_x2_masc", M[a1] * w + M[a2] * (1 - w))
    G["metros"] = G["metros"] * 2
    G["doble"] = True


def _eje_camino(d, J):
    if not J.get("roadMesh"):
        return None
    R = cargar_json(d, J["roadMesh"]["file"])
    u, v = np.abs(np.array(R["uv"], np.float32).reshape(-1, 2)[:, 0]), np.array(R["v"], np.float32).reshape(-1, 3)[:, :2]
    v = v[u <= max(0.35, float(u.min()) + 0.01)]
    for q in cargar_json(d, J["ramales"]) if J.get("ramales") else []:
        w = np.abs(np.array(q["uv"], np.float32).reshape(-1, 2)[:, 0] - 0.5)
        v = np.concatenate([v, np.array(q["v"], np.float32).reshape(-1, 3)[w <= float(w.min()) + 0.01][:, :2]])
    return v


RAMALES = []


def construir_ramales(d, J, col):
    """Asfaltos que siguen de largo o cruzan la pista: cada uno es una cinta con las texturas de pista, apoyada en el suelo."""
    if not J.get("ramales"):
        return
    for n, q in enumerate(cargar_json(d, J["ramales"])):
        v, f = np.array(q["v"], np.float32).reshape(-1, 3), np.array(q["f"], np.int32).reshape(-1, 4)
        # cara hacia arriba
        a = v[f]
        if (np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])[:, 2]).sum() < 0:
            f = f[:, ::-1]
        me = bpy.data.meshes.new("camino_ramal_%d" % (n + 1))
        me.from_pydata(v.tolist(), [], f.tolist())
        me.update()
        co, vi = _coords(me)
        _capa(me, "UVpista", np.array(q["uv"], np.float32).reshape(-1, 2)[vi])
        m0 = np.array(q["tira"]["color"], np.float32)
        c = np.zeros((len(vi), 4), np.float32)
        c[:, :3] = (np.clip(_revelar(m0) / np.maximum(m0, 0.02), 0, 1) * (0.92 + 0.16 * _manchas(co[:, 0], co[:, 1], 9))[:, None])[vi]
        _tinte(me, _tope4(c))
        t = np.array(q["t"], np.int32)
        for i in np.unique(t):
            me.materials.append(_material_suelo("rbr_ramal_%d_%d" % (n + 1, i + 1), _arbol_tira(d, q["tira"], int(i)), "UVpista"))
            t[np.array(q["t"]) == i] = len(me.materials) - 1
        me.polygons.foreach_set("material_index", t)
        ob = crear_objeto(me.name, me, col, None)
        ob["rbr_tipo"] = "camino"
        RAMALES.append(ob)
    print("Asfaltos que cruzan o siguen de largo: %d" % len(RAMALES))


def _tope4(c):
    c[:, :3] = np.clip(c[:, :3], 0, 1)
    return c


def _lejos(eje, X, Y, tope):
    """Distancia al eje del camino, recortada en "tope"."""
    D = np.full(len(X), tope, np.float32)
    if eje is None or not len(eje):
        return D
    for a in range(0, len(eje), 24):
        E = eje[a:a + 24]
        lo, hi = E.min(0) - tope, E.max(0) + tope
        f = np.flatnonzero((X > lo[0]) & (X < hi[0]) & (Y > lo[1]) & (Y < hi[1]))
        if len(f):
            D[f] = np.minimum(D[f], np.sqrt((X[f, None] - E[:, 0]) ** 2 + (Y[f, None] - E[:, 1]) ** 2).min(1))
    return D


def relieve_fino(d, J, bloques):
    """Desplazamiento procedural: rugosidad real de pocos cm fuera de la pista, solo donde la malla es fina."""
    k = ASPECTO["detalle"]
    if np is None or k <= 0 or not J.get("sueloFino") or not J["terrain"].get("fino"):
        return
    eje = _eje_camino(d, J)
    if eje is None:
        return
    hw, sh = J["road"]["halfWidth"], J["road"].get("shoulder") or 3.0
    D, gr = [], []
    for ob in bloques:
        co, vi = _coords(ob.data)
        q = co[vi].reshape(-1, 4, 3)
        g = np.abs(q[:, 2] - q[:, 0])[:, :2].max(1) > 1.3
        m = np.zeros(len(co), bool)
        m[vi.reshape(-1, 4)[g].ravel()] = True
        dist = _lejos(eje, co[:, 0], co[:, 1], 40.0)
        D.append((ob.data, co, dist, m))
        gr.append(np.stack([co[m][:, 0], co[m][:, 1], dist[m]], 1))
    gr = np.concatenate(gr)
    # la malla gruesa no se mueve: el efecto se apaga antes de llegar a ella
    fin = float(np.percentile(gr[gr[:, 2] < 39.9, 2], 0.5)) if (gr[:, 2] < 39.9).any() else 40.0
    ini = hw + sh + 0.6
    if fin - ini < 1.5:
        return
    n = 0
    for me, co, dist, m in D:
        f = np.flatnonzero((dist > ini) & (dist < fin - 0.2) & ~m)
        if not len(f):
            continue
        X, Y = co[f, 0], co[f, 1]
        nor = np.empty(len(co) * 3, np.float32)
        me.vertex_normals.foreach_get("vector", nor)
        emp = _escalon(0.93, 0.72, nor.reshape(-1, 3)[f, 2])
        a = _escalon(ini, ini + 1.5, dist[f]) * _escalon(fin - 0.2, fin - 1.7, dist[f]) * k
        d1, _ = _celdas(X, Y, 2.4, 3)
        z = 0.045 * _deformado(X, Y, 3.2, 21, 0.5, 3) + 0.05 * np.clip(0.42 - d1, 0, 1) * 2 + emp * 0.16 * (_fbm(X, Y, 3.5, 33, 3, True) - 0.45)
        co[f, 2] += (a * z).astype(np.float32)
        if me.name in RECTAS:
            q, t = RECTAS[me.name]
            co[q[:, 0], 2] = co[q[:, 1], 2] * (1 - t) + co[q[:, 2], 2] * t
        me.vertices.foreach_set("co", co.ravel())
        me.update()
        n += len(f)
    print("Relieve procedural: %d puntos" % n)


def _alturas_raster(obs, x0, y0, px, W, Hh):
    """Altura del suelo en cada píxel, a partir de los cuadriláteros de la malla (los últimos objetos pisan a los primeros)."""
    A = np.full(W * Hh, np.nan, np.float32)
    for ob in obs:
        co, vi = _coords(ob.data)
        if len(vi) != 4 * len(ob.data.polygons):
            continue
        q = co[vi].reshape(-1, 4, 3)
        t = np.abs(q - q[:, :1]).max(1)[:, :2].max(1)
        K = np.clip(np.ceil(t / px * 1.5), 1, 256).astype(int)
        for k in np.unique(K):
            s = (np.arange(k, dtype=np.float32) + 0.5) / k
            u, v = [g.ravel()[None, :, None] for g in np.meshgrid(s, s)]
            Q = q[K == k]
            paso = max(1, 1500000 // (k * k))
            for a in range(0, len(Q), paso):
                p = Q[a:a + paso, :, None, :]
                r = ((p[:, 0] * (1 - u) + p[:, 3] * u) * (1 - v) + (p[:, 1] * (1 - u) + p[:, 2] * u) * v).reshape(-1, 3)
                i, j = ((r[:, 0] - x0) / px).astype(np.int64), ((r[:, 1] - y0) / px).astype(np.int64)
                f = (i >= 0) & (i < W) & (j >= 0) & (j < Hh)
                A[j[f] * W + i[f]] = r[f, 2]
    A = A.reshape(Hh, W)
    for _ in range(6):
        h = np.isnan(A)
        if not h.any():
            break
        for eje, s in ((0, 1), (0, -1), (1, 1), (1, -1)):
            A = np.where(np.isnan(A), np.roll(A, s, eje), A)
    return np.where(np.isnan(A), np.nanmin(A), A)


def _sombra_objetos(V, x0, y0, px, sol):
    """Sombras de árboles, matas, piedras y casas. Formas definidas por funciones de distancia (SDF) con borde suave."""
    Hh, W = V.shape
    hx, hy = -sol[0] / sol[2], -sol[1] / sol[2]      # cuánto se corre la sombra por metro de altura
    lh = math.hypot(hx, hy)
    ux, uy = hx / lh, hy / lh

    def ventana(xa, xb, ya, yb):
        i0, i1 = max(0, int((xa - x0) / px)), min(W, int((xb - x0) / px) + 2)
        j0, j1 = max(0, int((ya - y0) / px)), min(Hh, int((yb - y0) / px) + 2)
        if i1 <= i0 or j1 <= j0:
            return None
        X, Y = np.meshgrid(x0 + (np.arange(i0, i1) + 0.5) * px, y0 + (np.arange(j0, j1) + 0.5) * px)
        return slice(j0, j1), slice(i0, i1), X.astype(np.float32), Y.astype(np.float32)
    for s in SOMBRAS:
        if s[0] == "copa":
            _, x, y, h, r, rz, den, tr = s
            cx, cy = x + hx * h, y + hy * h
            a = math.hypot(r, rz * lh)
            R = max(a, r) * 1.25 + px
            w = ventana(min(x - 1, cx - R), max(x + 1, cx + R), min(y - 1, cy - R), max(y + 1, cy + R))
            if w is None:
                continue
            j, i, X, Y = w
            p, q = (X - cx) * ux + (Y - cy) * uy, -(X - cx) * uy + (Y - cy) * ux
            e = np.sqrt((p / a) ** 2 + (q / r) ** 2)
            if r > 0.8 and den < 1:   # follaje: borde irregular y manchas de sol
                e = e + 0.16 * _perlin(X, Y, max(0.9, r * 0.35), 71) + 0.10 * _perlin(X, Y, 0.55, 72)
                luz = 0.30 * _escalon(0.15, 0.6, _perlin(X, Y, 0.8, 73))
            else:
                luz = 0.0
            m = den * (1 - _escalon(0.78, 1.08, e)) * (1 - luz)
            if tr > 0:                # tronco: cápsula desde el pie hasta la copa
                g = np.clip(((X - x) * ux + (Y - y) * uy) / (h * lh), 0, 1)
                dd = np.hypot(X - x - ux * g * h * lh, Y - y - uy * g * h * lh)
                m = np.maximum(m, (1 - _escalon(tr, tr + max(0.25, px), dd)) * min(1, 2.2 * tr / px))
                m = np.maximum(m, 0.5 * (1 - _escalon(tr, tr + 0.8, np.hypot(X - x, Y - y))))
        elif s[0] == "mata":
            _, x, y, r = s
            w = ventana(x - r * 1.5, x + r * 1.5, y - r * 1.5, y + r * 1.5)
            if w is None:
                continue
            j, i, X, Y = w
            m = 0.45 * (1 - _escalon(0.45, 1.25, np.hypot(X - x - hx * 0.2, Y - y - hy * 0.2) / r))
        else:
            _, x, y, dx, dy, alto, giro, z0, den = s if len(s) == 9 else (*s, 0.0, 0.95)
            R = math.hypot(dx, dy) / 2 + 2
            w = ventana(min(x, x + hx * alto) - R, max(x, x + hx * alto) + R, min(y, y + hy * alto) - R, max(y, y + hy * alto) + R)
            if w is None:
                continue
            j, i, X, Y = w
            c, z = math.cos(giro), math.sin(giro)
            sd = np.full(X.shape, 99.0, np.float32)
            n = max(2, int(alto * lh / max(0.8, min(dx, dy) * 0.4)) + 1)
            z1, n = alto - z0, max(2, int((alto - z0) * lh / max(0.12, min(dx, dy) * 0.6)) + 1) if len(s) == 9 else n
            n = min(n, 60)
            for t in range(n + 1):      # unión de la planta barrida a lo largo de la sombra
                ax, ay = X - x - hx * (z0 + z1 * t / n), Y - y - hy * (z0 + z1 * t / n)
                lx, ly = np.abs(ax * c + ay * z) - dx / 2, np.abs(-ax * z + ay * c) - dy / 2
                sd = np.minimum(sd, np.hypot(np.maximum(lx, 0), np.maximum(ly, 0)) + np.minimum(np.maximum(lx, ly), 0))
            m = den * (1 - _escalon(-0.1, 0.35 + px, sd)) if len(s) == 7 else den * (1 - _escalon(-0.05, 0.12 + px * 0.6, sd))
            if len(s) == 7:
                m = np.maximum(m, 0.35 * (1 - _escalon(0.0, 1.6, sd)))
        V[j, i] *= 1 - m


def _luz_global(d, J, x0, y0, px, W, Hh):
    """Luz indirecta calculada en el editor (cielo que se ve + rebotes, con su color). Devuelve (intensidad, color) por píxel, con 1 =
    campo abierto, o None. Las cuatro celdas vecinas se promedian según la distancia."""
    G = J.get("luzGlobal")
    if not G or not os.path.isfile(os.path.join(d, G["file"])):
        return None
    A = np.fromfile(os.path.join(d, G["file"]), np.uint8)
    if A.size != G["nx"] * G["ny"] * 3:
        return None
    A = A.reshape(G["ny"], G["nx"], 3).astype(np.float32) / G["plano"]
    fx = np.clip((x0 + (np.arange(W) + 0.5) * px - G["xMin"]) / G["celda"] - 0.5, 0, G["nx"] - 1.001)
    fy = np.clip((G["yMax"] - (y0 + (np.arange(Hh) + 0.5) * px)) / G["celda"] - 0.5, 0, G["ny"] - 1.001)
    i, j = fx.astype(int), fy.astype(int)
    u, v = (fx - i).astype(np.float32)[None, :, None], (fy - j).astype(np.float32)[:, None, None]
    C = np.empty((Hh, W, 3), np.float32)
    for a in range(0, Hh, 512):
        q, k = j[a:a + 512], v[a:a + 512]
        C[a:a + 512] = (A[q][:, i] * (1 - u) + A[q][:, i + 1] * u) * (1 - k) + (A[q + 1][:, i] * (1 - u) + A[q + 1][:, i + 1] * u) * k
    L = C @ np.array([0.3, 0.6, 0.1], np.float32)
    C /= np.maximum(L, 0.05)[..., None]
    return L, C


def hornear_luz(d, J, bloques, camino, sol_ob):
    """Textura de luz de todo el suelo (canal "Shadow Texture" de RBR): sol, sombras, oclusión y curvatura. Además ajusta el
    tinte por vértice: humedad en los bajos, polvo en las lomas, verdín en las caras a la sombra y desgaste en las aristas."""
    k = ASPECTO["detalle"]
    if np is None or k <= 0 or _rbr_modulo("ffi") is None:
        return
    B = J["bounds"]
    x0, y0, LX, LY = B["xMin"], B["yMin"], B["xMax"] - B["xMin"], B["yMax"] - B["yMin"]
    lado = max(LX, LY)
    W = Hh = 4096 if lado > 420 else 2048
    px = lado / W
    obs = list(bloques) + ([camino] if camino is not None else []) + RAMALES
    H = _alturas_raster(obs, x0, y0, px, W, Hh)
    v = sol_ob.matrix_world.to_quaternion() if sol_ob.matrix_world.to_euler()[0] else sol_ob.rotation_euler.to_quaternion()
    from mathutils import Vector
    s = v @ Vector((0, 0, 1))
    sol = (s.x, s.y, max(0.25, s.z))
    q = 1 / math.sqrt(sum(a * a for a in sol))
    sol = tuple(a * q for a in sol)
    # normal del relieve (derivadas de la altura)
    Hs = _caja_blur(H, max(1, round(0.35 / px)))
    gy, gx = np.gradient(Hs, px)
    nz = 1 / np.sqrt(1 + (gx * gx + gy * gy))
    lam = np.clip((-gx * sol[0] - gy * sol[1] + sol[2]) * nz, 0, None) / sol[2]
    # sombra propia del terreno: se recorre la altura hacia el sol
    vis = np.ones_like(H)
    lh = math.hypot(sol[0], sol[1])
    dx, dy, tan = sol[0] / lh, sol[1] / lh, sol[2] / lh
    tope = min(90.0, (float(H.max()) - float(H.min())) / tan)
    t = max(2.0, 3 * px)
    while t < tope:
        i, j = int(round(dx * t / px)), int(round(dy * t / px))
        R = np.full_like(H, -1e9)
        R[max(0, -j):Hh - max(0, j), max(0, -i):W - max(0, i)] = Hs[max(0, j):Hh + min(0, j), max(0, i):W + min(0, i)]
        vis = np.minimum(vis, 1 - np.clip((R - Hs - tan * t - 0.05) / (0.25 + 0.05 * t), 0, 1))
        t *= 1.28
    vis = _caja_blur(vis, 1)
    _sombra_objetos(vis, x0, y0, px, sol)
    # oclusión y curvatura a dos escalas: hundido = positivo, arista o loma = negativo
    c1 = _caja_blur(Hs, max(1, round(0.9 / px))) - Hs
    c2 = _caja_blur(Hs, max(2, round(4.5 / px))) - Hs
    ao = 1 - np.clip(c1 * 1.6, 0, 0.35) - np.clip(c2 * 0.45, 0, 0.35)
    filo = np.clip(-c1 * 1.4, 0, 0.14)
    GI = _luz_global(d, J, x0, y0, px, W, Hh)
    if GI is not None:
        # el trazador del editor reemplaza a la oclusión estimada a gran escala; la fina (menos de 1 m) sigue siendo la de acá
        ao = np.clip(GI[0], 0.3, 1.35) * (1 - np.clip(c1 * 1.6, 0, 0.35))
        GI = GI[1]
    luz = 0.44 * ao + 0.56 * np.minimum(lam, 1.5) * vis + filo
    if GI is not None:
        # el color del rebote se nota donde no da el sol
        t = np.clip(0.44 * ao / np.maximum(luz, 0.05), 0, 1) * 0.8
        GI = 1 + (np.clip(GI, 0.6, 1.6) - 1) * t[..., None]
    # paredones a la sombra: reciben la luz del cielo y del suelo, no quedan negros
    pared = _escalon(0.7, 0.5, nz)
    luz = luz * (1 - pared) + np.maximum(luz, 0.4 + 0.3 * luz) * pared
    # detalle: manchas fractales deformadas, grietas celulares y surcos de erosión en lo empinado
    det = np.zeros_like(H)
    franja = 256
    ex = x0 + (np.arange(W, dtype=np.float32) + 0.5) * px
    for a in range(0, Hh, franja):
        X, Y = np.meshgrid(ex, y0 + (np.arange(a, min(Hh, a + franja), dtype=np.float32) + 0.5) * px)
        D = 0.055 * _deformado(X, Y, 6.5, 81, 0.7, 4)
        d1, d2 = _celdas(X + 0.6 * _perlin(X, Y, 2.0, 84), Y + 0.6 * _perlin(X, Y, 2.0, 85), 3.4, 83)
        D -= 0.05 * (1 - _escalon(0.0, 0.10, d2 - d1)) * _escalon(-0.1, 0.4, _perlin(X, Y, 26.0, 86))
        D -= 0.13 * _escalon(0.93, 0.78, nz[a:a + franja]) * (_fbm(X, Y, 5.0, 87, 3, True) - 0.35)
        det[a:a + franja] = D
    luz = luz * (1 + det)
    NIV = 0.86                       # suelo plano al sol; lo que mira al sol llega a 1
    luz = 1 + (luz - 1) * min(1.4, k)
    r = np.random.default_rng(3)
    F = np.clip(luz * NIV + r.normal(0, 0.006, luz.shape), 0.22, 1).astype(np.float32)
    img = bpy.data.images.new("luz_suelo", W, Hh)
    p = np.ones((Hh, W, 4), np.float32)
    p[:, :, :3] = F[..., None] if GI is None else np.clip(F[..., None] * GI, 0, 1)
    img.pixels.foreach_set(p.ravel())
    del p
    img.filepath_raw = os.path.join(d, "texturas", "luz_suelo.png")
    os.makedirs(os.path.dirname(img.filepath_raw), exist_ok=True)
    img.file_format = "PNG"
    img.save()
    hechos = set()
    for ob in obs:
        me = ob.data
        co, vi = _coords(me)
        _capa(me, "UVluz", np.stack([(co[vi, 0] - x0) / lado, (co[vi, 1] - y0) / lado], 1))
        i, j = np.clip((co[:, 0] - x0) / px, 0, W - 1).astype(int), np.clip((co[:, 1] - y0) / px, 0, Hh - 1).astype(int)
        at = me.color_attributes.get("suelo")
        if at is not None:
            c = np.empty(len(vi) * 4, np.float32)
            at.data.foreach_get("color", c)
            c = c.reshape(-1, 4)
            X, Y = co[:, 0], co[:, 1]
            hum = (1 - 0.8 * pared[j, i]) * (0.6 if ob is camino else 1.0) * np.clip(c1[j, i] * 2.2 + c2[j, i] * 0.7, 0, 1) * (0.55 + 0.45 * _escalon(-0.3, 0.4, _deformado(X, Y, 9.0, 91)))
            pol = np.clip(-c2[j, i] * 0.9 - c1[j, i], 0, 1)
            ver = np.clip(-(gx[j, i] * -sol[0] + gy[j, i] * -sol[1]), 0, 0.5) * (0.0 if ob is camino else 0.8) * _escalon(0.0, 0.5, _deformado(X, Y, 7.0, 95)) * (nz[j, i] > 0.75)
            f = (1 - 0.34 * min(1.3, k) * hum[:, None] * np.array([0.92, 1.0, 1.06])) * (1 + 0.14 * k * pol[:, None] * np.array([1.0, 0.96, 0.86])) * (1 + k * ver[:, None] * np.array([-0.30, 0.02, -0.34]))
            c[:, :3] = c[:, :3] * f[vi] / NIV
            _tinte(me, c)
        me.update()
        for m in me.materials:
            if m is None or m.name in hechos or not m.use_nodes:
                continue
            hechos.add(m.name)
            nt = m.node_tree
            sh = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeRBR"), None)
            if sh is None or "Shadow Texture" not in sh.inputs:
                continue
            ti = nt.nodes.new("ShaderNodeTexImage")
            ti.image = img
            ti.location = (-450, 350)
            u = nt.nodes.new("ShaderNodeUVMap")
            u.uv_map = "UVluz"
            u.location = (-700, 350)
            nt.links.new(u.outputs["UV"], ti.inputs["Vector"])
            nt.links.new(ti.outputs["Color"], sh.inputs["Shadow Texture"])
    print("Luz global del editor: %s" % ("si, %d muestras" % J["luzGlobal"]["muestras"] if GI is not None else "no"))
    print("Luz horneada: %d x %d (%.2f m por píxel), %d sombras, %d materiales" % (W, Hh, px, len(SOMBRAS), len(hechos)))


class _Niveles:
    """Segunda textura del suelo. El motor de RBR mezcla con alfa de vértice x alfa de la textura: la textura lleva en su alfa
    un relieve suave para que en los bordes asomen primero las partes altas. Es la misma versión en todas las caras: si cambiara
    de una cara a otra, en el juego se vería el borde recto de la malla."""

    PISO = 0.72   # alfa de las partes bajas

    def __init__(self, d):
        self.d = d
        self.trees = {}
        self.mats = {}
        self.args = {}   # material -> datos de su segunda textura

    def arbol(self, n, archivo, masc, suelo, directa=False):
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
        # los suelos por ruido ya traen sus claros: ahí se ve la tierra de abajo, con el borde bien marcado
        px[:, :, 3] = 0.1 + 0.9 * g[::-1] if directa else self.PISO + (1 - self.PISO) * _escalon(0.3, 0.7, g[::-1])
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

    def brillo(self, m, n, masc, suelo):
        """Brillo especular: en el barro brillan los bajos (agua); en el asfalto, apenas todo. La fuerza sigue al peso de la textura."""
        t = self.trees.get(("brillo", n))
        if t is None:
            g = _pixeles(os.path.join(self.d, masc))[::2, ::2, 0]
            v = np.clip((0.55 - g) * 1.7, 0, 1) * 0.42 if suelo == "MUD" else 0.05 + 0.09 * g
            S = g.shape[0]
            p = np.ones((S, S, 4), np.float32)
            p[:, :, :3] = v[::-1][..., None] * np.array([0.95, 0.98, 1.0], np.float32)
            nom = n + "_brillo"
            im = bpy.data.images.new(nom, S, S)
            im.pixels.foreach_set(p.ravel())
            im.filepath_raw = os.path.join(self.d, "texturas", nom + ".png")
            im.file_format = "PNG"
            im.save()
            t = self.trees[("brillo", n)] = _arbol_textura(nom, im)
        nt = m.node_tree
        sh = next(q for q in nt.nodes if q.bl_idname == "ShaderNodeRBR")
        tx = nt.nodes.new("ShaderNodeRBRTexture")
        tx.name = "RBR Specular"
        tx.node_tree = t
        tx.location = (-450, 650)
        u = nt.nodes.new("ShaderNodeUVMap")
        u.uv_map = "UVsuelo2"
        u.location = (-700, 650)
        nt.links.new(u.outputs["UV"], tx.inputs["UV"])
        nt.links.new(tx.outputs["RBR Texture Color"], sh.inputs["Specular Texture"])
        at = next(q for q in nt.nodes if q.bl_idname == "ShaderNodeAttribute" and q.attribute_name == "suelo")
        nt.links.new(at.outputs["Alpha"], sh.inputs["Specular Strength"])

    def aplicar(self, me, sel, idx, t1, uv1, suf, n, archivo, masc, suelo, directa=False):
        """Caras "sel": segunda textura n. El peso es el alfa por esquina."""
        if not sel.any():
            return
        k = (suf, n)
        m = self.mats.get(k)
        if m is None:
            m = self.mats[k] = _material_suelo("rbr_%s_%s" % k, t1, uv1, self.arbol(n, archivo, masc, suelo, directa), "UVsuelo2")
            if suelo in ("MUD", "ASPHALT") and masc and ASPECTO["detalle"] > 0:
                self.brillo(m, n, masc, suelo)
        i = me.materials.find(m.name)
        if i < 0:
            me.materials.append(m)
            i = len(me.materials) - 1
        idx[sel] = i
        self.args[m.name] = (suf, n, archivo, masc, suelo, directa)
        return m

    def de(self, m, suf):
        """Datos de la segunda textura con que se armó el material m, si es del grupo suf."""
        a = self.args.get(m.name)
        return a[1:] if a and a[0] == suf else None


# materiales con dos pinturas: nombre -> (textura de abajo, textura de encima)
PARES = {}


class _FotoFina:
    """Cuadros con el detalle de la foto satelital, en gris: lejos del camino reemplazan a la tierra como textura de abajo."""

    def __init__(self, d, J):
        self.d, self.F, self.trees, self.n = d, J.get("fotoFina"), {}, 0
        # lo pintado a mano se respeta; las texturas automáticas y el pasto dejan ver la foto
        self.mano = {t.get("file") for t in (J.get("pintura") or {}).get("lista", []) if not t.get("foto")}

    def aplicar(self, me, co, vi, eje_c, niv):
        F = self.F
        if not F:
            return
        dist = _lejos(eje_c, co[:, 0], co[:, 1], F["hasta"] + 60)
        n4 = vi.reshape(-1, 4)
        cen = co[n4].mean(1)
        idx = np.empty(len(n4), np.int32)
        me.polygons.foreach_get("material_index", idx)
        eje = np.zeros(len(n4), np.int32)
        if me.attributes.get("eje"):
            me.attributes["eje"].data.foreach_get("value", eje)
        # el cuadro tiene un borde de más: la cara entera tiene que entrar
        mar = 0.9 * F["borde"] * F["paso"]
        chica = np.abs(co[n4][:, :, :2] - cen[:, None, :2]).max((1, 2)) < mar
        ok = (dist[n4].min(1) >= F["desde"]) & (eje == 0) & chica
        if not ok.any():
            return
        qx = np.floor((cen[:, 0] - F["x0"]) / F["lado"]).astype(int)
        qz = np.floor((-cen[:, 1] - F["z0"]) / F["lado"]).astype(int)
        uv = np.empty(len(vi) * 2, np.float32)
        me.uv_layers["UVsuelo"].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        c = np.empty(len(vi) * 4, np.float32)
        me.color_attributes["suelo"].data.foreach_get("color", c)
        c = c.reshape(-1, 4)
        viejos = list(me.materials)
        N = F["puntos"]
        hubo = False
        for i, j, arch in F["tiles"]:
            t = ok & (qx == i) & (qz == j)
            if not t.any():
                continue
            for k in np.unique(idx[t]).tolist():
                m0 = viejos[k] if k < len(viejos) else None
                # solo suelo de dos texturas con la tierra debajo; agua, barro, asfalto y pinturas dobles quedan como están
                q = None if m0 is None or m0.name in PARES else niv.de(m0, "suelo")
                if q is None:
                    continue
                nom = "foto_%d_%d" % (i, j)
                if nom not in self.trees:
                    self.trees[nom] = _arbol_textura(nom, _imagen(self.d, arch, nom), "DIRT")
                f = t & (idx == k)
                m = niv.aplicar(me, f, idx, self.trees[nom], "UVsuelo", nom, *q)
                PARES[m.name] = ("foto", re.sub(r"^rbr_[^_]+_(?=pintura_)", "", m0.name))
                e = np.repeat(f, 4)
                P = co[vi[e]]
                uv[e, 0] = ((P[:, 0] - F["x0"] - i * F["lado"]) / F["paso"] + F["borde"]) / N
                uv[e, 1] = 1 - ((-P[:, 1] - F["z0"] - j * F["lado"]) / F["paso"] + F["borde"]) / N
                if q[1] not in self.mano:
                    c[e, 3] *= 1 - F["mezcla"] * _escalon(F["desde"], F["hasta"], dist[vi[e]])
                self.n += int(f.sum())
                hubo = True
        if hubo:
            _capa(me, "UVsuelo", uv)
            _tinte(me, c)
            me.polygons.foreach_set("material_index", idx)
            me.update()


def _coser(obs, solos=()):
    """Donde se tocan caras con distinta segunda textura, su peso baja a 0 y queda la textura de base, que es la misma en
    las dos: así no se nota el borde de la malla. "solos": materiales de una sola textura (no se les toca el alfa)."""
    D, K, F, C, T = [], [], [], [], []
    ids, tex = {}, {"": 0}
    for ob in obs:
        me = ob.data
        co, vi = _coords(me)
        mi = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", mi)
        # los tramos de una misma pista empalman solos: cuentan como el mismo material
        nom = [re.sub(r"(_pintura_.+?)_[1-4]$", r"\1", re.sub(r"^(rbr_pista)\d+_", r"\1_", m.name)) if m else "" for m in me.materials] or [""]
        nom = ["|".join(PARES[m.name]) if m and m.name in PARES else x for x, m in zip(nom, me.materials)] or [""]
        ej = np.zeros(len(mi), np.int32)
        if me.attributes.get("eje"):
            me.attributes["eje"].data.foreach_get("value", ej)
        par = mi * 4 + ej
        u, inv0 = np.unique(par, return_inverse=True)
        q = np.array([ids.setdefault((nom[p // 4], p % 4), len(ids)) for p in u.tolist()], np.int64)[inv0.ravel()]
        # texturas de cada cara: [abajo, encima]. 0 = la de base, que comparten todas las que no son de dos pinturas
        dos = []
        for p in u.tolist():
            s = me.materials[p // 4].name if me.materials and me.materials[p // 4] else ""
            n1, n2 = PARES.get(s, ("", re.sub(r"^rbr_[^_]+_(?=pintura_)", "", nom[p // 4])))
            dos.append([tex.setdefault((n1, p % 4), len(tex)) if n1 else 0, tex.setdefault((n2, p % 4), len(tex))])
        T.append(np.repeat(np.array(dos, np.int64).reshape(-1, 2)[inv0.ravel()], 4, axis=0))
        D.append((me, vi, q))
        K.append(np.rint(co[vi][:, :2] * 200).astype(np.int64))
        F.append(np.repeat(q, 4))
        # caras de menos de 1 m: la segunda fila casi no se apaga, así la pintura chica no se pierde
        g = co[vi].reshape(-1, 4, 3)[:, :, :2]
        C.append(np.repeat(np.abs(g[:, 2] - g[:, 0]).max(1) < 1.0, 4))
    if not D:
        return 0
    K, F, T = np.concatenate(K), np.concatenate(F), np.concatenate(T)
    _, inv = np.unique(K[:, 0] * (1 << 32) + K[:, 1], return_inverse=True)
    inv = inv.ravel()
    n = int(inv.max()) + 1
    lo, hi = np.full(n, 1 << 30), np.full(n, -1)
    np.minimum.at(lo, inv, F)
    np.maximum.at(hi, inv, F)
    choca = (lo != hi)[inv].reshape(-1, 4)
    # en cada punto de unión se busca la textura que tienen todas las caras que se tocan ahí, y queda solo esa
    prim = np.zeros(n, np.int64)
    prim[inv] = np.arange(len(inv))
    cero, uno, listo = np.zeros(len(inv), bool), np.zeros(len(inv), bool), np.zeros(n, bool)
    for j in (0, 1):
        x = T[prim, j][inv]
        si = np.ones(n, bool)
        np.logical_and.at(si, inv, (T[:, 0] == x) | (T[:, 1] == x))
        f = (si & ~listo)[inv] & choca.ravel()
        cero |= f & (T[:, 0] == x)
        uno |= f & (T[:, 0] != x)
        listo |= si
    de_par = T[:, 0] > 0
    cero |= choca.ravel() & ~listo[inv] & ~de_par
    # las caras vecinas a la unión también bajan, para que el cambio no quede en una sola fila
    cerca = np.zeros(n, bool)
    cerca[inv.reshape(-1, 4)[(cero & ~de_par).reshape(-1, 4).any(1)].ravel()] = True
    tope = np.where(cero, 0.0, np.where(cerca[inv] & ~uno & ~de_par, np.where(np.concatenate(C), 0.9, 0.6), 1.0))
    solo = {v for (n, _), v in ids.items() if n in solos}
    if solo:
        tope[np.isin(F, list(solo))] = 1.0
    k = 0
    for me, vi, q in D:
        c = np.empty(len(vi) * 4, np.float32)
        at = me.color_attributes["suelo"]
        at.data.foreach_get("color", c)
        c = c.reshape(-1, 4)
        c[:, 3] = np.minimum(c[:, 3], tope[k:k + len(vi)])
        c[uno[k:k + len(vi)], 3] = 1
        if me.name in RECTAS:
            # lo mismo con el peso, para que no quede una costura contra la malla gruesa
            r, t = RECTAS[me.name]
            w = np.ones(len(me.vertices), np.float32)
            s = ~de_par[k:k + len(vi)]
            np.minimum.at(w, vi[s], c[s, 3])
            lim = np.ones(len(w), np.float32)
            lim[r[:, 0]] = np.maximum(w[r[:, 1]], w[r[:, 2]])
            c[s, 3] = np.minimum(c[s, 3], lim[vi[s]])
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
            # cada punto guarda hasta dos texturas y qué parte ocupa cada una (los .zip viejos traen una sola)
            a = [a] + ([_pixeles(os.path.join(d, self.P["file2"]))] if self.P.get("file2") else [])
            self.capas = [(np.rint(q[:, :, 0] * 255).astype(np.int32), q[:, :, 1]) for q in a]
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
            c += [(I[q, p], w[q, p] * k) for I, w in self.capas]
        return c

    def aplicar(self, me, co, vi, base, uv1, suf, niveles, var=None, uv_tira=None, banquina=None, limpio=None):
        """Pone la textura pintada como segunda textura en las caras que la llevan. Si "base" es una lista, "var" dice cuál va en cada cara.
        Los tipos de pista pintados van a lo largo del camino: usan "uv_tira" y el tramo "var", y solo se aplican al camino."""
        if not self.P or not self.tex:
            return 0
        C = self.ver(co[:, 0], co[:, 1])
        ids = [k for k in self.tex if (uv_tira is not None or not self.tex[k].get("tiras")) and any(((q == k) & (w > 0)).any() for q, w in C)]
        if not ids:
            return 0
        n4 = vi.reshape(-1, 4)
        W = np.stack([sum(np.where(q == k, w, 0) for q, w in C) for k in ids])   # [textura, vértice]
        tir = np.array([bool(self.tex[k].get("tiras")) for k in ids])
        ban = np.array([bool(self.tex[k].get("banq")) for k in ids])
        asf = np.zeros(len(co), bool)
        if uv_tira is not None and ban.any() and tir.any():
            # la cinta de asfalto ya trae su borde de ripio dibujado: ahí no se le mezcla el de la banquina
            k = W[tir].argmax(0)
            t0 = np.nonzero(tir)[0][k]
            f = np.nonzero(W[t0, np.arange(W.shape[1])] + W[ban].sum(0) > 0.5)[0]
            W[t0[f], f] += W[ban][:, f].sum(0)
            W[np.ix_(np.nonzero(ban)[0], f)] = 0
            asf[f] = True
        elif uv_tira is not None and ban.any() and limpio is not None:
            W[ban] = 0   # la pista de todo el tramo ya trae su borde
        if not self.P.get("file2"):
            W[tir] = _escalon(0.15, 0.6, W[tir])
        fw = W[:, n4].sum(-1)
        g = fw.argmax(0)
        hay = fw.max(0) > 0.05
        if banquina is not None:
            # en el borde manda la tierra que se funde con el campo
            hay &= (fw.max(0) > banquina[n4].sum(1)) | asf[n4].all(1)
            # dos filas más de caras con peso 0: la unión entre materiales, que baja el peso, cae afuera y no se come el bache
            libre = ~hay & (fw.max(0) <= 0.05) & (banquina[n4].max(1) < 0.02)
            for k in np.nonzero(tir)[0]:
                f = hay & (g == k)
                if not f.any():
                    continue
                for _ in range(2):
                    v = np.zeros(len(co), bool)
                    v[n4[f].ravel()] = True
                    n = v[n4].any(1) & libre
                    g[n] = k
                    f |= n
                    libre &= ~n
                hay |= f
        if not hay.any():
            return 0
        # donde conviven dos pinturas y casi no queda suelo original, la cara lleva esas dos: g2 abajo y g encima
        par = np.zeros(len(g), bool)
        g2 = g.copy()
        if len(ids) > 1:
            o2 = fw.argsort(0)[-2]
            s2 = np.take_along_axis(fw, o2[None], 0)[0]
            par = hay & (s2 > 0.05) & (s2 > 4 - fw.sum(0))
            a1, a2 = np.minimum(g, o2), np.maximum(g, o2)   # siempre en el mismo orden, para que empalmen entre caras
            g2, g = np.where(par, a1, g2), np.where(par, a2, g)
        antes = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", antes)
        uv = np.empty(len(vi) * 2, np.float32)
        me.uv_layers["UVsuelo2"].data.foreach_get("uv", uv)
        c = np.empty(len(vi) * 4, np.float32)
        me.color_attributes["suelo"].data.foreach_get("color", c)
        uv, c, h4, g4 = uv.reshape(-1, 2), c.reshape(-1, 4), np.repeat(hay, 4), np.repeat(g, 4)
        g24, p4 = np.repeat(g2, 4), np.repeat(par, 4)
        # parte que ocupa la de encima, comparada con lo que tiene debajo en esa cara
        w = W[g4, vi]
        abajo = np.where(p4, W[g24, vi], np.clip(1 - W.sum(0), 0, 1)[vi])
        w = np.where(w > 0, w / np.maximum(w + abajo, 1e-3), 0)
        w = np.clip(w, 0, 1)
        met = np.array([self.tex[k]["metros"] for k in ids], np.float32)[g4]
        P = co[vi]
        q2 = P[:, :2].copy()
        tri = P.reshape(-1, 4, 3)
        nor = np.abs(np.cross(tri[:, 2] - tri[:, 0], tri[:, 3] - tri[:, 1]))
        nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
        for eje in (0, 1):   # paredes de roca: proyección lateral
            f = np.repeat((nor[:, 2] < 0.6) & (nor[:, eje] >= nor[:, 1 - eje]), 4)
            q2[f] = P[f][:, [1 - eje, 2]]
            _eje(me, f[::4] & hay, eje + 1)
        uv[h4] = (q2 / met[:, None])[h4]
        es_tira = np.array([bool(self.tex[k].get("tiras")) for k in ids])
        if es_tira.any():
            f = h4 & es_tira[g4]
            uv[f] = uv_tira[f]
        if par.any():
            ub = np.empty(len(vi) * 2, np.float32)
            me.uv_layers[uv1].data.foreach_get("uv", ub)
            ub = ub.reshape(-1, 2)
            m2 = np.array([self.tex[k]["metros"] for k in ids], np.float32)[g24]
            ub[p4] = (q2 / m2[:, None])[p4]
            f = p4 & es_tira[g24]
            if f.any():
                ub[f] = uv_tira[f]
            _capa(me, uv1, ub)
        tono = (0.88 + 0.24 * _manchas(co[:, 0], co[:, 1], 40))[vi]
        cl = self.claro
        # el tinte sale de todo lo pintado en ese punto, sea cual sea la textura de la cara: es continuo entre caras
        Wv = np.clip(W, 0, 1)[:, vi]
        su = Wv.sum(0)
        # las tiras no están emparejadas al gris medio: su tinte es solo la corrección de color
        pr = np.stack([np.clip(_revelar(np.array(self.tex[k]["color"], np.float32)) / np.maximum(self.tex[k]["color"], 0.02), 0, 1) if self.tex[k].get("tiras")
                       else _revelar(np.array(self.tex[k].get("color", (1, 1, 1))) * cl) / cl for k in ids]).astype(np.float32)
        pr = np.tensordot(Wv, pr, axes=(0, 0))
        for n, k in enumerate(ids):
            # baches sobre la pista original: su color es el del camino en ese lugar, oscurecido (la textura viene gris)
            if self.tex[k].get("sigue"):
                m0 = np.maximum(np.array(self.tex[k]["color"], np.float32), 0.02)
                pr += Wv[n][:, None] * (np.clip(c[:, :3], 0, 1) - np.clip(_revelar(m0) / m0, 0, 1))
            # texturas automáticas: el dibujo es de la textura y el color, el de la foto en ese punto
            elif self.tex[k].get("foto"):
                f = float(self.tex[k]["foto"])
                p0 = _revelar(np.array(self.tex[k].get("color", (1, 1, 1))) * cl) / cl
                pr += Wv[n][:, None] * f * (np.clip(c[:, :3], 0, 1) - p0)
        if limpio is not None:
            # en las caras pintadas la segunda textura ya no es la tierra: lo que no tapa la pintura es la pista, con su tinte
            c[h4, :3] = limpio[h4]
        t = np.clip(tono[:, None] * (pr / np.maximum(su, 1e-6)[:, None]), 0, 1)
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
            for q in np.unique(g2[f & par]):
                fp, tb = f & par & (g2 == q), self.tex[ids[q]]
                n1, n2 = "pintura_" + _limpio(tb["nombre"]), "pintura_" + _limpio(t["nombre"])
                for v in (np.unique(var[fp]) if tb.get("tiras") or t.get("tiras") else [None]):
                    f1 = fp if v is None else fp & (var == v)
                    if tb.get("tiras"):
                        b1, s1 = _arbol_tira(self.d, tb, v), "par_%s_%d" % (n1, v + 1)
                    else:
                        # la cinta y el terreno no comparten material: cada uno tiene sus coordenadas de textura
                        s1 = ("par_" if uv1 == "UVsuelo" else "par_cinta_") + n1
                        b1 = niveles.trees.get(n1 + "_base")
                        if b1 is None:
                            b1 = niveles.trees[n1 + "_base"] = _arbol_textura(n1 + "_base", _imagen(self.d, tb["file"], n1 + "_base"), tb["suelo"])
                    if t.get("tiras"):
                        n = "%s_%d" % (n2, v + 1)
                        if n not in niveles.trees:
                            niveles.trees[n] = _arbol_tira(self.d, t, v)
                        m = niveles.aplicar(me, f1, idx, b1, uv1, s1, n, None, None, t["suelo"])
                    else:
                        m = niveles.aplicar(me, f1, idx, b1, uv1, s1, n2, t["file"], t.get("masc"), t["suelo"])
                    PARES[m.name] = (n1, n2)
            f &= ~par
            if not f.any():
                continue
            if t.get("tiras"):
                for v in range(len(t["tiras"])):
                    f1 = f & (var == v)
                    b1, s1 = (base[v], suf + str(v)) if isinstance(base, list) else (base, suf)
                    n = "pintura_%s_%d" % (_limpio(t["nombre"]), v + 1)
                    if f1.any() and n not in niveles.trees:
                        niveles.trees[n] = _arbol_tira(self.d, t, v)
                    niveles.aplicar(me, f1, idx, b1, uv1, s1, n, None, None, t["suelo"])
                continue
            for j, b1 in enumerate(base if isinstance(base, list) else [base]):
                f1, s1 = (f & (var == j), suf + str(j)) if isinstance(base, list) else (f, suf)
                niveles.aplicar(me, f1, idx, b1, uv1, s1, "pintura_" + _limpio(t["nombre"]), t["file"], t.get("masc"), t["suelo"])
        _tinte(me, c)
        me.polygons.foreach_set("material_index", idx)
        at = me.attributes.get("pintada") or me.attributes.new("pintada", "INT", "FACE")
        at.data.foreach_set("value", hay.astype(np.int32) + par)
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
    eje_c = _eje_camino(d, J) if camino is not None else None
    # cerros lejanos: una cuarta clase de suelo, con el monte visto de lejos
    ce = J.get("cerros")
    CL = (("pasto", "GRASS"), ("roca", "ROCK"), ("bosque", "FOREST"))
    if ce:
        G["monte"], CL = ce["tex"], CL + (("monte", "GRASS"),)
        cc = np.concatenate([cc, lin(ce["tex"]["color"])[None]])
        cer = _pixeles(os.path.join(d, ce["file"]))[:, :, :1]
    if ASPECTO["detalle"] > 0:
        for n, q in enumerate(("tierra", "pasto", "roca", "bosque")):
            _sin_repetir(d, G[q], "fino_" + q, n)
        for t in (J.get("pintura") or {}).get("lista", []):
            if t.get("tiras"):
                continue
            _sin_repetir(d, t, "pintura_" + t["nombre"], 10 + t["id"])

    def pinta(X, Y, dist_c, W=None, emp=None):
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
            if emp is not None and emp.any():
                # laderas de roca: manda el color de la roca, la foto apenas la aclara u oscurece
                r, kl = _propio(cc[1], m)
                e = 0.85 * emp[:, None]
                suelo = suelo * (1 - e) + r * np.clip(kl, 0.4, 2.2) ** 0.35 * e
            if W.shape[1] > 3:
                # monte: su propio verde, apenas más claro u oscuro según la foto
                r, kl = _propio(cc[3], m)
                e = 0.85 * W[:, 3:4]
                suelo = suelo * (1 - e) + r * np.clip(kl, 0.4, 2.2) ** 0.35 * e
        q = _escalon(hw + 0.25 * sh, hw + 1.1 * sh, dist_c)[:, None]
        return _revelar(np.clip(cam * (1 - q) + suelo * q, 0, 1) ** (1 / 2.2))
    img = {q: _imagen(d, G[q]["file"], "fino_" + q) for q in ("tierra", "pista")}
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
    fina = _FotoFina(d, J)
    for ob in bloques:
        me = ob.data
        co, vi = _coords(me)
        n4 = vi.reshape(-1, 4)
        W = _bilineal(mez, (co[:, 0] - M["x0"]) / M["paso"], (-co[:, 1] - M["z0"]) / M["paso"])
        # las laderas empinadas son roca: empieza a los 50 grados y a los 60 es roca pura. Vale la cara más parada de las que
        # tocan el vértice, porque la normal promedio suaviza los barrancos
        nor = np.empty(len(me.vertices) * 3, np.float32)
        me.vertex_normals.foreach_get("vector", nor)
        nor = nor.reshape(-1, 3)
        nf = np.empty(len(me.polygons) * 3, np.float32)
        me.polygons.foreach_get("normal", nf)
        nz = np.abs(nor[:, 2])
        np.minimum.at(nz, n4.ravel(), np.repeat(np.abs(nf[2::3]), 4))
        emp = np.clip((0.643 - nz) / 0.143, 0, 1)
        W = W * (1 - emp)[:, None]
        W[:, 1] += emp
        if ce:
            q0 = _bilineal(cer, (co[:, 0] - ce["x0"]) / ce["paso"] - 0.5, (-co[:, 1] - ce["z0"]) / ce["paso"] - 0.5)[:, 0]
            q = q0 * (1 - emp)
            W = np.concatenate([W * (1 - q)[:, None], q[:, None]], 1)
        cara = W[n4].sum(1).argmax(-1)
        cl = np.repeat(cara, 4)
        w = W[vi]
        propio = w[np.arange(len(vi)), cl]
        otro = np.where(np.arange(len(CL))[None] == cl[:, None], 0, w).max(1)
        # en el límite entre dos clases la mezcla llega a 0 y se ve la tierra de base: no hay costuras
        mz = _escalon(0.02, 0.5, propio - otro) if G["pasto"].get("proc") else np.clip((propio - otro) * 1.5, 0, 1)
        # manchones: la tierra asoma entre el pasto, la hojarasca y la roca, y el tono cambia de un lugar a otro
        a, e = _manchas(co[:, 0], co[:, 1], 11), _manchas(co[:, 0], co[:, 1], 23)
        mz = mz * ((0.5 + 0.5 * _escalon(0.25, 0.45, a)) if G["pasto"].get("proc") else (0.25 + 0.75 * _escalon(0.3, 0.52, a)))[vi]
        if ce:
            mz = np.where(cl == 3, _escalon(0.02, 0.5, propio - otro), mz)
        tono = (0.88 + 0.24 * e)[:, None] * (1 + (a[:, None] - 0.5) * np.array([0.05, 0.01, -0.05]))
        P = co[vi]
        c = np.ones((len(vi), 4), np.float32)
        c[:, :3] = _tope(pinta(co[:, 0], co[:, 1], _lejos(eje_c, co[:, 0], co[:, 1], hw + 1.2 * sh), W, emp) / claro * tono)[vi]
        c[:, 3] = mz
        _capa(me, "UVsuelo", P[:, :2] / G["tierra"]["metros"])
        uv2 = P[:, :2].copy()
        nc = np.abs(nor[n4].mean(1))
        for eje in (0, 1):   # paredes: proyección lateral para que la roca no se estire
            f = np.repeat((nc[:, 2] < 0.6) & (nc[:, eje] >= nc[:, 1 - eje]) & (cara == 1), 4)
            uv2[f] = P[f][:, [1 - eje, 2]]
            _eje(me, f[::4], eje + 1)
        esc = metros[cl]
        if ce:
            # la roca de los cerros lejanos va cuatro veces más grande: de lejos no se nota que se repite
            esc = np.where((cl == 1) & np.repeat(q0[n4].mean(1) > 0.5, 4), 4 * esc, esc)
        _capa(me, "UVsuelo2", uv2 / esc[:, None])
        _tinte(me, c)
        cen = co[n4].mean(1)
        fx = np.clip(((cen[:, 0] - B["xMin"]) / (B["xMax"] - B["xMin"]) * sup.shape[1]).astype(int), 0, sup.shape[1] - 1)
        fy = np.clip(((B["yMax"] - cen[:, 1]) / (B["yMax"] - B["yMin"]) * sup.shape[0]).astype(int), 0, sup.shape[0] - 1)
        q = sup[fy, fx]
        idx = cara.astype(np.int32)
        me.materials.clear()
        for k, (q0, f0) in enumerate(CL):
            niv.aplicar(me, cara == k, idx, base, "UVsuelo", "suelo", "suelo_" + q0, G[q0]["file"], G[q0].get("masc"), f0, bool(G[q0].get("proc")))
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
        fina.aplicar(me, co, vi, eje_c, niv)
    if camino is not None:
        R = cargar_json(d, J["roadMesh"]["file"])
        me = camino.data
        co, vi = _coords(me)
        uv = np.array(R["uv"], np.float32).reshape(-1, 2)
        propia = (J.get("texturas") or {}).get("pista")
        tira = propia if propia and propia.get("tiras") else None
        modelo = tira or next((t for t in (J.get("pintura") or {}).get("lista", []) if t.get("tiras")), None)
        uv_l = None
        var = np.zeros(len(me.polygons), np.int32)   # qué tramo de la pista lleva cada cara
        if modelo:
            # cada tramo ocupa un número entero de filas de la malla, para que la unión caiga justo en una fila
            n4 = vi.reshape(-1, 4)
            # todos los puntos de una fila comparten el avance: se numeran las filas (dividir por el paso saltea una en tramos largos)
            filas, fil = np.unique(uv[:, 1], return_inverse=True)
            fil = fil.ravel().astype(np.int64)
            ds = float(filas[-1]) / max(1, len(filas) - 1)
            if J["roadMesh"].get("paso"):
                # con ondulado hay filas de más entre las de siempre: la posición se cuenta en pasos, con decimales
                ds = J["roadMesh"]["paso"]
                fil = uv[:, 1].astype(np.float64) / ds
                fil = np.where(np.abs(fil - np.round(fil)) < 0.002 / ds, np.round(fil), fil)
            por = max(2, round(modelo["metros"] / ds))
            bloque = (fil[n4].min(1) // por).astype(np.int64)
            orden = np.array([int(x) for x in modelo["orden"]], np.int32)
            var = orden[bloque % len(orden)]
            medio = modelo["ancho"] / 2
            uv_l = np.stack([0.5 + np.sign(uv[vi, 0]) * (medio - np.abs(np.abs(uv[vi, 0]) - medio)) / (2 * medio), fil[vi] / por - np.repeat(bloque, 4)], 1)
        if tira:
            t1 = [_arbol_tira(d, tira, i) for i in range(len(tira["tiras"]))]
        elif propia:
            n = "pista_" + _limpio(propia["nombre"])
            t1 = _arbol_textura(n, _imagen(d, propia["file"], n), propia["suelo"], camino=True)
            u1 = uv / propia["metros"]
        else:
            g = "DIRT" if J["road"].get("tipo") == "DIRT" else "GRAVEL"
            t1 = _arbol_textura("suelo_camino", img["pista"], g, camino=True)
            u1 = np.stack([0.5 + uv[:, 0] / (2 * hw), uv[:, 1] / (2 * hw)], 1)
        ab = np.abs(uv[:, 0])
        E = max(float(ab.max()), hw + 0.1)
        b = np.clip((ab - hw - 0.1) / 0.75, 0, 1) if tira else np.clip((ab - hw) / (0.75 * (E - hw)), 0, 1)
        sat = pinta(co[:, 0], co[:, 1], ab)
        centro = np.ones(3) * claro if propia else sat
        if tira:
            m0 = np.array(tira["color"], np.float32)
            centro = np.clip(_revelar(m0) / np.maximum(m0, 0.02), 0, 1) * claro
        c = np.ones((len(vi), 4), np.float32)
        c[:, :3] = ((centro * (1 - b[:, None]) + sat * b[:, None]) / claro)[vi]
        # la pista también varía: tramos con la tierra más a la vista, zonas húmedas y secas
        s1, o1 = uv[:, 1], uv[:, 0]
        a, e = _manchas(s1, o1 * 1.6 + 50, 5), _manchas(s1 * 0.6, o1 + 90, 9)
        tie = _escalon(0.48, 0.72, a) * (0.0 if propia else 0.5)
        c[:, 3] = np.maximum(b, tie)[vi]
        sombra = ((0.88 + 0.24 * e)[:, None] * (1 + (a[:, None] - 0.5) * np.array([0.05, 0.0, -0.05])))[vi]
        c[:, :3] = _tope(c[:, :3] * sombra)
        limpio = _tope(centro / claro * sombra) if tira else None
        _capa(me, "UVpista", uv_l if tira else u1[vi])
        _capa(me, "UVsuelo2", co[vi, :2] / G["tierra"]["metros"])
        me.materials.clear()
        idx = np.zeros(len(me.polygons), np.int32)
        for i, t in enumerate(t1 if tira else [t1]):
            niv.aplicar(me, var == i, idx, t, "UVpista", "pista" + (str(i) if tira else ""), "suelo_banquina", G["tierra"]["file"], G["tierra"].get("masc"), "GRAVEL")
        _tinte(me, c)
        me.polygons.foreach_set("material_index", idx)
        me.update()
        npin += pint.aplicar(me, co, vi, t1, "UVpista", "pista", niv, var, uv_l, b, limpio)
    cos = _coser(bloques, [m.name for m in extra.values()])
    if camino is not None:
        at = camino.data.color_attributes["suelo"]
        c0, c = np.empty(len(vi) * 4, np.float32), np.empty(len(vi) * 4, np.float32)
        at.data.foreach_get("color", c0)
        ap = camino.data.attributes.get("pintada")
        pin = np.zeros(len(camino.data.polygons), np.int32)
        if ap is not None:
            ap.data.foreach_get("value", pin)
        cos += _coser([camino])
        if tira:
            # donde bajó el peso de la segunda textura, el tinte vuelve al de la pista
            at = camino.data.color_attributes["suelo"]
            at.data.foreach_get("color", c)
            c0, c = c0.reshape(-1, 4), c.reshape(-1, 4)
            q = np.clip(c[:, 3] / np.maximum(c0[:, 3], 1e-3), 0, 1)[:, None]
            c[:, :3] = np.where((c0[:, 3:] > 0.01) & (np.repeat(pin, 4) < 2)[:, None], limpio + (c[:, :3] - limpio) * q, c[:, :3])
            _tinte(camino.data, c)
            camino.data.update()
    print("Uniones entre texturas suavizadas: %d caras" % cos)
    if fina.F:
        print("Foto satelital fina: %d caras, %d cuadros de %.2f m por punto" % (fina.n, len(fina.trees), fina.F["paso"]))
    if pint.P:
        print("Pintura: %d caras, texturas: %s" % (npin, ", ".join(t["nombre"] for t in pint.tex.values())))
    T = J.setdefault("texturas", {})
    if not T.get("piedras"):
        T["piedras"] = {"file": G["piedra"]["file"], "nombre": "roca", "metros": G["piedra"]["metros"], "suelo": "ROCK"}
    print("Suelo fino: foto satelital como color y texturas de %.1f a %.1f m (%s)." % (min(metros.min(), G["tierra"]["metros"]), 2 * J["road"]["halfWidth"], propia["nombre"] if camino is not None and (J.get("texturas") or {}).get("pista") else "pista de ripio"))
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


LEJOS_ZONA = 160.0


def _mallas_lejos(lejos, col):
    for (i, j), L in sorted(lejos.items()):
        while L:
            V, N, U, Q, b, k, mat = [], [], [], [], 0, 0, L[0][0][2]
            while k < len(L) and b < 50000:
                (F, q, _), R, p = L[k]
                V.append(F[:, :3] @ R.T + np.array(p, np.float32))
                N.append(np.tile(np.array([0, 0, 1], np.float32), (len(F), 1)))
                U.append(F[q.ravel(), 6:8])
                Q.append(q + b)
                b += len(F)
                k += 1
            L = L[k:]
            V, N, U, Q = np.concatenate(V).astype(np.float32), np.concatenate(N), np.concatenate(U).astype(np.float32), np.concatenate(Q).astype(np.int32)
            o = V[:, :3].mean(0)
            me = bpy.data.meshes.new("lejos_%d_%d" % (i, j))
            me.vertices.add(len(V))
            me.vertices.foreach_set("co", (V - o).ravel())
            me.loops.add(len(Q) * 3)
            me.loops.foreach_set("vertex_index", Q.ravel())
            me.polygons.add(len(Q))
            me.polygons.foreach_set("loop_start", np.arange(len(Q), dtype=np.int32) * 3)
            me.materials.append(mat)
            me.uv_layers.new(name="UVMap").data.foreach_set("uv", U.ravel())
            me.update(calc_edges=True)
            me.normals_split_custom_set_from_vertices(N.tolist())
            ob = bpy.data.objects.new(me.name, me)
            ob.location = o.tolist()
            ob["rbr_tipo"] = "objeto"
            col.objects.link(ob)


def construir_objetos(d, J, col):
    """Objetos cargados en el editor 3D: malla + material RBR + colisión, una copia enlazada por instancia."""
    if not J.get("objetos") or np is None:
        return
    from mathutils import Quaternion, Vector
    D = cargar_json(d, J["objetos"])
    rbr = _rbr_modulo("shaders.texture") is not None
    bv = _bvh_suelo(col)
    modelos, vistos, lejos = [], {}, {}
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
            if (O.get("lejos") or O.get("fijo")) and M["tex"] in vistos:
                mats.append(vistos[M["tex"]])
                continue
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
                                      colision=exacta and not alfa, capa="ANY"))
            else:
                m = bpy.data.materials.new(n)
                m.use_nodes = True
                ti = m.node_tree.nodes.new("ShaderNodeTexImage")
                ti.image = img
                m.node_tree.links.new(ti.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
                mats.append(m)
            if O.get("lejos") or O.get("fijo"):
                vistos[M["tex"]] = mats[-1]
        fcs, mi = [], []
        for P in O["partes"]:
            q = I[P["i0"]:P["i0"] + P["ni"]].reshape(-1, 3).astype(np.int64) + P["v0"]
            q = q[(q[:, 0] != q[:, 1]) & (q[:, 1] != q[:, 2]) & (q[:, 0] != q[:, 2])]
            fcs.append(q)
            mi.append(np.full(len(q), P["mat"], np.int32))
        q = np.concatenate(fcs)
        mi = np.concatenate(mi)
        if O.get("lejos"):
            # se juntan por zonas en una sola malla: miles de plantas en pocos objetos
            modelos.append((O, (F, q, mats[0]), None))
            continue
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
    for (k, x, y, dz, giro, s, z, *resto) in D["instancias"]:
        pend = resto[0] if resto else 0
        O, me, cm = modelos[k]
        h = bv.ray_cast(Vector((x, y, 5000.0)), Vector((0, 0, -1))) if bv else (None, None)
        z = (z if O.get("fijo") or h[0] is None else h[0].z) + dz
        if O.get("lejos"):
            g = Quaternion((0, 0, 1), giro)
            if O.get("suelo") and h[1] is not None:
                nr = h[1].copy() if h[1].z > 0 else -h[1]
                if nr.z < 0.77:
                    nr.z = 0
                    nr = nr.normalized() * 0.638 + Vector((0, 0, 0.77))
                g = Vector((0, 0, 1)).rotation_difference(nr) @ g
            lejos.setdefault((math.floor(x / LEJOS_ZONA), math.floor(y / LEJOS_ZONA)), []).append((me, np.array(g.to_matrix(), np.float32) * s, (x, y, z)))
            al, an = O["dim"][1] * s, max(O["dim"][0], O["dim"][2]) * s
            SOMBRAS.append(("copa", x, y, 0.62 * al, 0.42 * an, 0.36 * al, 0.85, 0.15) if al > 2.4 else ("mata", x, y, 0.45 * an))
            n += 1
            continue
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
                ob.rotation_euler = (Quaternion((0, 0, 1), giro) @ Quaternion((0, 1, 0), -pend)).to_euler() if pend else (0, 0, giro)
            ob.scale = (s, s, s)
            col.objects.link(ob)
            if q:
                _oculta(ob)
                nc += 1
            else:
                ob["rbr_tipo"] = "objeto"
        dx, alto, dy = O["dim"]
        an, al, c = max(dx, dy) * s, alto * s, O["colision"]
        if O.get("sombras") is not None:
            cg, sg = math.cos(giro), math.sin(giro)
            for q in O["sombras"]:
                px, py = x + (q[1] * cg - q[2] * sg) * s, y + (q[1] * sg + q[2] * cg) * s
                if q[0] == "copa":
                    SOMBRAS.append(("copa", px, py, q[3] * s, q[4] * s, q[5] * s, q[6], 0))
                else:
                    SOMBRAS.append(("caja", px, py, q[3] * s, q[4] * s, q[6] * s, giro, q[5] * s, q[7]))
        elif c == "arbol":
            SOMBRAS.append(("copa", x, y, 0.62 * al, 0.42 * an, 0.36 * al, 0.85, max(0.08, O["radio"] * s)))
        elif c in ("arbusto", "roca"):
            SOMBRAS.append(("copa", x, y, 0.42 * al, 0.42 * an, 0.45 * al, 1.0 if c == "roca" else 0.85, 0))
        elif c == "ninguna" and al < 0.15:
            pass    # hojas y piedritas: casi al ras, sin sombra propia
        elif c == "ninguna" and al < 2.5:
            SOMBRAS.append(("mata", x, y, 0.5 * an))
        elif c != "poste":
            SOMBRAS.append(("caja", x, y, dx * s * 0.9, dy * s * 0.9, al * 0.75, giro))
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
    _mallas_lejos(lejos, col)
    print("Objetos del editor: %d (%d modelos), %d colisiones" % (n, len(modelos), nc))


def _material_agua(nombre, arboles, vel):
    """WATER_OBJECT: dos texturas que se desplazan, transparencia por vértice y brillo del sol. arboles = (t1, t2 o None, brillo).
    Con dos texturas la opacidad por vértice mezcla la segunda; con una sola, apaga la capa."""
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    sh = nt.nodes.new("ShaderNodeRBR")
    sh.mesh_type = "WATER_OBJECT"
    ent = {s.name: s for s in sh.inputs}
    u = nt.nodes.new("ShaderNodeUVMap")
    u.uv_map = "UVMap"
    u.location = (-950, 0)
    # el brillo acompaña a la primera textura. En el juego la corriente solo se mueve si hay textura de brillo
    for k, (t, clave) in enumerate(zip(arboles, ("Texture 1", "Texture 2", "Specular Texture"))):
        if t is None:
            continue
        tx = nt.nodes.new("ShaderNodeRBRTexture")
        tx.name = "RBR " + clave
        tx.node_tree = t
        tx.location = (-450, -330 * k)
        v = vel[0 if k == 2 else k]
        if any(v):
            uv = nt.nodes.new("ShaderNodeUVVelocity")
            uv.location = (-700, -330 * k)
            # v crece aguas abajo: para que el dibujo baje, la coordenada tiene que retroceder
            uv.inputs["UV Velocity"].default_value = (v[0], -v[1], 0.0)
            nt.links.new(u.outputs["UV"], uv.inputs["UV"])
            nt.links.new(uv.outputs["UV"], tx.inputs["UV"])
        else:
            nt.links.new(u.outputs["UV"], tx.inputs["UV"])
        nt.links.new(tx.outputs["RBR Texture Color"], ent[clave])
        if clave + " Alpha" in ent:
            nt.links.new(tx.outputs["RBR Texture Alpha"], ent[clave + " Alpha"])
    at = nt.nodes.new("ShaderNodeAttribute")
    at.attribute_type = "GEOMETRY"
    at.attribute_name = "agua"
    at.location = (-450, -1000)
    nt.links.new(at.outputs["Color"], ent["Color"])
    nt.links.new(at.outputs["Alpha"], ent["Alpha/Blend"] if "Alpha/Blend" in ent else ent["Blend"])
    ent["Specular Strength"].default_value = 0.7
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (350, 0)
    nt.links.new(sh.outputs["Surface"], out.inputs["Surface"])
    return m


def _malla_agua(nombre, M, mat, col, corte=0):
    """Malla con color y opacidad por vértice. corte: caras por pedazo, para que el juego dibuje solo lo que se ve."""
    V = np.array(M["v"], np.float32).reshape(-1, 3)
    U = np.array(M["uv"], np.float32).reshape(-1, 2)
    C = np.array(M["c"], np.float32).reshape(-1, 4)
    F = np.array(M["f"], np.int64).reshape(-1, 4)
    # caras hacia arriba
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    ab, ac = b - a, c - a
    inv = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0] < 0
    F[inv] = F[inv][:, ::-1]
    for k in range(0, len(F), corte or len(F)):
        q = F[k:k + (corte or len(F))]
        us, qi = np.unique(q, return_inverse=True)
        qi = qi.reshape(-1, 4)
        o = V[us].mean(0)
        me = bpy.data.meshes.new(nombre)
        me.from_pydata((V[us] - o).tolist(), [], qi.tolist())
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", U[us][qi.ravel()].ravel())
        me.color_attributes.new(name="agua", type="FLOAT_COLOR", domain="CORNER").data.foreach_set("color", C[us][qi.ravel()].ravel())
        me.materials.append(mat)
        me.update()
        ob = bpy.data.objects.new(nombre, me)
        ob.location = o.tolist()
        ob["rbr_tipo"] = "agua"
        col.objects.link(ob)


def construir_rios(d, J, col):
    """Agua de los ríos del editor 3D. El cauce y el lecho ya vienen en el terreno; las piedras, con los objetos."""
    if not J.get("rios") or np is None:
        return
    rbr = _rbr_modulo("shaders.texture") is not None
    arb, sal = {}, 0

    def tex(f, formato):
        if f not in arb:
            n = os.path.splitext(os.path.basename(f))[0]
            arb[f] = _arbol_textura(n, _imagen(d, f, n), formato=formato)
        return arb[f]
    for i, R in enumerate(J["rios"]):
        T = R["tex"]
        if not rbr:
            m = bpy.data.materials.new("agua_%d" % i)
            m.use_nodes = True
            p = m.node_tree.nodes["Principled BSDF"]
            p.inputs["Base Color"].default_value = (0.08, 0.14, 0.12, 1)
            p.inputs["Roughness"].default_value = 0.08
            p.inputs["Alpha"].default_value = 0.75
            _malla_agua("rio_%d" % i, R["agua"], m, col)
            continue
        a, b, s = tex(T["a"], "DXT5"), tex(T["b"], "DXT5"), tex(T["brillo"], "DXT1")
        _malla_agua("rio_%d" % i, R["agua"], _material_agua("rbr_agua_%d" % i, (a, b, s), R["vel"]), col, 800)
        if R.get("espuma"):
            _malla_agua("rio_espuma_%d" % i, R["espuma"], _material_agua("rbr_espuma_%d" % i, (tex(T["rapido"], "DXT5"), None, s), R["velE"]), col, 800)
        if R.get("estela"):
            _malla_agua("rio_estela_%d" % i, R["estela"], _material_agua("rbr_estela_%d" % i, (tex(T["estela"], "DXT5"), None, s), ((0, 0), (0, 0))), col, 400)
        # vados: cuadros que hacen salpicar al auto (el juego admite 512 en total)
        q = R.get("vados") or []
        q = q[:max(0, 400 - sal)]
        if q:
            me = bpy.data.meshes.new("salpica_%d" % i)
            me.from_pydata([tuple(p) for c in q for p in c], [], [tuple(range(k * 4, k * 4 + 4)) for k in range(len(q))])
            me.update()
            if len(me.polygons) and me.polygons[0].normal.z < 0:
                me.flip_normals()
            if hasattr(me, "rbr_mesh_settings"):
                me.rbr_mesh_settings.mesh_type = "WATER_SPLASH"
                me.rbr_mesh_settings.water_splash_weather = "ALL_WEATHERS"
                ob = bpy.data.objects.new(me.name, me)
                col.objects.link(ob)
                _oculta(ob)
                sal += len(q)
    print("Ríos: %d, con %d cuadros de salpicadura" % (len(J["rios"]), sal))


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
        # "NEAR" se dejaba de dibujar a los 600 m: los cerros se cortaban
        sh.geom_block_type = "ANY"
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


def _distancia_visible(dl, cs, vis):
    """Distancia de dibujo del juego: la lleva la driveline. Si no se toca queda en 300 m y los cerros aparecen cortados."""
    import sys
    try:
        f = next(m.fixup_driveline_obj for k, m in list(sys.modules.items()) if "rbr_track_exporter" in k and hasattr(m, "fixup_driveline_obj"))
        f(dl)
        z = next(o for o in dl.children if o.type == "EMPTY" and o.empty_display_type == "CIRCLE")
        cs.render_distance_scale = max(1.0, vis / 1000.0)
        z.empty_display_size = vis / cs.render_distance_scale
        print("Distancia de dibujo: %.0f m" % (z.empty_display_size * cs.render_distance_scale))
    except Exception as e:
        FALLAS.append("distancia de dibujo: %r" % e)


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
        _distancia_visible(dl, cs, float(CIELO["vis"]))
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
            nie, vis = CIELO["nie"], float(CIELO["vis"])
            if nie in ("media", "densa"):
                k = {"morning": 1.0, "noon": 1.15, "evening": 0.9, "overcast": 0.75}[nombre]
                f0, f1 = [x * k for x in {"media": (100, 1300), "densa": (5, 450)}[nie]]
            elif nie == "medida":
                f0, f1 = float(CIELO["ini"]), float(CIELO["fin"])
            # la neblina tapa todo antes de la distancia de dibujo: así no se ve el corte de los cerros
            f1 = min(f1, 0.97 * vis)
            f0 = min(f0, 0.6 * f1)
            st.use_fog = nie != "no"
            st.fog_color = {"azul": (0.60, 0.72, 0.87), "gris": (0.68, 0.70, 0.72), "calida": (0.80, 0.71, 0.60)}.get(CIELO["tono"], col_f)
            st.fog_start = min(1000.0, f0)
            st.fog_end = min(10000.0, f1)
            try:
                st.cloud_name = NUBES.get(CIELO["nub"], NUBES["auto"])[("morning", "noon", "evening", "overcast").index(nombre)]
            except Exception as e:
                print("Nubes: no se pudo elegir el cielo de %s: %r" % (nombre, e))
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
    CIELO.update({k: v for k, v in (J.get("cielo") or {}).items() if k in CIELO})
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    col = bpy.data.collections.new("Tramo_" + J["name"])
    bpy.context.scene.collection.children.link(col)
    mat = material_suelo(d, J)
    bloques = construir_terreno(d, J, col, mat)
    camino = construir_camino(d, J, col, mat)
    try:
        relieve_fino(d, J, bloques)
    except Exception as e:
        FALLAS.append("relieve procedural: %r" % e)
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
    else:
        try:
            construir_ramales(d, J, col)
        except Exception as e:
            import traceback
            traceback.print_exc()
            FALLAS.append("cruces de asfalto: %r" % e)
    for paso, fn in (("texturas", lambda: aplicar_texturas(d, J, bloques, camino, piedras, fino)), ("objetos", lambda: construir_objetos(d, J, col)), ("ríos", lambda: construir_rios(d, J, col))):
        try:
            fn()
        except Exception as e:
            import traceback
            traceback.print_exc()
            FALLAS.append("%s: %r" % (paso, e))
    sol = bpy.data.objects.new("Sol", bpy.data.lights.new("Sol", "SUN"))
    sol.rotation_euler = (math.radians(50), 0.0, math.radians(120))
    col.objects.link(sol)
    bpy.context.view_layer.update()
    if fino:
        try:
            hornear_luz(d, J, bloques, camino, sol)
        except Exception as e:
            import traceback
            traceback.print_exc()
            FALLAS.append("luz horneada: %r" % e)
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
