"""Escenarios grandes estilo conquista: colonia, sierra, ciudad, pueblo fronterizo y pista clandestina."""
import math
import random
from dataclasses import dataclass, field

import numpy as np

from . import mallas, mallas_escenario
from .fisica import Terreno


class Caja:
    __slots__ = ("c", "t", "color", "yaw", "solida", "bala", "vista", "emis", "dinamica", "idx_fis", "grupo",
                 "malla", "oculta", "origen", "mat")

    def __init__(self, c, t, color, yaw, solida, bala, vista, emis):
        self.c, self.t, self.color, self.yaw = c, t, color, yaw
        self.solida, self.bala, self.vista, self.emis = solida, bala, vista, emis
        self.dinamica = False
        self.idx_fis = -1
        self.grupo = None             # modo zombies: "puerta:N" se quita al comprar la puerta
        self.malla = 0                # tipo de malla detallada (0 = caja); ver mallas_escenario
        self.oculta = False           # solo fisica: no se dibuja (otra caja lleva la malla visible)
        self.origen = None            # malla "local" (en metros): punto de origen en el mundo
        self.mat = 0.0                # material PBR (mallas.mat); 0 = segun color / por defecto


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
    # modo conquista: dict(nombre, x, z, radio, dueno (0 militares | 1 narcos | None), base (bool))
    puntos: list = field(default_factory=list)
    # vehiculos conducibles: (tipo "humvee" | "tecnica" | "suv", x, z, yaw, equipo)
    vehiculos: list = field(default_factory=list)
    # modo zombies: ver juego/mapas_zombies.py
    zombies: dict = None
    # campana: ver juego/mapas_campana.py (dianas, obstaculos, rutas, extras por mapa)
    campana: dict = None
    # modo apocalipsis (mundo abierto): ver juego/mapa_apocalipsis.py y juego/apocalipsis.py
    apocalipsis: dict = None


def _norm(v):
    v = np.array(v, dtype="f8")
    return tuple(v / np.linalg.norm(v))


def _alin(v):
    """Centro de celda de navegacion (x.5) mas cercano: los huecos de 1.5 m centrados ahi siempre pasan."""
    return math.floor(v) + 0.5


