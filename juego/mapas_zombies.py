"""Mapas del modo zombies: Cine Esplendor, Ruta de la Niebla y Hacienda de las Animas.

Convenciones de trazado (para que la rejilla de navegacion de 1 m cierre bien cada zona):
  * los muros van sobre lineas x.5 / z.5 (centros de celda): bloquean exactamente esa fila de celdas;
  * los huecos de puerta miden 2 m con bordes en coordenadas enteras (dejan pasar 2 celdas al abrirse);
  * las ventanas dejan un hueco de 1.4 m con repisa solida de 0 a 1.0 m y dintel desde 2.2 m.
El diccionario `Nivel.zombies` sigue el esquema descrito en juego/zombies.py.
"""
import math

import numpy as np

from .fisica import Terreno
from .niveles import Constructor, Nivel, _dist_segs, _norm

PI = math.pi
TIZA = (220, 215, 190)
COLOR_VENTAJA = {
    "coloso": (150, 30, 30), "relampago": (40, 160, 60), "doble_tiro": (210, 150, 40),
    "segundo_aliento": (60, 110, 200), "pies_ligeros": (200, 200, 60),
}
ANCHO_PUERTA = 2.0
ALTO_PUERTA = 2.4


def _yaw_lado(horiz, lado):
    """Yaw que mira hacia el lado `lado` (+1/-1) de un muro horizontal (eje x) o vertical (eje z)."""
    if horiz:
        return 0.0 if lado > 0 else PI
    return PI / 2 if lado > 0 else -PI / 2


# ====================================================================== fuente de pixeles (letreros)
_FUENTE = {
    "A": ("111", "101", "111", "101", "101"), "C": ("111", "100", "100", "100", "111"),
    "D": ("110", "101", "101", "101", "110"), "E": ("111", "100", "110", "100", "111"),
    "I": ("111", "010", "010", "010", "111"), "L": ("100", "100", "100", "100", "111"),
    "N": ("111", "101", "101", "101", "101"), "O": ("111", "101", "101", "101", "111"),
    "P": ("111", "101", "111", "100", "100"), "R": ("110", "101", "110", "101", "101"),
    "S": ("111", "100", "111", "001", "111"), "T": ("111", "010", "010", "010", "010"),
    "M": ("101", "111", "111", "101", "101"), "U": ("101", "101", "101", "101", "111"),
    "G": ("111", "100", "101", "101", "111"), "B": ("110", "101", "110", "101", "110"),
    "X": ("101", "101", "010", "101", "101"), "H": ("101", "101", "111", "101", "101"),
    "V": ("101", "101", "101", "101", "010"), "Y": ("101", "101", "010", "010", "010"),
    "Z": ("111", "001", "010", "100", "111"), "F": ("111", "100", "110", "100", "100"),
    "5": ("111", "100", "111", "001", "111"), "7": ("111", "001", "010", "010", "010"),
    " ": ("000", "000", "000", "000", "000"),
}


class _Mapa:
    """Constructor + datos del modo zombies (zonas, puertas, ventanas, maquinas...)."""

    def __init__(self, semilla):
        self.k = Constructor(semilla)
        self.zonas, self.puertas, self.ventanas, self.brotes = [], [], [], []
        self.armas, self.cajas_m, self.ventajas, self.secretos = [], [], [], []
        self.mejora = self.energia = None

    def zona(self, nombre):
        self.zonas.append(nombre)
        return len(self.zonas) - 1

    # ------------------------------------------------------------------ muros
    def pared(self, x1, z1, x2, z2, alto, color, puertas=(), ventanas=(), arcos=(), huecos=(), grosor=0.3,
              y=0.0, tramo=8.0, ancho_puerta=ANCHO_PUERTA, alto_puerta=ALTO_PUERTA, marco=None):
        """Muro recto alineado a un eje.
        puertas  = [centro]                 hueco de 2 m (cerrado despues con self.puerta o libre)
        ventanas = [(centro, zona, lado)]   ventana tapiable; lado = +1/-1 hacia donde queda el interior
                                            (zona None = ventana decorativa con repisa)
        arcos    = [(centro, ancho, alto)]  paso abierto
        huecos   = [(centro, ancho, y0, y1)] hueco arbitrario (troneras, etc.)"""
        k = self.k
        horiz = abs(z2 - z1) < 1e-6
        a, b = (min(x1, x2), max(x1, x2)) if horiz else (min(z1, z2), max(z1, z2))
        a -= grosor / 2
        b += grosor / 2
        hs = []
        for c in puertas:
            hs.append((c - ancho_puerta / 2, c + ancho_puerta / 2, 0.0, alto_puerta))
        for c, zona, lado in ventanas:
            hs.append((c - 0.7, c + 0.7, 1.0, 2.2))
            if horiz:
                px, pz = c, z1
            else:
                px, pz = x1, c
            if zona is not None:
                self.ventana(zona, px, pz, _yaw_lado(horiz, lado), y)
            # marco de madera oscura en ambas caras
            for s in (-1, 1):
                off = s * (grosor / 2 + 0.03)
                for dy, hh in ((0.98, 0.06), (2.16, 0.06)):
                    if horiz:
                        k.deco(c, y + dy, z1 + off, 1.5, hh, 0.05, (70, 50, 36))
                    else:
                        k.deco(x1 + off, y + dy, c, 0.05, hh, 1.5, (70, 50, 36))
        for c, w, h in arcos:
            hs.append((c - w / 2, c + w / 2, 0.0, h))
        for c, w, y0, y1 in huecos:
            hs.append((c - w / 2, c + w / 2, y0, y1))
        hs.sort()

        def seg(s0, s1, yb, yt):
            if s1 - s0 < 0.01 or yt - yb < 0.01:
                return
            n = max(1, math.ceil((s1 - s0) / tramo - 1e-9))
            for i in range(n):
                p0, p1 = s0 + (s1 - s0) * i / n, s0 + (s1 - s0) * (i + 1) / n
                m = (p0 + p1) / 2
                if horiz:
                    k.caja(m, y + yb, z1, p1 - p0, yt - yb, grosor, color, var=0.03)
                else:
                    k.caja(x1, y + yb, m, grosor, yt - yb, p1 - p0, color, var=0.03)

        cur = a
        for h0, h1, yb, yt in hs:
            seg(cur, h0, 0.0, alto)
            seg(h0, h1, 0.0, yb)
            seg(h0, h1, yt, alto)
            cur = max(cur, h1)
        seg(cur, b, 0.0, alto)
        if marco is not None:
            for c in puertas:
                for s in (-1, 1):
                    off = s * (grosor / 2 + 0.03)
                    if horiz:
                        k.deco(c, y + alto_puerta - 0.05, z1 + off, ancho_puerta + 0.3, 0.18, 0.06, marco)
                    else:
                        k.deco(x1 + off, y + alto_puerta - 0.05, c, 0.06, 0.18, ancho_puerta + 0.3, marco)

    def caja_hab(self, x0, z0, x1, z1, alto, color, y=0.0, grosor=0.3, **lados):
        """Cuatro muros de un cuarto. lados: s/n/o/e = dict(puertas=..., ventanas=..., arcos=...) o False."""
        defs = {"s": (x0, z0, x1, z0), "n": (x0, z1, x1, z1), "o": (x0, z0, x0, z1), "e": (x1, z0, x1, z1)}
        for lado, (a, b, c, d) in defs.items():
            cfg = lados.get(lado, {})
            if cfg is False:
                continue
            self.pared(a, b, c, d, alto, color, grosor=grosor, y=y, **cfg)

    # ------------------------------------------------------------------ elementos del modo
    def ventana(self, zona, x, z, yaw, y=0.0):
        fx, fz = math.sin(yaw), math.cos(yaw)
        self.ventanas.append(dict(zona=zona, x=round(x, 3), z=round(z, 3),
                                  dentro=(round(x + fx * 1.2, 3), round(z + fz * 1.2, 3)),
                                  fuera=(round(x - fx * 3.0, 3), round(z - fz * 3.0, 3)), yaw=yaw))

    def puerta(self, estilo, costo, zonas, cx, cz, eje, y=0.0, electrica=False, nombre=None, ancho=ANCHO_PUERTA,
               alto=ALTO_PUERTA, color=None):
        """Llena un hueco de puerta con cajas solidas del grupo "puerta:N".
        eje "x": el muro corre a lo largo de x (en z = cz); "z": a lo largo de z (en x = cx)."""
        k = self.k
        n = len(self.puertas)
        i0 = len(k.cajas)
        horiz = eje == "x"

        def pieza(u, yb, v, su, sy, sv, col, yaw=0.0, var=0.06):
            # u: a lo largo del muro (desde el centro), v: perpendicular
            if horiz:
                k.caja(cx + u, y + yb, cz + v, su, sy, sv, col, yaw=yaw, var=var)
            else:
                k.caja(cx + v, y + yb, cz + u, sv, sy, su, col, yaw=yaw, var=var)

        W = ancho + 0.1
        if estilo == "Puerta":
            col = color or (104, 70, 44)
            for s in (-1, 1):
                pieza(s * W / 4, 0.0, 0.0, W / 2 - 0.02, alto - 0.02, 0.14, col)
                for yy in (0.5, 1.25, 2.0):
                    pieza(s * W / 4, yy, 0.09 * s, W / 2 - 0.2, 0.12, 0.04, tuple(int(c * 0.8) for c in col))
            pieza(0.0, 0.0, 0.0, 0.06, alto, 0.2, (60, 42, 28))
            for s in (-1, 1):
                pieza(-s * 0.14, 1.05, s * 0.1, 0.05, 0.14, 0.05, (180, 150, 70))
        elif estilo == "Reja":
            col = color or (52, 54, 58)
            m = int(W / 0.2)
            for i in range(m + 1):
                pieza(-W / 2 + W * i / m, 0.0, 0.0, 0.07, alto, 0.07, col, var=0.02)
            for yy in (0.15, 1.15, alto - 0.15):
                pieza(0.0, yy - 0.05, 0.0, W, 0.1, 0.1, col, var=0.02)
            pieza(0.0, 1.0, 0.07, 0.35, 0.3, 0.08, (150, 140, 60))       # candado
        else:  # Escombros: cajas, tablas y costales
            madera = [(118, 86, 54), (96, 70, 46), (132, 100, 64), (84, 62, 42)]
            pieza(-W / 4, 0.0, 0.0, W / 2, 1.0, 1.0, k.rng.choice(madera))
            pieza(W / 4, 0.0, 0.05, W / 2, 0.85, 0.95, k.rng.choice(madera))
            pieza(-W / 4 + 0.15, 1.0, -0.05, W / 2 - 0.1, 0.8, 0.9, k.rng.choice(madera))
            pieza(W / 4 - 0.1, 0.85, 0.0, W / 2 - 0.15, 0.7, 0.8, k.rng.choice(madera))
            pieza(0.0, 1.6, 0.05, W * 0.55, 0.6, 0.7, k.rng.choice(madera))
            pieza(0.0, 1.2, -0.55, W + 0.2, 0.18, 0.08, (90, 66, 44), yaw=0.0)
            pieza(0.0, 0.6, 0.55, W + 0.2, 0.18, 0.08, (90, 66, 44))
            pieza(-W / 2 + 0.25, 0.0, 0.6, 0.6, 0.35, 0.45, (150, 135, 95))
            pieza(W / 2 - 0.3, 0.0, -0.6, 0.5, 0.5, 0.4, (70, 70, 72))
        idx = list(range(i0, len(k.cajas)))
        for i in idx:
            k.cajas[i].grupo = f"puerta:{n}"
        yaw = 0.0 if horiz else PI / 2
        self.puertas.append(dict(nombre=nombre or estilo, costo=0 if electrica else int(costo),
                                 zonas=tuple(zonas), electrica=bool(electrica), x=float(cx), y=round(y + 1.3, 3),
                                 z=float(cz), cajas=idx, yaw=yaw))
        return n

    def brote(self, zona, x, z):
        self.brotes.append(dict(zona=zona, x=float(x), z=float(z)))
        k = self.k
        k.deco(x, 0.0, z, 1.4, 0.03, 1.1, (62, 48, 36), yaw=k.rng.uniform(0, 3), var=0.15)

    def arma(self, arma, costo, x, z, yaw, zona, y=1.4):
        """Silueta de gis de un arma sobre la pared. (x, z) en la superficie del muro."""
        self.armas.append(dict(arma=arma, costo=int(costo), x=round(x, 3), y=round(y, 3), z=round(z, 3), yaw=yaw,
                               zona=zona))
        t, o = 0.035, 0.03
        largo = {"pistola": 0.45, "revolver": 0.5, "subfusil": 0.8, "escopeta": 1.15, "rifle": 1.1,
                 "carabina": 1.0, "cuerno": 1.0, "tirador": 1.3}.get(arma, 1.0)
        p = [(0, 0.05, o, largo * 0.55, t, t, TIZA, "d"),          # lomo
             (0, -0.07, o, largo * 0.45, t, t, TIZA, "d"),         # vientre
             (largo * 0.42, 0.02, o, largo * 0.4, t, t, TIZA, "d"),  # canon
             (-largo * 0.07, -0.18, o, t, 0.22, t, TIZA, "d"),     # empunadura
             (-largo * 0.28, -0.01, o, t, 0.12, t, TIZA, "d")]
        if largo > 0.6:
            p += [(-largo * 0.42, -0.03, o, largo * 0.22, t, t, TIZA, "d"),
                  (-largo * 0.53, -0.08, o, t, 0.18, t, TIZA, "d"),
                  (largo * 0.12, -0.17, o, t, 0.2, t, TIZA, "d")]
        # recuadro
        w = largo + 0.35
        p += [(0, 0.28, o, w, t, t, TIZA, "d"), (0, -0.38, o, w, t, t, TIZA, "d"),
              (-w / 2, -0.05, o, t, 0.66, t, TIZA, "d"), (w / 2, -0.05, o, t, 0.66, t, TIZA, "d")]
        self.k.grupo(x, y, z, yaw, p)

    def lugar_caja(self, x, z, yaw, zona):
        self.cajas_m.append(dict(x=round(x, 3), z=round(z, 3), yaw=yaw, zona=zona))
        # marca de gis en el piso
        self.k.deco(x, 0.035, z, 1.7, 0.01, 0.9, (90, 84, 70), yaw=yaw, var=0.0)

    def ventaja(self, tipo, x, z, yaw, zona, y=0.0):
        """Maquina expendedora (0.9 x 2.0 x 0.7). (x, z) = centro de la maquina."""
        col = COLOR_VENTAJA[tipo]
        osc = tuple(int(c * 0.55) for c in col)
        claro = tuple(min(255, int(c * 1.5) + 40) for c in col)
        p = [(0, 0, 0, 0.9, 2.0, 0.7, col, "s"),
             (0, 2.0, -0.05, 0.95, 0.18, 0.75, osc, "d"),
             (0, 1.45, 0.36, 0.7, 0.42, 0.03, claro, "e"),
             (0, 0.55, 0.36, 0.55, 0.6, 0.03, (30, 30, 34), "d"),
             (0.3, 1.0, 0.37, 0.08, 0.25, 0.03, (200, 200, 200), "d"),
             (0, 0.1, 0.37, 0.7, 0.1, 0.03, osc, "d"),
             (-0.46, 0, 0, 0.04, 2.0, 0.7, osc, "d"), (0.46, 0, 0, 0.04, 2.0, 0.7, osc, "d")]
        self.k.grupo(x, y, z, yaw, p)
        self.ventajas.append(dict(tipo=tipo, x=round(x, 3), z=round(z, 3), yaw=yaw, zona=zona))

    def poner_mejora(self, x, z, yaw, zona):
        self.mejora = dict(x=round(x, 3), z=round(z, 3), yaw=yaw, zona=zona)

    def interruptor(self, x, z, yaw, zona, y=0.0):
        """Tablero con palanca grande. (x, z) = frente del tablero."""
        fx, fz = math.sin(yaw), math.cos(yaw)
        cx, cz = x - fx * 0.2, z - fz * 0.2
        p = [(0, 0.5, 0, 1.3, 1.9, 0.35, (70, 76, 70), "s"),
             (0, 1.95, 0, 1.4, 0.12, 0.4, (50, 54, 50), "d"),
             (0, 1.05, 0.19, 1.1, 1.2, 0.03, (52, 56, 52), "d"),
             (0, 1.85, 0.19, 0.9, 0.08, 0.03, (200, 170, 40), "d"),
             (0.35, 1.2, 0.26, 0.12, 0.5, 0.12, (30, 30, 30), "d"),
             (0.35, 1.68, 0.26, 0.22, 0.1, 0.22, (170, 30, 30), "d"),
             (-0.3, 1.45, 0.21, 0.14, 0.14, 0.03, (200, 40, 30), "e"),
             (-0.3, 1.2, 0.21, 0.14, 0.14, 0.03, (40, 40, 40), "d"),
             (0, 0.62, 0.2, 0.5, 0.18, 0.03, (220, 200, 60), "d")]
        self.k.grupo(cx, y, cz, yaw, p)
        for dy in (2.1, 2.5, 2.9):
            self.k.deco(cx - 0.45, y + dy, cz, 0.08, 0.4, 0.08, (40, 40, 40))
        self.energia = dict(x=round(x, 3), y=round(y + 1.4, 3), z=round(z, 3), yaw=yaw, zona=zona)

    def secreto(self, tipo, x, y, z):
        self.secretos.append(dict(tipo=tipo, x=round(x, 3), y=round(y, 3), z=round(z, 3)))

    def letrero(self, texto, x, y, z, eje, paso=0.22, col=(255, 210, 120), dir_=1):
        """Letras de pixeles emisivas sobre una fachada (eje 'x' o 'z'), de izquierda a derecha segun dir_."""
        k = self.k
        n = len(texto)
        ancho = n * 4 * paso
        for i, ch in enumerate(texto):
            filas = _FUENTE.get(ch, _FUENTE[" "])
            for fr, fila in enumerate(filas):
                for fc, bit in enumerate(fila):
                    if bit != "1":
                        continue
                    u = (-ancho / 2 + (i * 4 + fc + 0.5) * paso) * dir_
                    yy = y + (4 - fr) * paso
                    if eje == "x":
                        k.deco(x + u, yy, z, paso * 0.86, paso * 0.86, 0.05, col, emis=1.0, var=0.0)
                    else:
                        k.deco(x, yy, z + u, 0.05, paso * 0.86, paso * 0.86, col, emis=1.0, var=0.0)

    def datos(self, inicio, mision, caja_inicial=0, abiertas=(0,)):
        return dict(zonas=self.zonas, zonas_abiertas=list(abiertas), puertas=self.puertas, ventanas=self.ventanas, brotes=self.brotes,
                    armas_pared=self.armas, caja=self.cajas_m, caja_inicial=caja_inicial, ventajas=self.ventajas,
                    mejora=self.mejora, energia=self.energia, secretos=self.secretos, mision=mision,
                    inicio=list(inicio))


