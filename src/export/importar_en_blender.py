# -*- coding: utf-8 -*-
"""
Importa en Blender el tramo exportado por el simulador de rally.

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


def construir_marcadores(J, col):
    C = J["carLocation"]
    e = bpy.data.objects.new("CarLocation", None)
    e.empty_display_type = "ARROWS"
    e.empty_display_size = 2.0
    e.location = tuple(C["pos"])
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


def construir_arboles(d, J, col):
    nombre = J.get("treesFile")
    if not nombre:
        return None
    verts, faces = [], []
    alturas = {0: 12.0, 1: 9.0, 2: 10.0, 3: 2.0}
    with open(os.path.join(d, nombre), "r", encoding="utf-8") as f:
        next(f, None)
        for linea in f:
            p = linea.strip().split(",")
            if len(p) < 5:
                continue
            x, y, z, s, kind = float(p[0]), float(p[1]), float(p[2]), float(p[3]), int(float(p[4]))
            hh = alturas.get(kind, 8.0) * s
            r = hh * 0.22
            k = len(verts)
            for a in range(6):
                t = a * math.pi / 3.0
                verts.append((x + r * math.cos(t), y + r * math.sin(t), z))
            verts.append((x, y, z + hh))
            for a in range(6):
                faces.append((k + a, k + (a + 1) % 6, k + 6))
    if not verts:
        return None
    me = bpy.data.meshes.new("arboles_marcador")
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new("arboles_marcador", me)
    col.objects.link(ob)
    ob["rbr_tipo"] = "arboles_referencia"
    return ob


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
        st.driveline = bpy.data.objects["Driveline"]
        st.car_location = bpy.data.objects["CarLocation"]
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
    construir_arboles(d, J, col)
    piedras = construir_piedras(d, J, col, mat)
    configurar_rbr(J, bloques, camino, mat.node_tree.nodes["Image Texture"].image if mat.node_tree.nodes.get("Image Texture") else None, (piedras,))
    configurar_superficies(d, J, camino)
    sol = bpy.data.objects.new("Sol", bpy.data.lights.new("Sol", "SUN"))
    sol.rotation_euler = (math.radians(50), 0.0, math.radians(120))
    col.objects.link(sol)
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
