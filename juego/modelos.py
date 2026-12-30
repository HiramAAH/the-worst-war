"""Modelos low poly hechos de cajas: personajes, armas y vestimenta."""
import math
import random

import numpy as np

from . import armeria, mallas, mallas_armas, mallas_cuerpo
from .mat import Rx, S, T, alinear


def c(r, g, b):
    return (r / 255, g / 255, b / 255)


# material de las piezas de caja del modo Clasico (en Detallado lo lleva cada malla)
_PRESET_CLASICO = {"cabeza": "piel", "cuello": "piel", "mano": "piel", "torso": "tela", "cadera": "tela",
                   "pierna": "tela", "chaleco": "tela", "bolsas": "tela", "mochila": "tela", "gorra": "tela",
                   "paliacate": "tela", "casco": "pintura", "casco_ala": "pintura", "ojo": "vidrio"}


def _col(color, emis, malla, mat=0):
    if malla is None:
        return mallas.color(color, emis, 0, mat)
    if not mat and not mallas.ACTIVO:
        mat = _PRESET_CLASICO.get(malla, 0)
    return mallas.color(color, emis, mallas_cuerpo.TIPOS[malla], mat)


def pieza(off, tam, color, rot=None, emis=0.0, malla=None, mat=0):
    """Caja (o malla unitaria detallada `malla`, ver mallas_cuerpo) centrada en off. mat: preset PBR."""
    m = T(*off)
    if rot is not None:
        m = m @ rot
    return (m @ S(*tam), _col(color, emis, malla, mat))


def segmento(a, b, grosor, color, malla="brazo"):
    a = np.asarray(a, dtype="f4")
    b = np.asarray(b, dtype="f4")
    d = b - a
    largo = float(np.linalg.norm(d))
    m = T(*((a + b) / 2)) @ alinear(d / largo) @ S(grosor, grosor, largo)
    return (m, _col(color, 0.0, malla))


def empaquetar(piezas):
    M = np.stack([p[0] for p in piezas]).astype("f4")
    C = np.array([p[1] for p in piezas], dtype="f4")
    return M, C


def transformar(m, piezas):
    return [(m @ pm, col) for pm, col in piezas]


# ------------------------------------------------------------------ armas
NEGRO = c(42, 42, 45)
GRIS = c(72, 74, 78)
MADERA = c(120, 72, 38)
OLIVO = c(70, 75, 55)

