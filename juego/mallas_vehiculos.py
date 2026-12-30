"""Vehiculos detallados hechos por codigo (mismas medidas que los de cajas).

Cada vehiculo son dos mallas locales (origen en el suelo, +Z al frente):
  - "pintura": la carroceria, en blanco; el color de la instancia le da el color del vehiculo (o quemado).
  - "fijo": llantas, cristales, defensas, rejillas... con su color en los vertices.
Los faros siguen siendo cajas emisivas. La torreta (escudo + ametralladora) es otra malla local.
"""
import math

import numpy as np

from . import mallas, mallas_armas
from .mallas import Malla
from .mat import Rx, Ry, T


def c(r, g, b):
    return (r / 255, g / 255, b / 255)


B = (1.0, 1.0, 1.0)
LLANTA = c(24, 24, 24)
CARA_LLANTA = c(34, 34, 34)
RIN = c(110, 112, 110)
RIN_OSC = c(60, 62, 60)
CROMO = c(175, 178, 182)
NEGRO = c(28, 28, 30)
PLASTICO = c(40, 40, 42)
VIDRIO = c(30, 38, 46)
VIDRIO_POLAR = c(14, 15, 18)
CALAVERA = c(150, 20, 18)
AMBAR = c(200, 120, 30)
HUECO = c(10, 10, 10)

_m = mallas.material_color
_m(LLANTA, 0.88, 0, "goma"); _m(CARA_LLANTA, 0.85, 0, "goma"); _m(RIN, 0.35, 1.0, "metal")
_m(RIN_OSC, 0.5, 1.0, "metal"); _m(CROMO, 0.12, 1.0); _m(NEGRO, 0.55, 0, "plastico")
_m(PLASTICO, 0.6, 0, "plastico"); _m(VIDRIO, 0.04); _m(VIDRIO_POLAR, 0.04); _m(CALAVERA, 0.2)
_m(AMBAR, 0.2); _m(HUECO, 0.95)


def g(k):
    return (k, k, k)


# ------------------------------------------------------------------ piezas
def rueda(m, x, zc, yc, r, ancho, rin=RIN, lado=1):
    """Llanta a lo largo de X centrada en (x, yc, zc); lado = +1/-1 indica la cara exterior."""
    a, b = x - ancho / 2, x + ancho / 2
    m.cilindro((a, yc, zc), (b, yc, zc), r * 0.97, LLANTA, lados=20, tapas=False)
    for xx in (a, b):     # flancos redondeados
        s = 1 if xx > x else -1
        m.cilindro((xx - s * 0.02, yc, zc), (xx + s * 0.015, yc, zc), r * 0.97, CARA_LLANTA, r2=r * 0.86,
                   lados=20, col_tapa=CARA_LLANTA)
    for k in range(14):       # dibujo de la banda
        ang = k * 2 * math.pi / 14
        with m.local(T(x, yc, zc) @ Rx(ang)):
            m.caja((0, r * 0.97, 0), (ancho * 0.9, 0.03, r * 0.18), HUECO)
    xr = x + lado * (ancho / 2 + 0.012)
    m.cilindro((xr - lado * 0.02, yc, zc), (xr, yc, zc), r * 0.6, rin, lados=16, col_tapa=rin)
    m.cilindro((xr, yc, zc), (xr + lado * 0.02, yc, zc), r * 0.22, RIN_OSC, lados=10, col_tapa=RIN_OSC)
    for k in range(6):
        ang = k * math.pi / 3
        m.cilindro((xr, yc + math.sin(ang) * r * 0.34, zc + math.cos(ang) * r * 0.34),
                   (xr + lado * 0.018, yc + math.sin(ang) * r * 0.34, zc + math.cos(ang) * r * 0.34),
                   r * 0.045, CROMO, lados=6)


