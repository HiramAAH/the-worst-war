"""Utileria y vegetacion detalladas para los escenarios (mallas unitarias, caja [-0.5, 0.5]^3).

Se hornean en la malla estatica del nivel (render.malla_cajas) sustituyendo a la caja de cada objeto,
asi que la fisica, la navegacion y las balas siguen usando las mismas cajas. Son ligeras a proposito:
un mapa puede tener miles de arboles.
"""
import math

import numpy as np

from . import mallas
from .mallas import Malla
from .mat import Rx, Ry, T

B = (1.0, 1.0, 1.0)


def g(k):
    return (k, k, k)


def _ruido(seed, *xs):
    """Ruido determinista suave en [-1, 1]."""
    v = 0.0
    for i, x in enumerate(xs):
        v += np.sin(x * (1.7 + 0.37 * i) + seed * 2.3 + i) * 0.5 + np.sin(x * (3.1 + 0.21 * i) - seed) * 0.3
    return np.clip(v / max(1, len(xs)) * 1.4, -1.0, 1.0)


# ------------------------------------------------------------------ vegetacion
def _tronco():
    m = Malla()
    m.cilindro((0, -0.5, 0), (0, -0.38, 0), 0.5, g(0.85), r2=0.38, lados=7, tapas=False)
    m.cilindro((0, -0.38, 0), (0, 0.5, 0), 0.38, B, r2=0.3, lados=7, tapas=False, fase=0.4)
    return m


def _copa(seed):
    def f():
        m = Malla()

        def sup(U, V):
            th = U * 2 * math.pi
            ph = (V - 0.5) * math.pi
            r = 0.5 * (0.82 + 0.16 * np.sin(th * 3 + seed) * np.cos(ph * 2 + seed)
                       + 0.1 * np.sin(th * 5 - seed * 1.3) * np.cos(ph))
            x = np.cos(ph) * np.sin(th) * r
            y = np.sin(ph) * r * 1.05
            z = np.cos(ph) * np.cos(th) * r
            return np.stack([x, y, z], axis=-1)
        m.superficie(sup, 10, 6, B, colfn=lambda U, V: 0.62 + 0.45 * V + 0.08 * np.sin(U * 31 + seed))
        return m.facetar()
    return f


def _pino_nivel(seed):
    def f():
        m = Malla()
        n = 7

        def sup(U, V):
            th = U * 2 * math.pi
            lobulo = 0.5 + 0.5 * np.cos(th * n + seed)
            r = (1.0 - V) * (0.4 + 0.12 * lobulo)
            y = -0.5 + V * 1.0 - 0.18 * (1.0 - V) * lobulo
            return np.stack([np.sin(th) * r, y, np.cos(th) * r], axis=-1)
        m.superficie(sup, n * 2, 2, B, colfn=lambda U, V: 0.7 + 0.4 * V)
        return m.facetar()
    return f


def _palma_tronco():
    m = Malla()
    for i in range(8):
        y0 = -0.5 + i / 8
        x0, x1 = 0.12 * math.sin(i * 0.35), 0.12 * math.sin((i + 1) * 0.35)
        m.cilindro((x0, y0, 0), (x1, y0 + 1 / 8, 0), 0.5 - i * 0.02, B, r2=0.4 - i * 0.02, lados=8,
                   col_tapa=g(0.7))
    return m


def _hoja_palma():
    """Fronda: nervio a lo largo de +Z que se arquea hacia abajo, con foliolos en zigzag."""
    m = Malla()

    def sup(U, V):
        z = -0.5 + V
        y = 0.45 - 1.1 * V * V
        w = 0.5 * np.sin(np.pi * np.clip(V * 1.05, 0, 1)) * (0.75 + 0.25 * np.sign(np.sin(V * 40)))
        x = (U - 0.5) * 2 * w
        y = y - 0.25 * np.abs(U - 0.5) * 2
        return np.stack([x, y, z], axis=-1)
    m.superficie(sup, 4, 18, B, cerrada_u=False, colfn=lambda U, V: 0.75 + 0.35 * (1 - np.abs(U - 0.5) * 2))
    return m


def _cactus():
    m = Malla()
    costillas = 10

    def sup(U, V):
        th = U * 2 * math.pi
        r = 0.5 - 0.07 * (0.5 + 0.5 * np.cos(th * costillas))
        tapa = np.clip((V - 0.82) / 0.18, 0, 1)
        r = r * np.sqrt(np.maximum(1 - tapa ** 2, 0.0))
        y = -0.5 + np.minimum(V, 0.82) * (0.92 / 0.82) + tapa * 0.08
        return np.stack([np.sin(th) * r, y, np.cos(th) * r], axis=-1)
    m.superficie(sup, costillas * 2, 5, B, colfn=lambda U, V: 0.8 + 0.25 * (np.cos(U * 2 * math.pi * costillas) > 0))
    return m


