"""Los tres escenarios: asalto a casa, asalto en la sierra y emboscada en la ciudad."""
import math
import random
from dataclasses import dataclass, field

import numpy as np

from .fisica import Terreno


class Caja:
    __slots__ = ("c", "t", "color", "yaw", "solida", "bala", "vista", "emis", "dinamica", "idx_fis")

    def __init__(self, c, t, color, yaw, solida, bala, vista, emis):
        self.c, self.t, self.color, self.yaw = c, t, color, yaw
        self.solida, self.bala, self.vista, self.emis = solida, bala, vista, emis
        self.dinamica = False
        self.idx_fis = -1


@dataclass
class Nivel:
    nombre: str
    descripcion: str
    cajas: list
    limites: tuple
    militares: list
    narcos: list
    cielo: tuple
    niebla_dens: float
    sol_dir: tuple
    sol_color: tuple
    ambiente: tuple
    terreno: object = None
    color_terreno: object = None
    suelo_color: tuple = (0.3, 0.28, 0.24)
    noche: bool = False
    vista: float = 60.0
    luces: list = field(default_factory=list)
    fuegos: list = field(default_factory=list)
    celda_nav: float = 1.0
    hora: tuple = (23, 41, 7)
    gps: str = ""
    sonido: str = "viento"
    centro: tuple = (0.0, 0.0)
    orbita: tuple = (35.0, 18.0)
    grano: float = 0.07


def _norm(v):
    v = np.array(v, dtype="f8")
    return tuple(v / np.linalg.norm(v))


