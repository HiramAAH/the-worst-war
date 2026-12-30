"""Armas modificables hechas por codigo: cuerpo + ranuras (boca, canon, mira, bajo canon, lateral, culata, cargador).

Cada funcion recibe la configuracion completa del arma (armeria.normalizar) y arma la malla con sus accesorios.
Con la configuracion de fabrica el arma queda igual que antes de la armeria. Las piezas emisivas (punto rojo,
laser, lente de linterna) se guardan en m.emis y se dibujan como cajas brillantes aparte.
"""
import math

import numpy as np

from . import armeria
from .mallas import Malla, oscuro
from .mallas_armas import (ACERO, GOMA, GRIS, HUECO, MADERA, MADERA_OSC, NEGRO, OLIVO, OLIVO_OSC, PAVON, POLI, TAN,
                           VIDRIO, apagallamas, c, canon, cargador, culata_tubo, empunadura, freno, guardamonte,
                           mira_hierro, mira_telescopica, portafusil, riel)
from .mat import Rx, S, T

ROJO_LASER = (1.0, 0.12, 0.08)
LUZ = (1.0, 0.95, 0.82)


def _emis(m, centro, tam, col, e):
    """Caja emisiva en coordenadas locales actuales (respeta m.local)."""
    M = m.M
    p = M[:3, :3] @ np.asarray(centro, dtype="f8") + M[:3, 3]
    esc = np.linalg.norm(M[:3, :3], axis=0)
    m.emis.append((tuple(p), tuple(np.asarray(tam) * esc), col, e))


def nueva():
    m = Malla()
    m.emis = []
    return m


# ------------------------------------------------------------------ accesorios
def boca_acc(m, acc, z, y, r):
    """Dispositivo de boca a partir de z (fin del canon); r = radio del canon."""
    if acc == "apagallamas":
        apagallamas(m, z, z + 0.04, y, max(0.011, r * 1.27))
    elif acc == "freno":
        freno(m, z, y, max(0.026, r * 2.85), max(0.024, r * 2.65), 0.05)
    elif acc == "freno_pesado":
        freno(m, z, y, 0.062, 0.05, 0.09)
    elif acc == "compensador":
        R = max(0.0125, r * 1.5)
        m.cilindro((0, y, z), (0, y, z + 0.045), R, PAVON, lados=12, col_tapa=HUECO)
        for i in range(3):
            m.caja((0, y + R * 0.93, z + 0.012 + i * 0.011), (R * 1.0, 0.004, 0.005), HUECO)
        m.cilindro((0, y, z + 0.043), (0, y, z + 0.046), R * 1.04, oscuro(PAVON, 1.5), lados=12, col_tapa=HUECO)
    elif acc in ("silenciador", "silenciador_corto"):
        L = armeria.LARGO_BOCA[acc]
        R = max(0.019 if acc == "silenciador" else 0.0155, r * 1.75)
        m.cilindro((0, y, z), (0, y, z + 0.014), r * 1.35, PAVON, r2=R * 0.95, lados=14)
        m.cilindro((0, y, z + 0.012), (0, y, z + L - 0.006), R, NEGRO, lados=18, tapas=False)
        m.cilindro((0, y, z + L - 0.006), (0, y, z + L), R, NEGRO, r2=R * 0.9, lados=18, col_tapa=oscuro(NEGRO, 0.8))
        m.cilindro((0, y, z + L - 0.001), (0, y, z + L + 0.0005), r * 0.8, HUECO, lados=10)
        for t in (0.3, 0.62):
            m.cilindro((0, y, z + L * t - 0.002), (0, y, z + L * t + 0.002), R * 1.025, oscuro(NEGRO, 1.5),
                       lados=18, tapas=False)
    elif acc == "estrangulador":
        m.cilindro((0, y, z), (0, y, z + 0.03), r * 1.2, ACERO, lados=14, col_tapa=HUECO)
        for i in range(4):
            a = i * math.pi / 2
            m.caja((math.cos(a) * r * 1.2, y + math.sin(a) * r * 1.2, z + 0.02), (0.004, 0.004, 0.012), HUECO)


def mira_acc(m, acc, zc, yr, adaptador=False):
    """Optica sobre el riel (base del riel en yr) centrada en zc."""
    if adaptador:
        m.caja((0, yr - 0.006, zc), (0.024, 0.012, 0.1), PAVON, r=0.003, k=1)
        riel(m, zc - 0.05, zc + 0.05, yr)
    if acc == "punto_rojo":
        m.caja((0, yr + 0.008, zc), (0.022, 0.01, 0.05), PAVON, r=0.002, k=1)
        yc = yr + 0.027
        m.cilindro((0, yc, zc - 0.03), (0, yc, zc + 0.03), 0.017, NEGRO, lados=16, col_tapa=VIDRIO)
        m.cilindro((0, yc, zc + 0.025), (0, yc, zc + 0.035), 0.019, NEGRO, lados=16, col_tapa=VIDRIO)
        m.cilindro((0.017, yc, zc), (0.025, yc, zc), 0.007, PAVON, lados=8)
        m.cilindro((0, yc + 0.017, zc), (0, yc + 0.024, zc), 0.007, PAVON, lados=8)
        _emis(m, (0, yc, zc - 0.0315), (0.006, 0.006, 0.002), ROJO_LASER, 1.0)
    elif acc == "mini_punto":
        m.caja((0, yr + 0.003, zc), (0.022, 0.006, 0.03), NEGRO, r=0.002, k=1)
        for s in (-1, 1):
            m.caja((s * 0.0105, yr + 0.012, zc + 0.006), (0.003, 0.014, 0.014), NEGRO, r=0.001, k=1)
        m.caja((0, yr + 0.0205, zc + 0.006), (0.024, 0.003, 0.014), NEGRO, r=0.001, k=1)
        _emis(m, (0, yr + 0.009, zc - 0.008), (0.003, 0.003, 0.002), ROJO_LASER, 1.0)
    elif acc == "holografica":
        m.caja((0, yr + 0.006, zc), (0.03, 0.012, 0.075), NEGRO, r=0.003, k=1)          # cuerpo y bateria
        m.caja((0, yr + 0.016, zc - 0.022), (0.03, 0.012, 0.03), NEGRO, r=0.003, k=1)   # botones
        for i in range(2):
            m.caja((0.0155, yr + 0.016, zc - 0.03 + i * 0.012), (0.002, 0.006, 0.006), oscuro(NEGRO, 1.8))
        # ventana abierta: dos postes y techo (se mira a traves)
        for s in (-1, 1):
            m.caja((s * 0.0165, yr + 0.033, zc + 0.016), (0.004, 0.034, 0.034), NEGRO, r=0.0015, k=1)
        m.caja((0, yr + 0.051, zc + 0.016), (0.037, 0.004, 0.036), NEGRO, r=0.0015, k=1)
        m.caja((0, yr + 0.033, zc + 0.034), (0.03, 0.03, 0.001), VIDRIO)                  # vidrio delantero
    elif acc == "prisma_2x":
        m.caja((0, yr + 0.006, zc), (0.026, 0.012, 0.05), PAVON, r=0.003, k=1)
        yc = yr + 0.024
        m.caja((0, yc, zc), (0.034, 0.03, 0.06), NEGRO, r=0.006)
        m.cilindro((0, yc, zc + 0.028), (0, yc, zc + 0.05), 0.0145, NEGRO, r2=0.016, lados=16, col_tapa=VIDRIO)
        m.cilindro((0, yc, zc - 0.05), (0, yc, zc - 0.028), 0.015, GOMA, lados=16, col_tapa=VIDRIO)
        m.cilindro((0.017, yc, zc), (0.024, yc, zc), 0.008, PAVON, lados=10)
    elif acc == "combate_4x":
        m.caja((0, yr + 0.008, zc), (0.024, 0.014, 0.07), PAVON, r=0.003, k=1)
        yc = yr + 0.035
        m.caja((0, yr + 0.02, zc), (0.03, 0.016, 0.06), NEGRO, r=0.004)
        m.cilindro((0, yc, zc - 0.045), (0, yc, zc + 0.04), 0.016, NEGRO, lados=16, tapas=False)
        m.cilindro((0, yc, zc + 0.04), (0, yc, zc + 0.07), 0.016, NEGRO, r2=0.021, lados=16, col_tapa=VIDRIO)
        m.cilindro((0, yc, zc - 0.075), (0, yc, zc - 0.045), 0.019, GOMA, r2=0.016, lados=16, col_tapa=VIDRIO)
        m.caja((0, yc + 0.018, zc - 0.005), (0.02, 0.008, 0.03), NEGRO, r=0.002, k=1)    # fibra
    elif acc in ("telescopio_6x", "telescopio_10x"):
        grande = acc == "telescopio_10x"
        yc = yr + (0.043 if grande else 0.053)
        r = 0.02 if grande else 0.0165
        mira_telescopica(m, zc - 0.185, zc + 0.185, yc, r)
        for z in (zc - 0.085, zc + 0.085):
            m.caja((0, yr + 0.013, z), (0.024 if grande else 0.02, 0.03, 0.02 if grande else 0.018), PAVON,
                   r=0.003, k=1)


