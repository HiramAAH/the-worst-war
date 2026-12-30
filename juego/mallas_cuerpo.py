"""Partes del cuerpo y ropa detalladas, como mallas "unitarias" (caja [-0.5, 0.5]^3).

Cada una sustituye 1:1 a la caja de la pieza original (misma matriz), asi que poses, animaciones, gore y
desmembramientos funcionan igual. El color de la pieza (piel, camisa...) multiplica el color de los
vertices: aqui los vertices solo llevan sombreados (costuras, suelas, bolsas) como multiplicadores.
"""
import math

import numpy as np

from . import mallas
from .mallas import Malla
from .mat import Rx, T

B = (1.0, 1.0, 1.0)          # blanco: toma el color de la pieza


def g(k):
    return (k, k, k)


# ------------------------------------------------------------------ cuerpo
def _torso():
    m = Malla()
    m.loft([(-0.5, 0.41, 0.42), (-0.3, 0.42, 0.44), (-0.05, 0.45, 0.47, 0.02), (0.18, 0.49, 0.48, 0.03),
            (0.36, 0.5, 0.43), (0.46, 0.44, 0.34), (0.5, 0.26, 0.24)], B, seg=20, p=3.0)
    # tapeta con botones, bolsas de pecho y costuras
    m.caja((0, -0.02, 0.475), (0.05, 0.9, 0.03), g(0.86), r=0.01, k=1)
    for i in range(4):
        m.elipsoide((0, 0.3 - i * 0.22, 0.495), (0.018, 0.018, 0.012), g(0.7), seg=6)
    for s in (-1, 1):
        m.caja((s * 0.22, 0.14, 0.47), (0.24, 0.22, 0.05), g(0.92), r=0.02, k=1)
        m.caja((s * 0.22, 0.24, 0.49), (0.25, 0.06, 0.03), g(0.8), r=0.01, k=1)
        m.caja((s * 0.47, 0.36, 0.0), (0.06, 0.05, 0.6), g(0.82), r=0.02, k=1)     # costura de hombro
    m.caja((0, 0.45, 0.0), (0.5, 0.1, 0.42), g(0.9), r=0.04, k=1)                  # cuello de camisa
    return m


def _cadera():
    m = Malla()
    m.loft([(-0.5, 0.5, 0.49), (0.0, 0.47, 0.46), (0.5, 0.44, 0.44)], B, seg=18, p=3.4)
    m.loft([(0.12, 0.475, 0.465), (0.48, 0.455, 0.455)], g(0.5), seg=18, p=3.4)        # cinturon
    for s in (-1, 1):
        m.caja((s * 0.3, 0.27, 0.45), (0.05, 0.45, 0.04), g(0.5), r=0.01, k=1)       # presillas
    return m


def _cuello():
    m = Malla()
    m.cilindro((0, -0.5, 0), (0, 0.5, 0), 0.5, B, r2=0.45, lados=14)
    m.caja((0, 0.1, 0.42), (0.28, 0.35, 0.12), g(0.93), r=0.05, k=1)                # nuez
    return m


def _cabeza():
    m = Malla()
    m.loft([(-0.5, 0.24, 0.24, 0.1), (-0.4, 0.38, 0.4, 0.06), (-0.18, 0.46, 0.47, 0.02),
            (0.08, 0.49, 0.49), (0.3, 0.48, 0.5, -0.01), (0.43, 0.42, 0.45, -0.02), (0.5, 0.26, 0.3, -0.03)],
           B, seg=20, p=2.5)
    # nariz, cejas, boca y orejas
    with m.local(T(0, -0.02, 0.5) @ Rx(-0.25)):
        m.caja((0, 0, 0), (0.1, 0.2, 0.14), g(0.96), r=0.04, k=2)
    m.caja((0, 0.19, 0.49), (0.5, 0.05, 0.06), g(0.85), r=0.02, k=1)
    m.caja((0, -0.25, 0.47), (0.18, 0.03, 0.04), g(0.55), r=0.012, k=1)
    for s in (-1, 1):
        m.elipsoide((s * 0.48, 0.03, -0.02), (0.06, 0.15, 0.1), g(0.93), seg=10)
    return m


