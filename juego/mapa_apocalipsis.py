"""Modo apocalipsis (mundo abierto): San Judas del Valle, ciudad mediana ficticia tras el brote.

Rejilla de navegacion de 1.5 m con limites +-320.25: los centros de celda caen en multiplos de 1.5,
asi que TODOS los muros de edificios entrables estan sobre multiplos de 1.5 (bloquean la nav) y las
puertas (>= 2.3 m) estan centradas en multiplos de 1.5 (dejan pasar una celda).

Nivel.apocalipsis = dict(inicio, lugares, contenedores, camas, vehiculos, zonas, hordas, secretos, rescate).
"""
import math

from .niveles import Constructor, Nivel, _norm

PI = math.pi
G = 1.5
LIM = 320.25
CALLES = [-240 + 60 * i for i in range(9)]       # ejes de calle (x y z)
BORDE_CALLE = 252.0                               # las calles de la cuadricula llegan hasta aqui

# ====================================================================== fuente de pixeles (sin acentos)
_FUENTE = {
    "A": ("111", "101", "111", "101", "101"), "B": ("110", "101", "110", "101", "110"),
    "C": ("111", "100", "100", "100", "111"), "D": ("110", "101", "101", "101", "110"),
    "E": ("111", "100", "110", "100", "111"), "F": ("111", "100", "110", "100", "100"),
    "G": ("111", "100", "101", "101", "111"), "H": ("101", "101", "111", "101", "101"),
    "I": ("111", "010", "010", "010", "111"), "J": ("001", "001", "001", "101", "111"),
    "K": ("101", "101", "110", "101", "101"), "L": ("100", "100", "100", "100", "111"),
    "M": ("101", "111", "111", "101", "101"), "N": ("111", "101", "101", "101", "101"),
    "O": ("111", "101", "101", "101", "111"), "P": ("111", "101", "111", "100", "100"),
    "Q": ("111", "101", "101", "111", "001"), "R": ("110", "101", "110", "101", "101"),
    "S": ("111", "100", "111", "001", "111"), "T": ("111", "010", "010", "010", "010"),
    "U": ("101", "101", "101", "101", "111"), "V": ("101", "101", "101", "101", "010"),
    "W": ("101", "101", "111", "111", "101"), "X": ("101", "101", "010", "101", "101"),
    "Y": ("101", "101", "010", "010", "010"), "Z": ("111", "001", "010", "100", "111"),
    "0": ("111", "101", "101", "101", "111"), "1": ("010", "110", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"), "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"), "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"), "7": ("111", "001", "010", "010", "010"),
    "8": ("111", "101", "111", "101", "111"), "9": ("111", "101", "111", "001", "111"),
    "-": ("000", "000", "111", "000", "000"), ".": ("000", "000", "000", "000", "010"),
    "!": ("010", "010", "010", "000", "010"), "+": ("000", "010", "111", "010", "000"),
    " ": ("000", "000", "000", "000", "000"),
}


def _letrero(k, texto, x, y, z, yaw, paso=0.12, col=(240, 236, 220), emis=0.0, fondo=None, sep=0.05):
    """Texto de pixeles en un plano vertical que mira hacia `yaw`. (x, y, z) = centro inferior."""
    fx, fz = math.sin(yaw), math.cos(yaw)
    rx, rz = math.cos(yaw), -math.sin(yaw)
    ancho = len(texto) * 4 * paso - paso
    if fondo is not None:
        k.deco(x, y - paso * 1.5, z, ancho + paso * 3, paso * 8, 0.06, fondo, yaw=yaw, var=0.03)
    for i, ch in enumerate(texto.upper()):
        filas = _FUENTE.get(ch, _FUENTE[" "])
        for fr, fila in enumerate(filas):
            c = 0
            while c < 3:
                if fila[c] != "1":
                    c += 1
                    continue
                c1 = c
                while c1 < 3 and fila[c1] == "1":
                    c1 += 1
                u = -ancho / 2 + (i * 4 + (c + c1) / 2) * paso
                yy = y + (4 - fr) * paso
                k.deco(x + rx * u + fx * sep, yy, z + rz * u + fz * sep, (c1 - c) * paso * 0.96, paso * 0.92, 0.04,
                       col, yaw=yaw, var=0.0, emis=emis)
                c = c1


def _al(v):
    return abs(v / G - round(v / G)) < 1e-6


def _snap(v):
    return math.floor(v / G + 0.5) * G


# ====================================================================== paletas
COL_CASA = [(214, 160, 120), (222, 196, 140), (170, 190, 170), (200, 120, 100), (190, 170, 200), (230, 220, 190),
            (160, 150, 140), (200, 190, 120), (150, 170, 190), (180, 180, 175), (210, 140, 150), (120, 150, 130),
            (226, 176, 96), (140, 160, 120), (205, 205, 195)]
COL_COMERCIO = [(220, 214, 200), (200, 190, 170), (180, 196, 200), (226, 210, 160), (196, 170, 150)]
TECHOS = [(112, 106, 100), (138, 128, 118), (96, 92, 90), (150, 96, 76), (124, 120, 112)]
PISOS = [(158, 148, 128), (140, 118, 98), (170, 164, 154), (126, 116, 104), (150, 120, 110)]
COL_AUTOS = [(150, 150, 150), (190, 170, 140), (120, 30, 30), (40, 60, 110), (220, 220, 220), (30, 30, 34),
             (90, 110, 80), (200, 180, 60), (110, 70, 50), (70, 90, 120)]
MADERA = (112, 80, 54)

# tipo de contenedor -> (ancho, fondo, alto, color, altura de la base)
DIM = {
    "refri": (0.8, 0.7, 1.85, (226, 226, 220), 0.0),
    "alacena": (1.4, 0.5, 1.9, (150, 105, 65), 0.0),
    "armario": (1.4, 0.6, 2.0, (105, 72, 48), 0.0),
    "cajon": (1.1, 0.5, 0.9, (128, 90, 58), 0.0),
    "estante": (2.3, 0.5, 2.0, (150, 152, 158), 0.0),
    "mostrador": (2.4, 0.7, 1.0, (172, 150, 118), 0.0),
    "caja": (1.0, 0.9, 0.85, (122, 100, 62), 0.0),
    "botiquin": (0.6, 0.2, 0.7, (236, 236, 236), 1.15),
    "casillero": (0.9, 0.5, 1.9, (88, 104, 120), 0.0),
    "armero": (1.2, 0.45, 1.9, (70, 78, 62), 0.0),
    "escritorio": (1.4, 0.7, 0.76, (130, 100, 70), 0.0),
}
PRODUCTOS = [(200, 60, 50), (230, 190, 60), (60, 120, 190), (80, 160, 80), (230, 230, 225), (200, 120, 50),
             (150, 70, 150)]


class Marco:
    """Sistema local de un lote: u a lo largo de la fachada, v hacia adentro desde la fachada.
    frente = lado del rectangulo (x0, z0, x1, z1) donde esta la fachada: s (z0), n (z1), o (x0), e (x1)."""

    def __init__(self, x0, z0, x1, z1, frente, espejo=False):
        self.r = (x0, z0, x1, z1)
        self.f = frente
        self.e = espejo
        self.W = (x1 - x0) if frente in "sn" else (z1 - z0)
        self.D = (z1 - z0) if frente in "sn" else (x1 - x0)

    def p(self, u, v):
        if self.e:
            u = self.W - u
        x0, z0, x1, z1 = self.r
        f = self.f
        if f == "s":
            return x0 + u, z0 + v
        if f == "n":
            return x1 - u, z1 - v
        if f == "o":
            return x0 + v, z1 - u
        return x1 - v, z0 + u

    def d(self, du, dv):
        if self.e:
            du = -du
        f = self.f
        if f == "s":
            return du, dv
        if f == "n":
            return -du, -dv
        if f == "o":
            return dv, -du
        return -dv, du

    def yaw(self, du, dv):
        dx, dz = self.d(du, dv)
        return math.atan2(dx, dz)

    def rect(self, u0, v0, u1, v1):
        ax, az = self.p(u0, v0)
        bx, bz = self.p(u1, v1)
        return min(ax, bx), min(az, bz), max(ax, bx), max(az, bz)

    def sub(self, u0, v0, u1, v1):
        """Marco de un sub-rectangulo con la misma orientacion."""
        return Marco(*self.rect(u0, v0, u1, v1), self.f, self.e)


MUNDO = Marco(0.0, 0.0, 0.0, 0.0, "s")      # p(u, v) = (u, v)


class Ciudad:
    def __init__(self):
        self.k = Constructor(1977)
        self.rng = self.k.rng
        self.lugares = []
        self.cont = []
        self.camas = []
        self.secretos = []
        self.vehiculos = []
        self.inicio = []
        self.excl = []          # (x, z, r) zonas de calle donde no van autos de utileria
        self.n_cajuelas = 0

    # ------------------------------------------------------------------ registro
    def lugar(self, nombre, tipo, x, z, radio):
        self.lugares.append(dict(nombre=nombre, tipo=tipo, x=round(x, 2), z=round(z, 2), radio=round(radio, 1)))
        return len(self.lugares) - 1

    def contenedor(self, x, y, z, tipo, lugar, yaw):
        self.cont.append(dict(x=round(x, 2), y=round(y, 2), z=round(z, 2), tipo=tipo, lugar=lugar,
                              yaw=round(yaw, 3)))

    # ------------------------------------------------------------------ primitivas
    def plano(self, x0, z0, x1, z1, y, color, alto=0.006):
        self.k.caja((x0 + x1) / 2, y, (z0 + z1) / 2, x1 - x0, alto, z1 - z0, color, solida=False, bala=False,
                    vista=False, var=0.0)

    def pared(self, x0, z0, x1, z1, alto, color, huecos=(), g=0.2, y=0.0, ext=None, tablas=0.0, chk=True):
        """Muro recto alineado a ejes. huecos = [(centro absoluto, ancho, tipo)]: p puerta (dintel 2.3),
        a abierto, v ventana (repisa 1.0), e escaparate (repisa 0.5). ext: +1 alarga g/2, -1 acorta g/2
        (None: horizontales alargan, verticales acortan -> esquinas sin traslape)."""
        k = self.k
        horiz = abs(z1 - z0) < 1e-6
        if chk and not _al(z0 if horiz else x0):
            raise ValueError(f"muro fuera de rejilla {x0},{z0}-{x1},{z1}")
        a, b = (min(x0, x1), max(x0, x1)) if horiz else (min(z0, z1), max(z0, z1))
        if ext is None:
            ext = 1 if horiz else -1
        a -= ext * g / 2
        b += ext * g / 2
        hs = []
        for c, w, t in huecos:
            if chk and t in "pag" and not _al(c):
                raise ValueError(f"puerta fuera de rejilla {c} en muro {x0},{z0}-{x1},{z1}")
            hs.append((c - w / 2, c + w / 2, t))
        hs.sort()

        def tramo(s0, s1, yb, yt, col=color):
            if s1 - s0 < 0.02 or yt - yb < 0.02:
                return
            n = max(1, math.ceil((s1 - s0) / 10.0 - 1e-9))
            for i in range(n):
                p0 = s0 + (s1 - s0) * i / n
                p1 = s0 + (s1 - s0) * (i + 1) / n
                m = (p0 + p1) / 2
                if horiz:
                    k.caja(m, y + yb, z0, p1 - p0, yt - yb, g, col, var=0.015)
                else:
                    k.caja(x0, y + yb, m, g, yt - yb, p1 - p0, col, var=0.015)

        cur = a
        for s0, s1, t in hs:
            s0c, s1c = max(s0, a), min(s1, b)
            tramo(cur, s0c, 0, alto)
            if t == "p":
                tramo(s0c, s1c, 2.3, alto)
            elif t == "g":
                tramo(s0c, s1c, 3.4, alto)
            elif t in "ve":
                rep, din = (1.0, 2.1) if t == "v" else (0.5, 2.5)
                tramo(s0c, s1c, 0, rep)
                tramo(s0c, s1c, min(din, alto), alto)
                if tablas and self.rng.random() < tablas:
                    for yy in (rep + 0.2, rep + 0.55, rep + 0.9):
                        m = (s0c + s1c) / 2
                        w = s1c - s0c + 0.25
                        yw = self.rng.uniform(-0.04, 0.04)
                        if horiz:
                            k.deco(m, y + yy, z0, w, 0.16, g + 0.06, MADERA, yaw=yw)
                        else:
                            k.deco(x0, y + yy, m, g + 0.06, 0.16, w, MADERA, yaw=yw)
            cur = s1c
        tramo(cur, b, 0, alto)

    def recinto(self, x0, z0, x1, z1, alto, color, huecos=None, techo=None, piso=None, tablas=0.0, g=0.2):
        """4 muros + piso + losa. huecos = {'s': [...], 'n': [...], 'o': [...], 'e': [...]}."""
        h = huecos or {}
        self.pared(x0, z0, x1, z0, alto, color, h.get("s", ()), tablas=tablas, g=g)
        self.pared(x0, z1, x1, z1, alto, color, h.get("n", ()), tablas=tablas, g=g)
        self.pared(x0, z0, x0, z1, alto, color, h.get("o", ()), tablas=tablas, g=g)
        self.pared(x1, z0, x1, z1, alto, color, h.get("e", ()), tablas=tablas, g=g)
        if piso is not None:
            self.plano(x0, z0, x1, z1, 0.02, piso)
        if techo is not None:
            self.k.losa(x0 - 0.15, z0 - 0.15, x1 + 0.15, z1 + 0.15, alto, 0.22, techo)

    # ------------------------------------------------------------------ primitivas en marco local
    def muro_l(self, M, u0, v0, u1, v1, alto, color, huecos=(), ext=None, **kw):
        ax, az = M.p(u0, v0)
        bx, bz = M.p(u1, v1)
        horiz = abs(az - bz) < 1e-6
        hw = []
        for c, w, t in huecos:
            px, pz = M.p(c, v0) if abs(v0 - v1) < 1e-6 else M.p(u0, c)
            hw.append((px if horiz else pz, w, t))
        self.pared(ax, az, bx, bz, alto, color, hw, ext=ext, **kw)

    def caja_l(self, M, u0, v0, u1, v1, y, h, color, solida=True, bala=True, vista=True, emis=0.0, var=0.04):
        x0, z0, x1, z1 = M.rect(u0, v0, u1, v1)
        self.k.caja((x0 + x1) / 2, y, (z0 + z1) / 2, x1 - x0, h, z1 - z0, color, solida=solida, bala=bala,
                    vista=vista, var=var, emis=emis)

    def deco_l(self, M, u0, v0, u1, v1, y, h, color, emis=0.0, var=0.04):
        self.caja_l(M, u0, v0, u1, v1, y, h, color, False, False, False, emis, var)

    def mueble(self, M, u, v, du, dv, tipo, lugar=None, registrar=True, ancho=None, color=None, y0=None):
        """Mueble apoyado: (u, v) = centro del frente a nivel de piso, (du, dv) = hacia donde mira."""
        a, f, h, col, yb = DIM[tipo]
        a = ancho or a
        col = color or col
        yb = yb if y0 is None else y0
        if du:
            r = (min(u, u - du * f), v - a / 2, max(u, u - du * f), v + a / 2)
        else:
            r = (u - a / 2, min(v, v - dv * f), u + a / 2, max(v, v - dv * f))
        self.caja_l(M, *r, yb, h, col)
        # detalle en la cara frontal
        osc = tuple(int(c * 0.55) for c in col)

        def cara(du_off, w, yy, hh, c, emis=0.0):
            """Placa delgada en el frente: du_off = desplazamiento lateral sobre la cara."""
            if du:
                uu = u + du * 0.012
                self.deco_l(M, uu - 0.012, v + du_off - w / 2, uu + 0.012, v + du_off + w / 2, yy, hh, c, emis)
            else:
                vv = v + dv * 0.012
                self.deco_l(M, u + du_off - w / 2, vv - 0.012, u + du_off + w / 2, vv + 0.012, yy, hh, c, emis)

        if tipo in ("refri", "alacena", "armario"):
            cara(0.0, 0.03, yb + 0.1, h - 0.2, osc)
            if tipo == "refri":
                cara(-0.1, 0.04, yb + 1.0, 0.5, (60, 60, 60))
                cara(0.0, a - 0.02, yb + 1.15, 0.03, osc)
        elif tipo == "cajon":
            cara(0.0, a - 0.15, yb + 0.3, 0.03, osc)
            cara(0.0, a - 0.15, yb + 0.6, 0.03, osc)
        elif tipo == "estante":
            for i, yy in enumerate((0.35, 0.95, 1.55)):
                cara(0.0, a - 0.2, yb + yy, 0.3, self.rng.choice(PRODUCTOS))
        elif tipo == "casillero":
            cara(0.0, 0.03, yb + 0.1, h - 0.2, osc)
            cara(-a / 4, a / 3, yb + 1.6, 0.08, osc)
            cara(a / 4, a / 3, yb + 1.6, 0.08, osc)
        elif tipo == "armero":
            for off in (-0.35, 0.0, 0.35):
                cara(off, 0.08, yb + 0.5, 1.15, (24, 24, 24))
        elif tipo == "botiquin":
            cara(0.0, 0.3, yb + 0.31, 0.08, (200, 30, 30))
            cara(0.0, 0.08, yb + 0.2, 0.3, (200, 30, 30))
        elif tipo == "caja":
            cara(0.0, a - 0.1, yb + 0.38, 0.08, (160, 140, 90))
        elif tipo == "mostrador":
            cara(0.0, a - 0.1, yb + 0.85, 0.06, osc)
        elif tipo == "escritorio":
            # monitor/papeles encima
            cu, cv = (u - du * f / 2, v) if du else (u, v - dv * f / 2)
            self.deco_l(M, cu - 0.2, cv - 0.2, cu + 0.2, cv + 0.2, yb + h, 0.35, (40, 40, 44))
        x, z = M.p(u, v)
        if registrar and lugar is not None:
            self.contenedor(x, yb + h / 2, z, tipo, lugar, M.yaw(du, dv))
        return x, z

    def rotulo(self, M, texto, u, y, color=(240, 236, 220), fondo=None, paso=0.13, ancho_max=None, emis=0.0, v=-0.14):
        """Letrero sobre la fachada (v=0) mirando hacia afuera."""
        if ancho_max:
            paso = min(paso, ancho_max / max(1, len(texto) * 4))
        x, z = M.p(u, v)
        _letrero(self.k, texto, x, y, z, M.yaw(0, -1), paso=paso, col=color, fondo=fondo, emis=emis)

    # ------------------------------------------------------------------ casas
    def tinaco(self, M, u, v, y):
        self.k.caja(*self._pt(M, u, v, y), 0.95, 1.1, 0.95, (30, 30, 32), solida=False, bala=True, vista=True)

    def _pt(self, M, u, v, y):
        x, z = M.p(u, v)
        return x, y, z

    def casa(self, M, color, entrable, lugar=None, tv_secreto=False, pisos=1, cerca=False, tablas=0.15,
             interior=True):
        """Casa de 12 x 10.5 (W x D): sala + cocina al frente, recamara + bano atras."""
        k, rng = self.k, self.rng
        W, D = M.W, M.D
        alto = 2.8
        techo = rng.choice(TECHOS)
        osc = tuple(int(c * 0.6) for c in color)
        if not entrable:
            h = alto if pisos == 1 else 5.7
            self.caja_l(M, 0, 0, W, D, -0.1, h + 0.1, color, var=0.03)
            self.deco_l(M, -0.15, -0.15, W + 0.15, D + 0.15, h, 0.2, techo)
            self.deco_l(M, 2.45, -0.05, 3.55, -0.01, 0.0, 2.1, (72, 52, 40))          # puerta
            for uu in (6.0, 10.5):
                tab = rng.random() < 0.3
                self.deco_l(M, uu - 0.65, -0.05, uu + 0.65, -0.01, 1.0, 1.1, MADERA if tab else (32, 36, 44))
            if pisos == 2:
                for uu in (2.25, 6.0, 10.5):
                    self.deco_l(M, uu - 0.6, -0.05, uu + 0.6, -0.01, 3.9, 1.1, (32, 36, 44))
                self.deco_l(M, 0, -0.06, W, -0.01, 2.85, 0.15, osc)
            self.deco_l(M, 0, -0.04, W, -0.01, 0.0, 0.35, osc)                         # rodapie
            if rng.random() < 0.5:
                self.tinaco(M, rng.uniform(2, W - 2), rng.uniform(6, D - 1.5), h + 0.2)
        else:
            ci = tuple(min(255, int(c * 1.06) + 12) for c in color)
            self.plano(*M.rect(0, 0, W, D)[:2], *M.rect(0, 0, W, D)[2:], 0.02, rng.choice(PISOS))
            # muros exteriores
            self.muro_l(M, 0, 0, W, 0, alto, color, [(3.0, 2.3, "p"), (6.0, 1.5, "v"), (10.5, 1.5, "v")],
                        tablas=tablas)
            self.muro_l(M, 0, D, W, D, alto, color, [(2.25, 1.2, "v"), (10.5, 1.0, "v")], tablas=tablas)
            self.muro_l(M, 0, 0, 0, D, alto, color, [(4.5, 1.2, "v"), (9.0, 1.5, "v")], tablas=tablas)
            self.muro_l(M, W, 0, W, D, alto, color, [])
            # divisiones
            self.muro_l(M, 7.5, 0, 7.5, D, alto, ci, [(3.0, 2.3, "p"), (7.5, 2.3, "p")], ext=-1)
            self.muro_l(M, 0, 6.0, 7.5, 6.0, alto, ci, [(4.5, 2.3, "p")], ext=-1)
            self.muro_l(M, 7.5, 6.0, W, 6.0, alto, ci, [], ext=-1)
            self.caja_l(M, -0.15, -0.15, W + 0.15, D + 0.15, alto, 0.22, techo, var=0.02)
            self.deco_l(M, 0, -0.14, W, -0.1, 0.0, 0.35, osc)
            if interior:
                self._interior_casa(M, lugar, tv_secreto)
            if rng.random() < 0.55:
                self.tinaco(M, rng.uniform(8.5, 11), rng.uniform(7, 9.5), alto + 0.22)
        # varillas en el techo (casa "en obra negra")
        if rng.random() < 0.35:
            hh = alto if (entrable or pisos == 1) else 5.7
            for uu, vv in ((0.15, 0.15), (W - 0.15, 0.15), (0.15, D - 0.15), (W - 0.15, D - 0.15)):
                x, z = M.p(uu, vv)
                k.deco(x, hh + 0.2, z, 0.04, 0.9, 0.04, (90, 60, 50))
        if cerca:
            col = rng.choice([(170, 150, 120), (150, 150, 150), (190, 175, 150), (130, 120, 110)])
            self.muro_l(M, 0, -1.5, W, -1.5, 1.1, col, [(3.0, 2.3, "a")], g=0.25)

    def _interior_casa(self, M, lugar, tv_secreto):
        rng = self.rng
        # --- sala
        sofa = rng.choice([(120, 60, 50), (70, 80, 110), (90, 100, 70), (140, 120, 90)])
        self.caja_l(M, 0.1, 1.9, 0.95, 4.1, 0.0, 0.45, sofa)
        self.caja_l(M, 0.1, 1.9, 0.35, 4.1, 0.45, 0.45, sofa)
        self.caja_l(M, 6.95, 4.4, 7.4, 5.6, 0.0, 0.5, (90, 64, 44))                        # mueble tv
        pant = (150, 200, 230) if tv_secreto else (22, 22, 26)
        self.deco_l(M, 7.1, 4.5, 7.25, 5.5, 0.55, 0.62, pant, emis=1.0 if tv_secreto else 0.0)
        self.deco_l(M, 7.25, 4.6, 7.38, 5.4, 0.55, 0.62, (30, 30, 30))
        self.caja_l(M, 2.7, 2.5, 4.3, 3.5, 0.0, 0.36, (110, 78, 50), solida=False)           # mesa de centro
        self.deco_l(M, 1.5, 1.5, 6.0, 4.6, 0.025, 0.01, rng.choice([(140, 40, 40), (60, 70, 120), (120, 110, 80)]))
        if tv_secreto:
            x, z = M.p(6.95, 5.0)
            self.secretos.append(dict(tipo="tele", x=round(x, 2), y=0.86, z=round(z, 2)))
            self.k.luz(x, 1.0, z, 4.0, (0.5, 0.7, 1.0))
        # --- cocina
        self.mueble(M, 11.2, 4.8, -1, 0, "refri", lugar)
        self.mueble(M, 9.3, 5.4, 0, -1, "alacena", lugar)
        self.caja_l(M, 11.25, 3.0, 11.9, 3.75, 0.0, 0.9, (60, 60, 62))                       # estufa
        self.deco_l(M, 11.3, 3.1, 11.85, 3.65, 0.9, 0.03, (25, 25, 25))
        self.caja_l(M, 11.25, 1.0, 11.9, 3.0, 0.0, 0.9, (200, 196, 186))                     # tarja
        self.deco_l(M, 11.4, 1.5, 11.8, 2.3, 0.9, 0.02, (120, 130, 140))
        # --- recamara
        x0, z0, x1, z1 = M.rect(0.1, 8.0, 1.1, 10.4)
        self.k.caja((x0 + x1) / 2, 0, (z0 + z1) / 2, x1 - x0, 0.5, z1 - z0, (120, 90, 60))
        cob = rng.choice([(170, 60, 60), (60, 90, 150), (200, 190, 150), (90, 130, 90)])
        self.deco_l(M, 0.12, 8.05, 1.08, 9.7, 0.5, 0.08, cob)
        self.deco_l(M, 0.2, 9.8, 1.0, 10.3, 0.5, 0.12, (230, 230, 224))
        x, z = M.p(0.6, 9.2)
        self.camas.append((round(x, 2), round(z, 2)))
        self.mueble(M, 4.1, 9.75, 0, -1, "armario", lugar, ancho=1.4)
        if rng.random() < 0.25:
            self.mueble(M, 6.2, 9.7, 0, -1, "escritorio", lugar, ancho=1.2)
        else:
            self.mueble(M, 6.2, 9.85, 0, -1, "cajon", lugar)
        # --- bano
        self.caja_l(M, 11.3, 9.6, 11.9, 10.1, 0.0, 0.45, (236, 236, 232))
        self.caja_l(M, 8.9, 9.95, 9.7, 10.4, 0.0, 0.85, (236, 236, 232))
        if rng.random() < 0.6:
            self.mueble(M, 9.3, 10.2, 0, -1, "botiquin", lugar)

    # ------------------------------------------------------------------ comercios
    def comercio(self, M, tipo, nombre, lugar, alto=3.6, color=None, paredes=True, puerta_u=None, letrero=True,
                 der=("estante",), izq="mostrador", izq_extra=(), medio="estante", fondo_items=("caja", "caja"),
                 banda=None, col_letrero=(30, 30, 30), fondo_letrero=(236, 232, 220), tablas=0.25, techo=None):
        """Local generico: mostrador a la izquierda, estantes a la derecha, isla al centro y bodega al fondo."""
        k, rng = self.k, self.rng
        W, D = M.W, M.D
        color = color or rng.choice(COL_COMERCIO)
        uc = puerta_u if puerta_u is not None else _snap(W / 2)
        con_fondo = D >= 12 and fondo_items is not None
        vb = D - 4.5 if con_fondo else D
        ci = tuple(min(255, int(c * 1.04) + 8) for c in color)
        if paredes:
            hues = [(uc, 2.3, "p")]
            if uc - 2.6 >= 1.2:
                hues.append(((1.0 + uc - 1.6) / 2, uc - 2.6, "e"))
            if W - 1.0 - (uc + 1.6) >= 1.2:
                hues.append(((uc + 1.6 + W - 1.0) / 2, W - 2.6 - uc, "e"))
            self.muro_l(M, 0, 0, W, 0, alto, color, hues, tablas=tablas)
            self.muro_l(M, 0, D, W, D, alto, color, [])
            self.muro_l(M, 0, 0, 0, D, alto, color, [])
            self.muro_l(M, W, 0, W, D, alto, color, [])
            x0, z0, x1, z1 = M.rect(0, 0, W, D)
            self.plano(x0, z0, x1, z1, 0.02, (176, 172, 164))
            self.k.losa(x0 - 0.15, z0 - 0.15, x1 + 0.15, z1 + 0.15, alto, 0.22, techo or (120, 118, 114))
            banda = banda or rng.choice([(180, 40, 40), (40, 110, 60), (40, 80, 150), (220, 170, 40), (120, 60, 120)])
            self.deco_l(M, 0, -0.12, W, -0.04, alto - 1.0, 0.9, banda)
            # vidrios rotos en el piso
            for _ in range(5):
                gu = rng.uniform(1, W - 1)
                gx, gz = M.p(gu, rng.uniform(-1.2, 1.2))
                k.deco(gx, 0.03, gz, rng.uniform(0.1, 0.3), 0.01, rng.uniform(0.1, 0.25), (170, 200, 210),
                       yaw=rng.uniform(0, 3))
            if letrero:
                self.rotulo(M, nombre, W / 2, alto - 0.85, col_letrero, fondo=None, paso=0.14, ancho_max=W - 0.6,
                            v=-0.17)
        if con_fondo:
            self.muro_l(M, 0, vb, W, vb, alto, ci, [(W - 3.0, 2.3, "p")], ext=-1)
        # mostrador (izquierda, mirando a +u)
        if izq:
            self.mueble(M, 0.1 + DIM[izq][1], 2.45, 1, 0, izq, lugar)
        for i, t in enumerate(izq_extra):
            vv = 4.6 + i * 1.6
            if vv > vb - 0.8:
                break
            self.mueble(M, 0.1 + DIM[t][1], vv, 1, 0, t, lugar, ancho=min(DIM[t][0], 1.4))
        # estantes contra la pared derecha (mirando a -u)
        v = 1.3
        i = 0
        while v + 2.3 <= vb - 0.35:
            t = der[i % len(der)]
            a = min(DIM[t][0], 2.3)
            self.mueble(M, W - 0.1 - DIM[t][1], v + a / 2, -1, 0, t, lugar, ancho=a)
            v += a + 0.2
            i += 1
        # isla central
        if medio == "estante" and vb - 2.0 - 4.0 >= 1.4:
            v0, v1 = 4.0, vb - 2.0
            self.caja_l(M, uc - 0.45, v0, uc + 0.45, v1, 0.0, 1.6, (150, 152, 158))
            vm = (v0 + v1) / 2
            for s in (-1, 1):
                self.deco_l(M, uc + s * 0.45 - 0.02, v0 + 0.1, uc + s * 0.45 + 0.02, v1 - 0.1, 0.4, 0.35,
                            rng.choice(PRODUCTOS))
                self.deco_l(M, uc + s * 0.45 - 0.02, v0 + 0.1, uc + s * 0.45 + 0.02, v1 - 0.1, 1.0, 0.35,
                            rng.choice(PRODUCTOS))
                x, z = M.p(uc + s * 0.45, vm)
                self.contenedor(x, 0.8, z, "estante", lugar, M.yaw(s, 0))
        elif medio == "mesas":
            for vv in (4.5, vb - 2.5):
                if vv < 3.5 or vv > vb - 1.5:
                    continue
                self.caja_l(M, uc - 0.45, vv - 0.45, uc + 0.45, vv + 0.45, 0.0, 0.75, (120, 86, 56))
                for s in (-1, 1):
                    self.deco_l(M, uc + s * 0.75 - 0.2, vv - 0.2, uc + s * 0.75 + 0.2, vv + 0.2, 0.0, 0.45,
                                (90, 64, 44))
        # bodega del fondo
        if con_fondo:
            u = 0.9
            for t in fondo_items:
                a = DIM[t][0]
                if u + a > W - 4.4:
                    break
                self.mueble(M, u + a / 2, D - 0.1 - DIM[t][1], 0, -1, t, lugar)
                u += a + 0.6
            # cajas sueltas de utileria
            for _ in range(2):
                uu = rng.uniform(1.0, W - 4.5)
                x, z = M.p(uu, vb + 1.6)
                if rng.random() < 0.5:
                    k.deco(x, 0, z, 0.5, 0.35, 0.4, (150, 120, 80), yaw=rng.uniform(0, 3))
        return uc

    # ------------------------------------------------------------------ utileria
    def calaverita(self, x, y, z, yaw=0.0, pedestal=True):
        """Calaverita de azucar: craneo blanco con ojos de colores (secreto)."""
        k = self.k
        if pedestal:
            k.deco(x, 0, z, 0.5, y, 0.5, (96, 70, 48))
        fx, fz = math.sin(yaw), math.cos(yaw)
        rx, rz = math.cos(yaw), -math.sin(yaw)
        k.deco(x, y, z, 0.24, 0.2, 0.22, (245, 242, 232), yaw=yaw, var=0.0)
        k.deco(x - fx * 0.02, y - 0.03, z - fz * 0.02, 0.16, 0.06, 0.18, (245, 242, 232), yaw=yaw, var=0.0)
        ojos = self.rng.choice([((255, 40, 160), (40, 220, 255)), ((255, 200, 0), (120, 255, 60)),
                                ((40, 220, 255), (255, 80, 40))])
        for s, col in zip((-1, 1), ojos):
            k.deco(x + rx * s * 0.06 + fx * 0.112, y + 0.1, z + rz * s * 0.06 + fz * 0.112, 0.06, 0.06, 0.02, col,
                   yaw=yaw, var=0.0, emis=1.0)
        k.deco(x + fx * 0.112, y + 0.05, z + fz * 0.112, 0.03, 0.03, 0.02, (30, 30, 30), yaw=yaw, var=0.0)
        k.deco(x + fx * 0.112, y + 0.17, z + fz * 0.112, 0.12, 0.025, 0.02, (255, 120, 200), yaw=yaw, var=0.0,
               emis=0.6)
        for i in range(4):                         # cempasuchil
            a = i * PI / 2 + 0.4
            k.deco(x + math.sin(a) * 0.2, y - 0.1, z + math.cos(a) * 0.2, 0.08, 0.06, 0.08, (250, 140, 20),
                   var=0.1)
        self.secretos.append(dict(tipo="calaverita", x=round(x, 2), y=round(y + 0.1, 2), z=round(z, 2)))

    def basura(self, x, z, n=3, r=1.0):
        k, rng = self.k, self.rng
        for _ in range(n):
            col = rng.choice([(24, 24, 26), (30, 30, 34), (140, 120, 90), (60, 70, 60), (180, 180, 170)])
            k.deco(x + rng.uniform(-r, r), 0, z + rng.uniform(-r, r), rng.uniform(0.3, 0.6), rng.uniform(0.2, 0.45),
                   rng.uniform(0.3, 0.6), col, yaw=rng.uniform(0, 3))

    def auto(self, x, z, yaw, tipo=None, quemado=None, cajuela=None, color=None):
        k, rng = self.k, self.rng
        tipo = tipo or rng.choice(["sedan", "sedan", "sedan", "pickup", "pickup", "suv"])
        quemado = (rng.random() < 0.22) if quemado is None else quemado
        color = color or rng.choice(COL_AUTOS)
        if tipo == "pickup":
            k.pickup(x, z, yaw, color, quemado=quemado)
        elif tipo == "suv" and not quemado:
            k.suv(x, z, yaw, color)
        else:
            k.sedan(x, z, yaw, color, quemado=quemado)
            tipo = "sedan"
        if not quemado and rng.random() < 0.3:          # puerta abierta / vidrio roto
            k.deco(x + math.cos(yaw) * 1.25, 0.35, z - math.sin(yaw) * 1.25, 0.08, 0.7, 1.0, color,
                   yaw=yaw + 0.7)
        if cajuela is None:
            cajuela = not quemado and tipo in ("sedan", "suv") and rng.random() < 0.33
        if cajuela:
            d = 2.25 if tipo == "sedan" else 2.5
            self.contenedor(x - math.sin(yaw) * d, 0.6, z - math.cos(yaw) * d, "cajuela", None, yaw + PI)
            self.n_cajuelas += 1

    def autobus(self, x, z, yaw, color=(60, 130, 90)):
        """Autobus urbano volcado de lado."""
        neg, vid = (24, 24, 24), (30, 36, 44)
        p = [(0, 0, 0, 3.0, 2.5, 11.0, color, "s"),
             (-0.4, 2.5, 0, 1.0, 0.03, 9.6, vid, "d"),
             (0.6, 2.5, 0, 0.5, 0.03, 10.6, (230, 230, 220), "d"),
             (0, 1.2, 5.51, 2.4, 1.6, 0.03, vid, "d"),
             (-1.4, 0.4, -5.2, 0.25, 1.8, 0.6, (40, 40, 40), "d")]
        for zz in (-3.6, 3.4):
            p.append((1.65, 0.75, zz, 0.3, 1.0, 1.0, neg, "d"))
        self.k.grupo(x, 0, z, yaw, p)
        _letrero(self.k, "RUTA 12", x + math.sin(yaw) * 5.55, 1.9, z + math.cos(yaw) * 5.55, yaw, paso=0.09,
                 col=(240, 200, 60))
        self.excl.append((x, z, 9.0))

    def costales(self, x0, z0, x1, z1):
        """Linea de costales entre dos puntos."""
        L = math.hypot(x1 - x0, z1 - z0)
        yaw = math.atan2(x1 - x0, z1 - z0) + PI / 2
        n = max(1, int(L / 1.2 + 0.5))
        for i in range(n):
            t = (i + 0.5) / n
            self.k.costales(x0 + (x1 - x0) * t, z0 + (z1 - z0) * t, 0, L / n + 0.05, yaw)

    def concertina(self, x0, z0, x1, z1, y=0.0):
        L = math.hypot(x1 - x0, z1 - z0)
        n = max(1, int(L / 0.7))
        for i in range(n):
            t = (i + 0.5) / n
            self.k.deco(x0 + (x1 - x0) * t, y + 0.15, z0 + (z1 - z0) * t, 0.6, 0.6, 0.06, (120, 120, 118),
                        yaw=math.atan2(x1 - x0, z1 - z0) + (0.5 if i % 2 else -0.5), var=0.0)

    def jersey(self, x0, z0, x1, z1):
        L = math.hypot(x1 - x0, z1 - z0)
        yaw = math.atan2(x1 - x0, z1 - z0)
        n = max(1, int(L / 3.0 + 0.5))
        for i in range(n):
            t = (i + 0.5) / n
            self.k.caja(x0 + (x1 - x0) * t, 0, z0 + (z1 - z0) * t, 0.6, 0.95, L / n - 0.08, (176, 172, 164),
                        yaw=yaw, var=0.03)

    def barricada(self, x, z, eje):
        """Reten militar que cruza la calle dejando un carril. eje 'x': la calle corre a lo largo de x."""
        k = self.k
        if eje == "z":             # calle norte-sur: la barricada corre en x
            self.costales(x - 6.5, z, x - 2.2, z)
            self.jersey(x + 2.2, z, x + 6.5, z)
            self.concertina(x - 6.5, z + 1.2, x - 2.6, z + 1.2)
            k.caja(x - 7.5, 0, z - 2.5, 1.1, 0.9, 1.1, (84, 92, 60))
            self._letrero_tabla("ALTO", x + 4.5, z - 0.6, PI)
        else:
            self.costales(x, z - 6.5, x, z - 2.2)
            self.jersey(x, z + 2.2, x, z + 6.5)
            self.concertina(x + 1.2, z - 6.5, x + 1.2, z - 2.6)
            k.caja(x - 2.5, 0, z - 7.5, 1.1, 0.9, 1.1, (84, 92, 60))
            self._letrero_tabla("ALTO", x - 0.6, z + 4.5, -PI / 2)
        self.excl.append((x, z, 12.0))

    def _letrero_tabla(self, texto, x, z, yaw, alto=1.4, col=(200, 30, 30), fondo=(235, 235, 228), paso=0.1):
        k = self.k
        ancho = len(texto) * 4 * paso + 0.3
        rx, rz = math.cos(yaw), -math.sin(yaw)
        for s in (-1, 1):
            k.deco(x + rx * s * ancho * 0.4, 0, z + rz * s * ancho * 0.4, 0.07, alto, 0.07, (60, 60, 60))
        k.deco(x, alto, z, ancho, paso * 8, 0.05, fondo, yaw=yaw)
        _letrero(k, texto, x, alto + paso * 1.5, z, yaw, paso=paso, col=col, sep=0.04)

    def grafiti(self, M, texto, u, y=1.2, col=(170, 30, 25), v=-0.13):
        self.rotulo(M, texto, u, y, color=col, paso=0.1, v=v)

    # ====================================================================== suelo y calles
    def suelo(self):
        k, rng = self.k, self.rng
        k.deco(0, -0.3, 0, 1200, 0.3, 1200, (104, 96, 74), var=0.0)
        # parches de pasto/tierra en las afueras
        for _ in range(90):
            x, z = rng.uniform(-318, 318), rng.uniform(-318, 318)
            if max(abs(x), abs(z)) < 256 or abs(x) < 30 or abs(z) < 30:
                continue
            w = rng.uniform(10, 40)
            k.deco(x, 0, z, w, 0.004, w * rng.uniform(0.5, 1.5),
                   rng.choice([(96, 110, 66), (118, 108, 76), (88, 98, 60), (124, 116, 84)]), yaw=rng.uniform(0, 3),
                   var=0.05)

    def calles(self):
        k = self.k
        asf = (54, 54, 58)
        for s in CALLES:
            e = LIM if s == 0 else BORDE_CALLE
            self.plano(s - 6, -e, s + 6, e, 0.003, asf)
            self.plano(-e, s - 6, e, s + 6, 0.003, asf)
        lin = (190, 170, 90)
        bl = (205, 205, 200)
        for s in CALLES:
            for a, b in zip(CALLES[:-1], CALLES[1:]):
                L = b - a - 12
                m = (a + b) / 2
                k.deco(s, 0.009, m, 0.14, 0.004, L, lin, var=0.08)
                k.deco(m, 0.009, s, L, 0.004, 0.14, lin, var=0.08)
            # tramos hacia fuera de la cuadricula
            for sg in (-1, 1):
                m = sg * (240 + BORDE_CALLE) / 2
                k.deco(s, 0.009, m, 0.14, 0.004, BORDE_CALLE - 246, lin, var=0.08)
                k.deco(m, 0.009, s, BORDE_CALLE - 246, 0.004, 0.14, lin, var=0.08)
        for sg in (-1, 1):                      # carreteras de salida (x=0 y z=0)
            m = sg * (BORDE_CALLE + LIM) / 2
            k.deco(0, 0.009, m, 0.14, 0.004, LIM - BORDE_CALLE, lin, var=0.08)
            k.deco(m, 0.009, 0, LIM - BORDE_CALLE, 0.004, 0.14, lin, var=0.08)
        # cruces peatonales en el centro
        for x in (-60, 0, 60):
            for z in (-60, 0, 60):
                for d in (-1, 1):
                    for i in range(6):
                        o = -3.75 + i * 1.5
                        k.deco(x + o, 0.009, z + d * 7.5, 0.7, 0.004, 2.2, bl, var=0.05)
                        k.deco(x + d * 7.5, 0.009, z + o, 2.2, 0.004, 0.7, bl, var=0.05)
        # banquetas
        ac = (150, 146, 138)
        for i in range(8):
            for j in range(8):
                cx, cz = -210 + 60 * i, -210 + 60 * j
                for x, z, sx, sz in ((cx, cz - 22.5, 48, 3), (cx, cz + 22.5, 48, 3),
                                     (cx - 22.5, cz, 3, 42), (cx + 22.5, cz, 3, 42)):
                    k.caja(x, 0, z, sx, 0.14, sz, ac, solida=False, bala=False, vista=False, var=0.02)

    def mobiliario(self, especiales):
        """Postes (apagados) y arboles en las banquetas."""
        k, rng = self.k, self.rng
        for i in range(8):
            for j in range(8):
                cx, cz = -210 + 60 * i, -210 + 60 * j
                k.poste(cx - 7.5, cz - 22.5, dir_brazo=PI, luz=False)
                k.poste(cx + 7.5, cz + 22.5, dir_brazo=0.0, luz=False)
                for x, z in ((cx - 15, cz - 22.5), (cx + 15, cz - 22.5), (cx - 15, cz + 22.5), (cx + 15, cz + 22.5),
                             (cx - 22.5, cz - 12), (cx - 22.5, cz + 12), (cx + 22.5, cz - 12), (cx + 22.5, cz + 12)):
                    if rng.random() < 0.28:
                        k.arbol(x, z, 0, rng.uniform(4.5, 6.5),
                                verdes=((70, 92, 50), (84, 100, 56), (96, 98, 60), (60, 80, 46)))
                if rng.random() < 0.25:
                    # poste caido sobre la banqueta
                    k.deco(cx + rng.uniform(-18, 18), 0.1, cz - 23.2, 6.0, 0.16, 0.16, (70, 70, 72),
                           yaw=PI / 2 + rng.uniform(-0.2, 0.2))
                for _ in range(2):
                    x = cx + rng.choice((-1, 1)) * rng.uniform(4, 20)
                    z = cz + rng.choice((-1, 1)) * 22.5
                    self.basura(x, z, 3, 0.8)

    def autos_calles(self):
        rng = self.rng
        loop = {-60, 60}

        def libre(x, z, r=6.0):
            return all(math.hypot(x - ex, z - ez) > er + r for ex, ez, er in self.excl)

        for s in CALLES:
            for eje in ("x", "z"):         # eje x: calle norte-sur en x = s
                for a, b in zip(CALLES[:-1], CALLES[1:]):
                    n = 0
                    for intento in range(3):
                        if rng.random() > (0.55 if intento == 0 else 0.25):
                            continue
                        t = _snap(rng.uniform(a + 12, b - 12))
                        lado = rng.choice((-1, 1))
                        choque = s not in loop and rng.random() < 0.18
                        if choque:
                            lat = s + rng.uniform(-3.0, 3.0)
                            yaw = rng.uniform(0, 2 * PI)
                        else:
                            lat = s + lado * 4.5
                            yaw = (0.0 if lado > 0 else PI) + rng.uniform(-0.04, 0.04)
                        x, z = (lat, t) if eje == "x" else (t, lat)
                        if eje == "z":
                            yaw += PI / 2
                        if not libre(x, z):
                            continue
                        self.auto(x, z, yaw, cajuela=None if not choque else False)
                        self.excl.append((x, z, 2.6))
                        n += 1

    # ====================================================================== manzanas residenciales
    def lote(self, cx, cz, fila, u0):
        if fila == "s":
            return Marco(cx - 21 + u0, cz - 19.5, cx - 9 + u0, cz - 9, "s", self.rng.random() < 0.5)
        return Marco(cx + 9 - u0, cz + 9, cx + 21 - u0, cz + 19.5, "n", self.rng.random() < 0.5)

    def residencial(self, i, j, filas=("s", "n"), lotes=None):
        rng = self.rng
        cx, cz = -210 + 60 * i, -210 + 60 * j
        suelo = rng.choice([(116, 108, 80), (108, 112, 76), (124, 112, 86), (100, 104, 72)])
        if lotes is None:
            self.plano(cx - 21, cz - 21, cx + 21, cz + 21, 0.002, suelo)
        for fila in filas:
            for u0 in (lotes or {}).get(fila, (0, 15, 30)):
                self.lote_casa(i, j, fila, u0)
        # patios traseros
        if "s" in filas and "n" in filas and lotes is None:
            col = rng.choice([(170, 150, 120), (150, 150, 150), (190, 175, 150), (130, 120, 110)])
            g1 = cx + rng.choice((-15, -7.5, 0.0))
            g2 = cx + rng.choice((7.5, 15))
            self.pared(cx - 21, cz, cx + 21, cz, 1.8, col, [(g1, 3.0, "a"), (g2, 3.0, "a")], g=0.25)
        for _ in range(rng.randint(2, 4)):
            x = cx + rng.uniform(-18, 18)
            z = cz + rng.choice((-1, 1)) * rng.uniform(3.5, 7.0)
            if self._cerca_secreto(x, z, 4.0):
                continue
            r = rng.random()
            if r < 0.3:
                self.k.arbol(x, z, 0, rng.uniform(4, 6), verdes=((70, 92, 50), (84, 100, 56), (60, 80, 46)))
            elif r < 0.5:
                # tendedero
                for d in (-1.5, 1.5):
                    self.k.deco(x + d, 0, z, 0.06, 1.8, 0.06, (90, 90, 90))
                self.k.deco(x, 1.75, z, 3.0, 0.02, 0.02, (200, 200, 200))
                for d in (-0.8, 0.3):
                    self.k.deco(x + d, 1.2, z, 0.6, 0.55, 0.02, rng.choice(PRODUCTOS))
            elif r < 0.65:
                self.k.barril(x, z, 0, (40, 60, 140), explosivo=False)
            elif r < 0.8:
                self.auto(x, z, rng.uniform(0, PI), tipo="sedan", quemado=rng.random() < 0.5, cajuela=False)
            else:
                self.basura(x, z, 4, 1.2)

    def _cerca_secreto(self, x, z, r):
        return any(math.hypot(x - s["x"], z - s["z"]) < r for s in self.secretos) or \
            any(math.hypot(x - bx, z - bz) < r for bx, bz in self.reservas)

    def lote_casa(self, i, j, fila, u0):
        rng = self.rng
        cx, cz = -210 + 60 * i, -210 + 60 * j
        clave = (i, j, fila, u0)
        M = self.lote(cx, cz, fila, u0)
        color = rng.choice(COL_CASA)
        entrable = clave in self.entrables
        if not entrable and clave not in self.forzados and rng.random() < 0.05:
            # lote baldio con escombro
            x0, z0, x1, z1 = M.rect(0, 0, 12, 10.5)
            self.plano(x0, z0, x1, z1, 0.008, (132, 118, 90))
            for _ in range(5):
                self.k.caja(rng.uniform(x0 + 1, x1 - 1), 0, rng.uniform(z0 + 1, z1 - 1), rng.uniform(0.5, 1.4), 0.5,
                            rng.uniform(0.5, 1.4), (150, 146, 140), yaw=rng.uniform(0, 3), solida=False)
            return
        lug = None
        if entrable:
            col_nom = ("Col. La Estacion" if cx < 0 and cz < 0 else "Col. Lomas del Rio" if cz < 0 else
                       "Col. Las Flores" if cx < 0 else "Col. El Mirador")
            x, z = M.p(6, 5.25)
            self.n_casas += 1
            lug = self.lugar(f"Casa {self.n_casas} ({col_nom})", "casa", x, z, 8.0)
        es_inicio = clave in self.inicios
        tv = clave == self.casa_tv
        pisos = 2 if (not entrable and rng.random() < 0.25) else 1
        self.casa(M, color, entrable, lug, tv_secreto=tv, pisos=pisos, cerca=es_inicio or rng.random() < 0.3,
                  tablas=0.9 if es_inicio else 0.15)
        if es_inicio:
            x, z = M.p(4.5, 3.0)
            dx, dz = M.p(3.0, -1.0)
            self.inicio.append((round(x, 2), round(z, 2), round(math.atan2(dx - x, dz - z), 3)))
            # sillas/mesa contra la puerta? no: solo costales dentro del patio delantero
        if clave == self.casa_bunker:
            x, z = M.p(6.0, 13.5)
            self.bunker(x, z)
        if not entrable and rng.random() < 0.12:
            self.grafiti(M, rng.choice(["AUXILIO", "NO ENTREN", "INFECTADOS", "DIOS NOS OLVIDO", "3 VIVOS",
                                        "AGUA NO", "SE FUERON AL NORTE"]), 6.0, v=-0.08)
        if rng.random() < 0.3:
            x, z = M.p(rng.uniform(1, 11), -0.8)
            self.basura(x, z, 2, 0.4)

    def bunker(self, x, z):
        k = self.k
        k.deco(x, 0, z, 1.5, 0.08, 1.5, (70, 72, 70), var=0.0)
        k.deco(x, 0.08, z, 1.2, 0.04, 1.2, (96, 100, 98), var=0.0)
        k.deco(x, 0.12, z - 0.4, 0.5, 0.06, 0.08, (40, 40, 40), var=0.0)
        k.deco(x + 0.45, 0.12, z + 0.45, 0.12, 0.14, 0.08, (180, 150, 40), var=0.0)
        for d in (-1, 1):
            k.deco(x + d * 1.3, 0, z + 1.4, 0.6, 0.4, 0.6, (130, 120, 90), yaw=0.3 * d)
        self.secretos.append(dict(tipo="bunker", x=round(x, 2), y=0.1, z=round(z, 2)))

    # ====================================================================== centro
    def plaza(self):
        k, rng = self.k, self.rng
        cx, cz = 30.0, 30.0
        self.plano(9, 9, 51, 51, 0.002, (168, 156, 136))
        self.lugar("Plaza de Armas", "parque", cx, cz, 22)
        for a in (0.0, PI / 2):
            k.deco(cx, 0.008, cz, 3.0 if a else 40, 0.004, 40 if a else 3.0, (186, 172, 150), var=0.0)
        # kiosco
        k.caja(cx, 0, cz, 8.4, 0.35, 8.4, (190, 180, 160), solida=False)
        for i in range(8):
            a = i * PI / 4 + PI / 8
            k.caja(cx + math.cos(a) * 3.8, 0.35, cz + math.sin(a) * 3.8, 0.25, 3.0, 0.25, (225, 222, 212))
            k.deco(cx + math.cos(a + PI / 8) * 3.6, 1.1, cz + math.sin(a + PI / 8) * 3.6, 2.8, 0.08, 0.06,
                   (60, 80, 70), yaw=-(a + PI / 8) + PI / 2)
        k.caja(cx, 3.35, cz, 9.0, 0.3, 9.0, (130, 66, 52), solida=False)
        k.deco(cx, 3.65, cz, 6.0, 0.6, 6.0, (130, 66, 52))
        k.deco(cx, 4.25, cz, 2.6, 0.6, 2.6, (130, 66, 52))
        # arboles, bancas, puestos abandonados
        for i in range(12):
            a = i * PI / 6 + 0.26
            k.arbol(cx + math.cos(a) * 16, cz + math.sin(a) * 16, 0, rng.uniform(5.5, 7.5))
        for i in range(8):
            a = i * PI / 4
            k.caja(cx + math.cos(a) * 9.5, 0, cz + math.sin(a) * 9.5, 1.8, 0.45, 0.5, (80, 90, 70), yaw=-a + PI / 2)
        for x, z, col in ((15, 44, (200, 60, 60)), (45, 15, (60, 140, 200)), (16, 16, (230, 180, 60))):
            k.caja(x, 0, z, 2.4, 1.0, 1.2, (120, 95, 60))
            k.caja(x, 2.1, z, 2.8, 0.05, 2.0, col, solida=False, bala=False, vista=True)
            for sx in (-1.3, 1.3):
                k.deco(x + sx, 0, z, 0.06, 2.1, 0.06, (80, 80, 80))
        self.basura(28, 14, 6, 3)
        self.basura(44, 34, 4, 2)

    def iglesia(self):
        k = self.k
        L = self.lugar("Parroquia de San Judas", "iglesia", 30, 90, 22)
        self.plano(9, 69, 51, 111, 0.002, (172, 160, 140))
        col, ci = (218, 196, 160), (226, 214, 190)
        self.pared(22.5, 72, 42, 72, 8.0, col, [(30, 3.4, "p")])
        self.pared(22.5, 108, 37.5, 108, 8.0, col, [])
        self.pared(22.5, 72, 22.5, 108, 8.0, col, [(78, 1.2, "v"), (84, 1.2, "v"), (90, 1.2, "v"), (96, 1.2, "v"),
                                                     (105, 1.2, "v")])
        self.pared(37.5, 72, 37.5, 108, 8.0, col, [(75, 2.3, "p"), (84, 1.2, "v"), (90, 1.2, "v"), (96, 1.2, "v"),
                                                     (105, 1.2, "v")])
        self.pared(22.5, 102, 37.5, 102, 8.0, ci, [(34.5, 2.3, "p")], ext=-1)
        # torre del campanario
        self.pared(42, 72, 42, 76.5, 16.0, col, [])
        self.pared(37.5, 76.5, 42, 76.5, 16.0, col, [], ext=-1)
        k.caja(39.75, 8.0, 72, 4.7, 8.0, 0.2, col)
        k.caja(37.5, 8.0, 74.25, 0.2, 8.0, 4.5, col)
        k.losa(37.35, 71.85, 42.15, 76.65, 16.0, 0.3, (170, 150, 120))
        k.deco(39.75, 16.3, 74.25, 2.6, 1.6, 2.6, (200, 170, 120))
        k.deco(39.75, 17.9, 74.25, 0.15, 1.6, 0.15, (60, 50, 40))
        k.deco(39.75, 18.8, 74.25, 0.9, 0.15, 0.15, (60, 50, 40))
        for x, z, sx, sz in ((39.75, 71.88, 1.4, 0.05), (39.75, 76.62, 1.4, 0.05), (42.12, 74.25, 0.05, 1.4)):
            k.deco(x, 12.5, z, sx, 2.2, sz, (30, 26, 24))
        k.deco(39.75, 12.4, 74.25, 1.0, 1.1, 1.0, (150, 120, 50))                     # campana
        k.deco(39.75, 1.0, 74.25, 0.03, 11.4, 0.03, (180, 160, 120))                   # cuerda
        for yy in range(1, 14, 1):                                                      # escalera de mano
            k.deco(41.85, yy * 1.0, 73.2, 0.06, 0.05, 0.6, (90, 66, 44))
        self.calaverita(41.3, 0.6, 76.0, yaw=-PI * 0.75)
        # techo y fachada
        k.losa(22.35, 71.85, 37.65, 108.15, 8.0, 0.25, (150, 120, 96))
        for w, h in ((12, 1.0), (8, 2.0), (4, 3.0)):
            k.deco(30, 8.0, 72, w, h, 0.4, col)
        k.deco(30, 11.0, 72, 0.25, 1.8, 0.25, (60, 50, 40))
        k.deco(30, 12.1, 72, 1.0, 0.2, 0.25, (60, 50, 40))
        k.deco(30, 5.0, 71.85, 1.6, 1.6, 0.06, (60, 90, 150))                        # rosetón
        self.plano(22.5, 72, 37.5, 108, 0.02, (150, 120, 100))
        _letrero(k, "PARROQUIA DE SAN JUDAS", 30, 3.0, 71.8, PI, paso=0.11, col=(70, 50, 40))
        # bancas
        for z in (76.5, 79.5, 82.5, 85.5, 88.5, 91.5):
            for xa, xb in ((23.6, 28.9), (31.1, 36.4)):
                k.caja((xa + xb) / 2, 0, z, xb - xa, 0.5, 0.5, (110, 76, 48))
                k.deco((xa + xb) / 2, 0.5, z + 0.22, xb - xa, 0.45, 0.06, (110, 76, 48))
        k.caja(30, 0, 98, 6, 1.0, 1.6, (230, 226, 214))
        k.deco(30, 0.0, 96.6, 8, 0.25, 1.2, (200, 190, 170))
        k.deco(30, 1.0, 101.8, 7, 5.5, 0.2, (190, 150, 60))
        k.deco(30, 3.0, 101.6, 0.25, 2.4, 0.1, (80, 60, 40))
        k.deco(30, 4.2, 101.6, 1.3, 0.25, 0.1, (80, 60, 40))
        for dx in (-2, -1, 1, 2):
            k.deco(30 + dx, 1.0, 98, 0.06, 0.3, 0.06, (240, 230, 200))
        # sacristia
        self.mueble(MUNDO, 25.0, 107.3, 0, -1, "armario", L)
        self.mueble(MUNDO, 27.6, 107.4, 0, -1, "cajon", L)
        self.mueble(MUNDO, 31.0, 107.4, 0, -1, "alacena", L)
        self.mueble(MUNDO, 23.3, 104.5, 1, 0, "escritorio", L)
        # atrio
        for x in (13.5, 46.5):
            for z in (78, 92, 104):
                k.arbol(x, z, 0, 6.0)
        k.caja(15, 0, 72, 0.3, 2.6, 0.3, (200, 200, 196))
        k.deco(15, 1.8, 72, 1.2, 0.2, 0.2, (200, 200, 196))

    def palacio(self):
        k = self.k
        L = self.lugar("Palacio Municipal", "palacio", -30, 30, 22)
        self.plano(-51, 9, -9, 51, 0.002, (166, 156, 140))
        col, ci = (206, 176, 132), (222, 206, 180)
        a = 7.0
        self.pared(-46.5, 16.5, -13.5, 16.5, a, col, [(x, 1.5, "v") for x in (-42, -36, -24, -18)])
        self.pared(-46.5, 43.5, -13.5, 43.5, a, col, [(x, 1.5, "v") for x in (-42, -36, -24, -18)])
        self.pared(-46.5, 16.5, -46.5, 43.5, a, col, [(21, 1.5, "v"), (30, 1.5, "v"), (39, 1.5, "v")])
        self.pared(-13.5, 16.5, -13.5, 43.5, a, col, [(30, 3.4, "p"), (19.5, 1.5, "v"), (22.5, 1.5, "v"),
                                                       (37.5, 1.5, "v"), (40.5, 1.5, "v")])
        self.pared(-46.5, 25.5, -13.5, 25.5, a, ci, [(-37.5, 2.3, "p"), (-21, 2.3, "p")], ext=-1)
        self.pared(-46.5, 34.5, -13.5, 34.5, a, ci, [(-37.5, 2.3, "p"), (-21, 2.3, "p")], ext=-1)
        self.pared(-30, 16.5, -30, 25.5, a, ci, [], ext=-1)
        self.pared(-30, 34.5, -30, 43.5, a, ci, [], ext=-1)
        self.plano(-46.5, 16.5, -13.5, 43.5, 0.02, (150, 110, 90))
        k.losa(-46.65, 16.35, -13.35, 43.65, a, 0.25, (150, 130, 110))
        # fachada: portal, ventanas altas, reloj
        for z in (18.0, 22.5, 27.0, 33.0, 37.5, 42.0):
            k.caja(-11.25, 0, z, 0.4, 4.0, 0.4, col)
        k.deco(-11.4, 4.0, 30, 4.2, 0.35, 27.3, col)
        for z in (19.5, 22.5, 27.0, 33.0, 37.5, 40.5):
            k.deco(-13.42, 4.6, z, 0.05, 1.4, 1.0, (40, 46, 56))
        _letrero(k, "PALACIO MUNICIPAL", -13.33, 5.6, 30, PI / 2, paso=0.12, col=(60, 40, 30))
        k.deco(-13.5, 7.0, 30, 0.4, 2.0, 3.0, col)
        k.deco(-13.25, 7.5, 30, 0.05, 1.1, 1.1, (236, 232, 220))
        k.deco(-13.2, 8.05, 30.15, 0.03, 0.45, 0.05, (30, 30, 30))
        k.caja(-10.5, 0, 46.5, 0.15, 9.0, 0.15, (200, 200, 200))
        for i, cc in enumerate(((30, 110, 60), (235, 235, 230), (190, 40, 40))):
            k.deco(-10.5, 7.6, 46.95 + i * 0.5, 0.03, 0.9, 0.5, cc)
        # oficinas
        k.caja(-38.25, 0, 39.0, 6.0, 0.78, 1.6, (110, 76, 48))
        self.mueble(MUNDO, -44.0, 42.7, 0, -1, "escritorio", L)
        self.mueble(MUNDO, -45.9, 38.0, 1, 0, "estante", L, color=(120, 90, 60))
        self.mueble(MUNDO, -22.0, 42.7, 0, -1, "escritorio", L)
        self.mueble(MUNDO, -29.3, 40.5, 1, 0, "armario", L)
        self.mueble(MUNDO, -17.0, 42.9, 0, -1, "cajon", L)
        self.mueble(MUNDO, -44.0, 17.1, 0, 1, "estante", L, color=(120, 90, 60))
        self.mueble(MUNDO, -41.4, 17.1, 0, 1, "estante", L, color=(120, 90, 60))
        self.mueble(MUNDO, -30.8, 20.5, -1, 0, "escritorio", L)
        self.mueble(MUNDO, -22.0, 17.3, 0, 1, "escritorio", L)
        self.mueble(MUNDO, -29.3, 20.0, 1, 0, "armario", L)
        self.basura(-25, 30, 5, 3)

    def comisaria(self):
        k = self.k
        L = self.lugar("Comisaria Municipal", "comisaria", -31.5, -36, 18)
        self.plano(-51, -51, -9, -9, 0.002, (124, 122, 118))
        col, ci = (200, 204, 210), (214, 216, 220)
        a = 4.0
        self.pared(-46.5, -25.5, -16.5, -25.5, a, col, [(-31.5, 2.3, "p"), (-43.5, 1.5, "v"), (-40.5, 1.5, "v"),
                                                         (-35.25, 1.5, "v"), (-27.75, 1.5, "v"), (-21, 1.5, "v")],
                   tablas=0.6)
        self.pared(-46.5, -46.5, -16.5, -46.5, a, col, [(-31.5, 0.8, "v")])
        self.pared(-46.5, -46.5, -46.5, -25.5, a, col, [(-30, 1.5, "v"), (-37.5, 1.5, "v")], tablas=0.6)
        self.pared(-16.5, -46.5, -16.5, -25.5, a, col, [(-37.5, 2.3, "p"), (-30, 1.5, "v")], tablas=0.6)
        self.pared(-46.5, -34.5, -16.5, -34.5, a, ci, [(-31.5, 2.3, "p")], ext=-1)
        self.pared(-37.5, -34.5, -37.5, -25.5, a, ci, [(-30, 2.3, "p")], ext=-1)
        self.pared(-25.5, -34.5, -25.5, -25.5, a, ci, [(-30, 2.3, "p")], ext=-1)
        self.pared(-46.5, -40.5, -16.5, -40.5, a, ci, [(-42, 2.3, "p"), (-31.5, 2.3, "p"), (-21, 2.3, "p")], ext=-1)
        self.pared(-37.5, -46.5, -37.5, -40.5, a, ci, [], ext=-1)
        self.pared(-25.5, -46.5, -25.5, -40.5, a, ci, [], ext=-1)
        self.plano(-46.5, -46.5, -16.5, -25.5, 0.02, (150, 150, 146))
        k.losa(-46.65, -46.65, -16.35, -25.35, a, 0.22, (110, 110, 112))
        k.deco(-31.5, a - 1.0, -25.38, 30, 0.8, 0.06, (30, 60, 130))
        _letrero(k, "COMISARIA MUNICIPAL", -31.5, a - 0.85, -25.42, 0.0, paso=0.11, col=(240, 240, 240))
        # oficina
        self.mueble(MUNDO, -45.7, -32.5, 1, 0, "escritorio", L)
        self.mueble(MUNDO, -45.7, -28.0, 1, 0, "escritorio", L)
        self.mueble(MUNDO, -44.0, -33.8, 0, 1, "armario", L)
        self.mueble(MUNDO, -41.5, -33.9, 0, 1, "cajon", L)
        # recepcion
        self.mueble(MUNDO, -26.3, -33.0, -1, 0, "mostrador", L)
        k.caja(-36.9, 0, -27.0, 0.5, 0.45, 2.0, (60, 60, 64))
        # vestidores
        for x in (-24.0, -23.0, -22.0):
            self.mueble(MUNDO, x, -33.9, 0, 1, "casillero", L, ancho=0.95)
        for z in (-33.0, -32.0):
            self.mueble(MUNDO, -17.1, z, -1, 0, "casillero", L, ancho=0.95)
        # armeria
        for x in (-45.3, -43.9, -42.5):
            self.mueble(MUNDO, x, -45.95, 0, 1, "armero", L)
        self.mueble(MUNDO, -45.5, -42.5, 1, 0, "caja", L, color=(70, 80, 56))
        self.mueble(MUNDO, -38.1, -44.0, -1, 0, "casillero", L)
        # celdas
        for x in (-35.5, -27.5):
            k.caja(x, 0, -45.6, 2.0, 0.5, 1.0, (90, 90, 96))
            k.deco(x, 1.4, -45.6, 2.0, 0.08, 1.0, (90, 90, 96))
        for i in range(14):
            x = -37.2 + i * 0.42
            if abs(x + 31.5) > 1.3:
                k.deco(x, 0, -40.32, 0.05, 2.3, 0.05, (40, 40, 44))
        # evidencias
        self.mueble(MUNDO, -23.0, -45.9, 0, 1, "estante", L)
        self.mueble(MUNDO, -19.6, -45.9, 0, 1, "estante", L)
        self.mueble(MUNDO, -17.3, -42.5, -1, 0, "escritorio", L)
        # patio: patrullas y costales
        self.costales(-46, -21, -35, -21)
        self.costales(-28, -21, -17, -21)
        for x, yaw in ((-40.0, PI / 2), (-21.0, PI / 2 + 0.3)):
            k.sedan(x, -15, yaw, (230, 230, 230))
            k.deco(x, 1.15, -15, 0.3, 0.12, 1.2, (40, 40, 160) if x < -30 else (200, 30, 30), yaw=yaw, emis=1.0)
        self.k.luz(-40.0, 2.0, -15, 7.0, (0.4, 0.5, 1.6))
        self.contenedor(-40.0 - 2.25, 0.6, -15, "cajuela", L, -PI / 2)

    def supermercado(self):
        k = self.k
        L = self.lugar("Supermercado La Canasta", "supermercado", 30, -37.5, 22)
        self.plano(9, -51, 51, -9, 0.002, (64, 64, 68))
        col, ci = (222, 220, 210), (230, 228, 220)
        a = 5.5
        self.pared(12, -27, 48, -27, a, col, [(21, 3.4, "p"), (39, 3.4, "p"), (16.2, 5.8, "e"), (30, 7.0, "e"),
                                               (44.6, 5.0, "e")], tablas=0.3)
        self.pared(12, -48, 48, -48, a, col, [])
        self.pared(12, -48, 12, -27, a, col, [])
        self.pared(48, -48, 48, -27, a, col, [(-37.5, 2.3, "p")])
        self.pared(40.5, -48, 40.5, -42, a, ci, [(-43.5, 2.3, "p")], ext=-1)
        self.pared(40.5, -42, 48, -42, a, ci, [], ext=-1)
        self.plano(12, -48, 48, -27, 0.02, (200, 198, 190))
        k.losa(11.85, -48.15, 48.15, -26.85, a, 0.25, (130, 130, 128))
        k.deco(30, a - 1.4, -26.88, 36, 1.3, 0.06, (200, 40, 40))
        _letrero(k, "SUPERMERCADO LA CANASTA", 30, a - 1.15, -26.82, 0.0, paso=0.16, col=(250, 240, 220))
        for x in (16.5, 25.5, 34.5, 43.5):
            self.mueble(MUNDO, x + 0.35, -31.2, 1, 0, "mostrador", L, ancho=2.0)
            k.deco(x, 1.0, -30.6, 0.4, 0.3, 0.35, (40, 40, 44))
        rng = self.rng
        for z in (-36.0, -40.5, -45.0):
            for xa, xb in ((13.5, 27.0), (31.5, 39.0)):
                k.caja((xa + xb) / 2, 0, z, xb - xa, 1.7, 0.9, (150, 152, 158))
                for s in (-1, 1):
                    for yy in (0.35, 0.95):
                        k.deco((xa + xb) / 2, yy, z + s * 0.46, xb - xa - 0.2, 0.32, 0.02, rng.choice(PRODUCTOS))
                    pts = [(xa + xb) / 2] if xb - xa < 9 else [xa + (xb - xa) / 4, xa + 3 * (xb - xa) / 4]
                    for px in pts:
                        self.contenedor(px, 0.85, z + s * 0.45, "estante", L, 0.0 if s > 0 else PI)
        for x in (15.5, 19.5, 23.5, 27.5, 31.5):
            self.mueble(MUNDO, x, -47.2, 0, 1, "refri", L, ancho=1.8, color=(200, 210, 220))
        for x in (42.2, 43.9, 45.6):
            self.mueble(MUNDO, x, -47.0, 0, 1, "caja", L)
        self.mueble(MUNDO, 47.0, -44.5, -1, 0, "caja", L)
        # estacionamiento
        for x in range(13, 50, 3):
            k.deco(x, 0.012, -15, 0.12, 0.004, 4.6, (220, 220, 220), var=0.0)
        for x, yaw in ((17.5, 0.05), (23.5, PI), (35.5, 0.1), (44.5, PI + 0.2)):
            self.auto(x, -15, yaw)
        for _ in range(7):
            x, z = rng.uniform(14, 48), rng.uniform(-25, -11)
            k.deco(x, 0.2, z, 0.6, 0.7, 0.9, (170, 170, 176), yaw=rng.uniform(0, 3))
        self.basura(30, -24, 8, 4)

    def hospital(self):
        k = self.k
        L = self.lugar("Hospital General San Judas", "hospital", 90, -33, 24)
        self.plano(69, -51, 111, -9, 0.002, (126, 126, 124))
        col, ci = (226, 226, 218), (214, 224, 218)
        a = 4.5
        self.pared(72, -21, 108, -21, a, col, [(90, 4.4, "p"), (76.5, 1.5, "v"), (81, 1.5, "v"), (99, 1.5, "v"),
                                                (103.5, 1.5, "v")], tablas=0.4)
        self.pared(72, -48, 108, -48, a, col, [(78, 1.5, "v"), (90, 1.5, "v"), (102, 1.5, "v")])
        self.pared(72, -48, 72, -21, a, col, [(-33, 2.3, "p"), (-25.5, 1.5, "v"), (-41.25, 1.5, "v")])
        self.pared(108, -48, 108, -21, a, col, [(-33, 2.3, "p"), (-25.5, 1.5, "v"), (-41.25, 1.5, "v")])
        self.pared(72, -30, 108, -30, a, ci, [(78, 2.3, "p"), (90, 4.4, "p"), (102, 2.3, "p")], ext=-1)
        self.pared(82.5, -30, 82.5, -21, a, ci, [(-25.5, 2.3, "p")], ext=-1)
        self.pared(97.5, -30, 97.5, -21, a, ci, [(-25.5, 2.3, "p")], ext=-1)
        self.pared(72, -34.5, 108, -34.5, a, ci, [(78, 2.3, "p"), (90, 2.3, "p"), (102, 2.3, "p")], ext=-1)
        self.pared(84, -48, 84, -34.5, a, ci, [], ext=-1)
        self.pared(96, -48, 96, -34.5, a, ci, [], ext=-1)
        self.plano(72, -48, 108, -21, 0.02, (196, 204, 200))
        k.losa(71.85, -48.15, 108.15, -20.85, a, 0.25, (150, 150, 148))
        k.deco(90, a - 1.3, -20.88, 22, 1.1, 0.06, (236, 236, 236))
        _letrero(k, "HOSPITAL GENERAL", 90, a - 1.15, -20.82, 0.0, paso=0.16, col=(180, 30, 30))
        k.deco(79, a - 1.4, -20.86, 1.2, 0.4, 0.05, (200, 30, 30))
        k.deco(79, a - 1.8, -20.86, 0.4, 1.2, 0.05, (200, 30, 30))
        k.caja(90, a, -34.5, 3.0, 1.2, 3.0, (120, 120, 120))                    # cuarto de maquinas en azotea
        # marquesina de urgencias + ambulancia
        for x in (86.5, 93.5):
            k.caja(x, 0, -16.5, 0.25, 2.9, 0.25, (200, 200, 200))
        k.deco(90, 2.9, -18.3, 8.0, 0.22, 5.6, (210, 210, 206))
        k.deco(90, 2.75, -15.47, 8.0, 0.4, 0.06, (236, 236, 236))
        _letrero(k, "URGENCIAS", 90, 2.72, -15.42, 0.0, paso=0.07, col=(200, 30, 30))
        k.grupo(80, 0, -14, PI / 2 + 0.2, [(0, 0.5, 0, 2.1, 2.2, 5.4, (236, 236, 232), "s"),
                                           (0, 1.4, 1.9, 2.14, 0.6, 1.0, (30, 36, 44), "d"),
                                           (0, 1.0, -0.3, 2.14, 0.25, 4.0, (200, 40, 40), "d"),
                                           (0.4, 2.7, 1.5, 0.5, 0.15, 0.3, (255, 40, 30), "e"),
                                           (-0.4, 2.7, 1.5, 0.5, 0.15, 0.3, (255, 40, 30), "e")]
                + self.k._ruedas(2.1, 1.7, 0.8))
        k.luz(90, 3.0, -18, 9.0, (1.6, 0.25, 0.2))
        self.contenedor(80 - math.sin(PI / 2 + 0.2) * 2.95, 0.9, -14 - math.cos(PI / 2 + 0.2) * 2.95, "botiquin",
                        L, PI / 2 + 0.2 + PI)
        # urgencias
        for z in (-27.5, -23.5):
            k.caja(72.6, 0, z, 1.0, 0.6, 2.0, (200, 200, 205))
            k.deco(72.6, 0.6, z, 0.95, 0.08, 1.9, (150, 190, 210))
            self.camas.append((72.6, z))
        self.mueble(MUNDO, 82.2, -28.5, -1, 0, "botiquin", L)
        self.mueble(MUNDO, 80.7, -29.4, 0, 1, "estante", L, ancho=2.0, color=(220, 222, 226))
        # recepcion
        self.mueble(MUNDO, 96.7, -28.2, -1, 0, "mostrador", L, ancho=2.0)
        k.caja(83.35, 0, -28.0, 0.5, 0.45, 3.0, (60, 90, 120))
        # farmacia interna
        self.mueble(MUNDO, 107.4, -28.3, -1, 0, "estante", L, color=(220, 222, 226))
        self.mueble(MUNDO, 107.4, -25.8, -1, 0, "estante", L, color=(220, 222, 226))
        self.mueble(MUNDO, 105.0, -29.7, 0, 1, "botiquin", L)
        self.mueble(MUNDO, 106.5, -29.7, 0, 1, "botiquin", L)
        # sala A
        for x in (74.0, 77.5, 81.0, 98.0, 101.5, 105.0):
            k.caja(x, 0, -47.4, 2.0, 0.6, 1.0, (200, 200, 205))
            k.deco(x - 0.1, 0.6, -47.4, 1.7, 0.08, 0.95, (150, 190, 210))
            k.deco(x + 0.75, 0.6, -47.4, 0.4, 0.12, 0.8, (236, 236, 232))
            self.camas.append((x, -47.4))
        for x in (72.6, 107.4):
            k.caja(x, 0, -40.5, 1.0, 0.6, 2.0, (200, 200, 205))
            k.deco(x, 0.6, -40.5, 0.95, 0.08, 1.9, (150, 190, 210))
            self.camas.append((x, -40.5))
        self.mueble(MUNDO, 83.7, -40.5, -1, 0, "botiquin", L)
        # quirofano
        k.caja(90, 0, -42, 1.0, 0.9, 2.2, (170, 180, 186))
        k.deco(90, 3.6, -42, 1.4, 0.15, 1.4, (220, 220, 210), emis=0.0)
        self.mueble(MUNDO, 87.0, -47.7, 0, 1, "botiquin", L)
        self.mueble(MUNDO, 93.0, -47.7, 0, 1, "botiquin", L)
        self.mueble(MUNDO, 95.4, -44.5, -1, 0, "estante", L, color=(220, 222, 226))
        # sala B
        self.mueble(MUNDO, 96.6, -38.5, 1, 0, "casillero", L)
        self.mueble(MUNDO, 96.6, -37.5, 1, 0, "casillero", L)
        for x in (78, 90, 102):
            k.caja(x - 3.0, 0, -32.25, 1.8, 0.45, 0.45, (60, 90, 120))
        for _ in range(4):
            self.basura(self.rng.uniform(74, 106), -32.25, 1, 0.3)

    def helipuerto(self):
        k = self.k
        x, z = 150.0, -30.0
        self.plano(129, -51, 171, -9, 0.002, (138, 138, 134))
        k.deco(x, 0.008, z, 20, 0.004, 20, (110, 110, 108), var=0.0)
        b = (236, 236, 230)
        k.deco(x - 2, 0.014, z, 0.8, 0.004, 6.0, b, var=0.0)
        k.deco(x + 2, 0.014, z, 0.8, 0.004, 6.0, b, var=0.0)
        k.deco(x, 0.014, z, 3.4, 0.004, 0.8, b, var=0.0)
        for i in range(16):
            a = i * PI / 8
            k.deco(x + math.cos(a) * 8.6, 0.014, z + math.sin(a) * 8.6, 2.2, 0.004, 0.5, (230, 200, 40),
                   yaw=-a + PI / 2, var=0.0)
        k.caja(130.5, 0, -49.5, 0.12, 5.0, 0.12, (200, 200, 200))
        k.deco(131.2, 4.3, -49.5, 1.4, 0.5, 0.5, (240, 120, 30))
        self._letrero_tabla("HELIPUERTO", 132.0, -11.0, 0.0, alto=1.3, col=(30, 30, 30))

    def comercio_bloque(self, i, j, tiendas, casas_norte=True):
        """Manzana con locales en la fila sur (frente a la calle sur) y casas en la fila norte."""
        cx, cz = -210 + 60 * i, -210 + 60 * j
        self.plano(cx - 21, cz - 21, cx + 21, cz + 21, 0.002, (150, 144, 132))
        for u0, W, D, tipo, nombre, kw in tiendas:
            M = Marco(cx - 21 + u0, cz - 19.5, cx - 21 + u0 + W, cz - 19.5 + D, "s")
            x, z = M.p(W / 2, D / 2)
            L = self.lugar(nombre.title(), tipo, x, z, max(W, D) * 0.7)
            self.comercio(M, tipo, nombre, L, **kw)
            self.basura(*M.p(W * 0.3, -1.0), 3, 0.6)
        if casas_norte:
            for u0 in (0, 15, 30):
                self.lote_casa(i, j, "n", u0)

    def ferreteria_armeria(self):
        verde = dict(der=("estante",), fondo_items=("caja", "caja", "estante"))
        self.comercio_bloque(5, 5, [
            (0, 16.5, 13.5, "ferreteria", "FERRETERIA EL TORNILLO",
             dict(der=("estante",), fondo_items=("caja", "caja", "caja"), banda=(220, 150, 30))),
            (19.5, 12, 13.5, "armeria", "ARMAS Y DEPORTES EL VENADO",
             dict(der=("armero",), izq_extra=("armero",), medio=None, fondo_items=("armero", "caja"),
                  banda=(70, 80, 50), tablas=0.9)),
        ])
        del verde
        # cabeza de venado sobre la puerta de la armeria
        k = self.k
        x, z = 94.5, 70.25
        k.deco(x, 3.85, z, 0.5, 0.5, 0.3, (130, 90, 60))
        k.deco(x, 4.3, z, 0.9, 0.4, 0.06, (200, 180, 140))
        # local cerrado en la esquina
        self.caja_l(Marco(102, 70.5, 111, 81, "s"), 0, 0, 9, 10.5, -0.1, 3.7, (190, 180, 160))
        k.deco(106.5, 0.0, 70.42, 4.0, 2.4, 0.06, (120, 120, 124))

    def centro_sur(self):
        self.comercio_bloque(5, 4, [
            (0, 15, 13.5, "farmacia", "FARMACIA SAN RAFAEL",
             dict(der=("estante",), izq_extra=("botiquin", "botiquin"), fondo_items=("botiquin", "caja", "caja"),
                  banda=(40, 140, 80))),
            (18, 12, 13.5, "restaurante", "TAQUERIA EL GUERO",
             dict(der=("refri",), medio="mesas", fondo_items=("refri", "alacena", "alacena"), banda=(200, 60, 40))),
            (31.5, 10.5, 13.5, "supermercado", "ABARROTES LUPITA",
             dict(der=("estante", "refri"), fondo_items=("caja", "caja"), banda=(60, 90, 170))),
        ])

    def bar_bloque(self):
        self.comercio_bloque(3, 5, [
            (0, 15, 13.5, "bar", "CANTINA LA ULTIMA COPA",
             dict(der=("alacena", "refri"), izq="mostrador", medio="mesas", fondo_items=("caja", "refri", "caja"),
                  banda=(120, 30, 30))),
            (18, 12, 13.5, "restaurante", "FONDA DONA CHELA",
             dict(der=("alacena",), medio="mesas", fondo_items=("refri", "alacena"), banda=(230, 170, 40))),
            (31.5, 10.5, 10.5, "oficina", "DESPACHO LIC ARAGON",
             dict(der=("escritorio", "escritorio"), izq="armario", medio=None, fondo_items=None,
                  banda=(60, 60, 70))),
        ])

    def farmacia2(self):
        cx, cz = 30, 150
        self.plano(cx - 21, cz - 21, cx + 21, cz + 21, 0.002, (126, 116, 88))
        M = Marco(9, 130.5, 22.5, 144, "s")
        L = self.lugar("Farmacia del Valle", "farmacia", *M.p(6.75, 6.75), 10)
        self.comercio(M, "farmacia", "FARMACIA DEL VALLE", L, der=("estante",), izq_extra=("botiquin",),
                      fondo_items=("botiquin", "caja"), banda=(40, 140, 80))
        for u0 in (15, 30):
            self.lote_casa(4, 6, "s", u0)
        for u0 in (0, 15, 30):
            self.lote_casa(4, 6, "n", u0)

    def mall(self):
        k, rng = self.k, self.rng
        L = self.lugar("Centro Comercial Plaza Las Fuentes", "centro_comercial", 150, 30.75, 26)
        self.plano(129, 9, 171, 51, 0.002, (150, 146, 140))
        col, ci = (214, 206, 190), (228, 224, 214)
        a = 7.0
        self.pared(130.5, 12, 169.5, 12, a, col, [(150, 6.4, "p"), (136.5, 3.0, "e"), (163.5, 3.0, "e")],
                   tablas=0.5)
        self.pared(130.5, 49.5, 169.5, 49.5, a, col, [(150, 6.4, "p")])
        self.pared(130.5, 12, 130.5, 49.5, a, col, [])
        self.pared(169.5, 12, 169.5, 49.5, a, col, [])
        for x in (145.5, 154.5):
            self.pared(x, 12, x, 49.5, a, ci, [(18, 4.4, "p"), (30, 4.4, "p"), (42, 4.4, "p")], ext=-1)
        for xa, xb in ((130.5, 145.5), (154.5, 169.5)):
            for z in (24, 36):
                self.pared(xa, z, xb, z, a, ci, [], ext=-1)
        self.plano(130.5, 12, 169.5, 49.5, 0.02, (196, 190, 180))
        k.losa(130.35, 11.85, 169.65, 49.65, a, 0.3, (140, 140, 138))
        for z, yaw in ((11.88, PI), (49.62, 0.0)):
            k.deco(150, 4.6, z, 20, 1.6, 0.06, (40, 80, 150))
            _letrero(k, "PLAZA LAS FUENTES", 150, 4.85, z + (-0.06 if yaw else 0.06), yaw, paso=0.18,
                     col=(250, 250, 240))
        # pasillo: fuente y bancas
        k.caja(150, 0, 30, 3.0, 0.45, 3.0, (170, 170, 176))
        k.deco(150, 0.45, 30, 2.6, 0.02, 2.6, (60, 90, 110))
        k.deco(150, 0.45, 30, 0.4, 1.4, 0.4, (170, 170, 176))
        for z in (20.0, 40.0):
            k.caja(150, 0, z, 0.5, 0.45, 2.2, (90, 70, 50))
        for _ in range(6):
            self.basura(rng.uniform(147, 153), rng.uniform(14, 47), 1, 0.3)
        locales = [((130.5, 12, 145.5, 24), "e", 6.0, "ROPA LA MODA",
                    dict(der=("estante",), fondo_items=("caja", "caja"))),
                   ((130.5, 24, 145.5, 36), "e", 6.0, "ELECTRONICA DIGITAL",
                    dict(der=("estante",), fondo_items=("caja", "caja"))),
                   ((130.5, 36, 145.5, 49.5), "e", 6.0, "ZAPATERIA PASOS",
                    dict(der=("estante",), fondo_items=("caja",))),
                   ((154.5, 12, 169.5, 24), "o", 6.0, "CAFETERIA AROMA",
                    dict(der=("refri",), medio="mesas", fondo_items=("refri", "alacena"))),
                   ((154.5, 24, 169.5, 36), "o", 6.0, "DEPORTES OLIMPO",
                    dict(der=("estante",), fondo_items=("caja", "caja"))),
                   ((154.5, 36, 169.5, 49.5), "o", 7.5, "JUGUETERIA EL TROMPO",
                    dict(der=("estante",), fondo_items=("caja",)))]
        for rect, fr, pu, nombre, kw in locales:
            M = Marco(*rect, fr)
            self.comercio(M, "centro_comercial", nombre, L, alto=a, paredes=False, puerta_u=pu, **kw)
            banda = rng.choice([(180, 40, 40), (40, 110, 60), (40, 80, 150), (200, 150, 40), (120, 60, 120)])
            self.deco_l(M, 0.6, -0.16, M.W - 0.6, -0.1, 2.75, 0.75, banda)
            self.rotulo(M, nombre, M.W / 2, 2.85, color=(245, 242, 230), paso=0.09, ancho_max=M.W - 1.6, v=-0.19)
            if nombre.startswith("ROPA"):
                self.maniqui(M, 3.0, 1.6)
            if nombre.startswith("JUGUETERIA"):
                x, z = M.p(M.W - 1.0, M.D - 1.0)
                self.calaverita(x, 0.7, z, yaw=M.yaw(-1, -1))
        # estacionamiento norte
        self.plano(129, 69, 171, 111, 0.002, (60, 60, 64))
        for z in (78, 96):
            for x in range(131, 170, 3):
                k.deco(x, 0.012, z, 0.12, 0.004, 4.6, (220, 220, 220), var=0.0)
        for x, z, yaw in ((133, 78, 0.0), (140.5, 96, PI), (158, 78, 0.1), (164, 96, PI + 0.1), (146, 104, 1.2)):
            self.auto(x, z, yaw)
        self.lugar("Estacionamiento Plaza Las Fuentes", "centro_comercial", 150, 90, 20)
        for _ in range(8):
            k.deco(rng.uniform(132, 168), 0.2, rng.uniform(72, 108), 0.6, 0.7, 0.9, (170, 170, 176),
                   yaw=rng.uniform(0, 3))

    def maniqui(self, M, u, v):
        k = self.k
        x, z = M.p(u, v)
        yaw = M.yaw(0, -1) + 0.5
        piel = (226, 214, 200)
        k.deco(x, 0, z, 0.35, 0.06, 0.35, (40, 40, 40), yaw=yaw)
        k.deco(x, 0.06, z, 0.05, 0.85, 0.05, (60, 60, 60), yaw=yaw)
        k.deco(x, 0.85, z, 0.36, 0.6, 0.22, (120, 30, 40), yaw=yaw)
        k.deco(x, 1.45, z, 0.4, 0.06, 0.24, (120, 30, 40), yaw=yaw)
        fx, fz = math.sin(yaw), math.cos(yaw)
        rx, rz = math.cos(yaw), -math.sin(yaw)
        k.deco(x - rx * 0.26, 0.9, z - rz * 0.26, 0.09, 0.6, 0.09, piel, yaw=yaw)
        k.deco(x + rx * 0.26 + fx * 0.2, 1.5, z + rz * 0.26 + fz * 0.2, 0.09, 0.09, 0.55, piel, yaw=yaw)
        k.deco(x, 1.5, z, 0.1, 0.12, 0.1, piel, yaw=yaw)
        k.deco(x, 1.62, z, 0.24, 0.3, 0.24, piel, yaw=yaw + 0.4)
        k.deco(x + fx * 0.12, 1.76, z + fz * 0.12, 0.05, 0.05, 0.02, (20, 20, 20), yaw=yaw)
        self.secretos.append(dict(tipo="maniqui", x=round(x, 2), y=1.2, z=round(z, 2)))

    def escuela(self):
        k = self.k
        L = self.lugar("Escuela Primaria El Porvenir", "escuela", -30, 212, 24)
        self.plano(-51, 189, -9, 231, 0.002, (150, 140, 116))
        cerca = (196, 190, 176)
        self.pared(-51, 189, -9, 189, 2.0, cerca, [(-30, 4.4, "a")], g=0.25)
        self.pared(-51, 231, -9, 231, 2.0, cerca, [], g=0.25)
        self.pared(-51, 189, -51, 231, 2.0, cerca, [], g=0.25)
        self.pared(-9, 189, -9, 231, 2.0, cerca, [], g=0.25)
        col, ci = (226, 214, 160), (236, 230, 206)
        a = 3.2
        hue_f, hue_t = [], []
        for x0 in (-48, -36, -24):
            hue_f += [(x0 + 6, 2.3, "p"), (x0 + 2.25, 1.5, "v"), (x0 + 9.75, 1.5, "v")]
            hue_t += [(x0 + 2.25, 1.5, "v"), (x0 + 9.75, 1.5, "v")]
        self.pared(-48, 219, -12, 219, a, col, hue_f, tablas=0.2)
        self.pared(-48, 229.5, -12, 229.5, a, col, hue_t)
        self.pared(-48, 219, -48, 229.5, a, col, [])
        self.pared(-12, 219, -12, 229.5, a, col, [])
        for x in (-36, -24):
            self.pared(x, 219, x, 229.5, a, ci, [], ext=-1)
        self.plano(-48, 219, -12, 229.5, 0.02, (170, 160, 140))
        k.losa(-48.15, 218.85, -11.85, 229.65, a, 0.22, (140, 130, 120))
        k.deco(-30, a - 0.9, 218.86, 36, 0.7, 0.06, (120, 40, 40))
        _letrero(k, "ESCUELA PRIMARIA EL PORVENIR", -30, a - 0.8, 218.82, PI, paso=0.11, col=(240, 236, 220))
        for x0 in (-48, -36, -24):
            k.deco(x0 + 6, 1.0, 229.37, 5.0, 1.2, 0.05, (40, 70, 50))
            self.mueble(MUNDO, x0 + 11.2, 227.0, -1, 0, "escritorio", L)
            for z in (222.0, 225.0):
                for dx in (3.0, 6.0, 9.0):
                    k.caja(x0 + dx, 0, z, 0.6, 0.62, 0.5, (150, 120, 80))
        self.mueble(MUNDO, -35.4, 221.6, 1, 0, "casillero", L)
        self.mueble(MUNDO, -35.4, 222.6, 1, 0, "casillero", L)
        self.mueble(MUNDO, -23.4, 223.0, 1, 0, "estante", L, color=(140, 100, 70))
        # direccion / enfermeria
        self.pared(-48, 192, -36, 192, 3.0, col, [(-42, 1.5, "v")])
        self.pared(-48, 201, -36, 201, 3.0, col, [(-42, 2.3, "p"), (-45.75, 1.2, "v"), (-38.25, 1.2, "v")])
        self.pared(-48, 192, -48, 201, 3.0, col, [])
        self.pared(-36, 192, -36, 201, 3.0, col, [])
        self.plano(-48, 192, -36, 201, 0.02, (170, 160, 140))
        k.losa(-48.15, 191.85, -35.85, 201.15, 3.0, 0.22, (140, 130, 120))
        self.mueble(MUNDO, -44.0, 192.8, 0, 1, "escritorio", L)
        self.mueble(MUNDO, -36.7, 196.5, -1, 0, "armario", L)
        self.mueble(MUNDO, -47.7, 197.0, 1, 0, "botiquin", L)
        _letrero(k, "DIRECCION", -42, 2.45, 201.14, 0.0, paso=0.08, col=(60, 40, 30))
        # patio: cancha
        k.deco(-24, 0.008, 204, 18, 0.004, 21, (110, 120, 130), var=0.0)
        for z in (195.0, 213.0):
            k.caja(-24, 0, z, 0.15, 3.0, 0.15, (200, 200, 200))
            k.deco(-24, 2.9, z + (0.4 if z < 200 else -0.4), 1.4, 0.9, 0.06, (236, 236, 236))
        k.caja(-42, 0, 210, 0.15, 8.0, 0.15, (200, 200, 200))
        for x in (-34.6, -25.4):
            k.deco(x, 0, 188.75, 0.12, 3.2, 0.12, (120, 120, 120))
        k.deco(-30, 2.25, 188.75, 9.4, 0.9, 0.06, (236, 232, 220))
        _letrero(k, "ESC. PRIM. EL PORVENIR", -30, 2.42, 188.7, PI, paso=0.1, col=(120, 40, 40))
        self.basura(-30, 205, 6, 5)

    # ====================================================================== periferia urbana
    def gasolinera(self, rect, frente, nombre, taller):
        k, rng = self.k, self.rng
        M = Marco(*rect, frente)
        x0, z0, x1, z1 = rect
        self.plano(x0, z0, x1, z1, 0.002, (120, 112, 92))
        fx0, fz0, fx1, fz1 = M.rect(0, 0, 42, 21)
        self.plano(fx0, fz0, fx1, fz1, 0.006, (150, 148, 142))
        L = self.lugar(f"Gasolinera {nombre.title()}", "gasolinera", *M.p(21, 15), 22)
        for u, v in ((12, 6), (12, 13.5), (30, 6), (30, 13.5)):
            px, pz = M.p(u, v)
            k.caja(px, 0, pz, 0.45, 5.0, 0.45, (230, 230, 230))
        self.caja_l(M, 9, 3, 33, 16.5, 5.0, 0.6, (236, 236, 236))
        self.deco_l(M, 9, 2.9, 33, 3.0, 5.0, 0.6, (40, 140, 60))
        self.rotulo(M, nombre, 21, 5.12, color=(250, 250, 240), paso=0.11, v=2.86)
        for u in (18, 24):
            self.caja_l(M, 17.4 + (u - 18), 7.5, 18.6 + (u - 18), 12, 0, 0.2, (160, 160, 160), solida=False)
            for v in (8.25, 11.25):
                self.caja_l(M, u - 0.3, v - 0.25, u + 0.3, v + 0.25, 0.2, 1.5, (200, 40, 40))
        px, pz = M.p(3, 3)
        k.caja(px, 0, pz, 0.4, 8.0, 0.4, (200, 200, 200))
        k.deco(px, 6.4, pz, 2.6, 2.0, 0.4, (40, 140, 60), yaw=M.yaw(0, -1), emis=0.5)
        _letrero(k, "GAS", px + M.d(0, -1)[0] * 0.25, 7.3, pz + M.d(0, -1)[1] * 0.25, M.yaw(0, -1), paso=0.14,
                 col=(250, 250, 240), emis=0.6)
        k.luz(px, 6.0, pz, 9.0, (0.4, 1.3, 0.6))
        self.auto(*M.p(24, 4.5), M.yaw(1, 0), tipo="pickup", quemado=True)
        for u, v in ((36, 18), (37, 18.7), (36.5, 19.5)):
            k.barril(*M.p(u, v), 0, (40, 60, 140), explosivo=True)
        # tienda
        T = M.sub(3, 28.5, 15, 39)
        self.comercio(T, "gasolinera", "MINISUPER", L, alto=3.4, der=("refri", "estante"), fondo_items=None,
                      banda=(40, 140, 60))
        if taller:
            S = M.sub(21, 24, 39, 39)
            Lt = self.lugar("Taller Mecanico Hnos Ruiz", "taller", *S.p(9, 7.5), 12)
            col = (190, 186, 176)
            self.muro_l(S, 0, 0, 18, 0, 4.5, col, [(4.5, 5.0, "g"), (13.5, 5.0, "g")])
            self.muro_l(S, 0, 15, 18, 15, 4.5, col, [])
            self.muro_l(S, 0, 0, 0, 15, 4.5, col, [])
            self.muro_l(S, 18, 0, 18, 15, 4.5, col, [(9, 1.5, "v")])
            self.plano(*S.rect(0, 0, 18, 15), 0.02, (110, 108, 104))
            self.caja_l(S, -0.15, -0.15, 18.15, 15.15, 4.5, 0.22, (140, 140, 136))
            self.rotulo(S, "TALLER MECANICO HNOS RUIZ", 9, 3.55, color=(30, 30, 30), paso=0.1)
            for u in (3.0, 6.0):
                self.caja_l(S, u - 0.15, 5.5, u + 0.15, 9.5, 0, 1.4, (200, 170, 40))
            self.caja_l(S, 2.8, 5.2, 6.2, 9.8, 1.4, 0.15, (90, 90, 90))
            cx, cz = S.p(4.5, 7.5)
            k.sedan(cx, cz, S.yaw(0, 1), rng.choice(COL_AUTOS), y=1.55)
            k.pickup(*S.p(13.5, 7.5), S.yaw(0, 1), (140, 60, 40))
            for u in (2.0, 7.0, 11.0):
                self.mueble(S, u, 14.0, 0, -1, "caja", Lt, color=(180, 40, 30))
            self.mueble(S, 0.6, 11.5, 1, 0, "estante", Lt, color=(110, 110, 116))
            self.mueble(S, 17.4, 12.5, -1, 0, "caja", Lt, color=(60, 60, 64))
            for u, v in ((16.5, 2.0), (16.8, 3.0)):
                tx, tz = S.p(u, v)
                for h in range(3):
                    k.deco(tx, h * 0.3, tz, 0.75, 0.3, 0.75, (26, 26, 26))

    def radio(self):
        k = self.k
        L = self.lugar("Radio Valle 98.7 FM", "radio", 210, 205, 22)
        self.plano(189, 189, 231, 231, 0.002, (120, 116, 96))
        cerca = (170, 170, 168)
        self.pared(189, 189, 231, 189, 2.4, cerca, [(213, 4.4, "a")], g=0.25)
        self.pared(189, 231, 231, 231, 2.4, cerca, [], g=0.25)
        self.pared(189, 189, 189, 231, 2.4, cerca, [], g=0.25)
        self.pared(231, 189, 231, 231, 2.4, cerca, [], g=0.25)
        self.concertina(189.2, 231, 230.8, 231, y=2.4)
        col, ci = (200, 196, 186), (216, 212, 204)
        self.pared(192, 193.5, 210, 193.5, 4.0, col, [(196.5, 2.3, "p"), (205.5, 2.3, "p"), (199.5, 1.2, "v"),
                                                       (208.5, 1.0, "v")])
        self.pared(192, 204, 210, 204, 4.0, col, [(194.25, 1.0, "v")])
        self.pared(192, 193.5, 192, 204, 4.0, col, [])
        self.pared(210, 193.5, 210, 204, 4.0, col, [(201, 1.2, "v")])
        self.pared(201, 193.5, 201, 204, 4.0, ci, [(198, 2.3, "p")], ext=-1)
        self.plano(192, 193.5, 210, 204, 0.02, (130, 130, 140))
        k.losa(191.85, 193.35, 210.15, 204.15, 4.0, 0.22, (120, 120, 120))
        k.deco(201, 3.0, 193.37, 18, 0.9, 0.06, (40, 40, 60))
        _letrero(k, "RADIO VALLE 98.7 FM", 201, 3.1, 193.31, PI, paso=0.11, col=(250, 200, 60))
        k.deco(199, 4.2, 200, 1.6, 0.15, 1.6, (200, 200, 200), yaw=0.4)
        k.deco(199, 4.0, 200, 0.15, 1.0, 0.15, (120, 120, 120))
        # estudio
        self.mueble(MUNDO, 196.5, 203.2, 0, -1, "escritorio", L, ancho=2.4)
        self.mueble(MUNDO, 192.6, 199.5, 1, 0, "estante", L, color=(50, 50, 56))
        k.deco(195.0, 2.6, 203.85, 1.2, 0.4, 0.05, (90, 20, 20))
        _letrero(k, "AL AIRE", 195.0, 2.62, 203.82, PI, paso=0.05, col=(200, 60, 60))
        # oficina
        self.mueble(MUNDO, 209.2, 198.0, -1, 0, "escritorio", L)
        self.mueble(MUNDO, 205.5, 203.3, 0, -1, "armario", L)
        k.deco(209.3, 0, 203.3, 0.8, 1.0, 0.8, (80, 80, 84))
        self.calaverita(209.3, 1.0, 203.3, yaw=-PI * 0.75, pedestal=False)
        for yy in range(1, 4):
            k.deco(202.0, yy * 1.0, 203.85, 0.6, 0.05, 0.06, (120, 120, 120))
        # antena
        tx, tz = 222.0, 219.0
        for sx in (-1.2, 1.2):
            for sz in (-1.2, 1.2):
                k.caja(tx + sx, 0, tz + sz, 0.25, 42.0, 0.25, (190, 60, 40) if sx < 0 else (220, 220, 220))
        for i in range(1, 14):
            y = i * 3.0
            col_t = (190, 60, 40) if i % 2 else (230, 230, 230)
            for sx, sz, ax, az in ((0, 1.2, 2.5, 0.08), (0, -1.2, 2.5, 0.08), (1.2, 0, 0.08, 2.5), (-1.2, 0, 0.08, 2.5)):
                k.deco(tx + sx, y, tz + sz, ax, 0.08, az, col_t)
        k.deco(tx, 42.0, tz, 0.5, 0.4, 0.5, (255, 40, 30), emis=1.0)
        k.luz(tx, 41.0, tz, 12.0, (1.4, 0.2, 0.1))
        # transmisor
        k.caja(216, 0, 211.5, 1.6, 1.9, 0.8, (120, 126, 120))
        k.deco(216, 1.4, 211.08, 1.2, 0.3, 0.04, (30, 30, 30))
        k.deco(215.6, 1.5, 211.05, 0.08, 0.08, 0.03, (60, 255, 90), emis=1.0)
        k.deco(216.4, 0.4, 211.08, 0.5, 0.6, 0.04, (90, 96, 90))
        _letrero(k, "TX", 216, 1.0, 211.06, PI, paso=0.06, col=(240, 200, 60))
        k.caja(219, 0, 211.5, 1.2, 1.8, 1.2, (70, 90, 60))
        k.deco(219.5, 0.1, 215, 0.12, 0.12, 6.0, (20, 20, 20))
        self.rescate_tx = (216.0, 1.0, 211.1)
        self.contenedor(219, 0.9, 210.9, "caja", L, PI)
        self.auto(205.5, 222.0, 0.3, tipo="suv", quemado=False, cajuela=False)

    def cementerio(self):
        k, rng = self.k, self.rng
        L = self.lugar("Panteon Municipal", "cementerio", -210, 210, 24)
        self.plano(-231, 189, -189, 231, 0.002, (104, 104, 70))
        barda = (186, 176, 160)
        self.pared(-231, 189, -189, 189, 2.2, barda, [(-210, 4.4, "a")], g=0.3)
        self.pared(-231, 231, -189, 231, 2.2, barda, [], g=0.3)
        self.pared(-231, 189, -231, 231, 2.2, barda, [], g=0.3)
        self.pared(-189, 189, -189, 231, 2.2, barda, [], g=0.3)
        k.deco(-210, 0.008, 204, 3.0, 0.004, 30, (150, 140, 120), var=0.0)
        for x in (-212.6, -207.4):
            k.caja(x, 0, 189, 0.6, 3.2, 0.6, barda)
        k.deco(-210, 3.0, 189, 5.8, 0.5, 0.4, barda)
        _letrero(k, "PANTEON MUNICIPAL", -210, 3.05, 188.75, PI, paso=0.06, col=(60, 50, 40))
        especial = (-222.0, 213.0)
        for z in (195.0, 199.5, 204.0, 208.5, 213.0):
            for x in [-228 + 3 * i for i in range(13)]:
                if abs(x + 210) < 2:
                    continue
                if (x, z) == especial:
                    continue
                if rng.random() < 0.12:
                    continue
                k.deco(x, 0, z - 1.1, 0.9, rng.uniform(0.15, 0.3), 1.9, rng.choice([(170, 166, 156), (140, 136, 128),
                                                                                    (120, 110, 100)]))
                if rng.random() < 0.5:
                    k.caja(x, 0, z, 0.7, rng.uniform(0.8, 1.2), 0.18, (190, 186, 178))
                else:
                    k.caja(x, 0, z, 0.12, 1.3, 0.12, (220, 220, 214))
                    k.deco(x, 0.85, z, 0.7, 0.12, 0.12, (220, 220, 214))
                if rng.random() < 0.3:
                    k.deco(x + 0.2, 0, z - 0.4, 0.2, 0.25, 0.2, (250, 140, 20))
        # lapida especial
        x, z = especial
        k.deco(x, 0, z - 1.1, 1.1, 0.3, 2.0, (40, 40, 44))
        k.caja(x, 0, z, 1.0, 1.4, 0.25, (36, 36, 40))
        _letrero(k, "P CERO", x, 0.85, z - 0.13, PI, paso=0.04, col=(220, 200, 120))
        _letrero(k, "RIP", x, 0.55, z - 0.13, PI, paso=0.04, col=(220, 200, 120))
        for dx in (-0.35, 0.35):
            k.deco(x + dx, 0.3, z - 0.5, 0.07, 0.18, 0.07, (240, 230, 200))
            k.deco(x + dx, 0.48, z - 0.5, 0.04, 0.05, 0.04, (255, 170, 60), emis=1.0)
        k.deco(x, 0.3, z - 0.9, 0.5, 0.15, 0.3, (250, 140, 20))
        self.secretos.append(dict(tipo="lapida", x=x, y=0.7, z=round(z - 0.15, 2)))
        # cripta
        col = (170, 166, 160)
        self.pared(-213, 219, -207, 219, 3.5, col, [(-210, 2.3, "p")], g=0.3)
        self.pared(-213, 225, -207, 225, 3.5, col, [], g=0.3)
        self.pared(-213, 219, -213, 225, 3.5, col, [], g=0.3)
        self.pared(-207, 219, -207, 225, 3.5, col, [], g=0.3)
        k.losa(-213.3, 218.7, -206.7, 225.3, 3.5, 0.3, (150, 146, 140))
        k.deco(-210, 3.8, 219, 3.0, 0.8, 0.4, col)
        k.deco(-210, 4.6, 219, 0.2, 1.2, 0.2, col)
        k.deco(-210, 5.2, 219, 0.8, 0.2, 0.2, col)
        _letrero(k, "FAM VALDEZ", -210, 2.6, 218.8, PI, paso=0.05, col=(60, 50, 40))
        self.plano(-213, 219, -207, 225, 0.02, (110, 106, 100))
        k.caja(-210, 0, 224.45, 3.0, 0.9, 0.9, (150, 146, 140))
        self.calaverita(-209.0, 0.9, 224.4, yaw=PI, pedestal=False)
        for dx in (-1.2, 1.2):
            k.deco(-210 + dx, 0.9, 224.4, 0.06, 0.2, 0.06, (240, 230, 200))
        for x in (-229.0, -191.0):
            for z in (194, 204, 214, 224):
                k.pino(x, z, 0, rng.uniform(6, 8))

    def parque(self):
        k, rng = self.k, self.rng
        cx, cz = -90.0, 30.0
        self.lugar("Parque Los Fresnos", "parque", cx, cz, 22)
        self.plano(-111, 9, -69, 51, 0.002, (84, 104, 58))
        for yaw in (PI / 4, -PI / 4):
            k.deco(cx, 0.008, cz, 2.4, 0.004, 56, (170, 156, 120), yaw=yaw)
        k.deco(cx, 0.009, cz, 42, 0.004, 2.4, (170, 156, 120))
        k.deco(cx, 0.009, cz, 2.4, 0.004, 42, (170, 156, 120))
        k.caja(cx, 0, cz, 4.0, 0.5, 4.0, (170, 170, 170))
        k.deco(cx, 0.5, cz, 3.6, 0.02, 3.6, (70, 90, 80))
        k.deco(cx, 0.5, cz, 0.6, 1.8, 0.6, (170, 170, 170))
        for _ in range(26):
            x, z = rng.uniform(-109, -71), rng.uniform(11, 49)
            if abs(x - cx) < 4 or abs(z - cz) < 4 or abs(abs(x - cx) - abs(z - cz)) < 3:
                continue
            k.arbol(x, z, 0, rng.uniform(5, 8))
        for x, z, yaw in ((-96, 27.5, 0), (-84, 32.5, 0), (-92.5, 18, PI / 2), (-87.5, 42, PI / 2)):
            k.caja(x, 0, z, 1.8, 0.45, 0.5, (90, 70, 50), yaw=yaw)
        # juegos infantiles
        jx, jz = -104.0, 44.0
        for dx in (-1.5, 1.5):
            k.caja(jx + dx, 0, jz, 0.1, 2.4, 0.1, (200, 60, 50))
        k.deco(jx, 2.35, jz, 3.2, 0.1, 0.1, (200, 60, 50))
        for dx in (-0.6, 0.6):
            k.deco(jx + dx, 1.0, jz, 0.04, 1.35, 0.04, (60, 60, 60))
            k.deco(jx + dx, 0.45, jz, 0.5, 0.05, 0.25, (40, 40, 40))
        k.deco(-76, 0, 44, 0.8, 1.6, 0.8, (60, 120, 200))
        k.deco(-76, 0.4, 42.3, 0.6, 0.06, 2.6, (230, 200, 60), yaw=0.0)
        self.basura(-90, 20, 5, 3)

    def carcel(self):
        k = self.k
        L = self.lugar("Cereso San Judas", "carcel", 210, -150, 24)
        self.plano(189, -171, 231, -129, 0.002, (130, 126, 116))
        muro = (170, 168, 160)
        self.pared(189, -171, 231, -171, 4.5, muro, [], g=0.4)
        self.pared(189, -129, 231, -129, 4.5, muro, [], g=0.4)
        self.pared(189, -171, 189, -129, 4.5, muro, [(-150, 4.4, "g")], g=0.4)
        self.pared(231, -171, 231, -129, 4.5, muro, [], g=0.4)
        for x0, z0, x1, z1 in ((189, -171, 231, -171), (189, -129, 231, -129), (189, -171, 189, -152.2),
                               (189, -147.8, 189, -129), (231, -171, 231, -129)):
            self.concertina(x0, z0, x1, z1, y=4.5)
        _letrero(k, "CERESO SAN JUDAS", 188.7, 3.4, -150, -PI / 2, paso=0.1, col=(40, 40, 40))
        for tx, tz in ((193.5, -166.5), (226.5, -133.5)):
            k.torre(tx, tz, 0, 5.0)
        col, ci = (190, 186, 176), (206, 204, 196)
        a = 4.0
        self.pared(198, -166.5, 225, -166.5, a, col, [(x, 0.8, "v") for x in (200.25, 209.25, 218.25)])
        self.pared(198, -151.5, 225, -151.5, a, col, [(202.5, 1.2, "v"), (211.5, 1.2, "v"), (220.5, 1.2, "v")])
        self.pared(198, -166.5, 198, -151.5, a, col, [(-159, 2.3, "p")])
        self.pared(225, -166.5, 225, -151.5, a, col, [(-159, 2.3, "p")])
        self.pared(198, -162, 225, -162, a, ci, [(x0 + 3, 2.3, "p") for x0 in (198, 202.5, 207, 211.5, 216, 220.5)],
                   ext=-1)
        for x in (202.5, 207, 211.5, 216, 220.5):
            self.pared(x, -166.5, x, -162, a, ci, [], ext=-1)
        self.pared(198, -156, 225, -156, a, ci, [(202.5, 2.3, "p"), (211.5, 2.3, "p"), (220.5, 2.3, "p")], ext=-1)
        for x in (207, 216):
            self.pared(x, -156, x, -151.5, a, ci, [], ext=-1)
        self.plano(198, -166.5, 225, -151.5, 0.02, (150, 148, 142))
        k.losa(197.85, -166.65, 225.15, -151.35, a, 0.22, (120, 120, 120))
        for x0 in (198, 202.5, 207, 211.5, 216, 220.5):
            k.caja(x0 + 1.2, 0, -165.9, 2.0, 0.5, 0.9, (90, 90, 96))
            for i in range(6):
                xx = x0 + 0.5 + i * 0.4
                if abs(xx - (x0 + 3)) > 1.2:
                    k.deco(xx, 0, -161.85, 0.05, 2.3, 0.05, (40, 40, 44))
        self.mueble(MUNDO, 198.6, -154.5, 1, 0, "casillero", L)
        self.mueble(MUNDO, 198.6, -153.5, 1, 0, "casillero", L)
        self.mueble(MUNDO, 203.5, -152.1, 0, -1, "armero", L)
        self.mueble(MUNDO, 213.0, -152.2, 0, -1, "escritorio", L)
        self.mueble(MUNDO, 210.0, -152.0, 0, -1, "armario", L)
        self.mueble(MUNDO, 223.0, -152.3, 0, -1, "refri", L)
        self.mueble(MUNDO, 219.5, -152.0, 0, -1, "alacena", L)
        k.caja(200, 0, -138, 0.15, 3.0, 0.15, (200, 200, 200))
        k.deco(200, 2.9, -138.4, 1.4, 0.9, 0.06, (236, 236, 236))
        self.basura(212, -142, 6, 6)

    def bodega(self, i, j, n, callejon=False):
        k, rng = self.k, self.rng
        cx, cz = -210 + 60 * i, -210 + 60 * j
        L = self.lugar(f"Bodega {n} (Almacenes del Valle)", "bodega", cx, cz - 1.5, 22)
        self.plano(cx - 21, cz - 21, cx + 21, cz + 21, 0.002, (110, 108, 100))
        col = rng.choice([(150, 146, 136), (130, 136, 140), (160, 150, 130)])
        x0, x1, z0, z1 = cx - 18, cx + 18, cz - 15, cz + 12
        self.pared(x0, z1, x1, z1, 7.0, col, [(cx, 6.6, "g")])
        self.pared(x0, z0, x1, z0, 7.0, col, [])
        self.pared(x0, z0, x0, z1, 7.0, col, [])
        self.pared(x1, z0, x1, z1, 7.0, col, [(cz - 3, 2.3, "p")])
        self.plano(x0, z0, x1, z1, 0.02, (120, 118, 112))
        k.losa(x0 - 0.3, z0 - 0.3, x1 + 0.3, z1 + 0.3, 7.0, 0.25, (110, 116, 120))
        k.deco(cx, 5.2, z1 + 0.14, 14, 1.2, 0.06, (230, 226, 210))
        _letrero(k, f"ALMACENES DEL VALLE {n}", cx, 5.4, z1 + 0.2, 0.0, paso=0.12, col=(40, 40, 40))
        for z in (cz - 10.5, cz - 4.5, cz + 1.5):
            for xa, xb in ((cx - 15, cx - 3), (cx + 3, cx + 15)):
                k.caja((xa + xb) / 2, 0, z, xb - xa, 3.0, 1.0, (60, 90, 150))
                for yy in (0.1, 1.1, 2.1):
                    for t in (0.2, 0.5, 0.8):
                        k.deco(xa + (xb - xa) * t, yy, z, 2.6, 0.8, 1.05, rng.choice([(170, 140, 90), (150, 120, 80),
                                                                                     (200, 200, 190)]))
                s = rng.choice((-1, 1))
                self.contenedor((xa + xb) / 2, 0.9, z + s * 0.5, "estante", L, 0.0 if s > 0 else PI)
        for x in (cx - 12, cx - 4.5, cx + 7.5):
            self.mueble(MUNDO, x, cz + 7.5 - 0.45, 0, -1, "caja", L)
            k.deco(x, 0.85, cz + 7.5 - 0.9, 0.9, 0.7, 0.8, (150, 120, 80))
        # montacargas
        k.caja(cx + 12, 0, cz + 8, 1.2, 1.4, 2.0, (220, 170, 30))
        k.deco(cx + 12, 0, cz + 6.7, 1.0, 2.6, 0.1, (40, 40, 40))
        # patio: contenedor y camion
        ccol = rng.choice([(176, 62, 44), (40, 92, 150), (206, 146, 44), (58, 118, 72)])
        k.caja(cx - 13, 0, cz + 17.25, 12.2, 2.6, 2.44, ccol)
        k.camion(cx + 11, cz + 16.5, PI / 2 + 0.1, quemado=rng.random() < 0.5)
        if callejon:
            self.pared(x0, cz - 19.5, x1, cz - 19.5, 2.5, (150, 150, 150), [], g=0.25)
            self.pared(x0, cz - 19.5, x0, z0, 2.5, (150, 150, 150), [], g=0.25)
            k.deco(cx - 16.5, 0.006, cz - 17.25, 1.0, 0.01, 0.6, (30, 30, 30))
            for d in (-0.3, 0.0, 0.3):
                k.deco(cx - 16.5 + d, 0.012, cz - 17.25, 0.05, 0.01, 0.6, (90, 90, 90))
            k.deco(cx - 14.5, 0.004, cz - 17.4, 3.0, 0.004, 1.6, (40, 44, 40))
            k.deco(cx - 17.75, 0.3, cz - 16.5, 0.3, 0.3, 2.0, (90, 96, 90))
            self.calaverita(cx - 17.4, 0.55, cz - 17.25, yaw=PI / 2)
            self.basura(cx - 8, cz - 17.25, 6, 1.0)

    # ====================================================================== base militar (afueras este)
    def base_militar(self):
        k, rng = self.k, self.rng
        L = self.lugar("Base Militar / Reten de Cuarentena", "base_militar", 287, 0, 40)
        X0, X1, Z0, Z1 = 258.0, 316.5, -48.0, 48.0
        self.plano(X0, Z0, X1, -6, 0.002, (128, 120, 96))
        self.plano(X0, 6, X1, Z1, 0.002, (128, 120, 96))
        conc = (176, 172, 164)
        # muro bajo de concreto + malla encima
        self.pared(X0, Z0, X1, Z0, 1.1, conc, [], g=0.6)
        self.pared(X0, Z1, X1, Z1, 1.1, conc, [(286.5, 4.4, "a")], g=0.6)
        self.pared(X0, Z0, X0, Z1, 1.1, conc, [(0, 10.0, "a")], g=0.6)
        self.pared(X1, Z0, X1, Z1, 1.1, conc, [], g=0.6)
        for (a0, b0, a1, b1) in ((X0, Z0, X1, Z0), (X0, Z1, X1, Z1), (X0, Z0, X0, Z1), (X1, Z0, X1, Z1)):
            L_ = math.hypot(a1 - a0, b1 - b0)
            n = int(L_ / 3)
            for i in range(n + 1):
                t = i / n
                x, z = a0 + (a1 - a0) * t, b0 + (b1 - b0) * t
                if (a0 == X0 and b0 == Z0 and a1 == X0 and abs(z) < 5.5) or (b0 == Z1 and b1 == Z1 and abs(x - 286.5) < 2.6):
                    continue
                k.deco(x, 1.1, z, 0.08, 2.1, 0.08, (110, 110, 110))
            horiz = abs(b1 - b0) < 1e-6
            for yy in (1.6, 2.4, 3.15):
                if horiz:
                    if b0 == Z1:
                        for s0, s1 in ((X0, 284.2), (288.8, X1)):
                            k.deco((s0 + s1) / 2, yy, b0, s1 - s0, 0.04, 0.04, (120, 120, 120))
                    else:
                        k.deco((a0 + a1) / 2, yy, b0, a1 - a0, 0.04, 0.04, (120, 120, 120))
                else:
                    if a0 == X0:
                        for s0, s1 in ((Z0, -5.0), (5.0, Z1)):
                            k.deco(a0, yy, (s0 + s1) / 2, 0.04, 0.04, s1 - s0, (120, 120, 120))
                    else:
                        k.deco(a0, yy, (b0 + b1) / 2, 0.04, 0.04, b1 - b0, (120, 120, 120))
        # malla rota en el hueco norte
        k.deco(286.5, 0.05, 50.5, 4.0, 0.06, 2.5, (120, 120, 120), yaw=0.3)
        for z in (-30, 30):
            self._letrero_tabla("ZONA DE CUARENTENA", 257.2, z, -PI / 2, alto=1.6, paso=0.08)
        self._letrero_tabla("NO PASAR", 257.2, -8.0, -PI / 2, alto=1.6, paso=0.1)
        # reten en la entrada
        k.caja(261, 0, -7.5, 2.4, 2.6, 2.4, (90, 96, 70))
        k.deco(261, 1.4, -6.28, 1.6, 0.8, 0.04, (30, 36, 44))
        k.deco(259.5, 1.0, -2.0, 0.15, 0.15, 7.0, (230, 230, 230), yaw=0.9)
        self.costales(260, 7, 266, 7)
        self.costales(260, -11, 266, -11)
        self.concertina(259.0, 8.5, 259.0, 20.0)
        # carpas
        for x in (270.0, 280.0, 300.0, 310.0):
            for z in (-36.0, -27.0):
                k.carpa(x, z, 0, 6, 5)
        # carpa medica abierta
        mx, mz = 291.0, -31.5
        for sx in (-3.0, 3.0):
            for sz in (-2.5, 2.5):
                k.caja(mx + sx, 0, mz + sz, 0.12, 2.6, 0.12, (80, 80, 70))
        k.deco(mx, 2.6, mz, 6.6, 0.2, 5.6, (220, 220, 214))
        k.deco(mx, 2.85, mz, 1.6, 0.04, 0.5, (200, 30, 30))
        k.deco(mx, 2.85, mz, 0.5, 0.04, 1.6, (200, 30, 30))
        for dx in (-1.5, 1.5):
            k.caja(mx + dx, 0, mz - 1.6, 0.8, 0.5, 1.9, (80, 90, 70))
            self.camas.append((mx + dx, mz - 1.6))
        self.mueble(MUNDO, mx, mz + 1.6, 0, -1, "botiquin", L, y0=0.6, color=(220, 220, 214))
        k.caja(mx, 0, mz + 1.9, 0.8, 0.6, 0.5, (80, 90, 70))
        # puesto de mando (entrable)
        pc = (110, 116, 90)
        self.pared(288, 18, 300, 18, 3.0, pc, [(294, 2.3, "p"), (290.25, 1.2, "v"), (297.75, 1.2, "v")])
        self.pared(288, 27, 300, 27, 3.0, pc, [])
        self.pared(288, 18, 288, 27, 3.0, pc, [(22.5, 1.2, "v")])
        self.pared(300, 18, 300, 27, 3.0, pc, [])
        self.plano(288, 18, 300, 27, 0.02, (100, 100, 96))
        k.losa(287.85, 17.85, 300.15, 27.15, 3.0, 0.22, (90, 96, 76))
        _letrero(k, "PUESTO DE MANDO", 294, 2.45, 17.82, PI, paso=0.07, col=(230, 230, 220))
        for x in (290.5, 292.2, 297.5):
            self.mueble(MUNDO, x, 26.45, 0, -1, "armero", L)
        self.mueble(MUNDO, 299.4, 22.0, -1, 0, "casillero", L)
        self.mueble(MUNDO, 299.4, 23.0, -1, 0, "casillero", L)
        self.mueble(MUNDO, 288.8, 25.0, 1, 0, "escritorio", L)
        k.deco(288.15, 1.2, 21.0, 0.05, 1.2, 2.0, (200, 196, 170))
        k.deco(288.8, 0.76, 25.0, 0.4, 0.4, 0.5, (60, 70, 50))
        # suministros: cajas (cada una en su celda)
        for x in (301.5, 304.5, 307.5, 310.5):
            for z in (-18.0, -13.5, -9.0):
                k.caja(x, 0, z, 1.0, 0.9, 1.0, (84, 92, 60))
                k.deco(x, 0.9, z, 0.9, 0.12, 0.9, (70, 76, 50))
                if rng.random() < 0.7:
                    self.contenedor(x, 0.45, z - 0.5, "caja", L, PI)
                if rng.random() < 0.3:
                    k.deco(x, 1.02, z, 0.8, 0.7, 0.8, (90, 98, 64))
        # vehiculos destruidos, torres, fuego
        k.humvee(272, 14, 0.4)
        k.camion(282, 36, PI / 2, quemado=True)
        k.humvee(306, 30, 2.2)
        k.sedan(268, -18, 1.1, (40, 40, 40), quemado=True)
        k.torre(261.5, -44.5, 0, 4.6)
        k.torre(313.0, 44.5, 0, 4.6)
        k.barril(276, 8, 0, (60, 60, 60), explosivo=False)
        k.fuegos.append(((276.0, 1.0, 8.0), 0.6))
        k.luz(276, 1.8, 8, 8.0, (1.6, 0.8, 0.3))
        for x in (268, 271, 274):
            self.costales(x, 22, x + 2.5, 22)
        # helipuerto de la base (marcado)
        k.deco(298, 0.012, 38, 14, 0.004, 13, (110, 110, 100))
        k.deco(296, 0.018, 38, 0.8, 0.004, 5.0, (236, 236, 230))
        k.deco(300, 0.018, 38, 0.8, 0.004, 5.0, (236, 236, 230))
        k.deco(298, 0.018, 38, 3.4, 0.004, 0.8, (236, 236, 230))

    def afueras(self):
        k, rng = self.k, self.rng
        # milpas secas al norte y sur
        for x0, z0, x1, z1 in ((-230, 262, -120, 312), (30, 262, 140, 312), (-230, -312, -130, -262),
                               (-100, -312, -20, -262), (150, 262, 240, 312)):
            self.plano(x0, z0, x1, z1, 0.004, (128, 112, 74))
            z = z0 + 1.5
            while z < z1 - 1:
                k.deco((x0 + x1) / 2, 0, z, x1 - x0 - 2, 0.25, 0.4, (150, 132, 80), var=0.1)
                z += 3.0
        # arboles dispersos
        for _ in range(160):
            x, z = rng.uniform(-316, 316), rng.uniform(-316, 316)
            if max(abs(x), abs(z)) < 258:
                continue
            if 250 < x < 320 and -55 < z < 55:
                continue
            if abs(x) < 9 or abs(z) < 9:
                continue
            if rng.random() < 0.5:
                k.arbol(x, z, 0, rng.uniform(4, 7), verdes=((80, 96, 56), (96, 104, 60), (70, 84, 50)))
            else:
                k.pino(x, z, 0, rng.uniform(5, 9))
        # casitas cerradas
        for x, z in ((-280, 60), (-290, -90), (-275, 170), (90, 280), (-60, -285), (280, 150), (285, -150),
                     (-150, 285), (200, -285)):
            w, d = rng.choice([(9, 7.5), (10.5, 7.5), (12, 9)])
            k.caja(x, -0.1, z, w, 3.0, d, rng.choice(COL_CASA), var=0.03)
            k.deco(x, 2.9, z, w + 0.4, 0.2, d + 0.4, rng.choice(TECHOS))
        # espectacular de bienvenida (oeste) y helicoptero derribado (norte)
        bx, bz = -292.0, 14.0
        for dz in (-3, 3):
            k.caja(bx, 0, bz + dz, 0.3, 6.0, 0.3, (90, 90, 90))
        k.deco(bx, 6.0, bz, 0.3, 3.2, 9.0, (236, 232, 220))
        _letrero(k, "BIENVENIDOS A", bx - 0.2, 8.0, bz, -PI / 2, paso=0.14, col=(40, 70, 140))
        _letrero(k, "SAN JUDAS DEL VALLE", bx - 0.2, 6.7, bz, -PI / 2, paso=0.11, col=(40, 70, 140))
        hx, hz = 40.0, 280.0
        neg = (60, 70, 52)
        k.grupo(hx, 0, hz, 0.7, [(0, 0.3, 0.4, 2.2, 1.9, 4.8, neg, "s"),
                                 (0, 0.9, 2.6, 1.8, 1.1, 1.2, (30, 36, 44), "d"),
                                 (0.4, 0.6, -3.6, 0.5, 0.5, 5.4, neg, "d"),
                                 (1.0, 0.2, -6.0, 0.9, 1.4, 0.12, neg, "d"),
                                 (0, 2.3, 0.3, 0.3, 0.3, 0.3, (40, 40, 40), "d"),
                                 (0, 2.4, 0.3, 9.0, 0.06, 0.35, (40, 40, 40), "d")])
        k.deco(hx + 6, 0.05, hz - 3, 5.0, 0.06, 0.35, (40, 40, 40), yaw=1.2)
        self.lugar("Helicoptero derribado", "base_militar", hx, hz, 10)
        self.contenedor(hx - 1.6, 0.8, hz - 1.2, "caja", len(self.lugares) - 1, -PI / 2)
        k.caja(hx - 1.1, 0, hz - 1.2, 0.9, 0.8, 0.9, (84, 92, 60))
        # autos en las carreteras de salida
        for x, z, yaw in ((-3.5, 268, 0.1), (4, 290, PI + 0.3), (-4, -275, 0.2), (3, -300, PI), (-270, -4, PI / 2),
                          (-300, 3.5, -PI / 2 + 0.2)):
            self.auto(x, z, yaw)
        # cerros fuera de los limites
        for i in range(46):
            a = i * 2 * PI / 46 + rng.uniform(-0.04, 0.04)
            r = rng.uniform(395, 440)
            w = rng.uniform(80, 120)
            h = rng.uniform(3.0, 5.0)
            col = rng.choice([(96, 104, 70), (110, 106, 76), (84, 94, 64), (120, 112, 84)])
            cx, cz = math.cos(a) * r, math.sin(a) * r
            y = -1.0
            for f in (1.0, 0.76, 0.52, 0.3):
                k.deco(cx, y, cz, 50 * f + 20, h + 1.0, w * f, col, yaw=-a, var=0.05)
                y += h
                col = tuple(int(c * 0.95) for c in col)


# ====================================================================== ensamblado
ESPECIALES = {(0, 0): "bodega", (1, 0): "bodega", (0, 1): "bodega_callejon", (7, 1): "carcel", (1, 3): "gas1",
              (3, 3): "comisaria", (4, 3): "super", (5, 3): "hospital", (6, 3): "helipuerto", (2, 4): "parque",
              (3, 4): "palacio", (4, 4): "plaza", (5, 4): "centro_sur", (6, 4): "mall", (3, 5): "bar",
              (4, 5): "iglesia", (5, 5): "ferreteria", (6, 5): "estacionamiento", (4, 6): "farmacia2",
              (7, 6): "gas2", (0, 7): "cementerio", (3, 7): "escuela", (7, 7): "radio"}


def _lotes_residenciales():
    lotes = []
    for i in range(8):
        for j in range(8):
            e = ESPECIALES.get((i, j))
            if e in ("centro_sur", "bar", "ferreteria"):
                lotes += [(i, j, "n", u) for u in (0, 15, 30)]
            elif e == "farmacia2":
                lotes += [(i, j, "s", 15), (i, j, "s", 30)] + [(i, j, "n", u) for u in (0, 15, 30)]
            elif e is None:
                lotes += [(i, j, f, u) for f in "sn" for u in (0, 15, 30)]
    return lotes


def nivel_apocalipsis():
    c = Ciudad()
    k = c.k
    c.reservas = []
    c.inicios = {(1, 1, "n", 15), (6, 1, "n", 15), (1, 6, "s", 15), (5, 6, "s", 15)}
    c.casa_tv = (2, 5, "s", 0)
    c.casa_bunker = (6, 2, "n", 30)
    c.forzados = set(c.inicios) | {c.casa_tv, c.casa_bunker}
    resto = [l for l in _lotes_residenciales() if l not in c.forzados]
    c.entrables = set(c.forzados) | set(c.rng.sample(resto, 58))
    c.n_casas = 0
    c.rescate_tx = None
    c.vehiculos = [("suv", -150.0, -123.0, PI / 2), ("tecnica", 150.0, -123.0, -PI / 2),
                   ("suv", -150.0, 123.0, PI / 2), ("tecnica", 90.0, 123.0, -PI / 2),
                   ("suv", -30.0, -3.0, PI / 2), ("suv", 183.0, 150.0, 0.0),
                   ("tecnica", 282.0, -3.0, PI / 2), ("suv", 63.0, 90.0, 0.0)]
    for v in c.vehiculos:
        c.excl.append((v[1], v[2], 9.0))
    c.suelo()
    c.calles()
    nb = 0
    for i in range(8):
        for j in range(8):
            e = ESPECIALES.get((i, j))
            if e is None:
                c.residencial(i, j)
            elif e.startswith("bodega"):
                nb += 1
                c.bodega(i, j, nb, callejon=e.endswith("callejon"))
            elif e == "gas1":
                c.gasolinera((-171, -51, -129, -9), "n", "GAS EL CARDON", True)
            elif e == "gas2":
                c.gasolinera((189, 129, 231, 171), "o", "GAS LA PALOMA", False)
            elif e == "estacionamiento":
                pass                                    # lo dibuja el centro comercial
            else:
                {"carcel": c.carcel, "comisaria": c.comisaria, "super": c.supermercado, "hospital": c.hospital,
                 "helipuerto": c.helipuerto, "parque": c.parque, "palacio": c.palacio, "plaza": c.plaza,
                 "centro_sur": c.centro_sur, "mall": c.mall, "bar": c.bar_bloque, "iglesia": c.iglesia,
                 "ferreteria": c.ferreteria_armeria, "farmacia2": c.farmacia2, "cementerio": c.cementerio,
                 "escuela": c.escuela, "radio": c.radio}[e]()
    c.base_militar()
    c.afueras()
    c.autobus(-117.5, -30.0, 0.2)
    c.autobus(-30.0, 122.5, PI / 2 + 0.15, color=(220, 200, 60))
    c.autobus(182.5, -200.0, -0.25, color=(230, 230, 226))
    c.barricada(0.0, -90.0, "z")
    c.barricada(-100.0, 0.0, "x")
    c.barricada(100.0, 120.0, "x")
    c.barricada(120.0, -40.0, "z")
    k.humvee(126.0, -46.0, 0.3)
    c.autos_calles()
    c.mobiliario(ESPECIALES)

    # cajuelas de autos sueltos: lugar = el mas cercano
    for ct in c.cont:
        if ct["lugar"] is None:
            ct["lugar"] = min(range(len(c.lugares)),
                              key=lambda i: math.hypot(c.lugares[i]["x"] - ct["x"], c.lugares[i]["z"] - ct["z"]))
    zonas = [dict(x=30, z=30, radio=75, densidad=2.4), dict(x=150, z=45, radio=45, densidad=2.6),
             dict(x=90, z=-30, radio=40, densidad=3.0), dict(x=287, z=0, radio=45, densidad=3.0),
             dict(x=-30, z=-30, radio=30, densidad=1.8), dict(x=30, z=-30, radio=30, densidad=2.0),
             dict(x=-210, z=210, radio=30, densidad=1.6), dict(x=-30, z=210, radio=30, densidad=1.6),
             dict(x=210, z=210, radio=28, densidad=1.4), dict(x=210, z=-150, radio=30, densidad=2.2),
             dict(x=-180, z=-190, radio=45, densidad=1.2), dict(x=-150, z=-30, radio=25, densidad=1.2),
             dict(x=-120, z=-150, radio=110, densidad=0.45), dict(x=120, z=-150, radio=110, densidad=0.45),
             dict(x=-120, z=150, radio=110, densidad=0.45), dict(x=120, z=150, radio=110, densidad=0.5),
             dict(x=0, z=0, radio=330, densidad=0.2)]
    hordas = [(30.0, 18.0), (-90.0, 21.0), (150.0, 90.0), (30.0, -18.0), (-24.0, 205.5), (276.0, -15.0),
              (0.0, 180.0)]
    apoc = dict(inicio=c.inicio, lugares=c.lugares, contenedores=c.cont, camas=c.camas,
                vehiculos=c.vehiculos, zonas=zonas, hordas=hordas, secretos=c.secretos,
                rescate=dict(transmisor=c.rescate_tx, helipuerto=(150.0, -30.0)))
    return Nivel(
        nombre="San Judas del Valle",
        descripcion="Mundo abierto: una ciudad del valle tomada por los muertos. Busca, sobrevive, pide rescate.",
        cajas=k.cajas, limites=(-LIM, LIM, -LIM, LIM),
        militares=[c.inicio[0]], narcos=[],
        cielo=(0.66, 0.66, 0.63), niebla_dens=0.0075,
        sol_dir=_norm((-0.6, -0.55, 0.35)), sol_color=(1.2, 1.06, 0.86), ambiente=(0.42, 0.42, 0.45),
        suelo_color=(0.41, 0.38, 0.29), vista=140.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.5,
        hora=(8, 10, 0), gps="N 19 58 12  W 101 36 40", sonido="viento",
        centro=(30.0, 30.0), orbita=(90.0, 50.0), grano=0.06, puntos=[], vehiculos=[],
        zombies=None, campana=None, apocalipsis=apoc)