MODELOS_ARMA = {
    "rifle": dict(piezas=[
        pieza((0, 0.03, 0.08), (0.05, 0.085, 0.34), GRIS),
        pieza((0, 0.035, 0.33), (0.055, 0.065, 0.2), NEGRO),
        pieza((0, 0.04, 0.5), (0.022, 0.022, 0.16), NEGRO),
        pieza((0, 0.01, -0.17), (0.045, 0.09, 0.2), NEGRO),
        pieza((0, -0.075, 0.13), (0.035, 0.12, 0.06), NEGRO, Rx(0.2)),
        pieza((0, -0.05, 0.0), (0.032, 0.09, 0.045), NEGRO, Rx(-0.3)),
        pieza((0, 0.1, 0.1), (0.035, 0.04, 0.11), NEGRO),
    ], boca=(0, 0.04, 0.58), mano=(0, 0.0, 0.32), mira=0.12),
    "subfusil": dict(piezas=[
        pieza((0, 0.03, 0.05), (0.05, 0.08, 0.26), NEGRO),
        pieza((0, 0.035, 0.24), (0.032, 0.032, 0.12), GRIS),
        pieza((0, 0.02, -0.12), (0.03, 0.06, 0.14), NEGRO),
        pieza((0, -0.08, 0.1), (0.03, 0.13, 0.045), NEGRO),
        pieza((0, -0.05, -0.01), (0.03, 0.09, 0.04), NEGRO, Rx(-0.3)),
        pieza((0, 0.085, 0.06), (0.03, 0.03, 0.08), NEGRO),
    ], boca=(0, 0.035, 0.31), mano=(0, 0.0, 0.19), mira=0.1),
    "escopeta": dict(piezas=[
        pieza((0, 0.03, 0.05), (0.05, 0.08, 0.3), NEGRO),
        pieza((0, 0.055, 0.42), (0.03, 0.03, 0.52), GRIS),
        pieza((0, 0.015, 0.38), (0.03, 0.03, 0.4), NEGRO),
        pieza((0, 0.012, 0.36), (0.055, 0.055, 0.17), GRIS),
        pieza((0, 0.0, -0.2), (0.045, 0.1, 0.26), NEGRO),
        pieza((0, -0.05, -0.01), (0.03, 0.09, 0.04), NEGRO, Rx(-0.3)),
    ], boca=(0, 0.055, 0.68), mano=(0, 0.0, 0.36), mira=0.075),
    "tirador": dict(piezas=[
        pieza((0, 0.03, 0.08), (0.05, 0.085, 0.4), OLIVO),
        pieza((0, 0.04, 0.6), (0.025, 0.025, 0.4), NEGRO),
        pieza((0, 0.01, -0.2), (0.05, 0.11, 0.24), OLIVO),
        pieza((0, -0.07, 0.12), (0.035, 0.09, 0.07), NEGRO),
        pieza((0, 0.11, 0.08), (0.045, 0.045, 0.3), NEGRO),
        pieza((0, 0.11, 0.24), (0.06, 0.06, 0.04), NEGRO),
        pieza((0, -0.05, -0.01), (0.03, 0.09, 0.04), NEGRO, Rx(-0.3)),
    ], boca=(0, 0.04, 0.8), mano=(0, 0.0, 0.36), mira=0.135),
    "pistola": dict(piezas=[
        pieza((0, 0.04, 0.06), (0.03, 0.035, 0.17), NEGRO),
        pieza((0, -0.02, 0.0), (0.028, 0.09, 0.045), GRIS, Rx(-0.25)),
    ], boca=(0, 0.045, 0.15), mano=(0, -0.01, 0.03), mira=0.06),
    "cuerno": dict(piezas=[
        pieza((0, 0.03, 0.08), (0.05, 0.08, 0.32), GRIS),
        pieza((0, 0.03, 0.32), (0.055, 0.06, 0.18), MADERA),
        pieza((0, 0.05, 0.5), (0.02, 0.02, 0.2), NEGRO),
        pieza((0, -0.005, -0.2), (0.045, 0.1, 0.26), MADERA, Rx(0.12)),
        pieza((0, -0.08, 0.14), (0.035, 0.11, 0.06), NEGRO, Rx(0.25)),
        pieza((0, -0.17, 0.18), (0.035, 0.1, 0.06), NEGRO, Rx(0.6)),
        pieza((0, -0.05, -0.01), (0.03, 0.09, 0.04), MADERA, Rx(-0.3)),
    ], boca=(0, 0.05, 0.62), mano=(0, 0.0, 0.32), mira=0.08),
    "lanzagranadas": dict(piezas=[
        pieza((0, 0.03, 0.04), (0.065, 0.1, 0.22), OLIVO),
        pieza((0, 0.055, 0.3), (0.08, 0.08, 0.34), NEGRO),
        pieza((0, 0.055, 0.47), (0.09, 0.09, 0.03), GRIS),
        pieza((0, 0.0, -0.18), (0.05, 0.1, 0.22), NEGRO),
        pieza((0, -0.05, -0.01), (0.03, 0.09, 0.04), NEGRO, Rx(-0.3)),
        pieza((0, -0.04, 0.24), (0.035, 0.08, 0.05), NEGRO),
        pieza((0, 0.115, 0.08), (0.02, 0.05, 0.03), NEGRO),
    ], boca=(0, 0.055, 0.5), mano=(0, -0.02, 0.26), mira=0.13),
    "lanzacohetes": dict(piezas=[
        pieza((0, 0.06, 0.12), (0.085, 0.085, 1.0), OLIVO),
        pieza((0, 0.06, 0.7), (0.12, 0.12, 0.14), c(58, 64, 44)),
        pieza((0, 0.06, 0.82), (0.08, 0.08, 0.12), c(58, 64, 44)),
        pieza((0, 0.06, 0.9), (0.04, 0.04, 0.06), NEGRO),
        pieza((0, 0.06, -0.39), (0.1, 0.1, 0.04), NEGRO),
        pieza((0, -0.03, 0.02), (0.035, 0.1, 0.045), NEGRO, Rx(-0.2)),
        pieza((0, -0.03, 0.3), (0.035, 0.09, 0.045), NEGRO),
        pieza((-0.05, 0.12, 0.25), (0.03, 0.06, 0.04), NEGRO),
    ], boca=(0, 0.06, 0.95), mano=(0, -0.02, 0.3), mira=0.12),
    "ametralladora": dict(piezas=[
        pieza((0, 0.03, 0.06), (0.06, 0.1, 0.38), OLIVO),
        pieza((0, 0.045, 0.42), (0.03, 0.03, 0.4), NEGRO),
        pieza((0, 0.07, 0.3), (0.05, 0.03, 0.16), NEGRO),
        pieza((0, -0.07, 0.12), (0.11, 0.1, 0.12), c(60, 64, 46)),
        pieza((0, 0.0, -0.2), (0.05, 0.1, 0.22), NEGRO),
        pieza((0, -0.05, -0.01), (0.03, 0.09, 0.04), NEGRO, Rx(-0.3)),
        pieza((0.03, -0.06, 0.58), (0.012, 0.14, 0.012), NEGRO, Rx(0.4)),
        pieza((-0.03, -0.06, 0.58), (0.012, 0.14, 0.012), NEGRO, Rx(0.4)),
        pieza((0, 0.105, 0.04), (0.035, 0.04, 0.1), NEGRO),
    ], boca=(0, 0.045, 0.63), mano=(0, 0.0, 0.3), mira=0.13),
    "carabina": dict(piezas=[
        pieza((0, 0.03, 0.06), (0.05, 0.08, 0.28), NEGRO),
        pieza((0, 0.035, 0.26), (0.05, 0.06, 0.14), GRIS),
        pieza((0, 0.04, 0.39), (0.02, 0.02, 0.12), NEGRO),
        pieza((0, 0.0, -0.15), (0.04, 0.08, 0.16), NEGRO),
        pieza((0, -0.075, 0.11), (0.033, 0.11, 0.055), NEGRO, Rx(0.15)),
        pieza((0, -0.05, -0.01), (0.03, 0.09, 0.045), NEGRO, Rx(-0.3)),
        pieza((0, 0.095, 0.08), (0.04, 0.05, 0.07), NEGRO),
        pieza((0, 0.096, 0.115), (0.03, 0.03, 0.006), (0.9, 0.2, 0.15), emis=0.9),
    ], boca=(0, 0.04, 0.45), mano=(0, 0.0, 0.26), mira=0.115),
    "mg": dict(piezas=[
        pieza((0, 0.04, 0.05), (0.09, 0.12, 0.42), NEGRO),
        pieza((0, 0.05, 0.55), (0.045, 0.045, 0.7), GRIS),
        pieza((0, 0.05, 0.92), (0.06, 0.06, 0.06), NEGRO),
        pieza((0.08, -0.02, 0.1), (0.1, 0.12, 0.14), OLIVO),
        pieza((0, -0.02, -0.22), (0.03, 0.09, 0.08), NEGRO),
        pieza((0.06, -0.02, -0.22), (0.03, 0.09, 0.08), NEGRO),
        pieza((0, 0.12, 0.12), (0.03, 0.05, 0.03), NEGRO),
    ], boca=(0, 0.05, 0.96), mano=(0.06, -0.02, -0.2), mira=0.13),
    "revolver": dict(piezas=[
        pieza((0, 0.045, 0.1), (0.022, 0.025, 0.2), GRIS),
        pieza((0, 0.035, 0.02), (0.04, 0.045, 0.05), GRIS),
        pieza((0, -0.02, -0.02), (0.03, 0.09, 0.045), MADERA, Rx(-0.3)),
    ], boca=(0, 0.045, 0.2), mano=(0, -0.01, 0.03), mira=0.065),
    "antimaterial": dict(piezas=[
        pieza((0, 0.03, 0.06), (0.06, 0.1, 0.5), c(150, 135, 100)),
        pieza((0, 0.045, 0.62), (0.035, 0.035, 0.6), NEGRO),
        pieza((0, 0.045, 0.94), (0.06, 0.05, 0.08), NEGRO),
        pieza((0, -0.01, -0.28), (0.055, 0.12, 0.26), c(150, 135, 100)),
        pieza((0, -0.07, 0.08), (0.04, 0.12, 0.08), NEGRO),
        pieza((0, -0.05, -0.04), (0.03, 0.09, 0.045), NEGRO, Rx(-0.3)),
        pieza((0, 0.12, 0.06), (0.05, 0.05, 0.34), NEGRO),
        pieza((0, 0.12, 0.24), (0.07, 0.07, 0.04), NEGRO),
        pieza((0.04, -0.08, 0.5), (0.012, 0.18, 0.012), NEGRO, Rx(0.5)),
        pieza((-0.04, -0.08, 0.5), (0.012, 0.18, 0.012), NEGRO, Rx(0.5)),
    ], boca=(0, 0.045, 0.98), mano=(0, 0.0, 0.34), mira=0.145),
    "botiquin": dict(piezas=[
        pieza((0, -0.02, 0.06), (0.22, 0.17, 0.09), c(170, 30, 30)),
        pieza((0, -0.02, 0.108), (0.11, 0.035, 0.01), c(235, 235, 230)),
        pieza((0, -0.02, 0.108), (0.035, 0.11, 0.01), c(235, 235, 230)),
        pieza((0, 0.075, 0.06), (0.08, 0.025, 0.03), NEGRO),
    ], boca=(0, 0.0, 0.12), mano=(0.08, -0.02, 0.04), mira=0.05),
    "radio": dict(piezas=[
        pieza((0, 0.03, 0.02), (0.075, 0.17, 0.05), NEGRO),
        pieza((0.022, 0.2, 0.02), (0.014, 0.2, 0.014), NEGRO),
        pieza((0, 0.07, 0.047), (0.05, 0.035, 0.006), (0.35, 0.95, 0.45), emis=0.8),
        pieza((0, -0.01, 0.047), (0.05, 0.05, 0.006), GRIS),
    ], boca=(0, 0.0, 0.1), mano=(0.05, 0.0, 0.0), mira=0.05),
}