# ====================================================================== mapa 1: Cine Esplendor
def _terreno_cine():
    """Piso con dos desniveles: la cabina de proyeccion (+3.5 m, con rampa) y el escenario (+1.0 m).
    La rejilla esta desplazada 0.25 m para que cada escalon quede bajo un muro de 0.5 m."""
    x0, z0, celda = -32.25, -30.25, 0.5
    nx, nz = 129, 124
    X, Z = np.meshgrid(x0 + np.arange(nx + 1) * celda, z0 + np.arange(nz + 1) * celda)
    H = np.zeros(X.shape)
    cab = (np.abs(X) < 14.5) & (Z > -27.5) & (Z < -19.5)
    H[cab] = 3.5
    ram = (X > -26.5) & (X < -14.5) & (Z > -25.5) & (Z < -19.5)
    H[ram] = 3.5 * np.clip((X[ram] + 25.25) / 10.5, 0.0, 1.0)
    esc = (np.abs(X) < 18) & (Z > 23) & (Z < 30.5)
    H[esc] = 1.0
    return Terreno(x0, z0, celda, H)


def _color_cine(cx, cz, h, ny):
    alfombra = np.array((74, 26, 30)) / 255
    concreto = np.array((92, 88, 82)) / 255
    duela = np.array((104, 76, 50)) / 255
    cabina = np.array((72, 64, 56)) / 255
    sala = (np.abs(cx) < 30.5) & (cz > -19.5) & (cz < 30.5)
    col = np.where(sala[:, None], alfombra, concreto)
    col = np.where(((h > 0.95) & (h < 1.05) & (cz > 22.5))[:, None], duela, col)
    col = np.where((h > 3.45)[:, None], cabina, col)
    col = np.where(((h > 0.05) & (h < 3.45) & (cx < -14))[:, None], concreto * 0.9, col)
    col = np.where((ny < 0.75)[:, None], duela * 0.5, col)
    return col.astype("f8")