def perfil_arcos(z_del, z_tras, y0, arcos, arriba):
    """Perfil lateral (z, y): borde inferior y0 con arcos de rueda [(zc, yc, R)] y contorno superior
    `arriba` (lista de (z, y) de atras hacia adelante)."""
    pts = [(z_del, y0)]
    for zc, yc, R in sorted(arcos, key=lambda a: -a[0]):
        if R <= abs(y0 - yc):
            continue
        a0 = math.asin(max(-1.0, min(1.0, (y0 - yc) / R)))
        for i in range(13):
            a = a0 + (math.pi - 2 * a0) * i / 12
            pts.append((zc + R * math.cos(a), yc + R * math.sin(a)))
    pts.append((z_tras, y0))
    pts += arriba
    return pts


def espejo(m, x, y, z, lado):
    m.caja((x + lado * 0.08, y, z), (0.16, 0.03, 0.04), PLASTICO)
    m.caja((x + lado * 0.17, y + 0.03, z), (0.05, 0.16, 0.2), PLASTICO, r=0.02, k=1)
    m.caja((x + lado * 0.17, y + 0.03, z - 0.101), (0.04, 0.13, 0.004), c(120, 140, 150))


def manija(m, x, y, z):
    m.caja((x, y, z), (0.03, 0.035, 0.16), NEGRO, r=0.01, k=1)


# ------------------------------------------------------------------ humvee
def _humvee_pintura():
    m = Malla()
    arcos = [(1.5, 0.5, 0.6), (-1.5, 0.5, 0.6)]
    arriba = [(-2.4, 1.38), (0.95, 1.38), (2.3, 1.17), (2.44, 1.0)]
    m.extruir(perfil_arcos(2.44, -2.4, 0.42, arcos, arriba), -1.1, 1.1, B)
    # cabina con parabrisas inclinado
    m.extruir([(0.95, 1.38), (0.78, 2.08), (-1.72, 2.1), (-1.78, 1.38)], -1.05, 1.05, B)
    # caja trasera con paredes
    for s in (-1, 1):
        m.caja((s * 1.03, 1.58, -2.07), (0.08, 0.4, 0.66), B, r=0.02, k=1)
    m.caja((0, 1.58, -2.38), (2.14, 0.4, 0.06), B, r=0.02, k=1)
    # guardafangos anchos y cofre con nervaduras
    for s in (-1, 1):
        m.caja((s * 0.86, 1.4, 1.65), (0.42, 0.06, 1.4), g(0.95), r=0.02, k=1)
    m.caja((0, 1.39, 1.6), (0.9, 0.05, 1.3), g(0.92), r=0.02, k=1)
    # lineas de puertas
    for z in (0.92, -0.35, -1.72):
        for s in (-1, 1):
            m.caja((s * 1.103, 1.35, z), (0.008, 1.3, 0.025), g(0.6))
    for s in (-1, 1):
        m.caja((s * 1.103, 0.95, -0.4), (0.008, 0.025, 2.6), g(0.7))
    # aro de la torreta
    m.cilindro((0, 2.1, -0.6), (0, 2.2, -0.6), 0.52, g(0.85), lados=20, col_tapa=g(0.35))
    return m


