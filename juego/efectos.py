"""Particulas (sangre, humo, fuego), calcomanias (manchas, agujeros), trazadoras, granadas y gas."""
import math

import numpy as np

from .mat import S, T, alinear, Rx, Ry

RNG = np.random.default_rng()

OPACA, TRANSPARENTE, SANGRE = 0, 1, 2
HD = True   # Particulas: sprites suaves iluminados + brillo aditivo / cubos de siempre (lo cambia el menu)


class Particulas:
    CAMPOS = ("pos", "vel", "esc", "col", "emis", "vida", "vida_max", "grav", "crece", "arrastre",
              "modo", "suelo", "semilla")

    def __init__(self, cap=11000):
        self.cap = cap
        self.n = 0
        self.pos = np.zeros((cap, 3), "f4")
        self.vel = np.zeros((cap, 3), "f4")
        self.esc = np.zeros((cap, 3), "f4")
        self.col = np.zeros((cap, 4), "f4")
        self.emis = np.zeros(cap, "f4")
        self.vida = np.zeros(cap, "f4")
        self.vida_max = np.ones(cap, "f4")
        self.grav = np.zeros(cap, "f4")
        self.crece = np.zeros(cap, "f4")
        self.arrastre = np.zeros(cap, "f4")
        self.modo = np.zeros(cap, "i4")
        self.suelo = np.zeros(cap, "f4")
        self.semilla = np.zeros(cap, "f4")      # forma y giro propios de cada sprite

    def emitir(self, pos, n, vel=(0, 0, 0), disp=1.0, tam=(0.05, 0.1), color=(1, 1, 1), alfa=1.0,
               vida=(0.5, 1.0), grav=0.0, emis=0.0, crece=0.0, arrastre=0.0, modo=OPACA,
               suelo=-1e9, var=0.12, radio=0.0):
        n = int(min(n, self.cap - self.n))
        if n <= 0:
            return
        a, b = self.n, self.n + n
        p = np.asarray(pos, "f4")
        self.pos[a:b] = p + (RNG.normal(0, radio, (n, 3)) if radio else 0)
        self.vel[a:b] = np.asarray(vel, "f4") + RNG.normal(0, disp, (n, 3))
        self.esc[a:b] = RNG.uniform(tam[0], tam[1], n)[:, None]
        col = np.asarray(color, "f4")[None, :] * (1 + RNG.uniform(-var, var, (n, 1)))
        self.col[a:b, :3] = np.clip(col, 0, 1)
        self.col[a:b, 3] = alfa
        self.emis[a:b] = emis
        v = RNG.uniform(vida[0], vida[1], n)
        self.vida[a:b] = v
        self.vida_max[a:b] = v
        self.grav[a:b] = grav
        self.crece[a:b] = crece
        self.arrastre[a:b] = arrastre
        self.modo[a:b] = modo
        self.suelo[a:b] = suelo
        self.semilla[a:b] = RNG.random(n)
        self.n = b

    def actualizar(self, dt):
        """Avanza la simulacion. Devuelve posiciones donde aterrizaron gotas de sangre."""
        n = self.n
        if n == 0:
            return None
        v, p = self.vel[:n], self.pos[:n]
        v[:, 1] -= self.grav[:n] * dt
        v *= np.clip(1 - self.arrastre[:n] * dt, 0, 1)[:, None]
        p += v * dt
        self.esc[:n] *= np.maximum(1 + self.crece[:n] * dt, 0.0)[:, None]
        self.vida[:n] -= dt
        caidas = None
        bajo = p[:, 1] < self.suelo[:n]
        if bajo.any():
            p[bajo, 1] = self.suelo[:n][bajo]
            v[bajo] = 0
            self.grav[:n][bajo] = 0
            sangre = bajo & (self.modo[:n] == SANGRE)
            if sangre.any():
                caidas = p[sangre].copy()
                self.vida[:n][sangre] = 0
        vivos = self.vida[:n] > 0
        if not vivos.all():
            k = int(vivos.sum())
            for campo in self.CAMPOS:
                arr = getattr(self, campo)
                arr[:k] = arr[:n][vivos]
            self.n = k
        return caidas

    def _sprites(self, m, alfa_vida):
        """Formato de sprite (16 por particula): pos, esc, color, emis, vel, semilla, vida restante (1 -> 0)."""
        n = self.n
        k = int(m.sum())
        if k == 0:
            return None
        r = np.clip(self.vida[:n][m] / self.vida_max[:n][m], 0, 1)
        out = np.empty((k, 16), "f4")
        out[:, 0:3] = self.pos[:n][m]
        out[:, 3:6] = self.esc[:n][m]
        out[:, 6:10] = self.col[:n][m]
        if alfa_vida:
            out[:, 9] *= np.minimum(r * 1.5, 1) * np.minimum((1 - r) * 10, 1)
        out[:, 10] = self.emis[:n][m]
        out[:, 11:14] = self.vel[:n][m]
        out[:, 14] = self.semilla[:n][m]
        out[:, 15] = r
        return out

    def datos_brillo(self):
        """Fuego, fogonazos y chispas como luz aditiva (solo con particulas HD)."""
        n = self.n
        if n == 0 or not HD:
            return None
        return self._sprites((self.modo[:n] != TRANSPARENTE) & (self.emis[:n] > 0.5), False)

    def datos(self, transparentes):
        n = self.n
        if n == 0:
            return None
        modo = self.modo[:n]
        if HD and transparentes:
            return self._sprites(modo == TRANSPARENTE, True)
        m = (modo == TRANSPARENTE) if transparentes else (modo != TRANSPARENTE)
        if HD:
            m &= self.emis[:n] <= 0.5
        k = int(m.sum())
        if k == 0:
            return None
        r = np.clip(self.vida[:n][m] / self.vida_max[:n][m], 0, 1)
        out = np.empty((k, 11), "f4")
        out[:, 0:3] = self.pos[:n][m]
        col = self.col[:n][m].copy()
        if transparentes:
            col[:, 3] *= np.minimum(r * 1.5, 1) * np.minimum((1 - r) * 10, 1)
            out[:, 3:6] = self.esc[:n][m]
        else:
            out[:, 3:6] = self.esc[:n][m] * np.minimum(r / 0.3, 1)[:, None]
        out[:, 6:10] = col
        out[:, 10] = self.emis[:n][m]
        return out


