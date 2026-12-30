"""Armas detalladas hechas por codigo: mismas medidas, boca y mira que los modelos de cajas.

Marco del arma: +Z hacia la boca, +Y arriba, la mano derecha en el puno (z ~ 0). Cada arma es una malla
"local" (en metros) que se dibuja con la matriz del arma y color blanco; los colores van en los vertices.
"""
import math

import numpy as np

from . import mallas
from .mallas import Malla, oscuro
from .mat import Rx, Ry, Rz, T


def c(r, g, b):
    return (r / 255, g / 255, b / 255)


NEGRO = c(40, 40, 43)
POLI = c(34, 34, 36)          # polimero
GRIS = c(72, 74, 78)
ACERO = c(92, 94, 100)
PAVON = c(30, 31, 34)         # metal pavonado
HUECO = c(10, 10, 11)         # interiores, ranuras
MADERA = c(120, 72, 38)
MADERA_OSC = c(88, 52, 26)
OLIVO = c(70, 75, 55)
OLIVO_OSC = c(54, 58, 42)
TAN = c(150, 135, 100)
GOMA = c(22, 22, 22)
VIDRIO = c(20, 32, 40)
ORO = c(232, 190, 60)

# materiales PBR de la paleta (rugosidad, metal)
_m = mallas.material_color
_m(NEGRO, 0.5, 0, "plastico"); _m(POLI, 0.58, 0, "plastico"); _m(GRIS, 0.42, 1.0, "metal")
_m(ACERO, 0.3, 1.0, "metal"); _m(PAVON, 0.38, 0.85, "metal"); _m(HUECO, 0.9)
_m(MADERA, 0.62, 0, "madera"); _m(MADERA_OSC, 0.66, 0, "madera"); _m(OLIVO, 0.6, 0, "plastico")
_m(OLIVO_OSC, 0.62, 0, "plastico"); _m(TAN, 0.65, 0, "plastico"); _m(GOMA, 0.92, 0, "goma"); _m(VIDRIO, 0.05)
_m(ORO, 0.25, 1.0, "metal")


# ------------------------------------------------------------------ piezas reutilizables
def riel(m, z0, z1, y, ancho=0.022, col=PAVON, x=0.0):
    """Riel con dientes (la base queda en y, los dientes sobresalen hacia arriba)."""
    L = z1 - z0
    m.caja((x, y + 0.003, (z0 + z1) / 2), (ancho, 0.006, L), col, r=0.0015, k=1)
    n = max(1, int(L / 0.01))
    for i in range(n):
        z = z0 + (i + 0.5) * L / n
        m.caja((x, y + 0.0075, z), (ancho + 0.002, 0.004, 0.005), col)


def canon(m, z0, z1, y, r, col=PAVON, r2=None, lados=12, x=0.0):
    m.cilindro((x, y, z0), (x, y, z1), r, col, r2=r2, lados=lados, col_tapa=HUECO)


def apagallamas(m, z0, z1, y, r, col=PAVON):
    m.cilindro((0, y, z0), (0, y, z1), r, col, lados=12, col_tapa=HUECO)
    L = z1 - z0
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        m.caja((math.cos(a) * r * 0.96, y + math.sin(a) * r * 0.96, z0 + L * 0.6),
               (0.004, 0.004, L * 0.6), HUECO)


def freno(m, z0, y, ancho, alto, largo, col=PAVON):
    """Freno de boca de caja con lumbreras laterales."""
    m.caja((0, y, z0 + largo / 2), (ancho, alto, largo), col, r=min(ancho, alto) * 0.18, k=1)
    for i in range(3):
        z = z0 + largo * (0.22 + 0.28 * i)
        for s in (-1, 1):
            m.caja((s * ancho / 2, y, z), (0.004, alto * 0.62, largo * 0.14), HUECO)


def empunadura(m, z, y, col, ang=0.3, ancho=0.03, alto=0.095, dedos=True):
    """Puno de pistola inclinado hacia atras (ang > 0)."""
    with m.local(T(0, y, z) @ Rx(ang)):
        f = 0.022
        perfil = [(f, 0.0), (-f, 0.0), (-f - 0.006, -alto * 0.45), (-f - 0.002, -alto * 0.95),
                  (-f + 0.006, -alto), (f - 0.004, -alto), (f, -alto * 0.94)]
        if dedos:
            for i in range(3):
                yy = -alto * (0.78 - 0.22 * i)
                perfil += [(f + 0.004, yy), (f, yy + alto * 0.11)]
        m.extruir(perfil, -ancho / 2, ancho / 2, col)
        # textura antideslizante
        for i in range(4):
            yy = -alto * (0.25 + 0.17 * i)
            for s in (-1, 1):
                m.caja((s * ancho / 2, yy, -0.004), (0.002, 0.006, 0.03), oscuro(col, 0.6))


def guardamonte(m, z0, z1, y, col=POLI, gatillo=PAVON):
    """Guardamonte bajo el cajon: barra inferior + frente; gatillo curvo adentro."""
    alto = 0.032
    m.caja((0, y - alto, (z0 + z1) / 2), (0.012, 0.005, z1 - z0), col, r=0.002, k=1)
    m.caja((0, y - alto / 2, z1), (0.012, alto, 0.005), col, r=0.002, k=1)
    with m.local(T(0, y - 0.004, z0 + (z1 - z0) * 0.55) @ Rx(-0.35)):
        m.caja((0, -0.011, 0), (0.005, 0.022, 0.005), gatillo, r=0.002, k=1)


def cargador(m, z, y, col, largo=0.12, curva=0.25, ancho=0.028, prof=0.058, base=None):
    """Cargador (curvo con curva > 0) que cuelga de (z, y) hacia abajo y adelante."""
    n = 8
    frente, atras = [], []
    for i in range(n + 1):
        t = i / n
        cy = y - t * largo
        cz = z + curva * largo * t * t * 0.5
        p = prof * (1.0 + 0.12 * t)
        frente.append((cz + p / 2, cy))
        atras.append((cz - p / 2, cy))
    m.extruir(frente + atras[::-1], -ancho / 2, ancho / 2, col)
    # costillas laterales
    for i in range(1, 4):
        t = i / 4.5
        cy = y - t * largo
        cz = z + curva * largo * t * t * 0.5
        for s in (-1, 1):
            m.caja((s * ancho / 2, cy, cz), (0.002, largo * 0.5 / n, prof * 0.7), oscuro(col, 0.7))
    # base
    cz = z + curva * largo * 0.5
    with m.local(T(0, y - largo, cz) @ Rx(-math.atan(curva))):
        m.caja((0, -0.004, 0), (ancho + 0.006, 0.01, prof * 1.2 + 0.006), base or oscuro(col, 0.85),
               r=0.003, k=1)