# armas nuevas de la armeria: misma silueta de cajas que su pariente, con su boca, mano y linea de mira
for _k, _pa, _boca, _mano, _mira in (
        ("batalla", "rifle", (0, 0.048, 0.668), (0, 0.0, 0.37), 0.123),
        ("dmr", "rifle", (0, 0.048, 0.748), (0, 0.0, 0.38), 0.096),
        ("bullpup", "carabina", (0, 0.045, 0.458), (0, 0.0, 0.24), 0.125),
        ("pdw", "subfusil", (0, 0.04, 0.28), (0, -0.01, 0.19), 0.12),
        ("escopeta_auto", "escopeta", (0, 0.05, 0.62), (0, 0.0, 0.33), 0.11),
        ("cuerno_corto", "cuerno", (0, 0.05, 0.545), (0, 0.0, 0.3), 0.08),
        ("pistola_auto", "pistola", (0, 0.045, 0.15), (0, -0.01, 0.03), 0.06),
        ("pistola_pesada", "pistola", (0, 0.052, 0.188), (0, -0.01, 0.035), 0.069)):
    MODELOS_ARMA[_k] = dict(MODELOS_ARMA[_pa], boca=_boca, mano=_mano, mira=_mira)


def base_modelo(modelo):
    """Clave del arma sin accesorios ("rifle|boca=..." -> "rifle")."""
    return modelo.split("|", 1)[0]