class Calcomanias:
    """Manchas de sangre, agujeros de bala y quemaduras; buffer circular."""

    def __init__(self, cap=3200):
        self.cap = cap
        self.n = 0
        self.i = 0
        self.datos_ = np.zeros((cap, 11), "f4")
        self.objetivo = np.zeros((cap, 3), "f4")
        self.tasa = np.zeros(cap, "f4")

    def agregar(self, pos, esc, color, objetivo=None, tasa=0.0):
        i = self.i
        self.datos_[i, 0:3] = pos
        self.datos_[i, 3:6] = esc
        self.datos_[i, 6:9] = color
        self.datos_[i, 9] = 1.0
        self.datos_[i, 10] = 0.0
        self.objetivo[i] = objetivo if objetivo is not None else esc
        self.tasa[i] = tasa
        self.i = (i + 1) % self.cap
        self.n = min(self.n + 1, self.cap)

    def superficie(self, punto, normal, tam, color, grosor=0.012):
        """Calcomania plana pegada a una cara (normal alineada a un eje)."""
        eje = int(np.argmax(np.abs(normal)))
        esc = [tam, tam, tam]
        esc[eje] = grosor
        pos = np.asarray(punto, "f4") + np.asarray(normal, "f4") * (0.01 + RNG.uniform(0, 0.004))
        self.agregar(pos, esc, color)

    def actualizar(self, dt):
        n = self.n
        m = self.tasa[:n] > 0
        if m.any():
            d = self.datos_[:n]
            d[m, 3:6] += (self.objetivo[:n][m] - d[m, 3:6]) * np.minimum(self.tasa[:n][m] * dt, 1)[:, None]

    def datos(self):
        return self.datos_[:self.n] if self.n else None


class Trazadoras:
    VEL = 340.0
    LARGO = 3.5

    def __init__(self):
        self.lista = []

    def agregar(self, a, b):
        a = np.asarray(a, "f8")
        d = np.asarray(b, "f8") - a
        largo = float(np.linalg.norm(d))
        if largo > 1.5:
            self.lista.append([a, d / largo, largo, 0.0])

    def actualizar(self, dt):
        for t in self.lista:
            t[3] += self.VEL * dt
        self.lista = [t for t in self.lista if t[3] - self.LARGO < t[2]]

    def matrices(self):
        Ms, Cs = [], []
        for a, d, largo, s in self.lista:
            s0, s1 = max(0.0, s - self.LARGO), min(largo, s)
            if s1 - s0 < 0.05:
                continue
            mid = a + d * (s0 + s1) / 2
            Ms.append(T(*mid) @ alinear(d) @ S(0.025, 0.025, s1 - s0))
            Cs.append((1.0, 0.85, 0.45, 1.0))
        return Ms, Cs