def _ojos():
    m = Malla()
    m.elipsoide((0, 0, 0), (0.5, 0.5, 0.5), B, seg=8)
    return m


def _casco():
    m = Malla()
    m.elipsoide((0, -0.5, 0), (0.5, 1.0, 0.5), B, seg=20, anillos=8, y0=0.0)
    m.elipsoide((0, -0.42, 0), (0.505, 0.12, 0.505), g(0.8), seg=20, anillos=4, y0=-0.3, y1=0.3)   # cinta
    m.caja((0, -0.15, 0.48), (0.18, 0.28, 0.08), g(0.7), r=0.03, k=1)                               # soporte
    for s in (-1, 1):
        m.caja((s * 0.47, -0.2, 0.15), (0.06, 0.2, 0.26), g(0.75), r=0.02, k=1)                     # rieles
    return m


def _casco_ala():
    m = Malla()
    m.cilindro((0, -0.5, 0), (0, 0.5, 0), 0.5, B, r2=0.46, lados=20, col_tapa=g(0.5))
    return m


def _sombrero_ala():
    m = Malla()

    def f(U, V):
        th = U * 2 * math.pi
        r = 0.08 + V * 0.42
        lado = np.abs(np.sin(th)) ** 2
        y = -0.3 + np.maximum(r - 0.3, 0) ** 2 * (14.0 + 30.0 * lado)
        return np.stack([np.sin(th) * r, y, np.cos(th) * r], axis=-1)
    m.superficie(f, 28, 6, B, colfn=lambda U, V: 1.0 - 0.2 * (V > 0.88))
    return m


def _sombrero_copa():
    m = Malla()
    m.loft([(-0.5, 0.5, 0.5), (0.1, 0.47, 0.47), (0.4, 0.42, 0.42), (0.5, 0.25, 0.3)], B, seg=18, p=2.6,
           tapa_abajo=False)
    m.caja((0, 0.47, 0), (0.08, 0.1, 0.7), g(0.75), r=0.03, k=1)                   # pliegue de la copa
    return m


def _gorra():
    m = Malla()
    m.elipsoide((0, -0.5, 0), (0.5, 1.0, 0.5), B, seg=18, anillos=7, y0=0.0)
    m.elipsoide((0, 0.5, 0), (0.08, 0.06, 0.08), g(0.85), seg=8)
    for k in range(3):
        a = k * math.pi / 3
        m.caja((0, 0.1, 0), (0.02, 0.9, 1.0), g(0.88))      # costuras (planas, quedan dentro)
    return m


def _visera():
    m = Malla()

    def f(U, V):
        x = (U - 0.5) * 1.0
        z = -0.5 + V * 1.0
        y = 0.25 - 1.3 * x * x - 0.2 * V
        return np.stack([x * (1.0 - 0.25 * V), y, z], axis=-1)
    m.superficie(f, 10, 4, B, cerrada_u=False)
    return m


def _paliacate():
    """Paliacate amarrado sobre nariz y boca: tela curva con pico hacia abajo."""
    m = Malla()

    def f(U, V):
        x = (U - 0.5) * 1.0
        pico = 0.9 * (1.0 - np.abs(2 * U - 1))
        y = 0.5 - V * (1.0 + pico)
        z = 0.3 - 7.0 * x * x + 0.15 * np.sin(U * 9) * V * 0.3
        return np.stack([x, y, z], axis=-1)
    m.superficie(f, 14, 5, B, cerrada_u=False, colfn=lambda U, V: 1.0 - 0.18 * (np.sin(U * 40) > 0.6))
    return m


def _disco():
    m = Malla()
    m.cilindro((0, -0.5, 0), (0, 0.5, 0), 0.5, B, lados=20)
    return m


