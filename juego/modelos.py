"""Modelos low poly hechos de cajas: personajes, armas y vestimenta."""
import random

import numpy as np

from .mat import Rx, S, T, alinear


def c(r, g, b):
    return (r / 255, g / 255, b / 255)


def pieza(off, tam, color, rot=None, emis=0.0):
    m = T(*off)
    if rot is not None:
        m = m @ rot
    return (m @ S(*tam), (*color, emis))


def segmento(a, b, grosor, color):
    a = np.asarray(a, dtype="f4")
    b = np.asarray(b, dtype="f4")
    d = b - a
    largo = float(np.linalg.norm(d))
    m = T(*((a + b) / 2)) @ alinear(d / largo) @ S(grosor, grosor, largo)
    return (m, (*color, 0.0))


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

# armas que se sostienen con una mano adelante (pose de pistola)
POSE_CORTA = ("pistola", "botiquin", "radio")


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


BLANCO_M = c(232, 232, 226)
ROJO_M = c(190, 25, 25)
ORO = c(225, 180, 60)


def _extras_rol(ap, p, frente):
    """Mochila de medico, bandolera de granadero, radio de comandante o cadena del jefe."""
    if ap.clase == "medico":
        mochila = c(60, 66, 48) if ap.casco is not None else c(70, 55, 40)
        p.append(pieza((0, 1.26, -0.2), (0.34, 0.4, 0.16), mochila))
        p.append(pieza((0, 1.3, -0.283), (0.16, 0.16, 0.008), BLANCO_M))
        p.append(pieza((0, 1.3, -0.289), (0.11, 0.035, 0.006), ROJO_M))
        p.append(pieza((0, 1.3, -0.289), (0.035, 0.11, 0.006), ROJO_M))
        p.append(pieza((0.235, 1.37, 0), (0.035, 0.09, 0.13), BLANCO_M))
        p.append(pieza((0.255, 1.37, 0), (0.008, 0.045, 0.045), ROJO_M))
    elif ap.clase == "granadero":
        for i in range(5):
            p.append(pieza((0.16 - i * 0.075, 1.41 - i * 0.065, frente + 0.03), (0.055, 0.08, 0.05), c(62, 70, 46)))
        p.append(pieza((0.0, 0.95, -0.15), (0.3, 0.12, 0.1), c(62, 70, 46)))
    elif ap.clase == "comandante" and ap.casco is not None:
        p.append(pieza((0, 1.28, -0.2), (0.3, 0.36, 0.15), c(40, 44, 34)))
        p.append(pieza((0.1, 1.75, -0.22), (0.015, 0.6, 0.015), NEGRO))
        p.append(pieza((-0.12, 1.4, frente + 0.02), (0.05, 0.09, 0.03), NEGRO))
    if ap.cadena:
        p.append(pieza((0, 1.43, 0.125), (0.2, 0.022, 0.012), ORO))
        p.append(pieza((0, 1.36, 0.13), (0.055, 0.065, 0.012), ORO, emis=0.15))


def partes_superiores(ap):
    """Devuelve {"torso": [...], "cabeza": [...]} en el marco del cuerpo."""
    oscuro = tuple(v * 0.7 for v in ap.pantalon)
    p = [
        pieza((0, 0.95, 0), (0.4, 0.13, 0.23), oscuro),
        pieza((0, 1.22, 0), (0.42, 0.5, 0.24), ap.camisa),
        pieza((0, 1.5, 0), (0.12, 0.07, 0.12), ap.piel),
    ]
    frente = 0.12
    if ap.chaleco is not None:
        p.append(pieza((0, 1.24, 0), (0.46, 0.4, 0.3), ap.chaleco))
        p.append(pieza((0, 1.1, 0.16), (0.34, 0.1, 0.06), tuple(v * 0.8 for v in ap.chaleco)))
        frente = 0.15
    _extras_rol(ap, p, frente)
    torso = p
    p = []
    cabeza = c(25, 25, 27) if ap.pasamontanas else ap.piel
    p.append(pieza((0, 1.63, 0), (0.21, 0.23, 0.23), cabeza))
    if ap.pasamontanas:
        p.append(pieza((0, 1.655, 0.114), (0.15, 0.045, 0.01), ap.piel))
    for x in (-0.05, 0.05):
        p.append(pieza((x, 1.655, 0.117), (0.03, 0.02, 0.006), c(20, 18, 16)))
    if ap.casco is not None:
        p.append(pieza((0, 1.75, 0), (0.27, 0.11, 0.29), ap.casco))
        p.append(pieza((0, 1.71, 0.02), (0.29, 0.03, 0.31), ap.casco))
        if ap.clase == "medico":
            p.append(pieza((0, 1.765, 0.146), (0.07, 0.07, 0.006), BLANCO_M))
            p.append(pieza((0, 1.765, 0.15), (0.05, 0.016, 0.004), ROJO_M))
            p.append(pieza((0, 1.765, 0.15), (0.016, 0.05, 0.004), ROJO_M))
    elif ap.sombrero is not None:
        p.append(pieza((0, 1.755, 0), (0.44, 0.025, 0.44), ap.sombrero))
        p.append(pieza((0, 1.81, -0.01), (0.23, 0.11, 0.25), ap.sombrero))
        p.append(pieza((0, 1.775, -0.01), (0.235, 0.025, 0.255), c(30, 24, 20)))
    elif ap.gorra is not None:
        p.append(pieza((0, 1.755, -0.005), (0.23, 0.07, 0.25), ap.gorra))
        p.append(pieza((0, 1.735, 0.16), (0.2, 0.02, 0.11), ap.gorra))
    else:
        p.append(pieza((0, 1.74, -0.01), (0.22, 0.05, 0.24), ap.pelo))
    if ap.paliacate is not None:
        p.append(pieza((0, 1.57, 0.1), (0.22, 0.1, 0.04), ap.paliacate))
    return {"torso": torso, "cabeza": p}


