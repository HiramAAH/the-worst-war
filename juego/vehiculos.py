"""Vehiculos conducibles: humvee artillado, tecnica (pickup con ametralladora) y camioneta blindada."""
import math
import random

import numpy as np

from . import mallas, mallas_vehiculos
from .armas import ARMAS, Arma
from .mat import Rx, Ry, Rz, S, T
from .modelos import empaquetar, pieza

NEG = (0.09, 0.09, 0.09)


def _c(rgb):
    return tuple(v / 255 for v in rgb)


def _partes(lista):
    """(ox, oy_base, oz, sx, sy, sz, color255, emis) -> piezas con el origen en el suelo."""
    return [pieza((ox, oy + sy / 2, oz), (sx, sy, sz), _c(col), emis=e) for ox, oy, oz, sx, sy, sz, col, e in lista]


def _ruedas(ancho, largo, diam, ancho_r=0.3):
    return [(sx * ancho / 2, 0, sz * largo, ancho_r, diam, diam, (22, 22, 22), 0.0)
            for sx in (-1, 1) for sz in (-1, 1)]


OL, VID = (88, 94, 62), (30, 36, 40)
_VIDRIOS = {(30, 36, 40), (35, 42, 50), (40, 48, 56), (30, 36, 44), (12, 12, 15), (30, 40, 52)}


def _materiales(C, colores, cuerpo, quemado):
    """Presets PBR de las piezas de caja (modo Clasico): vidrio, llantas, pintura o quemado."""
    for i, c in enumerate(colores):
        if quemado:
            pr = "quemado"
        elif c in _VIDRIOS:
            pr = "vidrio"
        elif c == (22, 22, 22):
            pr = "tela"
        elif c == cuerpo:
            pr = "pintura"
        else:
            continue
        mallas.con_preset(C[i:i + 1], pr)
    return C
LUZ = (255, 250, 220)