def _pelo():
    m = Malla()
    m.elipsoide((0, -0.5, 0), (0.5, 1.0, 0.5), B, seg=16, anillos=6, y0=0.0)
    for k in range(9):
        a = k * 2 * math.pi / 9
        m.elipsoide((math.sin(a) * 0.38, 0.0, math.cos(a) * 0.38 - 0.05), (0.14, 0.4, 0.14), g(0.85), seg=6)
    return m


def _pierna():
    m = Malla()
    m.loft([(-0.5, 0.36, 0.38), (-0.4, 0.37, 0.4), (-0.18, 0.41, 0.44, -0.02), (0.0, 0.41, 0.44, 0.04),
            (0.08, 0.42, 0.44, 0.03), (0.3, 0.47, 0.48), (0.5, 0.5, 0.5)], B, seg=16, p=2.4)
    for s in (-1, 1):
        m.caja((s * 0.43, 0.15, 0.02), (0.14, 0.2, 0.6), g(0.9), r=0.04, k=1)       # bolsa lateral
        m.caja((s * 0.47, 0.23, 0.02), (0.07, 0.05, 0.62), g(0.78), r=0.02, k=1)
    m.caja((0, 0.02, 0.44), (0.5, 0.06, 0.06), g(0.8), r=0.02, k=1)                  # rodilla
    return m


def _bota():
    m = Malla()
    m.caja((0, -0.36, 0.02), (1.04, 0.28, 1.0), g(0.45), r=0.1, k=2)                # suela
    m.caja((0, -0.47, 0.02), (1.06, 0.08, 1.02), g(0.3), r=0.03, k=1)
    m.loft([(-0.25, 0.48, 0.42, -0.18), (0.2, 0.46, 0.4, -0.18), (0.5, 0.47, 0.4, -0.18)], B, seg=14, p=2.6)
    m.elipsoide((0, -0.24, 0.14), (0.49, 0.42, 0.36), B, seg=14, anillos=6, y0=0.0)    # empeine y puntera
    for i in range(4):
        m.caja((0, 0.36 - i * 0.16, 0.2 - i * 0.03), (0.42, 0.05, 0.08), g(0.55), r=0.02, k=1)  # agujetas
    return m


def _brazo():
    """Segmento de brazo: eje Z del hombro (-0.5) a la mano (+0.5)."""
    m = Malla()
    with m.local(Rx(math.pi / 2)):
        m.loft([(-0.5, 0.34, 0.34), (-0.44, 0.47, 0.47), (-0.15, 0.5, 0.48), (0.15, 0.45, 0.44),
                (0.38, 0.4, 0.38), (0.42, 0.45, 0.43), (0.49, 0.44, 0.42), (0.5, 0.3, 0.3)], B, seg=14, p=2.2,
               colfn=lambda U, V: np.where(V > 0.8, 0.8, 1.0))
    return m


def _mano():
    m = Malla()
    m.caja((0, 0.05, -0.12), (0.78, 0.8, 0.62), B, r=0.18, k=2)                      # palma
    for i in range(4):
        x = -0.3 + i * 0.2
        m.caja((x, -0.02 - abs(i - 1.5) * 0.04, 0.27), (0.19, 0.78, 0.3), g(0.95), r=0.08, k=2)  # dedos
        m.elipsoide((x, 0.32, 0.22), (0.1, 0.1, 0.1), g(0.97), seg=6)                         # nudillos
    with m.local(T(0.0, 0.38, 0.05) @ Rx(-0.5)):
        m.caja((0, 0, 0), (0.24, 0.22, 0.5), g(0.97), r=0.09, k=2)                   # pulgar
    return m


# ------------------------------------------------------------------ equipo
def _chaleco():
    m = Malla()
    m.loft([(-0.5, 0.47, 0.47), (-0.3, 0.48, 0.49), (0.3, 0.49, 0.5), (0.48, 0.42, 0.44), (0.5, 0.3, 0.33)],
           B, seg=18, p=3.6)
    for i in range(4):
        m.caja((0, -0.32 + i * 0.16, 0.0), (0.99, 0.045, 1.02), g(0.78), r=0.02, k=1)   # cintas molle
    for s in (-1, 1):
        m.caja((s * 0.3, 0.52, 0.0), (0.22, 0.12, 0.92), g(0.9), r=0.04, k=1)          # hombreras
        m.caja((s * 0.5, -0.05, 0.0), (0.04, 0.7, 0.35), g(0.7), r=0.015, k=1)         # costado
    m.caja((0, 0.15, 0.51), (0.4, 0.18, 0.04), g(0.85), r=0.02, k=1)                   # parche
    return m