class Constructor:
    def __init__(self, semilla):
        self.cajas = []
        self.rng = random.Random(semilla)
        self.luces = []
        self.fuegos = []

    def caja(self, x, y, z, sx, sy, sz, color, yaw=0.0, solida=True, bala=True, vista=True, var=0.06, emis=0.0):
        k = 1 + self.rng.uniform(-var, var)
        col = tuple(min(1.0, ch / 255 * k) for ch in color)
        self.cajas.append(Caja((x, y + sy / 2, z), (sx, sy, sz), col, yaw, solida, bala, vista, emis))

    def deco(self, x, y, z, sx, sy, sz, color, yaw=0.0, var=0.06, emis=0.0):
        self.caja(x, y, z, sx, sy, sz, color, yaw, False, False, False, var, emis)

    def plano(self, x0, z0, x1, z1, y, color, alto=0.006, bala=False):
        self.caja((x0 + x1) / 2, y, (z0 + z1) / 2, x1 - x0, alto, z1 - z0, color,
                  solida=False, bala=bala, vista=False, var=0.03)

    def muro(self, x1, z1, x2, z2, alto, color, grosor=0.2, y=0.0, puertas=(), ventanas=(), alto_puerta=2.1,
             rejas=False):
        horizontal = abs(z2 - z1) < 1e-6
        largo = abs(x2 - x1) if horizontal else abs(z2 - z1)
        a0 = min(x1, x2) if horizontal else min(z1, z2)
        if horizontal:
            a0 -= grosor / 2
            largo += grosor
            ext = grosor / 2
        else:
            ext = 0.0
        huecos = sorted([(p + ext, p + ext + w, "p") for p, w in puertas] +
                        [(p + ext, p + ext + w, "v") for p, w in ventanas])

        def seg(s0, s1, yb, yt):
            if s1 - s0 < 0.01 or yt - yb < 0.01:
                return
            mid = a0 + (s0 + s1) / 2
            if horizontal:
                self.caja(mid, y + yb, z1, s1 - s0, yt - yb, grosor, color)
            else:
                self.caja(x1, y + yb, mid, grosor, yt - yb, s1 - s0, color)

        cur = 0.0
        for s0, s1, tipo in huecos:
            seg(cur, s0, 0, alto)
            if tipo == "p":
                seg(s0, s1, alto_puerta, alto)
            else:
                seg(s0, s1, 0, 1.0)
                seg(s0, s1, 2.0, alto)
                if rejas:
                    for k in range(int((s1 - s0) / 0.25)):
                        pos = a0 + s0 + 0.12 + k * 0.25
                        if horizontal:
                            self.deco(pos, y + 1.0, z1, 0.03, 1.0, 0.03, (30, 30, 30))
                        else:
                            self.deco(x1, y + 1.0, pos, 0.03, 1.0, 0.03, (30, 30, 30))
            cur = s1
        seg(cur, largo, 0, alto)

    def techo(self, x0, z0, x1, z1, y, color, grosor=0.22, alero=0.35):
        self.caja((x0 + x1) / 2, y, (z0 + z1) / 2, x1 - x0 + 2 * alero, grosor, z1 - z0 + 2 * alero, color)

    def grupo(self, x, y, z, yaw, partes):
        c, s = math.cos(yaw), math.sin(yaw)
        for ox, oy, oz, sx, sy, sz, color, tipo in partes:
            wx, wz = x + c * ox + s * oz, z - s * ox + c * oz
            if tipo == "s":
                self.caja(wx, y + oy, wz, sx, sy, sz, color, yaw)
            elif tipo == "e":
                self.deco(wx, y + oy, wz, sx, sy, sz, color, yaw, emis=1.0)
            else:
                self.deco(wx, y + oy, wz, sx, sy, sz, color, yaw)

    def luz(self, x, y, z, radio, color):
        self.luces.append(((x, y, z), radio, color))

    # ------------------------------------------------------------- vehiculos
    def _ruedas(self, ancho, largo, diam, ancho_r=0.3):
        neg = (22, 22, 22)
        return [(sx * ancho / 2, 0, sz * largo, ancho_r, diam, diam, neg, "d")
                for sx in (-1, 1) for sz in (-1, 1)]

    def pickup(self, x, z, yaw, color, y=0.0, quemado=False):
        vid, gris = (35, 42, 50), (120, 120, 120)
        luz = (255, 250, 220)
        if quemado:
            color, vid, gris, luz = (38, 34, 30), (15, 15, 15), (40, 40, 40), (20, 20, 20)
        p = [(0, 0.45, 0, 1.9, 0.6, 5.2, color, "s"),
             (0, 1.05, 0.45, 1.8, 0.8, 2.2, color, "s"),
             (0, 1.2, 0.45, 1.84, 0.45, 1.9, vid, "d"),
             (0, 1.2, 1.56, 1.6, 0.45, 0.03, vid, "d"),
             (0.9, 1.05, -1.45, 0.1, 0.35, 2.3, color, "d"),
             (-0.9, 1.05, -1.45, 0.1, 0.35, 2.3, color, "d"),
             (0, 1.05, -2.55, 1.9, 0.35, 0.1, color, "d"),
             (0, 0.4, 2.62, 1.95, 0.25, 0.1, gris, "d"),
             (0.65, 0.75, 2.61, 0.3, 0.12, 0.04, luz, "e" if not quemado else "d"),
             (-0.65, 0.75, 2.61, 0.3, 0.12, 0.04, luz, "e" if not quemado else "d")]
        self.grupo(x, y, z, yaw, p + self._ruedas(1.95, 1.6, 0.8))

    def suv(self, x, z, yaw, color=(20, 20, 22), y=0.0):
        vid = (12, 12, 15)
        p = [(0, 0.45, 0, 2.0, 0.8, 4.9, color, "s"),
             (0, 1.25, -0.3, 1.95, 0.65, 3.6, color, "s"),
             (0, 1.3, -0.3, 1.99, 0.5, 3.4, vid, "d"),
             (0, 1.3, 1.51, 1.7, 0.5, 0.03, vid, "d")]
        self.grupo(x, y, z, yaw, p + self._ruedas(2.0, 1.55, 0.85))

    def sedan(self, x, z, yaw, color, y=0.0, quemado=False):
        vid = (30, 36, 44)
        if quemado:
            color, vid = (36, 32, 28), (15, 15, 15)
        p = [(0, 0.3, 0, 1.8, 0.6, 4.4, color, "s"),
             (0, 0.9, -0.2, 1.7, 0.5, 2.3, color, "s"),
             (0, 0.95, -0.2, 1.74, 0.38, 2.1, vid, "d")]
        self.grupo(x, y, z, yaw, p + self._ruedas(1.8, 1.4, 0.62, 0.25))

    def humvee(self, x, z, yaw, y=0.0):
        ol, vid = (88, 94, 62), (30, 36, 40)
        p = [(0, 0.5, 0, 2.2, 0.9, 4.8, ol, "s"),
             (0, 1.4, -0.4, 2.1, 0.75, 2.6, ol, "s"),
             (0, 1.5, -0.4, 2.14, 0.45, 2.2, vid, "d"),
             (0, 1.5, 0.91, 1.8, 0.45, 0.03, vid, "d"),
             (0, 2.15, -0.6, 0.9, 0.35, 0.9, (70, 75, 50), "d"),
             (0, 2.3, 0.1, 0.08, 0.08, 1.0, (25, 25, 25), "d"),
             (0.75, 1.0, 2.41, 0.25, 0.15, 0.04, (255, 250, 220), "e"),
             (-0.75, 1.0, 2.41, 0.25, 0.15, 0.04, (255, 250, 220), "e")]
        self.grupo(x, y, z, yaw, p + self._ruedas(2.25, 1.5, 1.0, 0.4))

    def camion(self, x, z, yaw, y=0.0, quemado=False):
        ol, lona, vid = (82, 90, 58), (92, 98, 66), (30, 36, 40)
        if quemado:
            ol, lona, vid = (36, 32, 28), (28, 26, 24), (12, 12, 12)
        p = [(0, 0.6, 2.6, 2.4, 1.8, 1.9, ol, "s"),
             (0, 1.6, 3.56, 2.0, 0.6, 0.03, vid, "d"),
             (0, 1.0, -1.2, 2.5, 0.4, 5.0, ol, "s"),
             (0, 1.4, -1.2, 2.5, 1.8, 5.0, lona, "s")]
        self.grupo(x, y, z, yaw, p + self._ruedas(2.45, 2.2, 1.1, 0.4) + [(sx * 1.22, 0, -2.6, 0.4, 1.1, 1.1, (22, 22, 22), "d") for sx in (-1, 1)])

    # ------------------------------------------------------------- entorno
    def poste(self, x, z, y=0.0, altura=6.0, brazo=1.2, dir_brazo=0.0):
        self.caja(x, y, z, 0.16, altura, 0.16, (70, 70, 72))
        bx, bz = math.sin(dir_brazo) * brazo, math.cos(dir_brazo) * brazo
        self.deco(x + bx / 2, y + altura - 0.1, z + bz / 2, abs(bx) + 0.1, 0.1, abs(bz) + 0.1, (70, 70, 72))
        self.deco(x + bx, y + altura - 0.25, z + bz, 0.5, 0.15, 0.3, (255, 220, 160), emis=1.0)
        self.luz(x + bx, y + altura - 0.6, z + bz, 16.0, (1.25, 0.85, 0.5))

    def pino(self, x, z, y, h):
        self.caja(x, y - 0.3, z, 0.32, h * 0.5, 0.32, (90, 62, 40))
        verde = self.rng.choice([(40, 72, 42), (52, 82, 46), (34, 62, 38)])
        for i, w in enumerate((2.6, 2.0, 1.3, 0.7)):
            self.caja(x, y + h * (0.25 + i * 0.18), z, w * h / 7, h * 0.24, w * h / 7, verde,
                      yaw=self.rng.uniform(0, 1.5), solida=False, bala=False, vista=True)

    def roca(self, x, z, y, s):
        g = self.rng.randint(95, 125)
        self.caja(x, y - 0.4 * s, z, s * 1.3, s * 1.1, s, (g, g - 4, g - 10), yaw=self.rng.uniform(0, 3))

    def costales(self, x, z, y, largo, yaw):
        for i in range(2):
            self.caja(x, y + i * 0.38, z, largo, 0.38, 0.55, (150, 135, 95), yaw=yaw, var=0.1)

    def barril(self, x, z, y, color, explosivo=None):
        """Los barriles rojos son explosivos (caja dinamica, se dibuja aparte)."""
        if explosivo is None:
            explosivo = self.rng.random() < 0.45
        if explosivo:
            self.caja(x, y, z, 0.58, 0.9, 0.58, (165, 32, 26), var=0.05)
            self.cajas[-1].dinamica = True
        else:
            self.caja(x, y, z, 0.58, 0.9, 0.58, color, var=0.1)

    def cajas_paquetes(self, x, z, y, n=6):
        for i in range(n):
            self.deco(x + self.rng.uniform(-0.3, 0.3), y + (i // 3) * 0.12, z + self.rng.uniform(-0.4, 0.4),
                      0.28, 0.11, 0.2, (225, 225, 215), yaw=self.rng.uniform(0, 3))

    def edificio(self, x0, z0, x1, z1, alto, color, frente_z, noche=False):
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        self.caja(cx, 0, cz, x1 - x0, alto, z1 - z0, color)
        for zz in (z0 + 0.12, z1 - 0.12):
            self.caja(cx, alto, zz, x1 - x0, 1.0, 0.25, color)
        for xx in (x0 + 0.12, x1 - 0.12):
            self.caja(xx, alto, cz, 0.25, 1.0, z1 - z0, color)
        sentido = -1 if abs(frente_z - z0) < abs(frente_z - z1) else 1
        fz = frente_z + sentido * 0.03
        pisos = max(1, int(alto // 3))
        anuncio = self.rng.choice([(190, 40, 40), (40, 90, 170), (220, 180, 40), (40, 140, 80), (230, 230, 230)])
        for p in range(pisos):
            x = x0 + 1.4
            while x < x1 - 1.0:
                if p == 0:
                    if self.rng.random() < 0.7:
                        self.deco(x, 0.0, fz, 2.0, 2.5, 0.06, (95, 95, 100), var=0.15)
                else:
                    encendida = self.rng.random() < (0.25 if noche else 0.08)
                    self.deco(x, p * 3 + 0.9, fz, 1.2, 1.4, 0.06,
                              (240, 200, 130) if encendida else (38, 46, 56), emis=1.0 if encendida else 0.0)
                x += 2.6
        self.deco(cx, 2.7, fz + sentido * 0.03, (x1 - x0) * 0.85, 0.55, 0.08, anuncio)
        tx = self.rng.uniform(x0 + 1.5, x1 - 1.5)
        tz = self.rng.uniform(z0 + 1.5, z1 - 1.5)
        self.caja(tx, alto, tz, 1.1, 1.3, 1.1, (25, 25, 25))
        self.deco(self.rng.uniform(x0 + 1, x1 - 1), alto, self.rng.uniform(z0 + 1, z1 - 1), 0.05, 2.5, 0.05, (60, 60, 60))


# ====================================================================== nivel 1
def nivel_casa():
    k = Constructor(11)
    k.deco(0, -0.3, 5, 90, 0.3, 80, (62, 58, 50), var=0.0)
    k.plano(-45, -16, 45, -6, 0.0, (44, 44, 47))
    k.caja(0, 0, -5.25, 90, 0.12, 1.5, (140, 135, 125), solida=False, vista=False, var=0.0)
    k.caja(0, 0, -16.75, 90, 0.12, 1.5, (140, 135, 125), solida=False, vista=False, var=0.0)
    for x in range(-42, 44, 6):
        k.deco(x, 0.007, -11, 2.5, 0.004, 0.15, (200, 190, 120), var=0.0)

    barda = (170, 150, 120)
    k.muro(-13, -3, 13, -3, 2.4, barda, 0.25, puertas=[(15, 4.0)])
    k.muro(-13, -3, -13, 24, 2.4, barda, 0.25)
    k.muro(13, -3, 13, 24, 2.4, barda, 0.25)
    k.muro(-13, 24, 13, 24, 2.4, barda, 0.25)
    k.deco(7.4, 0, -1.7, 0.06, 2.2, 2.0, (60, 60, 64), yaw=0.6)  # porton abierto

    pared, interior = (205, 178, 140), (215, 205, 185)
    k.plano(-10, 2, 10, 18, 0.0, (175, 165, 145), bala=True)
    k.muro(-10, 2, 10, 2, 2.9, pared, 0.25, puertas=[(9.0, 1.4)], ventanas=[(2.2, 1.6), (14.0, 1.6)], rejas=True)
    k.muro(-10, 18, 10, 18, 2.9, pared, 0.25, puertas=[(9.3, 1.4)], ventanas=[(2.5, 1.2), (16.0, 1.2)], rejas=True)
    k.muro(-10, 2, -10, 18, 2.9, pared, 0.25, ventanas=[(2.5, 1.4), (11.5, 1.2)], rejas=True)
    k.muro(10, 2, 10, 18, 2.9, pared, 0.25, puertas=[(5.5, 1.2)], ventanas=[(1.5, 1.4), (11.5, 1.2)], rejas=True)
    k.muro(-10, 10, 10, 10, 2.9, interior, 0.15, puertas=[(2.4, 1.3), (9.35, 1.3), (15.2, 1.3)])
    k.muro(0, 2, 0, 10, 2.9, interior, 0.15, puertas=[(3.0, 2.2)])
    k.muro(-3, 10, -3, 18, 2.9, interior, 0.15)
    k.muro(3, 10, 3, 18, 2.9, interior, 0.15)
    k.muro(1, 14, 3, 14, 2.9, interior, 0.15)
    k.muro(1, 14, 1, 18, 2.9, interior, 0.15, puertas=[(1.2, 0.9)])
    k.techo(-10, 2, 10, 18, 2.9, (110, 100, 90))
    k.caja(6, 3.12, 15, 1.1, 1.3, 1.1, (25, 25, 25))

    madera = (110, 75, 45)
    # sala
    k.caja(-8.9, 0, 6, 0.9, 0.45, 2.4, (95, 45, 40))
    k.caja(-9.3, 0, 6, 0.25, 0.95, 2.4, (95, 45, 40))
    k.caja(-6.6, 0, 6, 0.8, 0.45, 1.4, madera)
    k.cajas_paquetes(-6.6, 6, 0.45)
    k.deco(-6.4, 0.45, 6.5, 0.18, 0.06, 0.1, (70, 120, 60))
    k.caja(-4.5, 0, 9.6, 1.8, 0.5, 0.45, madera)
    k.deco(-4.5, 0.5, 9.65, 1.3, 0.75, 0.06, (15, 15, 18))
    k.deco(-4.5, 0.55, 9.61, 1.2, 0.65, 0.02, (70, 90, 160), emis=1.0)
    # cocina / comedor
    k.caja(9.55, 0, 6.5, 0.7, 0.95, 5.0, (190, 185, 175))
    k.caja(9.4, 0, 9.4, 0.8, 1.9, 0.75, (225, 225, 225))
    k.caja(5, 0, 5.5, 1.8, 0.75, 1.1, madera)
    k.cajas_paquetes(5, 5.5, 0.75, 9)
    for cx, cz in ((3.8, 5.5), (6.2, 5.5), (5, 4.5), (5, 6.6)):
        k.caja(cx, 0, cz, 0.45, 0.5, 0.45, madera)
    # recamaras
    k.caja(-8.2, 0, 16.2, 1.6, 0.5, 2.0, (200, 200, 190))
    k.deco(-8.2, 0.5, 16.6, 1.62, 0.08, 1.2, (80, 40, 120))
    k.caja(-9.6, 0, 12, 0.6, 2.0, 1.5, madera)
    k.caja(8.2, 0, 16.2, 1.6, 0.5, 2.0, (200, 200, 190))
    k.deco(8.2, 0.5, 16.6, 1.62, 0.08, 1.2, (40, 90, 60))
    k.caja(4.2, 0, 17.2, 1.2, 0.5, 0.6, (70, 75, 50))
    k.caja(9.5, 0, 11.5, 0.6, 1.4, 1.2, madera)
    # bano
    k.caja(2.4, 0, 17.4, 0.45, 0.45, 0.55, (230, 230, 230))
    k.caja(2.6, 0, 14.6, 0.5, 0.85, 0.45, (230, 230, 230))
    # patios
    k.pickup(7.5, -0.6, math.pi / 2, (150, 30, 30))
    k.caja(-9, 0, -1, 1.0, 0.8, 1.0, (120, 95, 60))
    k.caja(-7.8, 0, -1.2, 1.0, 0.8, 1.0, (120, 95, 60))
    k.caja(-8.4, 0.8, -1.1, 1.0, 0.8, 1.0, (120, 95, 60))
    k.caja(-10, 0, 21.5, 1.4, 1.5, 1.4, (25, 25, 25))
    for x in (4, 5, 6):
        k.barril(x, 22.5, 0, (40, 60, 140), explosivo=(x == 5))
    k.deco(-4, 2.0, 21, 7, 0.02, 0.02, (200, 200, 200))
    for x in (-6.5, -5, -3.5, -2):
        k.deco(x, 1.3, 21, 0.6, 0.7, 0.03, k.rng.choice([(200, 60, 60), (60, 100, 180), (230, 230, 230)]))

    # casas vecinas
    colores = [(210, 140, 160), (230, 200, 110), (110, 190, 180), (190, 120, 80), (160, 170, 210), (200, 210, 160)]

    def vecina(x0, z0, x1, z1, alto, frente_z):
        col = k.rng.choice(colores)
        k.caja((x0 + x1) / 2, 0, (z0 + z1) / 2, x1 - x0, alto, z1 - z0, col)
        k.caja((x0 + x1) / 2, alto, (z0 + z1) / 2, x1 - x0 + 0.5, 0.2, z1 - z0 + 0.5, (100, 95, 90))
        sentido = -1 if abs(frente_z - z0) < abs(frente_z - z1) else 1
        fz = frente_z + sentido * 0.03
        k.deco((x0 + x1) / 2, 0, fz, 1.1, 2.1, 0.06, (80, 55, 40))
        for wx in (x0 + 2.2, x1 - 2.2):
            encendida = k.rng.random() < 0.35
            k.deco(wx, 1.0, fz, 1.4, 1.1, 0.06, (240, 200, 130) if encendida else (30, 35, 45),
                   emis=1.0 if encendida else 0.0)

    for x0, x1 in ((-40, -27), (-25, -12), (-10, 3), (5, 18), (20, 33), (35, 44)):
        vecina(x0, -30, x1, -18.5, k.rng.uniform(2.8, 3.5), -18.5)
    vecina(-40, -2, -15, 10, 3.2, -2)
    vecina(-40, 12, -15, 24, 3.0, 12)
    vecina(15, -2, 40, 10, 3.3, -2)
    vecina(15, 12, 40, 24, 3.0, 12)
    vecina(-30, 26, -3, 38, 3.1, 26)
    vecina(-1, 26, 30, 38, 3.4, 26)

    for x in (-22, 0, 22):
        k.poste(x, -17.2, dir_brazo=0.0)
    k.luz(-1, 2.6, 1.6, 6.0, (0.9, 0.7, 0.45))
    k.luz(5, 2.6, 6, 7.0, (0.8, 0.85, 0.95))
    k.luz(-4.5, 1.2, 9.0, 4.5, (0.35, 0.45, 1.0))
    k.luz(-8, 2.6, 15, 5.0, (0.7, 0.55, 0.35))

    k.humvee(-12, -11, math.pi / 2)
    k.humvee(12, -12, math.pi / 2)

    militares = [(-6, -11, 0.0), (-4, -12.5, 0.0), (-2, -11, 0.0), (0, -12.5, 0.0), (2, -11, 0.0), (4, -12.5, 0.0)]
    narcos = [(-6, -0.3, math.pi, "guardian"), (9.5, 1.0, math.pi, "guardian"),
              (-6.5, 4.0, math.pi, "guardian"), (-2.5, 8.5, 2.4, "rondador"),
              (6, 7.5, -math.pi / 2, "rondador"), (-7, 15, 0.3, "guardian"),
              (7, 15, math.pi, "guardian"), (5, 12.3, math.pi, "rondador"),
              (0, 21, math.pi, "rondador")]
    return Nivel(
        nombre="Asalto a casa de seguridad",
        descripcion="Noche. Una casa de seguridad en un barrio. Entra cuarto por cuarto.",
        cajas=k.cajas, limites=(-44, 44, -30, 40),
        militares=militares, narcos=[(x, z, yaw, rol, None) for x, z, yaw, rol in narcos],
        cielo=(0.022, 0.027, 0.042), niebla_dens=0.035,
        sol_dir=_norm((0.3, -1.0, 0.45)), sol_color=(0.26, 0.3, 0.44), ambiente=(0.14, 0.15, 0.21),
        suelo_color=(0.24, 0.23, 0.2), noche=True, vista=32.0, luces=k.luces, celda_nav=0.5,
        hora=(2, 14, 33), gps="N 24°48'12\"  W 107°23'41\"", sonido="grillos",
        centro=(0.0, 6.0), orbita=(30.0, 16.0), grano=0.12)


# ====================================================================== nivel 2
CAMPO = (15.0, 20.0)


def _altura_sierra(x, z):
    h = (7 * np.sin(x * 0.022 + 1.3) * np.cos(z * 0.027 + 0.4) + 3.2 * np.sin(x * 0.061 + z * 0.047)
         + 1.2 * np.sin(x * 0.15 + 2) * np.cos(z * 0.13 + 1))
    borde = np.maximum(np.abs(x), np.abs(z))
    h = h + np.clip((borde - 70) * 0.45, 0, None)
    return h


def nivel_sierra():
    k = Constructor(22)
    celda, n = 2.5, 80
    x0 = z0 = -100.0
    xs = x0 + np.arange(n + 1) * celda
    zs = z0 + np.arange(n + 1) * celda
    X, Z = np.meshgrid(xs, zs)
    H = _altura_sierra(X, Z)
    hc = float(_altura_sierra(np.array(CAMPO[0]), np.array(CAMPO[1])))
    d = np.hypot(X - CAMPO[0], Z - CAMPO[1])
    w = np.clip((d - 18) / 16, 0, 1)
    w = w * w * (3 - 2 * w)
    H = hc + (H - hc) * w
    ter = Terreno(x0, z0, celda, H)
    rng = np.random.default_rng(5)

    def color(cx, cz, h, ny):
        base = np.array((118, 120, 64)) / 255
        seca = np.array((150, 135, 80)) / 255
        tierra = np.array((120, 96, 66)) / 255
        roca = np.array((112, 106, 98)) / 255
        t = np.clip((h - hc) / 12, 0, 1)[:, None]
        col = base * (1 - t) + seca * t
        dc = np.hypot(cx - CAMPO[0], cz - CAMPO[1])[:, None]
        col = np.where(dc < 22, tierra, col)
        col = np.where((ny < 0.82)[:, None], roca, col)
        return col * rng.uniform(0.9, 1.08, (len(cx), 1))

    def alt(x, z):
        return ter.altura(x, z)

    cx, cz = CAMPO
    madera = (112, 80, 54)
    lamina = (145, 145, 140)

    def cabana(px, pz, ancho, fondo, puerta_lado):
        y = alt(px, pz)
        xa, xb, za, zb = px - ancho / 2, px + ancho / 2, pz - fondo / 2, pz + fondo / 2
        k.plano(xa, za, xb, zb, y, (95, 70, 50), bala=True)
        pu = [(ancho / 2 - 0.7, 1.4)]
        k.muro(xa, za, xb, za, 2.6, madera, 0.15, y=y, puertas=pu if puerta_lado == "s" else (),
               ventanas=[(0.8, 1.0)] if puerta_lado != "s" else ())
        k.muro(xa, zb, xb, zb, 2.6, madera, 0.15, y=y, puertas=pu if puerta_lado == "n" else (),
               ventanas=[(ancho - 1.8, 1.0)])
        k.muro(xa, za, xa, zb, 2.6, madera, 0.15, y=y, puertas=[(fondo / 2 - 0.7, 1.4)] if puerta_lado == "o" else (),
               ventanas=[(1.0, 1.0)])
        k.muro(xb, za, xb, zb, 2.6, madera, 0.15, y=y, puertas=[(fondo / 2 - 0.7, 1.4)] if puerta_lado == "e" else ())
        k.techo(xa, za, xb, zb, y + 2.6, lamina, 0.08, 0.5)
        k.caja(px + ancho / 2 - 1.0, y, pz + fondo / 2 - 1.0, 1.2, 0.75, 0.8, madera)
        k.cajas_paquetes(px + ancho / 2 - 1.0, pz + fondo / 2 - 1.0, y + 0.75, 6)

    cabana(4, 30, 6, 5, "s")
    cabana(26, 31, 6, 5, "s")
    cabana(29, 11, 5, 6, "o")
    for tx, tz in ((7, 12), (18, 7)):
        y = alt(tx, tz)
        for sx in (-1.6, 1.6):
            for sz in (-1.6, 1.6):
                k.caja(tx + sx, y, tz + sz, 0.12, 2.2, 0.12, (90, 70, 50))
        k.caja(tx, y + 2.2, tz, 3.8, 0.06, 3.8, (40, 80, 150), solida=False)
        k.caja(tx, y, tz, 1.8, 0.8, 0.9, (100, 75, 50))
    k.pickup(1, 16, 0.4, (235, 235, 235), y=alt(1, 16))
    k.pickup(33, 22, 2.0, (40, 40, 45), y=alt(33, 22))
    y = alt(15, 18)
    k.caja(15, y, 18, 2.2, 0.85, 1.0, madera)
    k.cajas_paquetes(15, 18, y + 0.85, 9)
    for bx, bz in ((12.5, 17), (12.5, 18.2), (17.5, 17.4), (17.4, 19.5), (13, 20.5)):
        k.barril(bx, bz, alt(bx, bz), k.rng.choice([(40, 60, 140), (30, 30, 32)]), explosivo=bx < 13)
    y = alt(16, 23)
    for i in range(6):
        a = i * math.pi / 3
        k.caja(16 + math.cos(a) * 0.7, y, 23 + math.sin(a) * 0.7, 0.35, 0.25, 0.35, (90, 90, 90))
    k.fuegos.append(((16.0, y + 0.2, 23.0), 0.8))
    k.luz(16, y + 1.2, 23, 9.0, (1.4, 0.7, 0.3))
    for bx, bz, largo, yaw in ((0, 4, 3.0, 0.3), (-2, 8, 3.0, 1.2), (22, 2, 3.0, -0.2), (33, 4, 2.5, 0.8)):
        k.costales(bx, bz, alt(bx, bz), largo, yaw)
    # torre de vigilancia
    tx, tz = 35.0, 34.0
    y = alt(tx, tz)
    for sx in (-1.1, 1.1):
        for sz in (-1.1, 1.1):
            k.caja(tx + sx, y, tz + sz, 0.2, 4.4, 0.2, (90, 66, 44))
    k.caja(tx, y + 4.3, tz, 2.7, 0.2, 2.7, (100, 74, 50))
    for sx, sz, ax, az in ((0, 1.3, 2.7, 0.08), (0, -1.3, 2.7, 0.08), (1.3, 0, 0.08, 2.7), (-1.3, 0, 0.08, 2.7)):
        k.caja(tx + sx, y + 4.5, tz + sz, ax, 0.9, az, (100, 74, 50), solida=False)
    k.deco(tx, y + 6.6, tz, 3.0, 0.08, 3.0, lamina)
    # plantio
    for fila in range(9):
        for col in range(18):
            px, pz = -14 + col * 0.9, 36 + fila * 1.2
            k.deco(px, alt(px, pz) - 0.05, pz, 0.35, 0.55 + k.rng.uniform(0, 0.25), 0.35, (60, 120, 50), var=0.15)

    for _ in range(280):
        px, pz = rng.uniform(-95, 95), rng.uniform(-95, 95)
        if math.hypot(px - cx, pz - cz) < 27 or math.hypot(px + 68, pz + 66) < 12:
            continue
        if -16 < px < 4 and 34 < pz < 48:
            continue
        k.pino(px, pz, alt(px, pz), rng.uniform(6, 11))
    for _ in range(70):
        px, pz = rng.uniform(-95, 95), rng.uniform(-95, 95)
        if math.hypot(px - cx, pz - cz) < 20 or math.hypot(px + 68, pz + 66) < 8:
            continue
        k.roca(px, pz, alt(px, pz), rng.uniform(0.8, 2.6))

    yaw_m = math.atan2(cx + 68, cz + 66)
    militares = [(-68 + dx, -66 + dz, yaw_m) for dx, dz in
                 ((0, 0), (2, -1), (-2, 1), (1.5, 2), (-1.5, -2), (3.5, 1), (-3.5, -1), (0, 3.5))]
    narcos = [(10, 10, math.pi, "guardian", None), (22, 14, 2.5, "guardian", None),
              (5, 22, -2.2, "guardian", None), (26, 26, 2.4, "guardian", None),
              (14, 30, math.pi, "guardian", None), (0, 5, -2.4, "rondador", None),
              (20, 0, math.pi, "rondador", None), (30, 20, 2.0, "rondador", None),
              (-5, 25, -1.8, "rondador", None), (12, 40, math.pi, "rondador", None),
              (tx, tz, -2.4, "guardian", y + 4.4), (-25, -20, -2.4, "guardian", None),
              (-32, -8, -2.0, "rondador", None)]
    return Nivel(
        nombre="Asalto en la sierra",
        descripcion="Atardecer. Un campamento con laboratorio en lo alto de la sierra.",
        cajas=k.cajas, limites=(-98, 98, -98, 98), terreno=ter, color_terreno=color,
        militares=militares, narcos=narcos,
        cielo=(0.68, 0.66, 0.66), niebla_dens=0.0075,
        sol_dir=_norm((-0.5, -0.42, -0.6)), sol_color=(1.15, 0.92, 0.7), ambiente=(0.36, 0.38, 0.45),
        suelo_color=(0.4, 0.36, 0.25), vista=90.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.0,
        hora=(18, 32, 5), gps="N 25°41'03\"  W 107°02'19\"", sonido="viento",
        centro=CAMPO, orbita=(42.0, 24.0), grano=0.05)


# ====================================================================== nivel 3
def nivel_ciudad():
    k = Constructor(33)
    k.deco(0, -0.3, 0, 170, 0.3, 140, (58, 58, 61), var=0.0)
    for zc in (-9.5, 9.5):
        k.caja(0, 0, zc, 150, 0.15, 3, (150, 145, 138), solida=False, vista=False, var=0.0)
    for x in range(-72, 74, 6):
        k.deco(x, 0.007, 0, 3.0, 0.004, 0.18, (220, 210, 140), var=0.0)
    colores = [(150, 150, 150), (190, 170, 140), (170, 120, 100), (120, 140, 150), (200, 190, 170),
               (140, 160, 120), (210, 160, 120), (110, 110, 120)]
    edificios = []
    for xa, xb in ((-75, -46), (-34, -6), (6, 34), (46, 75)):
        for lado in (1, -1):
            x = xa
            while x < xb - 4:
                ancho = min(k.rng.uniform(8, 14), xb - x)
                if xb - (x + ancho) < 5:
                    ancho = xb - x
                alto = k.rng.choice([6, 9, 9, 12, 15])
                fondo = k.rng.uniform(14, 22)
                if lado > 0:
                    z0, z1, frente = 11.5, 11.5 + fondo, 11.5
                else:
                    z0, z1, frente = -11.5 - fondo, -11.5, -11.5
                k.edificio(x, z0, x + ancho, z1, alto, k.rng.choice(colores), frente)
                edificios.append((x, x + ancho, z0, z1, alto, lado))
                x += ancho + (3 if k.rng.random() < 0.5 else 0)
    for xc in (-40, 0, 40):
        for sx in (-1, 1):
            k.caja(xc + sx * 7.5, 0, 35, 3, 0.15, 47, (150, 145, 138), solida=False, vista=False, var=0.0)
            k.caja(xc + sx * 7.5, 0, -35, 3, 0.15, 47, (150, 145, 138), solida=False, vista=False, var=0.0)
    for x in range(-63, 64, 18):
        k.poste(x, 9.2, dir_brazo=math.pi)
        k.poste(x + 9, -9.2, dir_brazo=0.0)

    # convoy emboscado
    k.camion(-12, 0.5, math.pi / 2)
    k.humvee(0, -1.5, math.pi / 2)
    k.camion(11, 1.0, math.pi / 2)
    # bloqueo frontal y trasero
    k.camion(27, 0, 0.1, quemado=True)
    k.fuegos.append(((27.0, 2.6, 1.5), 1.4))
    k.fuegos.append(((27.5, 1.5, -2.0), 1.0))
    k.luz(27, 3.5, 0, 14.0, (1.8, 0.9, 0.35))
    k.pickup(35, -4, 0.3, (200, 200, 200))
    k.pickup(37, 4.5, -0.2, (30, 30, 34))
    k.suv(41, 0, 1.6)
    k.sedan(-29, 1.5, 1.3, (120, 30, 30), quemado=True)
    k.fuegos.append(((-29.0, 1.2, 1.5), 1.0))
    k.luz(-29, 2.5, 1.5, 11.0, (1.6, 0.8, 0.3))
    k.suv(-37, -3, 1.4)
    k.pickup(-38, 4, 1.8, (90, 20, 20))
    for x, z, yaw, col in ((-20, 7.2, math.pi / 2, (60, 90, 140)), (18, -7.4, -math.pi / 2, (200, 180, 60)),
                           (-52, -7.2, math.pi / 2, (230, 230, 230)), (55, 7.3, math.pi / 2, (90, 90, 95)),
                           (5, 7.4, math.pi / 2, (140, 40, 40))):
        k.sedan(x, z, yaw, col)
    for x, z in ((-8, 10.5), (16, -10.5), (-24, -10.4)):
        k.caja(x, 0, z, 2.4, 1.0, 1.4, (120, 95, 60), solida=True)
        k.caja(x, 2.1, z, 2.8, 0.05, 2.0, k.rng.choice([(200, 60, 60), (60, 140, 200), (230, 180, 60)]),
               solida=False, bala=False, vista=True)
        for sx in (-1.3, 1.3):
            k.deco(x + sx, 0, z, 0.06, 2.1, 0.06, (80, 80, 80))
    for bx, bz in ((22, 6), (24, -6), (-24, -6), (-25, 6.5)):
        k.barril(bx, bz, 0, (40, 60, 140), explosivo=True)

    militares = [(-8, 3.2, math.pi / 2), (-6, -3.6, math.pi / 2), (-3, 3.2, math.pi / 2), (3, 3.2, math.pi / 2),
                 (5, -4.2, math.pi / 2), (8, 3.6, math.pi / 2), (16, -3.5, math.pi / 2), (-16, -3.2, math.pi / 2)]
    narcos = [(34, -6.5, -math.pi / 2, "guardian", None), (35, 2.5, -math.pi / 2, "guardian", None),
              (39, 7.5, -math.pi / 2, "guardian", None), (-36, 0.5, math.pi / 2, "guardian", None),
              (-35, -6, math.pi / 2, "guardian", None), (0, 24, math.pi, "rondador", None),
              (2, -24, 0.0, "rondador", None), (-40, 18, math.pi, "rondador", None),
              (40, -18, 0.0, "rondador", None), (41, 16, math.pi, "rondador", None)]
    candidatos = sorted((e for e in edificios if e[4] >= 9), key=lambda e: abs((e[0] + e[1]) / 2))
    usados = {1: 0, -1: 0}
    for xa, xb, z0, z1, alto, lado in candidatos:
        if usados[lado] >= 2:
            continue
        usados[lado] += 1
        cxb = (xa + xb) / 2
        if lado > 0:
            narcos.append((cxb, z0 + 1.0, math.pi, "guardian", float(alto)))
        else:
            narcos.append((cxb, z1 - 1.0, 0.0, "guardian", float(alto)))
    return Nivel(
        nombre="Emboscada en la ciudad",
        descripcion="Anochecer. Tu convoy cae en una emboscada en plena avenida.",
        cajas=k.cajas, limites=(-74, 74, -58, 58),
        militares=militares, narcos=narcos,
        cielo=(0.5, 0.38, 0.36), niebla_dens=0.012,
        sol_dir=_norm((0.7, -0.3, 0.3)), sol_color=(1.05, 0.66, 0.42), ambiente=(0.3, 0.28, 0.34),
        suelo_color=(0.23, 0.23, 0.24), vista=65.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.0,
        hora=(19, 6, 48), gps="N 20°40'37\"  W 103°20'52\"", sonido="viento",
        centro=(0.0, 0.0), orbita=(38.0, 20.0), grano=0.08)


NIVELES = [nivel_casa, nivel_sierra, nivel_ciudad]
