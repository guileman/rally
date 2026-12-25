# -*- coding: utf-8 -*-
"""Importa el tramo y lo exporta a Richard Burns Rally sin abrir Blender. Lo ejecuta EXPORTAR_A_RBR.bat.
Argumentos opcionales (después de --):  --id 1967   --maps "D:\\...\\Maps"   --si (no pregunta si hay que pisar)"""
import bpy
import json
import os
import re
import sys
import time
import traceback

AQUI = os.path.dirname(os.path.abspath(__file__))
INFORME = []


def decir(*a):
    t = " ".join(str(x) for x in a)
    INFORME.append(t)
    print("\n>> " + t, flush=True)


def terminar(cod):
    try:
        with open(os.path.join(AQUI, "informe_exportacion.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(INFORME) + "\n")
    except OSError:
        pass
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(cod)


def argumento(nombre, args):
    return args[args.index(nombre) + 1] if nombre in args and args.index(nombre) + 1 < len(args) else None


def preguntar(t):
    try:
        return input("\n?? " + t + " ").strip()
    except EOFError:
        return ""


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    with open(os.path.join(AQUI, "stage.json"), encoding="utf-8") as f:
        J = json.load(f)
    clave = next((k for k in bpy.context.preferences.addons.keys() if k.split(".")[-1] == "rbr_track_exporter"), None)
    if clave is None:
        decir("Falta el addon RBR Track Exporter en este Blender. Instalalo y activalo en Preferencias > Complementos.")
        terminar(1)
    prefs = bpy.context.preferences.addons[clave].preferences

    # ---- carpeta Maps del juego
    maps = argumento("--maps", args)
    if not maps:
        cand = [bpy.path.abspath(x.directory) for x in prefs.export_directories if x.directory]
        cand = [c for c in cand if os.path.basename(os.path.normpath(c)).lower() == "maps" and os.path.isdir(c)]
        maps = cand[0] if cand else preguntar("No encontré la carpeta Maps en el addon. Pegá la ruta (…\\Maps):").strip('"')
    if not maps or not os.path.isdir(maps):
        decir("No existe la carpeta Maps:", maps or "(vacía)")
        terminar(1)

    # ---- Track ID
    tid = argumento("--id", args) or J.get("trackId") or preguntar("Track ID (número del tramo en RBR, por ejemplo 1967):")
    while not re.fullmatch(r"[1-9]\d{0,3}", str(tid)):
        decir("Track ID no válido:", tid or "(vacío)", "- tiene que ser de 1 a 9999; con 0 el juego se cierra al largar.")
        tid = preguntar("Track ID:")
        if not tid:
            terminar(1)
    tid = int(tid)
    hay = os.listdir(maps)

    def ajenos(n):
        return [x for x in hay if re.match(r"%d-" % n, x) and x.lower() != ("%d-%s" % (n, J["name"][:40])).lower()] + [x for x in hay if re.match(r"track-%d_" % n, x, re.I)][:1]

    if ajenos(tid):
        decir("El Track ID %d ya lo usa otro tramo: %s." % (tid, ", ".join(ajenos(tid))))
        if argumento("--id", args):
            terminar(1)
        while ajenos(tid):
            tid = tid + 1 if tid < 9999 else 5001
        decir("Uso el siguiente libre:", tid)
    propia = "%d-%s" % (tid, J["name"][:40])
    decir("Tramo:", J["name"], "| Track ID:", tid, "| Maps:", maps)
    if os.path.isdir(os.path.join(maps, propia)) and "--si" not in args:
        if preguntar("Ya existe %s. ¿Lo reemplazo? (s/n)" % propia).lower() not in ("s", "si", "sí", "y"):
            decir("Cancelado: no se cambió nada.")
            terminar(1)

    # ---- escena limpia e importación
    t0 = time.time()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    ruta = os.path.join(AQUI, "importar_en_blender.py")
    with open(ruta, encoding="utf-8") as f:
        src = f.read()
    g = {"__name__": "__main__", "__file__": ruta, "RBR_ESTRICTO": True}
    exec(compile(src, ruta, "exec"), g)
    fallas = g.get("FALLAS") or []
    for x in fallas:
        decir("AVISO:", x)
    decir("Importado en %.0f s" % (time.time() - t0))

    # ---- exportación
    S = bpy.context.scene.rbr_scene_settings
    d = prefs.export_directories.add()
    d.name = "RBR_TE_auto"
    d.directory = maps
    S.track_id = tid
    S.export_to = d.name
    t1 = time.time()
    r = bpy.ops.rbr.export_track()
    prefs.export_directories.remove(len(prefs.export_directories) - 1)
    if "FINISHED" not in r:
        decir("El addon no terminó la exportación:", r)
        terminar(1)
    dst = os.path.join(maps, propia)
    lbs = [x for x in (os.listdir(dst) if os.path.isdir(dst) else []) if x.lower().endswith(".lbs") and os.path.getmtime(os.path.join(dst, x)) >= t1 - 2]
    if not lbs:
        decir("La exportación terminó pero no encuentro los archivos en", dst)
        terminar(1)
    try:
        S.export_to = ""
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(AQUI, "tramo.blend"), compress=True, check_existing=False)
        decir("Escena guardada en tramo.blend, por si querés retocarla.")
    except Exception as e:
        decir("No se pudo guardar tramo.blend:", e)
    decir("Exportado a", dst, "en %.0f s (%d climas)." % (time.time() - t1, len(lbs)))
    terminar(0)


try:
    main()
except SystemExit:
    raise
except BaseException:
    traceback.print_exc()
    decir("ERROR:", traceback.format_exc().strip().splitlines()[-1])
    terminar(1)
