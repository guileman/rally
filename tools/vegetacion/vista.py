#!/usr/bin/env python3
"""Vista previa sin iluminación (como lo dibuja RBR). vista.py <objetos.json> <salida.png> [ids separados por coma] [alto de cámara] [separación]
vista.py <objetos.json> --mini   agrega la miniatura a los objetos que no la tienen."""
import sys, json, base64, os, tempfile, math
import numpy as np, bpy
from mathutils import Vector
J = json.load(open(sys.argv[1])); out = sys.argv[2]
MINI = out == "--mini"
ids = sys.argv[3].split(",") if len(sys.argv) > 3 and sys.argv[3] else [o["id"] for o in J["obj"]]
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene; tmp = tempfile.mkdtemp(); mats = {}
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
X = 0; H = 0; OB = {}; sep = float(sys.argv[5]) if len(sys.argv) > 5 else .3
for O in J["obj"]:
    if O["id"] not in ids: continue
    b = base64.b64decode(O["geo"]); k = 0; w = max(O["dim"][0], O["dim"][2]); X += w / 2
    for (nv, ni), M in zip(O["partes"], O["mats"]):
        F = np.frombuffer(b, "<f4", nv * 9, k).reshape(-1, 9); k += nv * 36; I = np.frombuffer(b, "<u2", ni, k); k += ni * 2 + (2 if ni % 2 else 0)
        me = bpy.data.meshes.new("m"); q = I.reshape(-1, 3).astype(int)
        me.from_pydata([(a, -c, b_) for a, b_, c in F[:, :3].tolist()], [], q.tolist())
        me.uv_layers.new(name="u").data.foreach_set("uv", F[q.ravel(), 6:8].ravel())
        s = F[q.ravel(), 8] ** 2.2; c = np.stack([s, s, s, s * 0 + 1], 1).astype(np.float32)
        me.color_attributes.new("c", "FLOAT_COLOR", "CORNER").data.foreach_set("color", c.ravel()); me.materials.append(mat(M))
        ob = bpy.data.objects.new("o", me); ob.location = (0 if MINI else X, 0, 0); S.collection.objects.link(ob); OB.setdefault(O["id"], []).append(ob)
    X += w / 2 + w * sep; H = max(H, O["dim"][1])
me = bpy.data.meshes.new("p"); me.from_pydata([(-500, -500, 0), (1000, -500, 0), (1000, 1000, 0), (-500, 1000, 0)], [], [(0, 1, 2, 3)]); g = bpy.data.materials.new("g"); g.use_nodes = True; nt = g.node_tree; nt.nodes.clear(); e = nt.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = (.16, .15, .07, 1); o = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(e.outputs[0], o.inputs[0]); me.materials.append(g); S.collection.objects.link(bpy.data.objects.new("p", me))
S.render.engine = "CYCLES"; S.cycles.samples = 12; S.cycles.use_denoising = False; S.cycles.transparent_max_bounces = 60; S.cycles.max_bounces = 0
S.view_settings.view_transform = "Standard"; w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.36, .52, .75, 1)
c = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", c); S.collection.objects.link(co); S.camera = co
W, Hp = 1800, int(min(1100, max(420, 1800 * (H * 1.35) / X))); S.render.resolution_x, S.render.resolution_y = W, Hp
c.angle = math.radians(38); D = X * 1.06 / 2 / math.tan(math.radians(19)); hc = float(sys.argv[4]) if len(sys.argv) > 4 else 1.7
co.location = (X / 2 - .1 * X * .0, -D, max(hc, H * .28)); co.rotation_euler = (Vector((X / 2, 0, H * .5)) - co.location).to_track_quat("-Z", "Y").to_euler()
if MINI:
    import cv2
    S.render.film_transparent = True; S.render.resolution_x = S.render.resolution_y = 256; S.render.image_settings.color_mode = "RGBA"; bpy.data.objects["p"].hide_render = True; c.type = "ORTHO"; c.clip_end = 500
    for O in J["obj"]:
        if O.get("thumb"): continue
        for k, L in OB.items():
            for o in L: o.hide_render = k != O["id"]
        a, h, b = O["dim"]; w = max(a, b); c.ortho_scale = max(w * .98, h) * 1.04; co.location = (0, -60, h / 2 + 12); co.rotation_euler = (Vector((0, 0, h / 2)) - co.location).to_track_quat("-Z", "Y").to_euler()
        f = os.path.join(tmp, "m.png"); S.render.filepath = f; bpy.ops.render.render(write_still=True)
        im = cv2.resize(cv2.imread(f, -1), (128, 128), interpolation=cv2.INTER_AREA); O["thumb"] = "data:image/webp;base64," + base64.b64encode(cv2.imencode(".webp", im, [cv2.IMWRITE_WEBP_QUALITY, 82])[1]).decode()
    json.dump(J, open(sys.argv[1], "w"), ensure_ascii=False); sys.exit()
S.render.filepath = out; bpy.ops.render.render(write_still=True)