def piezas_arma(modelo):
    """Piezas del arma o herramienta: la malla detallada si los graficos estan en Detallado."""
    if mallas.ACTIVO:
        hd = mallas_armas.piezas(modelo, lambda: _piezas_clasicas(modelo))
        if hd is not None:
            return hd
    return _materiales_clasicos(modelo)


_CACHE_CLASICAS = {}


def _materiales_clasicos(modelo):
    """Piezas de caja del arma con presets PBR por color: grises neutros = metal, madera, negro = polimero."""
    if modelo not in _CACHE_CLASICAS:
        out = []
        for M, col in _piezas_clasicas(modelo):
            col = tuple(col)
            r, g, b = col[:3]
            lum, sat = (r + g + b) / 3, max(r, g, b) - min(r, g, b)
            if col[3] > 0.05 or col[3] >= mallas.BASE_MAT:
                pr = 0
            elif sat < 0.05 and 0.22 < lum < 0.85:
                pr = "metal_rugoso" if lum < 0.5 else "metal"
            elif sat < 0.05:
                pr = "plastico"
            elif r > g > b and sat > 0.12:
                pr = 0                      # madera: el valor por defecto (rugoso)
            else:
                pr = "pintura"
            out.append((M, mallas.color(col[:3], col[3], 0, pr) if pr else col))
        _CACHE_CLASICAS[modelo] = out
    return _CACHE_CLASICAS[modelo]


def _piezas_clasicas(modelo):
    modelo = base_modelo(modelo)
    if modelo in MODELOS_ARMA:
        return MODELOS_ARMA[modelo]["piezas"]
    if modelo in FORMAS_MELEE:
        return FORMAS_MELEE[modelo]()
    return [pieza((0, 0.0, 0.08), (0.02, 0.03, 0.1), NEGRO), pieza((0, 0.01, 0.2), (0.01, 0.035, 0.16), c(190, 192, 196))]


# armas que se sostienen con una mano adelante (pose de pistola)
POSE_CORTA = ("pistola", "revolver", "botiquin", "radio", "pistola_auto", "pistola_pesada")


# ------------------------------------------------------------------ apariencia
class Apariencia:
    pass


PIELES = [c(205, 160, 125), c(180, 135, 100), c(150, 105, 75), c(120, 85, 60)]


def apariencia_militar(clase="fusilero"):
    a = Apariencia()
    a.clase = clase
    a.sombrero = None
    a.cadena = False
    tono = random.uniform(0.9, 1.1)
    a.piel = random.choice(PIELES)
    a.camisa = c(int(84 * tono), int(92 * tono), int(60 * tono))
    a.pantalon = c(int(78 * tono), int(86 * tono), int(56 * tono))
    a.botas = c(22, 22, 22)
    a.chaleco = random.choice([c(58, 64, 44), c(40, 44, 34), c(96, 88, 64)])
    a.casco = c(int(70 * tono), int(78 * tono), int(50 * tono))
    a.gorra = None
    a.pelo = None
    a.pasamontanas = random.random() < 0.45 and clase != "comandante"
    a.paliacate = None
    a.guantes = c(28, 28, 28)
    return a


def apariencia_narco(clase="fusilero"):
    a = Apariencia()
    a.clase = clase
    a.sombrero = None
    a.cadena = False
    a.piel = random.choice(PIELES)
    a.camisa = random.choice([c(220, 220, 215), c(25, 25, 28), c(150, 30, 35), c(40, 70, 140),
                              c(110, 90, 60), c(60, 110, 70), c(200, 170, 60), c(90, 40, 90)])
    a.pantalon = random.choice([c(50, 65, 100), c(40, 40, 45), c(95, 85, 65), c(60, 75, 110)])
    a.botas = random.choice([c(80, 55, 35), c(30, 25, 22), c(220, 220, 220)])
    a.chaleco = random.choice([c(30, 30, 32), c(120, 105, 75)]) if random.random() < 0.3 else None
    a.casco = None
    a.gorra = random.choice([c(20, 20, 20), c(200, 200, 200), c(160, 30, 30), c(40, 60, 110)]) \
        if random.random() < 0.55 else None
    a.pelo = random.choice([c(20, 16, 14), c(45, 30, 20)])
    a.pasamontanas = False
    a.paliacate = random.choice([c(150, 20, 25), c(20, 20, 22)]) if random.random() < 0.25 else None
    a.guantes = a.piel
    if clase == "comandante":
        a.sombrero = random.choice([c(235, 230, 215), c(40, 32, 26), c(150, 120, 80)])
        a.gorra = None
        a.cadena = True
        a.camisa = random.choice([c(200, 170, 60), c(150, 30, 35), c(230, 230, 225)])
    elif clase == "medico":
        a.camisa = c(225, 225, 220)
    return a


PIELES_ZOMBIE = [c(128, 142, 112), c(150, 150, 128), c(112, 122, 104), c(140, 120, 110), c(98, 110, 92)]