def _humvee_fijo():
    m = Malla()
    m.caja((0, 0.36, 0), (1.9, 0.3, 4.6), HUECO)                      # chasis
    for s in (-1, 1):
        for zc in (1.5, -1.5):
            rueda(m, s * 1.125, zc, 0.5, 0.5, 0.4, lado=s)
            m.caja((s * 0.98, 0.95, zc), (0.12, 0.2, 1.18), HUECO)      # interior del arco
    # cristales
    with m.local(T(0, 1.73, 0.87) @ Rx(-0.24)):
        for s in (-1, 1):
            m.caja((s * 0.47, 0, 0), (0.86, 0.6, 0.03), VIDRIO)
    m.caja((0, 1.73, 0.87), (0.08, 0.72, 0.18), g(0.3))
    for s in (-1, 1):
        for z0, z1 in ((0.2, 0.8), (-1.0, -0.45), (-1.65, -1.15)):
            m.caja((s * 1.056, 1.75, (z0 + z1) / 2), (0.02, 0.5, z1 - z0), VIDRIO)
    m.caja((0, 1.75, -1.785), (1.6, 0.42, 0.02), VIDRIO)
    # parrilla, defensa y ganchos
    m.caja((0, 0.98, 2.43), (1.25, 0.32, 0.05), NEGRO)
    for i in range(9):
        m.caja((-0.52 + i * 0.13, 0.98, 2.46), (0.06, 0.28, 0.02), HUECO)
    m.caja((0, 0.45, 2.5), (2.05, 0.26, 0.16), NEGRO, r=0.03, k=1)
    for s in (-1, 1):
        m.cilindro((s * 0.6, 0.45, 2.58), (s * 0.6, 0.45, 2.66), 0.05, NEGRO, lados=8)
        m.caja((s * 0.75, 1.0, 2.425), (0.32, 0.2, 0.03), CROMO)       # aros de faros
        m.caja((s * 0.9, 1.25, -2.42), (0.12, 0.2, 0.03), CALAVERA)
        espejo(m, s * 1.05, 1.82, 0.85, s)
        m.caja((s * 1.1, 1.06, -0.2), (0.02, 0.05, 0.12), NEGRO)
    # llanta de refaccion, antena, tubo de escape, bidones
    m.cilindro((0.5, 1.15, -2.42), (0.5, 1.15, -2.62), 0.38, LLANTA, lados=18, col_tapa=RIN_OSC)
    m.cilindro((-1.0, 2.05, -1.6), (-1.0, 3.6, -1.6), 0.012, NEGRO, lados=6)
    m.cilindro((-0.9, 0.3, -2.3), (-0.9, 0.3, -2.5), 0.05, HUECO, lados=8)
    for s in (-1, 1):
        m.caja((s * 0.7, 1.75, -2.08), (0.22, 0.34, 0.12), c(70, 75, 50), r=0.03, k=1)
    return m


def _humvee_torreta():
    m = Malla()
    # escudo con alas
    m.caja((0, 1.16, 0.88), (1.0, 0.42, 0.06), c(70, 75, 50), r=0.015, k=1)
    for s in (-1, 1):
        with m.local(T(s * 0.62, 1.16, 0.78) @ Ry(s * 0.6)):
            m.caja((0, 0, 0), (0.32, 0.42, 0.05), c(70, 75, 50), r=0.015, k=1)
    m.caja((0, 1.33, 0.88), (0.18, 0.1, 0.07), HUECO)                 # ventana del escudo
    m.cilindro((0, 1.0, 0.45), (0, 1.25, 0.45), 0.035, NEGRO, lados=10)   # pedestal
    m.cilindro((0, 0.98, 0.45), (0, 1.02, 0.45), 0.08, NEGRO, lados=10)
    with m.local(T(0, 1.28, 0.36)):
        m.partes.append(_malla_mg_local(m.M))
    return m


def _malla_mg_local(M):
    d = mallas.datos(mallas_armas._definir("mg", mallas_armas._ARMAS["mg"])).astype("f8")
    P = d[:, :3] @ M[:3, :3].T + M[:3, 3]
    N = d[:, 3:6] @ M[:3, :3].T
    return np.concatenate([P, N, d[:, 6:10]], axis=1)