def culata_tubo(m, z0, y, col=POLI, largo=0.2):
    """Culata ajustable sobre tubo amortiguador."""
    m.cilindro((0, y, z0), (0, y, z0 - largo * 0.75), 0.014, PAVON, lados=10)
    zb = z0 - largo
    perfil = [(z0 - largo * 0.32, 0.022 + y), (zb, 0.028 + y), (zb - 0.004, -0.075 + y),
              (zb + 0.03, -0.08 + y), (z0 - largo * 0.42, -0.03 + y), (z0 - largo * 0.32, -0.016 + y)]
    m.extruir(perfil, -0.021, 0.021, col)
    m.caja((0, y - 0.025, zb - 0.006), (0.044, 0.11, 0.014), GOMA, r=0.005, k=1)
    # palanca de ajuste
    m.caja((0, y - 0.028, z0 - largo * 0.45), (0.012, 0.012, 0.03), PAVON, r=0.003, k=1)


def mira_hierro(m, z_tras, z_del, y_base, alto_t, alto_d, col=PAVON):
    """Alza (dos orejas) y punto de mira (poste con protectores)."""
    m.caja((0, y_base + 0.006, z_tras), (0.028, 0.012, 0.03), col, r=0.003, k=1)
    for s in (-1, 1):
        m.caja((s * 0.009, y_base + alto_t / 2, z_tras - 0.004), (0.006, alto_t, 0.012), col, r=0.002, k=1)
    m.caja((0, y_base + 0.007, z_del), (0.026, 0.014, 0.022), col, r=0.003, k=1)
    m.caja((0, y_base + alto_d / 2, z_del), (0.004, alto_d, 0.004), col)
    for s in (-1, 1):
        m.caja((s * 0.009, y_base + alto_d * 0.4, z_del), (0.004, alto_d * 0.8, 0.012), col, r=0.0015, k=1)


def mira_telescopica(m, z0, z1, y, r, col=PAVON, anillos=None):
    m.cilindro((0, y, z0 + 0.05), (0, y, z1 - 0.07), r, col, lados=16, tapas=False)
    m.cilindro((0, y, z0), (0, y, z0 + 0.05), r * 1.32, col, r2=r, lados=16, col_tapa=VIDRIO)
    m.cilindro((0, y, z1 - 0.07), (0, y, z1), r, col, r2=r * 1.65, lados=16, col_tapa=VIDRIO)
    m.cilindro((0, y, z1 - 0.004), (0, y, z1 + 0.002), r * 1.68, GOMA, lados=16, col_tapa=VIDRIO)
    zt = (z0 + z1) / 2 - 0.01
    m.cilindro((0, y + r * 0.8, zt), (0, y + r + 0.022, zt), 0.009, col, lados=10)
    m.cilindro((0, y + r + 0.018, zt), (0, y + r + 0.024, zt), 0.0105, oscuro(col, 1.6), lados=10)
    m.cilindro((-r * 0.8, y, zt), (-r - 0.02, y, zt), 0.009, col, lados=10)
    for za in (anillos or (z0 + 0.075, z1 - 0.095)):
        m.cilindro((0, y, za - 0.008), (0, y, za + 0.008), r * 1.18, oscuro(col, 1.3), lados=16)
        m.caja((0, y - r - 0.008, za), (0.02, 0.018, 0.016), oscuro(col, 1.3), r=0.003, k=1)


def portafusil(m, z, y, x=0.0):
    m.cilindro((x - 0.012, y, z), (x + 0.012, y, z), 0.005, PAVON, lados=8)


# ------------------------------------------------------------------ armas
def _rifle():
    m = Malla()
    # cajon inferior y superior
    m.caja((0, 0.008, 0.04), (0.044, 0.05, 0.18), GRIS, r=0.005)
    m.caja((0, 0.052, 0.085), (0.048, 0.044, 0.29), GRIS, r=0.006)
    m.caja((-0.0245, 0.053, 0.1), (0.002, 0.018, 0.05), HUECO)                 # ventana de expulsion
    m.cilindro((-0.024, 0.056, 0.02), (-0.034, 0.05, 0.035), 0.006, PAVON, lados=8)  # asistente
    m.caja((0, 0.068, -0.068), (0.032, 0.01, 0.025), PAVON, r=0.003, k=1)      # palanca de carga
    m.caja((0.0235, 0.015, 0.03), (0.004, 0.008, 0.012), PAVON, r=0.002, k=1)  # selector
    m.caja((0, -0.022, 0.13), (0.04, 0.04, 0.066), GRIS, r=0.004)              # brocal
    riel(m, -0.05, 0.225, 0.0745)
    # guardamanos con ventilas y riel
    m.caja((0, 0.045, 0.33), (0.056, 0.058, 0.21), POLI, r=0.017)
    for i in range(4):
        for s in (-1, 1):
            m.caja((s * 0.028, 0.045, 0.27 + i * 0.04), (0.003, 0.012, 0.022), HUECO)
    riel(m, 0.235, 0.425, 0.0745)
    m.caja((0, 0.012, 0.33), (0.03, 0.006, 0.18), PAVON, r=0.002, k=1)
    # canon, bloque de gases y apagallamas
    canon(m, 0.43, 0.548, 0.045, 0.0095)
    m.caja((0, 0.05, 0.455), (0.026, 0.026, 0.022), PAVON, r=0.004, k=1)
    apagallamas(m, 0.546, 0.585, 0.045, 0.012)
    mira_hierro(m, 0.0, 0.415, 0.078, 0.045, 0.052)
    cargador(m, 0.133, -0.03, POLI, largo=0.12, curva=0.28)
    empunadura(m, 0.0, -0.012, POLI, ang=0.32)
    guardamonte(m, 0.025, 0.098, -0.002)
    culata_tubo(m, -0.065, 0.045, POLI, 0.21)
    portafusil(m, -0.24, 0.02)
    return m


def _subfusil():
    m = Malla()
    m.cilindro((0, 0.05, -0.075), (0, 0.05, 0.175), 0.022, NEGRO, lados=14)          # tubo de cerrojo
    m.caja((0, 0.022, 0.04), (0.046, 0.05, 0.22), NEGRO, r=0.008)
    m.caja((-0.023, 0.05, 0.07), (0.003, 0.014, 0.04), HUECO)
    m.cilindro((-0.018, 0.068, 0.15), (-0.034, 0.074, 0.15), 0.004, PAVON, lados=8)  # palanca
    m.cilindro((-0.034, 0.074, 0.15), (-0.04, 0.074, 0.15), 0.007, PAVON, lados=8)
    # guardamanos acanalado
    m.caja((0, 0.03, 0.165), (0.05, 0.05, 0.09), POLI, r=0.019)
    for i in range(4):
        m.caja((0, 0.03, 0.13 + i * 0.022), (0.052, 0.04, 0.004), oscuro(POLI, 0.6), r=0.012, k=1)
    canon(m, 0.2, 0.29, 0.045, 0.0095)
    m.cilindro((0, 0.045, 0.285), (0, 0.045, 0.31), 0.012, PAVON, lados=12, col_tapa=HUECO)
    # miras: tambor trasero y tunel delantero
    m.cilindro((-0.012, 0.082, -0.04), (0.012, 0.082, -0.04), 0.011, PAVON, lados=10)
    m.caja((0, 0.072, -0.04), (0.02, 0.012, 0.02), PAVON)
    m.cilindro((0, 0.08, 0.15), (0, 0.08, 0.17), 0.012, PAVON, lados=12, tapas=False)
    m.caja((0, 0.073, 0.16), (0.004, 0.02, 0.004), PAVON)
    cargador(m, 0.095, 0.0, NEGRO, largo=0.135, curva=0.18, ancho=0.024, prof=0.038)
    empunadura(m, -0.01, -0.0, POLI, ang=0.3, alto=0.09)
    guardamonte(m, 0.012, 0.075, 0.0)
    # culata retractil de varillas
    for yy in (0.045, 0.004):
        for s in (-1, 1):
            m.cilindro((s * 0.019, yy, -0.07), (s * 0.019, yy, -0.19), 0.0045, PAVON, lados=8)
    m.caja((0, 0.022, -0.195), (0.046, 0.085, 0.012), GOMA, r=0.005, k=1)
    portafusil(m, -0.06, 0.07)
    return m