class Granada:
    def __init__(self, tipo, pos, vel, lanzador):
        self.tipo = tipo
        self.p = np.array(pos, "f8")
        self.v = np.array(vel, "f8")
        self.t = 0.0
        self.mecha = 3.2 if tipo == "frag" else 1.4
        self.lanzador = lanzador
        self.giro = 0.0
        self.quieta = False

    def actualizar(self, dt, fis):
        self.t += dt
        if self.quieta:
            return False
        self.v[1] -= 9.8 * dt
        previo = self.p.copy()
        nuevo = self.p + self.v * dt
        rebote = False
        rapidez = float(np.linalg.norm(self.v))
        i = fis.punto_en_caja(nuevo)
        if i >= 0:
            mn, mx = fis.mins[i], fis.maxs[i]
            for eje in range(3):
                if previo[eje] <= mn[eje] or previo[eje] >= mx[eje]:
                    self.v[eje] *= -0.4
                    nuevo[eje] = previo[eje]
                    rebote = True
            if not rebote:
                nuevo = previo
                self.v *= -0.3
            self.v[0] *= 0.7
            self.v[2] *= 0.7
        suelo = fis.altura(nuevo[0], nuevo[2]) + 0.05
        if nuevo[1] < suelo:
            nuevo[1] = suelo
            if self.v[1] < -1.5:
                rebote = True
            self.v[1] = -self.v[1] * 0.3
            self.v[0] *= 0.6
            self.v[2] *= 0.6
            if abs(self.v[1]) < 0.6 and math.hypot(self.v[0], self.v[2]) < 0.3:
                self.quieta = True
                self.v[:] = 0
        self.p = nuevo
        self.giro += dt * rapidez * 2
        return rebote and rapidez > 1.5

    def matriz(self):
        if self.tipo == "frag":
            return (T(*self.p) @ Ry(self.giro) @ Rx(self.giro * 0.7) @ S(0.08, 0.1, 0.08),
                    (0.2, 0.24, 0.16, 0.0))
        return (T(*self.p) @ Ry(self.giro) @ Rx(self.giro * 0.7) @ S(0.07, 0.14, 0.07),
                (0.55, 0.55, 0.5, 0.0))


class Proyectil:
    """Granada de 40 mm o cohete: vuela en linea balistica y explota al impactar."""

    def __init__(self, tipo, pos, vel, grav, lanzador):
        self.tipo = tipo
        self.p = np.array(pos, "f8")
        self.v = np.array(vel, "f8")
        self.grav = grav
        self.lanzador = lanzador
        self.t = 0.0
        self.recorrido = 0.0
        self.armado = 10.0 if tipo == "granada40" else (0.0 if tipo == "plasma" else 5.0)

    @property
    def armada(self):
        """Como las espoletas reales: no detona hasta recorrer cierta distancia."""
        return self.recorrido >= self.armado

    def actualizar(self, dt, fis, soldados):
        """Devuelve (punto_impacto, victima) si choco, o None."""
        self.t += dt
        self.v[1] -= self.grav * dt
        paso = self.v * dt
        largo = float(np.linalg.norm(paso))
        if largo < 1e-6:
            return None
        d = paso / largo
        t, normal, _ = fis.rayo(self.p, d, largo)
        victima = None
        for s in soldados:
            if s is self.lanzador and self.t < 0.3:
                continue
            ts = s.rayo(self.p, d, t)
            if ts is not None and ts < t:
                t, victima = ts, s
        if t < largo or self.t > 9:
            fin = self.p + d * max(0.0, min(t, largo) - 0.08)
            self.recorrido += min(t, largo)
            self.p = fin
            return fin, victima
        self.p = self.p + paso
        self.recorrido += largo
        return None

    def matriz(self):
        d = self.v / (np.linalg.norm(self.v) or 1.0)
        if self.tipo == "cohete":
            return T(*self.p) @ alinear(d) @ S(0.09, 0.09, 0.5), (0.3, 0.33, 0.24, 0.0)
        if self.tipo == "plasma":
            return T(*self.p) @ alinear(d) @ S(0.16, 0.16, 0.5), (0.3, 1.0, 0.45, 1.0)
        return T(*self.p) @ alinear(d) @ S(0.06, 0.06, 0.1), (0.55, 0.5, 0.25, 0.0)


class NubeGas:
    def __init__(self, pos):
        self.p = np.array(pos, "f8")
        self.t = 0.0
        self.duracion = 22.0
        self.radio = 0.5
        self.acum = 0.0

    @property
    def activa(self):
        return self.t < self.duracion

    @property
    def fuerza(self):
        return float(np.clip((self.duracion - self.t) / 5.0, 0.0, 1.0))

    def actualizar(self, dt):
        self.t += dt
        self.radio = min(6.0, 0.8 + self.t * 1.3)

    def contiene(self, p):
        d = p - self.p
        return d[0] * d[0] + d[2] * d[2] < (self.radio * 0.9) ** 2 and -1.0 < d[1] < 3.5