TIPOS = {
    "humvee": dict(
        nombre="Humvee artillado", vida=900, vmax=20.0, acel=8.0, giro=1.25, largo=4.8, ancho=2.2, alto=2.15,
        blindaje=0.12, color=OL,
        cuerpo=[(0, 0.5, 0, 2.2, 0.9, 4.8, OL, 0), (0, 1.4, -0.4, 2.1, 0.75, 2.6, OL, 0),
                (0, 1.5, -0.4, 2.14, 0.45, 2.2, VID, 0), (0, 1.5, 0.91, 1.8, 0.45, 0.03, VID, 0),
                (0, 2.15, -0.6, 0.95, 0.12, 0.95, (70, 75, 50), 0),
                (0.75, 1.0, 2.41, 0.25, 0.15, 0.04, LUZ, 1), (-0.75, 1.0, 2.41, 0.25, 0.15, 0.04, LUZ, 1),
                (0, 0.3, 2.45, 2.0, 0.3, 0.12, (40, 40, 40), 0)] + _ruedas(2.25, 1.5, 1.0, 0.4),
        # pivote de la torreta = pies del artillero
        torreta=(0, 1.02, -0.6), boca=(0, 1.33, 1.32),
        arma_t=[(0, 1.25, 0.5, 0.12, 0.15, 0.55, (35, 35, 35), 0), (0, 1.3, 1.0, 0.06, 0.06, 0.6, (30, 30, 30), 0),
                (0, 0.95, 0.85, 1.0, 0.42, 0.06, (70, 75, 50), 0), (0, 1.0, 0.45, 0.06, 0.25, 0.06, (40, 40, 40), 0)],
        asientos=[(0.5, 0.45, 0.25, "c"), (0, 1.02, -0.6, "a"), (-0.5, 0.45, 0.25, "p"),
                  (0.5, 0.45, -1.3, "p"), (-0.5, 0.45, -1.3, "p")]),
    "tecnica": dict(
        nombre="Técnica artillada", vida=600, vmax=22.0, acel=8.5, giro=1.35, largo=5.2, ancho=1.95, alto=1.7,
        blindaje=0.25, color=(150, 30, 30),
        cuerpo=[(0, 0.45, 0, 1.9, 0.6, 5.2, None, 0), (0, 1.05, 0.45, 1.8, 0.8, 2.2, None, 0),
                (0, 1.2, 0.45, 1.84, 0.45, 1.9, (35, 42, 50), 0), (0, 1.2, 1.56, 1.6, 0.45, 0.03, (35, 42, 50), 0),
                (0.9, 1.05, -1.45, 0.1, 0.35, 2.3, None, 0), (-0.9, 1.05, -1.45, 0.1, 0.35, 2.3, None, 0),
                (0, 1.05, -2.55, 1.9, 0.35, 0.1, None, 0), (0, 0.4, 2.62, 1.95, 0.25, 0.1, (120, 120, 120), 0),
                (0.65, 0.75, 2.61, 0.3, 0.12, 0.04, LUZ, 1), (-0.65, 0.75, 2.61, 0.3, 0.12, 0.04, LUZ, 1),
                (0, 1.05, -0.55, 0.12, 0.6, 0.12, (40, 40, 40), 0)] + _ruedas(1.95, 1.6, 0.8),
        torreta=(0, 1.05, -1.5), boca=(0, 1.28, 1.37),
        arma_t=[(0, 1.2, 0.55, 0.12, 0.15, 0.55, (35, 35, 35), 0), (0, 1.25, 1.05, 0.06, 0.06, 0.6, (30, 30, 30), 0),
                (0, 0.55, 0.45, 0.08, 0.65, 0.08, (45, 45, 45), 0)],
        asientos=[(0.45, 0.4, 0.5, "c"), (0, 1.05, -1.5, "a"), (-0.45, 0.4, 0.5, "p"),
                  (0.6, 1.05, -2.2, "p"), (-0.6, 1.05, -2.2, "p")]),
    "autobus": dict(
        nombre="Autobús", vida=1e9, vmax=11.0, acel=3.0, giro=0.9, largo=10.5, ancho=2.6, alto=3.0,
        blindaje=0.0, color=(200, 160, 40),
        cuerpo=[(0, 0.45, 0, 2.6, 2.5, 10.5, None, 0), (0, 1.55, 0, 2.64, 0.9, 9.6, (40, 48, 56), 0),
                (0, 1.55, 5.21, 2.3, 0.9, 0.06, (40, 48, 56), 0), (0, 2.95, 0, 2.5, 0.12, 10.3, (170, 170, 165), 0),
                (0, 0.25, 0, 2.66, 0.4, 10.4, (60, 60, 60), 0),
                (0.9, 0.7, 5.26, 0.35, 0.18, 0.04, LUZ, 1), (-0.9, 0.7, 5.26, 0.35, 0.18, 0.04, LUZ, 1),
                (0, 2.6, 5.24, 1.6, 0.25, 0.04, (255, 140, 40), 1)]
               + [(sx * 1.3, 0, sz, 0.4, 1.0, 1.0, (22, 22, 22), 0.0) for sx in (-1, 1) for sz in (3.6, -3.2)],
        torreta=None, arma_t=[],
        asientos=[(0.7, 0.55, 4.3, "c")] + [(sx * 0.6, 0.55, z, "p") for z in (2.5, 1.0, -0.5, -2.0, -3.5)
                                              for sx in (-1, 1)]),
    "suv": dict(
        nombre="Camioneta blindada", vida=1000, vmax=25.0, acel=9.5, giro=1.3, largo=4.9, ancho=2.0, alto=1.9,
        blindaje=0.06, color=(20, 20, 22),
        cuerpo=[(0, 0.45, 0, 2.0, 0.8, 4.9, None, 0), (0, 1.25, -0.3, 1.95, 0.65, 3.6, None, 0),
                (0, 1.3, -0.3, 1.99, 0.5, 3.4, (12, 12, 15), 0), (0, 1.3, 1.51, 1.7, 0.5, 0.03, (12, 12, 15), 0),
                (0.7, 0.85, 2.46, 0.3, 0.12, 0.04, LUZ, 1), (-0.7, 0.85, 2.46, 0.3, 0.12, 0.04, LUZ, 1)]
               + _ruedas(2.0, 1.55, 0.85),
        torreta=None, arma_t=[],
        asientos=[(0.45, 0.45, 0.4, "c"), (-0.45, 0.45, 0.4, "p"), (0.45, 0.45, -0.8, "p"),
                  (-0.45, 0.45, -0.8, "p")]),
}
QUEMADO = (36, 32, 28)