def _escopeta():
    m = Malla()
    m.caja((0, 0.03, 0.05), (0.05, 0.074, 0.29), NEGRO, r=0.008)
    m.caja((-0.0255, 0.04, 0.08), (0.002, 0.022, 0.07), HUECO)
    m.caja((0, -0.004, 0.11), (0.03, 0.006, 0.07), PAVON)
    canon(m, 0.19, 0.685, 0.055, 0.0135, GRIS, lados=14)
    m.caja((0, 0.072, 0.42), (0.006, 0.004, 0.5), PAVON)                              # banda ventilada
    m.elipsoide((0, 0.073, 0.672), (0.004, 0.004, 0.004), ACERO, seg=6)
    m.cilindro((0, 0.017, 0.19), (0, 0.017, 0.6), 0.012, NEGRO, lados=12)             # tubo de cargador
    m.cilindro((0, 0.017, 0.6), (0, 0.017, 0.625), 0.014, PAVON, lados=12)
    m.caja((0, 0.036, 0.6), (0.018, 0.04, 0.016), PAVON, r=0.004, k=1)               # abrazadera
    # corredera (pump) con estrias
    m.caja((0, 0.014, 0.36), (0.054, 0.05, 0.17), MADERA, r=0.019)
    for i in range(7):
        m.caja((0, 0.014, 0.295 + i * 0.022), (0.056, 0.035, 0.004), MADERA_OSC, r=0.012, k=1)
    # culata de madera con puno
    perfil = [(-0.09, 0.062), (-0.09, -0.002), (-0.112, -0.045), (-0.15, -0.052), (-0.36, -0.08),
              (-0.36, 0.052), (-0.2, 0.047), (-0.13, 0.058)]
    m.extruir(perfil, -0.022, 0.022, MADERA, col_lado=MADERA)
    for i in range(3):
        for s in (-1, 1):
            m.caja((s * 0.0225, -0.02 - i * 0.008, -0.12 - i * 0.004), (0.002, 0.004, 0.03), MADERA_OSC)
    m.caja((0, -0.014, -0.366), (0.047, 0.136, 0.014), GOMA, r=0.006, k=1)
    guardamonte(m, -0.005, 0.07, -0.002)
    portafusil(m, -0.3, -0.06)
    return m


def _tirador():
    m = Malla()
    # chasis: guardamanos y accion redonda
    m.caja((0, 0.022, 0.21), (0.05, 0.052, 0.27), OLIVO, r=0.016)
    for i in range(5):
        for s in (-1, 1):
            m.caja((s * 0.025, 0.024, 0.12 + i * 0.045), (0.003, 0.016, 0.026), OLIVO_OSC)
    m.cilindro((0, 0.04, -0.09), (0, 0.04, 0.15), 0.02, GRIS, lados=16)
    m.caja((-0.02, 0.048, 0.02), (0.003, 0.016, 0.05), HUECO)
    m.caja((0, 0.012, 0.03), (0.048, 0.04, 0.24), OLIVO, r=0.01)
    # cerrojo
    m.cilindro((-0.012, 0.045, -0.05), (-0.055, 0.02, -0.06), 0.0045, ACERO, lados=8)
    m.elipsoide((-0.058, 0.018, -0.061), (0.011, 0.011, 0.011), PAVON, seg=10)
    # canon pesado con freno
    canon(m, 0.15, 0.77, 0.04, 0.0135, PAVON, r2=0.0105, lados=14)
    freno(m, 0.765, 0.04, 0.03, 0.028, 0.045)
    # culata de tirador con apoyo de mejilla
    perfil = [(-0.07, 0.03), (-0.07, -0.01), (-0.1, -0.075), (-0.128, -0.08), (-0.13, -0.045),
              (-0.155, -0.025), (-0.33, -0.075), (-0.34, 0.06), (-0.26, 0.065), (-0.18, 0.052),
              (-0.12, 0.05)]
    m.extruir(perfil, -0.024, 0.024, OLIVO)
    m.caja((0, 0.07, -0.24), (0.032, 0.018, 0.12), OLIVO_OSC, r=0.006, k=1)
    m.caja((0, -0.008, -0.347), (0.05, 0.14, 0.016), GOMA, r=0.006, k=1)
    cargador(m, 0.11, -0.005, PAVON, largo=0.07, curva=0.0, ancho=0.03, prof=0.075)
    guardamonte(m, -0.05, 0.05, -0.006, OLIVO_OSC)
    mira_telescopica(m, -0.1, 0.27, 0.112, 0.0165)
    for z in (0.0, 0.17):
        m.caja((0, 0.072, z), (0.02, 0.03, 0.018), PAVON, r=0.003, k=1)
    # bipode plegado
    for s in (-1, 1):
        m.cilindro((s * 0.012, -0.005, 0.3), (s * 0.014, -0.012, 0.47), 0.005, PAVON, lados=8)
    m.caja((0, -0.003, 0.3), (0.034, 0.012, 0.02), PAVON, r=0.003, k=1)
    portafusil(m, -0.28, -0.05)
    return m


def _pistola():
    m = Malla()
    m.caja((0, 0.042, 0.06), (0.028, 0.03, 0.17), NEGRO, r=0.0045)            # corredera
    for i in range(6):
        for s in (-1, 1):
            m.caja((s * 0.014, 0.042, -0.018 + i * 0.006), (0.002, 0.022, 0.0025), HUECO)
    m.caja((0, 0.0575, 0.05), (0.014, 0.002, 0.035), HUECO)                     # ventana
    m.caja((0, 0.017, 0.07), (0.025, 0.022, 0.14), POLI, r=0.004)               # armazon
    m.caja((0, 0.007, 0.12), (0.02, 0.006, 0.04), oscuro(POLI, 0.7))           # riel
    canon(m, 0.14, 0.148, 0.044, 0.0065, PAVON, lados=10)
    m.caja((0, 0.06, -0.017), (0.022, 0.008, 0.008), PAVON)                    # alza
    m.caja((0, 0.0605, 0.136), (0.004, 0.008, 0.006), PAVON)                   # guion
    m.caja((0, 0.03, -0.03), (0.01, 0.014, 0.01), PAVON, r=0.003, k=1)         # martillo
    empunadura(m, -0.002, 0.012, POLI, ang=0.24, ancho=0.028, alto=0.088, dedos=False)
    m.caja((0, -0.076, -0.025), (0.03, 0.008, 0.045), PAVON, r=0.003, k=1)     # base de cargador
    guardamonte(m, 0.015, 0.06, 0.008)
    return m