# ------------------------------------------------------------------ tecnica (pickup)
def _tecnica_pintura():
    m = Malla()
    arcos = [(1.6, 0.4, 0.5), (-1.6, 0.4, 0.5)]
    arriba = [(-2.6, 1.05), (-2.55, 1.1), (1.45, 1.1), (2.45, 1.0), (2.6, 0.85)]
    m.extruir(perfil_arcos(2.6, -2.6, 0.38, arcos, arriba), -0.95, 0.95, B)
    m.extruir([(1.5, 1.1), (1.0, 1.75), (-0.3, 1.78), (-0.6, 1.72), (-0.65, 1.1)], -0.9, 0.9, B)
    # caja (batea): paredes con borde
    for s in (-1, 1):
        m.caja((s * 0.9, 1.25, -1.6), (0.1, 0.32, 1.9), B, r=0.02, k=1)
        m.caja((s * 0.9, 1.42, -1.6), (0.13, 0.04, 1.92), g(0.85), r=0.01, k=1)
    m.caja((0, 1.24, -2.55), (1.9, 0.3, 0.08), B, r=0.02, k=1)
    m.caja((0, 1.08, -1.6), (1.7, 0.04, 1.9), g(0.6))
    # cofre y lineas
    m.caja((0, 1.105, 2.0), (1.5, 0.02, 0.9), g(0.9))
    for s in (-1, 1):
        m.caja((s * 0.953, 1.1, 0.45), (0.008, 0.95, 0.025), g(0.6))
        m.caja((s * 0.953, 1.1, -0.62), (0.008, 0.95, 0.025), g(0.6))
        m.caja((s * 0.953, 0.75, -0.9), (0.008, 0.03, 3.3), g(0.75))
    return m


def _tecnica_fijo():
    m = Malla()
    m.caja((0, 0.33, 0), (1.6, 0.25, 5.0), HUECO)
    for s in (-1, 1):
        for zc in (1.6, -1.6):
            rueda(m, s * 0.95, zc, 0.4, 0.4, 0.28, rin=CROMO, lado=s)
            m.caja((s * 0.85, 0.75, zc), (0.12, 0.15, 0.95), HUECO)
    with m.local(T(0, 1.43, 1.26) @ Rx(-0.66)):
        m.caja((0, 0, 0), (1.66, 0.74, 0.03), VIDRIO)
    for s in (-1, 1):
        m.caja((s * 0.905, 1.45, 0.6), (0.02, 0.5, 0.85), VIDRIO)
        m.caja((s * 0.905, 1.45, -0.25), (0.02, 0.5, 0.65), VIDRIO)
        espejo(m, s * 0.9, 1.32, 1.1, s)
        manija(m, s * 0.96, 1.15, 0.3)
        manija(m, s * 0.96, 1.15, -0.5)
        m.caja((s * 0.7, 1.25, -2.6), (0.18, 0.28, 0.03), CALAVERA)
        m.caja((s * 0.65, 0.86, 2.61), (0.34, 0.16, 0.03), CROMO)
    m.caja((0, 1.45, -0.645), (1.5, 0.4, 0.02), VIDRIO)
    # parrilla y defensas cromadas
    m.caja((0, 0.86, 2.62), (0.9, 0.26, 0.04), CROMO)
    for i in range(5):
        m.caja((0, 0.76 + i * 0.05, 2.645), (0.85, 0.02, 0.02), HUECO)
    m.caja((0, 0.5, 2.66), (1.95, 0.2, 0.12), CROMO, r=0.04, k=1)
    m.caja((0, 0.55, -2.65), (1.9, 0.16, 0.1), CROMO, r=0.04, k=1)
    m.caja((0, 1.24, -2.6), (0.25, 0.05, 0.02), NEGRO)
    # barra antivuelco y poste de la ametralladora
    for s in (-1, 1):
        m.cilindro((s * 0.8, 1.42, -0.75), (s * 0.75, 2.0, -0.75), 0.04, NEGRO, lados=8)
    m.cilindro((-0.75, 2.0, -0.75), (0.75, 2.0, -0.75), 0.04, NEGRO, lados=8)
    m.caja((0, 1.08, -2.2), (0.9, 0.12, 0.5), c(60, 50, 40), r=0.03, k=1)     # costales/cajas en la batea
    m.caja((0.55, 1.2, -1.2), (0.4, 0.25, 0.35), c(70, 62, 40), r=0.04, k=1)
    return m