def mapa_cine():
    m = _Mapa(101)
    k = m.k
    Z_VES, Z_DUL, Z_SALA, Z_CAM, Z_CAB, Z_CALL = (m.zona("Vestíbulo"), m.zona("Dulcería"), m.zona("Sala principal"),
                                                  m.zona("Camerinos"), m.zona("Cabina de proyección"),
                                                  m.zona("Callejón"))
    ter = _terreno_cine()
    rojo, crema, oro = (128, 44, 42), (196, 178, 140), (196, 156, 72)
    sala_c, cam_c, cab_c, ladrillo = (66, 34, 34), (150, 128, 104), (98, 92, 84), (112, 62, 48)
    PB = 3.5   # piso de la cabina

    # ---------------------------------------------------------------- suelo, calle y exterior
    k.deco(0, -0.33, 0, 320, 0.3, 300, (46, 45, 44), var=0.0)
    k.plano(-60, -50, 60, -44.5, -0.01, (38, 38, 40))                 # calle
    k.plano(-60, -44.5, 60, -41.75, 0.0, (110, 106, 100))              # banqueta
    for x in range(-56, 60, 6):
        k.deco(x, 0.0, -47.3, 2.4, 0.01, 0.14, (190, 180, 110), var=0.0)
    k.plano(30.75, -41.25, 42.25, 40.25, 0.0, (52, 52, 54))            # callejon (asfalto)
    for (x, z, sx, sz) in ((35, -12, 3.0, 1.8), (38, 9, 2.2, 1.4), (34, 28, 2.6, 2.0)):
        k.deco(x, 0.012, z, sx, 0.004, sz, (26, 30, 38), var=0.0)      # charcos
    k.siluetas(-60, 60, -50, 50, 4, (40, 38, 40), 9, 22, paso=13, prof=(8, 12))
    for x in (-40, -16, 16, 40):
        k.poste(x, -44.8, altura=6.0, brazo=1.0, dir_brazo=0.0, luz=False)
    k.luz(-16, 5.4, -43.8, 14.0, (1.0, 0.7, 0.45))
    k.luz(40, 5.4, -43.8, 14.0, (1.0, 0.7, 0.45))
    k.sedan(-26, -47.8, PI / 2, (90, 110, 120))
    k.pickup(22, -48.0, -PI / 2, (140, 120, 80), quemado=True)
    k.fuegos.append(((22.0, 0.9, -48.0), 0.7))
    k.luz(22, 1.5, -48, 7.0, (1.4, 0.7, 0.3))
    # lote baldio al poniente
    for i in range(14):
        k.roca(k.rng.uniform(-58, -34), k.rng.uniform(-38, 46), 0.0, k.rng.uniform(0.4, 1.0))
    k.camion(-45, 10, 0.3, quemado=True)

    # ---------------------------------------------------------------- fachada y muros exteriores
    m.pared(-30.5, -41.5, 30.5, -41.5, 10.0, crema, grosor=0.5,
            ventanas=[(-10, Z_VES, 1), (-4, Z_VES, 1), (4, Z_VES, 1), (10, Z_VES, 1), (22, Z_DUL, 1), (-22, Z_CAB, 1)])
    m.pared(-30.5, -41.5, -30.5, -19.5, 7.0, crema, grosor=0.5, ventanas=[(-36, Z_CAB, 1), (-30, Z_CAB, 1)])
    m.pared(-30.5, -19.5, -30.5, 30.5, 12.5, ladrillo, grosor=0.5,
            ventanas=[(-12, Z_SALA, 1), (0, Z_SALA, 1), (12, Z_SALA, 1), (24, Z_SALA, 1)])
    m.pared(-30.5, 30.5, -30.5, 40.5, 4.2, ladrillo, grosor=0.5)
    m.pared(30.5, -41.5, 30.5, -19.5, 7.0, ladrillo, grosor=0.5, puertas=[-30],
            ventanas=[(-38, Z_DUL, -1), (-24, Z_DUL, -1)])
    m.pared(30.5, -19.5, 30.5, 30.5, 12.5, ladrillo, grosor=0.5, ventanas=[(-6, Z_SALA, -1), (14, Z_SALA, -1)])
    m.pared(30.5, 30.5, 30.5, 40.5, 4.2, ladrillo, grosor=0.5, puertas=[32])
    m.pared(-30.5, 40.5, 30.5, 40.5, 4.2, ladrillo, grosor=0.5,
            ventanas=[(-12, Z_CAM, -1), (0, Z_CAM, -1), (12, Z_CAM, -1), (24, Z_CAM, -1)])
    # callejon: barda de ladrillo y reja de la calle
    m.pared(42.5, -41.5, 42.5, 40.5, 8.0, (96, 56, 44), grosor=0.5)
    m.pared(30.5, 40.5, 42.5, 40.5, 8.0, (96, 56, 44), grosor=0.5)
    for i in range(3):
        x = 30.5 + 12 * (i + 0.5) / 3
        k.caja(x, 0.0, -41.5, 4.0, 3.4, 0.12, (60, 62, 64), solida=True, bala=False, vista=False, var=0.02)
    for x in np.arange(31.0, 42.5, 0.5):
        k.deco(float(x), 0.0, -41.6, 0.05, 3.4, 0.05, (80, 82, 86))
    for yy in (0.1, 1.7, 3.3):
        k.deco(36.5, yy, -41.6, 12.0, 0.08, 0.08, (80, 82, 86))
    k.deco(36.5, 3.4, -41.6, 12.0, 0.25, 0.25, (90, 90, 90))   # alambre de puas

    # marquesina y letreros
    k.deco(0, 4.2, -43.3, 30.0, 0.7, 3.2, (60, 30, 32))
    k.deco(0, 4.9, -43.3, 30.4, 0.12, 3.4, oro)
    for i in range(30):
        x = -14.5 + i
        enc = i % 3 != 1
        k.deco(x, 4.25, -44.95, 0.16, 0.16, 0.08, (255, 220, 150) if enc else (60, 50, 40), emis=1.0 if enc else 0.0)
    k.deco(0, 4.45, -44.92, 22.0, 0.35, 0.04, (230, 222, 200), emis=0.35)
    m.letrero("CINE", 0, 7.9, -41.8, "x", paso=0.2, col=(255, 90, 70), dir_=-1)
    m.letrero("ESPLENDOR", 0, 5.6, -41.8, "x", paso=0.24, col=(255, 214, 120), dir_=-1)
    k.luz(0, 3.6, -44.0, 12.0, (1.3, 0.85, 0.5))
    for x in (-14, 14):
        k.deco(x, 0, -41.9, 1.0, 10.0, 0.25, oro)
    for x in (-27, -18, 18, 27):
        k.deco(x, 1.0, -41.85, 2.2, 2.8, 0.05, (30, 26, 28))           # vitrinas de carteles
        k.deco(x, 1.2, -41.88, 1.6, 2.3, 0.04, k.rng.choice([(150, 60, 40), (60, 90, 130), (170, 140, 60)]))

    # ---------------------------------------------------------------- vestibulo (zona 0)
    k.plano(-14.35, -41.25, 14.35, -27.75, 0.02, (104, 28, 34))
    k.plano(-12.5, -40, 12.5, -29, 0.025, (140, 40, 44))
    k.plano(-11.8, -39.3, 11.8, -29.7, 0.03, (104, 28, 34))
    m.pared(-14.5, -41.5, -14.5, -27.5, 4.6, rojo)
    m.pared(14.5, -41.5, 14.5, -27.5, 4.6, rojo, puertas=[-34], marco=oro)
    m.pared(-14.5, -27.5, 14.5, -27.5, 7.2, rojo, grosor=0.5)
    k.losa(-14.6, -41.6, 14.6, -27.4, 4.5, 0.3, (64, 30, 30))
    for x in (-7, 7):
        k.caja(x, 0, -34.5, 0.8, 4.5, 0.8, crema)
        k.deco(x, 3.9, -34.5, 1.1, 0.35, 1.1, oro)
        k.deco(x, 0, -34.5, 1.0, 0.3, 1.0, oro)
    # taquilla
    k.caja(0, 0, -28.4, 6.0, 1.1, 0.9, (90, 40, 34))
    k.deco(0, 1.1, -28.4, 6.2, 0.06, 1.0, oro)
    for x in (-2.9, -1, 1, 2.9):
        k.deco(x, 1.16, -28.75, 0.06, 1.3, 0.06, oro)
    k.deco(0, 2.4, -28.75, 6.0, 0.4, 0.06, (40, 20, 20))
    k.deco(1.5, 1.12, -28.3, 0.4, 0.25, 0.3, (60, 60, 60))       # caja registradora
    for z in (-38.5, -30.5):
        k.caja(-13.6, 0, z, 0.6, 0.45, 2.2, (90, 60, 40))
    m.ventaja("segundo_aliento", -13.95, -34.5, PI / 2, Z_VES)
    m.arma("escopeta", 500, -8.0, -27.76, PI, Z_VES)
    m.arma("revolver", 600, 8.0, -27.76, PI, Z_VES)
    for x, z, yaw in ((-14.33, -38.0, PI / 2), (14.33, -38.5, -PI / 2), (14.33, -30.0, -PI / 2), (-14.33, -30.5, PI / 2)):
        k.grupo(x, 1.1, z, yaw, [(0, 0, 0.03, 1.2, 1.7, 0.04, oro, "d"),
                                 (0, 0.1, 0.06, 1.0, 1.45, 0.03, k.rng.choice([(120, 40, 40), (40, 70, 110),
                                                                                (150, 120, 50), (60, 90, 60)]), "d")])
    k.deco(0, 4.1, -34.5, 2.4, 0.3, 2.4, oro)          # candil
    k.deco(0, 3.9, -34.5, 1.6, 0.2, 1.6, (255, 220, 160), emis=1.0)
    k.luz(0, 3.6, -34.5, 11.0, (1.15, 0.8, 0.5))
    k.luz(-10, 3.0, -30.5, 6.0, (0.9, 0.55, 0.35))

    # ---------------------------------------------------------------- dulceria (zona 1)
    k.plano(14.65, -41.25, 30.25, -19.75, 0.02, (70, 62, 58))
    for i in range(8):
        for j in range(11):
            if (i + j) % 2 == 0:
                k.deco(15.6 + i * 1.95, 0.026, -40.3 + j * 1.95, 1.95, 0.004, 1.95, (150, 146, 136), var=0.0)
    k.losa(14.4, -41.6, 30.6, -19.4, 4.5, 0.3, (58, 50, 48))
    k.caja(21, 0, -37.0, 8.0, 1.05, 1.0, (150, 40, 40))
    k.deco(21, 1.05, -37.0, 8.2, 0.05, 1.1, (200, 200, 200))
    k.deco(21, 1.1, -37.0, 7.6, 0.5, 0.8, (170, 200, 210), var=0.0)    # vitrina
    k.deco(18.0, 1.6, -37.2, 1.0, 1.1, 0.8, (230, 200, 60), emis=0.4)  # palomera
    k.deco(18.0, 1.65, -37.2, 0.8, 0.5, 0.6, (250, 240, 200), emis=0.8)
    k.deco(24.0, 1.6, -37.3, 1.2, 0.8, 0.6, (60, 60, 64))              # refresquera
    for x in (23.6, 24.0, 24.4):
        k.deco(x, 1.75, -36.98, 0.2, 0.4, 0.05, k.rng.choice([(200, 40, 40), (240, 140, 40), (60, 160, 60)]), emis=0.5)
    k.deco(21, 2.6, -41.2, 9.0, 1.2, 0.06, (40, 30, 30))
    m.letrero("DULCERIA", 21, 2.4, -41.13, "x", paso=0.11, col=(255, 120, 170), dir_=1)
    for z in (-25.0, -23.5):
        k.caja(15.2, 0, z, 0.8, 1.8, 0.8, (30, 30, 60))
        k.deco(15.62, 1.1, z, 0.04, 0.5, 0.6, (80, 200, 255), emis=0.8)
    for x, z in ((19.5, -30.5), (25.5, -27.0), (19.5, -24.5)):
        k.caja(x, 0, z, 1.0, 0.75, 1.0, (40, 36, 34))
        for dx, dz in ((0.9, 0), (-0.9, 0)):
            k.caja(x + dx, 0, z + dz, 0.45, 0.45, 0.45, (150, 40, 40))
    m.ventaja("relampago", 27.0, -20.15, PI, Z_DUL)
    m.arma("subfusil", 1000, 14.66, -30.5, PI / 2, Z_DUL)
    m.lugar_caja(29.8, -34.5, -PI / 2, Z_DUL)
    k.caja(29.75, 0, -21.6, 0.8, 1.6, 1.6, (90, 64, 44))                 # estante
    k.luz(21, 4.0, -31, 10.0, (1.15, 0.55, 0.65))
    k.luz(27, 3.0, -22, 6.0, (0.5, 1.0, 0.6))

    # ---------------------------------------------------------------- sala principal (zona 2)
    m.pared(-30.5, -19.5, 30.5, -19.5, 12.5, sala_c, grosor=0.5, puertas=[-27, 20], marco=oro,
            huecos=[(-6, 1.2, PB + 1.1, PB + 2.0), (0, 1.2, PB + 1.1, PB + 2.0), (6, 1.2, PB + 1.1, PB + 2.0)])
    for x in (-24.5, 24.5):
        m.pared(x, -19.5, x, 30.5, 12.5, sala_c, grosor=0.4, arcos=[(-14, 4.0, 3.6), (2, 4.0, 3.6), (18, 4.0, 3.6)])
        for z in (-14, 2, 18):
            k.deco(x, 3.6, z, 0.5, 0.3, 4.4, oro)
            k.deco(x - math.copysign(0.24, x), 3.0, z, 0.04, 0.22, 0.6, (40, 220, 90), emis=1.0)
    m.pared(-30.5, 30.5, 30.5, 30.5, 12.5, sala_c, grosor=0.5, puertas=[-27], marco=oro)
    k.losa(-30.6, -19.6, 30.6, 30.6, 12.4, 0.4, (40, 26, 26))
    for z in np.arange(-15, 30, 9.0):
        k.deco(0, 12.0, float(z), 48, 0.5, 0.5, oro)
    k.plano(-2.5, -19.25, 2.5, 22.7, 0.02, (120, 34, 40))
    for z in np.arange(-15.5, 19, 3.0):
        z = float(z)
        for x0, x1 in ((-17.0, -3.0), (3.0, 17.0)):
            for a0 in (x0, (x0 + x1) / 2):
                a1 = a0 + (x1 - x0) / 2
                k.caja((a0 + a1) / 2, 0, z + 0.05, a1 - a0, 0.5, 0.7, (120, 26, 32), var=0.03)
                k.caja((a0 + a1) / 2, 0, z - 0.38, a1 - a0, 1.05, 0.14, (100, 22, 28), var=0.03)
            n = int((x1 - x0) / 0.58)
            for i in range(n + 1):
                k.deco(x0 + i * (x1 - x0) / n, 0.5, z, 0.07, 0.22, 0.7, (40, 30, 26))
    # escenario, pantalla y telon
    k.deco(0, 0, 23.0, 36.0, 1.0, 0.5, (70, 48, 32))
    for x in (-18, 18):
        k.deco(x, 0, 26.75, 0.5, 1.0, 7.5, (70, 48, 32))
    for x in np.arange(-17, 18, 2.0):
        k.deco(float(x), 0.9, 22.72, 0.18, 0.1, 0.04, (255, 200, 120), emis=1.0)
    k.deco(0, 2.6, 30.22, 33.0, 8.8, 0.04, (24, 22, 22), var=0.0)       # marco
    k.deco(0, 3.0, 30.18, 32.0, 8.0, 0.04, (82, 82, 80), var=0.0, emis=0.12)       # pantalla
    for s in (-1, 1):
        for i in range(5):
            k.deco(s * (17.0 + i * 0.35), 1.0, 29.6 - i * 0.05, 0.4, 10.6, 0.3 + 0.1 * (i % 2), (130, 20, 28))
    k.deco(0, 10.9, 29.7, 36.0, 1.3, 0.6, (120, 18, 26))
    k.deco(0, 10.85, 29.38, 36.0, 0.12, 0.04, oro)
    k.caja(-12.5, 1.0, 26.5, 1.6, 1.3, 0.7, (24, 20, 18))               # piano viejo
    k.deco(-12.5, 2.3, 26.5, 1.6, 0.05, 0.7, (200, 200, 200))
    k.caja(10, 1.0, 27.5, 1.2, 0.9, 1.0, (100, 76, 50))                  # baul
    m.lugar_caja(-21.0, 29.75, PI, Z_SALA)
    m.arma("rifle", 1200, -30.24, -6.0, PI / 2, Z_SALA)
    m.arma("carabina", 1400, 30.24, 4.0, -PI / 2, Z_SALA)
    m.ventaja("doble_tiro", 29.85, 24.0, -PI / 2, Z_SALA)
    for z in (-10, 8, 22):
        for x in (-29.9, 29.9):
            k.deco(x, 3.2, z, 0.25, 0.6, 0.35, (255, 190, 120), emis=1.0)
    k.luz(-27.5, 3.4, 8, 9.0, (0.95, 0.6, 0.35))
    k.luz(27.5, 3.4, -10, 9.0, (0.95, 0.6, 0.35))
    k.luz(0, 7.0, 25, 16.0, (0.55, 0.6, 1.0))
    k.luz(0, 9.0, 2, 24.0, (0.75, 0.52, 0.46))
    k.luz(-27.5, 3.0, 24, 7.0, (0.8, 0.45, 0.3))
    k.luz(-12, 5.0, -8, 14.0, (0.7, 0.45, 0.35))
    k.luz(12, 5.0, 10, 14.0, (0.7, 0.45, 0.35))

    # ---------------------------------------------------------------- camerinos (zona 3)
    k.plano(-30.25, 30.75, 30.25, 40.25, 0.02, (96, 90, 82))
    m.pared(-30.5, 34.5, 30.5, 34.5, 3.8, cam_c, arcos=[(-24, 2.0, 2.4), (-12, 2.0, 2.4), (0, 2.0, 2.4),
                                                        (12, 2.0, 2.4), (24, 2.0, 2.4)])
    for x in (-18.5, -6.5, 6.5, 18.5):
        m.pared(x, 34.5, x, 40.5, 3.8, cam_c)
    k.losa(-30.6, 30.4, 30.6, 40.6, 3.8, 0.3, (80, 74, 66))
    m.interruptor(-24.0, 40.25, PI, Z_CAM)
    for x in (-28.8, -27.4, -20.6, -19.2):
        k.caja(x, 0, 39.7, 0.9, 1.6, 0.6, (64, 70, 66))
        k.deco(x, 1.2, 39.38, 0.3, 0.1, 0.03, (60, 220, 80), emis=1.0)
    k.deco(-24, 3.4, 40.1, 12.0, 0.15, 0.15, (60, 60, 60))
    for x0 in (-18.5, -6.5, 6.5, 18.5):
        for dz in (35.7, 37.3):
            k.deco(x0 + 0.25, 1.15, dz, 0.04, 0.9, 1.1, (170, 190, 200))       # espejo
            for b in range(4):
                k.deco(x0 + 0.27, 1.1 + b * 0.32, dz - 0.6, 0.05, 0.08, 0.08, (255, 240, 200), emis=1.0)
        k.caja(x0 + 0.55, 0, 36.5, 0.6, 0.75, 3.0, (110, 80, 56))
    m.secreto("radio", 30.0 - 0.6, 0.8, 38.0)
    k.caja(29.6, 0, 38.0, 0.9, 0.75, 1.1, (110, 80, 56))
    for z in (36.0, 39.6):
        k.deco(25.0, 0, z, 3.0, 1.9, 0.5, k.rng.choice([(150, 40, 80), (40, 90, 140), (200, 160, 50)]))
    m.ventaja("coloso", 7.05, 38.5, PI / 2, Z_CAM)
    m.lugar_caja(-3.5, 39.8, PI, Z_CAM)
    m.arma("cuerno", 1200, -6.0, 34.34, PI, Z_CAM)
    rollo2 = (-17.4, 0.78, 36.5)
    k.luz(-24, 3.0, 37.5, 7.0, (0.5, 0.9, 0.6))
    k.luz(0, 3.2, 32.5, 10.0, (0.9, 0.7, 0.45))
    k.luz(-12, 3.0, 37.5, 6.0, (1.0, 0.8, 0.55))
    k.luz(12, 3.0, 37.5, 6.0, (1.0, 0.8, 0.55))
    k.luz(24, 3.0, 37.5, 6.0, (1.0, 0.65, 0.5))

    # ---------------------------------------------------------------- ala poniente, rampa y cabina (zona 4)
    k.plano(-30.25, -41.25, -14.65, -25.75, 0.02, (84, 80, 74))
    k.plano(-30.25, -25.75, -26.6, -19.75, 0.02, (84, 80, 74))
    m.pared(-26.5, -25.5, -14.5, -25.5, 7.2, cab_c, grosor=0.5)
    m.pared(-14.5, -27.5, -14.5, -25.5, 7.2, cab_c, grosor=0.5)
    m.pared(14.5, -27.5, 14.5, -19.5, 7.2, cab_c, grosor=0.5)
    k.losa(-30.6, -41.6, -14.4, -25.4, 4.0, 0.3, (70, 66, 60))
    k.losa(-30.6, -25.6, -26.4, -19.4, 4.0, 0.3, (70, 66, 60))
    k.losa(-26.6, -25.6, -14.4, -19.4, 7.2, 0.3, (70, 66, 60))
    k.losa(-14.6, -27.6, 14.6, -19.4, 6.8, 0.3, (62, 58, 54))
    # oficina del gerente
    k.deco(-14.68, 0, -34.5, 0.04, 4.0, 13.5, cab_c)
    k.caja(-21.0, 0, -37.5, 1.8, 0.78, 0.9, (96, 66, 42))
    k.deco(-21.4, 0.78, -37.4, 0.5, 0.35, 0.4, (50, 50, 50))
    k.caja(-21.0, 0, -38.6, 0.55, 0.5, 0.55, (40, 40, 40))
    for z in (-40.6, -39.6):
        k.caja(-15.1, 0, z, 0.6, 1.4, 0.8, (90, 96, 90))
    k.caja(-15.2, 0, -29.0, 0.8, 1.0, 0.8, (50, 52, 54))                 # caja fuerte
    k.deco(-15.62, 0.55, -29.0, 0.04, 0.2, 0.2, (180, 170, 90))
    for x in np.arange(-25.5, -17.0, 1.7):
        k.caja(float(x), 0, -26.05, 1.5, 2.2, 0.45, (70, 60, 50))
        for yy in (0.5, 1.2, 1.9):
            for dx in (-0.4, 0.0, 0.4):
                k.deco(float(x) + dx, yy, -26.15, 0.36, 0.08, 0.36, (150, 150, 155))  # latas de pelicula
    m.lugar_caja(-29.8, -33.0, PI / 2, Z_CAB)
    k.luz(-22, 3.5, -33, 9.0, (0.9, 0.75, 0.5))
    k.luz(-20, PB + 3.0, -22.5, 8.0, (0.8, 0.7, 0.6))
    for x in np.arange(-25.0, -14.6, 1.0):     # pasamanos de la rampa
        y = PB * min(1.0, max(0.0, (x + 25.25) / 10.5))
        k.deco(float(x), y + 0.9, -24.95, 1.02, 0.06, 0.06, (150, 140, 120))
    # cabina
    k.deco(0, PB, -27.22, 28.5, 3.3, 0.04, cab_c)
    k.deco(0, PB, -19.78, 28.5, 3.3, 0.04, cab_c, var=0.0)
    for x in (-6, 0, 6):
        k.caja(x, PB, -21.1, 0.8, 1.3, 1.6, (50, 54, 58))
        k.deco(x, PB + 1.3, -21.1, 0.5, 0.5, 1.2, (40, 42, 46))
        k.deco(x, PB + 1.75, -21.6, 0.08, 0.7, 0.7, (70, 70, 74))         # bobina
        k.deco(x, PB + 1.75, -20.6, 0.08, 0.7, 0.7, (70, 70, 74))
        k.deco(x, PB + 1.5, -20.25, 0.25, 0.25, 0.3, (220, 220, 200), emis=0.3 if x else 0.0)
    for x in (-12.5, -11.0):
        k.caja(x, PB, -26.9, 1.3, 2.0, 0.5, (70, 60, 50))
    k.caja(-8.0, PB, -26.7, 1.2, 0.8, 0.8, (90, 66, 44))
    m.secreto("radio", -8.0, PB + 0.8, -26.7)
    m.poner_mejora(11.5, -23.5, -PI / 2, Z_CAB)
    k.luz(0, PB + 2.6, -23.5, 9.0, (0.6, 0.75, 1.0))
    k.deco(0, PB + 2.9, -23.5, 0.6, 0.1, 0.3, (220, 230, 255), emis=1.0)

    # ---------------------------------------------------------------- callejon (zona 5)
    for z in (-25.0, 30.0):
        k.caja(41.4, 0, z, 1.2, 1.3, 2.0, (40, 70, 50))
        k.deco(41.4, 1.3, z, 1.3, 0.1, 2.1, (30, 50, 36))
    k.sedan(40.9, 8.0, 0.0, (120, 60, 40), quemado=True)
    m.ventaja("pies_ligeros", 41.85, -3.0, -PI / 2, Z_CALL)
    m.arma("tirador", 1500, 42.24, 18.0, -PI / 2, Z_CALL)
    m.lugar_caja(41.8, -12.0, -PI / 2, Z_CALL)
    k.caja(33.0, 0, 39.6, 1.0, 1.0, 1.0, (118, 86, 54))
    k.caja(34.1, 0, 39.7, 0.9, 0.8, 0.9, (96, 70, 46))
    m.secreto("radio", 33.0, 1.0, 39.6)
    rollo3 = (41.4, 1.35, 30.0)
    k.caja(34.0, 0, 21.0, 0.6, 0.9, 0.6, (70, 60, 50))
    k.fuegos.append(((34.0, 0.9, 21.0), 0.6))
    for z0 in (-30.0, 0.0, 22.0):        # escalera de incendios
        for lvl in (4.5, 8.0):
            k.deco(31.6, lvl, z0, 1.6, 0.08, 6.0, (40, 40, 42))
            k.deco(32.35, lvl + 0.5, z0, 0.05, 1.0, 6.0, (40, 40, 42))
    for x, z in ((41.9, -30), (41.9, 20)):
        k.poste(x, z, altura=5.0, brazo=1.4, dir_brazo=-PI / 2, luz=False)
        k.luz(x - 1.4, 4.4, z, 13.0, (1.0, 0.72, 0.4))
    m.puerta("Escombros", 750, (Z_VES, Z_DUL), 14.5, -34.0, "z")
    m.puerta("Puerta", 1000, (Z_DUL, Z_SALA), 20.0, -19.5, "x", color=(120, 34, 36))
    m.puerta("Puerta", 1000, (Z_SALA, Z_CAM), -27.0, 30.5, "x")
    m.puerta("Reja", 1250, (Z_CAM, Z_CALL), 30.5, 32.0, "z")
    m.puerta("Escombros", 1250, (Z_DUL, Z_CALL), 30.5, -30.0, "z")
    m.puerta("Reja", 0, (Z_SALA, Z_CAB), -27.0, -19.5, "x", electrica=True, color=(70, 80, 96))
    for (x, z, yaw) in ((35.5, -37.5, 0), (37.5, -20.5, 0), (35.5, -8.5, 0), (37.5, 3.5, 0), (35.5, 16.5, 0),
                        (37.5, 26.5, 0), (36.5, 36.5, 0)):
        m.brote(Z_CALL, x, z)

    rollo1 = (16.6, 1.02, 29.0)
    inicio = [(-3.0, -35.0, 0.0), (3.0, -35.0, 0.0), (-3.0, -38.0, 0.0), (3.0, -38.0, 0.0)]
    mision = dict(tipo="cine", rollos=[rollo1, rollo2, rollo3], proyector=(0.0, PB + 1.2, -21.1),
                  pantalla=dict(x0=-16.0, z0=30.18, x1=16.0, z1=30.18, y0=3.0, y1=11.0), escenario=(0.0, 26.5))
    return Nivel(
        nombre="Cine Esplendor",
        descripcion="Medianoche. Un cine de barrio clausurado desde los setenta; la última función nunca terminó.",
        cajas=k.cajas, limites=(-60.0, 60.0, -50.0, 50.0), terreno=ter, color_terreno=_color_cine,
        militares=inicio, narcos=[],
        cielo=(0.02, 0.022, 0.035), niebla_dens=0.03,
        sol_dir=_norm((0.35, -1.0, 0.3)), sol_color=(0.2, 0.22, 0.32), ambiente=(0.14, 0.125, 0.135),
        suelo_color=(0.2, 0.18, 0.17), noche=True, vista=40.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.0,
        hora=(0, 3, 12), gps="N 19°25'48\"  W 99°08'02\"", sonido="viento",
        centro=(0.0, 6.0), orbita=(15.0, 8.0), grano=0.13, zombies=m.datos(inicio, mision, caja_inicial=1))