def _cuerno():
    m = Malla()
    m.caja((0, 0.028, 0.08), (0.048, 0.07, 0.32), ACERO, r=0.006)
    m.caja((0, 0.064, 0.06), (0.044, 0.022, 0.25), ACERO, r=0.01)               # tapa
    m.caja((0, 0.07, -0.07), (0.01, 0.012, 0.02), ACERO, r=0.003, k=1)          # retén de tapa
    m.caja((-0.0245, 0.046, 0.1), (0.002, 0.018, 0.075), HUECO)
    m.caja((-0.028, 0.05, 0.18), (0.012, 0.01, 0.02), ACERO, r=0.003, k=1)      # manija de carga
    m.caja((-0.0255, 0.03, 0.04), (0.003, 0.012, 0.15), ACERO)                 # selector largo
    for z in (-0.02, 0.06, 0.16, 0.2):
        for s in (-1, 1):
            m.elipsoide((s * 0.0245, 0.0, z), (0.002, 0.003, 0.003), PAVON, seg=6)
    # guardamanos de madera
    m.caja((0, 0.024, 0.31), (0.055, 0.05, 0.16), MADERA, r=0.016)
    for i in range(2):
        for s in (-1, 1):
            m.caja((s * 0.0275, 0.026, 0.28 + i * 0.05), (0.002, 0.012, 0.03), MADERA_OSC)
    m.cilindro((0, 0.064, 0.24), (0, 0.064, 0.41), 0.0135, MADERA, lados=12)
    m.caja((0, 0.053, 0.425), (0.024, 0.034, 0.03), ACERO, r=0.004, k=1)        # bloque de gases
    canon(m, 0.41, 0.6, 0.048, 0.0095, PAVON)
    m.cilindro((0, 0.048, 0.598), (0, 0.048, 0.625), 0.012, PAVON, lados=10, col_tapa=HUECO)
    m.caja((0, 0.056, 0.54), (0.022, 0.016, 0.022), ACERO, r=0.003, k=1)        # mira delantera
    for s in (-1, 1):
        m.caja((s * 0.008, 0.074, 0.54), (0.004, 0.026, 0.01), ACERO)
    m.caja((0, 0.07, 0.54), (0.003, 0.022, 0.003), PAVON)
    m.caja((0, 0.078, 0.215), (0.026, 0.006, 0.05), ACERO, r=0.002, k=1)        # alza
    m.caja((0, 0.085, 0.2), (0.022, 0.01, 0.006), ACERO)
    cargador(m, 0.14, -0.01, c(64, 52, 40), largo=0.16, curva=0.7, ancho=0.026, prof=0.055)
    empunadura(m, -0.01, -0.006, MADERA, ang=0.34, dedos=False)
    guardamonte(m, 0.02, 0.1, -0.005, ACERO, ACERO)
    perfil = [(-0.08, 0.06), (-0.08, 0.0), (-0.12, -0.022), (-0.345, -0.082), (-0.35, 0.032),
              (-0.32, 0.036), (-0.12, 0.064)]
    m.extruir(perfil, -0.021, 0.021, MADERA)
    m.caja((0, -0.025, -0.351), (0.044, 0.118, 0.008), ACERO, r=0.003, k=1)
    for s in (-1, 1):
        m.caja((s * 0.0215, 0.01, -0.2), (0.002, 0.012, 0.18), MADERA_OSC)
    portafusil(m, -0.3, -0.03)
    return m


def _lanzagranadas():
    m = Malla()
    m.caja((0, 0.035, 0.03), (0.062, 0.09, 0.2), OLIVO, r=0.012)
    # tambor revolver
    m.cilindro((0, 0.03, -0.005), (0, 0.03, 0.135), 0.052, OLIVO_OSC, lados=18, col_tapa=PAVON)
    for k in range(6):
        a = k * math.pi / 3
        m.cilindro((math.cos(a) * 0.05, 0.03 + math.sin(a) * 0.05, 0.0),
                   (math.cos(a) * 0.05, 0.03 + math.sin(a) * 0.05, 0.13), 0.012, PAVON, lados=8)
    m.cilindro((0, 0.03, -0.02), (0, 0.03, 0.15), 0.012, ACERO, lados=8)
    # tubo
    canon(m, 0.135, 0.47, 0.055, 0.038, NEGRO, lados=18)
    m.cilindro((0, 0.055, 0.465), (0, 0.055, 0.49), 0.043, PAVON, lados=18, col_tapa=HUECO)
    for z in (0.2, 0.4):
        m.cilindro((0, 0.055, z), (0, 0.055, z + 0.012), 0.04, PAVON, lados=18)
    riel(m, 0.18, 0.43, 0.093, 0.02)
    # alza de hoja y guion
    m.caja((0, 0.098, 0.07), (0.03, 0.01, 0.04), PAVON, r=0.003, k=1)
    for s in (-1, 1):
        m.caja((s * 0.011, 0.115, 0.07), (0.004, 0.03, 0.03), PAVON)
    m.caja((0, 0.112, 0.07), (0.018, 0.004, 0.004), PAVON)
    m.caja((0, 0.11, 0.42), (0.004, 0.024, 0.004), PAVON)
    # empunaduras
    empunadura(m, -0.03, -0.005, NEGRO, ang=0.28)
    guardamonte(m, -0.01, 0.06, -0.005, NEGRO)
    m.cilindro((0, 0.02, 0.26), (0, -0.075, 0.25), 0.016, NEGRO, lados=10)
    for i in range(3):
        m.cilindro((0, -0.01 - i * 0.02, 0.258), (0, -0.016 - i * 0.02, 0.257), 0.0175, GOMA, lados=10)
    # culata plegable esqueletica
    for yy in (0.06, -0.02):
        m.caja((0, yy, -0.18), (0.016, 0.014, 0.2), PAVON, r=0.004, k=1)
    m.caja((0, 0.02, -0.285), (0.045, 0.11, 0.016), GOMA, r=0.006, k=1)
    m.cilindro((-0.012, 0.06, -0.075), (0.012, 0.06, -0.075), 0.01, PAVON, lados=10)
    return m