def _tecnica_torreta():
    m = Malla()
    m.cilindro((0, 0.55, 0.45), (0, 1.2, 0.45), 0.04, NEGRO, lados=10)
    m.cilindro((0, 0.55, 0.45), (0, 0.6, 0.45), 0.12, NEGRO, lados=12)
    m.caja((0, 1.17, 0.45), (0.12, 0.06, 0.12), NEGRO, r=0.02, k=1)
    with m.local(T(0, 1.23, 0.41)):
        m.partes.append(_malla_mg_local(m.M))
    return m


# ------------------------------------------------------------------ autobus
def _autobus_pintura():
    m = Malla()
    m.caja((0, 1.7, 0), (2.6, 2.5, 10.5), B, r=0.14, k=2)
    m.caja((0, 0.95, 0), (2.62, 0.18, 10.45), g(0.75), r=0.05, k=1)        # franja
    m.caja((0, 2.48, 0), (2.62, 0.08, 10.45), g(0.85), r=0.03, k=1)
    return m


def _autobus_fijo():
    m = Malla()
    m.caja((0, 3.0, 0), (2.5, 0.14, 10.3), c(170, 170, 165), r=0.06, k=1)  # techo
    for z in (-3.0, 0.5, 3.5):
        m.caja((0, 3.1, z), (0.9, 0.12, 0.9), c(150, 150, 146), r=0.04, k=1)
    m.caja((0, 0.45, 0), (2.66, 0.4, 10.4), c(60, 60, 60), r=0.05, k=1)
    for s in (-1, 1):
        for zc in (3.6, -3.2):
            rueda(m, s * 1.25, zc, 0.5, 0.5, 0.36, lado=s)
            m.caja((s * 1.2, 0.95, zc), (0.25, 0.25, 1.15), HUECO)
        # ventanas con postes
        for i in range(8):
            z = 4.0 - i * 1.12
            if s < 0 and i == 0:
                continue
            m.caja((s * 1.305, 2.0, z - 0.5), (0.02, 0.85, 0.98), VIDRIO)
        espejo(m, s * 1.3, 2.2, 5.0, s)
        m.caja((s * 0.9, 0.85, -5.255), (0.3, 0.3, 0.03), CALAVERA)
    # puerta (lado derecho = -X) y parabrisas
    m.caja((-1.305, 1.55, 4.3), (0.02, 2.1, 0.95), VIDRIO)
    m.caja((-1.31, 1.55, 4.3), (0.025, 2.1, 0.03), NEGRO)
    with m.local(T(0, 1.95, 5.22) @ Rx(-0.08)):
        m.caja((0, 0, 0), (2.35, 1.1, 0.04), VIDRIO)
    m.caja((0, 1.95, -5.255), (2.0, 0.8, 0.03), VIDRIO)
    m.caja((0, 0.5, 5.28), (2.5, 0.25, 0.1), NEGRO, r=0.03, k=1)
    m.caja((0, 0.5, -5.28), (2.5, 0.25, 0.1), NEGRO, r=0.03, k=1)
    m.caja((0, 1.05, 5.255), (1.4, 0.25, 0.03), CROMO)
    for i in range(4):
        m.caja((0, 0.96 + i * 0.06, 5.27), (1.3, 0.02, 0.02), HUECO)
    m.caja((0, 2.72, 5.24), (1.8, 0.35, 0.03), NEGRO)
    return m


# ------------------------------------------------------------------ suv blindada
def _suv_pintura():
    m = Malla()
    arcos = [(1.55, 0.425, 0.52), (-1.55, 0.425, 0.52)]
    arriba = [(-2.45, 1.1), (-2.4, 1.25), (1.5, 1.25), (2.35, 1.1), (2.45, 0.9)]
    m.extruir(perfil_arcos(2.45, -2.45, 0.38, arcos, arriba), -1.0, 1.0, B)
    m.extruir([(1.52, 1.25), (0.95, 1.86), (-1.95, 1.88), (-2.1, 1.25)], -0.97, 0.97, B)
    for s in (-1, 1):
        m.caja((s * 1.003, 1.1, 0.5), (0.008, 0.85, 0.025), g(0.55))
        m.caja((s * 1.003, 1.1, -0.75), (0.008, 0.85, 0.025), g(0.55))
        m.caja((s * 1.003, 0.7, 0.0), (0.008, 0.03, 3.6), g(0.7))
    return m