def apariencia_zombie(clase="zombie"):
    """Muertos vivientes: piel gris verdosa, ropa sucia y rasgada."""
    a = apariencia_narco("fusilero")
    a.clase = clase
    a.piel = random.choice(PIELES_ZOMBIE)
    oscuro = random.uniform(0.45, 0.7)
    a.camisa = tuple(v * oscuro for v in a.camisa)
    a.pantalon = tuple(v * oscuro for v in a.pantalon)
    a.chaleco = None
    a.gorra = None if random.random() < 0.8 else a.gorra
    a.paliacate = None
    a.guantes = a.piel
    if random.random() < 0.25:
        # soldado caido convertido
        a.camisa = c(60, 66, 44)
        a.pantalon = c(56, 62, 42)
        a.casco = c(52, 58, 38) if random.random() < 0.5 else None
    return a


def apariencia_guerrilla(clase="fusilero"):
    """Guerrilla del EJLNZ (ficticia): uniforme de monte gastado, paliacate rojo, botas de hule."""
    a = apariencia_narco("fusilero")
    a.clase = clase
    a.camisa = random.choice([c(92, 84, 58), c(70, 62, 44), c(84, 92, 62), c(105, 88, 60), c(58, 64, 48)])
    a.pantalon = random.choice([c(60, 66, 46), c(48, 52, 40), c(70, 60, 44)])
    a.botas = c(20, 20, 20)
    a.chaleco = c(90, 80, 52) if random.random() < 0.3 else None
    a.casco = None
    a.cadena = False
    a.sombrero = c(200, 178, 120) if random.random() < 0.15 else None
    a.gorra = random.choice([c(64, 70, 48), c(80, 62, 42), c(30, 30, 30)]) if (a.sombrero is None and random.random() < 0.6) else None
    a.pasamontanas = random.random() < 0.3
    a.paliacate = c(160, 24, 26) if (not a.pasamontanas and random.random() < 0.75) else None
    if clase == "comandante":
        a.gorra = c(40, 40, 36)
        a.pasamontanas = True
        a.paliacate = None
    return a


def apariencia_civil(estilo="hombre"):
    """Gente del pueblo: huipiles, camisas de manta, rebozos."""
    a = apariencia_narco("fusilero")
    a.clase = "civil"
    a.chaleco = None
    a.cadena = False
    a.casco = None
    a.pasamontanas = False
    a.paliacate = None
    a.gorra = None
    a.sombrero = None
    if estilo == "mujer":
        a.camisa = random.choice([c(235, 232, 225), c(200, 40, 60), c(240, 200, 210), c(80, 30, 90)])
        a.pantalon = random.choice([c(30, 30, 60), c(40, 30, 30), c(120, 30, 40)])
        a.pelo = c(14, 12, 12)
    elif estilo == "anciana":
        a.camisa = c(70, 40, 80)
        a.pantalon = c(30, 28, 40)
        a.pelo = c(170, 168, 160)
    elif estilo == "nino":
        a.camisa = random.choice([c(240, 240, 235), c(220, 60, 60), c(60, 120, 200)])
        a.pantalon = c(40, 50, 90)
        a.pelo = c(14, 12, 12)
    else:
        a.camisa = random.choice([c(225, 220, 205), c(150, 120, 90), c(90, 110, 140), c(200, 200, 190)])
        a.pantalon = random.choice([c(60, 60, 70), c(110, 95, 70), c(40, 50, 80)])
        a.sombrero = c(205, 185, 130) if random.random() < 0.5 else None
        a.botas = c(70, 50, 35)
    return a


def apariencia_elite():
    """Sicarios de elite: equipo tactico negro."""
    a = apariencia_narco("fusilero")
    a.camisa = random.choice([c(26, 26, 28), c(40, 40, 38), c(70, 64, 50)])
    a.pantalon = random.choice([c(30, 30, 32), c(64, 60, 48)])
    a.botas = c(22, 22, 22)
    a.chaleco = c(24, 24, 26)
    a.casco = c(30, 30, 32) if random.random() < 0.4 else None
    a.gorra = None if a.casco is not None else c(22, 22, 22)
    a.pasamontanas = random.random() < 0.6
    a.paliacate = None
    a.sombrero = None
    a.cadena = False
    return a


def apariencia_murcielago(clase="fusilero"):
    """Fuerzas especiales: uniforme oscuro, casco y pasamontanas."""
    a = apariencia_militar(clase)
    a.camisa = c(42, 46, 40)
    a.pantalon = c(38, 42, 36)
    a.chaleco = c(26, 28, 26)
    a.casco = c(30, 32, 30)
    a.pasamontanas = True
    a.guantes = c(18, 18, 18)
    return a


BLANCO_M = c(232, 232, 226)
ROJO_M = c(190, 25, 25)
ORO = c(225, 180, 60)