def _nopal():
    m = Malla()
    m.elipsoide((0, 0, 0), (0.5, 0.5, 0.5), B, seg=8, anillos=4)
    for k in range(3):
        a = k * 2.4
        m.caja((math.sin(a) * 0.3, math.cos(a * 1.3) * 0.3, 0.42 * (1 if k % 2 else -1)), (0.06, 0.06, 0.2),
               g(0.55))
    return m


def _roca(seed):
    def f():
        m = Malla()

        def sup(U, V):
            th = U * 2 * math.pi
            ph = -0.35 * math.pi + V * 0.85 * math.pi
            r = 0.5 * (0.78 + 0.2 * np.sin(th * 2 + seed) * np.cos(ph * 1.5 + seed * 0.7)
                       + 0.12 * np.sin(th * 4 - seed * 2.1) + 0.06 * np.cos(ph * 5 + seed))
            x = np.cos(ph) * np.sin(th) * r * 1.05
            y = np.sin(ph) * r * 0.95 + 0.05
            z = np.cos(ph) * np.cos(th) * r * 1.05
            return np.stack([x, np.maximum(y, -0.5), z], axis=-1)
        m.superficie(sup, 9, 5, B, colfn=lambda U, V: 0.78 + 0.3 * V + 0.06 * np.sin(U * 23 + seed))
        return m.facetar()
    return f


# ------------------------------------------------------------------ utileria
def _costales():
    m = Malla()
    for i in range(4):
        x = -0.375 + i * 0.25
        m.caja((x, 0, 0), (0.24, 0.92, 0.96), B, r=0.11, k=1)
        m.caja((x, 0.0, 0.0), (0.245, 0.04, 0.97), g(0.8))
    return m


def _barril():
    m = Malla()
    m.cilindro((0, -0.5, 0), (0, 0.5, 0), 0.5, B, lados=16, col_tapa=g(0.8))
    for y in (-0.28, 0.0, 0.28):
        m.cilindro((0, y - 0.03, 0), (0, y + 0.03, 0), 0.515, g(0.75), lados=16, tapas=False)
    m.cilindro((0, 0.5, 0), (0, 0.52, 0), 0.5, g(0.7), lados=16, tapas=False)
    m.cilindro((0.25, 0.5, 0.1), (0.25, 0.53, 0.1), 0.08, g(0.6), lados=8)
    return m


def _paquete():
    m = Malla()
    m.caja((0, 0, 0), (1, 1, 1), B, r=0.12, k=1)
    for x in (-0.25, 0.25):
        m.caja((x, 0, 0), (0.12, 1.02, 1.02), g(0.72))
    return m


def _poste():
    m = Malla()
    m.cilindro((0, -0.5, 0), (0, 0.5, 0), 0.5, B, r2=0.34, lados=10)
    m.cilindro((0, -0.5, 0), (0, -0.47, 0), 0.75, g(0.8), lados=10)
    return m


def _redondo():
    m = Malla()
    m.caja((0, 0, 0), (1, 1, 1), B, r=0.25, k=1)
    return m


def _lampara():
    m = Malla()
    m.elipsoide((0, 0.1, 0), (0.5, 0.45, 0.5), B, seg=12, anillos=5, y0=0.0)
    m.cilindro((0, -0.5, 0), (0, 0.1, 0), 0.42, B, r2=0.5, lados=12)
    return m


def _tienda():
    """Tienda de campana: paredes bajas y techo a dos aguas (la caja original mide 2.4 m)."""
    m = Malla()
    m.extruir([(-0.5, -0.5), (0.5, -0.5), (0.5, 0.05), (0.0, 0.5), (-0.5, 0.05)], -0.5, 0.5, B, eje="x")
    m.extruir([(-0.15, -0.5), (0.15, -0.5), (0.0, 0.2)], 0.501, 0.505, g(0.4), eje="x")       # puerta
    for x in (-0.25, 0.0, 0.25):
        m.caja((x, 0.29, 0.0), (0.012, 0.42, 1.01), g(0.8))
    return m


def _tabla():
    """Madera con vetas (postes, tablones)."""
    m = Malla()
    m.caja((0, 0, 0), (1, 1, 1), B, r=0.06, k=1)
    for i in range(3):
        m.caja((0, -0.3 + i * 0.3, 0.0), (1.005, 0.02, 1.005), g(0.82))
    return m


_DEF = {"tronco": _tronco, "copa0": _copa(0.0), "copa1": _copa(1.7), "copa2": _copa(3.9),
        "pino0": _pino_nivel(0.0), "pino1": _pino_nivel(2.0), "palma_tronco": _palma_tronco,
        "hoja_palma": _hoja_palma, "cactus": _cactus, "nopal": _nopal, "roca0": _roca(0.0), "roca1": _roca(2.2),
        "roca2": _roca(4.1), "costales": _costales, "barril": _barril, "paquete": _paquete, "poste": _poste,
        "redondo": _redondo, "lampara": _lampara, "tienda": _tienda, "tabla": _tabla}

TIPOS = {n: mallas.definir("esc:" + n, f, lod=0) for n, f in _DEF.items()}


def tipo(nombre):
    return TIPOS[nombre]
