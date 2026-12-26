#!/usr/bin/env python3
"""Rocas livianas con textura y luz horneadas (Cycles) desde un modelo denso con roca escaneada de ambientCG.
Uso: rocas.py <carpeta ambientcg> <salida rocas.json> [--px 1024]"""
import sys, os, glob, math, json, base64, io, tempfile
import numpy as np
import bpy
from mathutils import Vector, noise
from PIL import Image
ACG, SAL = sys.argv[1:3]
PX = int(sys.argv[sys.argv.index("--px") + 1]) if "--px" in sys.argv else 1024
# id, nombre, textura, tamaño (m), proporciones, semilla, cortes, capas, tono, musgo, trozos
L = [("v_roca", "Roca", ["Rock038", "Rock045"], 1.9, (1.1, .85, .72), 3, 9, 0, (1.12, 1.03, .95), .0, 1),
     ("v_roca_liquen", "Roca con musgo", ["Rock046S", "Rock045"], 1.7, (1, 1, .8), 8, 6, 0, (1.05, 1.08, 1.0), .55, 1),
     ("v_roca_roja", "Roca rojiza", ["Rock029", "Rock045"], 2.0, (1.25, .85, .7), 13, 11, 0, (1.0, 1.0, 1.0), 0, 1),
     ("v_laja", "Laja", ["Rock051", "Rock045"], 2.2, (1.3, 1.0, .5), 21, 7, 1, (1.05, 1.0, .95), .15, 1),
     ("v_grupo_rocas", "Grupo de rocas", ["Rock038", "Rock045"], 1.6, (1, .9, .75), 34, 8, 0, (1.05, 1.0, .95), .2, 6)]
rojo45 = (1.75, 1.0, .72)


def forma(r, prop, cortes, capas, rad):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=1)
    o = bpy.context.object
    V = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", V); V = V.reshape(-1, 3)
    s = Vector(r.uniform(-50, 50, 3).tolist())
    # planos de fractura
    for _ in range(cortes):
        n = r.normal(0, 1, 3); n[2] = abs(n[2]) * .8 if r.random() < .7 else n[2]; n /= np.linalg.norm(n)
        q = r.uniform(.62, .88); d = V @ n - q
        V -= np.where(d > 0, d * .93, 0)[:, None] * n
    if capas:
        z = V[:, 2] * 9; V[:, 2] = V[:, 2] * .72 + (np.floor(z) + np.clip((z - np.floor(z)) * 3.2 - 1.1, 0, 1)) / 9 * .28
        k = np.sin(np.floor(z) * 12.9) * .055; V[:, :2] *= (1 + k)[:, None]
    f = np.array([noise.fractal(Vector((v * 1.6).tolist()) + s, .8, 2.1, 6) * .085 + noise.ridged_multi_fractal(Vector((v * 3.4).tolist()) + s, 1., 2.1, 4, 1, 2) * -.014 for v in V])
    V *= (1 + f)[:, None]
    V *= np.array(prop) * rad
    o.data.vertices.foreach_set("co", V.astype(np.float32).ravel()); o.data.update()
    return o