# ====================================================================== mapa 2: Ruta de la Niebla
def _bache(x):
    return 14.0 * math.exp(-(x / 80.0) ** 2)


def _ruta_loop(paso=14.0):
    """Circuito cerrado (sentido antihorario visto desde arriba) que empieza en la terminal (0, -55)."""
    d = []
    d += [(float(x), -55.0) for x in np.arange(0, 200, 0.5)]
    d += [(200 + 55 * math.cos(t), 55 * math.sin(t)) for t in np.linspace(-PI / 2, PI / 2, 400, endpoint=False)]
    d += [(float(x), 55.0 + _bache(x)) for x in np.arange(200, -200, -0.5)]
    d += [(-200 + 55 * math.cos(t), 55 * math.sin(t)) for t in np.linspace(PI / 2, 1.5 * PI, 400, endpoint=False)]
    d += [(float(x), -55.0) for x in np.arange(-200, 0, 0.5)]
    P = np.array(d)
    seg = np.hypot(*(np.roll(P, -1, axis=0) - P).T)
    acum = np.concatenate([[0.0], np.cumsum(seg)])
    L = acum[-1]
    n = int(round(L / paso))
    s = np.arange(n) * L / n
    Pc = np.vstack([P, P[:1]])
    xs = np.interp(s, acum, Pc[:, 0])
    zs = np.interp(s, acum, Pc[:, 1])
    return [(round(float(x), 2), round(float(z), 2)) for x, z in zip(xs, zs)]