def partes_pierna(ap):
    return [pieza((0, -0.42, 0), (0.16, 0.82, 0.18), ap.pantalon),
            pieza((0, -0.86, 0.035), (0.17, 0.12, 0.27), ap.botas)]


def partes_brazos(ap, modelo, primera=False):
    """Grupo de brazos relativo al pivote de hombros (0, 1.42, 0). El lado derecho es -X.

    Con primera=True solo se dibujan antebrazos (vista en primera persona).
    Devuelve ({"brazo_d", "brazo_i", "arma"}, boca_local, mira_local).
    """
    manga = ap.camisa
    if modelo == "rendido":
        g = {"brazo_d": [segmento((-0.21, 0, 0), (-0.25, 0.5, 0.06), 0.11, manga),
                         pieza((-0.25, 0.55, 0.06), (0.08, 0.1, 0.06), ap.piel)],
             "brazo_i": [segmento((0.21, 0, 0), (0.25, 0.5, 0.06), 0.11, manga),
                         pieza((0.25, 0.55, 0.06), (0.08, 0.1, 0.06), ap.piel)],
             "arma": []}
        return g, (0, 0, 0.3), (0, 0, 0.3)
    if modelo == "arrestado":
        g = {"brazo_d": [segmento((-0.21, 0, 0), (-0.07, -0.42, -0.17), 0.11, manga)],
             "brazo_i": [segmento((0.21, 0, 0), (0.07, -0.42, -0.17), 0.11, manga)],
             "arma": [pieza((0, -0.44, -0.18), (0.2, 0.06, 0.06), c(230, 230, 230))]}
        return g, (0, 0, 0.3), (0, 0, 0.3)
    if modelo == "tendido":
        g = {"brazo_d": [segmento((-0.21, 0, 0), (-0.3, -0.5, 0.08), 0.11, manga),
                         pieza((-0.31, -0.55, 0.09), (0.08, 0.1, 0.08), ap.guantes)],
             "brazo_i": [segmento((0.21, 0, 0), (0.34, -0.45, -0.05), 0.105, manga),
                         pieza((0.35, -0.5, -0.06), (0.08, 0.1, 0.08), ap.guantes)],
             "arma": []}
        return g, (0, 0, 0.3), (0, 0, 0.3)
    info = MODELOS_ARMA[modelo]
    corta = modelo in POSE_CORTA
    if corta:
        W = T(-0.02, -0.06, 0.46)
    else:
        W = T(-0.1, -0.1, 0.27)
    arma = transformar(W, info["piezas"])
    mano_d = (W @ np.array((0, -0.04, 0.0, 1), dtype="f4"))[:3]
    mano_i = (W @ np.array((*info["mano"], 1), dtype="f4"))[:3]
    if modelo == "pistola":
        mano_i = mano_d + np.array((0.045, -0.01, -0.02), dtype="f4")
    if primera:
        codo_d = mano_d + np.array((-0.05, -0.13, -0.26), dtype="f4")
        codo_i = mano_i + np.array((0.12, -0.15, -0.26), dtype="f4")
        bd, bi = segmento(codo_d, mano_d, 0.085, manga), segmento(codo_i, mano_i, 0.08, manga)
    else:
        bd = segmento((-0.21, 0.0, 0.0), mano_d, 0.11, manga)
        bi = segmento((0.21, 0.0, 0.0), mano_i, 0.105, manga)
    g = {"brazo_d": [bd, pieza(mano_d, (0.08, 0.09, 0.1), ap.guantes)],
         "brazo_i": [bi, pieza(mano_i, (0.08, 0.08, 0.1), ap.guantes)],
         "arma": arma}
    boca = (W @ np.array((*info["boca"], 1), dtype="f4"))[:3]
    mira = (W @ np.array((0, info["mira"], 0.1, 1), dtype="f4"))[:3]
    return g, boca, mira