def _suv_fijo():
    m = Malla()
    m.caja((0, 0.32, 0), (1.7, 0.25, 4.6), HUECO)
    for s in (-1, 1):
        for zc in (1.55, -1.55):
            rueda(m, s * 1.0, zc, 0.425, 0.425, 0.3, rin=c(30, 30, 32), lado=s)
            m.caja((s * 0.9, 0.8, zc), (0.12, 0.15, 1.0), HUECO)
    with m.local(T(0, 1.56, 1.23) @ Rx(-0.75)):
        m.caja((0, 0, 0), (1.7, 0.78, 0.03), VIDRIO_POLAR)
    for s in (-1, 1):
        for z0, z1 in ((0.55, 1.2), (-0.7, 0.45), (-1.85, -0.8)):
            m.caja((s * 0.975, 1.55, (z0 + z1) / 2), (0.02, 0.46, z1 - z0), VIDRIO_POLAR)
        espejo(m, s * 0.98, 1.4, 1.2, s)
        manija(m, s * 1.01, 1.15, 0.35)
        manija(m, s * 1.01, 1.15, -0.85)
        m.caja((s * 0.75, 1.1, -2.455), (0.25, 0.18, 0.03), CALAVERA)
        m.cilindro((s * 0.75, 1.9, 1.0), (s * 0.75, 1.9, -1.8), 0.025, NEGRO, lados=6)    # barras de techo
    with m.local(T(0, 1.55, -2.03) @ Rx(0.2)):
        m.caja((0, 0, 0), (1.6, 0.5, 0.03), VIDRIO_POLAR)
    m.caja((0, 0.85, 2.46), (1.1, 0.3, 0.04), NEGRO)
    for i in range(6):
        m.caja((-0.45 + i * 0.18, 0.85, 2.48), (0.1, 0.26, 0.02), c(60, 60, 64))
    m.caja((0, 0.48, 2.5), (2.0, 0.22, 0.12), NEGRO, r=0.04, k=1)
    m.caja((0, 0.5, -2.5), (2.0, 0.2, 0.1), NEGRO, r=0.04, k=1)
    for s in (-1, 1):
        m.cilindro((s * 0.5, 0.35, 2.55), (s * 0.5, 0.9, 2.62), 0.035, NEGRO, lados=8)    # tumbaburros
    m.cilindro((-0.5, 0.9, 2.62), (0.5, 0.9, 2.62), 0.035, NEGRO, lados=8)
    m.cilindro((-0.6, 0.3, -2.4), (-0.6, 0.3, -2.58), 0.045, HUECO, lados=8)
    return m


# ------------------------------------------------------------------ sedan y camion (utileria)
def _sedan_pintura():
    m = Malla()
    arcos = [(1.4, 0.31, 0.4), (-1.4, 0.31, 0.4)]
    arriba = [(-2.2, 0.75), (-2.1, 0.88), (-1.3, 0.92), (1.0, 0.92), (2.1, 0.8), (2.2, 0.6)]
    m.extruir(perfil_arcos(2.2, -2.2, 0.28, arcos, arriba), -0.9, 0.9, B)
    m.extruir([(1.0, 0.92), (0.45, 1.38), (-0.85, 1.4), (-1.45, 0.92)], -0.8, 0.8, B)
    for s in (-1, 1):
        m.caja((s * 0.903, 0.75, 0.15), (0.008, 0.6, 0.025), g(0.6))
        m.caja((s * 0.903, 0.62, 0.0), (0.008, 0.03, 3.4), g(0.7))
    return m