def mapa_ruta():
    m = _Mapa(202)
    k = m.k
    Z_TER, Z_GAS, Z_RAN, Z_PUE, Z_PLA = (m.zona("Terminal"), m.zona("Gasolinera"), m.zona("Rancho"),
                                         m.zona("Pueblo"), m.zona("Planta eléctrica"))
    Z_TAL, Z_TIE, Z_GRA, Z_CAN, Z_CON, Z_SUB = (m.zona("Taller de autobuses"), m.zona("Tienda de la gasolinera"),
                                                m.zona("Granero"), m.zona("Cantina"), m.zona("Sala de control"),
                                                m.zona("Subestación"))
    XA, XB, ZA, ZB = -300.0, 300.0, -110.0, 110.0
    ruta = _ruta_loop()
    segs = [(ruta[i], ruta[(i + 1) % len(ruta)]) for i in range(len(ruta))]

    # ---------------------------------------------------------------- suelo y carretera
    k.deco(0, -0.32, 0, 760, 0.3, 380, (88, 76, 60), var=0.0)
    for (ax, az), (bx, bz) in segs:
        L = math.hypot(bx - ax, bz - az)
        yaw = math.atan2(bx - ax, bz - az)
        cx, cz = (ax + bx) / 2, (az + bz) / 2
        k.deco(cx, -0.012, cz, 13.0, 0.01, L + 0.4, (112, 98, 78), yaw=yaw, var=0.04)
        k.deco(cx, 0.0, cz, 9.0, 0.01, L + 0.6, (44, 43, 44), yaw=yaw, var=0.05)
        k.deco(cx, 0.012, cz, 0.18, 0.005, L * 0.45, (200, 180, 90), yaw=yaw, var=0.0)
        for s in (-1, 1):
            ox, oz = math.cos(yaw) * 4.1 * s, -math.sin(yaw) * 4.1 * s
            k.deco(cx + ox, 0.012, cz + oz, 0.14, 0.005, L + 0.6, (190, 186, 176), yaw=yaw, var=0.0)
    k.siluetas(XA, XB, ZA, ZB, 30, (52, 50, 58), 22, 60, paso=45, prof=(25, 45))
    k.siluetas(XA, XB, ZA, ZB, 8, (70, 64, 58), 3, 9, paso=20, prof=(6, 12), giro=0.6)

    def autobus(x, z, yaw, color, quemado=False):
        vid = (28, 34, 40)
        if quemado:
            color, vid = (40, 36, 32), (14, 14, 14)
        p = [(0, 0.45, 0, 2.5, 2.6, 11.0, color, "s"),
             (0, 1.75, 0, 2.54, 0.8, 10.0, vid, "d"),
             (0, 1.6, 5.51, 2.3, 1.2, 0.03, vid, "d"),
             (0, 0.9, 0, 2.56, 0.25, 11.0, (200, 190, 160) if not quemado else (30, 28, 26), "d"),
             (0, 3.05, 0, 2.3, 0.1, 10.5, (150, 150, 150) if not quemado else (30, 30, 30), "d")]
        k.grupo(x, 0.0, z, yaw, p + k._ruedas(2.45, 3.8, 1.0, 0.35))

    def poste_rele(x, z, yaw):
        """Poste con caja de relevadores; devuelve el punto de interaccion."""
        fx, fz = math.sin(yaw), math.cos(yaw)
        k.caja(x, 0, z, 0.3, 7.5, 0.3, (96, 74, 52))
        k.deco(x, 7.0, z, 2.2, 0.15, 0.15, (96, 74, 52), yaw=yaw)
        for s in (-1, 1):
            k.deco(x + math.cos(yaw) * s * 0.9, 7.15, z - math.sin(yaw) * s * 0.9, 0.12, 0.2, 0.12, (220, 220, 210), yaw=yaw)
        k.grupo(x + fx * 0.3, 1.0, z + fz * 0.3, yaw, [(0, 0, 0, 0.6, 0.7, 0.3, (110, 116, 110), "d"),
                                                     (0, 0.5, 0.16, 0.12, 0.12, 0.03, (200, 40, 30), "e"),
                                                     (0.18, 0.2, 0.16, 0.06, 0.25, 0.06, (40, 40, 40), "d")])
        return (round(x + fx * 0.6, 2), 1.3, round(z + fz * 0.6, 2))

    def parada(x, z, yaw, nombre):
        """Refugio de parada junto a la carretera (yaw mira hacia la carretera)."""
        c, s = math.cos(yaw), math.sin(yaw)
        for u in (-1.6, 1.6):
            k.caja(x + c * u, 0, z - s * u, 0.12, 2.6, 0.12, (90, 90, 92))
        k.grupo(x, 0, z, yaw, [(0, 2.6, 0, 4.0, 0.1, 1.8, (150, 150, 150), "d"),
                               (0, 0.4, -0.6, 3.0, 0.08, 0.5, (110, 80, 56), "d"),
                               (0, 0.8, -0.85, 3.6, 1.6, 0.05, (150, 160, 170), "d")])
        k.caja(x + c * 2.6, 0, z - s * 2.6, 0.1, 2.4, 0.1, (80, 80, 80))
        k.grupo(x + c * 2.6, 0, z - s * 2.6, yaw, [(0, 2.1, 0, 0.6, 0.6, 0.04, (30, 90, 160), "d"),
                                                 (0, 2.25, 0.03, 0.4, 0.15, 0.02, (230, 230, 230), "d")])

    def edificio(x0, z0, x1, z1, alto, color, techo, piso, **lados):
        k.plano(x0 + 0.15, z0 + 0.15, x1 - 0.15, z1 - 0.15, 0.02, piso)
        m.caja_hab(x0, z0, x1, z1, alto, color, **lados)
        k.losa(x0 - 0.3, z0 - 0.3, x1 + 0.3, z1 + 0.3, alto, 0.25, techo)

    # ---------------------------------------------------------------- terminal (zona 0) y taller (zona 5)
    cal, lam = (196, 186, 160), (120, 118, 112)
    k.plano(-40, -70, 40, -60.5, 0.02, (120, 116, 108))
    edificio(-18.5, -92.5, 6.5, -70.5, 4.2, cal, lam, (130, 124, 112),
             s=dict(ventanas=[(-12, Z_TER, 1), (0, Z_TER, 1)]),
             n=dict(arcos=[(-6, 4.0, 3.0)], ventanas=[(-14, Z_TER, -1)]),
             o=dict(ventanas=[(-86, Z_TER, 1), (-76, Z_TER, 1)]),
             e=dict(puertas=[-80]))
    edificio(6.5, -92.5, 18.5, -70.5, 5.0, (180, 170, 150), lam, (96, 94, 90),
             s=dict(ventanas=[(12, Z_TAL, 1)]), n={}, o=False, e=dict(ventanas=[(-86, Z_TAL, -1), (-78, Z_TAL, -1)]))
    k.deco(12.5, 0, -70.2, 8.0, 4.0, 0.08, (140, 140, 136))             # cortina del taller
    for yy in np.arange(0.3, 4.0, 0.4):
        k.deco(12.5, float(yy), -70.15, 8.0, 0.04, 0.04, (110, 110, 106))
    m.letrero("TERMINAL", -6, 3.35, -70.3, "x", paso=0.11, col=(255, 230, 170), dir_=-1)
    for x in range(-16, 17, 8):
        k.caja(x, 0, -62.0, 0.25, 3.4, 0.25, (90, 90, 92))
    k.deco(0, 3.4, -66.0, 36.0, 0.15, 9.0, (130, 130, 126))
    for x in (-12, 0, 12):
        k.deco(x, 3.2, -66.0, 1.2, 0.08, 0.3, (240, 240, 220), emis=1.0)
        k.luz(x, 3.0, -66.0, 9.0, (1.0, 0.95, 0.8))
    for z in (-83.5, -78.5):
        k.caja(-8.0, 0, z, 9.0, 0.45, 0.6, (110, 80, 56))
        k.deco(-8.0, 0.45, z - 0.25, 9.0, 0.45, 0.08, (110, 80, 56))
    k.caja(3.4, 0, -72.0, 4.8, 1.1, 0.9, (120, 70, 50))
    k.deco(3.4, 1.1, -72.0, 5.0, 0.05, 1.0, (200, 190, 170))
    k.deco(3.4, 1.15, -72.45, 4.6, 1.2, 0.04, (170, 200, 210))
    m.ventaja("segundo_aliento", -17.95, -81.0, PI / 2, Z_TER)
    m.arma("escopeta", 500, -6.0, -92.34, 0.0, Z_TER)
    m.arma("revolver", 600, 6.34, -74.0, -PI / 2, Z_TER)
    k.caja(-17.6, 0, -90.8, 1.0, 1.8, 0.8, (180, 40, 40))                # maquina de refrescos
    k.deco(-17.08, 1.1, -90.8, 0.03, 0.6, 0.6, (240, 240, 240), emis=0.5)
    k.luz(-6, 3.8, -81, 12.0, (0.95, 0.9, 0.75))
    # taller
    k.caja(17.6, 0, -74.0, 1.2, 0.9, 3.0, (90, 80, 70))                  # banco de trabajo
    k.deco(17.6, 0.9, -74.5, 0.3, 0.25, 0.5, (120, 30, 30))
    k.caja(17.7, 0, -90.8, 1.0, 2.0, 2.4, (70, 72, 76))                  # estante
    m.secreto("radio", 17.7, 2.0, -90.4)
    for x, z in ((9.5, -76.0), (9.0, -77.2), (11.0, -84.0)):
        k.caja(x, 0, z, 0.9, 0.35, 0.9, (24, 24, 24))
        k.deco(x, 0.35, z, 0.9, 0.35, 0.9, (24, 24, 24))
    k.caja(13.5, 0, -80.0, 1.6, 1.0, 2.2, (60, 62, 60))                  # motor
    k.deco(13.5, 1.0, -80.0, 1.0, 0.5, 1.4, (80, 70, 60))
    m.lugar_caja(9.0, -91.9, 0.0, Z_TAL)
    k.luz(12.5, 4.4, -81, 10.0, (0.8, 0.85, 1.0))
    # patio de autobuses y antena
    autobus(30.0, -82.0, 0.0, (200, 200, 190), quemado=True)
    autobus(38.0, -84.0, 0.15, (40, 110, 160))
    autobus(-48.0, -86.0, 1.4, (190, 150, 50), quemado=True)
    k.plano(-36, -86, -24, -74, 0.02, (100, 96, 90))
    for x, z in ((-35.5, -85.5), (-24.5, -85.5), (-35.5, -74.5), (-24.5, -74.5)):
        k.caja(x, 0, z, 0.35, 0.8, 0.35, (150, 150, 150))
    rele_t = poste_rele(-22.0, -67.5, -PI / 2)
    parada(-24.0, -64.5, 0.0, "Terminal")
    k.poste(26, -63.5, altura=7, brazo=1.5, dir_brazo=PI, luz=True)
    k.poste(-30, -63.5, altura=7, brazo=1.5, dir_brazo=PI, luz=True)
    for x, z in ((-28, -96), (-12, -100), (24, -98), (44, -66), (-44, -70), (6, -104)):
        m.brote(Z_TER, x, z)

    # ---------------------------------------------------------------- gasolinera (zona 1) y tienda (zona 6)
    k.plano(100, -50, 140, -12, 0.02, (110, 108, 102))
    for x in (106, 118, 130):
        for z in (-48.0, -36.0):
            k.caja(x, 0, z, 0.4, 4.6, 0.4, (220, 220, 215))
    k.deco(118, 4.6, -42, 28.0, 0.7, 14.0, (230, 230, 225))
    k.deco(118, 4.62, -49.05, 28.2, 0.5, 0.1, (40, 120, 60), emis=0.3)
    for x in (112.0, 124.0):
        k.caja(x, 0, -42, 1.2, 0.25, 4.0, (160, 160, 156))
        for dz in (-1.0, 1.0):
            k.caja(x, 0.25, -42 + dz, 0.7, 1.6, 0.5, (40, 130, 70))
            k.deco(x, 1.2, -42 + dz, 0.72, 0.3, 0.3, (240, 240, 230), emis=0.4)
    k.luz(118, 4.3, -42, 16.0, (1.1, 1.15, 1.2))
    edificio(106.5, -30.5, 124.5, -18.5, 3.8, (230, 226, 214), (60, 120, 70), (160, 156, 148),
             s=dict(puertas=[115], ventanas=[(110, Z_TIE, 1), (120, Z_TIE, 1)]),
             n=dict(ventanas=[(110, Z_TIE, -1), (120, Z_TIE, -1)]),
             e=dict(ventanas=[(-24.5, Z_TIE, -1)]), o={})
    k.deco(115.5, 3.0, -30.7, 17.0, 0.7, 0.08, (40, 120, 60))
    m.letrero("GASOLINA", 115.5, 2.95, -30.78, "x", paso=0.1, col=(255, 255, 255), dir_=-1)
    for x0, x1 in ((110.0, 113.0), (116.0, 121.0)):
        k.caja((x0 + x1) / 2, 0, -24.5, x1 - x0, 1.6, 0.7, (150, 150, 150))
        for i in range(int((x1 - x0) * 3)):
            k.deco(x0 + 0.15 + i / 3, 0.5 + (i % 3) * 0.45, -24.5, 0.25, 0.3, 0.75,
                   k.rng.choice([(200, 50, 50), (240, 200, 60), (60, 120, 200), (240, 240, 240)]))
    k.caja(123.4, 0, -20.4, 1.6, 1.0, 0.8, (120, 110, 100))               # mostrador
    m.ventaja("relampago", 107.05, -26.0, PI / 2, Z_TIE)
    m.arma("subfusil", 1000, 106.66, -21.5, PI / 2, Z_TIE)
    k.luz(115.5, 3.4, -24.5, 9.0, (0.85, 1.0, 0.9))
    # vulcanizadora y anuncio
    for x, z in ((131.0, -27.0), (137.0, -27.0), (131.0, -33.0), (137.0, -33.0)):
        k.caja(x, 0, z, 0.2, 3.2, 0.2, (90, 70, 50))
    k.deco(134, 3.2, -30, 7.2, 0.1, 7.2, (150, 150, 146))
    k.caja(134.0, 0, -30.0, 1.0, 0.9, 1.0, (24, 24, 24))
    k.deco(135.3, 0, -31.0, 0.9, 0.6, 0.9, (24, 24, 24))
    pieza_gas = (134.0, 0.9, -30.0)
    for x in (88.0, 96.0):
        k.caja(x, 0, -18.0, 0.4, 7.0, 0.4, (110, 110, 110))
    k.deco(92.0, 7.0, -18.0, 12.0, 4.0, 0.3, (220, 200, 150))
    k.deco(92.0, 7.4, -18.2, 10.6, 3.2, 0.05, (190, 50, 40))
    rele_g = poste_rele(100.0, -36.0, PI / 2)
    parada(106.0, -46.0, PI, "Gasolinera")
    k.sedan(102.0, -26.0, 0.4, (180, 170, 150), quemado=True)
    for x, z in ((98, -28), (100, -14), (128, -14), (140, -44), (112, -8), (142, -22)):
        m.brote(Z_GAS, x, z)

    # ---------------------------------------------------------------- rancho (zona 2) y granero (zona 7)
    madera, adobe = (120, 70, 46), (180, 140, 100)
    edificio(186.5, -12.5, 204.5, 5.5, 5.5, madera, (100, 60, 40), (110, 92, 70),
             o=dict(puertas=[-4]), n=dict(ventanas=[(192, Z_GRA, -1), (200, Z_GRA, -1)]),
             e=dict(ventanas=[(-6, Z_GRA, -1)]), s=dict(ventanas=[(196, Z_GRA, 1)]))
    for i in range(6):                         # dos aguas del granero
        w = 18.6 - i * 3.0
        k.deco(195.5, 5.75 + i * 0.5, -3.5, 19.0, 0.5, w, (130, 50, 40))
    for x, z, n in ((189.0, -11.4, 3), (190.3, -11.4, 2), (202.8, 3.6, 3), (202.8, 2.3, 2)):
        for i in range(n):
            k.caja(x, i * 0.75, z, 1.2, 0.75, 0.9, (200, 170, 90))
    for x in (190.0, 193.0):                   # caballerizas
        k.caja(x, 0, -9.2, 0.12, 1.4, 3.0, madera)
    m.ventaja("coloso", 196.0, 4.95, PI, Z_GRA)
    m.arma("rifle", 1200, 191.0, -12.34, 0.0, Z_GRA)
    k.caja(203.6, 0, -10.8, 1.2, 1.2, 1.2, (110, 80, 50))
    m.secreto("radio", 203.6, 1.2, -10.8)
    k.luz(195.5, 4.6, -3.5, 11.0, (1.0, 0.75, 0.45))
    m.lugar_caja(205.1, 1.0, PI / 2, Z_RAN)
    k.casa(160, 8, 174, 18, 3.2, adobe, "s", entrable=False, techo=(150, 70, 50), noche=True)
    k.deco(167, 0, 7.2, 14.0, 0.2, 1.6, (120, 100, 80))
    for x in (161, 167, 173):
        k.caja(x, 0, 6.6, 0.2, 2.8, 0.2, (100, 74, 50))
    k.deco(167, 2.8, 7.0, 14.4, 0.12, 2.4, (150, 70, 50))
    k.luz(167, 2.5, 6.5, 8.0, (1.2, 0.8, 0.45))
    # corral (abierto al poniente)
    m.pared(210.5, -30.5, 232.5, -30.5, 1.3, madera, grosor=0.15)
    m.pared(210.5, -14.5, 232.5, -14.5, 1.3, madera, grosor=0.15)
    m.pared(232.5, -30.5, 232.5, -14.5, 1.3, madera, grosor=0.15)
    m.pared(210.5, -30.5, 210.5, -14.5, 1.3, madera, grosor=0.15, arcos=[(-22.5, 5.0, 1.3)])
    k.caja(222, 0, -22, 3.0, 0.7, 1.0, (120, 120, 124))                   # bebedero
    # papalote y tanque
    for dx in (-1.2, 1.2):
        for dz in (-1.2, 1.2):
            k.caja(222 + dx, 0, 22 + dz, 0.15, 9.0, 0.15, (110, 110, 112))
    k.deco(222, 9.0, 22, 0.5, 0.5, 0.5, (90, 90, 90))
    for a in range(6):
        k.deco(222, 9.2, 21.6, 0.08, 2.6, 0.4, (150, 150, 150), yaw=0.0)
        k.deco(222 + math.sin(a * PI / 3) * 1.2, 9.2 + math.cos(a * PI / 3) * 1.2, 21.6, 0.2, 2.4, 0.04,
               (150, 150, 150))
    k.caja(229, 0, 25, 3.0, 2.6, 3.0, (110, 110, 104))
    k.caja(226.0, 0, 19.5, 0.8, 0.8, 0.8, (110, 80, 50))
    pieza_ran = (226.0, 0.8, 19.5)
    for i in range(18):                        # milpa
        for j in range(10):
            x, z = 158 + i * 1.4, 22 + j * 1.8
            k.deco(x + k.rng.uniform(-0.2, 0.2), 0, z, 0.3, k.rng.uniform(1.4, 2.2), 0.3, (110, 120, 60), var=0.15)
    rele_r = poste_rele(178.0, -20.0, 0.0)
    parada(246.0, 8.0, -PI / 2, "Rancho")
    k.poste(208, -4, altura=6, brazo=1.2, dir_brazo=PI / 2, luz=True)
    k.pickup(176, -6, 0.3, (120, 40, 30))
    for x, z in ((178, -32), (176, 30), (196, 24), (214, -6), (236, 4), (212, 34)):
        m.brote(Z_RAN, x, z)

    # ---------------------------------------------------------------- pueblo (zona 3) y cantina (zona 8)
    k.plano(-24, 18, 40, 58, 0.02, (150, 140, 124))
    k.plano(-10, 30, 10, 50, 0.03, (170, 160, 140))
    for i in range(8):                         # kiosco
        a = i * PI / 4 + PI / 8
        k.caja(4.0 * math.sin(a), 0, 40 + 4.0 * math.cos(a), 0.25, 3.4, 0.25, (220, 220, 210))
    k.deco(0, 0, 40, 8.6, 0.12, 8.6, (200, 196, 186), yaw=PI / 8)
    k.deco(0, 3.4, 40, 9.2, 0.25, 9.2, (60, 110, 80), yaw=PI / 8)
    k.deco(0, 3.65, 40, 6.0, 0.6, 6.0, (60, 110, 80), yaw=0.0)
    k.deco(0, 4.25, 40, 2.0, 0.8, 2.0, (200, 170, 60))
    k.deco(0, 0, 40, 0.8, 0.9, 0.8, (110, 80, 50))
    pieza_pue = (0.0, 0.9, 40.0)
    k.luz(0, 3.0, 40, 10.0, (1.2, 0.9, 0.5))
    for i in range(12):
        a = i * PI / 6
        k.deco(4.3 * math.sin(a), 3.0, 40 + 4.3 * math.cos(a), 0.15, 0.15, 0.15, (255, 220, 150), emis=1.0)
    for x, z in ((-12, 24), (12, 24), (-12, 56), (12, 56), (20, 24), (-20, 56)):
        k.arbol(x, z, 0, k.rng.uniform(5.0, 7.0))
    for x, z, yaw in ((-6, 30.5, 0), (6, 30.5, 0), (-6, 49.5, PI), (6, 49.5, PI)):
        k.caja(x, 0, z, 2.0, 0.45, 0.5, (90, 110, 80), yaw=yaw)
    # iglesia (fachada al oriente, hacia la plaza)
    k.caja(-25, 0, 40, 18.0, 9.0, 24.0, (214, 196, 168))
    k.deco(-25, 9.0, 40, 18.6, 0.4, 24.6, (190, 170, 140))
    for z in (30.0, 50.0):
        k.caja(-17.5, 0, z, 5.0, 14.0, 4.0, (214, 196, 168))
        k.deco(-17.5, 14.0, z, 3.0, 3.0, 2.4, (200, 180, 150))
        k.deco(-14.96, 10.5, z, 0.05, 1.6, 1.0, (30, 26, 24))
        k.deco(-17.5, 17.0, z, 0.15, 1.6, 0.15, (60, 60, 60))
        k.deco(-17.5, 18.0, z, 0.15, 0.15, 0.9, (60, 60, 60))
    k.deco(-15.97, 0, 40, 0.06, 4.2, 3.2, (90, 60, 40))
    k.deco(-15.96, 4.3, 40, 0.06, 1.6, 1.6, (120, 160, 200), emis=0.3)
    m.letrero("TEMPLO", -15.92, 6.2, 40, "z", paso=0.14, col=(230, 220, 190), dir_=-1)
    m.arma("tirador", 1500, -15.98, 44.5, PI / 2, Z_PUE)
    m.lugar_caja(-15.4, 35.5, PI / 2, Z_PUE)
    k.luz(-13, 5.0, 40, 10.0, (1.0, 0.8, 0.55))
    # cantina
    edificio(14.5, 30.5, 30.5, 46.5, 3.6, (90, 140, 150), (100, 90, 80), (120, 100, 80),
             o=dict(puertas=[38]), n=dict(ventanas=[(19, Z_CAN, -1), (26, Z_CAN, -1)]),
             e=dict(ventanas=[(35, Z_CAN, -1), (42, Z_CAN, -1)]), s=dict(ventanas=[(22, Z_CAN, 1)]))
    m.letrero("CANTINA", 14.32, 2.75, 38, "z", paso=0.1, col=(255, 120, 80), dir_=-1)
    k.caja(20.5, 0, 43.5, 7.0, 1.1, 0.8, (100, 62, 40))
    k.deco(20.5, 1.1, 43.5, 7.2, 0.06, 0.9, (140, 96, 60))
    m.secreto("radio", 18.0, 1.16, 43.5)
    for x, z in ((19.0, 35.5), (25.0, 38.0), (21.0, 39.5)):
        k.caja(x, 0, z, 1.0, 0.75, 1.0, (110, 76, 48))
    k.caja(17.0, 0, 31.1, 1.0, 1.5, 0.6, (120, 40, 60))                  # rockola
    k.deco(17.0, 0.8, 31.42, 0.7, 0.5, 0.03, (255, 160, 60), emis=1.0)
    m.ventaja("doble_tiro", 27.0, 31.05, 0.0, Z_CAN)
    m.arma("cuerno", 1200, 14.66, 43.0, PI / 2, Z_CAN)
    k.luz(22.5, 3.2, 38.5, 9.0, (1.2, 0.6, 0.4))
    # casas del pueblo
    for x0 in range(-70, 71, 16):
        if abs(x0) < 4:
            continue
        k.casa(x0, 80, x0 + 12, 92, k.rng.uniform(3.0, 4.0), k.rng.choice([(210, 140, 160), (230, 200, 110),
                                                                           (110, 190, 180), (190, 120, 80)]),
               "s", entrable=False, techo=(100, 95, 90), noche=True)
    for z0 in (-2.0, 12.0):
        k.casa(36, z0, 48, z0 + 10, 3.2, (200, 180, 140), "o", entrable=False, noche=True)
    rele_p = poste_rele(8.0, 26.0, 0.0)
    parada(10.0, 59.0, 0.0, "Pueblo")
    k.poste(30, 58, altura=6, brazo=1.2, dir_brazo=0.0, luz=True)
    k.poste(-30, 58, altura=6, brazo=1.2, dir_brazo=0.0, luz=True)
    for x, z in ((-8, 22), (32, 52), (-30, 14), (40, 26), (-4, 58), (24, 12)):
        m.brote(Z_PUE, x, z)

    # ---------------------------------------------------------------- planta (zona 4), control (9), subestacion (10)
    gris = (150, 150, 146)
    edificio(-214.5, -8.5, -196.5, 7.5, 4.0, gris, (90, 90, 90), (110, 110, 108),
             e=dict(puertas=[0]), n=dict(ventanas=[(-210, Z_CON, -1), (-202, Z_CON, -1)]),
             o=dict(ventanas=[(-5, Z_CON, 1)]), s=dict(puertas=[-200]))
    edificio(-214.5, -20.5, -196.5, -8.5, 4.0, gris, (90, 90, 90), (96, 96, 94),
             s=dict(ventanas=[(-210, Z_SUB, 1), (-203, Z_SUB, 1)]), e=dict(ventanas=[(-15, Z_SUB, -1)]),
             n=False, o={})
    m.interruptor(-214.34, 2.0, PI / 2, Z_CON)
    for x in (-209.0, -206.0):
        k.caja(x, 0, 3.0, 2.6, 1.5, 0.6, (70, 90, 90))
        for i in range(5):
            k.deco(x - 1.0 + i * 0.5, 1.2, 2.68, 0.12, 0.12, 0.03, k.rng.choice([(255, 60, 40), (60, 255, 80),
                                                                                  (255, 200, 40)]), emis=1.0)
    k.caja(-203.0, 0, -2.0, 2.0, 0.78, 1.0, (100, 100, 96))
    m.arma("carabina", 1400, -206.0, 7.34, PI, Z_CON)
    for z in (-19.6, -18.2):
        k.caja(-213.6, 0, z, 1.2, 2.2, 1.0, (60, 70, 76))
    m.poner_mejora(-206.0, -14.5, 0.0, Z_SUB)
    k.luz(-205.5, 3.6, 0, 9.0, (0.7, 0.9, 1.0))
    k.luz(-205.5, 3.6, -14.5, 8.0, (0.6, 0.7, 1.2))
    m.ventaja("pies_ligeros", -195.95, 5.0, PI / 2, Z_PLA)
    m.lugar_caja(-199.0, 8.1, 0.0, Z_PLA)
    # patio de transformadores (malla con entrada al oriente)
    for (a, b, c, d) in ((-244.5, -24.5, -222.5, -24.5), (-244.5, 24.5, -222.5, 24.5), (-244.5, -24.5, -244.5, 24.5)):
        m.pared(a, b, c, d, 3.0, (110, 112, 116), grosor=0.1)
    m.pared(-222.5, -24.5, -222.5, 24.5, 3.0, (110, 112, 116), grosor=0.1, arcos=[(0, 6.0, 3.0)])
    for x, z in ((-239, -16), (-231, -16), (-239, 16), (-231, 16), (-235, 0)):
        k.caja(x, 0, z, 3.0, 3.2, 3.0, (96, 104, 96))
        k.deco(x, 3.2, z, 0.4, 1.2, 0.4, (200, 190, 170))
        k.deco(x + 1.0, 3.2, z, 0.4, 1.2, 0.4, (200, 190, 170))
    for z in (-60, -20, 20, 60):               # torres de alta tension
        tx = -270.0
        for dx in (-1.5, 1.5):
            for dz in (-1.5, 1.5):
                k.caja(tx + dx, 0, z + dz, 0.2, 18.0, 0.2, (120, 122, 126))
        k.deco(tx, 15.0, z, 9.0, 0.3, 0.4, (120, 122, 126))
        k.deco(tx, 18.0, z, 4.0, 0.3, 0.4, (120, 122, 126))
    k.deco(-270, 14.7, 0, 0.06, 0.06, 120.0, (40, 40, 40))
    k.caja(-186, 0, -36, 10.0, 6.0, 8.0, (130, 128, 120))                 # casa de maquinas (cerrada)
    k.deco(-186, 6.0, -36, 1.2, 6.0, 1.2, (100, 96, 90))
    parada(-246.0, -8.0, PI / 2, "Planta")
    k.poste(-192, 14, altura=7, brazo=1.4, dir_brazo=PI / 2, luz=True)
    k.poste(-220, -30, altura=7, brazo=1.4, dir_brazo=0.0, luz=True)
    for x, z in ((-232, -36), (-184, -20), (-186, 22), (-222, 32), (-210, 34), (-176, 4)):
        m.brote(Z_PLA, x, z)

    m.puerta("Puerta", 750, (Z_TER, Z_TAL), 6.5, -80.0, "z")
    m.puerta("Escombros", 750, (Z_GAS, Z_TIE), 115.0, -30.5, "x")
    m.puerta("Puerta", 1000, (Z_RAN, Z_GRA), 186.5, -4.0, "z", color=(130, 60, 44))
    m.puerta("Puerta", 1000, (Z_PUE, Z_CAN), 14.5, 38.0, "z", color=(90, 60, 40))
    m.puerta("Reja", 1250, (Z_PLA, Z_CON), -196.5, 0.0, "z")
    m.puerta("Reja", 0, (Z_CON, Z_SUB), -200.0, -8.5, "x", electrica=True, color=(70, 80, 96))

    # ---------------------------------------------------------------- campo abierto
    reservas = [(-60, 60, -110, -58), (90, 146, -52, -6), (150, 250, -40, 40), (-40, 54, 10, 62), (-80, 80, 76, 96),
                (-250, -170, -45, 40)]

    rng = np.random.default_rng(57)
    pts = rng.uniform((XA + 4, ZA + 4), (XB - 4, ZB - 4), (4200, 2))
    dr = _dist_segs(pts[:, 0], pts[:, 1], segs)[0]
    pts = pts[dr > 10.0]
    puestos = 0
    for x, z in pts:
        x, z = float(x), float(z)
        if any(x0 - 3 < x < x1 + 3 and z0 - 3 < z < z1 + 3 for x0, x1, z0, z1 in reservas):
            continue
        r = k.rng.random()
        if r < 0.45:
            k.cactus(x, z, 0, k.rng.uniform(1.6, 3.6))
        elif r < 0.62:
            k.nopal(x, z, 0)
        elif r < 0.78:
            k.roca(x, z, 0, k.rng.uniform(0.5, 1.6))
        elif r < 0.9:
            k.arbol(x, z, 0, k.rng.uniform(3.5, 5.5), verdes=((84, 96, 52), (96, 104, 60), (74, 86, 48)))
        else:
            k.deco(x, 0, z, 0.9, 0.5, 0.9, (120, 116, 70), yaw=k.rng.uniform(0, 3))
        puestos += 1
        if puestos > 1500:
            break
    # postes de telefono a lo largo de las rectas
    for x in range(-190, 191, 38):
        for z, sgn in ((-55.0 - 8.5, -1), (55.0 + _bache(x) + 8.5, 1)):
            if any(x0 - 2 < x < x1 + 2 and z0 - 2 < z < z1 + 2 for x0, x1, z0, z1 in reservas):
                continue
            k.caja(x, 0, z, 0.25, 8.0, 0.25, (90, 70, 50))
            k.deco(x, 7.6, z, 0.15, 0.15, 1.8, (90, 70, 50))
    for x0 in range(-190, 191, 38):
        k.deco(x0 + 19, 7.4, -63.5, 38.0, 0.04, 0.04, (30, 30, 30))
    # autos abandonados a la orilla
    for x, z, yaw in ((-120, -64.5, 1.4), (60, 74, -1.7), (-150, 66, 1.5), (160, -64, 1.6)):
        k.sedan(x, z, yaw, (120, 100, 80), quemado=True)
    k.fuegos.append(((60.0, 0.8, 74.0), 0.7))
    k.luz(60, 1.5, 74, 8.0, (1.4, 0.7, 0.3))

    def wp_cercano(x, z):
        return int(min(range(len(ruta)), key=lambda i: math.hypot(ruta[i][0] - x, ruta[i][1] - z)))

    paradas = [dict(nombre="Terminal", x=-24.0, z=-64.5, zona=Z_TER),
               dict(nombre="Gasolinera", x=106.0, z=-46.0, zona=Z_GAS),
               dict(nombre="Rancho", x=246.0, z=8.0, zona=Z_RAN),
               dict(nombre="Pueblo", x=10.0, z=59.0, zona=Z_PUE),
               dict(nombre="Planta eléctrica", x=-246.0, z=-8.0, zona=Z_PLA)]
    for p in paradas:
        p["waypoint"] = wp_cercano(p["x"], p["z"])
    inicio = [(-14.0, -81.0, 0.0), (-10.0, -81.0, 0.0), (-6.0, -81.0, 0.0), (-2.0, -81.0, 0.0)]
    mision = dict(tipo="ruta", ruta=ruta, paradas=paradas, piezas=[pieza_gas, pieza_ran, pieza_pue],
                  antena=(-30.0, -80.0), reles=[rele_t, rele_g, rele_r, rele_p])
    return Nivel(
        nombre="Ruta de la Niebla",
        descripcion="Madrugada. Un viejo autobús foráneo y una carretera perdida en la niebla: cinco paradas, ningún pasajero vivo.",
        cajas=k.cajas, limites=(XA, XB, ZA, ZB), militares=inicio, narcos=[],
        cielo=(0.05, 0.055, 0.065), niebla_dens=0.025,
        sol_dir=_norm((-0.4, -0.9, 0.3)), sol_color=(0.24, 0.27, 0.36), ambiente=(0.15, 0.15, 0.18),
        suelo_color=(0.33, 0.29, 0.23), noche=True, vista=40.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.0,
        hora=(3, 52, 40), gps="N 22°09'21\"  W 100°58'44\"", sonido="viento",
        centro=(0.0, -70.0), orbita=(45.0, 22.0), grano=0.12,
        zombies=m.datos(inicio, mision, caja_inicial=0, abiertas=(Z_TER, Z_GAS, Z_RAN, Z_PUE, Z_PLA)))



