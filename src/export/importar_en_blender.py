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
            for j in range(hh - 1):
                for i in range(w - 1):
                    a = j * w + i
                    faces.append((a, a + w, a + w + 1, a + 1))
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
    nombre = J.get("treesFile")
    if not nombre:
        return []
    from mathutils import Vector
    import numpy as np
    B = J["bounds"]
    bv = _bvh_suelo(col)
    alturas = {0: 12.0, 1: 9.0, 2: 10.0, 3: 2.0}
    celdas = {}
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
        if hasattr(ob, "rbr_object_settings"):  # solo con el addon instalado
            cp = ob.rbr_object_settings.collision_physics
            cp.physics = "BUSH" if arbusto else "TREE"
            cp.size = "MEDIUM"
        objs.append(ob)
    print("Arboles reales: %d objetos, %d arboles/arbustos" % (len(objs), sum(len(v) for v in celdas.values())))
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
    nombre = J.get("rocksFile")
    if not nombre or not os.path.exists(os.path.join(d, nombre)):
        return None
    t = (1.0 + math.sqrt(5.0)) / 2.0
    base = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
            (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    nrm = math.sqrt(1 + t * t)
    base = [(a / nrm, b / nrm, c / nrm) for a, b, c in base]
    tri = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
           (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10),
           (8, 6, 7), (9, 8, 1)]
    verts, faces = [], []
    with open(os.path.join(d, nombre), "r", encoding="utf-8") as f:
        next(f, None)
        for linea in f:
            p = linea.strip().split(",")
            if len(p) < 8:
                continue
            x, y, z, s, giro, apl, hund, var = float(p[0]), float(p[1]), float(p[2]), float(p[3]), float(p[4]), float(p[5]), float(p[6]), int(float(p[7]))
            k = len(verts)
            cg, sg = math.cos(giro), math.sin(giro)
            for i, (a, b, c) in enumerate(base):
                r = s * (0.78 + 0.34 * (((i * 7 + var * 13 + 5) * 2654435761) % 1000) / 1000.0)
                lx, ly, lz = a * r, b * r * 0.85, c * r * apl
                verts.append((x + lx * cg - ly * sg, y + lx * sg + ly * cg, z + lz + s * apl * (0.5 - hund) * 0.6))
            for a, b, c in tri:
                faces.append((k + a, k + b, k + c))
    if not verts:
        return None
    me = bpy.data.meshes.new("piedras")
    me.from_pydata(verts, [], faces)
    ob = crear_objeto("piedras", me, col, mat, suave=False)
    asignar_uv(me, J)
    ob["rbr_tipo"] = "piedras"
    print("Piedras:", len(faces) // 20)
    return ob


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
        st = bpy.context.scene.rbr_scene_settings
        # los de este tramo (si ya habia otro importado, Blender los renombra con .001)
        propios = bloques[0].users_collection[0].objects
        st.driveline = next(o for o in propios if o.name.startswith("Driveline"))
        st.car_location = next(o for o in propios if o.name.startswith("CarLocation"))
        st.track_name = J["name"][:40]
        st.surface = "GRAVEL"
        print("Addon RBR configurado: material RBR, Driveline y CarLocation asignados. Falta elegir Track ID y carpeta de exportación.")
        return True
    except Exception as e:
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
        bloques = [o for o in bpy.data.objects if o.name.startswith("GeomBlock")]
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
        idx = np.arange(NC * 16) * w // (NC * 16)
        c2 = cls[np.ix_(idx, idx)].reshape(NC, 16, NC, 16).transpose(0, 2, 1, 3).reshape(NC, NC, 256)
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
            col_f, f0, f1 = {"morning": ((0.80, 0.84, 0.90), 120, 900), "noon": ((0.78, 0.84, 0.92), 200, 1200),
                             "evening": ((0.92, 0.78, 0.65), 100, 800), "overcast": ((0.72, 0.74, 0.77), 60, 600)}[nombre]
            st.use_fog = True
            st.fog_color = col_f
            st.fog_start = f0
            st.fog_end = f1
        S.active_tint_set = "MORNING"
        print("Extras RBR: eventos, %d notas del copiloto, brake wall, zona de registro, 4 climas, seco/húmedo/mojado." % n)
        return True
    except Exception as e:
        import traceback
        traceback.print_exc()
        print("No se pudieron configurar los extras RBR:", repr(e))
        return False


def main():
    d = carpeta()
    J = cargar_json(d, "stage.json")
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
        print('Material de arboles no asignado:', repr(e))
    piedras = construir_piedras(d, J, col, mat)
    configurar_rbr(J, bloques, camino, mat.node_tree.nodes["Image Texture"].image if mat.node_tree.nodes.get("Image Texture") else None, (piedras,))
    configurar_superficies(d, J, camino)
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
