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

# (rugosidad, metal) de cada malla del escenario
_MAT = {"tronco": (0.9, 0, "corteza"), "copa0": (0.72, 0, "hojas"), "copa1": (0.72, 0, "hojas"),
        "copa2": (0.72, 0, "hojas"), "pino0": (0.8, 0, "hojas"), "pino1": (0.8, 0, "hojas"),
        "palma_tronco": (0.9, 0, "corteza"), "hoja_palma": (0.6, 0, "hojas"), "cactus": (0.55, 0, "plastico"),
        "nopal": (0.55, 0, "plastico"), "roca0": (0.82, 0, "roca"), "roca1": (0.82, 0, "roca"),
        "roca2": (0.82, 0, "roca"), "costales": (0.95, 0, "tela"), "barril": (0.42, 0.35, "metal"),
        "paquete": (0.35, 0, "plastico"), "poste": (0.75, 0, "madera"), "redondo": (0.7, 0, "madera"),
        "lampara": (0.4, 0.8, "metal"), "tienda": (0.9, 0, "tela"), "tabla": (0.75, 0, "madera")}

TIPOS = {n: mallas.definir("esc:" + n, mallas.con_material(f, *_MAT.get(n, (0.75,))), lod=0)
         for n, f in _DEF.items()}


def tipo(nombre):
    return TIPOS[nombre]


# ------------------------------------------------------------------ vegetacion menuda (instanciada)
# Mallas "locales" (en metros, base en y = 0) para las miles de matas que siembra vegetacion.py.
# El color de la instancia (el del suelo) multiplica el degradado de los vertices; las flores traen
# sus propios colores.
def _hojas_pasto(m, rng, n, alto, ancho, col_base, col_punta, abre=0.06):
    for _ in range(n):
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0, abre)
        bx, bz = math.cos(a) * r, math.sin(a) * r
        h = alto * rng.uniform(0.6, 1.0)
        w = ancho * rng.uniform(0.7, 1.2)
        inc = rng.uniform(0.06, 0.22) * h / alto
        dx, dz = math.cos(a + rng.uniform(-0.6, 0.6)), math.sin(a + rng.uniform(-0.6, 0.6))
        px, pz = -dz, dx                                   # ancho de la hoja (perpendicular a la caida)
        b0 = np.array((bx - px * w, 0.0, bz - pz * w))
        b1 = np.array((bx + px * w, 0.0, bz + pz * w))
        mid = np.array((bx + dx * inc * 0.35, h * 0.55, bz + dz * inc * 0.35))
        m0, m1 = mid - np.array((px, 0, pz)) * w * 0.6, mid + np.array((px, 0, pz)) * w * 0.6
        tip = np.array((bx + dx * inc, h, bz + dz * inc))
        fn = np.cross(b1 - b0, tip - b0)
        fn /= max(np.linalg.norm(fn), 1e-9)
        nor = fn * 0.35 + np.array((0.0, 1.0, 0.0))        # casi hacia arriba: se ilumina como el suelo
        nor /= np.linalg.norm(nor)
        cb, cm, ct = np.array(col_base), (np.array(col_base) + np.array(col_punta)) / 2, np.array(col_punta)
        m.agregar([b0, b1, m1, b0, m1, m0, m0, m1, tip], [nor] * 9, [cb, cb, cm, cb, cm, cm, cm, cm, ct])


def _pasto():
    m = Malla()
    with m.material(0.75):
        _hojas_pasto(m, np.random.default_rng(3), 10, 0.42, 0.028, (0.42, 0.42, 0.42), (1.05, 1.05, 1.0))
    return m


def _flores(petalo, centro):
    def f():
        m = Malla()
        rng = np.random.default_rng(int(sum(petalo) * 100))
        with m.material(0.7):
            _hojas_pasto(m, rng, 5, 0.3, 0.018, (0.16, 0.28, 0.1), (0.35, 0.55, 0.2))
        with m.material(0.55):
            for i in range(3):
                a = i * 2.1 + 0.4
                x, z, y = math.cos(a) * 0.05, math.sin(a) * 0.05, 0.26 + 0.06 * i
                m.cilindro((x, y - 0.22, z), (x, y, z), 0.004, (0.2, 0.35, 0.12), lados=4, tapas=False)
                m.elipsoide((x, y, z), (0.05, 0.014, 0.05), petalo, seg=6, anillos=2)
                m.elipsoide((x, y + 0.008, z), (0.012, 0.008, 0.012), centro, seg=4, anillos=2)
        return m
    return f


def _arbusto():
    m = Malla()
    rng = np.random.default_rng(9)
    with m.material(0.72, 0.0, "hojas"):
        for i in range(4):
            a = i * 1.7
            r = 0.12 if i else 0.0
            n0 = len(m.partes)
            m.elipsoide((math.cos(a) * r, 0.2 + 0.05 * (i % 2), math.sin(a) * r),
                        (rng.uniform(0.2, 0.28), rng.uniform(0.18, 0.26), rng.uniform(0.2, 0.28)),
                        g(rng.uniform(0.75, 1.0)), seg=7, anillos=4, y0=-0.4)
            m.facetar(n0)
    return m


def _piedritas():
    m = Malla()
    rng = np.random.default_rng(5)
    with m.material(0.85, 0.0, "roca"):
        for i in range(4):
            a = rng.uniform(0, 6.3)
            r = rng.uniform(0.0, 0.2)
            s = rng.uniform(0.035, 0.08)
            n0 = len(m.partes)
            m.elipsoide((math.cos(a) * r, s * 0.25, math.sin(a) * r), (s * 1.3, s * 0.7, s),
                        g(rng.uniform(0.75, 1.0)), seg=5, anillos=2, y0=-0.3)
            m.facetar(n0)
    return m


VEGETACION = {
    "pasto": mallas.definir("veg:pasto", _pasto),
    "flores0": mallas.definir("veg:flores0", _flores((0.98, 0.82, 0.18), (0.9, 0.5, 0.1))),
    "flores1": mallas.definir("veg:flores1", _flores((0.78, 0.55, 0.92), (0.98, 0.9, 0.4))),
    "flores2": mallas.definir("veg:flores2", _flores((0.97, 0.96, 0.92), (0.95, 0.8, 0.2))),
    "arbusto": mallas.definir("veg:arbusto", _arbusto),
    "piedritas": mallas.definir("veg:piedritas", _piedritas),
}