def _suave(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _segmentos(polilineas):
    return [(a, b) for pl in polilineas for a, b in zip(pl[:-1], pl[1:])]


def _dist_segs(px, pz, segs):
    """Distancia minima a una lista de segmentos y punto proyectado (vectorizado)."""
    px = np.asarray(px, dtype="f8")
    pz = np.asarray(pz, dtype="f8")
    mejor = np.full(px.shape, 1e9)
    qx, qz = np.zeros(px.shape), np.zeros(px.shape)
    for (ax, az), (bx, bz) in segs:
        dx, dz = bx - ax, bz - az
        t = np.clip(((px - ax) * dx + (pz - az) * dz) / (dx * dx + dz * dz), 0, 1)
        cx, cz = ax + t * dx, az + t * dz
        d = np.hypot(px - cx, pz - cz)
        m = d < mejor
        mejor = np.where(m, d, mejor)
        qx = np.where(m, cx, qx)
        qz = np.where(m, cz, qz)
    return mejor, qx, qz


def _aplanar(H, X, Z, cx, cz, r, caida, h):
    w = _suave((np.hypot(X - cx, Z - cz) - r) / caida)
    return h + (H - h) * w


def _altura_en(H, x0, z0, celda, x, z):
    return float(Terreno(x0, z0, celda, H).altura(x, z))


def _caminos(H, X, Z, x0, z0, celda, segs, ancho=3.0, caida=6.0):
    """Aplana la seccion transversal de los caminos (sigue la pendiente a lo largo)."""
    d, qx, qz = _dist_segs(X, Z, segs)
    hc = Terreno(x0, z0, celda, H).altura_vec(qx, qz)
    w = _suave((d - ancho) / caida)
    return hc + (H - hc) * w


# materiales PBR del escenario por color (0..255): vidrios, laminas y charcos
_VID = mallas.mat_preset("vidrio")
MAT_ESCENARIO = {
    (30, 36, 40): _VID, (35, 42, 50): _VID, (40, 48, 56): _VID, (30, 36, 44): _VID, (12, 12, 15): _VID,
    (30, 40, 52): _VID, (38, 46, 56): _VID, (40, 50, 60): _VID, (40, 60, 80): _VID, (28, 34, 40): _VID,
    (145, 145, 140): mallas.mat(0.5, 0.75, "lamina"), (140, 140, 136): mallas.mat(0.5, 0.75, "lamina"),
    (110, 110, 106): mallas.mat(0.55, 0.7, "lamina"), (80, 80, 84): mallas.mat(0.5, 0.7, "lamina"),
    (170, 170, 165): mallas.mat(0.45, 0.6, "metal"),
    (26, 30, 38): mallas.mat(0.08),                 # charcos
    (30, 30, 30): mallas.mat(0.5, 0.6, "metal"),    # rejas, herreria
}
_PISO = mallas.mat(0.9, 0.0, "asfalto")
_MADERA = mallas.mat(0.7, 0.0, "madera")


def mat_escenario(color, sx, sy, sz):
    """Material y relieve de una caja del escenario: por color conocido o por forma (pisos, tablas de madera).
    Lo demas queda en 0 (el shader le pone yeso/concreto)."""
    m = MAT_ESCENARIO.get(tuple(color[:3]))
    if m is not None:
        return m
    r, g, b = color[:3]
    if sy <= 0.08 and sx * sz > 0.8:
        return _PISO                                   # calles, banquetas, pisos, pasto
    if r > g > b and r - b > 38 and r < 175 and min(sx, sy, sz) < 0.16:
        return _MADERA                                 # puertas, tablas, muebles delgados
    return 0.0


class Constructor:
    def __init__(self, semilla):
        self.cajas = []
        self.rng = random.Random(semilla)
        self.luces = []
        self.fuegos = []
        self.n_extra = 0           # cajas de detalle visual (modo Detallado): no cuentan para presupuestos

    def contar(self):
        """Cajas del mapa sin contar los detalles visuales del modo Detallado."""
        return len(self.cajas) - self.n_extra

    def caja(self, x, y, z, sx, sy, sz, color, yaw=0.0, solida=True, bala=True, vista=True, var=0.06, emis=0.0,
             malla=None):
        k = 1 + self.rng.uniform(-var, var)
        col = tuple(min(1.0, ch / 255 * k) for ch in color)
        cj = Caja((x, y + sy / 2, z), (sx, sy, sz), col, yaw, solida, bala, vista, emis)
        cj.mat = mat_escenario(color, sx, sy, sz)
        if malla is not None and mallas.ACTIVO:
            cj.malla = mallas_escenario.tipo(malla) if isinstance(malla, str) else int(malla)
        self.cajas.append(cj)
        return cj

    def deco(self, x, y, z, sx, sy, sz, color, yaw=0.0, var=0.06, emis=0.0, malla=None):
        return self.caja(x, y, z, sx, sy, sz, color, yaw, False, False, False, var, emis, malla)

    def _extra(self, x, y, z, sx, sy, sz, color, yaw=0.0, malla=None, emis=0.0):
        """Detalle solo visual del modo Detallado. No usa el generador aleatorio (el mapa no cambia)."""
        if not mallas.ACTIVO:
            return None
        col = tuple(min(1.0, ch / 255) for ch in color)
        cj = Caja((x, y + sy / 2, z), (sx, sy, sz), col, yaw, False, False, False, emis)
        cj.mat = mat_escenario(color, sx, sy, sz)
        if malla is not None:
            cj.malla = mallas_escenario.tipo(malla) if isinstance(malla, str) else int(malla)
        self.cajas.append(cj)
        self.n_extra += 1
        return cj

    def _vehiculo_hd(self, n0, clave, x, y, z, yaw, color, quemado=False):
        """Sustituye las cajas visibles de un vehiculo de utileria (desde el indice n0) por sus mallas."""
        if not mallas.ACTIVO:
            return
        from . import mallas_vehiculos
        if not mallas_vehiculos.tiene_estatico(clave):
            return
        partes = self.cajas[n0:]
        ref = next((c for c in partes if c.solida), partes[0])
        for c in partes:
            if c.emis < 0.5:
                c.oculta = True
        tp, tf = mallas_vehiculos.tipos_estaticos(clave)
        fijo = (0.3, 0.28, 0.26) if quemado else (1.0, 1.0, 1.0)
        for t, col in ((tp, tuple(ch / 255 for ch in color)), (tf, fijo)):
            cj = Caja(ref.c, ref.t, col, yaw, False, False, False, 0.0)
            cj.malla, cj.origen = t, (x, y, z)
            if quemado:
                cj.mat = mallas.mat_preset("quemado")
            self.cajas.append(cj)
            self.n_extra += 1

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

        def adorno(s0, s1, yb, alto_a, prof, col):
            mid = a0 + (s0 + s1) / 2
            if horizontal:
                self._extra(mid, y + yb, z1, s1 - s0, alto_a, grosor + prof, col)
            else:
                self._extra(x1, y + yb, mid, grosor + prof, alto_a, s1 - s0, col)

        claro = tuple(min(255, int(ch * 1.18) + 12) for ch in color)
        marco = (92, 66, 44)
        cur = 0.0
        for s0, s1, tipo in huecos:
            seg(cur, s0, 0, alto)
            if tipo == "p":
                seg(s0, s1, alto_puerta, alto)
                if mallas.ACTIVO and alto - alto_puerta > 0.05:
                    adorno(s0 - 0.06, s0, 0.0, alto_puerta, 0.05, marco)
                    adorno(s1, s1 + 0.06, 0.0, alto_puerta, 0.05, marco)
                    adorno(s0 - 0.06, s1 + 0.06, alto_puerta, 0.08, 0.05, marco)
            else:
                seg(s0, s1, 0, 1.0)
                seg(s0, s1, 2.0, alto)
                if mallas.ACTIVO:
                    adorno(s0 - 0.08, s1 + 0.08, 0.94, 0.07, 0.12, claro)      # alfeizar
                    adorno(s0 - 0.05, s1 + 0.05, 2.0, 0.08, 0.05, claro)       # dintel
                if rejas:
                    for k in range(int((s1 - s0) / 0.25)):
                        pos = a0 + s0 + 0.12 + k * 0.25
                        if horizontal:
                            self.deco(pos, y + 1.0, z1, 0.03, 1.0, 0.03, (30, 30, 30))
                        else:
                            self.deco(x1, y + 1.0, pos, 0.03, 1.0, 0.03, (30, 30, 30))
            cur = s1
        seg(cur, largo, 0, alto)

    def barda(self, x1, z1, x2, z2, alto, color, grosor=0.25, huecos=(), y=0.0, alt=None, tramo=10.0):
        """Muro recto largo partido en tramos (<12 m para la fisica). huecos = [(centro, ancho)] sobre su eje.
        Con alt(x, z) cada tramo se asienta en el terreno."""
        horiz = abs(z2 - z1) < 1e-6
        a, b = (min(x1, x2), max(x1, x2)) if horiz else (min(z1, z2), max(z1, z2))
        tramos, cur = [], a
        for h0, h1 in sorted((c - w / 2, c + w / 2) for c, w in huecos):
            if h0 > cur:
                tramos.append((cur, h0))
            cur = max(cur, h1)
        if b > cur:
            tramos.append((cur, b))
        for s0, s1 in tramos:
            if s1 - s0 < 0.05:
                continue
            n = max(1, math.ceil((s1 - s0) / tramo - 1e-9))
            for i in range(n):
                p0, p1 = s0 + (s1 - s0) * i / n, s0 + (s1 - s0) * (i + 1) / n
                m = (p0 + p1) / 2
                if horiz:
                    px, pz, sx, sz = m, z1, p1 - p0, grosor
                else:
                    px, pz, sx, sz = x1, m, grosor, p1 - p0
                if alt is None:
                    self.caja(px, y, pz, sx, alto, sz, color)
                else:
                    self.caja(px, alt(px, pz) - 0.5, pz, sx, alto + 0.5, sz, color)

    def losa(self, x0, z0, x1, z1, y, grosor, color, solida=True, tam=11.0):
        nx = max(1, math.ceil((x1 - x0) / tam))
        nz = max(1, math.ceil((z1 - z0) / tam))
        wx, wz = (x1 - x0) / nx, (z1 - z0) / nz
        for i in range(nx):
            for j in range(nz):
                self.caja(x0 + (i + 0.5) * wx, y, z0 + (j + 0.5) * wz, wx, grosor, wz, color, solida=solida, var=0.02)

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

    # ------------------------------------------------------------- vehiculos (utileria estatica)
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
        n0 = len(self.cajas)
        self.grupo(x, y, z, yaw, p + self._ruedas(1.95, 1.6, 0.8))
        self._vehiculo_hd(n0, "tecnica", x, y, z, yaw, color, quemado)

    def suv(self, x, z, yaw, color=(20, 20, 22), y=0.0):
        vid = (12, 12, 15)
        p = [(0, 0.45, 0, 2.0, 0.8, 4.9, color, "s"),
             (0, 1.25, -0.3, 1.95, 0.65, 3.6, color, "s"),
             (0, 1.3, -0.3, 1.99, 0.5, 3.4, vid, "d"),
             (0, 1.3, 1.51, 1.7, 0.5, 0.03, vid, "d")]
        n0 = len(self.cajas)
        self.grupo(x, y, z, yaw, p + self._ruedas(2.0, 1.55, 0.85))
        self._vehiculo_hd(n0, "suv", x, y, z, yaw, color)

    def sedan(self, x, z, yaw, color, y=0.0, quemado=False):
        vid = (30, 36, 44)
        if quemado:
            color, vid = (36, 32, 28), (15, 15, 15)
        p = [(0, 0.3, 0, 1.8, 0.6, 4.4, color, "s"),
             (0, 0.9, -0.2, 1.7, 0.5, 2.3, color, "s"),
             (0, 0.95, -0.2, 1.74, 0.38, 2.1, vid, "d")]
        n0 = len(self.cajas)
        self.grupo(x, y, z, yaw, p + self._ruedas(1.8, 1.4, 0.62, 0.25))
        self._vehiculo_hd(n0, "sedan", x, y, z, yaw, color, quemado)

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
        n0 = len(self.cajas)
        self.grupo(x, y, z, yaw, p + self._ruedas(2.25, 1.5, 1.0, 0.4))
        self._vehiculo_hd(n0, "humvee", x, y, z, yaw, ol)

    def camion(self, x, z, yaw, y=0.0, quemado=False):
        ol, lona, vid = (82, 90, 58), (92, 98, 66), (30, 36, 40)
        if quemado:
            ol, lona, vid = (36, 32, 28), (28, 26, 24), (12, 12, 12)
        p = [(0, 0.6, 2.6, 2.4, 1.8, 1.9, ol, "s"),
             (0, 1.6, 3.56, 2.0, 0.6, 0.03, vid, "d"),
             (0, 1.0, -1.2, 2.5, 0.4, 5.0, ol, "s"),
             (0, 1.4, -1.2, 2.5, 1.8, 5.0, lona, "s")]
        n0 = len(self.cajas)
        self.grupo(x, y, z, yaw, p + self._ruedas(2.45, 2.2, 1.1, 0.4) + [(sx * 1.22, 0, -2.6, 0.4, 1.1, 1.1, (22, 22, 22), "d") for sx in (-1, 1)])
        self._vehiculo_hd(n0, "camion", x, y, z, yaw, ol, quemado)

    def avioneta(self, x, z, yaw, y=0.0, color=(232, 232, 228), franja=(40, 70, 140)):
        """Avioneta de ala alta tipo Cessna (la nariz mira a +Z con yaw 0)."""
        vid, neg, gris = (30, 40, 52), (24, 24, 24), (90, 90, 92)
        p = [(0, 0.75, 0.2, 1.3, 1.3, 6.6, color, "s"),
             (0, 0.9, -4.0, 0.8, 0.85, 1.6, color, "s"),
             (0, 2.05, 0.9, 1.2, 0.55, 2.2, color, "s"),
             (0, 2.05, 0.9, 1.24, 0.42, 2.0, vid, "d"),
             (0, 2.62, 0.9, 11.0, 0.14, 1.6, color, "s"),
             (5.2, 2.6, 0.9, 0.6, 0.16, 1.62, franja, "d"),
             (-5.2, 2.6, 0.9, 0.6, 0.16, 1.62, franja, "d"),
             (1.9, 1.2, 0.9, 0.08, 1.45, 0.1, gris, "d"),
             (-1.9, 1.2, 0.9, 0.08, 1.45, 0.1, gris, "d"),
             (0, 1.75, -4.3, 0.12, 1.5, 1.2, color, "s"),
             (0, 1.6, -4.4, 3.4, 0.1, 1.0, color, "s"),
             (0, 2.2, -4.5, 0.14, 0.8, 0.6, franja, "d"),
             (0, 0.85, 3.75, 1.1, 1.0, 0.6, (200, 200, 196), "s"),
             (0, 1.3, 4.1, 1.9, 0.16, 0.05, neg, "d"),
             (0, 1.2, 0.2, 1.34, 0.16, 6.6, franja, "d"),
             (1.1, 0, 0.5, 0.22, 0.6, 0.6, neg, "d"),
             (-1.1, 0, 0.5, 0.22, 0.6, 0.6, neg, "d"),
             (0, 0, 3.3, 0.2, 0.55, 0.55, neg, "d"),
             (0.9, 0.3, 0.5, 0.06, 0.6, 0.06, gris, "d"),
             (-0.9, 0.3, 0.5, 0.06, 0.6, 0.06, gris, "d")]
        self.grupo(x, y, z, yaw, p)

    # ------------------------------------------------------------- entorno
    def poste(self, x, z, y=0.0, altura=6.0, brazo=1.2, dir_brazo=0.0, luz=True):
        self.caja(x, y, z, 0.16, altura, 0.16, (70, 70, 72), malla="poste")
        bx, bz = math.sin(dir_brazo) * brazo, math.cos(dir_brazo) * brazo
        self.deco(x + bx / 2, y + altura - 0.1, z + bz / 2, abs(bx) + 0.1, 0.1, abs(bz) + 0.1, (70, 70, 72),
                  malla="redondo")
        self.deco(x + bx, y + altura - 0.25, z + bz, 0.5, 0.15, 0.3, (255, 220, 160), emis=1.0 if luz else 0.0,
                  malla="redondo")
        self._extra(x + bx, y + altura - 0.12, z + bz, 0.62, 0.16, 0.42, (60, 60, 62), malla="lampara")
        if luz:
            self.luz(x + bx, y + altura - 0.6, z + bz, 16.0, (1.25, 0.85, 0.5))

    def pino(self, x, z, y, h):
        self.caja(x, y - 0.3, z, 0.32, h * 0.5, 0.32, (90, 62, 40), malla="tronco")
        verde = self.rng.choice([(40, 72, 42), (52, 82, 46), (34, 62, 38)])
        for i, w in enumerate((2.6, 2.0, 1.3, 0.7)):
            self.caja(x, y + h * (0.25 + i * 0.18), z, w * h / 7, h * 0.24, w * h / 7, verde,
                      yaw=self.rng.uniform(0, 1.5), solida=False, bala=False, vista=True,
                      malla="pino%d" % ((i + int(abs(x * 3.1 + z * 1.7))) % 2))

    def arbol(self, x, z, y, h, verdes=((52, 96, 44), (64, 110, 50), (40, 84, 40), (78, 118, 52))):
        """Arbol de copa ancha (selva, plaza): tronco solido y dos copas que tapan la vista."""
        self.caja(x, y - 0.3, z, 0.38, h * 0.62 + 0.3, 0.38, (96, 70, 48), malla="tronco")
        a = h * self.rng.uniform(0.55, 0.8)
        v = self.rng.choice(verdes)
        yaw = self.rng.uniform(0, 1.5)
        k = int(abs(x * 3.1 + z * 1.7))
        self.caja(x, y + h * 0.5, z, a, h * 0.32, a, v, yaw=yaw, solida=False, bala=False, vista=True,
                  malla="copa%d" % (k % 3))
        self.caja(x, y + h * 0.78, z, a * 0.62, h * 0.24, a * 0.62, v, yaw=yaw + 0.7, solida=False, bala=False,
                  vista=True, malla="copa%d" % ((k + 1) % 3))

    def palmera(self, x, z, y, h):
        self.caja(x, y - 0.3, z, 0.3, h + 0.3, 0.3, (120, 96, 66), malla="palma_tronco")
        v = (70, 116, 50)
        for i in range(4):
            a = i * math.pi / 2 + self.rng.uniform(-0.3, 0.3)
            cj = self.deco(x + math.sin(a) * 1.4, y + h - 0.3, z + math.cos(a) * 1.4, 0.7, 0.12, 3.0, v, yaw=a,
                           malla="hoja_palma")
            if cj.malla:      # la fronda detallada se arquea: caja mas alta y un poco mas abajo
                cj.c = (cj.c[0], cj.c[1] - 0.35, cj.c[2])
                cj.t = (1.0, 1.0, 3.2)

    def cactus(self, x, z, y, h):
        verde = self.rng.choice([(72, 112, 62), (84, 120, 66), (64, 100, 58)])
        self.caja(x, y - 0.2, z, 0.42, h + 0.2, 0.42, verde, var=0.08, malla="cactus")
        for lado in (-1, 1):
            if self.rng.random() < 0.65:
                yb = y + h * self.rng.uniform(0.35, 0.55)
                self.deco(x + lado * 0.45, yb, z, 0.55, 0.3, 0.32, verde, malla="redondo")
                self.deco(x + lado * 0.62, yb, z, 0.3, h * 0.35, 0.3, verde, malla="cactus")

    def nopal(self, x, z, y):
        v = (96, 132, 70)
        for i in range(self.rng.randint(2, 4)):
            self.deco(x + self.rng.uniform(-0.4, 0.4), y + i * 0.25, z + self.rng.uniform(-0.4, 0.4),
                      0.5, 0.6, 0.1, v, yaw=self.rng.uniform(0, 3), malla="nopal")

    def roca(self, x, z, y, s):
        g = self.rng.randint(95, 125)
        self.caja(x, y - 0.4 * s, z, s * 1.3, s * 1.1, s, (g, g - 4, g - 10), yaw=self.rng.uniform(0, 3),
                  malla="roca%d" % (int(abs(x * 2.3 + z * 1.3)) % 3))

    def costales(self, x, z, y, largo, yaw):
        for i in range(2):
            self.caja(x, y + i * 0.38, z, largo, 0.38, 0.55, (150, 135, 95), yaw=yaw, var=0.1, malla="costales")

    def barril(self, x, z, y, color, explosivo=None):
        """Los barriles rojos son explosivos (caja dinamica, se dibuja aparte)."""
        if explosivo is None:
            explosivo = self.rng.random() < 0.45
        if explosivo:
            self.caja(x, y, z, 0.58, 0.9, 0.58, (165, 32, 26), var=0.05)
            self.cajas[-1].dinamica = True
        else:
            self.caja(x, y, z, 0.58, 0.9, 0.58, color, var=0.1, malla="barril")

    def cajas_paquetes(self, x, z, y, n=6):
        for i in range(n):
            self.deco(x + self.rng.uniform(-0.3, 0.3), y + (i // 3) * 0.12, z + self.rng.uniform(-0.4, 0.4),
                      0.28, 0.11, 0.2, (225, 225, 215), yaw=self.rng.uniform(0, 3), malla="paquete")

    def carpa(self, x, z, y, ancho, fondo, color=(84, 92, 60)):
        self.caja(x, y - 0.2, z, ancho, 2.4, fondo, color, var=0.04, malla="tienda")
        cj = self.deco(x, y + 2.2, z, ancho * 0.7, 0.5, fondo + 0.1, color)
        cj.oculta = mallas.ACTIVO

    def torre(self, tx, tz, y, alto=4.4):
        """Torre de vigilancia de madera. Devuelve la altura de la plataforma."""
        for sx in (-1.1, 1.1):
            for sz in (-1.1, 1.1):
                self.caja(tx + sx, y - 0.3, tz + sz, 0.2, alto + 0.3, 0.2, (90, 66, 44), malla="tabla")
        self.caja(tx, y + alto - 0.1, tz, 2.7, 0.2, 2.7, (100, 74, 50), malla="tabla")
        for sx, sz, ax, az in ((0, 1.3, 2.7, 0.08), (0, -1.3, 2.7, 0.08), (1.3, 0, 0.08, 2.7), (-1.3, 0, 0.08, 2.7)):
            self.caja(tx + sx, y + alto + 0.1, tz + sz, ax, 0.9, az, (100, 74, 50), solida=False)
        self.deco(tx, y + alto + 2.2, tz, 3.0, 0.08, 3.0, (145, 145, 140))
        for sx in (-1.3, 1.3):
            self.deco(tx + sx, y + alto + 1.0, tz + 1.3, 0.08, 1.2, 0.08, (90, 66, 44))
            self.deco(tx + sx, y + alto + 1.0, tz - 1.3, 0.08, 1.2, 0.08, (90, 66, 44))
        return y + alto

    def cabana(self, px, pz, ancho, fondo, puerta_lado, y, madera=(112, 80, 54), lamina=(145, 145, 140)):
        xa, xb, za, zb = px - ancho / 2, px + ancho / 2, pz - fondo / 2, pz + fondo / 2
        self.plano(xa, za, xb, zb, y, (95, 70, 50))
        cx, cz = _alin(px), _alin(pz)
        pu_x, pu_z = [(cx - 0.75 - xa, 1.5)], [(cz - 0.75 - za, 1.5)]
        self.muro(xa, za, xb, za, 2.6, madera, 0.15, y=y, puertas=pu_x if puerta_lado == "s" else (),
                  ventanas=[(0.6, 1.0)] if puerta_lado != "s" else ())
        self.muro(xa, zb, xb, zb, 2.6, madera, 0.15, y=y, puertas=pu_x if puerta_lado == "n" else (),
                  ventanas=[(ancho - 1.6, 1.0)] if ancho >= 6 or puerta_lado != "n" else ())
        self.muro(xa, za, xa, zb, 2.6, madera, 0.15, y=y, puertas=pu_z if puerta_lado == "o" else (),
                  ventanas=[(0.6, 1.0)] if puerta_lado != "o" else ())
        self.muro(xb, za, xb, zb, 2.6, madera, 0.15, y=y, puertas=pu_z if puerta_lado == "e" else ())
        self.techo(xa, za, xb, zb, y + 2.6, lamina, 0.08, 0.5)
        mx = xb - 0.9 if puerta_lado != "e" else xa + 0.9
        mz = zb - 0.8 if puerta_lado != "n" else za + 0.8
        self.caja(mx, y, mz, 1.0, 0.75, 0.8, madera)
        self.cajas_paquetes(mx, mz, y + 0.75, 6)

    def hangar(self, x0, z0, x1, z1, alto, color, abierto="n", y=0.0, techo=(120, 120, 118)):
        lados = {"s": (x0, z0, x1, z0), "n": (x0, z1, x1, z1), "o": (x0, z0, x0, z1), "e": (x1, z0, x1, z1)}
        for lado, (a, b, c, d) in lados.items():
            if lado != abierto:
                self.barda(a, b, c, d, alto + 0.3, color, 0.3, y=y - 0.3)
            elif lado in "sn":
                self.barda(a, b, a + 2.5, b, alto + 0.3, color, 0.3, y=y - 0.3)
                self.barda(c - 2.5, b, c, b, alto + 0.3, color, 0.3, y=y - 0.3)
            else:
                self.barda(a, b, a, b + 2.5, alto + 0.3, color, 0.3, y=y - 0.3)
                self.barda(a, d - 2.5, a, d, alto + 0.3, color, 0.3, y=y - 0.3)
        self.losa(x0 - 0.4, z0 - 0.4, x1 + 0.4, z1 + 0.4, y + alto, 0.25, techo)
        self.plano(x0, z0, x1, z1, y + 0.01, (112, 110, 104))

    def _cara(self, frente, x0, z0, x1, z1, sep=0.04):
        """Largo de la fachada y funcion para poner decoraciones sobre ella (t = posicion a lo largo)."""
        if frente in "sn":
            fz = z0 - sep if frente == "s" else z1 + sep
            return x1 - x0, lambda t, y, w, h, col, e=0.0: self.deco(x0 + t, y, fz, w, h, 0.06, col, emis=e)
        fx = x0 - sep if frente == "o" else x1 + sep
        return z1 - z0, lambda t, y, w, h, col, e=0.0: self.deco(fx, y, z0 + t, 0.06, h, w, col, emis=e)

    def _cara_extra(self, frente, x0, z0, x1, z1, sep):
        """Como _cara pero para detalles del modo Detallado (no usa el generador aleatorio)."""
        if frente in "sn":
            fz = z0 - sep if frente == "s" else z1 + sep
            return lambda t, y, w, h, col: self._extra(x0 + t, y, fz, w, h, 0.14, col)
        fx = x0 - sep if frente == "o" else x1 + sep
        return lambda t, y, w, h, col: self._extra(fx, y, z0 + t, 0.14, h, w, col)

    def casa(self, x0, z0, x1, z1, alto, color, frente="s", entrable=True, y=0.0, techo=(100, 95, 90),
             noche=False, pretil=False, divisiones=True, muebles=True, puerta_trasera=True, interior=None,
             piso=(150, 138, 118)):
        """Casa de un piso. Entrable: muros con puertas de 1.5 m alineadas a la rejilla de navegacion."""
        ancho, fondo = x1 - x0, z1 - z0
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        L, cara = self._cara(frente, x0, z0, x1, z1)
        p_enc = 0.35 if noche else 0.0
        if not entrable:
            self.caja(cx, y - 0.3, cz, ancho, alto + 0.3, fondo, color)
            if pretil:
                self._pretil(x0, z0, x1, z1, y + alto, color)
            else:
                self.caja(cx, y + alto, cz, ancho + 0.5, 0.2, fondo + 0.5, techo)
            cara(_alin(L / 2) if L > 3 else L / 2, y, 1.1, 2.1, (80, 55, 40))
            if L > 5.5:
                for t in (1.6, L - 1.6):
                    enc = self.rng.random() < p_enc
                    cara(t, y + 1.0, 1.3, 1.1, (240, 200, 130) if enc else (30, 35, 45), 1.0 if enc else 0.0)
            return
        interior = interior or tuple(min(255, int(c * 1.08) + 10) for c in color)
        self.plano(x0, z0, x1, z1, y + 0.01, piso)
        DW = 1.5

        def hueco(a0, a1, frac):
            c = _alin(a0 + (a1 - a0) * frac)
            c = min(max(c, a0 + 1.2), a1 - 1.2)
            return [(c - DW / 2 - a0, DW)]

        horiz = frente in "sn"
        # paredes: (x1, z1, x2, z2, es_frente, es_fondo)
        if horiz:
            zf, zt = (z0, z1) if frente == "s" else (z1, z0)
            paredes = [(x0, zf, x1, zf, True, False), (x0, zt, x1, zt, False, True),
                       (x0, z0, x0, z1, False, False), (x1, z0, x1, z1, False, False)]
        else:
            xf, xt = (x0, x1) if frente == "o" else (x1, x0)
            paredes = [(xf, z0, xf, z1, True, False), (xt, z0, xt, z1, False, True),
                       (x0, z0, x1, z0, False, False), (x0, z1, x1, z1, False, False)]
        for a1, b1, a2, b2, es_f, es_t in paredes:
            h = abs(b2 - b1) < 1e-6
            s0, s1 = (min(a1, a2), max(a1, a2)) if h else (min(b1, b2), max(b1, b2))
            lg = s1 - s0
            pu, ve = (), []
            if es_f:
                pu = hueco(s0, s1, 0.5)
                if lg >= 7:
                    ve = [(0.6, 1.2), (lg - 1.8, 1.2)]
            elif es_t:
                if puerta_trasera and lg >= 4:
                    pu = hueco(s0, s1, 0.72)
                if lg >= 7:
                    ve = [(0.8, 1.2)]
            elif lg >= 5:
                ve = [(lg / 2 - 0.6, 1.2)]
            self.muro(a1, b1, a2, b2, alto, color, 0.2, y=y, puertas=pu, ventanas=ve)
            if es_f:
                for p, w in ve:
                    enc = self.rng.random() < p_enc
                    if enc:
                        t = p + w / 2
                        cara(t, y + 1.0, w, 1.0, (240, 200, 130), 1.0)
        prof = fondo if horiz else ancho
        if divisiones and prof >= 7:
            if horiz:
                zm = float(math.floor(cz))
                self.muro(x0, zm, x1, zm, alto, interior, 0.15, y=y, puertas=hueco(x0, x1, 0.3))
            else:
                xm = float(math.floor(cx))
                self.muro(xm, z0, xm, z1, alto, interior, 0.15, y=y, puertas=hueco(z0, z1, 0.3))
        if pretil:
            self.caja(cx, y + alto, cz, ancho + 0.1, 0.2, fondo + 0.1, techo)
            self._pretil(x0, z0, x1, z1, y + alto + 0.2, color)
        else:
            self.techo(x0, z0, x1, z1, y + alto, techo, 0.2, 0.3)
        if muebles:
            # mesa en la esquina del fondo, lejos de la puerta trasera
            if horiz:
                mx = x0 + 0.8
                mz = (z1 - 0.7) if frente == "s" else (z0 + 0.7)
            else:
                mz = z0 + 0.8
                mx = (x1 - 0.7) if frente == "o" else (x0 + 0.7)
            self.caja(mx, y, mz, 0.9, 0.75, 0.9, (110, 75, 45))

    def _pretil(self, x0, z0, x1, z1, y, color, alto=0.6):
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        self.caja(cx, y, z0 + 0.1, x1 - x0, alto, 0.2, color)
        self.caja(cx, y, z1 - 0.1, x1 - x0, alto, 0.2, color)
        self.caja(x0 + 0.1, y, cz, 0.2, alto, z1 - z0 - 0.4, color)
        self.caja(x1 - 0.1, y, cz, 0.2, alto, z1 - z0 - 0.4, color)

    def edificio(self, x0, z0, x1, z1, alto, color, frente="s", noche=False):
        if not isinstance(frente, str):
            frente = "s" if abs(frente - z0) < abs(frente - z1) else "n"
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        self.caja(cx, 0, cz, x1 - x0, alto, z1 - z0, color)
        for zz in (z0 + 0.12, z1 - 0.12):
            self.caja(cx, alto, zz, x1 - x0, 1.0, 0.25, color)
        for xx in (x0 + 0.12, x1 - 0.12):
            self.caja(xx, alto, cz, 0.25, 1.0, z1 - z0, color)
        L, cara = self._cara(frente, x0, z0, x1, z1, 0.03)
        cara_x = self._cara_extra(frente, x0, z0, x1, z1, 0.06)
        pisos = max(1, int(alto // 3))
        anuncio = self.rng.choice([(190, 40, 40), (40, 90, 170), (220, 180, 40), (40, 140, 80), (230, 230, 230)])
        for p in range(pisos):
            t = 1.4
            while t < L - 1.0:
                if p == 0:
                    if self.rng.random() < 0.7:
                        cara(t, 0.0, 2.0, 2.5, (95, 95, 100))
                else:
                    encendida = self.rng.random() < (0.25 if noche else 0.08)
                    cara(t, p * 3 + 0.9, 1.2, 1.4, (240, 200, 130) if encendida else (38, 46, 56),
                         1.0 if encendida else 0.0)
                    if mallas.ACTIVO:
                        cara_x(t, p * 3 + 0.82, 1.45, 0.1, tuple(min(255, int(ch * 1.2) + 15) for ch in color))
                t += 2.6
        L2, cara2 = self._cara(frente, x0, z0, x1, z1, 0.07)
        cara2(L / 2, 2.7, L * 0.85, 0.55, anuncio)
        tx = self.rng.uniform(x0 + 1.5, x1 - 1.5)
        tz = self.rng.uniform(z0 + 1.5, z1 - 1.5)
        self.caja(tx, alto, tz, 1.1, 1.3, 1.1, (25, 25, 25))
        self.deco(self.rng.uniform(x0 + 1, x1 - 1), alto, self.rng.uniform(z0 + 1, z1 - 1), 0.05, 2.5, 0.05, (60, 60, 60))

    def siluetas(self, xa, xb, za, zb, dist, color, hmin, hmax, paso=14.0, prof=(8, 14), giro=0.0):
        """Bloques decorativos fuera de los limites (no cuestan fisica) para que el borde no se vea vacio."""
        for lado in range(4):
            if lado < 2:
                a = xa
                while a < xb:
                    w = self.rng.uniform(paso * 0.6, paso)
                    z = (za - dist - self.rng.uniform(0, 10)) if lado == 0 else (zb + dist + self.rng.uniform(0, 10))
                    self.deco(a + w / 2, 0, z, w, self.rng.uniform(hmin, hmax), self.rng.uniform(*prof), color, var=0.12,
                              yaw=self.rng.uniform(-giro, giro))
                    a += w + self.rng.uniform(0, 3)
            else:
                a = za
                while a < zb:
                    w = self.rng.uniform(paso * 0.6, paso)
                    x = (xa - dist - self.rng.uniform(0, 10)) if lado == 2 else (xb + dist + self.rng.uniform(0, 10))
                    self.deco(x, 0, a + w / 2, self.rng.uniform(*prof), self.rng.uniform(hmin, hmax), w, color, var=0.12,
                              yaw=self.rng.uniform(-giro, giro))
                    a += w + self.rng.uniform(0, 3)


def _filas(bx0, bx1, bz0, bz1, borde, z_min, z_max):
    """Filas de lotes de una manzana: (frente_z, sentido, profundidad)."""
    D = bz1 - bz0
    if D >= 30:
        p = (D - 2 * borde) / 2
        return [(bz0 + borde, 1, p), (bz1 - borde, -1, p)]
    if bz1 < z_max:
        return [(bz1 - borde, -1, D - 2 * borde)]
    return [(bz0 + borde, 1, D - 2 * borde)]


def _lotes(rng, x0, x1, wmin, wmax):
    x = x0
    while x < x1 - 6:
        w = rng.uniform(wmin, wmax)
        if x1 - (x + w) < 8:
            w = x1 - x
        yield x, x + w
        x += w


def _choca(rects, x0, x1, z0, z1):
    return any(not (x1 <= a or x0 >= b or z1 <= c or z0 >= d) for a, b, c, d in rects)


# ====================================================================== nivel 1: colonia
def _casa_seguridad(k):
    """La casa de seguridad original (centrada en el origen, frente a la calle principal z = -11)."""
    barda = (170, 150, 120)
    k.muro(-13, -3, 13, -3, 2.4, barda, 0.25, puertas=[(15, 4.0)])
    k.muro(-13, -3, -13, 24, 2.4, barda, 0.25)
    k.muro(13, -3, 13, 24, 2.4, barda, 0.25)
    k.muro(-13, 24, 13, 24, 2.4, barda, 0.25, puertas=[(12.75, 1.5)])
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
    k.caja(-8.9, 0, 6, 0.9, 0.45, 2.4, (95, 45, 40))
    k.caja(-9.3, 0, 6, 0.25, 0.95, 2.4, (95, 45, 40))
    k.caja(-6.6, 0, 6, 0.8, 0.45, 1.4, madera)
    k.cajas_paquetes(-6.6, 6, 0.45)
    k.deco(-6.4, 0.45, 6.5, 0.18, 0.06, 0.1, (70, 120, 60))
    k.caja(-4.5, 0, 9.6, 1.8, 0.5, 0.45, madera)
    k.deco(-4.5, 0.5, 9.65, 1.3, 0.75, 0.06, (15, 15, 18))
    k.deco(-4.5, 0.55, 9.61, 1.2, 0.65, 0.02, (70, 90, 160), emis=1.0)
    k.caja(9.55, 0, 6.5, 0.7, 0.95, 5.0, (190, 185, 175))
    k.caja(9.4, 0, 9.4, 0.8, 1.9, 0.75, (225, 225, 225))
    k.caja(5, 0, 5.5, 1.8, 0.75, 1.1, madera)
    k.cajas_paquetes(5, 5.5, 0.75, 9)
    for cx, cz in ((3.8, 5.5), (6.2, 5.5), (5, 4.5), (5, 6.6)):
        k.caja(cx, 0, cz, 0.45, 0.5, 0.45, madera)
    k.caja(-8.2, 0, 16.2, 1.6, 0.5, 2.0, (200, 200, 190))
    k.deco(-8.2, 0.5, 16.6, 1.62, 0.08, 1.2, (80, 40, 120))
    k.caja(-9.6, 0, 12, 0.6, 2.0, 1.5, madera)
    k.caja(8.2, 0, 16.2, 1.6, 0.5, 2.0, (200, 200, 190))
    k.deco(8.2, 0.5, 16.6, 1.62, 0.08, 1.2, (40, 90, 60))
    k.caja(4.2, 0, 17.2, 1.2, 0.5, 0.6, (70, 75, 50))
    k.caja(9.5, 0, 11.5, 0.6, 1.4, 1.2, madera)
    k.caja(2.4, 0, 17.4, 0.45, 0.45, 0.55, (230, 230, 230))
    k.caja(2.6, 0, 14.6, 0.5, 0.85, 0.45, (230, 230, 230))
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
    k.luz(-1, 2.6, 1.6, 6.0, (0.9, 0.7, 0.45))
    k.luz(5, 2.6, 6, 7.0, (0.8, 0.85, 0.95))
    k.luz(-4.5, 1.2, 9.0, 4.5, (0.35, 0.45, 1.0))
    k.luz(-8, 2.6, 15, 5.0, (0.7, 0.55, 0.35))


def nivel_casa():
    k = Constructor(11)
    XA, XB, ZA, ZB = -120.0, 120.0, -100.0, 100.0
    k.deco(0, -0.3, 0, 300, 0.3, 260, (62, 58, 50), var=0.0)
    asfalto, banqueta = (44, 44, 47), (140, 135, 125)
    calles_h = [(-62, 10), (-11, 10), (48, 8)]
    calles_v = [(-78, 8), (-32, 8), (32, 8), (78, 8)]
    for zc, w in calles_h:
        k.plano(XA, zc - w / 2, XB, zc + w / 2, 0.0, asfalto)
        if w >= 10:
            for x in range(int(XA) + 4, int(XB), 7):
                k.deco(x, 0.008, zc, 2.5, 0.004, 0.15, (200, 190, 120), var=0.0)
    for xc, w in calles_v:
        k.plano(xc - w / 2, ZA, xc + w / 2, ZB, 0.003, asfalto)
    bxs = [(-120, -82), (-74, -36), (-28, 28), (36, 74), (82, 120)]
    bzs = [(-100, -67), (-57, -16), (-6, 44), (52, 100)]
    for bx0, bx1 in bxs:
        for bz0, bz1 in bzs:
            for x, z, sx, sz in (((bx0 + bx1) / 2, bz0 + 0.75, bx1 - bx0, 1.5), ((bx0 + bx1) / 2, bz1 - 0.75, bx1 - bx0, 1.5),
                                 (bx0 + 0.75, (bz0 + bz1) / 2, 1.5, bz1 - bz0 - 3), (bx1 - 0.75, (bz0 + bz1) / 2, 1.5, bz1 - bz0 - 3)):
                k.caja(x, 0, z, sx, 0.12, sz, banqueta, solida=False, bala=False, vista=False, var=0.0)

    P_CASA, P_CANCHA, P_TALLER, P_TIENDA, P_ESCUELA = (0.0, -1.0), (-55.0, 76.0), (-62.0, -24.0), (44.0, -13.0), (0.0, -79.0)
    B_MIL, B_NARCO = (-102.0, -11.0), (98.0, 10.0)
    centros = [P_CASA, P_CANCHA, P_TALLER, P_TIENDA, P_ESCUELA, B_MIL, B_NARCO]
    reservado = [(-15, 15, -5, 26), (-120, -82, -38, 16), (82, 120, -6, 44), (-74, -36, 52, 100),
                 (-75, -48, -44, -16), (35, 54, -34, -16), (-28, 28, -100, -67)]

    _casa_seguridad(k)

    colores = [(210, 140, 160), (230, 200, 110), (110, 190, 180), (190, 120, 80), (160, 170, 210), (200, 210, 160),
               (222, 215, 200), (170, 200, 140), (200, 160, 120)]
    bardas = [(170, 150, 120), (150, 150, 150), (190, 175, 150), (130, 120, 110)]
    altas = []

    def lote(lx0, lx1, f, d, prof):
        r = k.rng.random()
        hx0, hx1 = lx0 + 1.0, lx1 - 1.0
        ret = k.rng.uniform(2.5, 4.0)
        fondo = min(prof - ret - 2.0, k.rng.uniform(8.0, 12.0))
        if fondo < 5:
            return
        za, zb = f + d * ret, f + d * (ret + fondo)
        z0, z1 = min(za, zb), max(za, zb)
        if _choca(reservado, lx0, lx1, min(f, z0), max(f, z1)):
            return
        frente = "s" if d > 0 else "n"
        cx = (hx0 + hx1) / 2
        if r < 0.09:
            for _ in range(6):
                k.deco(k.rng.uniform(hx0, hx1), 0, k.rng.uniform(z0, z1), 0.5, k.rng.uniform(0.3, 0.8), 0.5,
                       (70, 85, 50), var=0.2)
            if k.rng.random() < 0.6:
                k.sedan(k.rng.uniform(hx0 + 2, hx1 - 2), (z0 + z1) / 2, k.rng.uniform(0, 3), (90, 60, 40), quemado=True)
            return
        col = k.rng.choice(colores)
        if r < 0.2:
            alto = 5.8
            k.casa(hx0, z0, hx1, z1, alto, col, frente, entrable=False, noche=True)
            k.deco(cx, 2.9, (z0 if d > 0 else z1) - d * 0.04, hx1 - hx0, 0.12, 0.08, (100, 95, 90))
            altas.append((cx, (z0 + z1) / 2, alto + 0.2))
        else:
            alto = k.rng.uniform(2.8, 3.3)
            k.casa(hx0, z0, hx1, z1, alto, col, frente, entrable=k.rng.random() < 0.45,
                   noche=True, divisiones=fondo >= 7)
            if k.rng.random() < 0.45:
                k.deco(k.rng.uniform(hx0 + 1, hx1 - 1), alto + 0.2, (z0 + z1) / 2 + d * 2, 1.0, 1.1, 1.0, (28, 28, 30))
        if k.rng.random() < 0.25:
            k.arbol(lx0 + 0.9, f + d * 1.4, 0, k.rng.uniform(4, 6.5))
        if k.rng.random() < 0.45:
            k.barda(lx0, f + d * 0.5, lx1, f + d * 0.5, 1.3, k.rng.choice(bardas), 0.2,
                    huecos=[(_alin(cx), 2.5)])
        if k.rng.random() < 0.28 and min(math.hypot(cx - px, f - pz) for px, pz in centros) > 16:
            zc = f - d * 2.8
            xc = k.rng.uniform(lx0 + 3, lx1 - 3)
            if k.rng.random() < 0.6:
                k.sedan(xc, zc, math.pi / 2 + k.rng.uniform(-0.05, 0.05), k.rng.choice(colores))
            else:
                k.pickup(xc, zc, -math.pi / 2 + k.rng.uniform(-0.05, 0.05), k.rng.choice(colores))

    for bx0, bx1 in bxs:
        for bz0, bz1 in bzs:
            for f, d, prof in _filas(bx0, bx1, bz0, bz1, 1.5, ZA, ZB):
                for lx0, lx1 in _lotes(k.rng, bx0 + 1.5, bx1 - 1.5, 8.5, 11.5):
                    lote(lx0, lx1, f, d, prof)

    # ---- base militar (oeste): explanada abierta al final de la calle principal
    k.plano(-119.5, -37, -83, 15, 0.005, (74, 70, 60))
    for x0 in (-118, -108, -98):
        k.costales(x0 + 4, -36.2, 0, 7.5, 0.0)
        k.costales(x0 + 4, 14.2, 0, 7.5, 0.0)
    k.carpa(-114, -31, 0, 6, 4.5)
    k.carpa(-114, 9, 0, 6, 4.5)
    k.caja(-118.5, 0, -11, 0.12, 7.0, 0.12, (180, 180, 180))
    k.deco(-118.5, 5.8, -10.2, 0.04, 1.0, 1.5, (30, 120, 60))
    for cxx in (-89, -90.2):
        k.caja(cxx, 0, -33, 1.1, 1.1, 1.1, (90, 96, 64))
    k.poste(-119, -24, dir_brazo=math.pi / 2)
    k.poste(-119, 2, dir_brazo=math.pi / 2)

    # ---- base narco: la bodega (este)
    k.plano(82.5, -5.5, 119.5, 43.5, 0.005, (70, 64, 56))
    k.barda(82.5, -5.5, 82.5, 43.5, 2.4, (150, 140, 125), 0.25, huecos=[(_alin(10), 8.0), (_alin(30), 4.0)])
    k.barda(82.5, -5.5, 119.5, -5.5, 2.4, (150, 140, 125), 0.25, huecos=[(_alin(100), 6.0)])
    k.hangar(100, 25, 118, 42, 5.0, (128, 124, 118), abierto="s")
    for i in range(6):
        k.caja(104 + (i % 3) * 1.3, 0, 38 + (i // 3) * 1.3, 1.1, 1.1, 1.1, (120, 95, 60))
    k.caja(105.3, 1.1, 38.6, 1.1, 1.1, 1.1, (120, 95, 60))
    k.caja(114, 0, 37, 2.2, 0.85, 1.0, (110, 75, 45))
    k.cajas_paquetes(114, 37, 0.85, 9)
    for bx in (116.5, 117.2):
        k.barril(bx, 27.5, 0, (40, 60, 140), explosivo=True)
    k.luz(109, 4.2, 33, 10.0, (1.1, 0.9, 0.6))
    k.poste(84, 20, dir_brazo=math.pi / 2)

    # ---- la cancha
    k.plano(-72.5, 53.5, -37.5, 98.5, 0.01, (120, 118, 112))
    k.plano(-68, 58, -42, 94, 0.02, (60, 100, 80))
    for zz in (58, 94):
        for xx in (-57.5, -52.5):
            k.caja(xx, 0, zz, 0.12, 2.2, 0.12, (230, 230, 230))
        k.deco(-55, 2.1, zz, 5.1, 0.12, 0.12, (230, 230, 230))
    k.deco(-55, 0.025, 76, 26, 0.004, 0.12, (230, 230, 230), var=0.0)
    for i, hh in enumerate((0.45, 0.9, 1.35)):
        for zc in (68, 82):
            k.caja(-71.6 + i * 0.0 - (i * 0.9) + 1.8, 0, zc, 0.9, hh, 13.5, (150, 150, 155))
    k.poste(-40, 60, dir_brazo=-math.pi / 2)
    k.poste(-40, 92, dir_brazo=-math.pi / 2)
    k.caja(-41, 0, 99, 3.0, 2.4, 2.0, (200, 80, 60))
    k.deco(-41, 2.4, 98.9, 3.6, 0.1, 2.6, (230, 230, 230))

    # ---- el taller
    k.plano(-74, -42, -50, -17.5, 0.01, (90, 88, 84))
    k.barda(-74, -42, -50, -42, 4.0, (160, 150, 140), 0.25)
    k.barda(-74, -42, -74, -26, 4.0, (160, 150, 140), 0.25)
    k.barda(-50, -42, -50, -30, 4.0, (160, 150, 140), 0.25)
    for px in (-73.5, -62, -50.5):
        k.caja(px, 0, -27, 0.2, 4.0, 0.2, (80, 80, 80))
    k.losa(-74.3, -42.3, -49.7, -26.7, 4.0, 0.12, (140, 140, 136))
    k.sedan(-68, -36, 0.1, (60, 90, 140), y=0.35)
    for sx in (-0.7, 0.7):
        for sz in (-1.4, 1.4):
            k.caja(-68 + sx, 0, -36 + sz, 0.25, 0.35, 0.25, (180, 40, 30))
    k.pickup(-56, -35, -0.15, (230, 230, 230))
    for i in range(5):
        k.deco(-72.8, i * 0.25, -30, 0.8, 0.24, 0.8, (25, 25, 25))
    k.caja(-62, 0, -41.2, 3.0, 0.9, 0.7, (150, 60, 40))
    for bx in (-73, -72.3):
        k.barril(bx, -40.8, 0, (40, 60, 140), explosivo=bx < -72.5)
    k.deco(-62, 4.2, -26.6, 8, 0.8, 0.08, (220, 180, 40))
    k.luz(-62, 3.6, -34, 8.0, (0.9, 0.9, 1.0))

    # ---- abarrotes
    k.casa(38, -31, 51, -19, 3.2, (230, 230, 225), "n", entrable=True, noche=False, divisiones=False,
           puerta_trasera=True, muebles=False)
    k.deco(44.5, 2.6, -18.88, 11, 0.7, 0.1, (210, 40, 40), emis=1.0)
    for z in (-28.5, -25.5):
        k.caja(42, 0, z, 4.0, 1.7, 0.5, (180, 180, 185))
    k.caja(48.5, 0, -22, 0.7, 1.0, 2.5, (140, 110, 80))
    k.caja(50.3, 0, -28, 0.7, 1.9, 2.4, (200, 220, 230))
    k.deco(49.92, 0.3, -28, 0.04, 1.5, 2.2, (150, 200, 230), emis=1.0)
    k.luz(44.5, 2.7, -25, 7.0, (0.85, 0.95, 1.1))
    k.poste(53, -17, dir_brazo=0.0)

    # ---- la escuela
    gris = (175, 170, 160)
    k.plano(-27, -98, 27, -68.5, 0.01, (128, 124, 116))
    k.barda(-27.5, -68.5, 27.5, -68.5, 2.2, gris, 0.25, huecos=[(0.5, 5.0), (-17.5, 1.5), (18.5, 1.5)])
    k.barda(-27.5, -98, -27.5, -68.5, 2.2, gris, 0.25, huecos=[(-80.5, 1.5)])
    k.barda(27.5, -98, 27.5, -68.5, 2.2, gris, 0.25, huecos=[(-84.5, 1.5)])
    for x0 in (-22, -10.8, 0.4, 11.6):
        k.casa(x0, -96.5, x0 + 10.6, -88, 3.2, (220, 200, 150), "n", entrable=True, divisiones=False,
               puerta_trasera=False, muebles=False, noche=True)
        k.caja(x0 + 5.3, 0, -95.8, 2.0, 0.75, 0.8, (110, 75, 45))
        k.deco(x0 + 5.3, 1.0, -96.35, 3.0, 1.1, 0.04, (30, 60, 40))
    k.caja(0.5, 0, -74, 0.12, 8.0, 0.12, (200, 200, 200))
    for i, col in enumerate(((0, 110, 60), (235, 235, 235), (200, 30, 40))):
        k.deco(1.0 + i * 0.6, 6.8, -74, 0.6, 1.1, 0.03, col)
    for xx in (-18, 18):
        k.caja(xx, 0, -80, 0.2, 3.0, 0.2, (90, 90, 95))
        k.deco(xx, 2.9, -79.6, 1.4, 0.9, 0.06, (230, 230, 230))
    k.poste(-26.5, -72, dir_brazo=math.pi / 2)

    # ---- alumbrado
    for i, x in enumerate(range(-105, 106, 30)):
        if i % 2:
            k.poste(x, -16.8, dir_brazo=0.0)
        else:
            k.poste(x, -5.2, dir_brazo=math.pi)
    for x in range(-100, 101, 40):
        k.poste(x, -67.8, dir_brazo=0.0)
        k.poste(x + 20, 43.2, dir_brazo=0.0)
    for xc, _ in calles_v:
        k.poste(xc - 4.8, 25, dir_brazo=math.pi / 2)
        k.poste(xc + 4.8, -82, dir_brazo=-math.pi / 2)

    # ---- borde: barda perimetral y casas fuera de los limites
    gris2 = (120, 115, 108)
    k.barda(XA, ZA, XB, ZA, 3.0, gris2, 0.3)
    k.barda(XA, ZB, XB, ZB, 3.0, gris2, 0.3)
    k.barda(XA, ZA, XA, ZB, 3.0, gris2, 0.3)
    k.barda(XB, ZA, XB, ZB, 3.0, gris2, 0.3)
    k.siluetas(XA, XB, ZA, ZB, 6, (48, 46, 50), 3, 7)
    k.siluetas(XA - 30, XB + 30, ZA - 30, ZB + 30, 18, (36, 36, 42), 4, 12, paso=22)

    militares = [(B_MIL[0] + dx, B_MIL[1] + dz, math.pi / 2) for dx, dz in
                 ((0, 0), (-2, 2), (-2, -2), (-4, 0), (-4, 3.5), (-4, -3.5), (-6, 1.5), (-6, -1.5), (-8, 0))]
    narcos = [(-6, -0.3, math.pi, "guardian"), (9.5, 1.0, math.pi, "guardian"),
              (-6.5, 4.0, math.pi, "guardian"), (-2.5, 8.5, 2.4, "rondador"),
              (6, 7.5, -math.pi / 2, "rondador"), (-7, 15, 0.3, "guardian"),
              (6.5, 13, math.pi, "guardian"), (5, 12.3, math.pi, "rondador"),
              (0, 21, math.pi, "rondador"),
              (-66, -31, 0.0, "guardian"), (-58, -22, 0.4, "rondador"),
              (44, -27, math.pi, "guardian"), (40, -14, -math.pi / 2, "rondador"),
              (-8, -80, math.pi, "rondador"), (6, -92, math.pi, "guardian"),
              (-62, 82, math.pi / 2, "rondador"),
              (100, 20, -math.pi / 2, "guardian"), (108, 30, math.pi, "guardian")]
    narcos = [(x, z, yaw, rol, None) for x, z, yaw, rol in narcos]
    for cx, cz, y in sorted(altas, key=lambda a: math.hypot(a[0], a[1]))[:2]:
        narcos.append((cx, cz, math.atan2(-cx, -cz), "guardian", y))

    puntos = [dict(nombre="Base militar", x=B_MIL[0], z=B_MIL[1], radio=16, dueno=0, base=True),
              dict(nombre="La bodega", x=B_NARCO[0], z=B_NARCO[1], radio=16, dueno=1, base=True),
              dict(nombre="Casa de seguridad", x=P_CASA[0], z=P_CASA[1], radio=15, dueno=1, base=False),
              dict(nombre="La cancha", x=P_CANCHA[0], z=P_CANCHA[1], radio=16, dueno=None, base=False),
              dict(nombre="El taller", x=P_TALLER[0], z=P_TALLER[1], radio=13, dueno=None, base=False),
              dict(nombre="Abarrotes", x=P_TIENDA[0], z=P_TIENDA[1], radio=12, dueno=None, base=False),
              dict(nombre="La escuela", x=P_ESCUELA[0], z=P_ESCUELA[1], radio=15, dueno=None, base=False)]
    vehiculos = [("humvee", -104, -28, 0.0, 0), ("humvee", -96, -28, 0.0, 0), ("humvee", -88, -28, 0.0, 0),
                 ("humvee", -104, 6, math.pi, 0), ("humvee", -96, 6, math.pi, 0),
                 ("tecnica", 88, 30, math.pi, 1), ("tecnica", 95, 30, math.pi, 1), ("tecnica", 88, 38, math.pi, 1),
                 ("suv", 112, 0, -math.pi / 2, 1), ("suv", 112, 16, -math.pi / 2, 1)]
    return Nivel(
        nombre="Asalto a la colonia",
        descripcion="Noche. Una colonia entera tomada por el cartel; la casa de seguridad está en el centro.",
        cajas=k.cajas, limites=(XA, XB, ZA, ZB),
        militares=militares, narcos=narcos,
        cielo=(0.022, 0.027, 0.042), niebla_dens=0.02,
        sol_dir=_norm((0.3, -1.0, 0.45)), sol_color=(0.26, 0.3, 0.44), ambiente=(0.14, 0.15, 0.21),
        suelo_color=(0.24, 0.23, 0.2), noche=True, vista=52.0, luces=k.luces, celda_nav=1.0,
        hora=(2, 14, 33), gps="N 24°48'12\"  W 107°23'41\"", sonido="grillos",
        centro=(0.0, 6.0), orbita=(42.0, 22.0), grano=0.12, puntos=puntos, vehiculos=vehiculos)


# ====================================================================== nivel 2: sierra
def _ruido_sierra(x, z):
    h = (14 * np.sin(x * 0.011 + 1.3) * np.cos(z * 0.013 + 0.4) + 6 * np.sin(x * 0.029 + z * 0.023 + 0.7)
         + 2.5 * np.sin(x * 0.07 + 2) * np.cos(z * 0.064 + 1) + 0.8 * np.sin(x * 0.19) * np.cos(z * 0.17))
    borde = np.maximum(np.abs(x), np.abs(z))
    return h + np.clip((borde - 205) * 0.8, 0, None)


def _rio_x(z):
    return -70 + 28 * np.sin(z * 0.014 + 0.5)


def nivel_sierra():
    k = Constructor(22)
    L, celda = 240.0, 3.0
    n = int(2 * L / celda)
    xs = -L + np.arange(n + 1) * celda
    X, Z = np.meshgrid(xs, xs)
    BM, BN = (-190.0, -185.0), (185.0, 185.0)
    LAB, TORRE, PLANT, CABS = (40.0, 30.0), (-115.0, -40.0), (-120.0, 110.0), (120.0, -110.0)
    VADO = (float(_rio_x(40.0)), 40.0)
    H = _ruido_sierra(X, Z) + 12 * np.exp(-((X - TORRE[0]) ** 2 + (Z - TORRE[1]) ** 2) / (2 * 30 ** 2))
    dr = np.abs(X - _rio_x(Z))
    H = H - 3.2 * np.clip(1 - (dr / 10) ** 2, 0, None)
    campos = [(BM, 30), (BN, 28), (LAB, 28), (TORRE, 14), (PLANT, 26), (CABS, 24)]
    for (cx, cz), r in campos:
        H = _aplanar(H, X, Z, cx, cz, r, 14, _altura_en(H, -L, -L, celda, cx, cz))
    caminos = [[BM, (-160, -120), (-115, -48), (-80, 0), VADO, (0, 40), LAB],
               [LAB, (100, 80), (150, 140), BN],
               [BM, (-100, -175), (0, -150), CABS],
               [CABS, (90, -40), LAB],
               [PLANT, (-80, 80), VADO],
               [CABS, (180, -40), (190, 80), BN]]
    segs = _segmentos(caminos)
    H = _caminos(H, X, Z, -L, -L, celda, segs)
    ter = Terreno(-L, -L, celda, H)
    rng = np.random.default_rng(5)

    def color(cx, cz, h, ny):
        base = np.array((118, 120, 64)) / 255
        seca = np.array((150, 135, 80)) / 255
        tierra = np.array((120, 96, 66)) / 255
        roca = np.array((112, 106, 98)) / 255
        camino = np.array((138, 112, 80)) / 255
        arena = np.array((150, 140, 118)) / 255
        t = np.clip((h - 2) / 22, 0, 1)[:, None]
        col = base * (1 - t) + seca * t
        dc = np.min([np.hypot(cx - px, cz - pz) - r for (px, pz), r in campos], axis=0)[:, None]
        col = np.where(dc < 2, tierra, col)
        col = np.where((np.abs(cx - _rio_x(cz)) < 6.5)[:, None], arena, col)
        col = np.where((_dist_segs(cx, cz, segs)[0] < 3.3)[:, None], camino, col)
        col = np.where((ny < 0.8)[:, None], roca, col)
        return col * rng.uniform(0.9, 1.08, (len(cx), 1))

    alt = ter.altura
    madera, lamina = (112, 80, 54), (145, 145, 140)

    # ---- laboratorio (el campamento original, trasladado)
    ox, oz = LAB[0] - 15.0, LAB[1] - 20.0
    k.cabana(4 + ox, 30 + oz, 6, 5, "s", alt(4 + ox, 30 + oz))
    k.cabana(26 + ox, 31 + oz, 6, 5, "s", alt(26 + ox, 31 + oz))
    k.cabana(29 + ox, 11 + oz, 5, 6, "o", alt(29 + ox, 11 + oz))
    for tx, tz in ((7 + ox, 12 + oz), (18 + ox, 7 + oz)):
        y = alt(tx, tz)
        for sx in (-1.6, 1.6):
            for sz in (-1.6, 1.6):
                k.caja(tx + sx, y, tz + sz, 0.12, 2.2, 0.12, (90, 70, 50))
        k.caja(tx, y + 2.2, tz, 3.8, 0.06, 3.8, (40, 80, 150), solida=False)
        k.caja(tx, y, tz, 1.8, 0.8, 0.9, (100, 75, 50))
    k.pickup(1 + ox, 16 + oz, 0.4, (235, 235, 235), y=alt(1 + ox, 16 + oz))
    k.pickup(33 + ox, 22 + oz, 2.0, (40, 40, 45), y=alt(33 + ox, 22 + oz))
    y = alt(15 + ox, 18 + oz)
    k.caja(15 + ox, y, 18 + oz, 2.2, 0.85, 1.0, madera)
    k.cajas_paquetes(15 + ox, 18 + oz, y + 0.85, 9)
    for bx, bz in ((12.5, 17), (12.5, 18.2), (17.5, 17.4), (17.4, 19.5), (13, 20.5)):
        k.barril(bx + ox, bz + oz, alt(bx + ox, bz + oz), k.rng.choice([(40, 60, 140), (30, 30, 32)]), explosivo=bx < 13)
    fx, fz = 16 + ox, 23 + oz
    y = alt(fx, fz)
    for i in range(6):
        a = i * math.pi / 3
        k.caja(fx + math.cos(a) * 0.7, y, fz + math.sin(a) * 0.7, 0.35, 0.25, 0.35, (90, 90, 90))
    k.fuegos.append(((fx, y + 0.2, fz), 0.8))
    k.luz(fx, y + 1.2, fz, 9.0, (1.4, 0.7, 0.3))
    for bx, bz, largo, yaw in ((0, 4, 3.0, 0.3), (-2, 8, 3.0, 1.2), (22, 2, 3.0, -0.2), (33, 4, 2.5, 0.8)):
        k.costales(bx + ox, bz + oz, alt(bx + ox, bz + oz), largo, yaw)
    tl = (35 + ox, 34 + oz)
    y_tl = k.torre(tl[0], tl[1], alt(*tl))

    # ---- torre de vigilancia en el cerro
    t1, t2 = (TORRE[0] + 4, TORRE[1] + 4), (TORRE[0] - 7, TORRE[1] - 6)
    y_t1 = k.torre(t1[0], t1[1], alt(*t1), 5.5)
    y_t2 = k.torre(t2[0], t2[1], alt(*t2))
    for a in range(0, 360, 45):
        r = math.radians(a)
        px, pz = TORRE[0] + math.cos(r) * 11, TORRE[1] + math.sin(r) * 11
        if a not in (45, 225):
            k.costales(px, pz, alt(px, pz), 3.2, -r + math.pi / 2)
    k.carpa(TORRE[0] - 6, TORRE[1] + 6, alt(TORRE[0] - 6, TORRE[1] + 6), 4, 3, (60, 70, 90))
    y = alt(TORRE[0] + 5, TORRE[1] - 4)
    k.caja(TORRE[0] + 5, y, TORRE[1] - 4, 1.6, 0.8, 0.8, madera)
    k.barril(TORRE[0] + 6.5, TORRE[1] - 4, y, (40, 60, 140), explosivo=True)

    # ---- cabanas
    for (dx, dz, lado) in ((-9, -8, "n"), (8, -9, "n"), (-10, 8, "s"), (9, 9, "s")):
        px, pz = CABS[0] + dx, CABS[1] + dz
        k.cabana(px, pz, 6, 5, lado, alt(px, pz))
    y = alt(*CABS)
    for i in range(6):
        a = i * math.pi / 3
        k.caja(CABS[0] + 3 + math.cos(a) * 0.7, y, CABS[1] + math.sin(a) * 0.7, 0.35, 0.25, 0.35, (90, 90, 90))
    k.fuegos.append(((CABS[0] + 3, y + 0.2, CABS[1]), 0.8))
    k.luz(CABS[0] + 3, y + 1.2, CABS[1], 9.0, (1.4, 0.7, 0.3))
    k.pickup(CABS[0] + 18, CABS[1] + 2, 0.3, (120, 30, 30), y=alt(CABS[0] + 18, CABS[1] + 2))
    k.caja(CABS[0] - 17, alt(CABS[0] - 17, CABS[1]), CABS[1], 1.2, 2.2, 1.2, madera)
    for bx, bz, largo, yaw in ((-3, -15, 3.0, 0.0), (5, 15, 3.0, 0.2), (-16, 3, 3.0, 1.5)):
        k.costales(CABS[0] + bx, CABS[1] + bz, alt(CABS[0] + bx, CABS[1] + bz), largo, yaw)

    # ---- plantio
    for fila in range(16):
        for col in range(26):
            px, pz = PLANT[0] - 13 + col * 1.0, PLANT[1] - 4 + fila * 1.3
            k.deco(px, alt(px, pz) - 0.05, pz, 0.35, 0.55 + k.rng.uniform(0, 0.3), 0.35, (60, 120, 50), var=0.15)
    k.cabana(PLANT[0] - 4, PLANT[1] - 13, 5, 4, "n", alt(PLANT[0] - 4, PLANT[1] - 13))
    tx, tz = PLANT[0] + 8, PLANT[1] - 12
    y = alt(tx, tz)
    for sx in (-0.8, 0.8):
        for sz in (-0.8, 0.8):
            k.caja(tx + sx, y, tz + sz, 0.15, 3.0, 0.15, (90, 70, 50))
    k.caja(tx, y + 3.0, tz, 1.8, 1.6, 1.8, (30, 30, 34))
    k.costales(PLANT[0] + 14, PLANT[1] - 6, alt(PLANT[0] + 14, PLANT[1] - 6), 3.0, 1.4)

    # ---- el vado
    for i in range(14):
        z = VADO[1] - 22 + i * 3.4
        if abs(z - VADO[1]) < 6:
            continue
        x = float(_rio_x(z)) + k.rng.uniform(-3, 3)
        k.roca(x, z, alt(x, z), k.rng.uniform(0.7, 1.8))
    for i in range(-47, 33):
        z = VADO[1] + i * 6.0
        x = float(_rio_x(z))
        x2 = float(_rio_x(z + 6.0))
        if abs(z - VADO[1]) < 5:
            continue
        k.deco((x + x2) / 2, alt(x, z) + 0.05, z + 3, 2.6, 0.08, 6.4, (70, 96, 110), yaw=math.atan2(x2 - x, 6.0),
               var=0.03, emis=0.0)
    k.pickup(VADO[0] + 9, VADO[1] + 6, 2.5, (80, 80, 70), y=alt(VADO[0] + 9, VADO[1] + 6), quemado=True)
    for bx, bz, yaw in ((-7, -4, 0.5), (8, -6, -0.4), (-6, 8, 1.2)):
        k.costales(VADO[0] + bx, VADO[1] + bz, alt(VADO[0] + bx, VADO[1] + bz), 3.0, yaw)

    # ---- base militar
    y = alt(*BM)
    k.plano(BM[0] - 6, BM[1] - 6, BM[0] + 6, BM[1] + 6, y + 0.04, (120, 120, 116))
    k.deco(BM[0] - 2, y + 0.06, BM[1], 0.8, 0.01, 6, (230, 230, 230))
    k.deco(BM[0] + 2, y + 0.06, BM[1], 0.8, 0.01, 6, (230, 230, 230))
    k.deco(BM[0], y + 0.06, BM[1], 3.2, 0.01, 0.8, (230, 230, 230))
    for dz in (-12, 0, 12):
        px, pz = BM[0] - 22, BM[1] + dz
        k.carpa(px, pz, alt(px, pz), 4.5, 6)
    for dx in (-14, -4, 6, 16):
        px, pz = BM[0] + dx, BM[1] - 22
        k.costales(px, pz, alt(px, pz), 6.0, 0.0)
    px, pz = BM[0] - 18, BM[1] + 20
    k.caja(px, alt(px, pz), pz, 0.12, 8, 0.12, (180, 180, 180))
    k.deco(px + 0.8, alt(px, pz) + 6.8, pz, 1.5, 1.0, 0.04, (30, 120, 60))
    for i in range(4):
        px, pz = BM[0] + 20 + (i % 2) * 1.2, BM[1] - 14 + (i // 2) * 1.2
        k.caja(px, alt(px, pz), pz, 1.1, 1.1, 1.1, (90, 96, 64))

    # ---- base narco: el rancho
    yb = alt(BN[0] + 13, BN[1] + 14)
    k.casa(BN[0] + 6, BN[1] + 9, BN[0] + 20, BN[1] + 19, 3.0, (200, 180, 150), "s", y=yb, techo=(140, 70, 50))
    for dx in range(-22, 23, 4):
        px, pz = BN[0] + dx, BN[1] - 22
        k.deco(px, alt(px, pz) - 0.2, pz, 0.15, 1.5, 0.15, (100, 74, 50))
    for dz in range(-22, 23, 4):
        px, pz = BN[0] - 22, BN[1] + dz
        k.deco(px, alt(px, pz) - 0.2, pz, 0.15, 1.5, 0.15, (100, 74, 50))
    tx, tz = BN[0] - 14, BN[1] + 16
    y = alt(tx, tz)
    for sx in (-1, 1):
        for sz in (-1, 1):
            k.caja(tx + sx, y - 0.3, tz + sz, 0.2, 5.3, 0.2, (90, 70, 50))
    k.caja(tx, y + 5, tz, 2.4, 2.0, 2.4, (60, 60, 62))
    for px, pz in ((BN[0] + 2, BN[1] + 22), (BN[0] + 12, BN[1] - 20)):
        for sx in (-2, 2):
            for sz in (-2, 2):
                k.caja(px + sx, alt(px, pz) - 0.3, pz + sz, 0.15, 3.0, 0.15, (100, 74, 50))
        k.deco(px, alt(px, pz) + 2.7, pz, 5.4, 0.4, 5.4, (170, 150, 90))
    k.pickup(BN[0] + 22, BN[1] + 2, 0.2, (230, 230, 230), y=alt(BN[0] + 22, BN[1] + 2))

    # ---- pinos y rocas (fuera de campamentos, caminos y arroyo)
    pts = rng.uniform(-232, 232, (4400, 2))
    dcam = _dist_segs(pts[:, 0], pts[:, 1], segs)[0]
    drio = np.abs(pts[:, 0] - _rio_x(pts[:, 1]))
    dcmp = np.min([np.hypot(pts[:, 0] - px, pts[:, 1] - pz) - r for (px, pz), r in campos], axis=0)
    ok = (dcam > 7) & (drio > 7.5) & (dcmp > 7)
    pts = pts[ok]
    for px, pz in pts[:1500]:
        k.pino(float(px), float(pz), alt(px, pz), float(rng.uniform(7, 13)))
    for px, pz in pts[1500:1800]:
        k.roca(float(px), float(pz), alt(px, pz), float(rng.uniform(0.8, 2.8)))

    yaw_m = math.atan2(LAB[0] - BM[0], LAB[1] - BM[1])
    militares = [(BM[0] + dx, BM[1] + dz, yaw_m) for dx, dz in
                 ((0, 0), (2, -1), (-2, 1), (1.5, 2), (-1.5, -2), (3.5, 1), (-3.5, -1), (0, 3.5), (3, -3))]
    narcos = [(10 + ox, 10 + oz, math.pi, "guardian", None), (22 + ox, 14 + oz, 2.5, "guardian", None),
              (5 + ox, 22 + oz, -2.2, "guardian", None), (26 + ox, 26 + oz, 2.4, "guardian", None),
              (0 + ox, 5 + oz, -2.4, "rondador", None), (20 + ox, 0 + oz, math.pi, "rondador", None),
              (tl[0], tl[1], -2.4, "guardian", y_tl),
              (t1[0], t1[1], -2.4, "guardian", y_t1), (t2[0], t2[1], -2.4, "guardian", y_t2),
              (TORRE[0], TORRE[1] - 4, -2.4, "rondador", None),
              (CABS[0], CABS[1] + 3, math.pi, "guardian", None), (CABS[0] - 4, CABS[1] - 3, -2.0, "rondador", None),
              (PLANT[0] + 2, PLANT[1] - 8, -2.0, "rondador", None), (PLANT[0] - 8, PLANT[1] + 3, -2.4, "guardian", None),
              (VADO[0] + 4, VADO[1] - 3, -2.0, "guardian", None), (VADO[0] - 5, VADO[1] + 4, -2.4, "rondador", None),
              (BN[0] - 5, BN[1] - 5, -2.4, "guardian", None), (BN[0] + 10, BN[1] + 6, -2.4, "guardian", None)]
    puntos = [dict(nombre="Campamento militar", x=BM[0], z=BM[1], radio=18, dueno=0, base=True),
              dict(nombre="El rancho", x=BN[0], z=BN[1], radio=18, dueno=1, base=True),
              dict(nombre="Laboratorio", x=LAB[0], z=LAB[1], radio=18, dueno=1, base=False),
              dict(nombre="Torre de vigilancia", x=TORRE[0], z=TORRE[1], radio=13, dueno=None, base=False),
              dict(nombre="El plantío", x=PLANT[0], z=PLANT[1], radio=16, dueno=None, base=False),
              dict(nombre="Las cabañas", x=CABS[0], z=CABS[1], radio=15, dueno=None, base=False),
              dict(nombre="El vado", x=VADO[0], z=VADO[1], radio=14, dueno=None, base=False)]
    vehiculos = [("humvee", BM[0] + dx, BM[1] + 20, math.pi / 4, 0) for dx in (-16, -8, 0, 8, 16)]
    vehiculos += [("tecnica", BN[0] - 16, BN[1] - 14, -3 * math.pi / 4, 1), ("tecnica", BN[0] - 8, BN[1] - 17, -3 * math.pi / 4, 1),
                  ("tecnica", BN[0], BN[1] - 17, -3 * math.pi / 4, 1), ("suv", BN[0] - 17, BN[1] - 5, -3 * math.pi / 4, 1),
                  ("suv", BN[0] - 17, BN[1] + 4, -3 * math.pi / 4, 1)]
    return Nivel(
        nombre="Asalto en la sierra",
        descripcion="Atardecer. Kilómetros de sierra: laboratorio, plantío, cabañas y un arroyo entre pinos.",
        cajas=k.cajas, limites=(-234.0, 234.0, -234.0, 234.0), terreno=ter, color_terreno=color,
        militares=militares, narcos=narcos,
        cielo=(0.68, 0.66, 0.66), niebla_dens=0.0055,
        sol_dir=_norm((-0.5, -0.42, -0.6)), sol_color=(1.15, 0.92, 0.7), ambiente=(0.36, 0.38, 0.45),
        suelo_color=(0.4, 0.36, 0.25), vista=110.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.0,
        hora=(18, 32, 5), gps="N 25°41'03\"  W 107°02'19\"", sonido="viento",
        centro=LAB, orbita=(60.0, 32.0), grano=0.05, puntos=puntos, vehiculos=vehiculos)


# ====================================================================== nivel 3: ciudad
def nivel_ciudad():
    k = Constructor(33)
    XA, XB, ZA, ZB = -200.0, 200.0, -160.0, 160.0
    k.deco(0, -0.3, 0, 470, 0.3, 390, (58, 58, 61), var=0.0)
    k.plano(XA, -8, XB, 8, 0.0, (46, 46, 50))
    for x in range(-196, 197, 6):
        k.deco(x, 0.008, 0, 3.0, 0.004, 0.18, (220, 210, 140), var=0.0)
    calles_v = [-150, -100, -50, 0, 50, 100, 150]
    for xc in calles_v:
        k.plano(xc - 6, ZA, xc + 6, ZB, 0.003, (50, 50, 54))
    for zc in (-82, 82):
        k.plano(XA, zc - 6, XB, zc + 6, 0.002, (50, 50, 54))
    bxs = [(-200, -156), (-144, -106), (-94, -56), (-44, -6), (6, 44), (56, 94), (106, 144), (156, 200)]
    bzs = [(-160, -88), (-76, -8), (8, 76), (88, 160)]
    acera = (150, 145, 138)
    for bx0, bx1 in bxs:
        for bz0, bz1 in bzs:
            for x, z, sx, sz in (((bx0 + bx1) / 2, bz0 + 1.25, bx1 - bx0, 2.5), ((bx0 + bx1) / 2, bz1 - 1.25, bx1 - bx0, 2.5),
                                 (bx0 + 1.25, (bz0 + bz1) / 2, 2.5, bz1 - bz0 - 5), (bx1 - 1.25, (bz0 + bz1) / 2, 2.5, bz1 - bz0 - 5)):
                k.caja(x, 0, z, sx, 0.15, sz, acera, solida=False, bala=False, vista=False, var=0.0)

    B_MIL, B_NARCO = (-180.0, 0.0), (178.0, 0.0)
    P_CONVOY, P_PLAZA, P_MERCADO, P_GAS, P_ESTAC = (0.0, 5.0), (-25.0, -42.0), (-75.0, 42.0), (75.0, 26.0), (125.0, -43.0)
    reservado = [(-200, -156, -50, 50), (156, 200, -50, 50), (56, 94, 8, 50), (-94, -56, 8, 76), (-44, -6, -76, -8),
                 (106, 144, -76, -8)]
    colores = [(150, 150, 150), (190, 170, 140), (170, 120, 100), (120, 140, 150), (200, 190, 170),
               (140, 160, 120), (210, 160, 120), (110, 110, 120), (180, 180, 190)]
    edificios = []

    def edif(x0, z0, x1, z1, frente, cerca):
        if _choca(reservado, x0, x1, z0, z1):
            return
        alto = k.rng.choice([6, 9, 12, 15, 18, 21] if cerca else [6, 6, 9, 9, 12, 15])
        k.edificio(x0, z0, x1, z1, alto, k.rng.choice(colores), frente)
        edificios.append((x0, x1, z0, z1, alto, frente))

    for bx0, bx1 in bxs:
        for bz0, bz1 in bzs:
            ix0, ix1, iz0, iz1 = bx0 + 2.5, bx1 - 2.5, bz0 + 2.5, bz1 - 2.5
            cerca = bz0 == 8 or bz1 == -8
            for zf, frente in ((iz0, "s"), (iz1, "n")):
                x = ix0
                while x < ix1 - 5:
                    w = min(k.rng.uniform(8, 12), ix1 - x)
                    if ix1 - (x + w) < 6:
                        w = ix1 - x
                    fondo = k.rng.uniform(10, 12)
                    z0, z1 = (zf, zf + fondo) if frente == "s" else (zf - fondo, zf)
                    edif(x, z0, x + w, z1, frente, cerca and ((frente == "s") == (bz0 == 8)))
                    x += w + (3 if k.rng.random() < 0.4 else 0)
            for xf, frente in ((ix0, "o"), (ix1, "e")):
                z = iz0 + 13
                while z < iz1 - 13 - 5:
                    w = min(k.rng.uniform(8, 12), iz1 - 13 - z)
                    fondo = k.rng.uniform(10, 12)
                    x0, x1 = (xf, xf + fondo) if frente == "o" else (xf - fondo, xf)
                    edif(x0, z, x1, z + w, frente, False)
                    z += w + (3 if k.rng.random() < 0.5 else 0)
            # patio interior: contenedores y algun coche
            if not _choca(reservado, bx0, bx1, bz0, bz1):
                cx, cz = (bx0 + bx1) / 2, (bz0 + bz1) / 2
                k.caja(cx + k.rng.uniform(-5, 5), 0, cz + k.rng.uniform(-6, 6), 1.8, 1.3, 1.1, (40, 80, 60))
                if k.rng.random() < 0.6:
                    k.sedan(cx + k.rng.uniform(-4, 4), cz + k.rng.uniform(-8, 8), k.rng.uniform(0, 3),
                            k.rng.choice(colores))

    for i, x in enumerate(range(-180, 181, 30)):
        if i % 2:
            k.poste(x, 9.0, dir_brazo=math.pi)
        else:
            k.poste(x, -9.0, dir_brazo=0.0)
    for x in range(-175, 176, 50):
        k.poste(x, 75.0, dir_brazo=math.pi)
        k.poste(x + 25, -75.0, dir_brazo=0.0)

    # ---- convoy emboscado
    k.camion(-12, 0.5, math.pi / 2)
    k.humvee(0, -1.5, math.pi / 2)
    k.camion(11, 1.0, math.pi / 2)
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
    for x, z, yaw, col in ((-20, 6.6, math.pi / 2, (60, 90, 140)), (18, -6.6, -math.pi / 2, (200, 180, 60)),
                           (-62, -6.6, math.pi / 2, (230, 230, 230)), (65, 6.6, math.pi / 2, (90, 90, 95)),
                           (-120, 6.6, math.pi / 2, (140, 40, 40)), (120, -6.6, -math.pi / 2, (40, 40, 44))):
        k.sedan(x, z, yaw, col)
    for x, z in ((-8, 9.4), (16, -9.4), (-24, -9.4)):
        k.caja(x, 0, z, 2.4, 1.0, 1.4, (120, 95, 60), solida=True)
        k.caja(x, 2.1, z, 2.8, 0.05, 2.0, k.rng.choice([(200, 60, 60), (60, 140, 200), (230, 180, 60)]),
               solida=False, bala=False, vista=True)
        for sx in (-1.3, 1.3):
            k.deco(x + sx, 0, z, 0.06, 2.1, 0.06, (80, 80, 80))
    for bx, bz in ((22, 6), (24, -6), (-24, -6), (-25, 6.5)):
        k.barril(bx, bz, 0, (40, 60, 140), explosivo=True)

    # ---- gasolinera
    k.plano(57, 9, 93, 49, 0.01, (110, 110, 112))
    for px in (66, 84):
        for pz in (21, 31):
            k.caja(px, 0, pz, 0.45, 5.0, 0.45, (230, 230, 230))
    k.losa(63, 18, 87, 34, 5.0, 0.5, (235, 235, 235))
    k.deco(75, 5.0, 17.95, 24, 0.5, 0.06, (40, 140, 60))
    for px in (70, 80):
        k.caja(px, 0, 26, 1.2, 0.2, 5.0, (160, 160, 160))
        for pz in (24.5, 27.5):
            k.caja(px, 0.2, pz, 0.7, 1.5, 0.5, (200, 40, 40))
    k.casa(64, 40, 82, 48, 3.4, (230, 230, 225), "s", entrable=True, divisiones=False, muebles=False)
    k.caja(66, 0, 46.5, 3.0, 1.0, 0.7, (150, 150, 150))
    for bx, bz in ((88, 44), (88.7, 44.6), (88, 45.3), (89.4, 44)):
        k.barril(bx, bz, 0, (40, 60, 140), explosivo=True)
    k.caja(90, 0, 12, 0.4, 9.0, 0.4, (200, 200, 200))
    k.deco(90, 7.0, 12, 3.0, 2.0, 0.3, (40, 140, 60), emis=0.6)

    # ---- mercado
    k.plano(-93, 9, -57, 75, 0.01, (120, 112, 100))
    for px in range(-90, -59, 6):
        for pz in range(14, 72, 7):
            if math.hypot(px - P_MERCADO[0], pz - P_MERCADO[1]) < 7:
                continue
            k.caja(px, 0, pz, 2.4, 1.0, 1.2, (120, 95, 60))
            k.caja(px, 2.1, pz, 2.8, 0.05, 2.2, k.rng.choice([(200, 60, 60), (60, 140, 200), (230, 180, 60), (60, 160, 90)]),
                   solida=False, bala=False, vista=True)
            for sx in (-1.3, 1.3):
                k.deco(px + sx, 0, pz + 0.9, 0.06, 2.1, 0.06, (80, 80, 80))
            for _ in range(3):
                k.deco(px + k.rng.uniform(-1, 1), 1.0, pz + k.rng.uniform(-0.4, 0.4), 0.3, 0.2, 0.3,
                       k.rng.choice([(230, 120, 30), (200, 40, 40), (90, 160, 50), (230, 210, 60)]))

    # ---- plaza
    k.plano(-43, -75, -7, -9, 0.012, (160, 150, 135))
    for i in range(8):
        a = i * math.pi / 4
        k.caja(P_PLAZA[0] + math.cos(a) * 3.6, 0, P_PLAZA[1] + math.sin(a) * 3.6, 0.3, 3.2, 0.3, (220, 220, 210))
    k.deco(P_PLAZA[0], 0, P_PLAZA[1], 8.4, 0.3, 8.4, (190, 180, 160))
    k.caja(P_PLAZA[0], 3.2, P_PLAZA[1], 8.6, 0.3, 8.6, (120, 60, 50))
    k.caja(P_PLAZA[0], 3.5, P_PLAZA[1], 5.0, 0.6, 5.0, (120, 60, 50))
    for i in range(10):
        a = i * math.pi / 5 + 0.3
        k.arbol(P_PLAZA[0] + math.cos(a) * 13, P_PLAZA[1] + math.sin(a) * 13, 0, k.rng.uniform(5, 7))
    for i in range(6):
        a = i * math.pi / 3
        k.caja(P_PLAZA[0] + math.cos(a) * 8.5, 0, P_PLAZA[1] + math.sin(a) * 8.5, 1.8, 0.45, 0.5, (110, 75, 45), yaw=-a)
    k.caja(-25, 0, -20, 2.2, 2.6, 2.2, (170, 165, 155))
    k.deco(-25, 2.6, -20, 0.8, 2.2, 0.6, (70, 90, 70))

    # ---- estacionamiento
    k.plano(107, -75, 143, -9, 0.01, (40, 40, 44))
    for pz in (-20, -30, -56, -66):
        for px in np.arange(110, 141, 3.2):
            k.deco(float(px) - 1.6, 0.015, pz, 0.12, 0.004, 4.6, (220, 220, 220), var=0.0)
            if k.rng.random() < 0.7:
                k.sedan(float(px), pz, 0.0 if pz > -43 else math.pi, k.rng.choice(colores))
    k.caja(108.5, 0, -43, 2.0, 2.5, 2.0, (200, 200, 190))

    # ---- base militar (oeste)
    for zz in (-46, 46):
        for xx in range(-198, -158, 2):
            if abs(xx + 178) > 3:
                k.caja(xx + 1, 0, zz, 1.9, 1.4, 1.1, (140, 128, 96), var=0.05)
    k.carpa(-195, -32, 0, 6, 5)
    k.carpa(-195, 32, 0, 6, 5)
    k.carpa(-165, -34, 0, 5, 4)
    for xx in (-170, -166):
        k.costales(xx, -12, 0, 3.0, 0.0)
        k.costales(xx, 12, 0, 3.0, 0.0)
    k.caja(-198, 0, 0, 0.12, 8.0, 0.12, (180, 180, 180))
    k.deco(-198, 6.8, 0.8, 0.04, 1.0, 1.5, (30, 120, 60))

    # ---- base narco: bodegas (este)
    k.hangar(176, 26, 198, 46, 7.0, (130, 120, 110), abierto="s")
    k.hangar(176, -46, 198, -26, 7.0, (125, 118, 112), abierto="n")
    for x, z, yaw in ((160, -22, 0.4), (160, 22, -0.3)):
        k.pickup(x, z, yaw, (40, 36, 32), quemado=True)
    k.camion(160, 36, 0.0, quemado=True)
    k.fuegos.append(((160.0, 1.5, 36.0), 1.0))
    for i in range(6):
        k.caja(192 + (i % 3) * 1.3, 0, 40 + (i // 3) * 1.3, 1.1, 1.1, 1.1, (120, 95, 60))
    for bx in (196, 196.8):
        k.barril(bx, -40, 0, (40, 60, 140), explosivo=True)

    # ---- borde: edificios altos fuera de los limites
    k.siluetas(XA, XB, ZA, ZB, 4, (70, 68, 74), 12, 40, paso=18)

    militares = [(B_MIL[0] + dx, B_MIL[1] + dz, math.pi / 2) for dx, dz in
                 ((0, 0), (-2, 2), (-2, -2), (-4, 0), (-4, 3.5), (-4, -3.5), (-6, 1.5), (-6, -1.5), (-8, 0))]
    narcos = [(32, -8, -math.pi / 2, "guardian", None), (32.5, 2.5, -math.pi / 2, "guardian", None),
              (39, 7.5, -math.pi / 2, "guardian", None), (-36, 0.5, math.pi / 2, "guardian", None),
              (-35, -6, math.pi / 2, "guardian", None), (0, 24, math.pi, "rondador", None),
              (-75, 30, math.pi, "rondador", None), (-70, 50, math.pi, "guardian", None),
              (75, 34, math.pi, "guardian", None), (70, 20, -math.pi / 2, "rondador", None),
              (125, -40, 0.0, "rondador", None), (115, -48, math.pi / 2, "guardian", None),
              (-25, -36, 0.0, "rondador", None), (178, 10, -math.pi / 2, "guardian", None)]
    candidatos = sorted((e for e in edificios if e[4] >= 9 and e[5] in "sn" and abs(e[2]) < 40),
                        key=lambda e: abs((e[0] + e[1]) / 2))
    usados = {"s": 0, "n": 0}
    for xa, xb, z0, z1, alto, frente in candidatos:
        if usados[frente] >= 3:
            continue
        usados[frente] += 1
        cxb = (xa + xb) / 2
        if frente == "s":
            narcos.append((cxb, z0 + 1.0, math.pi, "guardian", float(alto)))
        else:
            narcos.append((cxb, z1 - 1.0, 0.0, "guardian", float(alto)))
    puntos = [dict(nombre="Base militar", x=B_MIL[0], z=B_MIL[1], radio=18, dueno=0, base=True),
              dict(nombre="Las bodegas", x=B_NARCO[0], z=B_NARCO[1], radio=18, dueno=1, base=True),
              dict(nombre="El convoy", x=P_CONVOY[0], z=P_CONVOY[1], radio=16, dueno=None, base=False),
              dict(nombre="La plaza", x=P_PLAZA[0], z=P_PLAZA[1], radio=15, dueno=None, base=False),
              dict(nombre="El mercado", x=P_MERCADO[0], z=P_MERCADO[1], radio=16, dueno=1, base=False),
              dict(nombre="La gasolinera", x=P_GAS[0], z=P_GAS[1], radio=15, dueno=None, base=False),
              dict(nombre="Estacionamiento", x=P_ESTAC[0], z=P_ESTAC[1], radio=15, dueno=None, base=False)]
    vehiculos = [("humvee", -192, -22, math.pi / 2, 0), ("humvee", -183, -22, math.pi / 2, 0),
                 ("humvee", -174, -22, math.pi / 2, 0), ("humvee", -192, 22, math.pi / 2, 0),
                 ("humvee", -183, 22, math.pi / 2, 0),
                 ("tecnica", 168, 18, -math.pi / 2, 1), ("tecnica", 176, 18, -math.pi / 2, 1),
                 ("tecnica", 184, 18, -math.pi / 2, 1), ("suv", 168, -18, -math.pi / 2, 1),
                 ("suv", 176, -18, -math.pi / 2, 1)]
    return Nivel(
        nombre="Emboscada en la ciudad",
        descripcion="Anochecer. Avenidas, mercado y gasolinera: el convoy quedó atrapado a media ciudad.",
        cajas=k.cajas, limites=(XA, XB, ZA, ZB),
        militares=militares, narcos=narcos,
        cielo=(0.5, 0.38, 0.36), niebla_dens=0.007,
        sol_dir=_norm((0.7, -0.3, 0.3)), sol_color=(1.05, 0.66, 0.42), ambiente=(0.3, 0.28, 0.34),
        suelo_color=(0.23, 0.23, 0.24), vista=85.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.0,
        hora=(19, 6, 48), gps="N 20°40'37\"  W 103°20'52\"", sonido="viento",
        centro=(0.0, 0.0), orbita=(55.0, 30.0), grano=0.08, puntos=puntos, vehiculos=vehiculos)


# ====================================================================== nivel 4: pueblo fronterizo
def nivel_pueblo():
    k = Constructor(44)
    XA, XB, ZA, ZB = -180.0, 180.0, -150.0, 150.0
    k.deco(0, -0.3, 0, 900, 0.3, 800, (196, 170, 128), var=0.0)
    tierra = (176, 150, 112)
    calles_v = [-120, -70, -27, 27, 70, 120]
    calles_h = [-100, -27, 27, 75]
    for xc in calles_v:
        k.plano(xc - 4, ZA, xc + 4, 140, 0.003, tierra)
    for zc in calles_h:
        k.plano(XA, zc - 4, XB, zc + 4, 0.0, tierra)
    k.plano(-4, 79, 4, 145, 0.004, (90, 88, 86))
    k.plano(-4, ZA, 4, -31, 0.004, tierra)
    bxs = [(-180, -124), (-116, -74), (-66, -31), (-23, 23), (31, 66), (74, 116), (124, 180)]
    bzs = [(-150, -104), (-96, -31), (-23, 23), (31, 71), (79, 140)]

    B_MIL, B_NARCO = (0.0, 112.0), (0.0, -125.0)
    P_PLAZA, P_IGLESIA, P_CANTINA, P_PANTEON, P_ARROYO = (0.0, 0.0), (0.5, 37.0), (-52.0, 33.5), (-95.0, 51.0), (95.0, -62.0)
    reservado = [(-23, 23, -23, 23), (-23, 23, 31, 71), (31, 66, -23, 23), (-62, -38, 31, 60), (-116, -74, 31, 71),
                 (-180, 180, -73, -52), (-31, 31, 92, 150), (-46, 46, -150, -103), (-5, 5, 79, 150),
                 (-5, 5, -150, -31)]
    ocupado = []
    colores = [(196, 150, 110), (210, 180, 140), (180, 120, 90), (225, 205, 170), (160, 110, 80), (230, 220, 200),
               (205, 160, 120), (90, 130, 170), (210, 140, 150), (200, 190, 120)]
    altas = []

    def lote(lx0, lx1, f, d, prof, densidad):
        hx0, hx1 = lx0 + 1.0, lx1 - 1.0
        ret = k.rng.uniform(1.0, 3.5)
        fondo = min(prof - ret - 2.0, k.rng.uniform(7.0, 11.0))
        if fondo < 5:
            return
        za, zb = f + d * ret, f + d * (ret + fondo)
        z0, z1 = min(za, zb), max(za, zb)
        if _choca(reservado, lx0, lx1, min(f, z0), max(f, z1)):
            return
        if k.rng.random() > densidad:
            return
        frente = "s" if d > 0 else "n"
        cx = (hx0 + hx1) / 2
        col = k.rng.choice(colores)
        ocupado.append((hx0, hx1, z0, z1))
        if k.rng.random() < 0.1:
            alto = 5.6
            k.casa(hx0, z0, hx1, z1, alto, col, frente, entrable=False, pretil=True)
            altas.append((cx, (z0 + z1) / 2, alto + 0.2))
        else:
            alto = k.rng.uniform(2.7, 3.2)
            k.casa(hx0, z0, hx1, z1, alto, col, frente, entrable=k.rng.random() < 0.55, pretil=True,
                   techo=tuple(int(c * 0.85) for c in col), divisiones=fondo >= 7)
            fz = (z0 if d > 0 else z1) - d * 0.25
            for i in range(int((hx1 - hx0) / 1.6)):
                k.deco(hx0 + 0.8 + i * 1.6, alto - 0.45, fz, 0.18, 0.18, 0.5, (100, 70, 45))
            if k.rng.random() < 0.3:
                k.deco(hx0 + 1.2, alto + 0.2, (z0 + z1) / 2, 1.0, 1.1, 1.0, (30, 30, 32))
        # corral trasero
        if k.rng.random() < 0.35:
            zt = (z1 + 0.3 + 4) if d > 0 else (z0 - 0.3 - 4)
            if not _choca(reservado, hx0, hx1, min(zt, z0), max(zt, z1)) and abs(zt - f) < prof - 0.5:
                k.barda(hx0, zt, hx1, zt, 1.6, col, 0.3, huecos=[(_alin(cx + 2), 1.5)])
        if k.rng.random() < 0.4:
            k.nopal(lx0 + 0.6, f + d * 0.8, 0)

    for bx0, bx1 in bxs:
        for bz0, bz1 in bzs:
            dens = 0.4 if (bx0 <= -124 or bx1 >= 124) else 0.96
            for f, d, prof in _filas(bx0, bx1, bz0, bz1, 1.0, ZA, 140):
                for lx0, lx1 in _lotes(k.rng, bx0 + 1.0, bx1 - 1.0, 8.5, 12.5):
                    lote(lx0, lx1, f, d, prof, dens)

    # ---- plaza y kiosco
    k.plano(-22.5, -22.5, 22.5, 22.5, 0.01, (186, 168, 140))
    k.plano(-3, -22.5, 3, 22.5, 0.014, (160, 140, 118))
    k.plano(-22.5, -3, 22.5, 3, 0.016, (160, 140, 118))
    k.deco(0, 0, 0, 9.5, 0.25, 9.5, (200, 190, 170))
    for i in range(8):
        a = i * math.pi / 4 + math.pi / 8
        k.caja(math.cos(a) * 4.2, 0, math.sin(a) * 4.2, 0.3, 3.4, 0.3, (235, 235, 225))
    k.caja(0, 3.4, 0, 9.6, 0.3, 9.6, (60, 110, 80))
    k.caja(0, 3.7, 0, 6.0, 0.7, 6.0, (60, 110, 80))
    k.deco(0, 4.4, 0, 1.0, 1.2, 1.0, (230, 200, 80))
    for i in range(12):
        a = i * math.pi / 6 + math.pi / 12
        k.arbol(math.cos(a) * 15, math.sin(a) * 15, 0, k.rng.uniform(5.5, 7.5),
                verdes=((60, 100, 50), (72, 110, 56), (52, 92, 46)))
    for i in range(8):
        a = i * math.pi / 4
        k.caja(math.cos(a) * 9, 0, math.sin(a) * 9, 2.0, 0.45, 0.5, (150, 90, 60), yaw=-a + math.pi / 2)
    for x, z in ((-21, -21), (21, -21), (-21, 21), (21, 21)):
        k.poste(x, z, altura=4.0, brazo=0.3, luz=False)

    # ---- iglesia
    k.plano(-22.5, 31.5, 22.5, 43.8, 0.01, (180, 170, 150))
    cant = (215, 195, 160)
    k.muro(-8, 44, 8, 44, 9.0, cant, 0.6, puertas=[(0.5 - 1.5 + 8, 3.0)], alto_puerta=4.0)
    k.muro(-8, 70, 8, 70, 9.0, cant, 0.6)
    k.muro(-8, 44, -8, 70, 9.0, cant, 0.6)
    k.muro(8, 44, 8, 70, 9.0, cant, 0.6, puertas=[(60.5 - 1.0 - 44, 2.0)], alto_puerta=3.0)
    k.losa(-8.4, 43.7, 8.4, 70.3, 9.0, 0.3, (170, 100, 70))
    k.caja(0, 9.0, 44, 12, 2.5, 0.6, cant)
    k.caja(0, 11.5, 44, 6, 1.5, 0.6, cant)
    k.deco(0, 13.0, 44, 0.2, 2.0, 0.2, (60, 50, 40))
    k.deco(0, 14.2, 44, 1.2, 0.2, 0.2, (60, 50, 40))
    for z in (50, 56, 62):
        for x in (-8.35, 8.35):
            k.deco(x, 5.5, z, 0.12, 2.2, 1.0, (80, 120, 170), emis=0.3)
    k.caja(-10.25, 0, 46.25, 4.5, 15.0, 4.5, cant)
    k.caja(-10.25, 15.0, 46.25, 4.7, 0.4, 4.7, (190, 170, 140))
    for sx, sz in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        k.caja(-10.25 + sx * 2.0, 15.4, 46.25 + sz * 2.0, 0.4, 1.0, 0.4, cant, solida=False)
    k.deco(-10.25, 18.5, 46.25, 3.0, 0.4, 3.0, cant)
    k.deco(-10.25, 18.9, 46.25, 1.6, 1.2, 1.6, (190, 150, 80))
    for i in range(9):
        z = 49 + i * 1.8
        k.caja(-4.4, 0, z, 6.2, 0.45, 0.5, (110, 75, 45))
        k.caja(5.0, 0, z, 5.4, 0.45, 0.5, (110, 75, 45))
    k.caja(0.5, 0, 67.5, 3.5, 1.0, 1.2, (230, 225, 210))
    for x in (-0.5, 1.5):
        k.deco(x, 1.0, 67.5, 0.06, 0.3, 0.06, (255, 230, 170), emis=1.0)
    k.luz(0.5, 3.0, 64, 9.0, (1.0, 0.8, 0.5))
    k.barda(-22.5, 31.5, 22.5, 31.5, 0.35, (180, 165, 140), 0.4)

    # ---- presidencia municipal
    k.casa(40, -15, 60, 15, 3.6, (230, 220, 200), "o", entrable=True, pretil=False, techo=(200, 190, 175))
    k.caja(50, 3.8, 0, 20, 3.2, 30, (225, 215, 195))
    for i in range(9):
        k.deco(39.94, 4.8, -12 + i * 3, 0.08, 1.5, 1.2, (40, 50, 60))
    for i in range(11):
        k.caja(36.0, 0, -15 + i * 3, 0.45, 3.4, 0.45, (235, 230, 215))
    k.losa(35.5, -15.5, 40, 15.5, 3.4, 0.25, (200, 190, 175))
    k.caja(50, 7.0, -10, 0.1, 4.0, 0.1, (200, 200, 200))
    for i, col in enumerate(((0, 110, 60), (235, 235, 235), (200, 30, 40))):
        k.deco(50, 10.0, -9.5 + i * 0.6, 0.03, 1.1, 0.6, col)

    # ---- cantina
    k.casa(-60, 38, -44, 50, 3.6, (150, 60, 50), "s", entrable=True, divisiones=False, pretil=True, muebles=False)
    k.deco(-52, 3.0, 37.9, 8, 0.8, 0.1, (230, 200, 60))
    k.caja(-53, 0, 47.6, 9.0, 1.1, 0.7, (90, 60, 40))
    k.caja(-53, 1.1, 49.6, 9.0, 1.6, 0.4, (70, 50, 35), solida=False)
    for tx, tz in ((-57, 41.5), (-49, 41.5), (-57, 44.5), (-49, 44.5)):
        k.caja(tx, 0, tz, 1.0, 0.75, 1.0, (110, 75, 45))
    k.caja(-45, 0, 49, 0.9, 1.6, 0.6, (60, 30, 90))
    k.deco(-45, 0.4, 48.68, 0.7, 1.0, 0.04, (240, 120, 200), emis=1.0)
    k.deco(-52, 0.9, 36.8, 10, 0.1, 0.1, (100, 70, 45))
    k.pickup(-41, 34, 0.1, (60, 80, 120))
    for bx in (-60.5, -61.2):
        k.barril(bx, 36.5, 0, (90, 80, 60), explosivo=False)

    # ---- panteon
    k.plano(-116, 31, -74, 71, 0.01, (170, 150, 118))
    k.barda(-116, 31.5, -74, 31.5, 1.6, (200, 195, 185), 0.3, huecos=[(-94.5, 3.0)])
    k.barda(-116, 70.5, -74, 70.5, 1.6, (200, 195, 185), 0.3, huecos=[(-94.5, 2.0)])
    k.barda(-115.5, 31.5, -115.5, 70.5, 1.6, (200, 195, 185), 0.3, huecos=[(50.5, 2.0)])
    k.barda(-74.5, 31.5, -74.5, 70.5, 1.6, (200, 195, 185), 0.3, huecos=[(50.5, 2.0)])
    for gx in range(-112, -76, 3):
        for gz in range(35, 68, 4):
            if abs(gx + 95) < 4 or abs(gz - 51) < 3:
                continue
            r = k.rng.random()
            if r < 0.1:
                k.caja(gx, 0, gz, 2.0, 2.6, 2.6, (210, 205, 195))
                k.deco(gx, 2.6, gz, 0.15, 0.9, 0.15, (60, 60, 60))
            elif r < 0.85:
                k.caja(gx, 0, gz, 0.9, 0.45, 2.0, (180, 175, 165))
                k.deco(gx, 0.45, gz - 0.9, 0.1, 0.9, 0.1, (120, 90, 60))
                k.deco(gx, 1.0, gz - 0.9, 0.5, 0.1, 0.1, (120, 90, 60))
                if k.rng.random() < 0.4:
                    k.deco(gx, 0.45, gz + 0.3, 0.5, 0.2, 0.4, k.rng.choice([(230, 120, 30), (200, 40, 80)]))
    k.casa(-102, 61, -88, 69, 4.0, (220, 215, 200), "s", entrable=True, divisiones=False, muebles=False)

    # ---- arroyo seco
    k.plano(XA, -71, XB, -54, 0.012, (160, 140, 110))
    k.deco(0, 0, -71.2, 400, 0.35, 0.8, (150, 128, 96))
    k.deco(0, 0, -53.8, 400, 0.35, 0.8, (150, 128, 96))
    for i in range(70):
        x, z = k.rng.uniform(-176, 176), k.rng.uniform(-70, -55)
        if any(abs(x - xc) < 6 for xc in calles_v) or math.hypot(x - P_ARROYO[0], z - P_ARROYO[1]) < 13:
            continue
        if k.rng.random() < 0.6:
            k.roca(x, z, 0, k.rng.uniform(0.5, 1.6))
        else:
            k.deco(x, 0, z, 1.2, 0.6, 1.2, (120, 110, 70), var=0.2)
    for xc in calles_v:
        for sx in (-4.2, 4.2):
            k.deco(xc + sx, 0, -62.5, 0.3, 0.9, 17, (180, 175, 165))
    k.sedan(105, -58, 2.2, (120, 120, 90), quemado=True)

    # ---- garita (base militar, al norte)
    k.plano(-30, 94, 30, 144, 0.01, (120, 120, 118))
    k.barda(XA, 145, XB, 145, 5.5, (120, 82, 60), 0.4)
    for x in range(-178, 179, 2):
        k.deco(x, 5.5, 145, 0.14, 1.2, 0.14, (100, 66, 50))
    for px in (-16, -5, 5, 16):
        for pz in (125, 133):
            k.caja(px, 0, pz, 0.5, 6.0, 0.5, (200, 200, 200))
    k.losa(-18, 123, 18, 135, 6.0, 0.5, (230, 230, 230))
    k.deco(0, 6.0, 122.9, 30, 0.8, 0.08, (40, 70, 120))
    for px in (-10.5, 0.0, 10.5):
        k.caja(px, 0, 129, 2.0, 2.6, 3.0, (210, 210, 205))
        k.caja(px, 0, 135.5, 1.0, 1.0, 6.0, (200, 200, 60))
    k.casa(20, 100, 29, 110, 3.2, (220, 220, 215), "o", entrable=True, divisiones=False)
    k.caja(-28, 0, 100, 0.12, 8, 0.12, (200, 200, 200))
    k.deco(-27.4, 6.8, 100, 1.2, 0.8, 0.03, (30, 120, 60))
    for px in (-26, -20, 14, 26):
        k.costales(px, 95.0, 0, 3.4, 0.0)

    # ---- el yonke (base narco, al sur)
    lam = (130, 110, 90)
    k.plano(-45, -149, 45, -104, 0.01, (150, 130, 100))
    k.barda(-45, -104, 45, -104, 2.6, lam, 0.15, huecos=[(0.5, 10.0), (-30.5, 3.0), (30.5, 3.0)])
    k.barda(-45, -149, -45, -104, 2.6, lam, 0.15)
    k.barda(45, -149, 45, -104, 2.6, lam, 0.15, huecos=[(-120.5, 3.0)])
    for i in range(7):
        z = -146 + i * 6
        if i % 2:
            k.sedan(-41, z, 0.0, (0, 0, 0), quemado=True)
            k.sedan(41, z, 0.0, (0, 0, 0), quemado=True)
            k.sedan(41, z + 0.2, 0.1, (0, 0, 0), y=1.2, quemado=True)
        else:
            k.pickup(-41, z, 0.05, (0, 0, 0), quemado=True)
    for x in range(-36, 37, 8):
        if abs(x) > 10:
            k.sedan(x, -146.5, math.pi / 2, (0, 0, 0), quemado=True)
    k.casa(22, -146, 34, -138, 3.0, (150, 140, 120), "n", entrable=True, divisiones=False)
    for i in range(8):
        k.deco(-36 + k.rng.uniform(-1, 1), i * 0.3, -140 + k.rng.uniform(-1, 1), 0.9, 0.3, 0.9, (25, 25, 25))
    for bx in (-33, -32.3, -33, -31.6):
        k.barril(bx, -134 + (bx + 33) * 2, 0, (60, 70, 120), explosivo=True)
    k.caja(28, 0, -132, 0.6, 9.0, 0.6, (200, 160, 40))
    k.deco(24, 9.0, -132, 8.0, 0.6, 0.6, (200, 160, 40))

    # ---- desierto: cactus, nopales y rocas
    calles_r = [(xc - 4.5, xc + 4.5, ZA, 140) for xc in calles_v] + [(XA, XB, zc - 4.5, zc + 4.5) for zc in calles_h]
    evitar = reservado[:5] + reservado[6:] + calles_r
    puestos = 0
    for _ in range(1400):
        x, z = k.rng.uniform(-177, 177), k.rng.uniform(-147, 140)
        if _choca(ocupado, x - 1.5, x + 1.5, z - 1.5, z + 1.5) or _choca(evitar, x - 1, x + 1, z - 1, z + 1):
            continue
        r = k.rng.random()
        if r < 0.5:
            k.cactus(x, z, 0, k.rng.uniform(1.8, 4.2))
        elif r < 0.8:
            k.nopal(x, z, 0)
        else:
            k.roca(x, z, 0, k.rng.uniform(0.5, 1.5))
        puestos += 1
        if puestos >= 520:
            break
    # cerca de alambre en los bordes y cerros lejanos
    for x in range(-178, 179, 4):
        k.deco(x, 0, ZA + 0.5, 0.12, 1.4, 0.12, (100, 80, 60))
    for z in range(-148, 145, 4):
        k.deco(XA + 0.5, 0, z, 0.12, 1.4, 0.12, (100, 80, 60))
        k.deco(XB - 0.5, 0, z, 0.12, 1.4, 0.12, (100, 80, 60))
    for yy in (0.5, 1.0, 1.3):
        k.deco(0, yy, ZA + 0.5, 360, 0.02, 0.02, (80, 80, 80))
        k.deco(XA + 0.5, yy, 0, 0.02, 0.02, 300, (80, 80, 80))
        k.deco(XB - 0.5, yy, 0, 0.02, 0.02, 300, (80, 80, 80))
    k.siluetas(XA - 40, XB + 40, ZA - 40, ZB + 40, 40, (176, 128, 92), 8, 22, paso=70, prof=(40, 80), giro=0.5)
    k.siluetas(XA - 90, XB + 90, ZA - 90, ZB + 90, 40, (150, 112, 90), 20, 40, paso=55, prof=(30, 50), giro=0.4)

    militares = [(B_MIL[0] + dx, B_MIL[1] + dz, math.pi) for dx, dz in
                 ((0, 0), (-2, 2), (2, 2), (-4, 0), (4, 0), (-2, -2), (2, -2), (0, 4), (-6, 2))]
    narcos = [(0, -8, 0.0, "rondador", None), (11, 3, math.pi, "guardian", None),
              (-12, 36, math.pi, "rondador", None), (2, 60, math.pi, "guardian", None),
              (-10.25, 46.25, math.pi, "guardian", 15.4),
              (-52, 44, math.pi, "guardian", None), (-56, 32, math.pi, "rondador", None),
              (-46, 41, math.pi, "guardian", None),
              (-95, 45, math.pi, "rondador", None), (-95, 64, math.pi, "guardian", None),
              (95, -66, math.pi, "rondador", None), (86, -60, -math.pi / 2, "guardian", None),
              (50, 0, -math.pi / 2, "guardian", 7.0), (45, -10, -math.pi / 2, "rondador", None),
              (0, -118, 0.0, "guardian", None), (-10, -132, 0.0, "rondador", None), (26, -134, 0.0, "guardian", None)]
    for cx, cz, y in sorted(altas, key=lambda a: math.hypot(a[0], a[1]))[:2]:
        narcos.append((cx, cz, math.atan2(-cx, -cz), "guardian", y))
    puntos = [dict(nombre="La garita", x=B_MIL[0], z=B_MIL[1], radio=18, dueno=0, base=True),
              dict(nombre="El yonke", x=B_NARCO[0], z=B_NARCO[1], radio=18, dueno=1, base=True),
              dict(nombre="La plaza", x=P_PLAZA[0], z=P_PLAZA[1], radio=16, dueno=None, base=False),
              dict(nombre="La iglesia", x=P_IGLESIA[0], z=P_IGLESIA[1], radio=13, dueno=None, base=False),
              dict(nombre="La cantina", x=P_CANTINA[0], z=P_CANTINA[1], radio=13, dueno=1, base=False),
              dict(nombre="El panteón", x=P_PANTEON[0], z=P_PANTEON[1], radio=16, dueno=None, base=False),
              dict(nombre="Arroyo seco", x=P_ARROYO[0], z=P_ARROYO[1], radio=15, dueno=None, base=False)]
    vehiculos = [("humvee", -24, 103, math.pi, 0), ("humvee", -24, 111, math.pi, 0), ("humvee", -24, 119, math.pi, 0),
                 ("humvee", 25, 119, math.pi, 0), ("humvee", 25, 127, math.pi, 0),
                 ("tecnica", -32, -112, 0.0, 1), ("tecnica", -32, -120, 0.0, 1), ("tecnica", -32, -128, 0.0, 1),
                 ("suv", 32, -112, 0.0, 1), ("suv", 32, -120, 0.0, 1)]
    return Nivel(
        nombre="Pueblo fronterizo",
        descripcion="Tarde. Un pueblo del desierto pegado al muro; de la garita a la plaza, casa por casa.",
        cajas=k.cajas, limites=(XA, XB, ZA, 144.5),
        militares=militares, narcos=narcos,
        cielo=(0.62, 0.72, 0.85), niebla_dens=0.004,
        sol_dir=_norm((0.55, -0.6, -0.35)), sol_color=(1.35, 1.18, 0.95), ambiente=(0.46, 0.44, 0.44),
        suelo_color=(0.62, 0.52, 0.38), vista=115.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.0,
        hora=(16, 20, 41), gps="N 31°19'48\"  W 110°56'27\"", sonido="viento",
        centro=(0.0, 20.0), orbita=(60.0, 32.0), grano=0.04, puntos=puntos, vehiculos=vehiculos)


# ====================================================================== nivel 5: pista clandestina
def nivel_pista():
    k = Constructor(55)
    x0, z0, celda = -215.0, -185.0, 3.5
    nx, nz = 123, 106
    X, Z = np.meshgrid(x0 + np.arange(nx + 1) * celda, z0 + np.arange(nz + 1) * celda)
    BM, BN = (-182.0, -20.0), (178.0, 52.0)
    HANG, AVION, COMB, PLANT, CERRO = (-48.0, -36.0), (44.0, -20.0), (10.0, -72.0), (-80.0, 92.0), (120.0, 110.0)
    H = (4 * np.sin(X * 0.017 + 0.3) * np.cos(Z * 0.021) + 2.5 * np.sin(X * 0.043 + Z * 0.037 + 1)
         + 0.8 * np.sin(X * 0.13) * np.cos(Z * 0.11))
    H = H + 26 * np.exp(-((X - CERRO[0]) ** 2 + (Z - CERRO[1]) ** 2) / (2 * 40 ** 2))
    H = H + 10 * np.exp(-((X + 150) ** 2 + (Z - 120) ** 2) / (2 * 35 ** 2))
    borde = np.maximum(np.abs(X) - 190, np.abs(Z) - 160)
    H = H + np.clip(borde, 0, None) * 0.9
    hs = float(np.median(H[(np.abs(Z + 20) < 9) & (np.abs(X) < 140)]))
    dpista = np.maximum(np.maximum(np.abs(X) - 150, np.abs(Z + 20) - 10), 0)
    H = hs + (H - hs) * _suave(dpista / 18)
    for (cx, cz), r, h in ((BM, 26, hs), (HANG, 22, hs), (BN, 26, None), (PLANT, 24, None), (COMB, 16, None),
                           (CERRO, 12, None)):
        H = _aplanar(H, X, Z, cx, cz, r, 14, _altura_en(H, x0, z0, celda, cx, cz) if h is None else h)
    caminos = [[(150, -20), (165, 10), BN], [HANG, (-75, 0), PLANT], [BN, (150, 95), CERRO],
               [COMB, (5, -29)], [PLANT, (20, 80), CERRO], [BM, (-150, -80), (-60, -90), COMB]]
    segs = _segmentos(caminos)
    H = _caminos(H, X, Z, x0, z0, celda, segs)
    ter = Terreno(x0, z0, celda, H)
    alt = ter.altura
    rng = np.random.default_rng(9)
    claros = [(BM, 26), (HANG, 22), (BN, 26), (PLANT, 22), (COMB, 16), (CERRO, 12)]

    def color(cx, cz, h, ny):
        selva = np.array((70, 104, 52)) / 255
        pasto = np.array((112, 128, 66)) / 255
        tierra = np.array((140, 104, 70)) / 255
        pista = np.array((158, 128, 92)) / 255
        roca = np.array((110, 104, 92)) / 255
        t = np.clip((h - hs - 2) / 20, 0, 1)[:, None]
        col = selva * (1 - t) + pasto * t
        dc = np.min([np.hypot(cx - px, cz - pz) - r for (px, pz), r in claros], axis=0)[:, None]
        col = np.where(dc < 2, tierra, col)
        col = np.where((_dist_segs(cx, cz, segs)[0] < 3.2)[:, None], tierra, col)
        dp = np.maximum(np.abs(cx) - 145, np.abs(cz + 20) - 9)[:, None]
        col = np.where(dp < 0, pista, col)
        col = np.where(((dp >= 0) & (dp < 6)), (pasto + tierra) / 2, col)
        col = np.where((ny < 0.8)[:, None], roca, col)
        return col * rng.uniform(0.9, 1.08, (len(cx), 1))

    # ---- pista: marcas y manga de viento
    for x in range(-130, 131, 12):
        k.deco(x, hs + 0.02, -20, 5.0, 0.02, 0.5, (225, 220, 205), var=0.0)
    for sx in (-1, 1):
        for i in range(6):
            k.deco(sx * 140, hs + 0.02, -27 + i * 2.8, 4.0, 0.02, 1.0, (225, 220, 205), var=0.0)
    for x in range(-140, 141, 20):
        for zz in (-29.5, -10.5):
            k.deco(x, hs, zz, 0.5, 0.35, 0.5, (230, 230, 230))
    k.caja(10, hs, -33, 0.12, 5.0, 0.12, (200, 200, 200))
    k.deco(10.9, hs + 4.4, -33, 1.6, 0.5, 0.5, (240, 120, 30))

    # ---- la avioneta y la descarga
    k.avioneta(AVION[0] + 12, AVION[1], math.pi / 2, y=hs)
    k.pickup(AVION[0] + 11, AVION[1] - 7, math.pi / 2, (230, 230, 230), y=hs)
    for i in range(3):
        px = AVION[0] + 4 + i * 1.6
        k.caja(px, hs, AVION[1] - 6.5, 1.2, 0.8, 1.0, (110, 80, 50))
        k.cajas_paquetes(px, AVION[1] - 6.5, hs + 0.8, 6)
    for bx in (0, 0.7, 1.4):
        k.barril(AVION[0] + 18 + bx, AVION[1] + 6, hs, (40, 60, 140), explosivo=True)

    # ---- hangares
    k.plano(-74, -40, -22, -30, hs + 0.02, (120, 118, 110))
    k.hangar(-70, -62, -50, -40, 6.5, (140, 140, 132), abierto="n", y=hs)
    k.hangar(-44, -60, -26, -42, 6.0, (130, 128, 120), abierto="n", y=hs)
    k.avioneta(-60, -52, 0.0, y=hs, color=(200, 60, 50), franja=(240, 240, 240))
    for i in range(8):
        k.caja(-41 + (i % 4) * 1.3, hs, -57.5 + (i // 4) * 1.3, 1.1, 1.1, 1.1, (120, 95, 60))
    k.caja(-29, hs, -57, 2.2, 0.85, 1.0, (110, 75, 45))
    k.cajas_paquetes(-29, -57, hs + 0.85, 9)
    for i in range(5):
        k.barril(-68 + i * 0.7, -61, hs, (40, 60, 140), explosivo=i % 2 == 0)
    k.luz(-60, hs + 5.5, -50, 12.0, (1.1, 1.0, 0.8))

    # ---- combustible
    y = alt(*COMB)
    for sx in (-3, 3):
        k.caja(COMB[0] + sx, y - 0.3, COMB[1] - 9, 0.6, 1.3, 2.6, (120, 120, 120))
    k.caja(COMB[0], y + 1.0, COMB[1] - 9, 9.0, 2.6, 2.6, (230, 230, 225))
    k.deco(COMB[0], y + 2.2, COMB[1] - 7.68, 4.0, 0.4, 0.04, (200, 40, 40))
    for i in range(30):
        fila, col = divmod(i, 10)
        px, pz = COMB[0] - 7 + col * 0.75, COMB[1] + 7 + fila * 0.75
        k.barril(px, pz, alt(px, pz), (40, 60, 140), explosivo=k.rng.random() < 0.65)
    k.caja(COMB[0] + 8, y, COMB[1] + 3, 0.8, 1.8, 0.6, (200, 180, 40))
    k.costales(COMB[0] - 12, COMB[1], y, 3.0, 1.57)
    k.costales(COMB[0] + 12, COMB[1] - 2, y, 3.0, 1.57)

    # ---- plantio
    for fila in range(16):
        for col in range(28):
            px, pz = PLANT[0] - 14 + col * 1.0, PLANT[1] - 4 + fila * 1.3
            k.deco(px, alt(px, pz) - 0.05, pz, 0.35, 0.6 + k.rng.uniform(0, 0.3), 0.35, (64, 126, 52), var=0.15)
    k.cabana(PLANT[0] + 4, PLANT[1] - 13, 6, 4, "n", alt(PLANT[0] + 4, PLANT[1] - 13))
    tx, tz = PLANT[0] - 10, PLANT[1] - 12
    yy = alt(tx, tz)
    for sx in (-0.8, 0.8):
        for sz in (-0.8, 0.8):
            k.caja(tx + sx, yy, tz + sz, 0.15, 3.0, 0.15, (90, 70, 50))
    k.caja(tx, yy + 3.0, tz, 1.8, 1.6, 1.8, (30, 30, 34))

    # ---- el cerro
    y_c = k.torre(CERRO[0] + 5, CERRO[1] + 5, alt(CERRO[0] + 5, CERRO[1] + 5), 5.0)
    for a in range(0, 360, 60):
        r = math.radians(a + 30)
        px, pz = CERRO[0] + math.cos(r) * 9, CERRO[1] + math.sin(r) * 9
        k.costales(px, pz, alt(px, pz), 3.0, -r + math.pi / 2)
    k.caja(CERRO[0] - 3, alt(CERRO[0] - 3, CERRO[1] - 4), CERRO[1] - 4, 0.1, 6.0, 0.1, (60, 60, 60))

    # ---- base militar
    y = alt(*BM)
    for dz in (-12, 0, 12):
        k.carpa(BM[0] - 20, BM[1] + dz, y, 4.5, 6)
    for dx in (-12, 0, 12):
        k.costales(BM[0] + dx, BM[1] + 22, alt(BM[0] + dx, BM[1] + 22), 6.0, 0.0)
    k.caja(BM[0] - 16, y, BM[1] - 18, 0.12, 8, 0.12, (180, 180, 180))
    k.deco(BM[0] - 15.2, y + 6.8, BM[1] - 18, 1.5, 1.0, 0.04, (30, 120, 60))
    for i in range(4):
        k.caja(BM[0] - 14 + (i % 2) * 1.2, y, BM[1] + 16 + (i // 2) * 1.2, 1.1, 1.1, 1.1, (90, 96, 64))

    # ---- base narco: el rancho
    yb = alt(BN[0] + 8, BN[1] + 26)
    k.casa(BN[0] - 2, BN[1] + 20, BN[0] + 16, BN[1] + 31, 3.2, (225, 215, 190), "s", y=yb, techo=(150, 70, 50))
    for px in (BN[0] - 1.5, BN[0] + 5.5, BN[0] + 15.5):
        k.caja(px, yb, BN[1] + 17.5, 0.25, 2.9, 0.25, (100, 74, 50))
    k.deco(BN[0] + 7, yb + 2.9, BN[1] + 18.5, 18.5, 0.15, 3.4, (150, 70, 50))
    for dx in range(-22, 23, 4):
        px, pz = BN[0] + dx, BN[1] - 22
        k.deco(px, alt(px, pz) - 0.2, pz, 0.15, 1.5, 0.15, (100, 74, 50))
    tx, tz = BN[0] + 22, BN[1] + 14
    y = alt(tx, tz)
    for sx in (-1, 1):
        for sz in (-1, 1):
            k.caja(tx + sx, y - 0.3, tz + sz, 0.2, 5.3, 0.2, (90, 70, 50))
    k.caja(tx, y + 5, tz, 2.4, 2.0, 2.4, (60, 60, 62))
    for px, pz in ((BN[0] + 22, BN[1] - 6), (BN[0] - 20, BN[1] + 20), (BN[0] - 22, BN[1] + 8)):
        k.palmera(px, pz, alt(px, pz), k.rng.uniform(6, 8))
    k.pickup(BN[0] + 20, BN[1] + 2, 0.2, (40, 40, 45), y=alt(BN[0] + 20, BN[1] + 2))

    # ---- selva: mas densa en las orillas
    pts = rng.uniform((-208, -178), (208, 178), (7000, 2))
    px, pz = pts[:, 0], pts[:, 1]
    dcam = _dist_segs(px, pz, segs)[0]
    dcl = np.min([np.hypot(px - cx, pz - cz) - r for (cx, cz), r in claros], axis=0)
    dp = np.maximum(np.abs(px) - 150, np.abs(pz + 20) - 10)
    orilla = np.clip(1 - np.minimum(208 - np.abs(px), 178 - np.abs(pz)) / 45, 0, 1)
    ok = (dcam > 6) & (dcl > 8) & (dp > 12) & (rng.random(len(px)) < 0.5 + 0.5 * orilla)
    ok &= np.hypot(px - AVION[0], pz - AVION[1]) > 20
    pts = pts[ok]
    for x, z in pts[:1800]:
        x, z = float(x), float(z)
        if k.rng.random() < 0.12:
            k.palmera(x, z, alt(x, z), k.rng.uniform(6, 10))
        else:
            k.arbol(x, z, alt(x, z), k.rng.uniform(7, 13))
    for x, z in pts[1800:2000]:
        k.roca(float(x), float(z), alt(x, z), float(rng.uniform(0.6, 2.0)))

    militares = [(BM[0] + dx, BM[1] + dz, math.pi / 2) for dx, dz in
                 ((0, 0), (-2, 2), (-2, -2), (-4, 0), (-4, 3.5), (-4, -3.5), (-6, 1.5), (-6, -1.5), (-8, 0))]
    narcos = [(HANG[0] - 4, HANG[1] + 2, math.pi, "guardian", None), (HANG[0] + 14, HANG[1] - 10, math.pi, "guardian", None),
              (HANG[0] - 18, HANG[1] - 10, math.pi, "rondador", None),
              (AVION[0] + 2, AVION[1] - 4, -math.pi / 2, "guardian", None), (AVION[0] + 20, AVION[1] + 3, -math.pi / 2, "rondador", None),
              (COMB[0] - 3, COMB[1] + 3, math.pi, "guardian", None), (COMB[0] + 6, COMB[1] - 4, math.pi, "rondador", None),
              (PLANT[0] + 3, PLANT[1] - 9, -2.0, "rondador", None), (PLANT[0] - 6, PLANT[1] + 8, -2.4, "guardian", None),
              (CERRO[0] + 5, CERRO[1] + 5, -2.4, "guardian", y_c), (CERRO[0] - 2, CERRO[1] + 2, -2.4, "rondador", None),
              (BN[0] - 4, BN[1] + 4, -math.pi / 2, "guardian", None), (BN[0] + 6, BN[1] + 14, -math.pi / 2, "guardian", None),
              (BN[0] + 8, BN[1] + 26, math.pi, "guardian", None), (0, -20, -math.pi / 2, "rondador", None),
              (-100, -20, -math.pi / 2, "rondador", None)]
    puntos = [dict(nombre="Campamento militar", x=BM[0], z=BM[1], radio=18, dueno=0, base=True),
              dict(nombre="El rancho", x=BN[0], z=BN[1], radio=18, dueno=1, base=True),
              dict(nombre="Los hangares", x=HANG[0], z=HANG[1] + 4, radio=16, dueno=1, base=False),
              dict(nombre="La avioneta", x=AVION[0], z=AVION[1], radio=16, dueno=None, base=False),
              dict(nombre="Combustible", x=COMB[0], z=COMB[1], radio=14, dueno=None, base=False),
              dict(nombre="El plantío", x=PLANT[0], z=PLANT[1], radio=16, dueno=None, base=False),
              dict(nombre="El cerro", x=CERRO[0], z=CERRO[1], radio=13, dueno=None, base=False)]
    vehiculos = [("humvee", BM[0] + dx, BM[1] - 20, math.pi / 2, 0) for dx in (-12, -4, 4, 12)]
    vehiculos += [("humvee", BM[0] + 12, BM[1] + 14, math.pi / 2, 0)]
    vehiculos += [("tecnica", BN[0] - 16, BN[1] + dz, -math.pi / 2, 1) for dz in (-14, -6, 2, 10)]
    vehiculos += [("suv", BN[0] + 8, BN[1] - 16, -math.pi / 2, 1)]
    return Nivel(
        nombre="Pista clandestina",
        descripcion="Amanecer. Una pista de tierra en plena selva: hangares, combustible y una avioneta cargada.",
        cajas=k.cajas, limites=(-210.0, 210.0, -180.0, 180.0), terreno=ter, color_terreno=color,
        militares=militares, narcos=narcos,
        cielo=(0.74, 0.64, 0.58), niebla_dens=0.0075,
        sol_dir=_norm((-0.85, -0.28, 0.25)), sol_color=(1.2, 0.86, 0.62), ambiente=(0.38, 0.38, 0.42),
        suelo_color=(0.36, 0.34, 0.22), vista=100.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.0,
        hora=(6, 48, 12), gps="N 18°02'51\"  W 101°47'09\"", sonido="grillos",
        centro=AVION, orbita=(60.0, 30.0), grano=0.06, puntos=puntos, vehiculos=vehiculos)


NIVELES = [nivel_casa, nivel_sierra, nivel_ciudad, nivel_pueblo, nivel_pista]