def _sedan_fijo():
    m = Malla()
    m.caja((0, 0.22, 0), (1.6, 0.2, 4.2), HUECO)
    for s in (-1, 1):
        for zc in (1.4, -1.4):
            rueda(m, s * 0.85, zc, 0.31, 0.31, 0.22, lado=s)
            m.caja((s * 0.8, 0.6, zc), (0.12, 0.12, 0.75), HUECO)
        m.caja((s * 0.805, 1.13, 0.2), (0.02, 0.36, 0.8), VIDRIO)
        m.caja((s * 0.805, 1.13, -0.75), (0.02, 0.32, 0.65), VIDRIO)
        espejo(m, s * 0.82, 1.0, 0.85, s)
        manija(m, s * 0.91, 0.8, 0.0)
        m.caja((s * 0.6, 0.72, -2.205), (0.35, 0.14, 0.03), CALAVERA)
        m.caja((s * 0.6, 0.66, 2.205), (0.35, 0.12, 0.03), CROMO)
    with m.local(T(0, 1.15, 0.73) @ Rx(-0.7)):
        m.caja((0, 0, 0), (1.5, 0.6, 0.03), VIDRIO)
    with m.local(T(0, 1.15, -1.15) @ Rx(0.8)):
        m.caja((0, 0, 0), (1.5, 0.6, 0.03), VIDRIO)
    m.caja((0, 0.55, 2.21), (0.8, 0.18, 0.03), NEGRO)
    m.caja((0, 0.35, 2.24), (1.82, 0.16, 0.1), PLASTICO, r=0.04, k=1)
    m.caja((0, 0.35, -2.24), (1.82, 0.16, 0.1), PLASTICO, r=0.04, k=1)
    return m


def _camion_pintura():
    m = Malla()
    # cabina con cofre
    m.extruir([(3.55, 0.6), (3.55, 1.5), (2.75, 1.65), (2.6, 2.4), (1.65, 2.4), (1.65, 0.6)], -1.2, 1.2, B)
    for s in (-1, 1):
        m.caja((s * 1.1, 1.05, 2.6), (0.35, 0.08, 1.6), g(0.9), r=0.03, k=1)          # salpicaderas
    # plataforma
    m.caja((0, 1.2, -1.2), (2.5, 0.4, 5.0), g(0.85), r=0.03, k=1)
    return m


def _camion_fijo():
    m = Malla()
    m.caja((0, 0.75, 0), (1.2, 0.35, 7.2), HUECO)
    for s in (-1, 1):
        for zc in (2.2, -2.2, -2.6):
            rueda(m, s * 1.225, zc, 0.55, 0.55, 0.4, lado=s)
        m.caja((s * 1.205, 2.0, 2.15), (0.02, 0.55, 0.7), VIDRIO)
        espejo(m, s * 1.2, 2.05, 2.7, s)
    m.caja((0, 1.95, 2.62), (2.1, 0.55, 0.03), VIDRIO)
    m.caja((0, 1.05, 3.56), (1.6, 0.5, 0.03), NEGRO)
    for i in range(7):
        m.caja((-0.6 + i * 0.2, 1.05, 3.575), (0.08, 0.46, 0.02), c(70, 70, 66))
    m.caja((0, 0.55, 3.6), (2.4, 0.22, 0.14), NEGRO, r=0.03, k=1)
    # lona sobre arcos
    def sup(U, V):
        th = (U - 0.5) * math.pi
        x = np.sin(th) * 1.27
        y = 1.4 + 1.3 + np.cos(th) * 0.55 - 0.55 * (np.abs(np.sin(th)) ** 6)
        z = -3.7 + V * 5.0
        return np.stack([x, np.maximum(y, 1.45 + 0 * x), z], axis=-1)
    m.superficie(sup, 12, 5, c(92, 98, 66), cerrada_u=False,
                 colfn=lambda U, V: 0.9 + 0.1 * np.sin(V * 5 * math.pi * 2))
    for s in (-1, 1):
        m.caja((s * 1.25, 2.05, -1.2), (0.03, 1.3, 5.0), c(92, 98, 66))
    m.caja((0, 2.05, -3.69), (2.5, 1.3, 0.03), c(80, 86, 58))
    m.caja((0, 2.05, 1.29), (2.5, 1.3, 0.03), c(80, 86, 58))
    return m