def _extras_rol(ap, p, frente):
    """Mochila de medico, bandolera de granadero, radio de comandante o cadena del jefe."""
    if ap.clase == "medico":
        mochila = c(60, 66, 48) if ap.casco is not None else c(70, 55, 40)
        p.append(pieza((0, 1.26, -0.2), (0.34, 0.4, 0.16), mochila, malla="mochila"))
        p.append(pieza((0, 1.3, -0.283), (0.16, 0.16, 0.008), BLANCO_M))
        p.append(pieza((0, 1.3, -0.289), (0.11, 0.035, 0.006), ROJO_M))
        p.append(pieza((0, 1.3, -0.289), (0.035, 0.11, 0.006), ROJO_M))
        p.append(pieza((0.235, 1.37, 0), (0.035, 0.09, 0.13), BLANCO_M))
        p.append(pieza((0.255, 1.37, 0), (0.008, 0.045, 0.045), ROJO_M))
    elif ap.clase == "granadero":
        for i in range(5):
            p.append(pieza((0.16 - i * 0.075, 1.41 - i * 0.065, frente + 0.03), (0.055, 0.08, 0.05), c(62, 70, 46),
                           malla="bolsa_chica"))
        p.append(pieza((0.0, 0.95, -0.15), (0.3, 0.12, 0.1), c(62, 70, 46), malla="bolsas"))
    elif ap.clase == "comandante" and ap.casco is not None:
        p.append(pieza((0, 1.28, -0.2), (0.3, 0.36, 0.15), c(40, 44, 34), malla="mochila"))
        p.append(pieza((0.1, 1.75, -0.22), (0.015, 0.6, 0.015), NEGRO))
        p.append(pieza((-0.12, 1.4, frente + 0.02), (0.05, 0.09, 0.03), NEGRO))
    if ap.cadena and mallas.ACTIVO:
        for i in range(13):
            a = (i / 12 - 0.5) * 2.4
            p.append(pieza((math.sin(a) * 0.1, 1.47 - math.cos(a) * 0.075, 0.125 + 0.005 * math.cos(a)),
                           (0.016, 0.012, 0.01), ORO, emis=0.1, malla="ojo", mat="oro"))
        p.append(pieza((0, 1.365, 0.13), (0.05, 0.06, 0.014), ORO, emis=0.15, malla="bolsa_chica", mat="oro"))
    elif ap.cadena:
        p.append(pieza((0, 1.43, 0.125), (0.2, 0.022, 0.012), ORO, mat="oro"))
        p.append(pieza((0, 1.36, 0.13), (0.055, 0.065, 0.012), ORO, emis=0.15, mat="oro"))


def partes_superiores(ap):
    """Devuelve {"torso": [...], "cabeza": [...]} en el marco del cuerpo."""
    oscuro = tuple(v * 0.7 for v in ap.pantalon)
    p = [
        pieza((0, 0.95, 0), (0.4, 0.13, 0.23), oscuro, malla="cadera"),
        pieza((0, 1.22, 0), (0.42, 0.5, 0.24), ap.camisa, malla="torso"),
        pieza((0, 1.5, 0), (0.12, 0.07, 0.12), ap.piel, malla="cuello"),
    ]
    frente = 0.12
    if ap.chaleco is not None:
        p.append(pieza((0, 1.24, 0), (0.46, 0.4, 0.3), ap.chaleco, malla="chaleco"))
        p.append(pieza((0, 1.1, 0.16), (0.34, 0.1, 0.06), tuple(v * 0.8 for v in ap.chaleco), malla="bolsas"))
        frente = 0.15
    if mallas.ACTIVO:
        p.append(pieza((0, 0.99, 0.118), (0.05, 0.035, 0.01), c(150, 150, 140), mat="metal"))     # hebilla
    _extras_rol(ap, p, frente)
    torso = p
    p = []
    cabeza = c(25, 25, 27) if ap.pasamontanas else ap.piel
    p.append(pieza((0, 1.63, 0), (0.21, 0.23, 0.23), cabeza, malla="cabeza"))
    if ap.pasamontanas:
        p.append(pieza((0, 1.655, 0.114), (0.15, 0.045, 0.01), ap.piel))
    for x in (-0.05, 0.05):
        if mallas.ACTIVO:
            p.append(pieza((x, 1.657, 0.1125), (0.028, 0.015, 0.01), c(205, 198, 188), malla="ojo"))
            p.append(pieza((x, 1.657, 0.1172), (0.0135, 0.0135, 0.005), c(28, 22, 18), malla="ojo"))
        else:
            p.append(pieza((x, 1.655, 0.117), (0.03, 0.02, 0.006), c(20, 18, 16)))
    if ap.casco is not None:
        p.append(pieza((0, 1.75, 0), (0.27, 0.11, 0.29), ap.casco, malla="casco"))
        p.append(pieza((0, 1.71, 0.02), (0.29, 0.03, 0.31), ap.casco, malla="casco_ala"))
        if ap.clase == "medico":
            z, rot = (0.12, Rx(-0.55)) if mallas.ACTIVO else (0.146, None)
            p.append(pieza((0, 1.765, z), (0.07, 0.07, 0.006), BLANCO_M, rot))
            p.append(pieza((0, 1.765, z + 0.004), (0.05, 0.016, 0.004), ROJO_M, rot))
            p.append(pieza((0, 1.765, z + 0.004), (0.016, 0.05, 0.004), ROJO_M, rot))
    elif ap.sombrero is not None:
        p.append(pieza((0, 1.755, 0), (0.44, 0.025, 0.44), ap.sombrero, malla="sombrero_ala"))
        p.append(pieza((0, 1.81, -0.01), (0.23, 0.11, 0.25), ap.sombrero, malla="sombrero_copa"))
        p.append(pieza((0, 1.775, -0.01), (0.235, 0.025, 0.255), c(30, 24, 20), malla="casco_ala"))
    elif ap.gorra is not None:
        p.append(pieza((0, 1.755, -0.005), (0.23, 0.07, 0.25), ap.gorra, malla="gorra"))
        p.append(pieza((0, 1.735, 0.16), (0.2, 0.02, 0.11), ap.gorra, malla="visera"))
    else:
        p.append(pieza((0, 1.74, -0.01), (0.22, 0.05, 0.24), ap.pelo, malla="pelo"))
    if ap.paliacate is not None:
        if mallas.ACTIVO:
            p.append(pieza((0, 1.6, 0.118), (0.235, 0.07, 0.07), ap.paliacate, malla="paliacate"))
        else:
            p.append(pieza((0, 1.57, 0.1), (0.22, 0.1, 0.04), ap.paliacate))
    return {"torso": torso, "cabeza": p}