def _lanzacohetes():
    m = Malla()
    canon(m, -0.37, 0.62, 0.06, 0.042, OLIVO, lados=18)
    m.cilindro((0, 0.06, -0.42), (0, 0.06, -0.37), 0.052, OLIVO_OSC, r2=0.043, lados=18, col_tapa=HUECO)
    for z in (-0.3, 0.1, 0.52):
        m.cilindro((0, 0.06, z), (0, 0.06, z + 0.03), 0.0445, NEGRO, lados=18)
    # cohete
    m.cilindro((0, 0.06, 0.6), (0, 0.06, 0.69), 0.026, OLIVO_OSC, lados=12)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        m.caja((math.cos(a) * 0.03, 0.06 + math.sin(a) * 0.03, 0.645), (0.004, 0.004, 0.06), OLIVO_OSC)
    m.elipsoide((0, 0.06, 0.74), (0.06, 0.06, 0.065), c(58, 64, 44), seg=18)
    m.cilindro((0, 0.06, 0.765), (0, 0.06, 0.9), 0.05, c(58, 64, 44), r2=0.016, lados=18)
    m.cilindro((0, 0.06, 0.9), (0, 0.06, 0.935), 0.013, NEGRO, r2=0.006, lados=10)
    # mira optica lateral y miras
    m.caja((-0.05, 0.12, 0.25), (0.03, 0.06, 0.06), NEGRO, r=0.006)
    m.cilindro((-0.05, 0.13, 0.21), (-0.05, 0.13, 0.29), 0.012, NEGRO, lados=10, col_tapa=VIDRIO)
    m.caja((-0.03, 0.095, 0.25), (0.03, 0.012, 0.03), PAVON)
    m.caja((0, 0.11, -0.05), (0.004, 0.025, 0.004), PAVON)
    m.caja((0, 0.105, 0.4), (0.004, 0.02, 0.004), PAVON)
    # empunaduras
    empunadura(m, 0.04, 0.02, NEGRO, ang=0.2)
    guardamonte(m, 0.05, 0.11, 0.02, NEGRO)
    m.cilindro((0, 0.025, 0.3), (0, -0.075, 0.3), 0.016, NEGRO, lados=10)
    m.caja((0, 0.02, 0.0), (0.03, 0.02, 0.1), OLIVO_OSC, r=0.005, k=1)
    # correa
    for z in (-0.25, 0.5):
        m.cilindro((0.035, 0.06, z - 0.01), (0.035, 0.06, z + 0.01), 0.012, PAVON, lados=8)
    return m


def _ametralladora():
    m = Malla()
    m.caja((0, 0.03, 0.06), (0.06, 0.1, 0.38), OLIVO, r=0.008)
    m.caja((0, 0.078, 0.05), (0.052, 0.022, 0.17), NEGRO, r=0.006)              # tapa de alimentacion
    m.cilindro((-0.026, 0.078, -0.035), (0.026, 0.078, -0.035), 0.006, PAVON, lados=8)
    m.caja((-0.031, 0.04, 0.12), (0.003, 0.02, 0.07), HUECO)
    m.caja((-0.035, 0.03, 0.19), (0.014, 0.012, 0.022), PAVON, r=0.003, k=1)
    # canon con protector perforado
    canon(m, 0.24, 0.6, 0.045, 0.011, PAVON)
    m.cilindro((0, 0.045, 0.24), (0, 0.045, 0.4), 0.021, NEGRO, lados=14, col_tapa=PAVON)
    for i in range(5):
        for k in range(6):
            a = k * math.pi / 3
            m.caja((math.cos(a) * 0.021, 0.045 + math.sin(a) * 0.021, 0.26 + i * 0.03),
                   (0.006, 0.006, 0.01), HUECO)
    apagallamas(m, 0.595, 0.635, 0.045, 0.0135)
    m.caja((0, 0.085, 0.45), (0.004, 0.022, 0.004), PAVON)
    # asa de transporte
    m.caja((0, 0.1, 0.25), (0.012, 0.01, 0.08), NEGRO, r=0.004, k=1)
    for z in (0.215, 0.285):
        m.caja((0, 0.085, z), (0.01, 0.025, 0.01), NEGRO)
    # alza
    m.caja((0, 0.096, 0.0), (0.026, 0.012, 0.03), PAVON)
    for s in (-1, 1):
        m.caja((s * 0.009, 0.115, -0.005), (0.006, 0.028, 0.012), PAVON)
    # caja de municion con cinta
    m.caja((0.012, -0.065, 0.12), (0.1, 0.1, 0.11), c(60, 64, 46), r=0.01)
    m.caja((0.012, -0.02, 0.12), (0.06, 0.012, 0.03), NEGRO, r=0.004, k=1)
    for i in range(5):
        m.caja((0.06 - i * 0.012, -0.01 + i * 0.008, 0.12), (0.01, 0.006, 0.028), c(170, 140, 60))
    m.caja((0.0625, -0.07, 0.12), (0.002, 0.05, 0.06), oscuro(OLIVO, 0.8))
    empunadura(m, -0.0, -0.015, NEGRO, ang=0.3)
    guardamonte(m, 0.02, 0.06, -0.005, NEGRO)
    perfil = [(-0.12, 0.06), (-0.12, -0.03), (-0.21, -0.03), (-0.31, -0.07), (-0.315, 0.05), (-0.2, 0.05)]
    m.extruir(perfil, -0.022, 0.022, NEGRO)
    m.caja((0, 0.0, -0.32), (0.046, 0.13, 0.014), GOMA, r=0.006, k=1)
    # bipode
    m.caja((0, 0.02, 0.55), (0.03, 0.014, 0.02), PAVON, r=0.003, k=1)
    for s in (-1, 1):
        m.cilindro((s * 0.014, 0.015, 0.55), (s * 0.032, -0.12, 0.6), 0.005, PAVON, lados=8)
        m.elipsoide((s * 0.032, -0.124, 0.6), (0.009, 0.006, 0.009), GOMA, seg=8)
    return m


def _carabina():
    m = Malla()
    m.caja((0, 0.008, 0.03), (0.044, 0.05, 0.16), NEGRO, r=0.005)
    m.caja((0, 0.05, 0.06), (0.048, 0.042, 0.25), NEGRO, r=0.006)
    m.caja((-0.0245, 0.05, 0.08), (0.002, 0.016, 0.045), HUECO)
    m.caja((0, 0.066, -0.06), (0.03, 0.01, 0.022), PAVON, r=0.003, k=1)
    m.caja((0, -0.02, 0.11), (0.04, 0.038, 0.06), NEGRO, r=0.004)
    riel(m, -0.05, 0.18, 0.071)
    # guardamanos M-LOK
    m.caja((0, 0.04, 0.26), (0.054, 0.056, 0.15), GRIS, r=0.012)
    for i in range(3):
        for s in (-1, 1):
            m.caja((s * 0.027, 0.03, 0.215 + i * 0.04), (0.003, 0.01, 0.026), HUECO)
    riel(m, 0.19, 0.33, 0.068, 0.02)
    canon(m, 0.33, 0.42, 0.042, 0.009)
    m.cilindro((0, 0.042, 0.415), (0, 0.042, 0.455), 0.0145, PAVON, lados=12, col_tapa=HUECO)
    # mira de punto rojo tubular
    m.caja((0, 0.079, 0.08), (0.022, 0.01, 0.05), PAVON, r=0.002, k=1)
    m.cilindro((0, 0.098, 0.05), (0, 0.098, 0.11), 0.017, NEGRO, lados=16, col_tapa=VIDRIO)
    m.cilindro((0, 0.098, 0.105), (0, 0.098, 0.115), 0.019, NEGRO, lados=16, col_tapa=VIDRIO)
    m.cilindro((0.017, 0.098, 0.08), (0.025, 0.098, 0.08), 0.007, PAVON, lados=8)
    m.cilindro((0, 0.115, 0.08), (0, 0.122, 0.08), 0.007, PAVON, lados=8)
    cargador(m, 0.11, -0.035, POLI, largo=0.11, curva=0.26)
    empunadura(m, 0.0, -0.012, POLI, ang=0.32)
    guardamonte(m, 0.02, 0.08, -0.002)
    culata_tubo(m, -0.05, 0.045, POLI, 0.18)
    m.cilindro((0, 0.04, 0.28), (0, -0.04, 0.28), 0.014, POLI, lados=10)       # agarre vertical
    return m