def bajo_acc(m, acc, z, y, estilo="plegado"):
    """Accesorio bajo el canon; y = cara inferior del guardamanos."""
    if acc == "agarre_vertical":
        m.cilindro((0, y + 0.028, z), (0, y - 0.052, z), 0.014, POLI, lados=10)
        m.cilindro((0, y - 0.05, z), (0, y - 0.056, z), 0.0155, oscuro(POLI, 0.7), lados=10)
        for i in range(3):
            m.cilindro((0, y - 0.016 - i * 0.012, z), (0, y - 0.019 - i * 0.012, z), 0.0145, oscuro(POLI, 0.6),
                       lados=10)
    elif acc == "agarre_angular":
        perfil = [(z - 0.035, y), (z + 0.035, y), (z + 0.035, y - 0.007), (z - 0.002, y - 0.042),
                  (z - 0.022, y - 0.04), (z - 0.035, y - 0.012)]
        m.extruir(perfil, -0.012, 0.012, POLI)
    elif acc == "bipode":
        if estilo == "plegado":
            m.caja((0, y, z), (0.034, 0.012, 0.02), PAVON, r=0.003, k=1)
            for s in (-1, 1):
                m.cilindro((s * 0.012, y - 0.002, z), (s * 0.014, y - 0.009, z + 0.17), 0.005, PAVON, lados=8)
        elif estilo == "mg":
            m.caja((0, y, z), (0.03, 0.014, 0.02), PAVON, r=0.003, k=1)
            for s in (-1, 1):
                m.cilindro((s * 0.014, y - 0.005, z), (s * 0.032, y - 0.14, z + 0.05), 0.005, PAVON, lados=8)
                m.elipsoide((s * 0.032, y - 0.144, z + 0.05), (0.009, 0.006, 0.009), GOMA, seg=8)
        else:   # grande desplegado
            m.caja((0, y, z), (0.04, 0.02, 0.03), PAVON, r=0.004, k=1)
            for s in (-1, 1):
                m.cilindro((s * 0.015, y - 0.005, z), (s * 0.05, y - 0.16, z + 0.06), 0.0065, PAVON, lados=8)
                m.elipsoide((s * 0.05, y - 0.165, z + 0.06), (0.012, 0.007, 0.012), GOMA, seg=8)