# ====================================================================== mapa 3: Hacienda de las Animas
def _roca_anillo(k, mascara, x0, z0, alto, zmin, color):
    """Paredes de roca (cajas de 1 m) en las celdas vecinas a la mascara de tuneles (celdas de 1 m,
    mascara[j, i] -> centro (x0 + i + 0.5, z0 + j + 0.5)). Las corridas horizontales se funden."""
    ext = np.zeros((mascara.shape[0] + 2, mascara.shape[1] + 2), bool)
    ext[1:-1, 1:-1] = mascara
    dil = np.zeros_like(mascara)
    for dj in range(3):
        for di in range(3):
            dil |= ext[dj:dj + mascara.shape[0], di:di + mascara.shape[1]]
    anillo = dil & ~mascara
    nz, nx = anillo.shape
    for j in range(nz):
        zc = z0 + j + 0.5
        if zc < zmin:
            continue
        i = 0
        while i < nx:
            if not anillo[j, i]:
                i += 1
                continue
            i1 = i
            while i1 + 1 < nx and anillo[j, i1 + 1] and i1 + 1 - i < 8:
                i1 += 1
            xa, xb = x0 + i, x0 + i1 + 1
            g = k.rng.randint(78, 98)
            k.caja((xa + xb) / 2, 0, zc, xb - xa, alto, 1.0, (g + color[0], g + color[1], g + color[2]), var=0.08)
            i = i1 + 1


