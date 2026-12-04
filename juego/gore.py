"""Trozos sueltos: miembros desprendidos, cabezas, armas soltadas. Fisica simple con giro."""
import math
import random

import numpy as np

from .efectos import SANGRE
from .mat import T

SANGRE_COL = (0.42, 0.02, 0.02)
SANGRE_OSC = (0.26, 0.01, 0.01)


def _rot(eje, ang):
    x, y, z = eje
    c, s = math.cos(ang), math.sin(ang)
    C = 1 - c
    return np.array(((c + x * x * C, x * y * C - z * s, x * z * C + y * s),
                     (y * x * C + z * s, c + y * y * C, y * z * C - x * s),
                     (z * x * C - y * s, z * y * C + x * s, c + z * z * C)))


class Trozo:
    __slots__ = ("M", "C", "centro", "p", "v", "R", "eje", "giro", "t", "quieto", "sangra", "radio",
                 "toco", "t_rastro")

    def __init__(self, grupo, mundo, centro, vel, giro, sangra, radio):
        self.M, self.C = grupo
        self.centro = np.asarray(centro, "f8")
        mundo = np.asarray(mundo, "f8")
        self.p = (mundo @ np.array((*self.centro, 1.0)))[:3]
        self.R = mundo[:3, :3].copy()
        self.v = np.asarray(vel, "f8")
        e = np.random.normal(0, 1, 3)
        self.eje = e / (np.linalg.norm(e) or 1.0)
        self.giro = giro
        self.t = 0.0
        self.quieto = False
        self.sangra = sangra
        self.radio = radio
        self.toco = False
        self.t_rastro = 0.0


class Trozos:
    def __init__(self, cap=160):
        self.cap = cap
        self.lista = []

    def agregar(self, grupo, mundo, centro, vel, giro=8.0, sangra=2.5, radio=0.1):
        if grupo is None:
            return None
        tr = Trozo(grupo, mundo, centro, vel, giro, sangra, radio)
        self.lista.append(tr)
        if len(self.lista) > self.cap:
            for i, x in enumerate(self.lista):
                if x.quieto:
                    del self.lista[i]
                    break
            else:
                del self.lista[0]
        return tr

    def empujar(self, p, radio, fuerza):
        for tr in self.lista:
            d = tr.p - p
            dist = float(np.linalg.norm(d))
            if dist < radio:
                k = (1 - dist / radio) * fuerza
                tr.v += d / (dist or 1.0) * k * 9 + np.array((0, k * 6, 0))
                tr.giro = max(tr.giro, 6 + 10 * k)
                tr.quieto = False

    def actualizar(self, dt, fis, part, calc):
        for tr in self.lista:
            tr.t += dt
            if tr.sangra > 0:
                tr.sangra -= dt
            if tr.quieto:
                continue
            tr.v[1] -= 9.8 * dt
            previo = tr.p
            nuevo = tr.p + tr.v * dt
            i = fis.punto_en_caja(nuevo)
            if i >= 0:
                mn, mx = fis.mins[i], fis.maxs[i]
                golpe = False
                for eje in range(3):
                    if previo[eje] <= mn[eje] or previo[eje] >= mx[eje]:
                        tr.v[eje] *= -0.3
                        nuevo[eje] = previo[eje]
                        golpe = True
                if not golpe:
                    nuevo = previo.copy()
                    tr.v *= -0.2
                tr.v[0] *= 0.6
                tr.v[2] *= 0.6
                tr.giro *= 0.6
                if not tr.toco and tr.sangra > 0:
                    tr.toco = True
            suelo = fis.altura(nuevo[0], nuevo[2]) + tr.radio
            if nuevo[1] < suelo:
                nuevo[1] = suelo
                if not tr.toco and tr.sangra > 0:
                    s = random.uniform(0.25, 0.5)
                    calc.agregar((nuevo[0], suelo - tr.radio + 0.013, nuevo[2]), (s, 0.006, s), SANGRE_OSC)
                tr.toco = True
                tr.v[1] = -tr.v[1] * 0.25
                tr.v[0] *= 0.55
                tr.v[2] *= 0.55
                tr.giro *= 0.5
                if abs(tr.v[1]) < 0.9 and math.hypot(tr.v[0], tr.v[2]) < 0.45:
                    tr.quieto = True
                    tr.v[:] = 0
                    tr.giro = 0.0
            tr.p = nuevo
            if tr.giro > 0.01:
                tr.R = _rot(tr.eje, tr.giro * dt) @ tr.R
            if tr.sangra > 0:
                tr.t_rastro -= dt
                if tr.t_rastro <= 0:
                    tr.t_rastro = 0.06
                    part.emitir(tr.p, 2, vel=tr.v * 0.3, disp=0.4, tam=(0.025, 0.05), color=SANGRE_COL,
                                vida=(0.4, 1.0), grav=9.8, modo=SANGRE, suelo=fis.altura(tr.p[0], tr.p[2]) + 0.012)

    def matrices(self):
        if not self.lista:
            return None, None
        Ms, Cs = [], []
        for tr in self.lista:
            m = np.eye(4)
            m[:3, :3] = tr.R
            m[:3, 3] = tr.p
            Ms.append((m @ T(*(-tr.centro))).astype("f4") @ tr.M)
            Cs.append(tr.C)
        return np.concatenate(Ms), np.concatenate(Cs)