def lateral_acc(m, acc, pos, abajo=False):
    """Laser / linterna en el costado izquierdo (+X) o debajo (pistolas)."""
    if acc in ("ninguno", None):
        return
    x, y, z = pos
    if abajo:
        with m.local(T(x, y, z) @ np.array([[0, 1, 0, 0], [-1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], "f8")):
            lateral_acc(m, acc, (0, 0, 0))
        return
    m.caja((x + 0.004, y, z), (0.008, 0.014, 0.03), PAVON, r=0.002, k=1)       # montura
    if acc == "laser":
        m.caja((x + 0.014, y, z), (0.016, 0.02, 0.05), NEGRO, r=0.003, k=1)
        m.cilindro((x + 0.014, y + 0.004, z + 0.025), (x + 0.014, y + 0.004, z + 0.029), 0.003, PAVON, lados=8)
        _emis(m, (x + 0.014, y + 0.004, z + 0.0295), (0.004, 0.004, 0.002), ROJO_LASER, 1.0)
        m.caja((x + 0.023, y - 0.002, z - 0.012), (0.002, 0.006, 0.01), oscuro(NEGRO, 1.8))
    elif acc == "linterna":
        m.cilindro((x + 0.016, y, z - 0.035), (x + 0.016, y, z + 0.028), 0.0105, NEGRO, lados=14)
        m.cilindro((x + 0.016, y, z + 0.026), (x + 0.016, y, z + 0.042), 0.0135, NEGRO, lados=14, col_tapa=VIDRIO)
        for i in range(3):
            m.cilindro((x + 0.016, y, z - 0.02 + i * 0.012), (x + 0.016, y, z - 0.017 + i * 0.012), 0.0112,
                       oscuro(NEGRO, 0.6), lados=14, tapas=False)
        _emis(m, (x + 0.016, y, z + 0.0425), (0.019, 0.019, 0.002), LUZ, 0.35)
    elif acc == "combo":
        m.caja((x + 0.016, y, z), (0.022, 0.03, 0.065), NEGRO, r=0.004, k=1)
        m.cilindro((x + 0.016, y + 0.004, z + 0.03), (x + 0.016, y + 0.004, z + 0.036), 0.0095, NEGRO, lados=12,
                   col_tapa=VIDRIO)
        _emis(m, (x + 0.016, y + 0.004, z + 0.0365), (0.014, 0.014, 0.002), LUZ, 0.35)
        _emis(m, (x + 0.016, y - 0.01, z + 0.033), (0.004, 0.004, 0.002), ROJO_LASER, 1.0)


def culata_acc(m, acc, z0, y):
    """Culatas de la armeria a partir de la parte trasera del cajon (z0)."""
    if acc == "plegable":
        m.caja((0, y, z0 - 0.01), (0.03, 0.03, 0.022), PAVON, r=0.004, k=1)              # bisagra
        for s in (-1, 1):
            m.cilindro((s * 0.012, y + 0.012, z0 - 0.015), (s * 0.012, y + 0.008, z0 - 0.2), 0.0045, PAVON,
                       lados=8)
        m.cilindro((0, y - 0.012, z0 - 0.015), (0, y - 0.05, z0 - 0.2), 0.0045, PAVON, lados=8)
        m.caja((0, y - 0.02, z0 - 0.205), (0.04, 0.095, 0.012), GOMA, r=0.005, k=1)
    elif acc == "precision":
        m.cilindro((0, y, z0), (0, y, z0 - 0.12), 0.015, PAVON, lados=10)
        zb = z0 - 0.25
        perfil = [(z0 - 0.06, y + 0.026), (zb, y + 0.03), (zb - 0.004, y - 0.085), (zb + 0.04, y - 0.092),
                  (z0 - 0.12, y - 0.05), (z0 - 0.06, y - 0.02)]
        m.extruir(perfil, -0.023, 0.023, POLI)
        m.caja((0, y + 0.045, z0 - 0.17), (0.03, 0.022, 0.11), oscuro(POLI, 0.75), r=0.006, k=1)  # mejilla
        for zz in (z0 - 0.14, z0 - 0.2):
            m.cilindro((0, y + 0.028, zz), (0, y + 0.036, zz), 0.0035, PAVON, lados=8)
        m.caja((0, y - 0.03, zb - 0.007), (0.048, 0.125, 0.016), GOMA, r=0.006, k=1)
        m.cilindro((0, y - 0.07, z0 - 0.2), (0, y - 0.1, z0 - 0.2), 0.006, PAVON, lados=8)        # monopie
    elif acc == "sin_culata":
        m.caja((0, y, z0 - 0.008), (0.032, 0.03, 0.018), PAVON, r=0.006, k=1)
        m.cilindro((-0.012, y + 0.004, z0 - 0.018), (0.012, y + 0.004, z0 - 0.018), 0.005, PAVON, lados=8)


def cargador_acc(m, acc, z, y, col, largo, curva, ancho=0.028, prof=0.058):
    if acc == "ampliado":
        cargador(m, z, y, col, largo * 1.45, curva * 0.85, ancho, prof)
    elif acc == "reducido":
        cargador(m, z, y, col, largo * 0.68, curva, ancho, prof)
    elif acc == "rapido":
        cargador(m, z, y, col, largo, curva, ancho, prof)
        with m.local(T(ancho + 0.004, 0.006, 0.0)):
            cargador(m, z, y, col, largo, curva, ancho, prof)
        for t in (0.35, 0.7):
            m.caja((ancho / 2 + 0.002, y - largo * t, z + curva * largo * t * t * 0.5),
                   (ancho * 2 + 0.01, 0.012, prof * 1.05), GOMA, r=0.002, k=1)
    elif acc == "tambor":
        cargador(m, z, y, col, largo * 0.35, curva * 0.4, ancho, prof)
        yd, zd = y - largo * 0.35 - 0.048, z + 0.008
        m.cilindro((-0.036, yd, zd), (0.036, yd, zd), 0.058, col, lados=22, col_tapa=oscuro(col, 0.8))
        m.cilindro((0.036, yd, zd), (0.042, yd, zd), 0.03, oscuro(col, 0.7), lados=14)
        m.cilindro((-0.042, yd, zd), (-0.036, yd, zd), 0.045, oscuro(col, 0.85), lados=18)
        m.caja((0.043, yd, zd), (0.004, 0.012, 0.035), PAVON, r=0.002, k=1)      # llave de carga
    else:
        cargador(m, z, y, col, largo, curva, ancho, prof)


def _dc(clave, d):
    return armeria.delta_canon(clave, d.get("canon", "estandar"))


# ------------------------------------------------------------------ armas existentes
def rifle(d):
    m = nueva()
    dz = _dc("rifle", d)
    m.caja((0, 0.008, 0.04), (0.044, 0.05, 0.18), GRIS, r=0.005)
    m.caja((0, 0.052, 0.085), (0.048, 0.044, 0.29), GRIS, r=0.006)
    m.caja((-0.0245, 0.053, 0.1), (0.002, 0.018, 0.05), HUECO)
    m.cilindro((-0.024, 0.056, 0.02), (-0.034, 0.05, 0.035), 0.006, PAVON, lados=8)
    m.caja((0, 0.068, -0.068), (0.032, 0.01, 0.025), PAVON, r=0.003, k=1)
    m.caja((0.0235, 0.015, 0.03), (0.004, 0.008, 0.012), PAVON, r=0.002, k=1)
    m.caja((0, -0.022, 0.13), (0.04, 0.04, 0.066), GRIS, r=0.004)
    riel(m, -0.05, 0.225, 0.0745)
    m.caja((0, 0.045, 0.33), (0.056, 0.058, 0.21), POLI, r=0.017)
    for i in range(4):
        for s in (-1, 1):
            m.caja((s * 0.028, 0.045, 0.27 + i * 0.04), (0.003, 0.012, 0.022), HUECO)
    riel(m, 0.235, 0.425, 0.0745)
    m.caja((0, 0.012, 0.33), (0.03, 0.006, 0.18), PAVON, r=0.002, k=1)
    canon(m, 0.43, 0.548 + dz, 0.045, 0.0095)
    m.caja((0, 0.05, 0.455), (0.026, 0.026, 0.022), PAVON, r=0.004, k=1)
    boca_acc(m, d["boca"], 0.546 + dz, 0.045, 0.0095)
    if d["mira"] == "hierro":
        mira_hierro(m, 0.0, 0.415, 0.078, 0.045, 0.052)
    else:
        mira_acc(m, d["mira"], 0.08, 0.0745)
    cargador_acc(m, d["cargador"], 0.133, -0.03, POLI, largo=0.12, curva=0.28)
    empunadura(m, 0.0, -0.012, POLI, ang=0.32)
    guardamonte(m, 0.025, 0.098, -0.002)
    if d["culata"] == "estandar":
        culata_tubo(m, -0.065, 0.045, POLI, 0.21)
    else:
        culata_acc(m, d["culata"], -0.065, 0.045)
    portafusil(m, -0.24 if d["culata"] != "sin_culata" else -0.07, 0.02)
    bajo_acc(m, d["bajo"], 0.36, 0.009)
    lateral_acc(m, d["lateral"], (0.028, 0.045, 0.39))
    return m


def carabina(d):
    m = nueva()
    dz = _dc("carabina", d)
    m.caja((0, 0.008, 0.03), (0.044, 0.05, 0.16), NEGRO, r=0.005)
    m.caja((0, 0.05, 0.06), (0.048, 0.042, 0.25), NEGRO, r=0.006)
    m.caja((-0.0245, 0.05, 0.08), (0.002, 0.016, 0.045), HUECO)
    m.caja((0, 0.066, -0.06), (0.03, 0.01, 0.022), PAVON, r=0.003, k=1)
    m.caja((0, -0.02, 0.11), (0.04, 0.038, 0.06), NEGRO, r=0.004)
    riel(m, -0.05, 0.18, 0.071)
    m.caja((0, 0.04, 0.26), (0.054, 0.056, 0.15), GRIS, r=0.012)
    for i in range(3):
        for s in (-1, 1):
            m.caja((s * 0.027, 0.03, 0.215 + i * 0.04), (0.003, 0.01, 0.026), HUECO)
    riel(m, 0.19, 0.33, 0.068, 0.02)
    canon(m, 0.33, 0.42 + dz, 0.042, 0.009)
    boca_acc(m, d["boca"], 0.415 + dz, 0.042, 0.009)
    if d["mira"] == "hierro":
        mira_hierro(m, 0.0, 0.31, 0.077, 0.04, 0.046)
    else:
        mira_acc(m, d["mira"], 0.08, 0.071)
    cargador_acc(m, d["cargador"], 0.11, -0.035, POLI, largo=0.11, curva=0.26)
    empunadura(m, 0.0, -0.012, POLI, ang=0.32)
    guardamonte(m, 0.02, 0.08, -0.002)
    if d["culata"] == "estandar":
        culata_tubo(m, -0.05, 0.045, POLI, 0.18)
    else:
        culata_acc(m, d["culata"], -0.05, 0.045)
    bajo_acc(m, d["bajo"], 0.28, 0.012)
    lateral_acc(m, d["lateral"], (0.027, 0.04, 0.29))
    return m


def cuerno(d, corto=False):
    m = nueva()
    dz = _dc("cuerno_corto" if corto else "cuerno", d)
    fin = 0.6 + dz
    m.caja((0, 0.028, 0.08), (0.048, 0.07, 0.32), ACERO, r=0.006)
    m.caja((0, 0.064, 0.06), (0.044, 0.022, 0.25), ACERO, r=0.01)
    m.caja((0, 0.07, -0.07), (0.01, 0.012, 0.02), ACERO, r=0.003, k=1)
    m.caja((-0.0245, 0.046, 0.1), (0.002, 0.018, 0.075), HUECO)
    m.caja((-0.028, 0.05, 0.18), (0.012, 0.01, 0.02), ACERO, r=0.003, k=1)
    m.caja((-0.0255, 0.03, 0.04), (0.003, 0.012, 0.15), ACERO)
    for z in (-0.02, 0.06, 0.16, 0.2):
        for s in (-1, 1):
            m.elipsoide((s * 0.0245, 0.0, z), (0.002, 0.003, 0.003), PAVON, seg=6)
    guard = POLI if corto else MADERA
    m.caja((0, 0.024, 0.31), (0.055, 0.05, 0.16), guard, r=0.016)
    for i in range(2):
        for s in (-1, 1):
            m.caja((s * 0.0275, 0.026, 0.28 + i * 0.05), (0.002, 0.012, 0.03), oscuro(guard, 0.72))
    m.cilindro((0, 0.064, 0.24), (0, 0.064, 0.41), 0.0135, guard, lados=12)
    m.caja((0, 0.053, 0.425), (0.024, 0.034, 0.03), ACERO, r=0.004, k=1)
    canon(m, 0.41, fin, 0.048, 0.0095, PAVON)
    boca_acc(m, d["boca"], fin - 0.002, 0.048, 0.0095)
    zf = min(0.54, fin - 0.05)
    m.caja((0, 0.056, zf), (0.022, 0.016, 0.022), ACERO, r=0.003, k=1)
    for s in (-1, 1):
        m.caja((s * 0.008, 0.074, zf), (0.004, 0.026, 0.01), ACERO)
    m.caja((0, 0.07, zf), (0.003, 0.022, 0.003), PAVON)
    m.caja((0, 0.078, 0.215), (0.026, 0.006, 0.05), ACERO, r=0.002, k=1)
    if d["mira"] == "hierro":
        m.caja((0, 0.085, 0.2), (0.022, 0.01, 0.006), ACERO)
    else:
        # montura lateral de cola de milano con puente sobre la tapa
        m.caja((0.031, 0.045, 0.1), (0.008, 0.03, 0.1), PAVON, r=0.002, k=1)
        m.caja((0.022, 0.076, 0.1), (0.026, 0.008, 0.06), PAVON, r=0.002, k=1)
        mira_acc(m, d["mira"], 0.1, 0.08, adaptador=True)
    cargador_acc(m, d["cargador"], 0.14, -0.01, c(64, 52, 40), largo=0.16, curva=0.7, ancho=0.026,
                 prof=0.055)
    empunadura(m, -0.01, -0.006, POLI if corto else MADERA, ang=0.34, dedos=False)
    guardamonte(m, 0.02, 0.1, -0.005, ACERO, ACERO)
    if d["culata"] == "estandar":
        perfil = [(-0.08, 0.06), (-0.08, 0.0), (-0.12, -0.022), (-0.345, -0.082), (-0.35, 0.032),
                  (-0.32, 0.036), (-0.12, 0.064)]
        m.extruir(perfil, -0.021, 0.021, MADERA)
        m.caja((0, -0.025, -0.351), (0.044, 0.118, 0.008), ACERO, r=0.003, k=1)
        for s in (-1, 1):
            m.caja((s * 0.0215, 0.01, -0.2), (0.002, 0.012, 0.18), MADERA_OSC)
        portafusil(m, -0.3, -0.03)
    else:
        culata_acc(m, d["culata"], -0.08, 0.03)
    if d["bajo"] != "ninguno":
        m.caja((0, -0.004, 0.32), (0.02, 0.008, 0.1), PAVON, r=0.002, k=1)          # riel adaptador
    bajo_acc(m, d["bajo"], 0.32, -0.008)
    lateral_acc(m, d["lateral"], (0.0275, 0.024, 0.33))
    return m


def subfusil(d):
    m = nueva()
    m.cilindro((0, 0.05, -0.075), (0, 0.05, 0.175), 0.022, NEGRO, lados=14)
    m.caja((0, 0.022, 0.04), (0.046, 0.05, 0.22), NEGRO, r=0.008)
    m.caja((-0.023, 0.05, 0.07), (0.003, 0.014, 0.04), HUECO)
    m.cilindro((-0.018, 0.068, 0.15), (-0.034, 0.074, 0.15), 0.004, PAVON, lados=8)
    m.cilindro((-0.034, 0.074, 0.15), (-0.04, 0.074, 0.15), 0.007, PAVON, lados=8)
    m.caja((0, 0.03, 0.165), (0.05, 0.05, 0.09), POLI, r=0.019)
    for i in range(4):
        m.caja((0, 0.03, 0.13 + i * 0.022), (0.052, 0.04, 0.004), oscuro(POLI, 0.6), r=0.012, k=1)
    canon(m, 0.2, 0.29, 0.045, 0.0095)
    if d["boca"] == "ninguno":
        m.cilindro((0, 0.045, 0.285), (0, 0.045, 0.31), 0.012, PAVON, lados=12, col_tapa=HUECO)
    else:
        boca_acc(m, d["boca"], 0.288, 0.045, 0.0095)
    if d["mira"] == "hierro":
        m.cilindro((-0.012, 0.082, -0.04), (0.012, 0.082, -0.04), 0.011, PAVON, lados=10)
        m.caja((0, 0.072, -0.04), (0.02, 0.012, 0.02), PAVON)
        m.cilindro((0, 0.08, 0.15), (0, 0.08, 0.17), 0.012, PAVON, lados=12, tapas=False)
        m.caja((0, 0.073, 0.16), (0.004, 0.02, 0.004), PAVON)
    else:
        riel(m, -0.06, 0.12, 0.07)
        mira_acc(m, d["mira"], 0.03, 0.07)
    cargador_acc(m, d["cargador"], 0.095, 0.0, NEGRO, largo=0.135, curva=0.18, ancho=0.024, prof=0.038)
    empunadura(m, -0.01, -0.0, POLI, ang=0.3, alto=0.09)
    guardamonte(m, 0.012, 0.075, 0.0)
    if d["culata"] == "estandar":
        for yy in (0.045, 0.004):
            for s in (-1, 1):
                m.cilindro((s * 0.019, yy, -0.07), (s * 0.019, yy, -0.19), 0.0045, PAVON, lados=8)
        m.caja((0, 0.022, -0.195), (0.046, 0.085, 0.012), GOMA, r=0.005, k=1)
    else:
        culata_acc(m, d["culata"], -0.075, 0.04)
    portafusil(m, -0.06, 0.07)
    bajo_acc(m, d["bajo"], 0.165, 0.005)
    lateral_acc(m, d["lateral"], (0.025, 0.03, 0.17))
    return m


def escopeta(d):
    m = nueva()
    fin = 0.685 + _dc("escopeta", d)
    m.caja((0, 0.03, 0.05), (0.05, 0.074, 0.29), NEGRO, r=0.008)
    m.caja((-0.0255, 0.04, 0.08), (0.002, 0.022, 0.07), HUECO)
    m.caja((0, -0.004, 0.11), (0.03, 0.006, 0.07), PAVON)
    canon(m, 0.19, fin, 0.055, 0.0135, GRIS, lados=14)
    m.caja((0, 0.072, (0.17 + fin - 0.015) / 2), (0.006, 0.004, fin - 0.015 - 0.17), PAVON)
    m.elipsoide((0, 0.073, fin - 0.013), (0.004, 0.004, 0.004), ACERO, seg=6)
    boca_acc(m, d["boca"], fin, 0.055, 0.0135)
    tubo = min(0.66 if d["cargador"] == "ampliado" else 0.6, fin - 0.03)
    m.cilindro((0, 0.017, 0.19), (0, 0.017, tubo), 0.012, NEGRO, lados=12)
    m.cilindro((0, 0.017, tubo), (0, 0.017, tubo + 0.025), 0.014, PAVON, lados=12)
    m.caja((0, 0.036, tubo), (0.018, 0.04, 0.016), PAVON, r=0.004, k=1)
    m.caja((0, 0.014, 0.36), (0.054, 0.05, 0.17), MADERA, r=0.019)
    for i in range(7):
        m.caja((0, 0.014, 0.295 + i * 0.022), (0.056, 0.035, 0.004), MADERA_OSC, r=0.012, k=1)
    if d["mira"] != "hierro":
        riel(m, -0.01, 0.13, 0.067)
        mira_acc(m, d["mira"], 0.06, 0.067)
    if d["culata"] == "estandar":
        perfil = [(-0.09, 0.062), (-0.09, -0.002), (-0.112, -0.045), (-0.15, -0.052), (-0.36, -0.08),
                  (-0.36, 0.052), (-0.2, 0.047), (-0.13, 0.058)]
        m.extruir(perfil, -0.022, 0.022, MADERA, col_lado=MADERA)
        for i in range(3):
            for s in (-1, 1):
                m.caja((s * 0.0225, -0.02 - i * 0.008, -0.12 - i * 0.004), (0.002, 0.004, 0.03), MADERA_OSC)
        m.caja((0, -0.014, -0.366), (0.047, 0.136, 0.014), GOMA, r=0.006, k=1)
        portafusil(m, -0.3, -0.06)
    else:
        m.caja((0, 0.035, -0.1), (0.046, 0.06, 0.02), NEGRO, r=0.006, k=1)
        empunadura(m, -0.03, 0.0, POLI, ang=0.3)
        if d["culata"] == "plegable":
            culata_acc(m, "plegable", -0.1, 0.04)
    guardamonte(m, -0.005, 0.07, -0.002)
    lateral_acc(m, d["lateral"], (0.014, 0.017, 0.5))
    return m


def tirador(d):
    m = nueva()
    dz = _dc("tirador", d)
    pesado = d["canon"] == "pesado"
    m.caja((0, 0.022, 0.21), (0.05, 0.052, 0.27), OLIVO, r=0.016)
    for i in range(5):
        for s in (-1, 1):
            m.caja((s * 0.025, 0.024, 0.12 + i * 0.045), (0.003, 0.016, 0.026), OLIVO_OSC)
    m.cilindro((0, 0.04, -0.09), (0, 0.04, 0.15), 0.02, GRIS, lados=16)
    m.caja((-0.02, 0.048, 0.02), (0.003, 0.016, 0.05), HUECO)
    m.caja((0, 0.012, 0.03), (0.048, 0.04, 0.24), OLIVO, r=0.01)
    m.cilindro((-0.012, 0.045, -0.05), (-0.055, 0.02, -0.06), 0.0045, ACERO, lados=8)
    m.elipsoide((-0.058, 0.018, -0.061), (0.011, 0.011, 0.011), PAVON, seg=10)
    r_fin = 0.0135 if pesado else 0.0105
    canon(m, 0.15, 0.77 + dz, 0.04, 0.0165 if pesado else 0.0135, PAVON, r2=r_fin, lados=14)
    if pesado:
        for k in range(6):
            a = k * math.pi / 3
            m.caja((math.cos(a) * 0.0155, 0.04 + math.sin(a) * 0.0155, 0.5), (0.004, 0.004, 0.3), HUECO)
    boca_acc(m, d["boca"], 0.765 + dz, 0.04, r_fin)
    if d["culata"] == "estandar":
        perfil = [(-0.07, 0.03), (-0.07, -0.01), (-0.1, -0.075), (-0.128, -0.08), (-0.13, -0.045),
                  (-0.155, -0.025), (-0.33, -0.075), (-0.34, 0.06), (-0.26, 0.065), (-0.18, 0.052),
                  (-0.12, 0.05)]
        m.extruir(perfil, -0.024, 0.024, OLIVO)
        m.caja((0, 0.07, -0.24), (0.032, 0.018, 0.12), OLIVO_OSC, r=0.006, k=1)
        m.caja((0, -0.008, -0.347), (0.05, 0.14, 0.016), GOMA, r=0.006, k=1)
    else:
        perfil = [(-0.07, 0.03), (-0.07, -0.01), (-0.1, -0.075), (-0.128, -0.08), (-0.13, -0.045),
                  (-0.155, -0.025), (-0.2, -0.04), (-0.2, 0.04), (-0.12, 0.05)]
        m.extruir(perfil, -0.024, 0.024, OLIVO)
        culata_acc(m, "precision", -0.17, 0.02)
    portafusil(m, -0.28, -0.05)
    cargador_acc(m, d["cargador"], 0.11, -0.005, PAVON, largo=0.07, curva=0.0, ancho=0.03, prof=0.075)
    guardamonte(m, -0.05, 0.05, -0.006, OLIVO_OSC)
    if not d["mira"].startswith("telescopio"):
        riel(m, -0.05, 0.2, 0.059)
    mira_acc(m, d["mira"], 0.085, 0.059)
    bajo_acc(m, d["bajo"], 0.3, -0.003)
    return m


def pistola(d, variante=""):
    """variante: "" | "auto" (pistola automatica) | "pesada" (.50, mas grande)."""
    m = nueva()
    if variante == "pesada":
        with m.local(S(1.15, 1.15, 1.25)):
            _pistola(m, d, ACERO, GRIS)
    else:
        _pistola(m, d, NEGRO, POLI, auto=variante == "auto")
    return m


def _pistola(m, d, col_corr, col_arm, auto=False):
    m.caja((0, 0.042, 0.06), (0.028, 0.03, 0.17), col_corr, r=0.0045)
    for i in range(6):
        for s in (-1, 1):
            m.caja((s * 0.014, 0.042, -0.018 + i * 0.006), (0.002, 0.022, 0.0025), HUECO)
    m.caja((0, 0.0575, 0.05), (0.014, 0.002, 0.035), HUECO)
    m.caja((0, 0.017, 0.07), (0.025, 0.022, 0.14), col_arm, r=0.004)
    m.caja((0, 0.007, 0.12), (0.02, 0.006, 0.04), oscuro(col_arm, 0.7))
    dz = armeria.DELTA_CANON_CORTA.get(d.get("canon", "estandar"), 0.0)
    canon(m, 0.14, 0.148 + dz, 0.044, 0.0065, PAVON, lados=10)
    if dz > 0:
        m.caja((0, 0.03, 0.15 + dz / 2), (0.02, 0.02, dz), col_arm, r=0.004)        # guardapolvo largo
    if auto:
        m.caja((0.0135, 0.02, 0.01), (0.004, 0.01, 0.014), (0.6, 0.12, 0.1), r=0.002, k=1)     # selector
    if d.get("boca", "ninguno") != "ninguno":
        boca_acc(m, d["boca"], 0.148 + dz, 0.044, 0.0065)
    if d.get("mira", "hierro") == "hierro":
        m.caja((0, 0.06, -0.017), (0.022, 0.008, 0.008), PAVON)
    else:
        mira_acc(m, d["mira"], 0.0, 0.057)
    m.caja((0, 0.0605, 0.136), (0.004, 0.008, 0.006), PAVON)
    m.caja((0, 0.03, -0.03), (0.01, 0.014, 0.01), PAVON, r=0.003, k=1)
    empunadura(m, -0.002, 0.012, col_arm, ang=0.24, ancho=0.028, alto=0.088, dedos=False)
    if d.get("cargador") == "ampliado":
        m.caja((0, -0.093, -0.03), (0.026, 0.03, 0.04), col_arm, r=0.004)
        m.caja((0, -0.108, -0.032), (0.03, 0.008, 0.045), PAVON, r=0.003, k=1)
    elif d.get("cargador") == "tambor":
        m.caja((0, -0.088, -0.028), (0.024, 0.02, 0.04), col_arm, r=0.004)
        m.cilindro((-0.024, -0.12, -0.026), (0.024, -0.12, -0.026), 0.04, col_arm, lados=18)
    else:
        m.caja((0, -0.076, -0.025), (0.03, 0.008, 0.045), PAVON, r=0.003, k=1)
    guardamonte(m, 0.015, 0.06, 0.008)
    if d.get("culata") == "plegable":
        culata_acc(m, "plegable", -0.035, 0.02)
    lateral_acc(m, d.get("lateral", "ninguno"), (0.0, 0.004, 0.115), abajo=True)


def revolver(d):
    m = nueva()
    fin = 0.2 + _dc("revolver", d)
    canon(m, 0.045, fin, 0.045, 0.0085, GRIS)
    m.caja((0, 0.055, (0.045 + fin) / 2), (0.008, 0.006, fin - 0.05), GRIS, r=0.002, k=1)
    m.caja((0, 0.03, (0.05 + fin) / 2 - 0.03), (0.014, 0.012, max(0.03, fin - 0.11)), GRIS, r=0.004, k=1)
    m.cilindro((0, 0.033, -0.005), (0, 0.033, 0.05), 0.021, GRIS, lados=14, col_tapa=PAVON)
    for k in range(6):
        a = k * math.pi / 3 + math.pi / 6
        m.caja((math.cos(a) * 0.021, 0.033 + math.sin(a) * 0.021, 0.022), (0.004, 0.004, 0.034), PAVON)
    m.caja((0, 0.028, 0.02), (0.02, 0.05, 0.09), GRIS, r=0.004)
    m.caja((0, 0.052, -0.04), (0.006, 0.012, 0.022), PAVON, r=0.002, k=1)
    m.caja((0, 0.061, fin - 0.01), (0.003, 0.01, 0.01), PAVON)
    if d["mira"] != "hierro":
        mira_acc(m, d["mira"], 0.02, 0.059)
    empunadura(m, -0.025, 0.006, MADERA, ang=0.45, ancho=0.03, alto=0.085, dedos=False)
    from .mallas_armas import ORO
    for s in (-1, 1):
        m.elipsoide((s * 0.015, -0.035, -0.04), (0.002, 0.004, 0.004), ORO, seg=6)
    guardamonte(m, -0.005, 0.035, 0.008, GRIS)
    lateral_acc(m, d["lateral"], (0.0, 0.016, 0.1), abajo=True)
    return m


def antimaterial(d):
    m = nueva()
    m.caja((0, 0.03, 0.06), (0.06, 0.1, 0.5), TAN, r=0.012)
    for i in range(6):
        for s in (-1, 1):
            m.caja((s * 0.03, 0.025, 0.15 + i * 0.03), (0.003, 0.04, 0.012), oscuro(TAN, 0.5))
    m.caja((-0.0305, 0.06, -0.02), (0.002, 0.02, 0.08), HUECO)
    m.cilindro((-0.02, 0.065, -0.1), (-0.06, 0.04, -0.11), 0.006, ACERO, lados=8)
    m.elipsoide((-0.064, 0.038, -0.112), (0.013, 0.013, 0.013), PAVON, seg=10)
    riel(m, -0.18, 0.3, 0.08, 0.024)
    canon(m, 0.3, 0.9, 0.045, 0.0175, PAVON, lados=16)
    for k in range(6):
        a = k * math.pi / 3
        m.caja((math.cos(a) * 0.0172, 0.045 + math.sin(a) * 0.0172, 0.55), (0.004, 0.004, 0.38), HUECO)
    boca_acc(m, d["boca"], 0.89, 0.045, 0.0175)
    perfil = [(-0.19, 0.08), (-0.19, -0.03), (-0.26, -0.05), (-0.41, -0.07), (-0.42, 0.06), (-0.3, 0.075)]
    m.extruir(perfil, -0.027, 0.027, TAN)
    m.caja((0, 0.09, -0.32), (0.036, 0.02, 0.12), oscuro(TAN, 0.7), r=0.006, k=1)
    m.caja((0, 0.0, -0.426), (0.056, 0.15, 0.016), GOMA, r=0.006, k=1)
    m.cilindro((0, -0.05, -0.36), (0, -0.11, -0.36), 0.008, PAVON, lados=8)
    cargador_acc(m, d["cargador"], 0.08, -0.02, PAVON, largo=0.1, curva=0.0, ancho=0.04, prof=0.085)
    empunadura(m, -0.04, -0.02, NEGRO, ang=0.3, ancho=0.032)
    guardamonte(m, -0.02, 0.04, -0.02, NEGRO)
    mira_acc(m, d["mira"], 0.065, 0.08)
    bajo_acc(m, d["bajo"], 0.48, 0.0, "grande")
    return m


def ametralladora(d):
    m = nueva()
    dz = _dc("ametralladora", d)
    pesado = d["canon"] == "pesado"
    m.caja((0, 0.03, 0.06), (0.06, 0.1, 0.38), OLIVO, r=0.008)
    m.caja((0, 0.078, 0.05), (0.052, 0.022, 0.17), NEGRO, r=0.006)
    m.cilindro((-0.026, 0.078, -0.035), (0.026, 0.078, -0.035), 0.006, PAVON, lados=8)
    m.caja((-0.031, 0.04, 0.12), (0.003, 0.02, 0.07), HUECO)
    m.caja((-0.035, 0.03, 0.19), (0.014, 0.012, 0.022), PAVON, r=0.003, k=1)
    canon(m, 0.24, 0.6 + dz, 0.045, 0.014 if pesado else 0.011, PAVON)
    m.cilindro((0, 0.045, 0.24), (0, 0.045, 0.4), 0.021, NEGRO, lados=14, col_tapa=PAVON)
    for i in range(5):
        for k in range(6):
            a = k * math.pi / 3
            m.caja((math.cos(a) * 0.021, 0.045 + math.sin(a) * 0.021, 0.26 + i * 0.03),
                   (0.006, 0.006, 0.01), HUECO)
    boca_acc(m, d["boca"], 0.595 + dz, 0.045, 0.014 if pesado else 0.0106)
    m.caja((0, 0.1, 0.25), (0.012, 0.01, 0.08), NEGRO, r=0.004, k=1)
    for z in (0.215, 0.285):
        m.caja((0, 0.085, z), (0.01, 0.025, 0.01), NEGRO)
    if d["mira"] == "hierro":
        m.caja((0, 0.085, 0.45 + min(dz, 0)), (0.004, 0.022, 0.004), PAVON)
        m.caja((0, 0.096, 0.0), (0.026, 0.012, 0.03), PAVON)
        for s in (-1, 1):
            m.caja((s * 0.009, 0.115, -0.005), (0.006, 0.028, 0.012), PAVON)
    else:
        riel(m, -0.03, 0.13, 0.089)
        mira_acc(m, d["mira"], 0.05, 0.089)
    caja_col = c(60, 64, 46)
    alto = 0.15 if d["cargador"] == "ampliado" else 0.1
    m.caja((0.012, -0.015 - alto / 2, 0.12), (0.1, alto, 0.11), caja_col, r=0.01)
    m.caja((0.012, -0.02, 0.12), (0.06, 0.012, 0.03), NEGRO, r=0.004, k=1)
    for i in range(5):
        m.caja((0.06 - i * 0.012, -0.01 + i * 0.008, 0.12), (0.01, 0.006, 0.028), c(170, 140, 60))
    m.caja((0.0625, -0.015 - alto / 2, 0.12), (0.002, alto * 0.5, 0.06), oscuro(OLIVO, 0.8))
    empunadura(m, -0.0, -0.015, NEGRO, ang=0.3)
    guardamonte(m, 0.02, 0.06, -0.005, NEGRO)
    if d["culata"] == "estandar":
        perfil = [(-0.12, 0.06), (-0.12, -0.03), (-0.21, -0.03), (-0.31, -0.07), (-0.315, 0.05), (-0.2, 0.05)]
        m.extruir(perfil, -0.022, 0.022, NEGRO)
        m.caja((0, 0.0, -0.32), (0.046, 0.13, 0.014), GOMA, r=0.006, k=1)
    else:
        culata_acc(m, d["culata"], -0.12, 0.04)
    if d["bajo"] == "bipode":
        bajo_acc(m, "bipode", 0.55 + min(dz, 0), 0.02, "mg")
    else:
        bajo_acc(m, d["bajo"], 0.33, 0.024)
    lateral_acc(m, d["lateral"], (0.021, 0.045, 0.33))
    return m


# ------------------------------------------------------------------ armas nuevas
def batalla(d, dmr=False):
    """Rifle de batalla 7.62 (y su version de tirador designado, mas larga y en color arena)."""
    m = nueva()
    clave = "dmr" if dmr else "batalla"
    dz = _dc(clave, d) + (0.08 if dmr else 0.0)
    cuerpo, mueble = (TAN, TAN) if dmr else (GRIS, OLIVO)
    m.caja((0, 0.008, 0.04), (0.05, 0.056, 0.2), cuerpo, r=0.006)
    m.caja((0, 0.056, 0.085), (0.052, 0.046, 0.33), cuerpo, r=0.007)
    m.caja((-0.0265, 0.056, 0.11), (0.002, 0.02, 0.06), HUECO)
    m.caja((0.028, 0.06, 0.2), (0.012, 0.01, 0.026), PAVON, r=0.003, k=1)                # manija lateral
    m.caja((0, -0.025, 0.14), (0.044, 0.044, 0.07), cuerpo, r=0.004)
    m.caja((0.026, 0.016, 0.03), (0.004, 0.008, 0.012), PAVON, r=0.002, k=1)
    riel(m, -0.06, 0.25, 0.079)
    m.caja((0, 0.048, 0.37), (0.062, 0.064, 0.23), mueble, r=0.012)
    for i in range(5):
        for s in (-1, 1):
            m.caja((s * 0.031, 0.044, 0.29 + i * 0.035), (0.003, 0.014, 0.02), HUECO)
    riel(m, 0.26, 0.48, 0.08, 0.02)
    m.caja((0, 0.014, 0.37), (0.03, 0.006, 0.2), PAVON, r=0.002, k=1)
    canon(m, 0.48, 0.62 + dz, 0.048, 0.011, PAVON, r2=0.0105)
    m.caja((0, 0.053, 0.5), (0.03, 0.03, 0.024), PAVON, r=0.004, k=1)
    boca_acc(m, d["boca"], 0.618 + dz, 0.048, 0.0105)
    if d["mira"] == "hierro":
        mira_hierro(m, 0.0, 0.47, 0.083, 0.045, 0.05)
    else:
        mira_acc(m, d["mira"], 0.085 if d["mira"].startswith("telescopio") else 0.09, 0.079)
    cargador_acc(m, d["cargador"], 0.14, -0.035, PAVON, largo=0.1, curva=0.1, ancho=0.03, prof=0.068)
    empunadura(m, 0.0, -0.012, mueble, ang=0.3)
    guardamonte(m, 0.025, 0.1, -0.004)
    if d["culata"] == "estandar":
        perfil = [(-0.075, 0.07), (-0.075, -0.015), (-0.12, -0.03), (-0.36, -0.085), (-0.37, 0.065),
                  (-0.2, 0.072)]
        m.extruir(perfil, -0.023, 0.023, mueble)
        if dmr:
            m.caja((0, 0.085, -0.24), (0.032, 0.02, 0.13), oscuro(mueble, 0.7), r=0.006, k=1)
        m.caja((0, -0.01, -0.374), (0.05, 0.155, 0.014), GOMA, r=0.006, k=1)
        portafusil(m, -0.3, -0.04)
    else:
        culata_acc(m, d["culata"], -0.075, 0.05)
    bajo_acc(m, d["bajo"], 0.4, 0.014)
    lateral_acc(m, d["lateral"], (0.031, 0.05, 0.43))
    return m


def bullpup(d):
    m = nueva()
    dz = _dc("bullpup", d)
    m.caja((0, 0.03, -0.07), (0.058, 0.1, 0.52), POLI, r=0.016)                    # carcasa
    m.caja((0, 0.04, 0.24), (0.054, 0.066, 0.12), POLI, r=0.016)                   # frente
    m.caja((-0.03, 0.05, -0.16), (0.003, 0.024, 0.07), HUECO)                       # ventana de expulsion
    m.caja((0.0, -0.02, -0.12), (0.06, 0.006, 0.1), oscuro(POLI, 0.6))
    for i in range(4):
        m.caja((0.03, 0.03, -0.27 + i * 0.03), (0.003, 0.05, 0.012), oscuro(POLI, 0.6))
    m.caja((0, 0.02, -0.336), (0.054, 0.12, 0.014), GOMA, r=0.006, k=1)
    m.caja((0.031, 0.06, 0.12), (0.01, 0.012, 0.03), PAVON, r=0.003, k=1)          # palanca de carga
    canon(m, 0.3, 0.42 + dz, 0.045, 0.0095, PAVON)
    boca_acc(m, d["boca"], 0.418 + dz, 0.045, 0.0095)
    riel(m, -0.18, 0.2, 0.08)
    if d["mira"] == "hierro":
        mira_hierro(m, -0.12, 0.19, 0.0895, 0.04, 0.045)
    else:
        mira_acc(m, d["mira"], 0.0, 0.08)
    empunadura(m, 0.04, -0.02, POLI, ang=0.25)
    # guardamonte de mano completa
    m.caja((0, -0.105, 0.075), (0.016, 0.008, 0.1), POLI, r=0.003, k=1)
    m.caja((0, -0.065, 0.12), (0.016, 0.08, 0.01), POLI, r=0.003, k=1)
    with m.local(T(0, -0.025, 0.075) @ Rx(-0.35)):
        m.caja((0, -0.011, 0), (0.005, 0.022, 0.005), PAVON, r=0.002, k=1)
    cargador_acc(m, d["cargador"], -0.12, -0.02, POLI, largo=0.12, curva=0.28)
    portafusil(m, -0.3, 0.07)
    bajo_acc(m, d["bajo"], 0.25, 0.007)
    lateral_acc(m, d["lateral"], (0.027, 0.04, 0.25))
    return m


def pdw(d):
    m = nueva()
    m.caja((0, 0.03, 0.04), (0.052, 0.09, 0.3), POLI, r=0.018)
    m.caja((0, 0.0, 0.2), (0.046, 0.05, 0.1), POLI, r=0.016)
    for i in range(3):
        for s in (-1, 1):
            m.caja((s * 0.026, 0.02, -0.05 + i * 0.04), (0.003, 0.03, 0.018), oscuro(POLI, 0.6))
    largo = 0.18 if d["cargador"] == "reducido" else 0.26
    m.caja((0, 0.09, 0.2 - largo / 2), (0.044, 0.026, largo), (0.38, 0.38, 0.33), r=0.006)    # cargador superior
    m.caja((0, 0.104, 0.2 - largo / 2), (0.03, 0.003, largo * 0.9), (0.6, 0.5, 0.2))           # balas
    canon(m, 0.24, 0.265, 0.04, 0.008, PAVON)
    if d["boca"] == "ninguno":
        m.cilindro((0, 0.04, 0.262), (0, 0.04, 0.28), 0.011, PAVON, lados=12, col_tapa=HUECO)
    else:
        boca_acc(m, d["boca"], 0.264, 0.04, 0.008)
    riel(m, -0.06, 0.12, 0.105)
    if d["mira"] == "hierro":
        mira_hierro(m, -0.04, 0.11, 0.1145, 0.035, 0.04)
    else:
        mira_acc(m, d["mira"], 0.03, 0.105)
    empunadura(m, 0.0, -0.015, POLI, ang=0.2, alto=0.09)
    guardamonte(m, 0.012, 0.08, -0.012)
    if d["culata"] == "estandar":
        m.caja((0, 0.03, -0.17), (0.05, 0.085, 0.12), POLI, r=0.02)
        m.caja((0, 0.03, -0.232), (0.052, 0.1, 0.012), GOMA, r=0.006, k=1)
    else:
        culata_acc(m, "sin_culata", -0.11, 0.04)
    bajo_acc(m, d["bajo"], 0.18, -0.025)
    lateral_acc(m, d["lateral"], (0.023, 0.01, 0.19))
    return m


def escopeta_auto(d):
    m = nueva()
    fin = 0.62 + _dc("escopeta_auto", d)
    m.caja((0, 0.03, 0.06), (0.052, 0.072, 0.26), NEGRO, r=0.008)
    m.caja((-0.0265, 0.04, 0.09), (0.002, 0.024, 0.07), HUECO)
    m.caja((0.029, 0.045, 0.16), (0.01, 0.012, 0.024), PAVON, r=0.003, k=1)
    canon(m, 0.19, fin, 0.05, 0.0135, GRIS, lados=14)
    m.caja((0, 0.042, 0.32), (0.058, 0.06, 0.2), POLI, r=0.018)
    for i in range(4):
        for s in (-1, 1):
            m.caja((s * 0.029, 0.04, 0.26 + i * 0.04), (0.003, 0.014, 0.024), HUECO)
    boca_acc(m, d["boca"], fin, 0.05, 0.0135)
    riel(m, -0.02, 0.18, 0.066)
    if d["mira"] == "hierro":
        mira_hierro(m, 0.0, 0.17, 0.075, 0.035, 0.04)
    else:
        mira_acc(m, d["mira"], 0.07, 0.066)
    if d["cargador"] == "tambor":
        cargador_acc(m, "tambor", 0.11, -0.005, POLI, largo=0.12, curva=0.1, ancho=0.034, prof=0.06)
    else:
        cargador(m, 0.11, -0.005, POLI, largo=0.13 if d["cargador"] == "ampliado" else 0.09, curva=0.08,
                 ancho=0.034, prof=0.062)
    empunadura(m, 0.0, -0.008, POLI, ang=0.3)
    guardamonte(m, 0.02, 0.07, -0.004)
    if d["culata"] == "estandar":
        culata_tubo(m, -0.07, 0.045, POLI, 0.22)
    else:
        culata_acc(m, d["culata"], -0.07, 0.045)
    bajo_acc(m, d["bajo"], 0.34, 0.012)
    lateral_acc(m, d["lateral"], (0.029, 0.042, 0.35))
    return m


CONSTRUCTORES = {
    "rifle": rifle, "carabina": carabina, "cuerno": cuerno, "cuerno_corto": lambda d: cuerno(d, corto=True),
    "subfusil": subfusil, "escopeta": escopeta, "tirador": tirador, "pistola": pistola,
    "pistola_auto": lambda d: pistola(d, "auto"), "pistola_pesada": lambda d: pistola(d, "pesada"),
    "revolver": revolver, "antimaterial": antimaterial, "ametralladora": ametralladora, "batalla": batalla,
    "dmr": lambda d: batalla(d, dmr=True), "bullpup": bullpup, "pdw": pdw, "escopeta_auto": escopeta_auto,
}

# riel (base) de cada arma para la linea de mira con optica; "hierro" = linea con miras de hierro si la de
# fabrica es optica
MONTAJES = {
    "rifle": dict(riel=0.0745), "carabina": dict(riel=0.071, hierro=0.11), "cuerno": dict(riel=0.08),
    "cuerno_corto": dict(riel=0.08), "subfusil": dict(riel=0.07), "escopeta": dict(riel=0.067),
    "tirador": dict(riel=0.059), "pistola": dict(riel=0.057), "pistola_auto": dict(riel=0.057),
    "pistola_pesada": dict(riel=0.0656), "revolver": dict(riel=0.059), "antimaterial": dict(riel=0.08),
    "ametralladora": dict(riel=0.089), "batalla": dict(riel=0.079), "dmr": dict(riel=0.079, hierro=0.12),
    "bullpup": dict(riel=0.08), "pdw": dict(riel=0.105, hierro=0.135), "escopeta_auto": dict(riel=0.066, hierro=0.1),
}