# ------------------------------------------------------------------ registro
_DEF = {
    "humvee": (_humvee_pintura, _humvee_fijo, _humvee_torreta),
    "tecnica": (_tecnica_pintura, _tecnica_fijo, _tecnica_torreta),
    "autobus": (_autobus_pintura, _autobus_fijo, None),
    "suv": (_suv_pintura, _suv_fijo, None),
}
_TIPOS = {}
# rugosidad de la pintura de cada vehiculo (mate militar, brillo de agencia en la SUV)
_RUG_PINTURA = {"humvee": 0.72, "tecnica": 0.32, "autobus": 0.42, "suv": 0.22, "sedan": 0.3, "camion": 0.76}
# pintura militar mate con textura; las de agencia, lisas
_REL_PINTURA = {"humvee": "plastico", "camion": "plastico"}


def _pintada(fabrica, clave):
    """La malla de pintura con su material (solo donde los vertices no traen uno propio)."""
    def f():
        v = fabrica()
        v = v.resultado() if isinstance(v, Malla) else np.asarray(v, dtype="f4")
        v = np.array(v, dtype="f4")
        if v.shape[1] == 9:
            v = np.concatenate([v, np.zeros((len(v), 1), "f4")], axis=1)
        v[v[:, 9] < 0.5, 9] = mallas.mat(_RUG_PINTURA.get(clave, 0.4), 0.0, _REL_PINTURA.get(clave, 0))
        return v
    return f


def _tipos(clave, lod_pintura, lod_fijo, lod_torreta):
    if clave not in _TIPOS:
        fp, ff, ft = _DEF[clave]
        tp = mallas.definir("veh:%s:pintura" % clave, _pintada(fp, clave),
                            lod=mallas.definir("veh_lod:%s:pintura" % clave, lambda: mallas.desde_piezas(lod_pintura())))
        tf = mallas.definir("veh:%s:fijo" % clave, ff,
                            lod=mallas.definir("veh_lod:%s:fijo" % clave, lambda: mallas.desde_piezas(lod_fijo())))
        tt = None
        if ft is not None:
            tt = mallas.definir("veh:%s:torreta" % clave, ft,
                                lod=mallas.definir("veh_lod:%s:torreta" % clave,
                                                   lambda: mallas.desde_piezas(lod_torreta())))
        _TIPOS[clave] = (tp, tf, tt)
    return _TIPOS[clave]


def tiene(clave):
    return clave in _DEF


_ESTATICOS = {"sedan": (_sedan_pintura, _sedan_fijo), "camion": (_camion_pintura, _camion_fijo)}


def tiene_estatico(clave):
    return clave in _DEF or clave in _ESTATICOS


def tipos_estaticos(clave):
    """(tipo pintura, tipo fijo) para la utileria estatica (se hornean en la malla del nivel)."""
    if clave in _DEF:
        from . import vehiculos
        tp, tf, _ = _tipos(clave, *vehiculos.lods(clave))
        return tp, tf
    fp, ff = _ESTATICOS[clave]
    return (mallas.definir("veh:%s:pintura" % clave, _pintada(fp, clave)), mallas.definir("veh:%s:fijo" % clave, ff))


def piezas(clave, color, quemado, lod_pintura, lod_fijo, lod_torreta):
    """(piezas del cuerpo, piezas de la torreta o None). color en 0..1."""
    tp, tf, tt = _tipos(clave, lod_pintura, lod_fijo, lod_torreta)
    I = np.eye(4, dtype="f4")
    fijo = (0.3, 0.28, 0.26) if quemado else (1.0, 1.0, 1.0)
    pr = "quemado" if quemado else 0
    cuerpo = [(I, mallas.color(color, 0.0, tp, pr)), (I, mallas.color(fijo, 0.0, tf, pr))]
    torreta = [(I, mallas.color(fijo, 0.0, tt, pr))] if tt is not None else None
    return cuerpo, torreta