def partes_pierna(ap):
    return [pieza((0, -0.42, 0), (0.16, 0.82, 0.18), ap.pantalon, malla="pierna"),
            pieza((0, -0.86, 0.035), (0.17, 0.12, 0.27), ap.botas, malla="bota")]


def _f_cuchillo_cocina():
    return [pieza((0, 0, 0.07), (0.025, 0.03, 0.1), c(60, 40, 28)),
            pieza((0, 0.012, 0.22), (0.008, 0.045, 0.2), c(200, 202, 206))]


def _f_bate():
    return [pieza((0, 0, 0.05), (0.035, 0.035, 0.16), c(40, 30, 24)),
            pieza((0, 0, 0.3), (0.05, 0.05, 0.36), c(170, 128, 80)),
            pieza((0, 0, 0.52), (0.065, 0.065, 0.12), c(160, 118, 72))]


def _f_machete(oro=False):
    hoja = c(232, 190, 60) if oro else c(178, 182, 186)
    mango = c(110, 20, 30) if oro else c(30, 26, 22)
    return [pieza((0, 0, 0.06), (0.03, 0.035, 0.13), mango),
            pieza((0, 0.015, 0.33), (0.008, 0.07, 0.42), hoja, emis=0.6 if oro else 0.0),
            pieza((0, 0.03, 0.55), (0.008, 0.05, 0.06), hoja, emis=0.6 if oro else 0.0)]


def _f_hacha():
    return [pieza((0, 0, 0.25), (0.035, 0.035, 0.6), c(150, 30, 26)),
            pieza((0, 0.07, 0.5), (0.02, 0.16, 0.1), c(170, 172, 176)),
            pieza((0, -0.05, 0.5), (0.025, 0.07, 0.04), c(170, 172, 176))]


def _f_tubo():
    return [pieza((0, 0, 0.26), (0.035, 0.035, 0.56), c(118, 120, 116)),
            pieza((0, 0, 0.55), (0.05, 0.05, 0.05), c(96, 98, 94))]


def _f_sarten():
    return [pieza((0, 0, 0.1), (0.03, 0.02, 0.22), c(30, 30, 30)),
            pieza((0, 0, 0.32), (0.22, 0.03, 0.22), c(45, 45, 48))]


def _f_martillo():
    return [pieza((0, 0, 0.12), (0.03, 0.03, 0.28), c(120, 84, 50)),
            pieza((0, 0.03, 0.27), (0.04, 0.12, 0.05), c(80, 82, 86))]


FORMAS_MELEE = {"cuchillo_cocina": _f_cuchillo_cocina, "bate": _f_bate, "machete": _f_machete,
                "machete_oro": lambda: _f_machete(True), "hacha": _f_hacha, "tubo": _f_tubo,
                "sarten": _f_sarten, "martillo": _f_martillo}