def mat_roca(m, tono, musgo, rad):
    mt = bpy.data.materials.new("r"); mt.use_nodes = True; nt = mt.node_tree; nt.nodes.clear(); N, K = nt.nodes.new, nt.links.new
    tc, mp = N("ShaderNodeTexCoord"), N("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (.62,) * 3; K(tc.outputs["Object"], mp.inputs[0])
    def im(q, nc):
        t = N("ShaderNodeTexImage"); t.image = bpy.data.images.load(glob.glob(os.path.join(ACG, m, "*_%s.jpg" % q))[0]); t.projection = "BOX"; t.projection_blend = .3
        if nc: t.image.colorspace_settings.name = "Non-Color"
        K(mp.outputs[0], t.inputs[0]); return t
    c, h = im("Color", 0), im("Displacement", 1)
    mu = N("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1; mu.inputs[7].default_value = (*tono, 1); mu.clamp_result = False
    K(c.outputs[0], mu.inputs[6]); col = mu.outputs[2]
    bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value = .9; bp.inputs["Distance"].default_value = .06; K(h.outputs[0], bp.inputs["Height"])
    if musgo:
        ge, sx, nz, ma, cl = N("ShaderNodeNewGeometry"), N("ShaderNodeSeparateXYZ"), N("ShaderNodeTexNoise"), N("ShaderNodeMath"), N("ShaderNodeMapRange")
        nz.inputs["Scale"].default_value = 3.2; nz.inputs["Detail"].default_value = 9; K(tc.outputs["Object"], nz.inputs["Vector"])
        K(ge.outputs["Normal"], sx.inputs[0]); ma.operation = "MULTIPLY_ADD"; ma.inputs[1].default_value = .55; K(sx.outputs[2], ma.inputs[0]); K(nz.outputs[0], ma.inputs[2])
        cl.inputs[1].default_value = 1.12 - musgo * .45; cl.inputs[2].default_value = cl.inputs[1].default_value + .13; K(ma.outputs[0], cl.inputs[0])
        g = N("ShaderNodeTexImage"); g.image = bpy.data.images.load(glob.glob(os.path.join(ACG, "Grass001", "*_Color.jpg"))[0]); g.projection = "BOX"; g.projection_blend = .3
        mp2 = N("ShaderNodeMapping"); mp2.inputs["Scale"].default_value = (1.6,) * 3; K(tc.outputs["Object"], mp2.inputs[0]); K(mp2.outputs[0], g.inputs[0])
        g2 = N("ShaderNodeMix"); g2.data_type = "RGBA"; g2.blend_type = "MULTIPLY"; g2.inputs[0].default_value = 1; g2.inputs[7].default_value = (1.0, .70, .32, 1); g2.clamp_result = False; K(g.outputs[0], g2.inputs[6])
        mx = N("ShaderNodeMix"); mx.data_type = "RGBA"; K(cl.outputs[0], mx.inputs[0]); K(col, mx.inputs[6]); K(g2.outputs[2], mx.inputs[7]); col = mx.outputs[2]
    d, o = N("ShaderNodeBsdfDiffuse"), N("ShaderNodeOutputMaterial"); K(col, d.inputs[0]); K(bp.outputs[0], d.inputs["Normal"]); K(d.outputs[0], o.inputs[0])
    return mt


R = {"tex": {}, "obj": []}
for ident, nombre, tx, rad, prop, sem, cortes, capas, tono, musgo, trozos in L:
    m = next(t for t in tx if os.path.isdir(os.path.join(ACG, t)))
    if m == "Rock045" and "roja" in ident: tono = rojo45
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S = bpy.context.scene; S.render.engine = "CYCLES"; S.cycles.samples = 40; S.cycles.max_bounces = 3
    w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.84, .92, 1, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .8
    l = bpy.data.lights.new("s", "SUN"); l.energy = 2.6; l.angle = .5; l.color = (1, .95, .87); lo = bpy.data.objects.new("s", l); S.collection.objects.link(lo); lo.rotation_euler = Vector((.35, -.25, .9)).to_track_quat("Z", "Y").to_euler()
    r = np.random.default_rng(sem); mt = mat_roca(m, tono, musgo, rad); A = []
    for q in range(trozos):
        e = rad / 2 * (1 if q == 0 else r.uniform(.22, .62)); o = forma(r, prop, cortes, capas, e); o.data.materials.append(mt)
        a = q * 2.4 + r.uniform(-.4, .4); dd = 0 if q == 0 else rad * .42 + e * r.uniform(.5, 1.0)
        o.rotation_euler = (r.normal(0, .15), r.normal(0, .15), r.uniform(0, 6.28)); o.location = (math.cos(a) * dd, math.sin(a) * dd, e * prop[2] * (.62 if q == 0 else .5))
        A.append(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in A: o.select_set(True)
    bpy.context.view_layer.objects.active = A[0]; bpy.ops.object.join(); alto = bpy.context.object; bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); bpy.ops.object.shade_smooth()
    bajo = alto.copy(); bajo.data = alto.data.copy(); S.collection.objects.link(bajo); bajo.data.materials.clear()
    bpy.ops.object.select_all(action="DESELECT"); bajo.select_set(True); bpy.context.view_layer.objects.active = bajo
    md = bajo.modifiers.new("d", "DECIMATE"); md.ratio = (300 if trozos == 1 else 560) / len(bajo.data.polygons); bpy.ops.object.modifier_apply(modifier="d")
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=1.25, island_margin=.012); bpy.ops.object.mode_set(mode="OBJECT")
    p = bpy.data.meshes.new("p"); p.from_pydata([(-20, -20, 0), (20, -20, 0), (20, 20, 0), (-20, 20, 0)], [], [(0, 1, 2, 3)]); po = bpy.data.objects.new("p", p); S.collection.objects.link(po); g = bpy.data.materials.new("g"); g.use_nodes = True; g.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.12, .11, .06, 1); p.materials.append(g)
    img = bpy.data.images.new("b", PX, PX); mb = bpy.data.materials.new("b"); mb.use_nodes = True; t = mb.node_tree.nodes.new("ShaderNodeTexImage"); t.image = img; mb.node_tree.nodes.active = t; bajo.data.materials.append(mb)
    bajo.visible_shadow = bajo.visible_diffuse = False
    bpy.ops.object.select_all(action="DESELECT"); alto.select_set(True); bajo.select_set(True); bpy.context.view_layer.objects.active = bajo
    S.render.bake.use_selected_to_active = True; S.render.bake.cage_extrusion = .12 * rad / 2; S.render.bake.max_ray_distance = .3 * rad; S.render.bake.margin = 24
    bpy.ops.object.bake(type="COMBINED")
    a = np.empty(PX * PX * 4, np.float32); img.pixels.foreach_get(a); a = a.reshape(PX, PX, 4)[::-1, :, :3]
    # debajo del piso queda negro: se aclara para la parte enterrada
    if not img.is_float: pass
    b = io.BytesIO(); Image.fromarray((a.clip(0, 1) * 255).astype(np.uint8)).save(b, "WEBP", quality=84, method=6); k = "r_" + ident; R["tex"][k] = base64.b64encode(b.getvalue()).decode()
    me = bajo.data; me.calc_loop_triangles(); uv = me.uv_layers.active.data; V, I, H = [], [], {}
    for tr in me.loop_triangles:
        for li, vi in zip(tr.loops, tr.vertices):
            c = me.vertices[vi].co; n = me.corner_normals[li].vector; q = uv[li].uv; key = (vi, round(q[0], 5), round(q[1], 5))
            if key not in H: H[key] = len(V); V.append((c.x, c.z, -c.y, n.x, n.z, -n.y, q[0], q[1], 1.))
            I.append(H[key])
    F = np.array(V, "<f4"); I = np.array(I, "<u2"); mn, mx = F[:, :3].min(0), F[:, :3].max(0)
    R["obj"].append(dict(id=ident, nombre=nombre, cat="rocas", col="roca", radio=.3, suelo=1, dim=[float(round(q, 3)) for q in (mx[0] - mn[0], mx[1], mx[2] - mn[2])], mats=[dict(t=k, alfa=0)], partes=[[len(F), len(I)]], geo=base64.b64encode(F.tobytes() + I.tobytes() + (b"\0\0" if len(I) % 2 else b"")).decode()))
    print("##", nombre, m, len(I) // 3, "tri", len(b.getvalue()) // 1024, "KB", a.mean((0, 1)), flush=True)
json.dump(R, open(SAL, "w"), ensure_ascii=False)
