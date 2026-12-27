#!/usr/bin/env python3
"""Láminas para aprobar: cada objeto como lo dibuja RBR (sin luz propia), apoyado en ripio y con su sombra.
ficha.py <carpeta ambientcg> <objetos.json> <salida.png> <id> [ángulo] [silueta 1.8 m: 0/1]"""
import sys, json, base64, os, glob, tempfile, math
import numpy as np, bpy
from mathutils import Vector
ACG, JS, OUT, ID = sys.argv[1:5]; ANG = math.radians(float(sys.argv[5])) if len(sys.argv) > 5 else math.radians(28)
J = json.load(open(JS)); O = next(o for o in J["obj"] if o["id"] == ID); T = tempfile.mkdtemp()
bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene
b = base64.b64decode(O["geo"]); k = 0
for (nv, ni), M in zip(O["partes"], O["mats"]):
    F = np.frombuffer(b, "<f4", nv * 9, k).reshape(-1, 9); k += nv * 36; I = np.frombuffer(b, "<u2", ni, k).reshape(-1, 3).astype(int); k += ni * 2 + (2 if ni % 2 else 0)
    me = bpy.data.meshes.new("m"); me.from_pydata([(a, -c, z) for a, z, c in F[:, :3].tolist()], [], I.tolist()); me.uv_layers.new(name="u").data.foreach_set("uv", F[I.ravel(), 6:8].ravel()); s = F[I.ravel(), 8] ** 2.2; me.color_attributes.new("c", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.stack([s, s, s, s * 0 + 1], 1).astype(np.float32).ravel())
    f = os.path.join(T, M["t"] + ".webp"); open(f, "wb").write(base64.b64decode(J["tex"][M["t"]])); m = bpy.data.materials.new("m"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N, K = nt.nodes.new, nt.links.new
    t, v, mu, e, o = N("ShaderNodeTexImage"), N("ShaderNodeVertexColor"), N("ShaderNodeMix"), N("ShaderNodeEmission"), N("ShaderNodeOutputMaterial"); t.image = bpy.data.images.load(f); t.image.alpha_mode = "CHANNEL_PACKED"; v.layer_name = "c"; mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1
    K(t.outputs[0], mu.inputs[6]); K(v.outputs[0], mu.inputs[7]); K(mu.outputs[2], e.inputs[0])
    if M["alfa"]: g, x, tr = N("ShaderNodeMath"), N("ShaderNodeMixShader"), N("ShaderNodeBsdfTransparent"); g.operation = "GREATER_THAN"; g.inputs[1].default_value = .4; K(t.outputs[1], g.inputs[0]); K(g.outputs[0], x.inputs[0]); K(tr.outputs[0], x.inputs[1]); K(e.outputs[0], x.inputs[2]); K(x.outputs[0], o.inputs[0])
    else: K(e.outputs[0], o.inputs[0])
    me.materials.append(m); ob = bpy.data.objects.new("o", me); S.collection.objects.link(ob); ob.visible_diffuse = False
me = bpy.data.meshes.new("p"); me.from_pydata([(-200, -200, 0), (200, -200, 0), (200, 200, 0), (-200, 200, 0)], [], [(0, 1, 2, 3)]); m = bpy.data.materials.new("p"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); N, K = nt.nodes.new, nt.links.new
t, d, o, tc, mp = N("ShaderNodeTexImage"), N("ShaderNodeBsdfDiffuse"), N("ShaderNodeOutputMaterial"), N("ShaderNodeTexCoord"), N("ShaderNodeMapping"); t.image = bpy.data.images.load(glob.glob(os.path.join(ACG, "Gravel040", "*_Color.jpg"))[0]); mp.inputs["Scale"].default_value = (.5,) * 3; K(tc.outputs["Object"], mp.inputs[0]); K(mp.outputs[0], t.inputs[0]); K(t.outputs[0], d.inputs[0]); K(d.outputs[0], o.inputs[0]); me.materials.append(m); S.collection.objects.link(bpy.data.objects.new("p", me))
l = bpy.data.lights.new("s", "SUN"); l.energy = 2.4; l.angle = .06; o = bpy.data.objects.new("s", l); S.collection.objects.link(o); o.rotation_euler = Vector((.55, -.45, .75)).to_track_quat("Z", "Y").to_euler()
w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.42, .58, .80, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .8
S.render.engine = "CYCLES"; S.cycles.samples = 24; S.cycles.use_denoising = True; S.cycles.transparent_max_bounces = 40; S.view_settings.view_transform = "Standard"; S.render.resolution_x, S.render.resolution_y = 760, 500
a, h, p = O["dim"]; c = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", c); S.collection.objects.link(co); S.camera = co; c.angle = math.radians(36)
R = max(math.hypot(a * abs(math.cos(ANG)) + p * abs(math.sin(ANG)), 0) * .56, h * .82) * 1.12; D = R / math.tan(math.radians(18)); z = max(h * .5 + D * .16, min(1.6, h * 2))
co.location = (math.sin(ANG) * -D, -math.cos(ANG) * D, z); co.rotation_euler = (Vector((0, 0, h * .46)) - co.location).to_track_quat("-Z", "Y").to_euler(); S.render.filepath = OUT; bpy.ops.render.render(write_still=True)