def _mg():
    m = Malla()
    m.caja((0, 0.04, 0.05), (0.09, 0.12, 0.42), NEGRO, r=0.01)
    for i in range(6):
        for s in (-1, 1):
            m.elipsoide((s * 0.045, 0.0 + (i % 2) * 0.07, -0.1 + (i // 2) * 0.14), (0.003, 0.005, 0.005),
                        PAVON, seg=6)
    m.caja((0, 0.104, 0.1), (0.07, 0.012, 0.2), PAVON, r=0.004, k=1)
    m.cilindro((0, 0.05, 0.26), (0, 0.05, 0.45), 0.032, NEGRO, lados=16)
    for i in range(4):
        for k in range(8):
            a = k * math.pi / 4
            m.caja((math.cos(a) * 0.032, 0.05 + math.sin(a) * 0.032, 0.29 + i * 0.04), (0.007, 0.007, 0.012),
                   HUECO)
    canon(m, 0.45, 0.89, 0.05, 0.019, PAVON, lados=14)
    m.cilindro((0, 0.05, 0.885), (0, 0.05, 0.95), 0.026, PAVON, r2=0.031, lados=14, col_tapa=HUECO)
    m.caja((0, 0.11, 0.0), (0.03, 0.012, 0.03), PAVON)
    for s in (-1, 1):
        m.caja((s * 0.011, 0.13, -0.005), (0.006, 0.04, 0.012), PAVON)
    m.caja((0, 0.085, 0.46), (0.03, 0.02, 0.03), PAVON, r=0.003, k=1)
    m.caja((0, 0.11, 0.46), (0.004, 0.03, 0.004), PAVON)
    # caja de municion y cinta
    m.caja((0.085, -0.02, 0.1), (0.09, 0.12, 0.15), OLIVO, r=0.008)
    m.caja((0.085, 0.045, 0.1), (0.05, 0.008, 0.016), PAVON, r=0.003, k=1)
    for i in range(6):
        m.caja((0.05 - i * 0.006, 0.05 + i * 0.002, 0.07 + i * 0.012), (0.012, 0.008, 0.008), c(170, 140, 60))
    # asas de pala y gatillo de mariposa
    m.caja((0, 0.03, -0.18), (0.08, 0.06, 0.04), NEGRO, r=0.008)
    for s in (-1, 1):
        m.cilindro((s * 0.035, -0.06, -0.225), (s * 0.035, 0.06, -0.225), 0.013, GOMA, lados=10)
        m.cilindro((s * 0.035, 0.0, -0.2), (s * 0.035, 0.0, -0.225), 0.008, PAVON, lados=8)
    m.caja((0, 0.0, -0.21), (0.04, 0.02, 0.006), PAVON, r=0.003, k=1)
    return m


def _revolver():
    m = Malla()
    canon(m, 0.045, 0.2, 0.045, 0.0085, GRIS)
    m.caja((0, 0.055, 0.12), (0.008, 0.006, 0.15), GRIS, r=0.002, k=1)
    m.caja((0, 0.03, 0.095), (0.014, 0.012, 0.09), GRIS, r=0.004, k=1)
    m.cilindro((0, 0.033, -0.005), (0, 0.033, 0.05), 0.021, GRIS, lados=14, col_tapa=PAVON)
    for k in range(6):
        a = k * math.pi / 3 + math.pi / 6
        m.caja((math.cos(a) * 0.021, 0.033 + math.sin(a) * 0.021, 0.022), (0.004, 0.004, 0.034), PAVON)
    m.caja((0, 0.028, 0.02), (0.02, 0.05, 0.09), GRIS, r=0.004)
    m.caja((0, 0.052, -0.04), (0.006, 0.012, 0.022), PAVON, r=0.002, k=1)      # martillo
    m.caja((0, 0.061, 0.19), (0.003, 0.01, 0.01), PAVON)
    empunadura(m, -0.025, 0.006, MADERA, ang=0.45, ancho=0.03, alto=0.085, dedos=False)
    for s in (-1, 1):
        m.elipsoide((s * 0.015, -0.035, -0.04), (0.002, 0.004, 0.004), ORO, seg=6)
    guardamonte(m, -0.005, 0.035, 0.008, GRIS)
    return m


def _antimaterial():
    m = Malla()
    m.caja((0, 0.03, 0.06), (0.06, 0.1, 0.5), TAN, r=0.012)
    for i in range(6):
        for s in (-1, 1):
            m.caja((s * 0.03, 0.025, 0.15 + i * 0.03), (0.003, 0.04, 0.012), oscuro(TAN, 0.5))
    m.caja((-0.0305, 0.06, -0.02), (0.002, 0.02, 0.08), HUECO)
    m.cilindro((-0.02, 0.065, -0.1), (-0.06, 0.04, -0.11), 0.006, ACERO, lados=8)
    m.elipsoide((-0.064, 0.038, -0.112), (0.013, 0.013, 0.013), PAVON, seg=10)
    riel(m, -0.18, 0.3, 0.08, 0.024)
    # canon estriado y freno doble
    canon(m, 0.3, 0.9, 0.045, 0.0175, PAVON, lados=16)
    for k in range(6):
        a = k * math.pi / 3
        m.caja((math.cos(a) * 0.0172, 0.045 + math.sin(a) * 0.0172, 0.55), (0.004, 0.004, 0.38), HUECO)
    freno(m, 0.89, 0.045, 0.062, 0.05, 0.09)
    # culata con monopie
    perfil = [(-0.19, 0.08), (-0.19, -0.03), (-0.26, -0.05), (-0.41, -0.07), (-0.42, 0.06), (-0.3, 0.075)]
    m.extruir(perfil, -0.027, 0.027, TAN)
    m.caja((0, 0.09, -0.32), (0.036, 0.02, 0.12), oscuro(TAN, 0.7), r=0.006, k=1)
    m.caja((0, 0.0, -0.426), (0.056, 0.15, 0.016), GOMA, r=0.006, k=1)
    m.cilindro((0, -0.05, -0.36), (0, -0.11, -0.36), 0.008, PAVON, lados=8)
    cargador(m, 0.08, -0.02, PAVON, largo=0.1, curva=0.0, ancho=0.04, prof=0.085)
    empunadura(m, -0.04, -0.02, NEGRO, ang=0.3, ancho=0.032)
    guardamonte(m, -0.02, 0.04, -0.02, NEGRO)
    mira_telescopica(m, -0.12, 0.25, 0.123, 0.02)
    for z in (-0.02, 0.15):
        m.caja((0, 0.093, z), (0.024, 0.03, 0.02), PAVON, r=0.003, k=1)
    # bipode desplegado
    m.caja((0, 0.0, 0.48), (0.04, 0.02, 0.03), PAVON, r=0.004, k=1)
    for s in (-1, 1):
        m.cilindro((s * 0.015, -0.005, 0.48), (s * 0.05, -0.16, 0.54), 0.0065, PAVON, lados=8)
        m.elipsoide((s * 0.05, -0.165, 0.54), (0.012, 0.007, 0.012), GOMA, seg=8)
    return m


def _botiquin():
    m = Malla()
    m.caja((0, -0.02, 0.06), (0.22, 0.17, 0.09), c(170, 30, 30), r=0.022)
    m.caja((0, -0.02, 0.06), (0.226, 0.176, 0.006), c(120, 20, 20), r=0.003, k=1)   # cierre
    m.caja((0, -0.02, 0.106), (0.11, 0.035, 0.006), c(235, 235, 230), r=0.002, k=1)
    m.caja((0, -0.02, 0.106), (0.035, 0.11, 0.006), c(235, 235, 230), r=0.002, k=1)
    m.caja((0, 0.072, 0.06), (0.08, 0.014, 0.03), NEGRO, r=0.006, k=1)
    for s in (-1, 1):
        m.caja((s * 0.045, 0.067, 0.06), (0.012, 0.02, 0.024), NEGRO, r=0.004, k=1)
        m.caja((s * 0.07, -0.02, 0.06), (0.03, 0.172, 0.094), c(150, 26, 26), r=0.01, k=1)
    m.elipsoide((0.1, 0.06, 0.06), (0.008, 0.008, 0.006), c(200, 200, 200), seg=6)
    return m


def _radio():
    m = Malla()
    m.caja((0, 0.03, 0.02), (0.075, 0.17, 0.05), NEGRO, r=0.01)
    m.caja((0, 0.03, -0.008), (0.03, 0.1, 0.012), PAVON, r=0.003, k=1)           # clip
    m.cilindro((0.022, 0.115, 0.02), (0.022, 0.14, 0.02), 0.009, GOMA, lados=10)
    m.cilindro((0.022, 0.14, 0.02), (0.022, 0.3, 0.02), 0.006, GOMA, r2=0.004, lados=8)
    m.cilindro((-0.018, 0.115, 0.02), (-0.018, 0.128, 0.02), 0.008, PAVON, lados=10)
    m.cilindro((0.0, 0.115, 0.02), (0.0, 0.124, 0.02), 0.006, PAVON, lados=10)
    m.caja((0, 0.07, 0.0455), (0.056, 0.042, 0.004), GOMA, r=0.002, k=1)          # marco de pantalla
    for i in range(3):
        for j in range(3):
            m.caja((-0.016 + j * 0.016, 0.005 - i * 0.014, 0.0465), (0.011, 0.009, 0.005), GRIS, r=0.002, k=1)
    for i in range(4):
        m.caja((0, -0.04 - i * 0.008, 0.0455), (0.05, 0.003, 0.002), HUECO)
    m.caja((-0.039, 0.05, 0.02), (0.006, 0.03, 0.016), GOMA, r=0.002, k=1)        # PTT
    return m


# ------------------------------------------------------------------ cuerpo a cuerpo
def _hoja(m, z0, largo, alto, grosor, col, punta=0.35, lomo=0.0):
    """Hoja con filo y punta (perfil en z, y)."""
    perfil = [(z0, alto * 0.5), (z0 + largo * (1 - punta), alto * 0.5 + lomo),
              (z0 + largo, alto * 0.15), (z0 + largo * (1 - punta * 0.4), -alto * 0.35),
              (z0 + largo * 0.15, -alto * 0.5), (z0, -alto * 0.45)]
    m.extruir(perfil, -grosor / 2, grosor / 2, col)
    m.caja((0, alto * 0.25, z0 + largo * 0.4), (grosor * 1.04, alto * 0.05, largo * 0.6), oscuro(col, 0.75))


def _cuchillo():
    m = Malla()
    m.caja((0, 0, 0.075), (0.022, 0.028, 0.1), NEGRO, r=0.009)
    for i in range(4):
        m.caja((0, 0, 0.04 + i * 0.022), (0.024, 0.03, 0.004), oscuro(NEGRO, 0.6), r=0.008, k=1)
    m.caja((0, 0.004, 0.128), (0.026, 0.05, 0.008), PAVON, r=0.003, k=1)
    m.cilindro((0, 0, 0.022), (0, 0, 0.03), 0.013, PAVON, lados=8)
    _hoja(m, 0.13, 0.16, 0.034, 0.006, c(190, 192, 196), lomo=0.004)
    return m


def _cuchillo_cocina():
    m = Malla()
    m.caja((0, 0, 0.07), (0.022, 0.028, 0.1), c(60, 40, 28), r=0.009)
    for z in (0.045, 0.075, 0.1):
        m.cilindro((-0.012, 0.0, z), (0.012, 0.0, z), 0.0035, ACERO, lados=6)
    m.caja((0, 0.002, 0.122), (0.012, 0.032, 0.006), ACERO, r=0.002, k=1)
    perfil = [(0.122, 0.022), (0.27, 0.025), (0.32, 0.016), (0.33, 0.006), (0.31, -0.012), (0.124, -0.02)]
    m.extruir(perfil, -0.0035, 0.0035, c(200, 202, 206))
    return m


def _bate():
    m = Malla()
    m.cilindro((0, 0, -0.03), (0, 0, 0.12), 0.017, c(30, 26, 22), lados=12)
    m.cilindro((0, 0, 0.12), (0, 0, 0.5), 0.019, c(170, 128, 80), r2=0.033, lados=14)
    m.cilindro((0, 0, 0.5), (0, 0, 0.58), 0.033, c(165, 122, 76), lados=14)
    m.elipsoide((0, 0, 0.58), (0.033, 0.033, 0.012), c(165, 122, 76), seg=14, y0=0.0)
    m.cilindro((0, 0, -0.04), (0, 0, -0.03), 0.026, c(30, 26, 22), lados=12)
    for i in range(4):
        m.cilindro((0, 0, -0.02 + i * 0.035), (0, 0, -0.005 + i * 0.035), 0.0185, c(20, 18, 16), lados=12)
    return m


def _machete(oro=False):
    hoja = ORO if oro else c(178, 182, 186)
    mango = c(110, 20, 30) if oro else c(30, 26, 22)
    a, b = Malla(), Malla()
    perfil = [(-0.005, 0.018), (0.12, 0.018), (0.13, 0.008), (0.13, -0.02), (0.11, -0.024), (0.02, -0.02),
              (-0.005, -0.03), (-0.01, -0.012)]
    a.extruir(perfil, -0.015, 0.015, mango)
    for z in (0.03, 0.09):
        a.cilindro((-0.016, 0.0, z), (0.016, 0.0, z), 0.004, ACERO if not oro else ORO, lados=6)
    perfil = [(0.125, 0.042), (0.48, 0.05), (0.565, 0.035), (0.585, 0.0), (0.53, -0.022), (0.3, -0.02),
              (0.125, -0.016)]
    with b.local(T(0, 0.012, 0)):
        b.extruir(perfil, -0.004, 0.004, hoja)
        b.caja((0, 0.04, 0.3), (0.0085, 0.006, 0.34), oscuro(hoja, 0.8))
    return a, b


def _hacha():
    m = Malla()
    m.cilindro((0, 0, -0.04), (0, 0, 0.56), 0.017, c(150, 30, 26), r2=0.015, lados=10)
    m.cilindro((0, 0, -0.04), (0, 0, 0.08), 0.019, NEGRO, lados=10)
    perfil = [(0.47, 0.0), (0.53, 0.0), (0.545, 0.07), (0.56, 0.15), (0.5, 0.155), (0.455, 0.07)]
    m.extruir(perfil, -0.012, 0.012, c(170, 172, 176))
    m.caja((0, 0.145, 0.507), (0.026, 0.012, 0.06), c(210, 212, 216))
    m.caja((0, -0.03, 0.5), (0.03, 0.07, 0.05), c(150, 152, 156), r=0.006, k=1)
    return m


def _tubo():
    m = Malla()
    m.cilindro((0, 0, -0.02), (0, 0, 0.54), 0.017, c(118, 120, 116), lados=10, col_tapa=HUECO)
    m.cilindro((0, 0, 0.52), (0, 0, 0.58), 0.024, c(96, 98, 94), lados=8, col_tapa=HUECO)
    m.cilindro((0, 0, 0.0), (0, 0, 0.12), 0.019, c(48, 40, 36), lados=10)       # cinta de agarre
    m.elipsoide((0.012, 0.01, 0.3), (0.008, 0.004, 0.03), c(110, 60, 40), seg=6)  # oxido
    return m


def _sarten():
    m = Malla()
    m.caja((0, 0, 0.09), (0.028, 0.016, 0.2), c(30, 30, 30), r=0.007)
    m.cilindro((0, 0, -0.01), (0, 0, 0.0), 0.006, ACERO, lados=8)
    with m.local(T(0, 0, 0.32) @ Rx(math.pi / 2)):
        m.cilindro((0, -0.012, 0), (0, 0.006, 0), 0.105, c(45, 45, 48), lados=20)
        m.cilindro((0, 0.006, 0), (0, 0.022, 0), 0.105, c(45, 45, 48), r2=0.118, lados=20, tapas=False)
        m.cilindro((0, -0.0121, 0), (0, -0.0122, 0), 0.07, c(80, 80, 84), lados=20)
    return m


def _martillo():
    m = Malla()
    m.caja((0, 0, 0.13), (0.026, 0.03, 0.3), c(120, 84, 50), r=0.011)
    m.caja((0, 0, 0.04), (0.03, 0.034, 0.1), GOMA, r=0.012)
    m.cilindro((0, 0.035, 0.27), (0, 0.095, 0.27), 0.017, c(80, 82, 86), lados=10)
    m.cilindro((0, -0.005, 0.27), (0, 0.035, 0.27), 0.019, c(80, 82, 86), lados=10)
    for s in (-1, 1):
        m.extruir([(0.0, 0.0), (0.012, 0.0), (0.03, -0.05), (0.022, -0.06)], s * 0.002, s * 0.012,
                  c(80, 82, 86), eje="x")
    return m


# ------------------------------------------------------------------ registro
_ARMAS = {"rifle": _rifle, "subfusil": _subfusil, "escopeta": _escopeta, "tirador": _tirador,
          "pistola": _pistola, "cuerno": _cuerno, "lanzagranadas": _lanzagranadas,
          "lanzacohetes": _lanzacohetes, "ametralladora": _ametralladora, "carabina": _carabina,
          "mg": _mg, "revolver": _revolver, "antimaterial": _antimaterial, "botiquin": _botiquin,
          "radio": _radio}
_MELEE = {"cuchillo": _cuchillo, "cuchillo_cocina": _cuchillo_cocina, "bate": _bate,
          "hacha": _hacha, "tubo": _tubo, "sarten": _sarten, "martillo": _martillo}

# extras emisivos (cajas normales): punto rojo y pantalla de radio
_EXTRAS = {
    "carabina": [((0, 0.098, 0.0485), (0.006, 0.006, 0.002), (0.95, 0.15, 0.1), 1.0)],
    "radio": [((0, 0.07, 0.047), (0.05, 0.035, 0.006), (0.35, 0.95, 0.45), 0.8)],
}

_TIPOS = {}
_CACHE = {}


def _definir(nombre, fn, clasico=None):
    if nombre not in _TIPOS:
        lod = None
        if clasico is not None:
            lod = mallas.definir("arma_lod:" + nombre, lambda: mallas.desde_piezas(clasico()))
        _TIPOS[nombre] = mallas.definir("arma:" + nombre, fn, lod=lod)
    return _TIPOS[nombre]


def _pieza_malla(t, emis=0.0):
    return (np.eye(4, dtype="f4"), mallas.color((1.0, 1.0, 1.0), emis, t))


def piezas(modelo, clasico=None):
    """Lista de piezas (matriz, color) del arma detallada, o None si no hay version detallada.

    clasico: funcion que da las piezas de cajas del modelo (para el nivel de detalle lejano)."""
    if modelo in _CACHE:
        return _CACHE[modelo]
    res = None
    if modelo in _ARMAS:
        res = [_pieza_malla(_definir(modelo, _ARMAS[modelo], clasico))]
        for off, tam, col, emis in _EXTRAS.get(modelo, []):
            res.append(((T(*off) @ np.diag((*tam, 1.0)).astype("f4")).astype("f4"), (*col, emis)))
    elif modelo in _MELEE:
        res = [_pieza_malla(_definir(modelo, _MELEE[modelo], clasico))]
    elif modelo in ("machete", "machete_oro"):
        oro = modelo == "machete_oro"
        partes = {}

        def parte(i):
            if modelo not in partes:
                partes[modelo] = _machete(oro)
            return partes[modelo][i]
        ta = _definir(modelo + ":mango", lambda: parte(0))
        tb = _definir(modelo + ":hoja", lambda: parte(1))
        res = [_pieza_malla(ta), _pieza_malla(tb, 0.6 if oro else 0.0)]
    _CACHE[modelo] = res
    return res