def mapa_hacienda():
    m = _Mapa(303)
    k = m.k
    Z_PAT, Z_CASA, Z_CAP, Z_PAN, Z_CAB, Z_CAM, Z_MIN, Z_GAL = (
        m.zona("Patio de la hacienda"), m.zona("Casa grande"), m.zona("Capilla"), m.zona("Panteón"),
        m.zona("Caballerizas"), m.zona("Camino de la mina"), m.zona("Mina"), m.zona("Galería profunda"))
    XA, XB, ZA, ZB = -100.0, 100.0, -100.0, 100.0
    cal, cal_i, piedra, teja = (214, 200, 176), (226, 214, 192), (128, 120, 108), (150, 66, 46)
    madera, adobe = (100, 68, 44), (176, 136, 100)
    cempa = (240, 140, 30)

    # ---------------------------------------------------------------- suelo y alrededores
    k.deco(0, -0.32, 0, 320, 0.3, 320, (84, 76, 58), var=0.0)
    k.siluetas(XA, XB, ZA, ZB, 25, (44, 46, 56), 18, 45, paso=35, prof=(20, 35))
    rng = np.random.default_rng(31)
    for x, z in rng.uniform((XA + 3, ZA + 3), (XB - 3, ZB - 3), (900, 2)):
        x, z = float(x), float(z)
        if -50 < x < 100 and -54 < z < 54:
            continue
        if -84 < x < -26 and 14 < z < 100:
            continue
        r = k.rng.random()
        if r < 0.35:
            for a in range(5):                 # maguey
                k.deco(x, 0, z, 0.25, 1.1, 1.6, (90, 120, 100), yaw=a * PI / 5 + k.rng.uniform(0, 0.3))
        elif r < 0.6:
            k.arbol(x, z, 0, k.rng.uniform(5, 8), verdes=((70, 84, 52), (60, 76, 48), (84, 92, 58)))
        elif r < 0.75:
            k.roca(x, z, 0, k.rng.uniform(0.6, 1.8))
        else:
            k.nopal(x, z, 0)
    # camino de entrada al portón
    k.plano(-4, -100, 4, -19, 0.01, (110, 96, 76))
    for z in range(-90, -24, 12):
        for x in (-6.5, 6.5):
            k.caja(x, 0, z, 0.4, 2.6, 0.4, (90, 70, 50))
            k.deco(x, 2.6, z, 0.6, 0.3, 0.6, (255, 200, 120), emis=1.0)
    k.luz(0, 2.5, -30, 10.0, (1.2, 0.7, 0.35))
    k.fuegos.append(((-8.0, 0.3, -24.0), 0.9))
    k.fuegos.append(((8.0, 0.3, -24.0), 0.9))
    for x in (-8.0, 8.0):
        k.caja(x, 0, -24.0, 0.9, 0.6, 0.9, piedra)

    # ---------------------------------------------------------------- muros principales
    m.pared(-46.5, -18.5, 36.5, -18.5, 6.0, cal, grosor=0.5,
            ventanas=[(-32, Z_CAB, 1), (-12, Z_PAT, 1), (-4, Z_PAT, 1), (4, Z_PAT, 1), (12, Z_PAT, 1), (27, Z_CAP, 1)])
    m.pared(-46.5, -18.5, -46.5, 18.5, 5.0, cal, grosor=0.5,
            ventanas=[(-10, Z_CAB, 1), (-2, Z_CAB, 1), (6, Z_CAB, 1), (14, Z_CAB, 1)])
    m.pared(-18.5, -18.5, -18.5, 18.5, 6.0, cal_i, grosor=0.4, puertas=[6], marco=madera)
    m.pared(18.5, -18.5, 18.5, 18.5, 6.0, cal_i, grosor=0.4, puertas=[6], marco=madera)
    m.pared(36.5, -18.5, 36.5, 18.5, 7.0, cal, grosor=0.5, puertas=[-12],
            ventanas=[(0, Z_CAP, -1), (10, Z_CAP, -1)])
    m.pared(-46.5, 18.5, 36.5, 18.5, 5.5, cal_i, grosor=0.4, puertas=[-40, 0], ventanas=[(33, Z_CAP, -1)],
            marco=madera)
    m.pared(-30.5, 18.5, -30.5, 36.5, 5.0, cal, grosor=0.5, puertas=[27], marco=madera)
    m.pared(30.5, 18.5, 30.5, 36.5, 5.0, cal, grosor=0.5, ventanas=[(31, Z_CASA, -1)])
    m.pared(-30.5, 36.5, 30.5, 36.5, 5.0, cal, grosor=0.5,
            ventanas=[(-24, Z_CASA, -1), (-4, Z_CASA, -1), (4, Z_CASA, -1), (24, Z_CASA, -1)])
    # tejados
    k.losa(-46.8, -18.8, -18.2, 18.8, 5.0, 0.3, teja)
    k.losa(18.2, -18.8, 36.8, 18.8, 7.0, 0.3, teja)
    k.losa(-30.8, 18.2, 30.8, 36.8, 5.0, 0.3, teja)
    for x0, x1, z0, z1, y in ((-47.2, -17.8, -19.2, 19.2, 5.3), (17.8, 37.2, -19.2, 19.2, 7.3), (-31.2, 31.2, 17.8, 37.2, 5.3)):
        k.deco((x0 + x1) / 2, y, (z0 + z1) / 2, x1 - x0, 0.2, z1 - z0, (130, 56, 40))
    # campanario de la capilla
    k.caja(34.5, 7.0, -16.5, 3.0, 6.0, 3.0, cal)
    k.deco(34.5, 13.0, -16.5, 2.2, 2.0, 2.2, cal_i)
    k.deco(34.5, 13.4, -16.5, 0.8, 1.0, 0.8, (120, 100, 50))
    k.deco(34.5, 15.0, -16.5, 0.15, 1.6, 0.15, (60, 60, 60))
    k.deco(34.5, 16.0, -16.5, 0.9, 0.15, 0.15, (60, 60, 60))
    # porton (decorativo, el paso real son las ventanas)
    k.deco(0, 0, -18.82, 6.0, 4.4, 0.12, (90, 60, 38))
    for x in np.arange(-2.6, 2.7, 0.65):
        k.deco(float(x), 0.2, -18.9, 0.08, 4.0, 0.06, (60, 42, 28))
    k.deco(0, 4.6, -18.85, 7.0, 0.6, 0.2, piedra)
    m.letrero("LAS ANIMAS", 0, 5.2, -18.92, "x", paso=0.09, col=(255, 210, 140), dir_=-1)

    # ---------------------------------------------------------------- patio (zona 0)
    k.plano(-18.25, -18.25, 18.25, 18.25, 0.02, (150, 136, 116))
    k.plano(-14.5, -14.5, 14.5, 14.5, 0.03, (124, 112, 96))
    for c in (-15.5, 15.5):
        for t in (-15.5, -14.5, -9.5, -4.5, 4.5, 9.5, 14.5):
            if abs(t) == 15.5 and c > 0:
                continue
            for x, z in ((c, t), (t, c)):
                if abs(x) == 15.5 and abs(z) == 15.5 and (x, z) != (c, t):
                    continue
                k.caja(x, 0, z, 0.5, 4.0, 0.5, cal_i)
                k.deco(x, 3.7, z, 0.7, 0.3, 0.7, piedra)
    for c in (-17.0, 17.0):
        k.deco(c, 4.0, 0, 3.4, 0.25, 37.0, teja)
        k.deco(0, 4.0, c, 30.0, 0.25, 3.4, teja)
    k.caja(0, 0, 0, 4.0, 0.6, 4.0, piedra)                          # fuente
    k.deco(0, 0.6, 0, 3.4, 0.04, 3.4, (40, 60, 80), emis=0.15)
    k.caja(0, 0, 0, 0.7, 1.8, 0.7, piedra)
    k.deco(0, 1.8, 0, 1.4, 0.2, 1.4, piedra)
    for x, z in ((-10, -10), (10, -10), (-10, 10), (10, 10)):
        k.deco(x, 0.03, z, 5.0, 0.05, 5.0, (70, 56, 40))
        for i in range(6):
            k.deco(x + k.rng.uniform(-2, 2), 0.05, z + k.rng.uniform(-2, 2), 0.35, 0.35, 0.35, cempa, var=0.15)
        m.brote(Z_PAT, x + 1.0, z - 1.0)
    for x, z in ((-15.5, -9.5), (15.5, 9.5), (-9.5, 15.5), (9.5, -15.5)):
        k.deco(x, 3.0, z, 0.3, 0.4, 0.3, (255, 200, 120), emis=1.0)
        k.luz(x, 2.8, z, 9.0, (1.2, 0.75, 0.4))
    for i in range(10):                        # papel picado
        x = -15 + i * 3.3
        k.deco(x, 4.6, -6, 3.0, 0.35, 0.02, k.rng.choice([(220, 60, 120), (240, 160, 40), (90, 60, 200), (60, 180, 120)]))
        k.deco(x, 4.6, 6, 3.0, 0.35, 0.02, k.rng.choice([(220, 60, 120), (240, 160, 40), (90, 60, 200), (60, 180, 120)]))
    m.ventaja("segundo_aliento", -7.0, -17.85, 0.0, Z_PAT)
    m.arma("escopeta", 500, -18.19, -6.0, PI / 2, Z_PAT)
    m.arma("revolver", 600, 18.19, -6.0, -PI / 2, Z_PAT)

    # ---------------------------------------------------------------- casa grande (zona 1)
    k.plano(-30.25, 18.7, 30.25, 36.25, 0.02, (130, 84, 60))
    for x in (-10.5, 10.5):
        m.pared(x, 18.5, x, 36.5, 5.0, cal_i, arcos=[(27, 2.0, 2.8)])
    # sala
    k.caja(0, 0, 35.75, 2.4, 1.6, 0.6, piedra)                       # chimenea
    k.deco(0, 0.1, 35.44, 1.2, 0.8, 0.04, (30, 20, 16))
    k.fuegos.append(((0.0, 0.1, 35.3), 0.45))
    for x in (-5.0, 5.0):
        k.caja(x, 0, 30.0, 1.0, 0.8, 2.6, (110, 40, 40))
    k.caja(0, 0, 27.0, 2.0, 0.45, 1.0, madera)
    m.ventaja("relampago", -8.0, 35.85, PI, Z_CASA)
    k.deco(0, 2.3, 36.2, 1.6, 1.2, 0.05, (60, 40, 30))                 # retrato
    k.deco(0, 2.4, 36.16, 1.2, 0.9, 0.03, (110, 90, 70))
    # estudio con ofrenda
    k.caja(-20.0, 0, 35.75, 3.0, 0.9, 0.8, madera)
    for i in range(3):
        k.deco(-20.0, 0.9 + i * 0.35, 35.95 + i * 0.0, 2.6 - i * 0.6, 0.35, 0.4, (200, 190, 170))
    for i in range(9):
        k.deco(-21.3 + i * 0.32, 0.9, 35.5, 0.12, 0.15, 0.12, cempa)
    for i in range(3):
        k.deco(-20.6 + i * 0.6, 1.25, 35.6, 0.18, 0.16, 0.16, (240, 240, 230))     # calaveras
    altar_casa = (-20.0, 0.9, 35.75)
    for x in np.arange(-29.5, -22.0, 1.4):
        k.caja(float(x), 0, 19.05, 1.2, 2.4, 0.5, (90, 60, 40))           # libreros
    k.caja(-17.0, 0, 26.0, 1.8, 0.78, 0.9, madera)
    m.arma("subfusil", 1000, -20.0, 18.69, 0.0, Z_CASA)
    # comedor
    k.caja(20.5, 0, 27.5, 6.0, 0.8, 1.4, madera)
    for x in np.arange(18.0, 23.5, 1.2):
        for dz in (-1.1, 1.1):
            k.deco(float(x), 0, 27.5 + dz, 0.45, 1.0, 0.45, (80, 54, 36))
    k.deco(20.5, 0.8, 27.5, 0.2, 0.4, 0.2, (240, 230, 200))
    m.lugar_caja(29.8, 24.0, -PI / 2, Z_CASA)
    k.luz(0, 4.0, 27.5, 10.0, (1.1, 0.7, 0.4))
    k.luz(-20, 3.0, 33.0, 8.0, (1.3, 0.6, 0.25))
    k.luz(20.5, 4.0, 27.5, 9.0, (1.0, 0.7, 0.45))
    k.losa(-30.5, 18.5, 30.5, 36.5, 4.6, 0.12, (90, 64, 44))

    # ---------------------------------------------------------------- capilla (zona 2)
    k.plano(18.75, -18.25, 36.25, 18.25, 0.02, (120, 110, 100))
    k.plano(26.5, -18.0, 28.5, 18.0, 0.03, (120, 40, 40))
    for z in np.arange(-13.5, 10.0, 3.0):
        for x0, x1 in ((20.5, 26.0), (29.0, 34.0)):
            k.caja((x0 + x1) / 2, 0, float(z), x1 - x0, 0.45, 0.5, madera)
            k.deco((x0 + x1) / 2, 0.45, float(z) - 0.22, x1 - x0, 0.5, 0.08, madera)
    k.caja(27.5, 0, 16.6, 3.0, 1.0, 1.0, (200, 190, 170))              # altar
    k.deco(27.5, 1.0, 16.6, 3.2, 0.05, 1.1, (240, 235, 225))
    k.deco(27.5, 1.0, 18.0, 4.0, 5.0, 0.2, (190, 150, 70))             # retablo
    k.deco(27.5, 2.0, 17.85, 1.4, 2.6, 0.1, (60, 50, 90))
    k.deco(27.5, 5.6, 17.9, 0.2, 1.4, 0.1, (210, 180, 90))
    k.deco(27.5, 6.0, 17.9, 0.9, 0.2, 0.1, (210, 180, 90))
    for dx in (-1.2, -0.6, 0.6, 1.2):
        k.deco(27.5 + dx, 1.05, 16.4, 0.08, 0.35, 0.08, (240, 230, 200))
    altar_cap = (27.5, 1.0, 16.6)
    reliquia = (27.5, 1.0, 14.8)
    k.luz(27.5, 2.5, 15.0, 9.0, (1.3, 0.75, 0.35))
    k.luz(27.5, 5.0, -4.0, 12.0, (0.55, 0.6, 0.9))
    m.arma("carabina", 1400, 18.69, -10.0, PI / 2, Z_CAP)
    m.lugar_caja(22.0, -17.85, 0.0, Z_CAP)
    for z in (-6.0, 4.0):
        k.deco(36.22, 2.2, z, 0.04, 2.4, 1.2, k.rng.choice([(120, 40, 60), (40, 70, 140), (160, 120, 40)]),
               emis=0.25)

    # ---------------------------------------------------------------- caballerizas (zona 4)
    k.plano(-46.25, -18.25, -18.75, 18.25, 0.02, (104, 86, 62))
    for z in (-14.5, -6.5, 1.5, 9.5):
        k.caja(-44.75, 0, z, 3.5, 1.5, 0.15, madera)
    k.deco(-43.0, 0, 2.0, 0.15, 1.3, 32.0, madera)
    for z in (-11.0, 4.0):
        k.caja(-45.8, 0, z, 0.8, 0.6, 1.2, (100, 100, 100))            # bebederos
    for x, z, n in ((-21.0, 16.5, 3), (-22.3, 16.5, 2), (-36.0, -16.8, 2)):
        for i in range(n):
            k.caja(x, i * 0.75, z, 1.2, 0.75, 0.9, (200, 170, 90))
    k.caja(-32.0, 0, 6.0, 1.8, 1.2, 3.4, (110, 76, 46))                 # carreta
    for dz in (-1.2, 1.2):
        for dx in (-1.05, 1.05):
            k.deco(-32.0 + dx, 0, 6.0 + dz, 0.15, 1.1, 1.1, (60, 44, 30))
    m.ventaja("doble_tiro", -26.0, -17.85, 0.0, Z_CAB)
    m.arma("rifle", 1200, -26.0, 18.29, PI, Z_CAB)
    m.lugar_caja(-19.1, -8.0, -PI / 2, Z_CAB)
    k.luz(-32, 4.0, -2, 12.0, (1.1, 0.75, 0.4))
    k.luz(-40, 3.5, 14, 7.0, (1.1, 0.6, 0.3))

    # ---------------------------------------------------------------- camino de la mina (zona 5)
    m.pared(-80.5, 18.5, -46.5, 18.5, 3.0, piedra, grosor=0.4)
    m.pared(-80.5, 18.5, -80.5, 60.5, 3.0, piedra, grosor=0.4)
    m.pared(-30.5, 36.5, -30.5, 60.5, 3.0, piedra, grosor=0.4)
    m.pared(-80.5, 60.5, -30.5, 60.5, 6.0, (96, 88, 78), grosor=0.4, puertas=[-60])
    k.plano(-62, 19, -58, 60, 0.01, (100, 86, 66))
    for z in np.arange(20.0, 60.0, 1.2):
        k.deco(-60, 0.02, float(z), 1.6, 0.06, 0.15, (70, 50, 34))
    for x in (-60.7, -59.3):
        k.deco(x, 0.08, 40, 0.06, 0.06, 40.0, (110, 110, 112))
    k.caja(-70, 0, 40, 2.2, 0.9, 2.2, piedra)                           # pozo
    for x in (-70.9, -69.1):
        k.caja(x, 0.9, 40, 0.15, 1.6, 0.15, madera)
    k.deco(-70, 2.5, 40, 2.2, 0.12, 0.2, madera)
    k.caja(-50.0, 0, 50.0, 1.0, 1.2, 2.0, (70, 64, 60))                 # vagoneta
    k.deco(-50.0, 1.2, 50.0, 0.9, 0.3, 1.8, (60, 60, 64))
    m.ventaja("coloso", -66.0, 19.15, 0.0, Z_CAM)
    m.arma("cuerno", 1200, -30.71, 48.0, -PI / 2, Z_CAM)
    for x, z in ((-75, 26), (-74, 54), (-42, 28), (-40, 54), (-52, 38), (-66, 48)):
        m.brote(Z_CAM, x, z)
    k.poste(-56, 22, altura=5, brazo=1.2, dir_brazo=-PI / 2, luz=True)
    k.luz(-60, 4.5, 58, 9.0, (1.2, 0.7, 0.35))
    for x in (-61.3, -58.7):                                            # marco de la bocamina
        k.deco(x, 0, 60.1, 0.4, 3.2, 0.4, madera)
    k.deco(-60, 2.9, 60.1, 3.4, 0.4, 0.4, madera)
    m.letrero("LA ANIMA SOLA", -60, 3.5, 60.0, "x", paso=0.07, col=(230, 200, 150), dir_=-1)

    # ---------------------------------------------------------------- mina (zona 6) y galeria profunda (zona 7)
    MX0, MZ0, MW, MH = -96, 58, 70, 41
    mask = np.zeros((MH, MW), bool)

    def tunel(x0, x1, z0, z1):
        mask[z0 - MZ0:z1 - MZ0, x0 - MX0:x1 - MX0] = True

    tunel(-61, -59, 60, 72)      # tiro de entrada (la fila z = 60.5 es la puerta de escombros)
    tunel(-88, -36, 72, 76)      # galeria principal
    tunel(-51, -49, 76, 80)      # paso al cuarto del generador
    tunel(-56, -44, 80, 88)      # cuarto del generador
    tunel(-82, -78, 76, 86)      # rampa al socavon
    tunel(-92, -70, 86, 96)      # socavon
    tunel(-37, -35, 76, 84)      # paso a la galeria profunda (reja electrica en z = 80.5)
    tunel(-42, -30, 84, 96)      # galeria profunda
    _roca_anillo(k, mask, MX0, MZ0, 3.8, 61.0, (0, -6, -14))
    k.losa(-93.5, 60.6, -28.5, 97.5, 3.6, 0.4, (70, 62, 54))
    for j in range(MH):
        for i0 in range(0, MW, 10):
            fila = mask[j, i0:i0 + 10]
            if fila.any():
                xs = np.nonzero(fila)[0]
                xa, xb = MX0 + i0 + xs[0], MX0 + i0 + xs[-1] + 1
                k.deco((xa + xb) / 2, 0.0, MZ0 + j + 0.5, xb - xa, 0.015, 1.0, (64, 54, 44), var=0.05)
    # cerro encima de la mina
    for i in range(60):
        x = k.rng.uniform(-96, -30)
        z = k.rng.uniform(61, 99)
        h = k.rng.uniform(6, 18) * (1 - abs(x + 63) / 60)
        k.deco(x, 3.4, z, k.rng.uniform(6, 14), h + 2, k.rng.uniform(6, 14), (92, 84, 74), yaw=k.rng.uniform(0, 1.6),
               var=0.1)
    # ademes (marcos de madera) y vias
    for z in range(63, 72, 4):
        k.deco(-61.0 + 0.1, 0, z, 0.2, 3.4, 0.2, madera)
        k.deco(-59.0 - 0.1, 0, z, 0.2, 3.4, 0.2, madera)
        k.deco(-60, 3.3, z, 2.2, 0.2, 0.25, madera)
    for x in range(-86, -36, 5):
        k.deco(x, 0, 72.1, 0.2, 3.4, 0.2, madera)
        k.deco(x, 0, 75.9, 0.2, 3.4, 0.2, madera)
        k.deco(x, 3.3, 74.0, 0.25, 0.2, 4.2, madera)
    for zz in (73.3, 74.7):
        k.deco(-62, 0.06, zz, 50.0, 0.06, 0.06, (100, 100, 104))
    k.caja(-66.0, 0, 74.0, 1.0, 1.1, 1.8, (70, 64, 60))
    m.lugar_caja(-75.0, 72.5, 0.0, Z_MIN)
    m.interruptor(-50.0, 88.0, PI, Z_MIN)
    k.caja(-54.5, 0, 86.5, 2.2, 1.6, 1.6, (90, 96, 60))                 # generador
    k.deco(-54.5, 1.6, 86.5, 0.3, 1.8, 0.3, (40, 40, 40))
    k.caja(-45.5, 0, 82.0, 1.0, 1.0, 1.0, (110, 80, 50))
    m.secreto("radio", -45.5, 1.0, 82.0)
    k.caja(-81.0, 0, 95.4, 2.2, 0.9, 0.8, (90, 84, 76))                 # altar del socavon
    for i in range(6):
        k.deco(-82.0 + i * 0.4, 0.9, 95.2, 0.1, 0.25, 0.1, (240, 230, 200))
    k.deco(-81.0, 0.9, 95.6, 0.5, 0.7, 0.2, (200, 190, 170))
    altar_mina = (-81.0, 0.9, 95.4)
    for x, z in ((-90.5, 90.5), (-72.5, 87.5)):
        k.caja(x, 0, z, 1.0, 0.8, 1.0, (100, 96, 88))
    m.poner_mejora(-36.0, 91.0, PI, Z_GAL)
    for x, z in ((-40.5, 94.5), (-31.5, 94.5), (-31.5, 85.5)):
        k.caja(x, 0, z, 1.0, 1.2, 1.0, (60, 60, 70))
        k.deco(x, 1.2, z, 0.3, 0.3, 0.3, (120, 200, 255), emis=1.0)
    for (x, y, z, r, c) in ((-60, 3.0, 66, 7.0, (1.2, 0.7, 0.35)), (-70, 3.0, 74, 9.0, (1.1, 0.65, 0.3)),
                            (-45, 3.0, 74, 9.0, (1.1, 0.65, 0.3)), (-50, 3.0, 84, 7.0, (0.9, 0.9, 0.6)),
                            (-81, 3.0, 91, 10.0, (1.2, 0.5, 0.25)), (-36, 3.0, 90, 10.0, (0.5, 0.8, 1.3)),
                            (-80, 3.0, 80, 6.0, (1.1, 0.65, 0.3))):
        k.deco(x, y + 0.1, z, 0.25, 0.35, 0.25, (255, 200, 120), emis=1.0)
        k.luz(x, y, z, r, c)
    for x, z in ((-84, 74), (-56, 74), (-88, 92), (-74, 94), (-52, 82), (-36, 86), (-38, 93), (-60, 68)):
        m.brote(Z_MIN if z < 84 or x < -44 else Z_GAL, x, z)

    # ---------------------------------------------------------------- panteon (zona 3)
    for (a, b, c, d) in ((36.5, -50.5, 36.5, -18.5), (36.5, 18.5, 36.5, 50.5), (36.5, -50.5, 96.5, -50.5),
                         (36.5, 50.5, 96.5, 50.5), (96.5, -50.5, 96.5, 50.5)):
        m.pared(a, b, c, d, 2.6, piedra, grosor=0.4)
    k.plano(36.7, -50.3, 96.3, 50.3, 0.01, (70, 64, 50))
    for x in np.arange(45.5, 95.0, 4.0):
        for z in np.arange(-46.0, 47.0, 5.0):
            x, z = float(x), float(z)
            if math.hypot(x - 66, z) < 15 or (74 < x < 88 and 20 < z < 40) or (x < 50 and abs(z + 12) < 5):
                continue
            g = k.rng.randint(100, 140)
            k.caja(x, 0, z, 0.8, 0.45, 2.0, (g, g - 4, g - 10))
            if k.rng.random() < 0.6:
                k.caja(x, 0.45, z - 0.85, 0.7, 0.7, 0.15, (g + 10, g + 6, g))
            else:
                k.deco(x, 0.45, z - 0.85, 0.12, 1.1, 0.12, (60, 48, 36))
                k.deco(x, 1.15, z - 0.85, 0.6, 0.12, 0.12, (60, 48, 36))
            if k.rng.random() < 0.4:
                for i in range(3):
                    k.deco(x + k.rng.uniform(-0.3, 0.3), 0.45, z + k.rng.uniform(-0.5, 0.7), 0.2, 0.2, 0.2, cempa)
            if k.rng.random() < 0.12:
                k.deco(x + 0.25, 0.45, z + 0.6, 0.08, 0.2, 0.08, (240, 230, 200), emis=0.8)
    # mausoleo
    k.caja(81.0, 0, 31.0, 8.0, 5.0, 10.0, (150, 144, 134))
    k.deco(81.0, 5.0, 31.0, 8.6, 0.5, 10.6, piedra)
    k.deco(81.0, 5.5, 31.0, 5.0, 1.2, 7.0, (150, 144, 134))
    k.deco(81.0, 0, 25.97, 2.0, 3.0, 0.06, (40, 44, 40))
    for x in (78.0, 84.0):
        k.caja(x, 0, 25.6, 0.5, 4.8, 0.5, (170, 164, 154))
    k.caja(81.0, 0, 24.6, 1.6, 0.9, 0.7, (120, 114, 104))               # mesa de ofrenda
    for i in range(5):
        k.deco(80.4 + i * 0.3, 0.9, 24.6, 0.08, 0.3, 0.08, (240, 230, 200))
    altar_pan = (81.0, 0.9, 24.6)
    m.arma("tirador", 1500, 76.97, 31.0, -PI / 2, Z_PAN)
    m.lugar_caja(85.5, 31.0, PI / 2, Z_PAN)
    m.ventaja("pies_ligeros", 60.0, 49.9, PI, Z_PAN)
    k.caja(66, 0, 0, 0.9, 7.0, 0.9, (70, 56, 44))                        # arbol seco al centro
    for a in range(5):
        k.deco(66 + math.sin(a * 1.3) * 1.6, 5.5 + a * 0.4, math.cos(a * 1.3) * 1.6, 0.25, 0.25, 3.6, (70, 56, 44),
               yaw=a * 1.3)
    for a in range(16):
        r = 12.0
        k.deco(66 + math.sin(a * PI / 8) * r, 0.0, math.cos(a * PI / 8) * r, 0.12, 0.3, 0.12, (240, 230, 200),
               emis=1.0)
    k.luz(66, 2.0, 0, 16.0, (1.1, 0.55, 0.25))
    k.luz(81, 3.0, 23.5, 9.0, (1.2, 0.6, 0.3))
    k.luz(50, 2.0, -30, 10.0, (0.5, 0.6, 1.0))
    for x, z in ((43.5, -30.5), (51.5, -20.5), (59.5, -40.5), (71.5, -15.5), (87.5, -30.5), (91.5, 8.5),
                 (55.5, 19.5), (67.5, 40.5), (47.5, 35.5), (88.5, 44.5)):
        m.brote(Z_PAN, x, z)

    m.puerta("Puerta", 750, (Z_PAT, Z_CASA), 0.0, 18.5, "x", color=(96, 62, 38))
    m.puerta("Puerta", 1000, (Z_PAT, Z_CAP), 18.5, 6.0, "z", color=(110, 72, 40))
    m.puerta("Escombros", 1250, (Z_CAP, Z_PAN), 36.5, -12.0, "z")
    m.puerta("Puerta", 1000, (Z_PAT, Z_CAB), -18.5, 6.0, "z", color=(96, 62, 38))
    m.puerta("Reja", 1250, (Z_CAB, Z_CAM), -40.0, 18.5, "x")
    m.puerta("Escombros", 1250, (Z_CAM, Z_MIN), -60.0, 60.5, "x")
    m.puerta("Puerta", 1000, (Z_CASA, Z_CAM), -30.5, 27.0, "z", color=(96, 62, 38))
    m.puerta("Reja", 0, (Z_MIN, Z_GAL), -36.0, 80.5, "x", electrica=True, color=(70, 80, 96))

    m.secreto("radio", -21.0, 1.5, 16.5)
    m.secreto("radio", 89.5, 0.45, -45.6)
    inicio = [(-4.0, -4.0, -PI * 0.75), (4.0, -4.0, PI * 0.75), (-4.0, 4.0, -PI * 0.25), (4.0, 4.0, PI * 0.25)]
    mision = dict(tipo="hacienda", altares=[altar_casa, altar_cap, altar_pan, altar_mina], jefe=(66.0, -8.0),
                  reliquia=reliquia)
    return Nivel(
        nombre="Hacienda de las Ánimas",
        descripcion="Noche de muertos. Una hacienda porfiriana abandonada sobre una mina de plata; las ánimas no descansan.",
        cajas=k.cajas, limites=(XA, XB, ZA, ZB), militares=inicio, narcos=[],
        cielo=(0.035, 0.04, 0.07), niebla_dens=0.02,
        sol_dir=_norm((0.5, -0.8, -0.35)), sol_color=(0.3, 0.34, 0.5), ambiente=(0.15, 0.15, 0.2),
        suelo_color=(0.3, 0.27, 0.21), noche=True, vista=40.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.0,
        hora=(1, 22, 5), gps="N 21°01'05\"  W 101°15'26\"", sonido="grillos",
        centro=(0.0, 0.0), orbita=(48.0, 30.0), grano=0.12, zombies=m.datos(inicio, mision, caja_inicial=2))


MAPAS_ZOMBIES = [mapa_cine, mapa_ruta, mapa_hacienda]