def partes_brazos(ap, modelo, primera=False):
    """Grupo de brazos relativo al pivote de hombros (0, 1.42, 0). El lado derecho es -X.

    Con primera=True solo se dibujan antebrazos (vista en primera persona).
    Devuelve ({"brazo_d", "brazo_i", "arma"}, boca_local, mira_local).
    """
    manga = ap.camisa
    if modelo in ("manos", "atado"):
        # brazos caidos (civiles) o manos atadas a la espalda (rehenes)
        z = -0.12 if modelo == "atado" else 0.02
        g = {"brazo_d": [segmento((-0.21, 0, 0), (-0.23, -0.5, z), 0.11, manga),
                         pieza((-0.22 if modelo == "manos" else -0.08, -0.56, z), (0.08, 0.1, 0.07), ap.piel, malla="mano")],
             "brazo_i": [segmento((0.21, 0, 0), (0.23, -0.5, z), 0.11, manga),
                         pieza((0.22 if modelo == "manos" else 0.08, -0.56, z), (0.08, 0.1, 0.07), ap.piel, malla="mano")],
             "arma": []}
        return g, (0, 0, 0.3), (0, 0, 0.3)
    if modelo == "rendido":
        g = {"brazo_d": [segmento((-0.21, 0, 0), (-0.25, 0.5, 0.06), 0.11, manga),
                         pieza((-0.25, 0.55, 0.06), (0.08, 0.1, 0.06), ap.piel, malla="mano")],
             "brazo_i": [segmento((0.21, 0, 0), (0.25, 0.5, 0.06), 0.11, manga),
                         pieza((0.25, 0.55, 0.06), (0.08, 0.1, 0.06), ap.piel, malla="mano")],
             "arma": []}
        return g, (0, 0, 0.3), (0, 0, 0.3)
    if modelo == "arrestado":
        g = {"brazo_d": [segmento((-0.21, 0, 0), (-0.07, -0.42, -0.17), 0.11, manga)],
             "brazo_i": [segmento((0.21, 0, 0), (0.07, -0.42, -0.17), 0.11, manga)],
             "arma": [pieza((0, -0.44, -0.18), (0.2, 0.06, 0.06), c(230, 230, 230))]}
        return g, (0, 0, 0.3), (0, 0, 0.3)
    if modelo == "garras":
        # brazos estirados hacia adelante, como en las peliculas
        g = {"brazo_d": [segmento((-0.21, 0, 0), (-0.2, -0.05, 0.55), 0.11, manga),
                         pieza((-0.2, -0.06, 0.6), (0.08, 0.06, 0.12), ap.piel, malla="mano")],
             "brazo_i": [segmento((0.21, 0, 0), (0.22, 0.02, 0.52), 0.105, manga),
                         pieza((0.22, 0.01, 0.57), (0.08, 0.06, 0.12), ap.piel, malla="mano")],
             "arma": []}
        if primera:
            g = {"brazo_d": [], "brazo_i": [], "arma": []}
        return g, (0, 0, 0.6), (0, 0, 0.6)
    if modelo == "cuchillo" or modelo in FORMAS_MELEE:
        hoja = piezas_arma(modelo)
        W = T(-0.06, -0.08, 0.42)
        mano_d = (W @ np.array((0, -0.02, 0.0, 1), dtype="f4"))[:3]
        if primera:
            bd = segmento(mano_d + np.array((-0.05, -0.13, -0.26), dtype="f4"), mano_d, 0.085, manga)
        else:
            bd = segmento((-0.21, 0.0, 0.0), mano_d, 0.11, manga)
        g = {"brazo_d": [bd, pieza(mano_d, (0.08, 0.09, 0.1), ap.guantes, malla="mano")],
             "brazo_i": [] if primera else [segmento((0.21, 0, 0), (0.28, -0.45, 0.05), 0.105, manga)],
             "arma": transformar(W, hoja)}
        return g, (W @ np.array((0, 0, 0.3, 1), dtype="f4"))[:3], (0, 0.05, 0.3)
    if modelo == "tendido":
        g = {"brazo_d": [segmento((-0.21, 0, 0), (-0.3, -0.5, 0.08), 0.11, manga),
                         pieza((-0.31, -0.55, 0.09), (0.08, 0.1, 0.08), ap.guantes, malla="mano")],
             "brazo_i": [segmento((0.21, 0, 0), (0.34, -0.45, -0.05), 0.105, manga),
                         pieza((0.35, -0.5, -0.06), (0.08, 0.1, 0.08), ap.guantes, malla="mano")],
             "arma": []}
        return g, (0, 0, 0.3), (0, 0, 0.3)
    base = base_modelo(modelo)
    info = MODELOS_ARMA[base]
    corta = base in POSE_CORTA
    if corta:
        W = T(-0.02, -0.06, 0.46)
    else:
        W = T(-0.1, -0.1, 0.27)
    arma = transformar(W, piezas_arma(modelo))
    mano_d = (W @ np.array((0, -0.04, 0.0, 1), dtype="f4"))[:3]
    mano_i = (W @ np.array((*info["mano"], 1), dtype="f4"))[:3]
    if base in ("pistola", "revolver", "pistola_auto", "pistola_pesada"):
        mano_i = mano_d + np.array((0.045, -0.01, -0.02), dtype="f4")
    if primera:
        codo_d = mano_d + np.array((-0.05, -0.13, -0.26), dtype="f4")
        codo_i = mano_i + np.array((0.12, -0.15, -0.26), dtype="f4")
        bd, bi = segmento(codo_d, mano_d, 0.085, manga), segmento(codo_i, mano_i, 0.08, manga)
    else:
        bd = segmento((-0.21, 0.0, 0.0), mano_d, 0.11, manga)
        bi = segmento((0.21, 0.0, 0.0), mano_i, 0.105, manga)
    g = {"brazo_d": [bd, pieza(mano_d, (0.08, 0.09, 0.1), ap.guantes, malla="mano")],
         "brazo_i": [bi, pieza(mano_i, (0.08, 0.08, 0.1), ap.guantes, malla="mano")],
         "arma": arma}
    boca_l, mira_l = info["boca"], info["mira"]
    if base in armeria.COMPATIBLES:
        from .mallas_armas_mod import MONTAJES
        _, cfg = armeria.leer_modelo(modelo)
        boca_l, mira_l = armeria.geometria(base, cfg, MONTAJES[base], boca_l, mira_l)
    boca = (W @ np.array((*boca_l, 1), dtype="f4"))[:3]
    mira = (W @ np.array((0, mira_l, 0.1, 1), dtype="f4"))[:3]
    return g, boca, mira
