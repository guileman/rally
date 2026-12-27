"""Datos de uso de los objetos de rally: grupo en la biblioteca, hacia dónde miran y qué sombra dejan.
Coordenadas de sombra: x a lo largo, y en profundidad (y negativa = frente).
  ("caja", x, y, largo, ancho, z desde, z hasta, densidad) · ("copa", x, y, altura del centro, radio, medio alto, densidad)
mira: "frente" = al auto que viene · "camino" = hacia la pista. centrar: se pone en el medio del camino."""
import math
SENAL = [("caja", 0, 0, .8, .08, 1.15, 1.95, .95), ("caja", 0, 0, .56, .03, 0, 1.15, .25), ("caja", 0, .2, .55, .22, 0, .12, .8)]
ARCO = [("caja", -4.9, 0, 1.1, 1.05, 0, 4.2, .95), ("caja", 4.9, 0, 1.1, 1.05, 0, 4.2, .95), ("caja", 0, 0, 9.6, 1.0, 4.5, 5.5, .95)]
persona = lambda x, y: ("copa", x, y, .92, .25, .88, .9)
D = {
    "w_largada": dict(cat="largada", mira="frente", centrar=1, somb=ARCO, patas=[[-4.9, 0, .62, .6], [4.9, 0, .62, .6]]),
    "w_llegada": dict(cat="largada", mira="frente", centrar=1, somb=ARCO, patas=[[-4.9, 0, .62, .6], [4.9, 0, .62, .6]]),
    "w_carpa": dict(cat="largada", mira="camino", somb=[("caja", 0, 0, 3.1, 3.1, 1.85, 2.7, .95), ("caja", 0, 1.5, 3, .05, 0, 2.1, .95), ("caja", 0, -.75, 1.8, .7, .7, .76, .7)]),
    "w_cinta": dict(cat="borde", linea=5, somb=[]),
    "w_valla": dict(cat="borde", linea=2.26, somb=[("caja", 0, 0, 2.27, .04, .1, 1.09, .4)]),
    "w_fardo_redondo": dict(cat="borde", sep=1.6, somb=[("caja", 0, 0, 1.25, 1.2, 0, 1.25, .95)]),
    "w_fardo_grande": dict(cat="borde", linea=2.25, somb=[("caja", 0, 0, 2.2, .9, 0, .85, .95)]),
    "w_fardos": dict(cat="borde", linea=3.12, somb=[("caja", 0, 0, 3.1, .46, 0, .38, .95), ("caja", 0, 0, 2.05, .46, .38, .75, .95)]),
    "w_hormigon": dict(cat="borde", linea=2.03, somb=[("caja", 0, 0, 2, .5, 0, .3, .95), ("caja", 0, 0, 2, .2, .3, .8, .95)]),
    "w_neumaticos": dict(cat="borde", linea=1.98, somb=[("caja", 0, 0, 1.95, .62, 0, .8, .95)]),
    "w_flecha_der": dict(cat="borde", mira="frente", somb=[("caja", 0, 0, 1.2, .08, .6, 1.4, .95)]),
    "w_flecha_izq": dict(cat="borde", mira="frente", somb=[("caja", 0, 0, 1.2, .08, .6, 1.4, .95)]),
    "w_banderas": dict(cat="borde", mira="camino", somb=[("caja", x + .35, 0, .7, .1, .45, 3.3, .85) for x in (-1.5, 0, 1.5)]),
    "w_alambrado": dict(cat="campo", linea=6, somb=[("caja", x, 0, .13, .13, 0, 1.3, .7) for x in (-3, 0, 3)]),
    "w_tranquera": dict(cat="campo", mira="camino", somb=[("caja", 0, 0, 3.5, .06, .25, 1.35, .6), ("caja", -1.91, 0, .25, .25, 0, 1.5, .9), ("caja", 1.91, 0, .25, .25, 0, 1.5, .9)]),
    "w_publico": dict(cat="publico", mira="camino", sep=6.2, dens=2, pincel=12, somb=[persona(-2.6 + .65 * i + .1 * math.sin(i * 5), .25 * math.sin(i * 2.3) + (.5 if i % 2 else 0)) for i in range(9)]),
    "w_publico_chico": dict(cat="publico", mira="camino", sep=3, dens=5, pincel=10, somb=[persona(-.95 + .62 * i, .2 * math.sin(i * 2.3)) for i in range(4)]),
    "w_comisario": dict(cat="publico", mira="camino", sep=2, dens=2, pincel=8, somb=[persona(0, 0)]),
}
for k in ("w_control_aviso", "w_control", "w_senal_largada", "w_senal_meta_aviso", "w_senal_meta", "w_senal_stop", "w_senal_fin"):
    D[k] = dict(cat="largada", mira="frente", somb=SENAL)


def completar(R):
    for o in R["obj"]:
        o.update(D[o["id"]])
    return R