def _bolsas():
    m = Malla()
    for i in range(3):
        x = -0.33 + i * 0.33
        m.caja((x, -0.05, 0), (0.3, 0.9, 0.95), B, r=0.08, k=2)
        m.caja((x, 0.4, 0.12), (0.31, 0.22, 0.85), g(0.82), r=0.06, k=1)               # solapa
        m.caja((x, 0.25, 0.5), (0.08, 0.15, 0.05), g(0.5), r=0.02, k=1)                # broche
    return m


def _mochila():
    m = Malla()
    m.caja((0, -0.05, 0), (0.96, 0.9, 0.9), B, r=0.15, k=2)
    m.caja((0, 0.4, 0.05), (0.98, 0.25, 0.95), g(0.85), r=0.1, k=2)                   # tapa
    m.caja((0, -0.2, -0.45), (0.7, 0.45, 0.25), g(0.9), r=0.08, k=2)                  # bolsa exterior
    for s in (-1, 1):
        m.caja((s * 0.5, -0.1, 0), (0.15, 0.55, 0.6), g(0.88), r=0.06, k=1)           # bolsas laterales
        m.caja((s * 0.3, 0.0, 0.47), (0.12, 0.95, 0.08), g(0.6), r=0.03, k=1)         # correas
    return m


def _bolsa_chica():
    m = Malla()
    m.caja((0, -0.05, 0), (0.95, 0.9, 0.9), B, r=0.2, k=2)
    m.caja((0, 0.38, 0.05), (1.0, 0.25, 0.95), g(0.8), r=0.1, k=1)
    return m


# ------------------------------------------------------------------ registro
_DEF = {"torso": _torso, "cadera": _cadera, "cuello": _cuello, "cabeza": _cabeza, "ojo": _ojos,
        "casco": _casco, "casco_ala": _casco_ala, "sombrero_ala": _sombrero_ala,
        "sombrero_copa": _sombrero_copa, "gorra": _gorra, "visera": _visera, "pelo": _pelo,
        "pierna": _pierna, "bota": _bota, "brazo": _brazo, "mano": _mano, "chaleco": _chaleco,
        "bolsas": _bolsas, "mochila": _mochila, "bolsa_chica": _bolsa_chica, "paliacate": _paliacate,
        "disco": _disco}

# (rugosidad, metal): tela mate, piel satinada, casco pintado, ojos humedos, botas de cuero
T_, P_ = "tela", "piel"
_MAT = {"torso": (0.88, 0, T_), "cadera": (0.88, 0, T_), "cuello": (0.5, 0, P_), "cabeza": (0.5, 0, P_),
        "ojo": (0.12,), "casco": (0.55, 0, "plastico"), "casco_ala": (0.55, 0, "plastico"),
        "sombrero_ala": (0.82, 0, T_), "sombrero_copa": (0.82, 0, T_), "gorra": (0.85, 0, T_),
        "visera": (0.6, 0, "plastico"), "pelo": (0.65, 0, "hojas"), "pierna": (0.9, 0, T_), "bota": (0.42, 0, P_),
        "brazo": (0.8, 0, T_), "mano": (0.55, 0, P_), "chaleco": (0.8, 0, T_), "bolsas": (0.85, 0, T_),
        "mochila": (0.85, 0, T_), "bolsa_chica": (0.85, 0, T_), "paliacate": (0.9, 0, T_), "disco": (1.0,)}

TIPOS = {n: mallas.definir("cuerpo:" + n, mallas.con_material(f, *_MAT.get(n, (0.75,))), lod=0)
         for n, f in _DEF.items()}