def lods(clave):
    """Funciones que dan las piezas de cajas (pintura, fijo, torreta) para el nivel de detalle lejano."""
    t = TIPOS[clave]
    cuerpo = [p for p in t["cuerpo"] if p[6] is None]
    resto = [p for p in t["cuerpo"] if p[6] is not None and not p[7]]
    return (lambda: _partes([(*p[:6], (255, 255, 255), 0) for p in cuerpo]),
            lambda: _partes([(*p[:6], p[6], 0) for p in resto]),
            lambda: _partes([(*p[:6], p[6], 0) for p in t["arma_t"]]))
COLORES_TECNICA = [(150, 30, 30), (235, 235, 235), (40, 40, 45), (60, 90, 140), (200, 180, 60)]


def _caja_rayo(o, d, mn, mx):
    inv = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d)
    t1 = (mn - o) * inv
    t2 = (mx - o) * inv
    tmin = float(np.max(np.minimum(t1, t2)))
    tmax = float(np.min(np.maximum(t1, t2)))
    if tmax >= max(tmin, 0.0):
        return max(tmin, 0.0)
    return None


class Vehiculo:
    def __init__(self, tipo, x, z, yaw, origen_equipo, fis, color=None):
        self.clave = tipo
        self.t = t = TIPOS[tipo]
        self.nombre = t["nombre"]
        self.x, self.z, self.yaw = float(x), float(z), float(yaw)
        self.spawn = (self.x, self.z, self.yaw)
        self.origen = origen_equipo
        self.y = fis.altura(x, z)
        self.pitch = self.roll = 0.0
        self.vel = 0.0
        self.acel = self.giro = 0.0
        self.freno = False
        self.vida = self.vida_max = float(t["vida"])
        self.destruido = False
        self.t_destruido = 0.0
        self.t_fuego = 0.0
        self.ult_atacante = None
        self.asientos = [None] * len(t["asientos"])
        self.idx_conductor = 0
        self.idx_artillero = next((i for i, a in enumerate(t["asientos"]) if a[3] == "a"), -1)
        self.mg = Arma(ARMAS["mg"]) if self.idx_artillero >= 0 else None
        self.yaw_torreta = 0.0      # relativo al vehiculo
        self.pitch_torreta = 0.0
        self.t_atasco = 0.0
        self.t_reversa = 0.0
        self.t_choque = 0.0
        self.humo = 0.0
        col = color or (random.choice(COLORES_TECNICA) if tipo == "tecnica" else t["color"])
        self.color = col
        self._construir(col)

    # --------------------------------------------------------------- modelo
    def _construir(self, col, quemado=False):
        t = self.t
        if mallas.ACTIVO and mallas_vehiculos.tiene(self.clave):
            self._construir_hd(col, quemado)
            return
        lista = []
        for p in t["cuerpo"]:
            c = p[6] if p[6] is not None else col
            if quemado:
                c = QUEMADO if c != (22, 22, 22) else (15, 15, 15)
            lista.append((*p[:6], c, 0 if quemado else p[7]))
        self.m_cuerpo = empaquetar(_partes(lista))
        _materiales(self.m_cuerpo[1], [p[6] for p in lista], col, quemado)
        arma = [(*p[:6], QUEMADO if quemado else p[6], 0) for p in t["arma_t"]]
        self.m_arma = empaquetar(_partes(arma)) if arma else None
        if self.m_arma is not None:
            _materiales(self.m_arma[1], [p[6] for p in arma], None, quemado)

    def _construir_hd(self, col, quemado):
        """Carroceria y torreta detalladas (mallas_vehiculos); los faros siguen siendo cajas emisivas."""
        t = self.t
        luces = [p for p in t["cuerpo"] if p[7]]
        base = _c(QUEMADO if quemado else col)
        piezas_c, piezas_t = mallas_vehiculos.piezas(self.clave, base, quemado, *lods(self.clave))
        luz = [(*p[:6], QUEMADO if quemado else p[6], 0 if quemado else p[7]) for p in luces]
        self.m_cuerpo = empaquetar(piezas_c + _partes(luz))
        if quemado:
            mallas.con_preset(self.m_cuerpo[1], "quemado")
        self.m_arma = empaquetar(piezas_t) if piezas_t else None

    @property
    def equipo(self):
        for s in self.asientos:
            if s is not None:
                return s.equipo
        return None

    @property
    def conductor(self):
        return self.asientos[self.idx_conductor]

    @property
    def artillero(self):
        return self.asientos[self.idx_artillero] if self.idx_artillero >= 0 else None

    def ocupantes(self):
        return [s for s in self.asientos if s is not None]

    def libre(self, tipos="cap"):
        for tipo in tipos:
            for i, a in enumerate(self.t["asientos"]):
                if a[3] == tipo and self.asientos[i] is None:
                    return i
        return None

    def base(self):
        return T(self.x, self.y, self.z) @ Ry(self.yaw) @ Rx(-self.pitch) @ Rz(self.roll)

    def local_a_mundo(self, p):
        return (self.base().astype("f8") @ np.array((*p, 1.0)))[:3]

    def punto_asiento(self, k):
        return self.local_a_mundo(self.t["asientos"][k][:3])

    def adelante(self):
        return math.sin(self.yaw), math.cos(self.yaw)

    def matrices(self):
        B = self.base()
        Ms = [B @ self.m_cuerpo[0]]
        Cs = [self.m_cuerpo[1]]
        if self.m_arma is not None:
            Ms.append(self._m_torreta() @ self.m_arma[0])
            Cs.append(self.m_arma[1])
        return np.concatenate(Ms).astype("f4"), np.concatenate(Cs).astype("f4")

    def _m_torreta(self):
        tx, ty, tz = self.t["torreta"]
        return (self.base() @ T(tx, ty, tz) @ Ry(self.yaw_torreta) @ T(0, 1.25, 0.3) @ Rx(-self.pitch_torreta)
                @ T(0, -1.25, -0.3))

    def boca_mg(self):
        return (self._m_torreta().astype("f8") @ np.array((*self.t["boca"], 1.0)))[:3]

    # --------------------------------------------------------------- impactos
    def caja_local(self):
        t = self.t
        return (np.array((-t["ancho"] / 2, 0.3, -t["largo"] / 2)), np.array((t["ancho"] / 2, t["alto"], t["largo"] / 2)))

    def a_local(self, p):
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        dx, dy, dz = p[0] - self.x, p[1] - self.y, p[2] - self.z
        return np.array((c * dx - s * dz, dy, s * dx + c * dz))

    def rayo(self, o, d, maxd):
        dx, dz = o[0] - self.x, o[2] - self.z
        r = self.t["largo"] * 0.6
        # descarte rapido: distancia perpendicular del centro al rayo
        tc = dx * -d[0] + dz * -d[2]
        if tc < -r or tc > maxd + r:
            return None
        px, pz = dx + d[0] * tc, dz + d[2] * tc
        if px * px + pz * pz > r * r + 1.0:
            return None
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        ol = self.a_local(o)
        dl = np.array((c * d[0] - s * d[2], d[1], s * d[0] + c * d[2]))
        mn, mx = self.caja_local()
        t = _caja_rayo(ol, dl, mn, mx)
        if t is not None and t < maxd:
            return t
        return None

    def contiene(self, p, margen=0.0):
        q = self.a_local(p)
        mn, mx = self.caja_local()
        return bool((q >= mn - margen).all() and (q <= mx + margen).all())

    # --------------------------------------------------------------- fisica
    def _circulos(self):
        t = self.t
        fx, fz = self.adelante()
        r = t["ancho"] / 2
        off = t["largo"] / 2 - r
        return [(self.x + fx * off * k, self.z + fz * off * k) for k in (1, 0, -1)], r

    def actualizar(self, dt, fis, limites):
        """Devuelve la velocidad del choque si golpea algo fuerte (para dano y sonido)."""
        t = self.t
        self.t_choque = max(0.0, self.t_choque - dt)
        if self.mg is not None:
            self.mg.actualizar(dt)
        if self.destruido:
            self.t_destruido += dt
            self.vel *= math.exp(-dt * 3)
            self.acel = self.giro = 0.0
        if self.conductor is None and not self.destruido and not getattr(self, "autonomo", False):
            self.acel, self.giro, self.freno = 0.0, 0.0, True
        # motor
        if self.freno:
            self.vel *= math.exp(-dt * 3.5)
        objetivo = self.acel * (t["vmax"] if self.acel > 0 else t["vmax"] * 0.4)
        if self.acel != 0:
            k = t["acel"] if (objetivo - self.vel) * self.vel >= 0 else t["acel"] * 2.2
            dv = objetivo - self.vel
            self.vel += max(-k * dt, min(k * dt, dv))
        else:
            self.vel *= math.exp(-dt * 0.6)
        # direccion: gira menos a alta velocidad
        rapidez = abs(self.vel)
        factor = min(1.0, rapidez / 3.0) * (1.0 - 0.45 * min(1.0, rapidez / t["vmax"]))
        self.yaw += self.giro * t["giro"] * factor * dt * (1 if self.vel >= 0 else -1)
        choque = 0.0
        if rapidez > 0.01:
            fx, fz = self.adelante()
            dx, dz = fx * self.vel * dt, fz * self.vel * dt
            circ, r = self._circulos()
            orden = circ if self.vel > 0 else circ[::-1]
            for cx, cz in orden:
                nx, nz = fis.mover(cx, cz, self.y + 0.1, r, dx, dz)
                dx, dz = nx - cx, nz - cz
            esperado = abs(self.vel) * dt
            real = math.hypot(dx, dz)
            if real < esperado * 0.5 and rapidez > 2.0:
                choque = rapidez
                self.vel *= -0.25
            elif esperado > 1e-6 and real < esperado * 0.95:
                # rozando una pared: pierde velocidad
                self.vel *= max(0.3, real / esperado)
            self.x += dx
            self.z += dz
        xmin, xmax, zmin, zmax = limites
        self.x = min(max(self.x, xmin + 2), xmax - 2)
        self.z = min(max(self.z, zmin + 2), zmax - 2)
        # suspension: altura e inclinacion segun el terreno bajo las ruedas
        fx, fz = self.adelante()
        rx, rz = -fz, fx   # +x local (izquierda del vehiculo, la derecha es -X)
        L, A = t["largo"] * 0.35, t["ancho"] * 0.45
        hf = fis.altura(self.x + fx * L, self.z + fz * L)
        hb = fis.altura(self.x - fx * L, self.z - fz * L)
        hl = fis.altura(self.x - rx * A, self.z - rz * A)
        hr = fis.altura(self.x + rx * A, self.z + rz * A)
        y = (hf + hb + hl + hr) / 4
        a = min(1.0, dt * 10)
        self.y += (y - self.y) * a
        self.pitch += (math.atan2(hf - hb, 2 * L) - self.pitch) * a
        self.roll += (math.atan2(hr - hl, 2 * A) * -1 - self.roll) * a
        # en pendientes fuertes pierde velocidad
        if abs(self.vel) > 0.5:
            self.vel -= math.sin(self.pitch) * 9.8 * dt * 0.5
        return choque
