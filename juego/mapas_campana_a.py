"""Mapas de campana (parte A): San Isidro del Cerro (Oaxaca), Centro de Adiestramiento Militar,
Selva de los Chimalapas y La Barranca del Tigre.

Cada funcion devuelve un `Nivel` con `puntos` (con `clave`), `militares`, `narcos`, `vehiculos`, luces para
misiones nocturnas y un diccionario `campana` con datos extra (lugar, dianas, obstaculos, rutas...).
Lo que se camina en alto es terreno (los personajes no saltan ni trepan cajas).
"""
import math

import numpy as np

from .fisica import Terreno
from .niveles import Constructor, Nivel, _alin, _caminos, _dist_segs, _norm, _segmentos, _suave

PI = math.pi

# ====================================================================== utilidades comunes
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
    " ": ("000", "000", "000", "000", "000"),
}


def _letrero(k, texto, x, y, z, yaw, paso=0.12, col=(240, 236, 220), emis=0.0, fondo=None, sep=0.05):
    """Texto de pixeles (renglones fusionados) en un plano vertical que mira hacia `yaw`.
    (x, y, z) = centro inferior del texto. Con `fondo` dibuja una tabla detras."""
    fx, fz = math.sin(yaw), math.cos(yaw)
    rx, rz = math.cos(yaw), -math.sin(yaw)        # derecha del que lo lee de frente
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


def _rejilla(x0, z0, x1, z1, celda):
    nx, nz = int(round((x1 - x0) / celda)), int(round((z1 - z0) / celda))
    X, Z = np.meshgrid(x0 + np.arange(nx + 1) * celda, z0 + np.arange(nz + 1) * celda)
    return X, Z


def _pad(H, X, Z, x0, z0, x1, z1, h, caida=4.0):
    """Aplana un rectangulo a la altura h con transicion suave de `caida` metros."""
    d = np.maximum(np.maximum(x0 - X, X - x1), np.maximum(z0 - Z, Z - z1))
    w = _suave(np.clip(d, 0, None) / caida)
    return h + (H - h) * w


def _circ(H, X, Z, cx, cz, r, caida, h):
    w = _suave((np.hypot(X - cx, Z - cz) - r) / caida)
    return h + (H - h) * w


def _lampara(k, x, y, z, radio=11.0, color=(1.3, 0.95, 0.6), tam=0.28, col=(255, 222, 160)):
    """Foco visible (caja emisiva) + luz puntual."""
    k.deco(x, y, z, tam, tam * 0.7, tam, col, emis=1.0, var=0.0)
    k.luz(x, y - 0.3, z, radio, color)


def _farol(k, x, z, y, alto=3.6, radio=13.0):
    """Farol colonial: poste negro con linterna calida."""
    k.caja(x, y - 0.2, z, 0.16, alto + 0.2, 0.16, (40, 40, 42))
    k.deco(x, y + alto, z, 0.42, 0.5, 0.42, (255, 214, 150), emis=1.0, var=0.0)
    k.deco(x, y + alto + 0.5, z, 0.55, 0.1, 0.55, (40, 40, 42))
    k.luz(x, y + alto, z, radio, (1.35, 0.95, 0.55))


def _foco_pared(k, x, y, z, yaw, radio=8.0):
    """Foco en una fachada que mira hacia yaw."""
    fx, fz = math.sin(yaw), math.cos(yaw)
    k.deco(x + fx * 0.15, y, z + fz * 0.15, 0.22, 0.22, 0.22, (255, 226, 170), emis=1.0, var=0.0)
    k.luz(x + fx * 0.8, y - 0.2, z + fz * 0.8, radio, (1.25, 0.95, 0.62))


def _maguey(k, x, z, y, s=1.0):
    v = k.rng.choice([(96, 128, 104), (110, 140, 112), (88, 120, 96)])
    for i in range(5):
        a = i * PI / 5 + k.rng.uniform(-0.2, 0.2)
        k.deco(x, y, z, 0.22 * s, (0.9 + 0.5 * (i % 2)) * s, 1.8 * s, v, yaw=a)


def _helecho(k, x, z, y, s=1.0):
    v = k.rng.choice([(58, 112, 46), (72, 124, 52), (48, 98, 42)])
    k.deco(x, y - 0.1, z, 1.6 * s, 0.6 * s, 0.5 * s, v, yaw=k.rng.uniform(0, PI))
    k.deco(x, y - 0.1, z, 0.5 * s, 0.75 * s, 1.6 * s, v, yaw=k.rng.uniform(0, PI))


def _arbusto(k, x, z, y, s=1.0, col=None):
    col = col or k.rng.choice([(56, 92, 44), (66, 104, 50), (48, 84, 40), (74, 100, 52)])
    k.caja(x, y - 0.2, z, 1.4 * s, 1.1 * s, 1.3 * s, col, yaw=k.rng.uniform(0, PI), solida=False, bala=False,
           vista=True, var=0.1)


def _ceiba(k, x, z, y, h):
    """Arbol grande de selva: tronco grueso, copa ancha en dos pisos y lianas."""
    k.caja(x, y - 0.4, z, 0.9, h * 0.7, 0.9, (110, 92, 70))
    v = k.rng.choice([(40, 86, 38), (50, 98, 42), (34, 76, 36), (58, 104, 46)])
    yaw = k.rng.uniform(0, PI)
    a = h * k.rng.uniform(0.75, 1.0)
    k.caja(x, y + h * 0.62, z, a, h * 0.22, a, v, yaw=yaw, solida=False, bala=False, vista=True)
    k.caja(x, y + h * 0.8, z, a * 0.6, h * 0.18, a * 0.6, v, yaw=yaw + 0.6, solida=False, bala=False, vista=True)
    if k.rng.random() < 0.6:
        lx, lz = x + math.cos(yaw) * a * 0.4, z + math.sin(yaw) * a * 0.4
        k.deco(lx, y + h * 0.25, lz, 0.06, h * 0.38, 0.06, (60, 90, 40))


def _milpa(k, x0, z0, x1, z1, alt, paso=1.1, prob=0.85, pendiente=None):
    """Matas de maiz en filas: tallo verde y espiga dorada."""
    z = z0
    while z < z1:
        x = x0
        while x < x1:
            if k.rng.random() < prob:
                px, pz = x + k.rng.uniform(-0.15, 0.15), z + k.rng.uniform(-0.15, 0.15)
                if pendiente is None or pendiente(px, pz):
                    h = k.rng.uniform(1.5, 2.2)
                    y = alt(px, pz)
                    v = k.rng.choice([(92, 132, 56), (104, 140, 60), (120, 146, 64), (140, 150, 70)])
                    yaw = k.rng.uniform(0, 1.5)
                    k.deco(px, y - 0.05, pz, 0.16, h, 0.16, v, yaw=yaw, var=0.1)
                    k.deco(px, y + h * 0.3, pz, 0.8, 0.1, 0.14, v, yaw=yaw + 0.8, var=0.1)
                    k.deco(px, y + h * 0.6, pz, 0.14, 0.1, 0.7, v, yaw=yaw + 0.5, var=0.1)
                    if k.rng.random() < 0.5:
                        k.deco(px, y + h - 0.05, pz, 0.1, 0.35, 0.1, (210, 180, 90), var=0.1)
            x += paso
        z += paso * 1.2


def _amapola(k, x0, z0, x1, z1, alt, paso=0.9, prob=0.8):
    z = z0
    while z < z1:
        x = x0
        while x < x1:
            if k.rng.random() < prob:
                px, pz = x + k.rng.uniform(-0.2, 0.2), z + k.rng.uniform(-0.2, 0.2)
                y = alt(px, pz)
                k.deco(px, y - 0.05, pz, 0.09, 0.8, 0.09, (84, 126, 70), var=0.12)
                k.deco(px, y + 0.15, pz, 0.55, 0.1, 0.16, (90, 134, 76), yaw=k.rng.uniform(0, PI), var=0.12)
                k.deco(px, y + 0.72, pz, 0.32, 0.14, 0.32,
                       k.rng.choice([(210, 40, 50), (225, 80, 120), (235, 120, 150), (200, 30, 40), (240, 230, 230)]),
                       yaw=k.rng.uniform(0, 1.5), var=0.05)
            x += paso
        z += paso


def _poste_bandera(k, x, z, y, alto=9.0, colores=((30, 110, 60), (235, 235, 230), (190, 40, 40)), yaw=0.0):
    k.caja(x, y, z, 0.14, alto, 0.14, (190, 190, 190))
    k.deco(x, y + alto, z, 0.25, 0.25, 0.25, (210, 180, 60))
    rx, rz = math.cos(yaw), -math.sin(yaw)
    for i, c in enumerate(colores):
        u = 0.55 + i * 0.5
        k.deco(x + rx * u, y + alto - 1.0, z + rz * u, 0.5, 1.0, 0.04, c, yaw=yaw, var=0.0)


def _puesto(k, x, z, y, yaw, lona, mercancia):
    """Puesto de mercado: 4 postes, lona de color, mesa y mercancia."""
    c, s = math.cos(yaw), math.sin(yaw)
    for ox, oz in ((-1.3, -1.0), (1.3, -1.0), (-1.3, 1.0), (1.3, 1.0)):
        k.deco(x + c * ox + s * oz, y, z - s * ox + c * oz, 0.08, 2.3, 0.08, (90, 70, 50))
    k.deco(x, y + 2.3, z, 2.9, 0.06, 2.3, lona, yaw=yaw)
    k.deco(x - s * -1.15, y + 2.15, z - c * -1.15, 2.9, 0.3, 0.04, lona, yaw=yaw)
    k.caja(x + s * -0.4, y, z + c * -0.4, 2.2, 0.8, 0.8, (120, 88, 58), yaw=yaw)
    for i in range(4):
        ox = -0.8 + i * 0.53
        k.deco(x + c * ox + s * -0.4, y + 0.8, z - s * ox + c * -0.4, 0.4, 0.22, 0.4, k.rng.choice(mercancia), yaw=yaw)


def _cruz(k, x, z, y, alto=1.2, col=(235, 235, 230), solida=False):
    if solida:
        k.caja(x, y - 0.2, z, 0.14, alto + 0.2, 0.14, col)
    else:
        k.deco(x, y - 0.2, z, 0.1, alto + 0.2, 0.1, col)
    k.deco(x, y + alto * 0.62, z, 0.62 * alto / 1.2, 0.1, 0.1, col)


def _llanta(k, x, z, y):
    k.caja(x, y, z, 0.8, 0.32, 0.8, (26, 26, 26), yaw=k.rng.uniform(0, 1.5), var=0.05)


def _helipuerto(k, x, z, y, r=9.0, color=(118, 118, 114)):
    k.plano(x - r, z - r, x + r, z + r, y + 0.03, color)
    b = (235, 235, 230)
    k.deco(x - 2, y + 0.05, z, 0.7, 0.02, 5.5, b, var=0.0)
    k.deco(x + 2, y + 0.05, z, 0.7, 0.02, 5.5, b, var=0.0)
    k.deco(x, y + 0.05, z, 3.4, 0.02, 0.7, b, var=0.0)
    for i in range(12):
        a = i * PI / 6
        k.deco(x + math.cos(a) * (r - 1.2), y + 0.05, z + math.sin(a) * (r - 1.2), 1.6, 0.02, 0.4, (230, 200, 40),
               yaw=-a + PI / 2, var=0.0)
    for sx in (-1, 1):
        for sz in (-1, 1):
            k.deco(x + sx * (r - 0.3), y, z + sz * (r - 0.3), 0.25, 0.2, 0.25, (255, 120, 40), emis=1.0, var=0.0)


def _costalera(k, x, z, y, radio, abertura, alt=None, paso_ang=None):
    """Anillo de costales (nido de ametralladora) con abertura hacia `abertura` (rad, 0 = +Z)."""
    n = max(5, int(2 * PI * radio / 2.4))
    for i in range(n):
        a = i * 2 * PI / n
        d = (a - abertura + PI) % (2 * PI) - PI
        if abs(d) < 0.55:
            continue
        px, pz = x + math.sin(a) * radio, z + math.cos(a) * radio
        k.costales(px, pz, alt(px, pz) if alt else y, 2.4, a + PI / 2)


def _tienda_militar(k, x, z, y, yaw=0.0, ancho=4.5, fondo=6.0, col=(84, 92, 60)):
    c, s = math.cos(yaw), math.sin(yaw)
    k.caja(x, y - 0.2, z, ancho, 2.2, fondo, col, yaw=yaw, var=0.04)
    k.deco(x, y + 2.0, z, ancho * 0.66, 0.5, fondo + 0.1, col, yaw=yaw)
    k.deco(x, y + 2.5, z, ancho * 0.3, 0.3, fondo + 0.15, tuple(int(v * 0.9) for v in col), yaw=yaw)


def _tejado(k, x0, z0, x1, z1, y, teja):
    """Techo de teja escalonado (dos capas mas angostas a lo largo del eje mayor)."""
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    w, d = x1 - x0, z1 - z0
    osc = tuple(int(c * 0.86) for c in teja)
    if w >= d:
        k.deco(cx, y + 0.18, cz, w + 0.5, 0.28, d * 0.62, teja, var=0.03)
        k.deco(cx, y + 0.44, cz, w + 0.4, 0.24, d * 0.28, osc, var=0.03)
    else:
        k.deco(cx, y + 0.18, cz, w * 0.62, 0.28, d + 0.5, teja, var=0.03)
        k.deco(cx, y + 0.44, cz, w * 0.28, 0.24, d + 0.4, osc, var=0.03)


def _cara_frente(frente, x0, z0, x1, z1):
    """Centro de la fachada, yaw hacia afuera."""
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    return {"s": (cx, z0, PI), "n": (cx, z1, 0.0), "o": (x0, cz, -PI / 2), "e": (x1, cz, PI / 2)}[frente]


def _casa_adobe(k, x0, z0, x1, z1, frente, y, color, teja=(166, 78, 50), entrable=True, alto=2.8, luz=False,
                zoclo=None, divisiones=True):
    """Casa de adobe con techo de teja. Usar coordenadas x.5 para que los muros bloqueen la rejilla."""
    k.casa(x0, z0, x1, z1, alto, color, frente, entrable=entrable, y=y, techo=teja,
           piso=(150, 120, 92), divisiones=False)
    if entrable and divisiones:
        interior = tuple(min(255, int(c * 1.05) + 8) for c in color)
        if frente in "sn" and z1 - z0 >= 7:
            zm = math.floor((z0 + z1) / 2) + 0.5
            c = min(max(_alin(x0 + (x1 - x0) * 0.3), x0 + 1.5), x1 - 1.5)
            k.muro(x0, zm, x1, zm, alto, interior, 0.15, y=y, puertas=[(c - 0.75 - x0, 1.5)])
        elif frente in "oe" and x1 - x0 >= 7:
            xm = math.floor((x0 + x1) / 2) + 0.5
            c = min(max(_alin(z0 + (z1 - z0) * 0.3), z0 + 1.5), z1 - 1.5)
            k.muro(xm, z0, xm, z1, alto, interior, 0.15, y=y, puertas=[(c - 0.75 - z0, 1.5)])
    _tejado(k, x0, z0, x1, z1, y + alto, teja)
    zoclo = zoclo or k.rng.choice([(150, 60, 50), (60, 90, 140), (170, 120, 50), (80, 120, 80), (190, 70, 90)])
    # zoclo de color en los muros sin puerta
    if frente in "sn":
        for xx in (x0 - 0.06, x1 + 0.06):
            k.deco(xx, y, (z0 + z1) / 2, 0.05, 0.65, z1 - z0 + 0.1, zoclo, var=0.0)
    else:
        for zz in (z0 - 0.06, z1 + 0.06):
            k.deco((x0 + x1) / 2, y, zz, x1 - x0 + 0.1, 0.65, 0.05, zoclo, var=0.0)
    fx, fz, yaw = _cara_frente(frente, x0, z0, x1, z1)
    if frente in "sn":
        fx = _alin(fx)
    else:
        fz = _alin(fz)
    if luz:
        _foco_pared(k, fx, y + 2.45, fz, yaw)
    # marco de madera de la puerta
    rx, rz = math.cos(yaw), -math.sin(yaw)
    for lado in (-1, 1):
        k.deco(fx + rx * lado * 0.82 + math.sin(yaw) * 0.08, y, fz + rz * lado * 0.82 + math.cos(yaw) * 0.08,
               0.12, 2.2, 0.06, (96, 64, 40), yaw=yaw)
    return fx, fz, yaw


def _comprobar_ruta(ruta):
    """Ajusta nada: solo devuelve la lista como tuplas redondeadas."""
    return [(round(float(x), 2), round(float(z), 2)) for x, z in ruta]


def _muestrear(poli, paso):
    """Puntos cada `paso` m sobre una polilinea suavizada (Chaikin x3)."""
    pts = [np.array(p, dtype="f8") for p in poli]
    for _ in range(3):
        nuevo = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            nuevo += [a * 0.75 + b * 0.25, a * 0.25 + b * 0.75]
        nuevo.append(pts[-1])
        pts = nuevo
    segs = [(a, b, np.linalg.norm(b - a)) for a, b in zip(pts[:-1], pts[1:])]
    total = sum(s[2] for s in segs)
    n = max(1, int(round(total / paso)))
    paso = total / n
    out, acum, i = [], 0.0, 0
    for j in range(n + 1):
        objetivo = j * paso
        while i < len(segs) - 1 and acum + segs[i][2] < objetivo:
            acum += segs[i][2]
            i += 1
        a, b, L = segs[i]
        t = 0 if L == 0 else min(1.0, (objetivo - acum) / L)
        p = a + (b - a) * t
        out.append((float(p[0]), float(p[1])))
    return out


def _camino_perfil(H, X, Z, ruta, ancho=4.0, caida=6.0, pendiente=0.2):
    """Camino para vehiculos: perfil longitudinal suavizado y con pendiente maxima (corte y relleno)."""
    x0, z0 = float(X[0, 0]), float(Z[0, 0])
    celda = float(X[0, 1] - X[0, 0])
    ter = Terreno(x0, z0, celda, H)
    h = np.array([ter.altura(x, z) for x, z in ruta])
    for _ in range(6):
        h[1:-1] = (h[:-2] + 2 * h[1:-1] + h[2:]) / 4
    Ls = [math.dist(a, b) for a, b in zip(ruta[:-1], ruta[1:])]
    for _ in range(3):
        for i in range(1, len(h)):
            h[i] = min(max(h[i], h[i - 1] - pendiente * Ls[i - 1]), h[i - 1] + pendiente * Ls[i - 1])
        for i in range(len(h) - 2, -1, -1):
            h[i] = min(max(h[i], h[i + 1] - pendiente * Ls[i]), h[i + 1] + pendiente * Ls[i])
    mejor = np.full(X.shape, 1e9)
    hc = np.zeros(X.shape)
    for i, ((ax, az), (bx, bz)) in enumerate(zip(ruta[:-1], ruta[1:])):
        dx, dz = bx - ax, bz - az
        t = np.clip(((X - ax) * dx + (Z - az) * dz) / (dx * dx + dz * dz), 0, 1)
        d = np.hypot(X - ax - t * dx, Z - az - t * dz)
        m = d < mejor
        mejor = np.where(m, d, mejor)
        hc = np.where(m, h[i] + (h[i + 1] - h[i]) * t, hc)
    w = _suave((mejor - ancho) / caida)
    return hc + (H - hc) * w


def _dist_pol(px, pz, poli):
    return _dist_segs(px, pz, list(zip(poli[:-1], poli[1:])))[0]


def _plano_y(k, x0, z0, x1, z1, alt, color, dy=0.03, tam=8.0):
    """Plano decorativo que sigue el terreno en losetas de `tam` m."""
    nx = max(1, math.ceil((x1 - x0) / tam))
    nz = max(1, math.ceil((z1 - z0) / tam))
    wx, wz = (x1 - x0) / nx, (z1 - z0) / nz
    for i in range(nx):
        for j in range(nz):
            cx, cz = x0 + (i + 0.5) * wx, z0 + (j + 0.5) * wz
            k.plano(cx - wx / 2, cz - wz / 2, cx + wx / 2, cz + wz / 2, alt(cx, cz) + dy, color)


def _rio(k, xr, za, zb, alt, ancho=3.4, paso=5.0, evita=(), col=(70, 104, 120)):
    """Lamina de agua a lo largo de un rio x = xr(z) (tramos rotados)."""
    z = za
    while z < zb:
        z2 = min(zb, z + paso)
        if not any(a <= (z + z2) / 2 <= b for a, b in evita):
            x, x2 = float(xr(z)), float(xr(z2))
            zm = (z + z2) / 2
            y = min(alt(x, z), alt(x2, z2), alt((x + x2) / 2, zm))
            k.deco((x + x2) / 2, y + 0.18, zm, ancho, 0.06, math.hypot(x2 - x, z2 - z) + 0.9, col,
                   yaw=math.atan2(x2 - x, z2 - z), var=0.03)
        z = z2


def _rio_z(k, zr, xa, xb, alt, ancho=3.4, paso=5.0, evita=(), col=(70, 104, 120)):
    """Lamina de agua a lo largo de un rio z = zr(x)."""
    x = xa
    while x < xb:
        x2 = min(xb, x + paso)
        if not any(a <= (x + x2) / 2 <= b for a, b in evita):
            z, z2 = float(zr(x)), float(zr(x2))
            xm = (x + x2) / 2
            y = min(alt(x, z), alt(x2, z2), alt(xm, (z + z2) / 2))
            k.deco(xm, y + 0.18, (z + z2) / 2, math.hypot(x2 - x, z2 - z) + 0.9, 0.06, ancho, col,
                   yaw=-math.atan2(z2 - z, x2 - x), var=0.03)
        x = x2


def _plano_pend(alt, umbral=0.35):
    def f(x, z):
        return (abs(alt(x + 0.7, z) - alt(x - 0.7, z)) < umbral and abs(alt(x, z + 0.7) - alt(x, z - 0.7)) < umbral)
    return f


def _choca(rects, x0, x1, z0, z1, m=0.0):
    return any(x0 - m < b and x1 + m > a and z0 - m < d and z1 + m > c for a, b, c, d in rects)


# ====================================================================== 1. San Isidro del Cerro (Oaxaca)
def _rio_oax(z):
    return -70.0 + 5.0 * np.sin(np.asarray(z) * 0.04 + 0.3)


def nivel_oaxaca():
    k = Constructor(101)
    L = 130.0
    X, Z = _rejilla(-138, -138, 138, 138, 2.0)
    x0g, z0g, celda = -138.0, -138.0, 2.0
    ENTRADA, PLAZA, IGLESIA, PALACIO = (-112.0, 6.0), (0.0, 0.0), (0.5, 27.5), (30.5, 1.5)
    MERCADO, ESCUELA, FAMILIA, PANTEON = (1.5, -31.5), (-37.5, -29.5), (90.5, -33.5), (-41.5, 66.5)
    PUENTE = (float(_rio_oax(6.0)), 6.0)
    MILPA, CERRO, BARRANCA = (52.5, 54.5), (82.0, 95.0), (4.5, -98.5)

    H = (6 * np.sin(X * 0.02 + 0.5) * np.cos(Z * 0.017 + 1.1) + 3 * np.sin(X * 0.045 + Z * 0.03)
         + 1.0 * np.sin(X * 0.11) * np.cos(Z * 0.13))
    H += 10 * _suave((Z - 20) / 100) + 5 * _suave((-X - 80) / 50)
    H += 30 * np.exp(-((X - CERRO[0]) ** 2 + (Z - CERRO[1]) ** 2) / (2 * 26 ** 2))
    H += 12 * np.exp(-((X + 100) ** 2 + (Z - 100) ** 2) / (2 * 30 ** 2))
    hc = float(_altura_t(H, x0g, z0g, celda, 0, 0))
    H = _pad(H, X, Z, -62, -50, 64, 40, hc, 18)
    H = _pad(H, X, Z, -17, 18, 17, 70, hc, 10)
    H = _pad(H, X, Z, 80, -52, 102, -24, float(_altura_t(H, x0g, z0g, celda, *FAMILIA)), 8)
    hp = float(_altura_t(H, x0g, z0g, celda, *PANTEON))
    H = _pad(H, X, Z, -59, 55, -24, 80, hp, 8)
    H = _circ(H, X, Z, CERRO[0], CERRO[1], 6, 10, float(_altura_t(H, x0g, z0g, celda, *CERRO)))
    # rio y barranca
    dr = np.abs(X - _rio_oax(Z))
    H = H - 2.6 * np.clip(1 - (dr / 6) ** 2, 0, None)
    H = H - 30 * _suave((-Z - 103) / 17)
    H = _circ(H, X, Z, BARRANCA[0], BARRANCA[1] + 2, 6, 5, float(_altura_t(H, x0g, z0g, celda, BARRANCA[0], -96)))
    # terrazas de la milpa
    dm = np.hypot(X - MILPA[0], Z - MILPA[1])
    w = 1 - _suave((dm - 20) / 6)
    H = H * (1 - w) + (np.round(H / 1.6) * 1.6) * w
    caminos = [[(-138, 6), (-95, 6), PUENTE, (-40, 6), (-17, 6)],
               [(0, -17), (1.5, -46), (4, -72), (4.5, -96)],
               [(17, -14), (50, -17), (74, -24), (90.5, -27)],
               [(-17, 15), (-30, 38), (-41.5, 54)],
               [(17, 17), (38, 33), (52, 50), (68, 74), (80, 90)],
               [(-62, 24), (-18, 24)], [(-17, -14), (-16, -52), (-50, -60)], [(48, 14), (66, 26)]]
    segs = _segmentos(caminos)
    H = _caminos(H, X, Z, x0g, z0g, celda, segs, ancho=3.0, caida=5.0)
    ter0 = Terreno(x0g, z0g, celda, H)

    # ---- lotes de casas
    reservado = [(-19, 19, -19, 19), (-18, 18, 17, 70), (19, 48, -13, 15), (-16, 20, -46, -17),
                 (-59, -17, -47, -9), (79, 103, -52, -23), (-60, -23, 54, 81), (28, 78, 30, 80),
                 (-80, -58, -140, 140), (-130, -94, -2, 16)]
    casas = []

    def prueba_lote(cx, cz, w, d, frente=None, lejos=18):
        xa, za = round(cx - w / 2) + 0.5, round(cz - d / 2) + 0.5
        xb, zb = xa + w, za + d
        if _choca(reservado, xa, xb, za, zb, 1.0) or _choca([c[:4] for c in casas], xa, xb, za, zb, 2.2):
            return False
        cx, cz = (xa + xb) / 2, (za + zb) / 2
        if abs(cx) > 122 or abs(cz) > 122 or cz < -88 or abs(cx - float(_rio_oax(cz))) < 13:
            return False
        dcam, qx, qz = _dist_segs(np.array([cx]), np.array([cz]), segs)
        dcam, qx, qz = float(dcam[0]), float(qx[0]), float(qz[0])
        dpl = max(abs(cx) - 19, abs(cz) - 19)
        if dcam < max(w, d) / 2 + 3.2 or min(dcam, dpl) > lejos:
            return False
        if frente is None:
            if dpl < dcam:
                qx, qz = np.clip(cx, -19, 19), np.clip(cz, -19, 19)
            dx, dz = qx - cx, qz - cz
            frente = ("e" if dx > 0 else "o") if abs(dx) > abs(dz) else ("n" if dz > 0 else "s")
        casas.append((xa, xb, za, zb, frente))
        return True

    # casas con frente a las calles
    for (ax, az), (bx, bz) in segs:
        L_ = math.hypot(bx - ax, bz - az)
        ux, uz = (bx - ax) / L_, (bz - az) / L_
        for lado in (-1, 1):
            nx_, nz_ = -uz * lado, ux * lado
            t = 4.0
            while t < L_ - 4:
                w, d = k.rng.choice([7, 8, 9, 10]), k.rng.choice([6, 7, 8])
                horiz = abs(ux) > abs(uz)
                if not horiz:
                    w, d = d, w
                prof = (d if horiz else w) / 2 + k.rng.uniform(4.2, 6.0)
                cx, cz = ax + ux * t + nx_ * prof, az + uz * t + nz_ * prof
                if horiz:
                    fr = "s" if nz_ > 0 else "n"
                else:
                    fr = "o" if nx_ > 0 else "e"
                if k.rng.random() < 0.85:
                    prueba_lote(cx, cz, w, d, fr, lejos=12)
                t += (w if horiz else d) + k.rng.uniform(2.5, 5.0)
    # relleno disperso
    for gx in np.arange(-108, 80, 11.0):
        for gz in np.arange(-66, 76, 10.5):
            w, d = k.rng.choice([7, 8, 9]), k.rng.choice([6, 7, 8])
            if k.rng.random() < 0.5:
                w, d = d, w
            prueba_lote(gx + k.rng.uniform(-2, 2), gz + k.rng.uniform(-2, 2), w, d, lejos=22 if k.rng.random() < 0.5 else 14)
    for xa, xb, za, zb, fr in casas:
        h = ter0.altura((xa + xb) / 2, (za + zb) / 2)
        H = _pad(H, X, Z, xa - 1.5, za - 1.5, xb + 1.5, zb + 1.5, h, 3.5)
    # el puente: terreno a nivel de las orillas sobre el cauce
    hL, hR = ter0.altura(PUENTE[0] - 10, 6), ter0.altura(PUENTE[0] + 10, 6)
    hb = (hL + hR) / 2
    banda = (np.abs(Z - 6) <= 3.0) & (np.abs(X - PUENTE[0]) < 10)
    H = np.where(banda, np.maximum(H, hL + (hR - hL) * (X - PUENTE[0] + 10) / 20), H)
    ter = Terreno(x0g, z0g, celda, H)
    alt = ter.altura
    rng = np.random.default_rng(11)

    def color(cx, cz, h, ny):
        pasto = np.array((132, 136, 74)) / 255
        seco = np.array((158, 146, 92)) / 255
        tierra = np.array((152, 112, 78)) / 255
        roja = np.array((150, 96, 66)) / 255
        camino = np.array((170, 136, 98)) / 255
        roca = np.array((128, 118, 104)) / 255
        arena = np.array((156, 146, 120)) / 255
        t = np.clip((h - hc - 4) / 26, 0, 1)[:, None]
        col = pasto * (1 - t) + seco * t
        nucleo = ((cx > -58) & (cx < 60) & (cz > -46) & (cz < 66))[:, None]
        col = np.where(nucleo, tierra * 0.55 + pasto * 0.45, col)
        dmil = np.hypot(cx - MILPA[0], cz - MILPA[1])[:, None]
        col = np.where(dmil < 22, roja, col)
        col = np.where((np.abs(cx - _rio_oax(cz)) < 5.5)[:, None], arena, col)
        col = np.where((_dist_segs(cx, cz, segs)[0] < 3.2)[:, None], camino, col)
        col = np.where((ny < 0.78)[:, None], roca, col)
        col = np.where((ny < 0.9)[:, None] & (dmil < 22), roja * 0.8, col)
        return col * rng.uniform(0.92, 1.06, (len(cx), 1))

    blancos = [(236, 230, 214), (230, 222, 200), (240, 236, 226), (222, 206, 180), (238, 214, 180), (226, 190, 160),
               (214, 120, 90), (238, 200, 120)]
    teja = (168, 80, 52)

    # ---- casas del pueblo
    for i, (xa, xb, za, zb, fr) in enumerate(casas):
        y = alt((xa + xb) / 2, (za + zb) / 2)
        ent = k.rng.random() < 0.45
        fx, fz, yaw = _casa_adobe(k, xa, za, xb, zb, fr, y, k.rng.choice(blancos), teja=k.rng.choice(
            [teja, (150, 70, 48), (178, 92, 60)]), entrable=ent, alto=k.rng.uniform(2.6, 3.0),
            luz=ent or k.rng.random() < 0.3)
        r = k.rng.random()
        ox, oz = math.sin(yaw), math.cos(yaw)
        rx, rz = math.cos(yaw), -math.sin(yaw)
        if r < 0.3:
            _maguey(k, fx + ox * 1.6 + rx * 2.4, fz + oz * 1.6 + rz * 2.4, y, 0.7)
        elif r < 0.5:
            k.deco(fx + ox * 0.9 + rx * 2.0, y, fz + oz * 0.9 + rz * 2.0, 0.5, 0.5, 0.5, (170, 90, 50))
            k.deco(fx + ox * 0.9 + rx * 2.0, y + 0.5, fz + oz * 0.9 + rz * 2.0, 0.6, 0.35, 0.6, (60, 120, 50))
        elif r < 0.6:
            k.caja(fx + ox * 0.9 - rx * 2.4, y, fz + oz * 0.9 - rz * 2.4, 1.6, 0.45, 0.45, (120, 84, 56), yaw=yaw)
    # tienda de abarrotes junto a la plaza
    _casa_adobe(k, -30.5, 8.5, -21.5, 15.5, "e", alt(-26, 11), (240, 200, 110), entrable=True, luz=True)
    _letrero(k, "ABARROTES DONA CHAYO", -21.3, alt(-26, 11) + 2.95, 12.0, PI / 2, paso=0.075, col=(150, 40, 40),
             fondo=(244, 236, 210))

    # ---- plaza y kiosco
    y0 = hc
    k.plano(-17, -17, 17, 17, y0 + 0.02, (190, 172, 146))
    k.plano(-2, -17, 2, 17, y0 + 0.03, (168, 150, 126))
    k.plano(-17, -2, 17, 2, y0 + 0.035, (168, 150, 126))
    k.deco(0, y0, 0, 9.0, 0.3, 9.0, (214, 204, 184))
    for i in range(8):
        a = i * PI / 4 + PI / 8
        k.caja(math.cos(a) * 4.0, y0, math.sin(a) * 4.0, 0.3, 3.3, 0.3, (236, 236, 226))
    k.deco(0, y0 + 3.3, 0, 9.4, 0.3, 9.4, (60, 110, 80))
    k.deco(0, y0 + 3.6, 0, 6.0, 0.6, 6.0, (60, 110, 80))
    k.deco(0, y0 + 4.2, 0, 2.4, 0.6, 2.4, (60, 110, 80))
    k.deco(0, y0 + 4.8, 0, 0.6, 0.8, 0.6, (230, 200, 80))
    _lampara(k, 0, y0 + 3.15, 0, 12.0)
    for i in range(8):
        a = i * PI / 4
        k.deco(math.cos(a) * 4.2, y0 + 0.3, math.sin(a) * 4.2, 1.6, 0.8, 0.06, (230, 230, 220), yaw=-a + PI / 2)
    for i in range(10):
        a = i * PI / 5 + PI / 10
        k.arbol(math.cos(a) * 13, math.sin(a) * 13, y0, k.rng.uniform(5.5, 7.0),
                verdes=((60, 100, 50), (72, 112, 56), (52, 92, 46)))
    for i in range(8):
        a = i * PI / 4
        k.caja(math.cos(a) * 8.5, y0, math.sin(a) * 8.5, 1.8, 0.45, 0.5, (150, 92, 60), yaw=-a + PI / 2)
    for x, z in ((-16, -16), (16, -16), (-16, 16), (16, 16), (-16, 0), (16, 0), (0, -16), (0, 16)):
        _farol(k, x, z, y0)
    # puestos de comida en la orilla de la plaza
    k.deco(-12, y0, -21, 1.6, 1.0, 0.8, (200, 60, 50))
    k.deco(-12, y0 + 1.0, -21, 1.8, 0.1, 1.2, (240, 240, 230))
    k.deco(-9.5, y0, -21, 0.9, 0.9, 0.9, (40, 90, 170))

    # ---- iglesia y atrio
    piedra = (214, 196, 160)
    k.plano(-16, 18, 16, 37, y0 + 0.02, (176, 164, 140))
    for (a, b, c, d, hue) in ((-15.5, 18.5, 16.5, 18.5, [(0.5, 4.0)]), (-15.5, 18.5, -15.5, 36.5, [(27.5, 2.0)]),
                              (16.5, 18.5, 16.5, 36.5, [(27.5, 2.0)])):
        k.barda(a, b, c, d, 1.5, piedra, 0.4, huecos=hue, y=y0)
    for gx in (-1.5, 2.5):
        k.caja(gx, y0, 18.5, 0.7, 2.6, 0.7, piedra)
        k.deco(gx, y0 + 2.6, 18.5, 0.9, 0.3, 0.9, (190, 170, 130))
    _cruz(k, 0.5, 26, y0 + 1.0, 2.0, (200, 186, 150))
    k.caja(0.5, y0, 26, 1.4, 1.0, 1.4, piedra)
    for x, z in ((-11, 23), (11, 23), (-11, 32), (11, 32)):
        k.arbol(x, z, y0, k.rng.uniform(6, 8), verdes=((54, 96, 48), (62, 104, 52)))
    fachada = (232, 214, 176)
    k.muro(-6.5, 38.5, 7.5, 38.5, 8.0, fachada, 0.6, y=y0, puertas=[(5.5, 3.0)], alto_puerta=4.2)
    k.muro(-6.5, 62.5, 7.5, 62.5, 8.0, fachada, 0.6, y=y0)
    k.muro(-6.5, 38.5, -6.5, 62.5, 8.0, fachada, 0.6, y=y0, ventanas=())
    k.muro(7.5, 38.5, 7.5, 62.5, 8.0, fachada, 0.6, y=y0, puertas=[(17.2, 1.6)], alto_puerta=2.6)
    k.losa(-6.9, 38.1, 7.9, 62.9, y0 + 8.0, 0.4, (200, 184, 150))
    k.deco(0.5, y0 + 8.4, 50.5, 9.0, 0.6, 24.4, (226, 206, 170))
    k.deco(0.5, y0 + 9.0, 50.5, 5.0, 0.5, 24.2, (226, 206, 170))
    # remate de la fachada (espadana) y portada
    k.deco(0.5, y0 + 8.0, 38.5, 10, 2.2, 0.6, fachada)
    k.deco(0.5, y0 + 10.2, 38.5, 5.4, 1.6, 0.6, fachada)
    k.deco(0.5, y0 + 11.8, 38.5, 2.0, 1.0, 0.6, fachada)
    _cruz(k, 0.5, 38.5, y0 + 12.8, 1.4, (60, 52, 40))
    for sx in (-2.3, 3.3):
        k.deco(sx, y0, 37.95, 0.6, 5.4, 0.3, (200, 170, 120))
    k.deco(0.5, y0 + 4.8, 37.95, 5.2, 0.6, 0.3, (200, 170, 120))
    k.deco(0.5, y0 + 5.8, 37.9, 1.4, 1.4, 0.2, (120, 90, 60))
    for zz in (43.5, 49.5, 55.5):
        for xx in (-6.83, 7.83):
            k.deco(xx, y0 + 4.8, zz, 0.1, 1.8, 1.0, (70, 90, 120))
    # campanario
    k.caja(-10, y0, 39, 4.4, 9.0, 4.4, fachada)
    k.caja(-10, y0 + 9.0, 39, 3.4, 3.2, 3.4, fachada)
    for ox, oz, sx, sz in ((0, -1.72, 1.4, 0.06), (0, 1.72, 1.4, 0.06), (-1.72, 0, 0.06, 1.4), (1.72, 0, 0.06, 1.4)):
        k.deco(-10 + ox, y0 + 9.6, 39 + oz, sx, 1.8, sz, (40, 34, 30))
    k.deco(-10, y0 + 9.8, 37.25, 0.7, 0.7, 0.3, (196, 160, 60))
    k.deco(-10, y0 + 12.2, 39, 3.8, 0.3, 3.8, (200, 184, 150))
    k.deco(-10, y0 + 12.5, 39, 2.4, 1.2, 2.4, (226, 206, 170))
    k.deco(-10, y0 + 13.7, 39, 1.2, 0.8, 1.2, (226, 206, 170))
    _cruz(k, -10, 39, y0 + 14.5, 1.2, (60, 52, 40))
    # interior: bancas, altar, velas
    for zz in np.arange(42.0, 55.0, 1.6):
        for xx in (-3.5, 4.5):
            k.caja(xx, y0, zz, 3.6, 0.45, 0.5, (110, 74, 46))
            k.deco(xx, y0 + 0.45, zz + 0.25, 3.6, 0.5, 0.08, (110, 74, 46))
    k.plano(-6.2, 38.8, 7.2, 62.2, y0 + 0.02, (176, 160, 136))
    k.deco(0.5, y0 + 0.02, 50, 2.2, 0.02, 22, (150, 40, 40), var=0.0)
    for zz in (43.5, 49.5, 55.5):
        for xx in (-6.17, 7.17):
            k.deco(xx, y0 + 4.8, zz, 0.05, 1.8, 1.0, (120, 150, 190), emis=0.25)
    k.caja(0.5, y0, 58.6, 3.4, 1.0, 1.2, (230, 226, 210))
    k.deco(0.5, y0 + 0.4, 61.5, 6.0, 5.6, 0.3, (200, 160, 60))
    k.deco(0.5, y0 + 2.4, 61.3, 1.4, 2.2, 0.2, (60, 80, 140))
    k.deco(0.5, y0 + 3.3, 61.2, 0.6, 0.6, 0.15, (230, 210, 180))
    for i in range(9):
        k.deco(-1.0 + i * 0.38, y0 + 1.0, 58.4 + (i % 2) * 0.3, 0.07, 0.3, 0.07, (250, 240, 200), emis=1.0, var=0.0)
    for xx in (-5.5, 6.5):
        k.deco(xx, y0, 60, 0.7, 0.8, 0.7, (230, 120, 30))
    k.luz(0.5, y0 + 2.0, 58.0, 9.0, (1.3, 0.9, 0.5))
    k.luz(0.5, y0 + 4.0, 45.0, 10.0, (1.0, 0.8, 0.55))
    _foco_pared(k, 0.5, y0 + 4.7, 37.7, PI, 12.0)
    _farol(k, -6, 20.5, y0)
    _farol(k, 7, 20.5, y0)

    # ---- palacio municipal (entrable, con portal)
    yp = alt(34, 1)
    crema = (238, 222, 186)
    k.casa(24.5, -8.5, 44.5, 11.5, 4.2, crema, "o", entrable=True, y=yp, techo=(190, 176, 150), pretil=True,
           piso=(170, 150, 120), divisiones=False)
    k.muro(34.5, -8.5, 34.5, 11.5, 4.2, (244, 232, 204), 0.15, y=yp, puertas=[(5.25, 1.5), (14.25, 1.5)])
    k.plano(20.6, -9, 24, 11, yp + 0.03, (186, 160, 130))
    for zz in (-8.5, -5, -1.2, 4.2, 7.5, 10.5):
        k.caja(21.2, yp, zz, 0.45, 4.2, 0.45, crema)
    k.deco(22.6, yp + 4.2, 1, 3.4, 0.35, 20.6, (200, 186, 156))
    k.deco(21.0, yp + 3.7, 1, 0.08, 0.5, 20.4, (176, 60, 50))
    _letrero(k, "PALACIO MUNICIPAL", 20.9, yp + 4.75, 1.0, -PI / 2, paso=0.1, col=(60, 50, 40), fondo=(238, 222, 186))
    _letrero(k, "SAN ISIDRO DEL CERRO", 24.3, yp + 2.6, 6.8, -PI / 2, paso=0.05, col=(60, 50, 40))
    k.deco(24.35, yp + 3.0, -5.5, 0.06, 0.9, 0.9, (240, 240, 236))
    k.deco(24.3, yp + 3.42, -5.5, 0.05, 0.1, 0.1, (30, 30, 30))
    _poste_bandera(k, 18.5, -11.5, yp, 8.0, yaw=-PI / 2)
    for zz in (-4.0, 6.0):
        _lampara(k, 22.6, yp + 3.95, zz, 10.0)
    # oficinas: escritorios y archiveros
    for zz in (-6.0, 8.0):
        k.caja(27.5, yp, zz, 1.4, 0.75, 0.7, (120, 88, 60))
        k.caja(29.5, yp, zz + (1.6 if zz < 0 else -1.6), 0.5, 1.3, 0.5, (90, 96, 100))
    k.caja(41.5, yp, -7.0, 2.0, 0.75, 0.9, (110, 80, 54))
    k.luz(30, yp + 3.5, 1.5, 8.0, (1.0, 0.95, 0.8))
    k.luz(39, yp + 3.5, 1.5, 8.0, (1.0, 0.95, 0.8))

    # ---- mercado
    ym = alt(*MERCADO)
    k.plano(-14, -44, 18, -19, ym + 0.02, (174, 150, 118))
    lonas = [(200, 50, 60), (40, 120, 180), (230, 170, 40), (60, 150, 80), (220, 100, 160), (240, 120, 40)]
    merc = [(230, 70, 40), (240, 180, 40), (110, 160, 60), (200, 40, 60), (240, 230, 200), (130, 70, 40)]
    for zz, yaw in ((-24.5, 0.0), (-38.5, PI)):
        for xx in np.arange(-9.0, 16.0, 4.6):
            _puesto(k, float(xx), zz, ym, yaw, k.rng.choice(lonas), merc)
    for xx in (-10.0, 3.0, 14.0):
        k.deco(xx, ym, -31.5, 0.12, 3.2, 0.12, (80, 60, 44))
        _lampara(k, xx, ym + 3.1, -31.5, 11.0)
    k.deco(2.0, ym + 3.15, -31.5, 24, 0.03, 0.03, (40, 40, 40))
    for x, z in ((-12, -29), (-6, -34), (9, -28), (15, -34), (5, -35.5)):
        k.caja(x, ym, z, 0.9, 0.6, 0.6, (150, 116, 70), yaw=k.rng.uniform(0, 1))
        k.deco(x, ym + 0.6, z, 0.7, 0.25, 0.5, k.rng.choice(merc))
    k.pickup(17, -46.5, PI / 2, (190, 190, 180), y=alt(17, -46.5))

    # ---- escuela
    ye = alt(*ESCUELA)
    barda_esc = (230, 226, 210)
    k.barda(-57.5, -9.5, -16.5, -9.5, 1.8, barda_esc, 0.3, huecos=[(-37.5, 4.0)], y=ye)
    k.barda(-57.5, -47.5, -16.5, -47.5, 1.8, barda_esc, 0.3, y=ye)
    k.barda(-57.5, -47.5, -57.5, -9.5, 1.8, barda_esc, 0.3, y=ye)
    k.barda(-16.5, -47.5, -16.5, -9.5, 1.8, barda_esc, 0.3, huecos=[(-29.5, 3.0)], y=ye)
    for x in (-55.5, -51.5, -23.5, -19.5):
        k.deco(x, ye + 0.6, -9.32, 2.0, 0.9, 0.04, (40, 110, 60))
    _letrero(k, "ESCUELA PRIMARIA RURAL", -37.5, ye + 2.25, -9.25, 0.0, paso=0.08, col=(40, 70, 130),
             fondo=(236, 232, 220))
    for gx in (-40.0, -35.0):
        k.caja(gx, ye, -9.5, 0.5, 2.6, 0.5, barda_esc)
    aulas = [(-55.5, -46.5), (-45.5, -36.5), (-35.5, -26.5)]
    for xa, xb in aulas:
        _casa_adobe(k, xa, -45.5, xb, -37.5, "n", ye, (236, 230, 200), teja=(150, 150, 146), entrable=True,
                    zoclo=(40, 110, 60), luz=True, divisiones=False)
        for dx in (2.2, 5.2):
            for dz in (-43.0, -40.6):
                k.caja(xa + dx, ye, dz, 1.2, 0.7, 0.55, (150, 110, 70))
        k.deco(xa + 4.5, ye + 1.2, -45.33, 3.0, 1.2, 0.05, (40, 60, 50))
    _casa_adobe(k, -25.5, -23.5, -18.5, -16.5, "o", ye, (236, 230, 200), teja=(150, 150, 146), entrable=True,
                zoclo=(40, 110, 60))
    k.plano(-52, -34, -30, -20, ye + 0.03, (150, 150, 146))
    for x in (-52, -30):
        k.deco(x, ye + 0.04, -27, 0.1, 0.01, 14, (240, 240, 240))
    k.deco(-41, ye + 0.04, -27, 0.1, 0.01, 14, (240, 240, 240))
    for x, s in ((-51.5, 1), (-30.5, -1)):
        k.caja(x - s * 0.4, ye, -27, 0.15, 3.0, 0.15, (90, 90, 96))
        k.deco(x, ye + 3.0, -27, 0.08, 1.0, 1.6, (240, 240, 240))
    _poste_bandera(k, -55, -14, ye, 7.0)
    _farol(k, -34, -14, ye)
    _farol(k, -48, -30, ye)

    # ---- casa de la familia (orilla oriente)
    yf = alt(*FAMILIA)
    adobe = (196, 160, 122)
    for (a, b, c, d, hu) in ((82.5, -50.5, 99.5, -50.5, ()), (82.5, -50.5, 82.5, -27.5, ()),
                             (99.5, -50.5, 99.5, -27.5, ()), (82.5, -27.5, 99.5, -27.5, [(90.5, 3.0)])):
        k.barda(a, b, c, d, 1.1, adobe, 0.4, huecos=hu, y=yf)
    k.deco(86.0, yf + 1.1, -27.5, 6.8, 0.12, 0.5, (150, 70, 48))
    k.deco(95.75, yf + 1.1, -27.5, 7.5, 0.12, 0.5, (150, 70, 48))
    fx, fz, _ = _casa_adobe(k, 85.5, -48.5, 96.5, -41.5, "n", yf, (226, 204, 170), teja=(160, 76, 50), entrable=True,
                            luz=True, zoclo=(60, 90, 140))
    k.plano(84, -40.5, 98, -28, yf + 0.02, (170, 140, 104))
    # telar de cintura: poste, urdimbre de colores y petate
    k.caja(85.0, yf, -31.0, 0.22, 1.8, 0.22, (96, 70, 46))
    for i, c in enumerate([(200, 40, 50), (240, 200, 60), (40, 110, 160), (230, 230, 220), (200, 40, 50),
                           (60, 140, 70), (240, 120, 40)]):
        k.deco(85.7 + i * 0.22, yf + 0.9 - i * 0.07, -31.0, 0.22, 0.04, 0.7, c, var=0.0)
    k.deco(87.4, yf + 0.42, -31.0, 0.08, 0.08, 0.9, (110, 80, 50))
    k.deco(87.9, yf, -31.0, 1.6, 0.03, 1.4, (200, 176, 120))
    k.deco(88.3, yf, -31.0, 0.5, 0.35, 0.4, (120, 50, 40))
    # cuescomate (troje de maiz) de varas sobre zancos
    cx_, cz_ = 96.0, -31.0
    for ox in (-0.9, 0.9):
        for oz in (-0.9, 0.9):
            k.caja(cx_ + ox, yf, cz_ + oz, 0.14, 0.8, 0.14, (90, 66, 44))
    k.caja(cx_, yf + 0.5, cz_, 2.0, 0.15, 2.0, (110, 80, 52))
    for i in range(6):
        t = -0.85 + i * 0.34
        k.deco(cx_ + t, yf + 0.65, cz_ - 0.95, 0.12, 1.6, 0.06, (140, 104, 64))
        k.deco(cx_ + t, yf + 0.65, cz_ + 0.95, 0.12, 1.6, 0.06, (140, 104, 64))
        k.deco(cx_ - 0.95, yf + 0.65, cz_ + t, 0.06, 1.6, 0.12, (140, 104, 64))
        k.deco(cx_ + 0.95, yf + 0.65, cz_ + t, 0.06, 1.6, 0.12, (140, 104, 64))
    k.deco(cx_, yf + 0.7, cz_, 1.7, 1.3, 1.7, (226, 186, 70))
    k.deco(cx_, yf + 2.25, cz_, 2.6, 0.3, 2.6, (186, 160, 96))
    k.deco(cx_, yf + 2.55, cz_, 1.4, 0.4, 1.4, (186, 160, 96))
    k.caja(cx_, yf, cz_, 1.9, 0.5, 1.9, (90, 66, 44), solida=True)
    # fogon y comal bajo un tejaban
    for ox, oz in ((93, -38.5), (97.5, -38.5)):
        k.caja(ox, yf, oz, 0.14, 2.3, 0.14, (96, 70, 46))
    k.deco(95.2, yf + 2.3, -39.6, 5.4, 0.1, 2.6, (150, 140, 120))
    for i in range(3):
        a = i * 2 * PI / 3
        k.caja(95.2 + math.cos(a) * 0.35, yf, -39.6 + math.sin(a) * 0.35, 0.3, 0.32, 0.3, (80, 76, 70))
    k.deco(95.2, yf + 0.32, -39.6, 0.8, 0.04, 0.8, (40, 38, 36))
    k.fuegos.append(((95.2, yf + 0.1, -39.6), 0.45))
    k.luz(95.2, yf + 0.8, -39.6, 6.0, (1.4, 0.7, 0.3))
    for i in range(4):
        k.deco(93.2 + i * 0.55, yf, -40.2, 0.4, 0.3, 0.4, (150, 70, 40))
    # tendedero, gallinas, maceta de cempasuchil
    k.deco(84.6, yf, -36, 0.1, 1.9, 0.1, (96, 70, 46))
    k.deco(89.4, yf, -36, 0.1, 1.9, 0.1, (96, 70, 46))
    k.deco(87.0, yf + 1.85, -36, 4.8, 0.02, 0.02, (60, 60, 60))
    for i, c in enumerate([(200, 60, 80), (60, 120, 200), (240, 240, 230), (230, 180, 40)]):
        k.deco(85.4 + i * 1.1, yf + 1.2, -36, 0.7, 0.65, 0.03, c)
    for x, z in ((92.5, -30.0), (93.2, -29.4), (88.6, -34.2), (97.6, -35.0)):
        k.deco(x, yf, z, 0.3, 0.3, 0.42, k.rng.choice([(240, 240, 236), (180, 110, 60), (60, 50, 40)]))
        k.deco(x, yf + 0.3, z + 0.18, 0.08, 0.1, 0.1, (200, 40, 40))
    for x in (88.3, 92.7):
        k.deco(x, yf, -40.7, 0.5, 0.45, 0.5, (170, 90, 50))
        k.deco(x, yf + 0.45, -40.7, 0.55, 0.35, 0.55, (240, 150, 30))
    k.caja(86.8, yf, -40.3, 1.6, 0.45, 0.45, (120, 84, 56))
    # altar domestico (dentro, contra el muro del fondo)
    k.caja(88.0, yf, -47.3, 2.0, 0.9, 0.7, (130, 90, 58))
    k.deco(88.0, yf + 0.9, -47.5, 1.4, 0.5, 0.3, (130, 90, 58))
    k.deco(88.0, yf + 1.5, -47.85, 0.6, 0.8, 0.05, (60, 80, 140))
    k.deco(88.0, yf + 1.75, -47.8, 0.3, 0.35, 0.05, (230, 210, 170))
    for i, c in enumerate([(200, 200, 200), (180, 160, 120), (210, 190, 160)]):
        k.deco(87.3 + i * 0.7, yf + 1.4, -47.6, 0.35, 0.45, 0.04, c)
    for i in range(7):
        k.deco(87.2 + i * 0.27, yf + 0.9, -47.0 + (i % 2) * 0.12, 0.06, 0.22, 0.06, (250, 240, 200), emis=1.0, var=0.0)
    for x in (87.1, 88.9):
        k.deco(x, yf + 0.9, -47.25, 0.25, 0.3, 0.25, (240, 140, 20))
    for x in (86.4, 89.6):
        k.deco(x, yf + 2.3, -47.6, 0.9, 0.12, 0.04, (220, 50, 140))
    k.luz(88.0, yf + 1.5, -46.5, 5.0, (1.4, 0.85, 0.45))
    k.caja(94.5, yf, -46.6, 1.9, 0.45, 1.0, (120, 90, 60))
    k.deco(94.5, yf + 0.45, -46.6, 1.8, 0.1, 0.9, (190, 60, 70))
    k.caja(93.0, yf, -42.2, 1.0, 0.75, 0.8, (110, 75, 45))
    # milpa de la familia
    _milpa(k, 103.0, -52.0, 118.0, -26.0, alt, paso=1.2, prob=0.75)
    for zz in (-52.5, -25.5):
        for xx in np.arange(102.5, 119.0, 2.0):
            k.deco(float(xx), alt(xx, zz) - 0.1, zz, 0.1, 1.2, 0.1, (110, 86, 60))

    # ---- panteon
    blanco_p = (226, 222, 210)
    for (a, b, c, d, hu) in ((-57.5, 56.5, -24.5, 56.5, [(-41.5, 3.0)]), (-57.5, 80.5, -24.5, 80.5, ()),
                             (-57.5, 56.5, -57.5, 80.5, ()), (-24.5, 56.5, -24.5, 80.5, ())):
        k.barda(a, b, c, d, 1.6, blanco_p, 0.3, huecos=hu, y=hp)
    _letrero(k, "PANTEON", -41.5, hp + 2.0, 56.25, PI, paso=0.12, col=(60, 50, 40))
    k.deco(-41.5, hp + 1.6, 56.5, 3.8, 1.4, 0.2, blanco_p)
    for gx in (-43.5, -39.5):
        k.caja(gx, hp, 56.5, 0.6, 2.4, 0.6, blanco_p)
    for gz in np.arange(60.0, 78.0, 3.4):
        for gx in np.arange(-55.0, -27.0, 3.2):
            if abs(gx + 41.5) < 2.0:
                continue
            x, z = float(gx + k.rng.uniform(-0.3, 0.3)), float(gz)
            r = k.rng.random()
            if r < 0.12:
                k.caja(x, hp, z + 0.5, 2.0, 2.2, 2.0, k.rng.choice([(200, 190, 170), (160, 180, 200), (220, 200, 210)]))
                _cruz(k, x, z + 0.5, hp + 2.2, 0.8, (90, 80, 70))
                continue
            k.caja(x, hp, z, 0.9, 0.35, 1.9, k.rng.choice([(210, 206, 196), (150, 140, 128), (196, 170, 150)]))
            _cruz(k, x, z - 0.9, hp, k.rng.uniform(0.9, 1.3), k.rng.choice([(235, 235, 230), (90, 140, 200), (70, 60, 50)]))
            if k.rng.random() < 0.75:
                k.deco(x, hp + 0.35, z + 0.2, 0.7, 0.18, 1.2, (240, 140, 20), var=0.1)
                k.deco(x + 0.2, hp + 0.35, z - 0.5, 0.3, 0.25, 0.3, (200, 40, 120))
    k.arbol(-28.5, 77, hp, 8.0, verdes=((60, 84, 52),))
    _cruz(k, -41.5, 78.5, hp, 3.0, (220, 220, 214), solida=True)
    _farol(k, -41.5, 54.0, hp, 3.2, 10.0)

    # ---- el rio y el puente de piedra
    _rio(k, _rio_oax, -126.0, 130.0, alt, ancho=4.6, paso=4.0, evita=((2.6, 9.4),))
    px = PUENTE[0]
    for i in range(4):
        x_ = px - 6 + i * 4
        k.plano(x_ - 2, 3.4, x_ + 2, 8.6, alt(x_, 6) + 0.04, (150, 140, 124))
    for zz in (3.5, 8.5):
        for i in range(3):
            x_ = px - 4.5 + i * 4.5
            k.caja(x_, alt(x_, zz) - 0.1, zz, 4.6, 0.95, 0.4, (160, 150, 130))
        for xx in (px - 7, px + 7):
            k.caja(xx, alt(xx, zz) - 0.1, zz, 0.6, 1.3, 0.6, (150, 140, 120))
    k.deco(px, hb - 3.4, 6, 3.0, 3.2, 5.0, (150, 140, 124))
    for i in range(18):
        z = k.rng.uniform(-90, 120)
        if abs(z - 6) < 10:
            continue
        x = float(_rio_oax(z)) + k.rng.uniform(-3.5, 3.5)
        k.roca(x, z, alt(x, z), k.rng.uniform(0.6, 1.4))
    _farol(k, px - 9, 9.2, hb, 3.4)

    # ---- entrada: parada de autobus y letrero
    ya = alt(-108, 11)
    for x in (-110.5, -106.5):
        k.caja(x, ya, 12.5, 0.12, 2.6, 0.12, (60, 60, 64))
    k.deco(-108.5, ya, 13.6, 4.6, 2.6, 0.1, (60, 120, 170))
    k.deco(-108.5, ya + 2.6, 12.6, 5.0, 0.12, 2.4, (200, 200, 196))
    k.caja(-108.5, ya, 13.1, 3.6, 0.45, 0.5, (150, 92, 60))
    _letrero(k, "SAN ISIDRO", -108.5, ya + 1.5, 13.5, PI, paso=0.08, col=(240, 240, 236))
    _lampara(k, -108.5, ya + 2.45, 12.4, 9.0)
    yl = alt(-98, 1)
    for x in (-100, -96):
        k.caja(x, yl - 0.3, 0.5, 0.14, 2.6, 0.14, (90, 70, 50))
    k.deco(-98, yl + 1.6, 0.5, 4.6, 1.0, 0.08, (40, 110, 60))
    _letrero(k, "SAN ISIDRO DEL CERRO", -98, yl + 1.78, 0.4, PI, paso=0.05, col=(240, 240, 236))
    k.deco(-121, alt(-121, 13) - 0.2, 13, 0.1, 1.5, 0.1, (90, 70, 50))
    for i in range(6):
        x = -126 + i * 7
        k.deco(x, alt(x, -0.5) - 0.2, -0.5, 0.12, 1.2, 0.12, (110, 86, 60))
    k.sedan(-117, 12.5, PI / 2 + 0.1, (140, 40, 40), y=alt(-117, 12.5), quemado=False)

    # ---- cerro de la cruz
    yc = alt(*CERRO)
    k.caja(CERRO[0], yc - 0.3, CERRO[1] + 3, 0.6, 8.3, 0.6, (240, 240, 236))
    k.caja(CERRO[0], yc + 5.4, CERRO[1] + 3, 3.6, 0.55, 0.55, (240, 240, 236))
    k.caja(CERRO[0], yc - 0.2, CERRO[1] + 3, 2.0, 0.6, 2.0, (140, 130, 116))
    for i in range(8):
        a = i * PI / 4
        k.roca(CERRO[0] + math.cos(a) * 6.5, CERRO[1] + math.sin(a) * 6.5,
               alt(CERRO[0] + math.cos(a) * 6.5, CERRO[1] + math.sin(a) * 6.5), k.rng.uniform(0.6, 1.2))
    for i in range(5):
        k.deco(CERRO[0] - 0.8 + i * 0.4, yc + 0.3, CERRO[1] + 1.8, 0.06, 0.25, 0.06, (250, 240, 200), emis=1.0, var=0.0)
    k.deco(CERRO[0] + 0.6, yc + 0.3, CERRO[1] + 2.0, 0.4, 0.3, 0.4, (240, 140, 20))
    k.luz(CERRO[0], yc + 1.0, CERRO[1] + 2.0, 5.0, (1.3, 0.8, 0.45))
    k.deco(CERRO[0] - 2, yc + 6.6, CERRO[1] + 3, 0.04, 0.04, 0.04, (0, 0, 0))

    # ---- mirador de la barranca
    yb = alt(*BARRANCA)
    for i in range(9):
        x = BARRANCA[0] - 8 + i * 2
        k.deco(x, alt(x, -104.5) - 0.2, -104.5, 0.14, 1.2, 0.14, (100, 76, 52))
    k.deco(BARRANCA[0], yb + 0.9, -104.5, 16, 0.1, 0.08, (100, 76, 52))
    k.caja(BARRANCA[0] + 6, yb, -99.0, 1.2, 1.6, 0.8, (226, 222, 210))
    k.deco(BARRANCA[0] + 6, yb + 0.6, -99.42, 0.6, 0.8, 0.05, (60, 80, 140))
    k.deco(BARRANCA[0] + 6, yb + 0.5, -99.5, 0.06, 0.2, 0.06, (250, 240, 200), emis=1.0, var=0.0)
    k.caja(BARRANCA[0] - 4, yb, -100.5, 1.8, 0.45, 0.5, (130, 120, 104))
    for i in range(30):
        x = k.rng.uniform(-125, 125)
        z = k.rng.uniform(-128, -108)
        k.roca(x, z, alt(x, z), k.rng.uniform(1.0, 3.0))

    # ---- milpas en terrazas
    pend = _plano_pend(alt, 0.3)

    def en_milpa(x, z):
        return math.hypot(x - MILPA[0], z - MILPA[1]) < 21 and pend(x, z) and \
            float(_dist_segs(np.array([x]), np.array([z]), segs)[0][0]) > 3.2
    _milpa(k, MILPA[0] - 21, MILPA[1] - 21, MILPA[0] + 21, MILPA[1] + 21, alt, paso=1.25, prob=0.7, pendiente=en_milpa)
    k.cabana(MILPA[0] + 18, MILPA[1] - 16, 4, 4, "o", alt(MILPA[0] + 18, MILPA[1] - 16))
    _arbusto(k, MILPA[0] - 22, MILPA[1] + 5, alt(MILPA[0] - 22, MILPA[1] + 5))

    # ---- vegetacion: pinos y encinos en los cerros, magueyes y nopales
    pts = rng.uniform(-128, 128, (5000, 2))
    px_, pz_ = pts[:, 0], pts[:, 1]
    ok = (_dist_segs(px_, pz_, segs)[0] > 6) & (np.abs(px_ - _rio_oax(pz_)) > 7)
    ok &= ~((px_ > -62) & (px_ < 64) & (pz_ > -50) & (pz_ < 40))
    ok &= np.hypot(px_ - MILPA[0], pz_ - MILPA[1]) > 25
    ok &= np.hypot(px_ - CERRO[0], pz_ - CERRO[1]) > 10
    ok &= np.hypot(px_ - BARRANCA[0], pz_ - BARRANCA[1]) > 12
    for a, b, c, d in reservado[:9] + [(c[0], c[1], c[2], c[3]) for c in casas] + [(100, 120, -54, -24)]:
        ok &= ~((px_ > a - 3) & (px_ < b + 3) & (pz_ > c - 3) & (pz_ < d + 3))
    pts = pts[ok]
    for x, z in pts[:520]:
        x, z = float(x), float(z)
        y = alt(x, z)
        if y > hc + 8 or k.rng.random() < 0.4:
            k.pino(x, z, y, k.rng.uniform(7, 12))
        else:
            k.arbol(x, z, y, k.rng.uniform(5, 8), verdes=((70, 96, 50), (84, 106, 56), (62, 88, 46)))
    for x, z in pts[520:600]:
        _maguey(k, float(x), float(z), alt(x, z), k.rng.uniform(0.7, 1.1))
    for x, z in pts[600:660]:
        k.nopal(float(x), float(z), alt(x, z))
    for x, z in pts[660:760]:
        k.roca(float(x), float(z), alt(x, z), float(rng.uniform(0.6, 2.0)))
    # algunos arboles dentro del pueblo
    for x, z in ((-22, -6), (22, 20), (-52, 20), (44, -30), (-44, 40), (60, 10), (-6, -52), (30, -40)):
        if not _choca([c[:4] for c in casas], x - 1, x + 1, z - 1, z + 1, 1.5):
            k.arbol(x, z, alt(x, z), k.rng.uniform(5.5, 7.5))
    # postes de luz en las calles
    for x, z in ((-40, 9.5), (-60, 9.5), (-85, 9.5), (2, -48), (4, -70), (4.5, -90), (40, -20), (65, -25),
                 (-25, 30), (-38, 48), (30, 30), (55, 48)):
        k.poste(x, z, y=alt(x, z), altura=5.5, brazo=0.9, dir_brazo=k.rng.uniform(0, 6))

    puntos = [dict(clave="entrada", nombre="Entrada del pueblo", x=ENTRADA[0], z=ENTRADA[1], radio=14),
              dict(clave="casa_familia", nombre="Casa de la familia", x=FAMILIA[0], z=FAMILIA[1], radio=10),
              dict(clave="iglesia", nombre="Templo de San Isidro", x=IGLESIA[0], z=IGLESIA[1], radio=12),
              dict(clave="plaza", nombre="Plaza principal", x=PLAZA[0] + 0.5, z=PLAZA[1] - 3.5, radio=12),
              dict(clave="palacio", nombre="Palacio municipal", x=PALACIO[0], z=PALACIO[1], radio=11),
              dict(clave="mercado", nombre="Mercado", x=MERCADO[0], z=MERCADO[1], radio=11),
              dict(clave="escuela", nombre="Escuela primaria", x=ESCUELA[0], z=ESCUELA[1], radio=13),
              dict(clave="panteon", nombre="Panteon", x=PANTEON[0], z=PANTEON[1], radio=13),
              dict(clave="puente", nombre="Puente de piedra", x=PUENTE[0] + 0.5, z=6.5, radio=10),
              dict(clave="milpa", nombre="Milpas en terrazas", x=MILPA[0], z=MILPA[1], radio=16),
              dict(clave="cerro_cruz", nombre="Cerro de la Cruz", x=CERRO[0], z=CERRO[1] - 2, radio=10),
              dict(clave="barranca_sur", nombre="Mirador de la barranca", x=BARRANCA[0], z=BARRANCA[1], radio=10)]
    for p in puntos:
        p.update(dueno=None, base=False)
    yaw_m = PI / 2
    militares = [(ENTRADA[0] + dx, ENTRADA[1] + dz, yaw_m) for dx in (-6, -3, 0, 3) for dz in (-2.5, -0.5, 1.5, 3.5)]
    narcos = [(0.5, -6.5, PI, "guardian", None), (8.5, 8.5, -PI / 2, "rondador", None),
              (-8.5, -10.5, 0.0, "rondador", None), (0.5, 30.5, PI, "guardian", None),
              (0.5, 45.5, PI, "guardian", None), (12.5, 28.5, -PI / 2, "rondador", None),
              (30.5, 1.5, -PI / 2, "guardian", None), (22.6, -6.5, -PI / 2, "guardian", None),
              (1.5, -31.5, 0.0, "rondador", None), (-5.5, -28.5, PI / 2, "guardian", None),
              (-37.5, -29.5, 0.0, "rondador", None), (-40.5, -33.5, 0.0, "guardian", None),
              (-41.5, 66.5, PI, "rondador", None), (-41.5, 59.5, PI, "guardian", None),
              (52.5, 54.5, PI, "rondador", None), (60.5, 46.5, -PI / 2, "guardian", None),
              (82.0, 92.0, PI, "guardian", None), (4.5, -98.5, 0.0, "rondador", None),
              (90.5, -33.5, PI, "guardian", None), (-58.5, 3.5, -PI / 2, "guardian", None),
              (40.5, -18.5, -PI / 2, "rondador", None), (-22.5, 28.5, PI, "rondador", None),
              (4.5, -70.5, 0.0, "rondador", None), (70.5, -23.5, -PI / 2, "rondador", None)]
    vehiculos = [("humvee", -118.0, 0.0, PI / 2, 0), ("humvee", -126.0, 0.0, PI / 2, 0),
                 ("tecnica", 8.0, -52.0, 0.0, 1), ("suv", 52.5, -16.5, -PI / 2, 1)]
    campana = dict(lugar="Mixteca Alta, Oaxaca", pueblo="San Isidro del Cerro")
    return Nivel(
        nombre="San Isidro del Cerro",
        descripcion="Mañana. Un pueblo mixteco de adobe y teja entre cerros, milpas en terrazas y una barranca al sur.",
        cajas=k.cajas, limites=(-L, L, -L, L), terreno=ter, color_terreno=color,
        militares=militares, narcos=narcos,
        cielo=(0.66, 0.76, 0.88), niebla_dens=0.0035,
        sol_dir=_norm((-0.7, -0.5, 0.35)), sol_color=(1.22, 1.06, 0.88), ambiente=(0.42, 0.45, 0.52),
        suelo_color=(0.45, 0.4, 0.28), vista=120.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.0,
        hora=(8, 20, 0), gps="N 17°16'40\"  W 97°41'12\"", sonido="viento",
        centro=(0.0, 0.0), orbita=(70.0, 38.0), grano=0.04, puntos=puntos, vehiculos=vehiculos, campana=campana)


def _altura_t(H, x0, z0, celda, x, z):
    return Terreno(x0, z0, celda, H).altura(x, z)


# ====================================================================== 2. Centro de Adiestramiento Militar
def _malla_cerco(k, x1, z1, x2, z2, huecos=(), alto=2.4):
    """Cerco perimetral de malla con postes y alambre de puas (sobre lineas x.5)."""
    k.barda(x1, z1, x2, z2, alto, (150, 156, 156), 0.12, huecos=huecos, tramo=11.0)
    horiz = abs(z2 - z1) < 1e-6
    a, b = (min(x1, x2), max(x1, x2)) if horiz else (min(z1, z2), max(z1, z2))
    t = a
    while t <= b:
        if not any(abs(t - c) < w / 2 for c, w in huecos):
            x, z = (t, z1) if horiz else (x1, t)
            k.deco(x, 0, z, 0.14, alto + 0.5, 0.14, (90, 92, 94))
        t += 4.0
    L = b - a
    if horiz:
        k.deco((a + b) / 2, alto + 0.3, z1, L, 0.05, 0.05, (60, 60, 60), var=0.0)
        k.deco((a + b) / 2, alto + 0.5, z1, L, 0.05, 0.05, (60, 60, 60), var=0.0)
    else:
        k.deco(x1, alto + 0.3, (a + b) / 2, 0.05, 0.05, L, (60, 60, 60), var=0.0)
        k.deco(x1, alto + 0.5, (a + b) / 2, 0.05, 0.05, L, (60, 60, 60), var=0.0)


def _arco_control(k, x, z, yaw, numero, col=(230, 60, 40)):
    """Arco de control de la pista de obstaculos con su numero."""
    rx, rz = math.cos(yaw), -math.sin(yaw)
    for lado in (-1, 1):
        k.deco(x + rx * lado * 1.9, 0, z + rz * lado * 1.9, 0.18, 3.2, 0.18, (230, 230, 226))
    k.deco(x, 3.1, z, 4.0, 0.25, 0.18, col, yaw=yaw)
    k.deco(x + rx * 1.9, 3.3, z + rz * 1.9, 0.04, 0.04, 0.04, col)
    k.deco(x + rx * 2.4, 2.6, z + rz * 2.4, 0.9, 0.6, 0.04, col, yaw=yaw)
    _letrero(k, str(numero), x, 3.45, z, yaw, paso=0.14, col=(250, 250, 250), fondo=col, sep=0.06)
    _letrero(k, str(numero), x, 3.45, z, yaw + PI, paso=0.14, col=(250, 250, 250), sep=0.06)


def nivel_cuartel():
    k = Constructor(202)
    XA, XB, ZA, ZB = -150.0, 150.0, -120.0, 120.0
    X, Z = _rejilla(-162, -132, 162, 132, 3.0)
    PUERTA, PLAZA, DORM, COMEDOR = (0.5, -104.5), (0.5, -55.5), (-75.5, -70.5), (62.5, -60.5)
    ARMERIA, LINEA, GRANADAS = (60.5, -26.5), (-115.5, 26.5), (-60.5, 66.5)
    P_INI, P_FIN, ALDEA, HELI = (5.5, 40.5), (60.5, 105.5), (110.5, 45.5), (-110.5, -92.5)
    TORRE, MOTOR = (-112.5, -16.5), (100.5, -72.5)
    LANES = [-128.0, -123.0, -118.0, -113.0, -108.0, -103.0]
    Z_LINEA = 30.0
    # terreno plano con bordos de tierra detras del campo de tiro y del de granadas
    H = np.zeros_like(X)
    H += 6.0 * (1 - _suave(np.maximum(np.maximum(-138 - X, X + 92), np.maximum(92 - Z, Z - 104)).clip(0) / 8))
    for xb in (-140.0, -90.0):
        H = np.maximum(H, 3.0 * (1 - _suave(np.maximum(np.abs(X - xb) - 1.5, np.maximum(36 - Z, Z - 96)).clip(0) / 5)))
    H = np.maximum(H, 3.5 * (1 - _suave(np.maximum(np.abs(X + 60) - 22, np.abs(Z - 112) - 3).clip(0) / 5)))
    H += np.clip(np.maximum(np.abs(X) - 150, np.abs(Z) - 120), 0, None) * 0.4
    ter = Terreno(-162, -132, 3.0, H)
    alt = ter.altura
    rng = np.random.default_rng(21)
    caminos = [[(0.5, -125), (0.5, -15), (0.5, 28)], [(-135, -15), (140, -15)], [(0.5, -95), (60, -95), (95, -95)],
               [(-60, -15), (-60, 40), (-60, 55)], [(-110, -15), (-110, -80)], [(110, -15), (110, 10)],
               [(-115, -15), (-115, 14)]]
    segs = _segmentos(caminos)

    def color(cx, cz, h, ny):
        pasto = np.array((150, 146, 86)) / 255
        seco = np.array((170, 156, 104)) / 255
        tierra = np.array((166, 132, 92)) / 255
        asfalto = np.array((74, 74, 76)) / 255
        col = pasto * 0.6 + seco * 0.4
        col = np.where((rng.random(len(cx)) < 0.3)[:, None], seco, col)
        polvo = (((cx > -140) & (cx < -90) & (cz > 20) & (cz < 104)) | ((cx > -85) & (cx < -35) & (cz > 55) & (cz < 116))
                 | ((cx > -4) & (cx < 72) & (cz > 32) & (cz < 114)) | ((cx > 80) & (cx < 140) & (cz > 10) & (cz < 80))
                 | ((cx > 74) & (cx < 138) & (cz > -108) & (cz < -60)))
        col = np.where(polvo[:, None], tierra, col)
        col = np.where((h > 0.6)[:, None], tierra * 0.9, col)
        col = np.where((_dist_segs(cx, cz, segs)[0] < 3.6)[:, None], asfalto, col)
        return col * rng.uniform(0.94, 1.05, (len(cx), 1))

    olivo, concreto, crema = (104, 112, 78), (176, 172, 160), (214, 206, 180)
    # ---- cerco perimetral, puerta y torres
    _malla_cerco(k, XA + 2.5, ZA + 2.5, XB - 2.5, ZA + 2.5, huecos=[(0.5, 9.0)])
    _malla_cerco(k, XA + 2.5, ZB - 2.5, XB - 2.5, ZB - 2.5)
    _malla_cerco(k, XA + 2.5, ZA + 2.5, XA + 2.5, ZB - 2.5)
    _malla_cerco(k, XB - 2.5, ZA + 2.5, XB - 2.5, ZB - 2.5)
    torres = []
    for tx, tz in ((-141.5, -111.5), (141.5, -111.5), (-141.5, 111.5), (141.5, 111.5), (-12.5, -111.5), (13.5, -111.5),
                   (-141.5, 0.5), (141.5, 0.5)):
        yt = k.torre(tx, tz, 0.0, 5.0)
        torres.append((tx, tz, yt))
        _lampara(k, tx, yt + 1.9, tz, 16.0, (1.2, 1.15, 1.0))
    for sx in (-5.0, 6.0):
        k.caja(sx, 0, -117.5, 1.0, 6.0, 1.0, crema)
    k.deco(0.5, 6.0, -117.5, 12.0, 1.4, 1.0, crema)
    _letrero(k, "CENTRO DE ADIESTRAMIENTO MILITAR", 0.5, 6.15, -118.0, PI, paso=0.085, col=(40, 60, 40))
    _letrero(k, "CENTRO DE ADIESTRAMIENTO MILITAR", 0.5, 6.15, -117.0, 0.0, paso=0.085, col=(40, 60, 40))
    k.deco(-2.2, 0.9, -112.0, 5.0, 0.12, 0.12, (230, 60, 40), var=0.0)
    k.deco(-4.8, 0, -112.0, 0.4, 1.0, 0.4, (230, 230, 230))
    k.casa(5.5, -113.5, 10.5, -108.5, 2.8, crema, "o", entrable=True, techo=(120, 120, 118), pretil=True,
           divisiones=False)
    _lampara(k, 0.5, 5.6, -116.8, 14.0, (1.2, 1.15, 1.0))
    _foco_pared(k, 5.5, 2.5, -110.5, -PI / 2)
    for x in (-3.0, 4.0):
        for i in range(3):
            k.caja(x, 0, -100 + i * 3.5, 0.9, 0.9, 0.9, (240, 240, 236) if i % 2 else (220, 60, 40))

    # ---- plaza de armas
    k.plano(-34.5, -75.5, 35.5, -35.5, 0.02, (150, 150, 146))
    for i in range(8):
        x = -30.5 + i * 9
        k.deco(x, 0.03, -55.5, 0.15, 0.01, 36, (230, 230, 226), var=0.0)
    k.deco(0.5, 0, -31.5, 14, 0.35, 4.0, concreto)
    k.caja(0.5, 0, -30.5, 14, 0.9, 2.0, concreto)
    k.deco(0.5, 0.9, -30.0, 13, 0.08, 1.4, (120, 40, 40))
    _poste_bandera(k, 0.5, -28.0, 0.0, 14.0, yaw=PI)
    for x in (-8.5, 9.5):
        _poste_bandera(k, x, -28.5, 0.0, 9.0, colores=((40, 80, 50), (40, 80, 50), (40, 80, 50)), yaw=PI)
    _letrero(k, "HONOR LEALTAD VALOR", 0.5, 1.6, -29.4, PI, paso=0.12, col=(200, 170, 60), fondo=(60, 70, 50))
    k.deco(0.5, 1.2, -29.45, 9.0, 1.6, 0.1, (60, 70, 50))
    for x, z in ((-34.5, -75.5), (35.5, -75.5), (-34.5, -35.5), (35.5, -35.5)):
        k.poste(x, z, altura=8.0, brazo=0.8, dir_brazo=math.atan2(-x, -55.5 - z))

    # ---- dormitorios: tres barracas largas
    for xa in (-95.5, -80.5, -65.5):
        xb = xa + 10
        k.casa(xa, -85.5, xb, -55.5, 3.4, (196, 190, 160), "e", entrable=True, techo=(110, 116, 90),
               pretil=False, divisiones=False, piso=(140, 136, 128))
        _tejado(k, xa, -85.5, xb, -55.5, 3.4, (110, 116, 90))
        for zz in np.arange(-83.0, -57.0, 2.6):
            if abs(zz + 70.5) < 1.6 or abs(zz + 64.5) < 1.4:
                continue
            for bx, sgn in ((xa + 1.3, 1), (xb - 1.3, -1)):
                k.caja(bx, 0, zz, 2.0, 1.6, 0.9, (80, 90, 66))
                k.deco(bx, 0.55, zz, 1.9, 0.12, 0.85, (150, 160, 130))
                k.deco(bx, 1.4, zz, 1.9, 0.12, 0.85, (150, 160, 130))
        for zz in (-84.6, -56.4):
            k.caja(xa + 5, 0, zz, 3.0, 1.9, 0.5, (100, 106, 96))
        _foco_pared(k, xb, 2.9, -70.5, PI / 2)
        k.luz(xa + 5, 2.6, -63.0, 9.0, (1.0, 1.0, 0.92))
        k.luz(xa + 5, 2.6, -78.0, 9.0, (1.0, 1.0, 0.92))
        _letrero(k, "BARRACA " + str(int((xa + 110) // 15)), xb + 0.1, 2.75, -66.5, PI / 2, paso=0.08,
                 col=(240, 240, 230), fondo=(60, 70, 50))
    for z in (-90.0, -50.0):
        for x in (-88.0, -73.0):
            k.arbol(x, z, 0, k.rng.uniform(6, 8))

    # ---- comedor
    k.casa(45.5, -70.5, 79.5, -50.5, 3.6, crema, "o", entrable=True, techo=(130, 130, 126), pretil=True,
           divisiones=False, piso=(170, 166, 156))
    for xx in np.arange(50.0, 70.0, 4.0):
        for zz in (-67.0, -64.0, -57.0, -54.0):
            k.caja(xx + 1.0, 0, zz, 3.2, 0.75, 1.0, (150, 120, 80))
            k.deco(xx + 1.0, 0, zz - 0.85, 3.0, 0.45, 0.35, (110, 90, 60))
            k.deco(xx + 1.0, 0, zz + 0.85, 3.0, 0.45, 0.35, (110, 90, 60))
    k.caja(75.5, 0, -60.5, 1.0, 1.0, 14.0, (190, 190, 192))
    for zz in (-66.0, -62.0, -58.0, -55.0):
        k.deco(75.5, 1.0, zz, 0.7, 0.3, 0.7, (150, 150, 156))
    _letrero(k, "COMEDOR", 45.3, 2.65, -60.5, -PI / 2, paso=0.13, col=(240, 240, 230), fondo=(60, 70, 50))
    for zz in (-66.5, -54.5):
        k.luz(60.0, 3.0, zz, 12.0, (1.0, 1.0, 0.92))
    _foco_pared(k, 45.5, 3.0, -58.0, -PI / 2)
    k.camion(88, -55, 0.0)

    # ---- armeria
    k.casa(50.5, -32.5, 70.5, -20.5, 3.4, (150, 150, 140), "o", entrable=True, techo=(110, 110, 108), pretil=True,
           divisiones=False, puerta_trasera=False, piso=(130, 130, 126))
    for zz in (-31.6, -21.4):
        for xx in np.arange(53.0, 69.0, 2.4):
            k.caja(xx, 0, zz, 2.0, 1.8, 0.5, (70, 76, 60))
            for i in range(4):
                k.deco(xx - 0.6 + i * 0.4, 0.6, zz + (0.3 if zz < -26 else -0.3), 0.08, 1.0, 0.06, (30, 30, 30))
    for xx in (58.0, 64.0):
        k.caja(xx, 0, -26.5 + 2.6, 1.6, 0.9, 0.9, (90, 100, 70))
        k.caja(xx, 0, -26.5 - 2.6, 1.6, 0.9, 0.9, (90, 100, 70))
    _letrero(k, "ARMERIA", 50.3, 2.65, -26.5, -PI / 2, paso=0.12, col=(240, 240, 230), fondo=(120, 40, 30))
    k.luz(60.5, 2.8, -26.5, 10.0, (1.0, 1.0, 0.92))
    _foco_pared(k, 50.5, 3.0, -29.0, -PI / 2)
    for zz in (-35.0, -18.0):
        k.costales(47.0, zz, 0, 3.0, 0.0)

    # ---- comandancia y enfermeria junto a la puerta
    k.casa(-30.5, -100.5, -10.5, -88.5, 3.4, crema, "e", entrable=True, techo=(130, 130, 126), pretil=True,
           divisiones=False)
    k.muro(-20.5, -100.5, -20.5, -88.5, 3.4, (232, 226, 204), 0.15, puertas=[(7.25, 1.5)])
    for x, z in ((-27.0, -97.0), (-25.0, -92.0), (-15.0, -97.0)):
        k.caja(x, 0, z, 1.6, 0.76, 0.8, (120, 90, 60))
    _letrero(k, "COMANDANCIA", -10.3, 2.7, -94.5, PI / 2, paso=0.1, col=(240, 240, 230), fondo=(60, 70, 50))
    k.luz(-20.5, 3.0, -94.5, 10.0, (1.0, 1.0, 0.92))
    k.casa(-30.5, -84.5, -16.5, -76.5, 3.0, (236, 236, 232), "e", entrable=True, techo=(130, 130, 126), pretil=True,
           divisiones=False)
    k.deco(-16.4, 2.4, -80.5, 0.06, 0.8, 0.25, (200, 30, 30))
    k.deco(-16.4, 2.4, -80.5, 0.06, 0.25, 0.8, (200, 30, 30))
    for z in (-82.5, -78.5):
        k.caja(-27.5, 0, z, 2.0, 0.6, 0.9, (220, 220, 220))
    # tinaco elevado
    for sx in (-1.5, 1.5):
        for sz in (-1.5, 1.5):
            k.caja(-40 + sx, 0, -105 + sz, 0.25, 9.0, 0.25, (120, 120, 124))
    k.caja(-40, 9.0, -105, 4.0, 3.5, 4.0, (200, 200, 196))
    k.deco(-40, 12.5, -105, 4.4, 0.3, 4.4, (120, 120, 124))

    # ---- campo de tiro
    k.deco(-115.5, 0, Z_LINEA - 1.0, 32, 0.12, 2.0, concreto)
    for x in np.arange(-130.5, -99.0, 5.0):
        k.deco(x, 0, Z_LINEA, 0.12, 1.0, 1.2, (230, 230, 226))
    for x in (-131.0, -100.0):
        for z in (Z_LINEA - 3.0, Z_LINEA + 0.6):
            k.caja(x, 0, z, 0.2, 3.0, 0.2, (90, 92, 94))
    k.deco(-115.5, 3.0, Z_LINEA - 1.2, 32, 0.12, 4.4, (110, 116, 90))
    for i, x in enumerate(LANES):
        _letrero(k, str(i + 1), x, 3.15, Z_LINEA + 0.95, PI, paso=0.12, col=(240, 240, 230), fondo=(160, 40, 40))
        k.deco(x, 0.12, Z_LINEA - 0.4, 1.2, 0.25, 0.8, (110, 140, 70))
        _lampara(k, x, 2.85, Z_LINEA - 1.2, 9.0, (1.1, 1.05, 0.95))
        for d in (25, 50):
            z = Z_LINEA + d
            k.deco(x, 0, z + 0.9, 1.6, 0.5, 0.5, (130, 104, 72))
    for d, col in ((10, (230, 230, 226)), (25, (230, 200, 40)), (40, (230, 230, 226)), (50, (230, 200, 40))):
        for x in (-132.0, -99.0):
            k.deco(x, 0, Z_LINEA + d, 0.1, 1.4, 0.1, (60, 60, 60))
            _letrero(k, str(d), x, 1.4, Z_LINEA + d, PI, paso=0.1, col=(30, 30, 30), fondo=col)
    for x in (-132.5, -98.5):
        k.deco(x, 0, Z_LINEA + 33, 0.3, 4.0, 0.3, (230, 60, 40))
        k.deco(x, 3.4, Z_LINEA + 33, 0.04, 0.6, 1.0, (230, 60, 40))
    k.casa(-96.5, 20.5, -90.5, 26.5, 3.0, (150, 150, 140), "s", entrable=True, techo=(110, 110, 108), pretil=True,
           divisiones=False)
    _letrero(k, "CONTROL DE TIRO", -93.5, 2.5, 20.25, PI, paso=0.06, col=(240, 240, 230), fondo=(160, 40, 40))
    k.caja(-120, 0, 23.0, 2.4, 0.8, 0.9, (90, 100, 70))
    k.caja(-111, 0, 23.0, 2.4, 0.8, 0.9, (90, 100, 70))
    for x in (-135.0, -96.0):
        k.poste(x, 24.0, altura=8.0, brazo=0.8, dir_brazo=0.0)

    # ---- campo de granadas
    gx, gz = GRANADAS
    k.deco(gx, 0, gz - 3, 40, 0.12, 6, concreto)
    for i in range(4):
        bx = gx - 15 + i * 10
        k.costales(bx - 2.2, gz + 3.5, 0, 1.6, PI / 2)
        k.costales(bx + 2.2, gz + 3.5, 0, 1.6, PI / 2)
        k.caja(bx, 0, gz + 4.6, 4.8, 1.2, 0.6, (150, 135, 95))
        _letrero(k, "F" + str(i + 1), bx, 1.35, gz + 4.25, PI, paso=0.1, col=(240, 240, 230))
    for i in range(14):
        x = gx + k.rng.uniform(-20, 20)
        z = gz + k.rng.uniform(18, 42)
        r = k.rng.uniform(1.2, 2.6)
        k.deco(x, 0.01, z, r * 2, 0.02, r * 2, (70, 60, 48), yaw=k.rng.uniform(0, 1.5))
        k.deco(x, 0.02, z, r, 0.02, r, (44, 40, 36), yaw=k.rng.uniform(0, 1.5))
    k.sedan(gx - 6, gz + 30, 0.7, (80, 80, 70), quemado=True)
    k.pickup(gx + 9, gz + 34, 2.4, (80, 80, 70), quemado=True)
    for x in (gx - 12.0, gx + 2.0, gx + 15.0):
        k.caja(x, 0, gz + 24, 0.6, 1.7, 0.3, (120, 100, 70))
    k.casa(gx - 30.0, gz - 4.0, gx - 24.0, gz + 1.0, 2.4, (120, 124, 110), "e", entrable=True, techo=(90, 96, 80),
           pretil=True, divisiones=False)
    _letrero(k, "PELIGRO", gx, 2.2, gz - 6.6, PI, paso=0.14, col=(240, 240, 230), fondo=(200, 40, 30))
    k.deco(gx, 0, gz - 6.6, 0.12, 2.0, 0.12, (60, 60, 60))
    k.poste(gx - 22, gz - 6, altura=7.0, brazo=0.8)
    k.poste(gx + 22, gz - 6, altura=7.0, brazo=0.8)

    # ---- pista de obstaculos (sin saltos: se rodea, se zigzaguea, se cruza lodo)
    obst = [P_INI, (20.5, 45.5), (35.5, 40.5), (50.5, 47.5), (62.5, 58.5), (50.5, 70.5), (35.5, 75.5),
            (20.5, 85.5), (35.5, 98.5), P_FIN]
    for i, (x, z) in enumerate(obst):
        if i + 1 < len(obst):
            nx_, nz_ = obst[i + 1]
        else:
            nx_, nz_ = x + 1, z
        yaw = math.atan2(nx_ - x, nz_ - z)
        _arco_control(k, x, z, yaw, i + 1 if 0 < i < len(obst) - 1 else ("0" if i == 0 else "F"),
                      col=(40, 140, 60) if i == 0 else ((200, 40, 30) if i == len(obst) - 1 else (230, 160, 30)))
    _letrero(k, "SALIDA", P_INI[0], 4.0, P_INI[1] - 0.1, PI, paso=0.1, col=(40, 140, 60), fondo=(240, 240, 230))
    _letrero(k, "META", P_FIN[0] - 0.1, 4.0, P_FIN[1], -PI / 2, paso=0.12, col=(200, 40, 30), fondo=(240, 240, 230))

    def tramo(a, b, f):
        ax, az = a
        bx, bz = b
        L_ = math.hypot(bx - ax, bz - az)
        ux, uz = (bx - ax) / L_, (bz - az) / L_
        return lambda t, o: (ax + ux * t * L_ - uz * o, az + uz * t * L_ + ux * o)
    # 1-2: slalom de postes
    f = tramo(obst[0], obst[1], None)
    for i in range(1, 7):
        x, z = f(i / 7, 1.2 if i % 2 else -1.2)
        k.caja(x, 0, z, 0.3, 1.5, 0.3, (230, 120, 30) if i % 2 else (240, 240, 236))
    # 2-3: campo de llantas (se pasa entre ellas)
    f = tramo(obst[1], obst[2], None)
    for i in range(2, 13):
        for o in (-1.6, 0.0, 1.6):
            x, z = f(i / 14, o + (0.8 if i % 2 else 0))
            _llanta(k, x, z, 0)
    # 3-4: muros bajos alternados (se rodean)
    f = tramo(obst[2], obst[3], None)
    for i, o in ((0.3, 1.5), (0.55, -1.5), (0.8, 1.5)):
        x, z = f(i, o)
        a = math.atan2(obst[3][0] - obst[2][0], obst[3][1] - obst[2][1])
        k.caja(x, 0, z, 3.4, 1.1, 0.4, (170, 160, 140), yaw=-a + PI / 2 if False else a + PI / 2)
    # 4-5: lodazal
    f = tramo(obst[3], obst[4], None)
    for i in range(3):
        x, z = f(0.25 + i * 0.25, 0)
        k.deco(x, 0.01, z, 4.6, 0.03, 4.6, (84, 64, 44), yaw=0.6)
        k.deco(x + 0.6, 0.02, z - 0.4, 2.2, 0.02, 1.6, (96, 104, 96), yaw=0.2)
    # 5-6: troncos de equilibrio y red (decorados, se pasa por un lado)
    f = tramo(obst[4], obst[5], None)
    for i in range(3):
        x, z = f(0.3 + i * 0.2, 2.0)
        k.deco(x, 0.2, z, 0.3, 0.3, 4.0, (110, 80, 50), yaw=math.atan2(obst[5][0] - obst[4][0], obst[5][1] - obst[4][1]))
    for o in (-2.8, 2.8):
        x, z = f(0.5, o)
        k.caja(x, 0, z, 0.25, 4.0, 0.25, (110, 80, 50))
    x0_, z0_ = f(0.5, -2.8)
    x1_, z1_ = f(0.5, 2.8)
    k.deco((x0_ + x1_) / 2, 3.8, (z0_ + z1_) / 2, abs(x1_ - x0_) + 0.2, 0.12, abs(z1_ - z0_) + 0.2, (110, 80, 50))
    for i in range(5):
        k.deco((x0_ + x1_) / 2, 1.0 + i * 0.6, (z0_ + z1_) / 2, abs(x1_ - x0_) + 0.1, 0.04, abs(z1_ - z0_) + 0.1, (60, 56, 46))
    # 6-7: alambrada baja para arrastrarse (decorada)
    f = tramo(obst[5], obst[6], None)
    for i in range(6):
        for o in (-1.5, 1.5):
            x, z = f(0.15 + i * 0.14, o)
            k.deco(x, 0, z, 0.08, 0.7, 0.08, (70, 70, 70))
    xa_, za_ = f(0.15, 0)
    xb_, zb_ = f(0.85, 0)
    a = math.atan2(xb_ - xa_, zb_ - za_)
    for o in (-1.0, 0.0, 1.0):
        xo, zo = f(0.5, o)
        k.deco(xo, 0.65, zo, 0.03, 0.03, math.hypot(xb_ - xa_, zb_ - za_), (90, 90, 90), yaw=a)
    k.deco((xa_ + xb_) / 2, 0.01, (za_ + zb_) / 2, 3.4, 0.02, math.hypot(xb_ - xa_, zb_ - za_), (110, 86, 60), yaw=a)
    # 7-8: zigzag de costales
    f = tramo(obst[6], obst[7], None)
    a = math.atan2(obst[7][0] - obst[6][0], obst[7][1] - obst[6][1])
    for i, o in ((0.3, -1.3), (0.5, 1.3), (0.7, -1.3)):
        x, z = f(i, o)
        k.costales(x, z, 0, 2.4, a + PI / 2)
    # 8-9: escalera horizontal y llantas colgantes (decoradas)
    f = tramo(obst[7], obst[8], None)
    for i in range(4):
        x, z = f(0.2 + i * 0.2, 2.4)
        k.caja(x, 0, z, 0.2, 2.4, 0.2, (110, 80, 50))
        k.deco(x, 2.0, z, 0.06, 0.06, 0.06, (40, 40, 40))
        k.deco(x, 1.1, z, 0.75, 0.75, 0.25, (26, 26, 26), yaw=a)
    # 9-10: carrera final con banderines
    f = tramo(obst[8], obst[9], None)
    for i in range(1, 8):
        for o in (-2.2, 2.2):
            x, z = f(i / 8, o)
            k.deco(x, 0, z, 0.06, 1.2, 0.06, (60, 60, 60))
            k.deco(x, 1.0, z, 0.35, 0.25, 0.03, (230, 60, 40) if i % 2 else (240, 240, 236))
    k.deco(40.0, 0, 110.0, 6, 2.2, 0.2, (240, 240, 236))
    k.caja(40.0, 0, 111.0, 6.0, 0.6, 1.5, (120, 110, 90))
    for x, z in ((-2, 60), (72, 80), (12, 110), (68, 40)):
        k.poste(x, z, altura=7.0, brazo=0.8, dir_brazo=k.rng.uniform(0, 6))

    # ---- aldea de practica (MOUT): 6 casas de block entrables
    casas_aldea = [(86.5, 20.5, 96.5, 28.5, "n"), (100.5, 20.5, 112.5, 28.5, "n"), (118.5, 20.5, 128.5, 30.5, "n"),
                   (86.5, 58.5, 96.5, 68.5, "s"), (100.5, 60.5, 110.5, 68.5, "s"), (116.5, 58.5, 128.5, 68.5, "s")]
    colores_bloque = [(170, 166, 156), (190, 176, 150), (156, 160, 150), (180, 170, 160), (196, 188, 170), (160, 150, 140)]
    dianas_aldea = []
    for i, (xa, za, xb, zb, fr) in enumerate(casas_aldea):
        col = colores_bloque[i]
        k.casa(xa, za, xb, zb, 2.9, col, fr, entrable=True, techo=tuple(int(c * 0.8) for c in col), pretil=True,
               divisiones=False, piso=(130, 126, 118), muebles=False)
        if zb - za >= 8:
            zm = math.floor((za + zb) / 2) + 0.5
            c = _alin(xa + (xb - xa) * 0.3)
            k.muro(xa, zm, xb, zm, 2.9, tuple(min(255, c_ + 12) for c_ in col), 0.15, puertas=[(c - 0.75 - xa, 1.5)])
            dianas_aldea.append((xb - 1.5, zm + (1.6 if fr == "s" else -1.6), PI if fr == "s" else 0.0))
            dianas_aldea.append((xa + 1.5, zm - (1.6 if fr == "s" else -1.6), 0.0 if fr == "s" else PI))
        else:
            dianas_aldea.append((xb - 1.5, (za + zb) / 2 + (1.5 if fr == "s" else -1.5), 0.0))
        # impactos de bala y grafiti de practica
        fx, fz, yaw = _cara_frente(fr, xa, za, xb, zb)
        for j in range(8):
            u = k.rng.uniform(-(xb - xa) / 2 + 0.5, (xb - xa) / 2 - 0.5)
            k.deco(fx + u, k.rng.uniform(0.6, 2.4), fz + math.cos(yaw) * 0.12, 0.12, 0.12, 0.03, (60, 58, 54))
        _letrero(k, "C" + str(i + 1), fx + 2.6, 2.0, fz, yaw, paso=0.1, col=(200, 40, 30), sep=0.11)
        _foco_pared(k, _alin(fx), 2.45, fz, yaw)
    dianas_aldea = dianas_aldea[:8]
    for x, z, yaw in ((92.0, 44.0, 0.3), (118.0, 40.0, 2.6)):
        k.sedan(x, z, yaw, (120, 120, 116), quemado=True)
    for x, z in ((99.0, 36.0), (124.0, 50.0), (88.0, 50.0), (106.0, 54.0)):
        k.barril(x, z, 0, (90, 96, 64), explosivo=False)
    for x, z, yaw in ((103.0, 41.0, 0.0), (114.0, 49.0, 1.2)):
        k.costales(x, z, 0, 3.0, yaw)
    _letrero(k, "ALDEA DE PRACTICA", 110.5, 2.2, 13.0, PI, paso=0.1, col=(240, 240, 230), fondo=(60, 70, 50))
    for x in (106.0, 115.0):
        k.deco(x, 0, 13.0, 0.14, 2.0, 0.14, (60, 60, 60))
    for x, z in ((92.0, 37.0), (128.0, 37.0), (110.0, 75.0)):
        k.poste(x, z, altura=6.0, brazo=0.8, dir_brazo=k.rng.uniform(0, 6))

    # ---- helipuerto
    _helipuerto(k, HELI[0], HELI[1], 0.0, 10.0)
    k.caja(-96.5, 0, -100.5, 0.12, 6.0, 0.12, (200, 200, 200))
    k.deco(-95.8, 5.4, -100.5, 1.4, 0.45, 0.45, (240, 120, 30))
    k.hangar(-135.5, -108.5, -121.5, -96.5, 5.0, (130, 136, 110), abierto="e")
    for x, z in ((-104.0, -78.0), (-117.0, -78.0)):
        _lampara(k, x, 3.2, z, 12.0)
        k.caja(x, 0, z, 0.15, 3.3, 0.15, (70, 70, 72))

    # ---- torre de salto en paracaidas
    tx, tz = TORRE[0] - 8.0, TORRE[1]
    for sx in (-2.2, 2.2):
        for sz in (-2.2, 2.2):
            k.caja(tx + sx, 0, tz + sz, 0.35, 22.0, 0.35, (150, 154, 156))
    for h in (5.0, 10.0, 15.0, 20.0):
        for ox, oz, sx_, sz_ in ((0, -2.2, 4.6, 0.15), (0, 2.2, 4.6, 0.15), (-2.2, 0, 0.15, 4.6), (2.2, 0, 0.15, 4.6)):
            k.deco(tx + ox, h, tz + oz, sx_, 0.18, sz_, (150, 154, 156))
    k.caja(tx, 22.0, tz, 5.6, 0.3, 5.6, (120, 124, 126))
    for ox, oz, sx_, sz_ in ((0, -2.8, 5.6, 0.08), (0, 2.8, 5.6, 0.08), (-2.8, 0, 0.08, 5.6), (2.8, 0, 0.08, 5.6)):
        k.deco(tx + ox, 22.3, tz + oz, sx_, 1.0, sz_, (230, 200, 40))
    for i in range(22):
        k.deco(tx + 2.5, i, tz, 0.5, 0.06, 0.06, (90, 90, 90))
    k.deco(tx + 6.0, 22.2, tz, 8.0, 0.3, 0.3, (150, 154, 156))
    k.deco(tx + 9.6, 20.6, tz, 0.04, 1.6, 0.04, (40, 40, 40))
    k.deco(tx + 9.6, 19.8, tz, 3.4, 0.8, 3.4, (230, 230, 226))
    k.deco(tx + 9.6, 19.6, tz, 2.6, 0.3, 2.6, (200, 200, 196))
    for ox in (-1.2, 1.2):
        k.deco(tx + 9.6 + ox * 0.5, 17.2, tz, 0.03, 2.6, 0.03, (60, 60, 60))
    k.deco(tx + 9.6, 15.2, tz, 0.45, 0.8, 0.3, (90, 100, 70))
    k.deco(tx + 9.6, 14.6, tz, 0.3, 0.6, 0.25, (70, 76, 56))
    k.plano(TORRE[0] - 1, TORRE[1] - 6, TORRE[0] + 9, TORRE[1] + 6, 0.03, (200, 186, 140))
    _lampara(k, tx, 23.2, tz, 10.0, (1.3, 0.3, 0.2), col=(255, 60, 40))
    _letrero(k, "TORRE DE SALTO", tx, 2.2, tz - 2.5, PI, paso=0.08, col=(240, 240, 230), fondo=(60, 70, 50))
    k.poste(TORRE[0] + 6, TORRE[1] - 8, altura=7.0, brazo=0.8)

    # ---- parque vehicular
    mx, mz = MOTOR
    k.plano(76, -106, 136, -62, 0.02, (120, 120, 116))
    for i in range(4):
        k.deco(85.0 + i * 10 - 4.5, 0.03, -76.0, 0.12, 0.01, 7.0, (230, 230, 226), var=0.0)
    k.hangar(98.5, -104.5, 132.5, -88.5, 5.5, (130, 136, 110), abierto="n")
    k.camion(104, -97, PI)
    k.humvee(115, -98, PI)
    k.humvee(124, -97, PI)
    for x in np.arange(100.0, 131.0, 3.0):
        k.caja(float(x), 0, -103.8, 1.6, 1.0, 0.6, (140, 40, 30) if x % 2 else (90, 96, 100))
    for i in range(6):
        _llanta(k, 80 + (i % 3) * 0.9, -100 + (i // 3) * 0.9, 0)
        _llanta(k, 80 + (i % 3) * 0.9, -100 + (i // 3) * 0.9, 0.32)
    k.caja(80, 0, -66, 1.0, 1.8, 0.8, (200, 40, 30))
    k.caja(83, 0, -66, 1.0, 1.8, 0.8, (200, 40, 30))
    k.deco(81.5, 2.6, -66, 5.0, 0.2, 3.0, (230, 230, 226))
    for x in (79.0, 84.0):
        k.caja(x, 0, -66.0, 0.15, 2.6, 0.15, (80, 80, 80))
    for x, c in ((134.0, (90, 96, 64)), (134.8, (90, 96, 64)), (134.0, (40, 60, 140))):
        k.barril(x, -70, 0, c, explosivo=False)
    _letrero(k, "PARQUE VEHICULAR", 115.5, 4.6, -88.3, 0.0, paso=0.09, col=(240, 240, 230), fondo=(60, 70, 50))
    for x in (90.0, 130.0):
        k.poste(x, -64.0, altura=8.0, brazo=0.8, dir_brazo=PI)

    # ---- arboles, postes en caminos y detalles
    for z in np.arange(-90.0, 20.0, 14.0):
        for x in (-6.0, 7.0):
            if -76 < z < -35 or -118 < z < -100:
                continue
            k.arbol(x, float(z), 0, k.rng.uniform(5.5, 7.5))
    for x in np.arange(-125.0, 140.0, 22.0):
        k.poste(float(x), -11.0, altura=7.0, brazo=1.0, dir_brazo=PI)
    for z in (-90.0, -60.0, -40.0, -5.0, 15.0):
        k.poste(4.5, z, altura=7.0, brazo=1.0, dir_brazo=-PI / 2)
    pts = rng.uniform((-145, -115), (145, 115), (900, 2))
    for x, z in pts:
        x, z = float(x), float(z)
        libre = not (_choca([(-142, -88, 15, 106), (-88, -32, 52, 118), (-6, 74, 30, 116), (78, 140, 8, 82),
                             (-36, 38, -80, -26), (-100, -50, -90, -48), (40, 84, -75, -15), (72, 140, -110, -58),
                             (-136, -90, -112, -70), (-140, -100, -30, 0), (-34, -8, -110, -72), (-10, 16, -118, -96),
                             (-46, -34, -110, -100)], x, x, z, z, 3.0)
                     or float(_dist_segs(np.array([x]), np.array([z]), segs)[0][0]) < 7)
        if libre and len(k.cajas) < 6200:
            if k.rng.random() < 0.55:
                k.arbol(x, z, alt(x, z), k.rng.uniform(5, 8), verdes=((84, 110, 56), (96, 118, 60), (72, 100, 50)))
            elif k.rng.random() < 0.5:
                _arbusto(k, x, z, alt(x, z), 0.8, (110, 120, 64))
            else:
                k.roca(x, z, alt(x, z), k.rng.uniform(0.4, 0.9))

    # ---- datos de campana
    dianas = [(x, Z_LINEA + d, PI) for d in (25, 50) for x in LANES]
    puestos = [(x, Z_LINEA) for x in LANES]
    puntos = [dict(clave="puerta_principal", nombre="Puerta principal", x=PUERTA[0], z=PUERTA[1], radio=12),
              dict(clave="dormitorios", nombre="Dormitorios", x=DORM[0], z=DORM[1], radio=14),
              dict(clave="plaza_armas", nombre="Plaza de armas", x=PLAZA[0], z=PLAZA[1], radio=18),
              dict(clave="comedor", nombre="Comedor", x=COMEDOR[0], z=COMEDOR[1], radio=12),
              dict(clave="armeria", nombre="Armeria", x=ARMERIA[0], z=ARMERIA[1], radio=9),
              dict(clave="linea_tiro", nombre="Linea de tiro", x=LINEA[0], z=LINEA[1], radio=14),
              dict(clave="campo_granadas", nombre="Campo de granadas", x=GRANADAS[0], z=GRANADAS[1], radio=14),
              dict(clave="pista_inicio", nombre="Salida de la pista", x=P_INI[0], z=P_INI[1] - 3.0, radio=8),
              dict(clave="pista_fin", nombre="Meta de la pista", x=P_FIN[0] + 3.0, z=P_FIN[1], radio=8),
              dict(clave="aldea_practica", nombre="Aldea de practica", x=ALDEA[0], z=ALDEA[1], radio=18),
              dict(clave="helipuerto", nombre="Helipuerto", x=HELI[0], z=HELI[1], radio=12),
              dict(clave="torre_salto", nombre="Torre de salto", x=TORRE[0], z=TORRE[1], radio=10),
              dict(clave="motor", nombre="Parque vehicular", x=MOTOR[0], z=MOTOR[1], radio=14)]
    for p in puntos:
        p.update(dueno=None, base=False)
    militares = [(PUERTA[0] + dx, PUERTA[1] + dz, 0.0) for dx in (-4.5, -1.5, 1.5, 4.5) for dz in (-2.0, 0.5, 3.0, 5.5)]
    narcos = [(ALDEA[0] + dx, ALDEA[1] + dz, k.rng.uniform(-PI, PI), "guardian" if i % 2 else "rondador", None)
              for i, (dx, dz) in enumerate(((-14, -10), (0, -8), (14, -10), (-14, 9), (0, 9), (14, 9), (-6, 0), (8, 2)))]
    narcos += [(91.5, 25.5, PI, "guardian", None), (106.5, 25.5, PI, "guardian", None),
               (122.5, 61.5, 0.0, "guardian", None), (91.5, 61.5, 0.0, "guardian", None),
               (P_INI[0] + 6, P_INI[1] + 10, PI, "rondador", None), (40.5, 60.5, PI, "rondador", None),
               (25.5, 95.5, PI, "rondador", None), (GRANADAS[0], GRANADAS[1] + 12, PI, "guardian", None),
               (GRANADAS[0] + 14, GRANADAS[1] + 20, PI, "rondador", None), (LINEA[0], 50.5, PI, "rondador", None),
               (MOTOR[0] - 10, MOTOR[1] + 6, PI, "guardian", None), (MOTOR[0] + 18, MOTOR[1] - 4, PI, "rondador", None),
               (HELI[0] + 12, HELI[1] + 10, PI, "rondador", None), (-75.5, -50.5, PI, "rondador", None),
               (ARMERIA[0] - 14, ARMERIA[1], PI, "guardian", None), (COMEDOR[0] - 22, COMEDOR[1] + 6, PI, "rondador", None)]
    vehiculos = [("humvee", 85.0 + i * 10, -76.0, 0.0, 0) for i in range(4)]
    campana = dict(lugar="Centro de Adiestramiento Militar, Oaxaca", dianas=dianas, dianas_aldea=dianas_aldea,
                   obstaculos=[tuple(o) for o in obst], puestos_tiro=puestos)
    return Nivel(
        nombre="Centro de Adiestramiento Militar",
        descripcion="Mediodía. Barracas, plaza de armas, campo de tiro, pista de obstáculos y una aldea de práctica.",
        cajas=k.cajas, limites=(XA, XB, ZA, ZB), terreno=ter, color_terreno=color,
        militares=militares, narcos=narcos,
        cielo=(0.7, 0.8, 0.92), niebla_dens=0.0028,
        sol_dir=_norm((-0.25, -0.92, 0.2)), sol_color=(1.3, 1.2, 1.02), ambiente=(0.44, 0.46, 0.5),
        suelo_color=(0.5, 0.46, 0.34), vista=130.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.0,
        hora=(12, 40, 0), gps="N 16°48'22\"  W 96°44'05\"", sonido="viento",
        centro=(0.0, -20.0), orbita=(80.0, 45.0), grano=0.035, puntos=puntos, vehiculos=vehiculos, campana=campana)




# ====================================================================== 3. Selva de los Chimalapas
def _rio_selva(z):
    return 25.0 + 22.0 * np.sin(np.asarray(z) * 0.011 + 0.4)


def _choza(k, px, pz, ancho, fondo, lado, y, madera=(120, 88, 58), paja=(150, 128, 76)):
    """Choza de madera con techo de palma (cabana + techo de dos capas)."""
    k.cabana(px, pz, ancho, fondo, lado, y, madera=madera, lamina=paja)
    _tejado(k, px - ancho / 2, pz - fondo / 2, px + ancho / 2, pz + fondo / 2, y + 2.6, paja)


def _lona(k, x, z, y, ancho, fondo, color, alto=2.3, yaw=0.0):
    """Refugio de lona sobre cuatro horcones (no bloquea el paso salvo los postes)."""
    c, s_ = math.cos(yaw), math.sin(yaw)
    for ox, oz in ((-ancho / 2, -fondo / 2), (ancho / 2, -fondo / 2), (-ancho / 2, fondo / 2), (ancho / 2, fondo / 2)):
        k.caja(x + c * ox + s_ * oz, y - 0.2, z - s_ * ox + c * oz, 0.14, alto + 0.2 + (0.4 if oz > 0 else 0), 0.14,
               (100, 76, 52))
    k.deco(x, y + alto + 0.2, z, ancho + 0.6, 0.06, fondo + 0.6, color, yaw=yaw)
    k.deco(x, y + alto + 0.45, z, ancho * 0.25, 0.08, fondo + 0.65, tuple(int(v * 0.85) for v in color), yaw=yaw)


def nivel_selva():
    k = Constructor(303)
    L = 210.0
    x0g, z0g, celda = -224.0, -224.0, 3.5
    X, Z = _rejilla(x0g, z0g, 224, 224, celda)
    FOB, CLARO, COMUN, MILPA = (-150.0, -150.0), (-100.0, -50.0), (-80.0, 90.0), (-145.0, 140.0)
    CAMP, CERRO, RUINAS = (130.0, 120.0), (95.0, 20.0), (-45.0, -150.0)
    PISTA_Z, PISTA_X = -140.0, (55.0, 185.0)
    CUEVA = (175.5, -40.0)
    ZP = 61.25
    PUENTE = (float(_rio_selva(ZP)), ZP)
    VADO = (float(_rio_selva(-80.0)), -80.0)
    POZA = (float(_rio_selva(168.0)), 168.0)

    H = (9 * np.sin(X * 0.013 + 0.7) * np.cos(Z * 0.011 + 0.2) + 5 * np.sin(X * 0.031 + Z * 0.024 + 1.1)
         + 2.0 * np.sin(X * 0.07 + 0.4) * np.cos(Z * 0.065 + 0.9) + 0.6 * np.sin(X * 0.21) * np.cos(Z * 0.19))
    H += 35 * np.exp(-((X - CERRO[0]) ** 2 + (Z - CERRO[1]) ** 2) / (2 * 30 ** 2))
    H += 30 * np.exp(-((X - 195) ** 2 + (Z + 40) ** 2) / (2 * 26 ** 2))
    H += 18 * _suave((Z - 172) / 14)
    H += np.clip(np.maximum(np.abs(X), np.abs(Z)) - 200, 0, None) * 0.8
    ter0 = Terreno(x0g, z0g, celda, H)
    a0 = ter0.altura
    # rio con poza bajo la cascada y vado
    dr = np.abs(X - _rio_selva(Z))
    prof = 3.0 * (1 - 0.8 * (1 - _suave((np.abs(Z + 80) - 5) / 10)))
    H = H - prof * np.clip(1 - (dr / 9) ** 2, 0, None) * (1 - _suave((Z - 166) / 6))
    hpoza = a0(*POZA) - 3.4
    H = _circ(H, X, Z, POZA[0], POZA[1], 9, 4, hpoza)
    # zonas planas
    for (cx, cz), r in ((FOB, 30), (CLARO, 22), (COMUN, 36), (MILPA, 20), (CAMP, 26)):
        H = _circ(H, X, Z, cx, cz, r, 14, a0(cx, cz))
    H = _circ(H, X, Z, CERRO[0], CERRO[1], 7, 8, a0(*CERRO))
    hs = float(np.median([a0(x, PISTA_Z) for x in np.linspace(PISTA_X[0], PISTA_X[1], 12)]))
    H = _pad(H, X, Z, PISTA_X[0], PISTA_Z - 10, PISTA_X[1], PISTA_Z + 10, hs, 14)
    # ruinas: plataforma escalonada
    hr = a0(*RUINAS)
    H = _pad(H, X, Z, RUINAS[0] - 24, RUINAS[1] - 24, RUINAS[0] + 24, RUINAS[1] + 24, hr, 10)
    for i, (m, dh) in enumerate(((16, 1.6), (10.5, 3.2), (5.5, 4.8))):
        Ht = _pad(np.full_like(H, -99.0), X, Z, RUINAS[0] - m, RUINAS[1] - m, RUINAS[0] + m, RUINAS[1] + m,
                  hr + dh, 0.01)
        H = np.maximum(H, np.where(Ht > -50, hr + dh, -99))
    # cueva: piso plano metido en la ladera
    hcv = a0(158.0, -40.0)
    H += 9.0 * np.exp(-((X - 170) ** 2 / (2 * 14 ** 2) + (Z + 40) ** 2 / (2 * 11 ** 2)))
    H = _pad(H, X, Z, 150, -44, 187, -36, hcv, 2.5)
    H = _pad(H, X, Z, 166, -51, 187, -29, hcv, 3.0)
    H = _pad(H, X, Z, 132, -46, 152, -34, hcv, 8.0)
    caminos = [[FOB, (-130, -100), CLARO, (-50, -72), VADO, (60, -96), (100, -126), (110, PISTA_Z)],
               [FOB, (-95, -152), (RUINAS[0] - 24, RUINAS[1])],
               [VADO, (50, -50), (78, -12), (CERRO[0] - 6, CERRO[1] - 4)],
               [(150, PISTA_Z + 6), (158, -90), (140, -42)],
               [COMUN, (-20, 68), (PUENTE[0] - 14, ZP), (PUENTE[0] + 14, ZP), (90, 82), CAMP],
               [COMUN, MILPA],
               [CLARO, (-96, 20), COMUN],
               [COMUN, (-10, 128), (POZA[0] - 14, POZA[1] - 6)]]
    segs = _segmentos(caminos)
    H = _caminos(H, X, Z, x0g, z0g, celda, segs, ancho=2.6, caida=5.0)
    # puente: terraplen a la altura de las orillas
    hL, hR = a0(PUENTE[0] - 14, ZP), a0(PUENTE[0] + 14, ZP)
    banda = (np.abs(Z - ZP) <= 5.3) & (np.abs(X - PUENTE[0]) < 14)
    H = np.where(banda, np.maximum(H, hL + (hR - hL) * (X - PUENTE[0] + 14) / 28), H)
    # trincheras del campamento
    rc = np.hypot(X - CAMP[0], Z - CAMP[1])
    ang = np.arctan2(Z - CAMP[1], X - CAMP[0])
    arco = (ang > -2.9) & (ang < -0.4)
    H = H - np.where(arco, 1.5 * (1 - _suave((np.abs(rc - 21) - 0.5) / 1.8)), 0)
    ter = Terreno(x0g, z0g, celda, H)
    alt = ter.altura
    rng = np.random.default_rng(31)
    claros = [(FOB, 30), (CLARO, 22), (COMUN, 36), (MILPA, 20), (CAMP, 26), (CERRO, 8), (RUINAS, 24)]

    def color(cx, cz, h, ny):
        selva = np.array((58, 96, 46)) / 255
        musgo = np.array((76, 110, 54)) / 255
        tierra = np.array((124, 92, 62)) / 255
        lodo = np.array((98, 78, 56)) / 255
        piedra = np.array((132, 130, 116)) / 255
        roca = np.array((96, 100, 88)) / 255
        arena = np.array((140, 128, 100)) / 255
        col = np.where((rng.random(len(cx)) < 0.45)[:, None], musgo, selva)
        dc = np.min([np.hypot(cx - px, cz - pz) - r for (px, pz), r in claros[:5]], axis=0)[:, None]
        col = np.where(dc < 0, musgo * 0.6 + tierra * 0.4, col)
        col = np.where((np.abs(cx - _rio_selva(cz)) < 7.5)[:, None], arena, col)
        col = np.where((np.hypot(cx - POZA[0], cz - POZA[1]) < 10)[:, None], arena, col)
        col = np.where((_dist_segs(cx, cz, segs)[0] < 2.8)[:, None], lodo, col)
        dp = np.maximum(np.maximum(PISTA_X[0] - cx, cx - PISTA_X[1]), np.abs(cz - PISTA_Z) - 8)[:, None]
        col = np.where(dp < 0, tierra, col)
        dr_ = np.maximum(np.abs(cx - RUINAS[0]), np.abs(cz - RUINAS[1]))[:, None]
        col = np.where(dr_ < 17, piedra, col)
        col = np.where((ny < 0.72)[:, None], roca, col)
        cueva = ((cx > 150) & (cx < 186) & (np.abs(cz + 40) < 2.8)) | ((cx > 167) & (cx < 186) & (np.abs(cz + 40) < 9.5))
        col = np.where(cueva[:, None], lodo * 0.7, col)
        return col * rng.uniform(0.9, 1.07, (len(cx), 1))

    # ---- base de operaciones avanzada (FOB)
    yf = alt(*FOB)
    _costalera(k, FOB[0], FOB[1], yf, 25.0, math.atan2(1, 1), alt=alt)
    for i in range(10):
        a = math.atan2(1, 1) + PI + (i - 4.5) * 0.18
        x, z = FOB[0] + math.sin(a) * 27.5, FOB[1] + math.cos(a) * 27.5
        k.caja(x, alt(x, z) - 0.2, z, 1.4, 2.2, 1.4, (176, 160, 120), yaw=a)
    for i, (dx, dz) in enumerate(((-12, 6), (-12, -4), (-12, -14), (4, -14))):
        _tienda_militar(k, FOB[0] + dx, FOB[1] + dz, yf, 0.0 if i < 3 else PI / 2)
    _helipuerto(k, FOB[0] + 8, FOB[1] + 10, yf, 8.0)
    yt = k.torre(FOB[0] + 16, FOB[1] - 16, yf, 5.5)
    _lampara(k, FOB[0] + 16, yt + 1.9, FOB[1] - 16, 16.0, (1.2, 1.15, 1.0))
    _poste_bandera(k, FOB[0] - 4, FOB[1] + 2, yf, 8.0)
    k.caja(FOB[0] + 2, yf, FOB[1] - 6, 1.8, 1.2, 1.0, (80, 90, 66))
    k.caja(FOB[0] + 4.5, yf, FOB[1] - 6, 1.2, 1.0, 1.2, (60, 66, 50))
    k.deco(FOB[0] + 6, yf, FOB[1] - 5, 0.1, 9.0, 0.1, (70, 70, 70))
    for i in range(6):
        k.caja(FOB[0] - 2 + (i % 3) * 1.2, yf, FOB[1] - 10 + (i // 3) * 1.2, 1.1, 0.9, 1.1, (90, 96, 64))
    for dx, dz in ((-18, 16), (16, 4), (-4, -20), (6, 18)):
        x, z = FOB[0] + dx, FOB[1] + dz
        k.caja(x, alt(x, z), z, 0.14, 4.2, 0.14, (70, 70, 72))
        _lampara(k, x, alt(x, z) + 4.1, z, 14.0, (1.2, 1.15, 1.0))
    _letrero(k, "BOA CHIMALAPAS", FOB[0] - 12, yf + 2.4, FOB[1] + 9.05, 0.0, paso=0.08, col=(240, 240, 230),
             fondo=(60, 70, 50))

    # ---- el claro de aterrizaje
    yc = alt(*CLARO)
    for i in range(10):
        a = k.rng.uniform(0, 2 * PI)
        r = k.rng.uniform(10, 20)
        x, z = CLARO[0] + math.cos(a) * r, CLARO[1] + math.sin(a) * r
        if k.rng.random() < 0.5:
            k.caja(x, alt(x, z) - 0.1, z, 0.6, 0.5, k.rng.uniform(3, 6), (100, 76, 52), yaw=k.rng.uniform(0, PI))
        else:
            k.caja(x, alt(x, z) - 0.2, z, 0.8, 0.7, 0.8, (110, 84, 58))
    for dx, dz in ((-6, -6), (6, -6), (-6, 6), (6, 6)):
        k.deco(CLARO[0] + dx, yc, CLARO[1] + dz, 0.5, 0.2, 0.5, (255, 140, 40), emis=1.0)
    for i in range(60):
        a = k.rng.uniform(0, 2 * PI)
        r = k.rng.uniform(3, 20)
        x, z = CLARO[0] + math.cos(a) * r, CLARO[1] + math.sin(a) * r
        k.deco(x, alt(x, z) - 0.05, z, 0.6, k.rng.uniform(0.4, 0.8), 0.6, (110, 140, 60), yaw=k.rng.uniform(0, 1.5))

    # ---- la comunidad
    ycm = alt(*COMUN)
    cx_, cz_ = COMUN
    chozas = [(-24.5, 14.5, 6, 5, "s"), (-14.5, 22.5, 6, 5, "s"), (-28.5, -2.5, 5, 6, "e"), (-26.5, -16.5, 6, 5, "n"),
              (20.5, 18.5, 6, 5, "s"), (27.5, 6.5, 5, 6, "o"), (24.5, -14.5, 6, 5, "n"), (12.5, -24.5, 6, 5, "n"),
              (-8.5, -27.5, 6, 5, "n"), (4.5, 27.5, 6, 5, "s")]
    for dx, dz, an, fo, lado in chozas:
        px, pz = cx_ + dx, cz_ + dz
        if an % 2 == 1:
            px += 0.5
        if fo % 2 == 1:
            pz += 0.5
        _choza(k, px, pz, an, fo, lado, alt(px, pz), madera=k.rng.choice([(120, 88, 58), (136, 100, 66), (110, 80, 54)]))
        fx_ = px + {"s": 0, "n": 0, "e": an / 2 + 0.2, "o": -an / 2 - 0.2}[lado]
        fz_ = pz + {"s": -fo / 2 - 0.2, "n": fo / 2 + 0.2, "e": 0, "o": 0}[lado]
        _foco_pared(k, fx_, alt(px, pz) + 2.3, fz_, {"s": PI, "n": 0.0, "e": PI / 2, "o": -PI / 2}[lado], 7.0)
        if k.rng.random() < 0.5:
            k.deco(px + an / 2 + 1.2, alt(px, pz), pz, 0.08, 1.8, 0.08, (100, 76, 52))
            k.deco(px + an / 2 + 1.2, alt(px, pz) + 1.7, pz, 0.04, 0.04, 3.0, (60, 60, 60))
            for i, c in enumerate(((200, 60, 80), (60, 120, 200), (240, 200, 40))):
                k.deco(px + an / 2 + 1.2, alt(px, pz) + 1.2, pz - 1 + i, 0.03, 0.8, 0.7, c)
    # iglesia de la comunidad
    iglx0, iglz0 = cx_ - 6.5, cz_ + 30.5
    k.casa(iglx0, iglz0, iglx0 + 10, iglz0 + 16, 4.2, (232, 228, 214), "s", entrable=True, y=ycm,
           techo=(150, 128, 76), divisiones=False, piso=(160, 150, 130))
    _tejado(k, iglx0, iglz0, iglx0 + 10, iglz0 + 16, ycm + 4.2, (150, 128, 76))
    k.deco(iglx0 + 5, ycm + 4.2, iglz0 - 0.05, 5.0, 2.4, 0.3, (232, 228, 214))
    k.deco(iglx0 + 5, ycm + 5.0, iglz0 - 0.22, 1.2, 1.2, 0.1, (50, 44, 40))
    k.deco(iglx0 + 5, ycm + 5.1, iglz0 - 0.3, 0.5, 0.6, 0.12, (196, 160, 60))
    _cruz(k, iglx0 + 5, iglz0, ycm + 6.6, 1.2, (60, 52, 40))
    for zz in np.arange(iglz0 + 3.0, iglz0 + 12.0, 1.6):
        for xx in (iglx0 + 2.6, iglx0 + 7.4):
            k.caja(xx, ycm, zz, 2.8, 0.45, 0.45, (110, 74, 46))
    k.caja(iglx0 + 5, ycm, iglz0 + 14.4, 2.6, 1.0, 1.0, (230, 226, 210))
    for i in range(5):
        k.deco(iglx0 + 4.2 + i * 0.4, ycm + 1.0, iglz0 + 14.3, 0.06, 0.25, 0.06, (250, 240, 200), emis=1.0, var=0.0)
    k.luz(iglx0 + 5, ycm + 2.0, iglz0 + 13.0, 8.0, (1.3, 0.9, 0.5))
    _foco_pared(k, iglx0 + 5.5, ycm + 3.5, iglz0, PI)
    # escuela comunitaria
    ex0, ez0 = cx_ + 10.5, cz_ + 30.5
    for i in range(2):
        xa = ex0 + i * 9
        k.casa(xa, ez0, xa + 8, ez0 + 7, 3.0, (226, 220, 190), "s", entrable=True, y=ycm, techo=(150, 150, 146),
               divisiones=False)
        _tejado(k, xa, ez0, xa + 8, ez0 + 7, ycm + 3.0, (150, 150, 146))
        for dx in (2.0, 5.5):
            k.caja(xa + dx, ycm, ez0 + 4.5, 1.2, 0.7, 0.55, (150, 110, 70))
        k.deco(xa + 4, ycm + 1.2, ez0 + 6.85, 3.0, 1.2, 0.05, (40, 60, 50))
        _foco_pared(k, _alin(xa + 4), ycm + 2.5, ez0, PI)
    _letrero(k, "ESCUELA COMUNITARIA", ex0 + 8.5, ycm + 3.6, ez0 - 0.3, PI, paso=0.07, col=(40, 70, 130),
             fondo=(236, 232, 220))
    # cancha de basquetbol y palapa comunal
    k.plano(cx_ - 7.5, cz_ - 14, cx_ + 7.5, cz_ + 14, ycm + 0.03, (150, 150, 146))
    for zz in (cz_ - 14, cz_, cz_ + 14):
        k.deco(cx_, ycm + 0.04, zz, 15, 0.01, 0.12, (240, 240, 240), var=0.0)
    for xx in (cx_ - 7.5, cx_ + 7.5):
        k.deco(xx, ycm + 0.04, cz_, 0.12, 0.01, 28, (240, 240, 240), var=0.0)
    for zz, sgn in ((cz_ - 13.5, 1), (cz_ + 13.5, -1)):
        k.caja(cx_, ycm, zz - sgn * 0.6, 0.18, 3.0, 0.18, (90, 90, 96))
        k.deco(cx_, ycm + 3.0, zz, 1.6, 1.0, 0.08, (240, 240, 240))
        k.deco(cx_, ycm + 2.9, zz + sgn * 0.3, 0.45, 0.04, 0.45, (230, 100, 30))
    _letrero(k, "LOMA DEL JAGUAR", cx_, ycm + 4.2, cz_ - 13.55, PI, paso=0.09, col=(240, 240, 230),
             fondo=(40, 110, 60))
    k.deco(cx_, ycm + 4.0, cz_ - 13.45, 0.12, 0.1, 0.12, (90, 90, 96))
    px, pz = cx_ + 15.5, cz_ - 1.5
    for ox in (-4, 0, 4):
        for oz in (-3, 3):
            k.caja(px + ox, ycm, pz + oz, 0.2, 3.0, 0.2, (100, 76, 52))
    k.deco(px, ycm + 3.0, pz, 10, 0.3, 7.6, (150, 128, 76))
    k.deco(px, ycm + 3.3, pz, 6, 0.4, 4.0, (140, 118, 70))
    for oz in (-1.5, 1.5):
        k.caja(px, ycm, pz + oz, 5.0, 0.45, 0.45, (110, 80, 54))
    _lampara(k, px, ycm + 2.85, pz, 11.0)
    for dx, dz in ((-9, -16), (9, -16), (-9, 16), (9, 16), (0, 30), (-18, 6)):
        x, z = cx_ + dx, cz_ + dz
        k.poste(x, z, y=alt(x, z), altura=5.0, brazo=0.8, dir_brazo=math.atan2(-dx, -dz))
    # tinaco y fogon comunal
    k.caja(cx_ - 18, ycm, cz_ + 22, 2.0, 2.2, 2.0, (40, 40, 44))
    k.fuegos.append(((cx_ + 2, ycm + 0.1, cz_ - 20), 0.6))
    for i in range(5):
        a = i * 2 * PI / 5
        k.caja(cx_ + 2 + math.cos(a) * 0.6, ycm, cz_ - 20 + math.sin(a) * 0.6, 0.3, 0.3, 0.3, (80, 76, 70))
    k.luz(cx_ + 2, ycm + 1.0, cz_ - 20, 8.0, (1.4, 0.7, 0.3))

    # ---- milpa de la comunidad
    _milpa(k, MILPA[0] - 16, MILPA[1] - 13, MILPA[0] + 16, MILPA[1] + 13, alt, paso=1.8, prob=0.62)
    k.cabana(MILPA[0] + 19.5, MILPA[1] - 13.5, 4, 4, "o", alt(MILPA[0] + 19.5, MILPA[1] - 13.5),
             madera=(120, 88, 58), lamina=(150, 128, 76))
    for i in range(12):
        x = MILPA[0] - 18 + i * 3.2
        k.deco(x, alt(x, MILPA[1] - 15) - 0.2, MILPA[1] - 15, 0.12, 1.3, 0.12, (100, 76, 52))
    k.deco(MILPA[0], alt(*MILPA) + 1.4, MILPA[1] - 15, 38, 0.04, 0.04, (90, 90, 90))

    # ---- campamento guerrillero
    yg = alt(*CAMP)
    gx, gz = CAMP
    _choza(k, gx - 9.5, gz + 7.5, 6, 5, "s", yg, madera=(96, 74, 50))
    _choza(k, gx + 9.5, gz + 9.5, 6, 5, "s", yg, madera=(96, 74, 50))
    for dx, dz, col in ((-12, -6, (60, 90, 60)), (0, -10, (40, 70, 130)), (12, -4, (60, 90, 60)), (2, 12, (80, 80, 74))):
        _lona(k, gx + dx, gz + dz, yg, 4.0, 3.0, col)
        k.deco(gx + dx, yg + 1.2, gz + dz, 3.2, 0.06, 0.5, (150, 60, 50))
    _poste_bandera(k, gx, gz + 2, yg, 7.0, colores=((180, 30, 30), (20, 20, 20)), yaw=0.0)
    for i in range(6):
        a = i * PI / 3
        k.caja(gx + 4 + math.cos(a) * 0.7, yg, gz - 2 + math.sin(a) * 0.7, 0.35, 0.25, 0.35, (90, 90, 90))
    k.fuegos.append(((gx + 4, yg + 0.2, gz - 2), 0.7))
    k.luz(gx + 4, yg + 1.2, gz - 2, 10.0, (1.4, 0.7, 0.3))
    for x, z in ((gx - 4, gz - 12), (gx + 8, gz + 4), (gx - 6, gz + 2)):
        k.caja(x, yg, z, 1.4, 0.8, 0.9, (100, 84, 50))
        k.cajas_paquetes(x, z, yg + 0.8, 5)
    k.deco(gx + 14, yg, gz + 8, 0.1, 11.0, 0.1, (70, 70, 70))
    k.caja(gx + 13, yg, gz + 7, 1.2, 0.6, 0.8, (50, 56, 44))
    for i in range(14):
        a = -2.8 + i * 0.18
        x, z = gx + math.cos(a) * 23.6, gz + math.sin(a) * 23.6
        k.costales(x, z, alt(x, z), 2.6, -a)
    for dx, dz in ((-14, 14), (16, -12), (-18, -6)):
        x, z = gx + dx, gz + dz
        k.caja(x, alt(x, z), z, 0.14, 2.8, 0.14, (100, 76, 52))
        _lampara(k, x, alt(x, z) + 2.7, z, 10.0, (1.3, 0.9, 0.5))
    for i in range(3):
        x = gx - 3 + i * 1.6
        k.deco(x, yg + 1.0, gz + 16, 1.4, 0.4, 0.5, (60, 80, 120))
        k.deco(x - 0.7, yg, gz + 16, 0.08, 1.3, 0.08, (100, 76, 52))
    k.pickup(gx - 18, gz + 14, 2.6, (60, 70, 52), y=alt(gx - 18, gz + 14))

    # ---- la cueva (entrada en la ladera y camara interior)
    piedra = (104, 100, 92)
    yv = hcv
    # pasillo x 152.5..168.5, z -42.5..-37.5 ; camara x 168.5..184.5, z -48.5..-31.5
    k.barda(152.5, -42.5, 168.5, -42.5, 4.6, piedra, 0.8, y=yv - 0.4)
    k.barda(152.5, -37.5, 168.5, -37.5, 4.6, piedra, 0.8, y=yv - 0.4)
    k.barda(168.5, -48.5, 168.5, -42.5, 4.6, piedra, 0.8, y=yv - 0.4)
    k.barda(168.5, -37.5, 168.5, -31.5, 4.6, piedra, 0.8, y=yv - 0.4)
    k.barda(168.5, -48.5, 184.5, -48.5, 4.6, piedra, 0.8, y=yv - 0.4)
    k.barda(168.5, -31.5, 184.5, -31.5, 4.6, piedra, 0.8, y=yv - 0.4)
    k.barda(184.5, -48.5, 184.5, -31.5, 4.6, piedra, 0.8, y=yv - 0.4)
    k.losa(152.0, -43.5, 169.0, -36.5, yv + 3.6, 2.0, (96, 92, 86))
    k.losa(168.0, -49.5, 185.5, -30.5, yv + 4.0, 2.4, (96, 92, 86))
    for i in range(8):
        x = k.rng.uniform(150, 186)
        z = k.rng.choice([-46.5, -33.5, -50.5, -29.5])
        k.deco(x, yv + 4.5, z, k.rng.uniform(2, 4), k.rng.uniform(1.5, 3), k.rng.uniform(2, 4), (90, 88, 80))
    # macizo rocoso alrededor del pasillo y frente del risco
    for zc, sz in ((-47.4, 6.6), (-32.6, 6.6)):
        for xc in (155.0, 163.5):
            base = min(alt(xc + dx, zc + dz) for dx in (-4, 4) for dz in (-3, 3)) - 0.6
            k.caja(xc, base, zc, 8.6, yv + 6.5 - base + k.rng.uniform(-0.8, 0.8), sz, (98, 94, 86), yaw=k.rng.uniform(-0.08, 0.08))
    k.deco(150.9, yv + 3.3, -40.0, 1.6, 4.6, 21.0, (94, 90, 82))
    k.deco(151.8, yv + 6.0, -40.0, 3.0, 3.4, 15.0, (100, 96, 88), yaw=0.05)
    k.deco(160.0, yv + 5.4, -40.0, 15.0, 2.4, 10.0, (92, 88, 80), yaw=0.04)
    k.deco(176.5, yv + 6.2, -40.0, 18.0, 2.6, 19.0, (92, 88, 80), yaw=-0.03)
    for x in (152.0, 153.0):
        k.deco(x, yv + 2.6, -40.0, 0.8, 2.0, 6.6, (84, 80, 72))
    k.deco(151.6, yv + 2.2, -40.0, 0.3, 0.4, 5.2, (84, 80, 72))
    for i in range(5):
        k.deco(160 + i * 5, yv + 3.3 if i < 2 else yv + 3.7, -40 + k.rng.uniform(-1.5, 1.5), 0.3, 0.6, 0.3, (120, 116, 106))
    for x, z in ((172.0, -46.5), (176.0, -46.5), (180.0, -46.5), (182.5, -44.0)):
        k.caja(x, yv, z, 1.4, 0.9, 1.0, (110, 84, 50))
        k.cajas_paquetes(x, z, yv + 0.9, 4)
    for x in (172.0, 177.0):
        k.caja(x, yv, -33.6, 2.0, 0.5, 0.9, (80, 90, 66))
    k.caja(182.5, yv, -36.0, 1.2, 0.75, 2.0, (120, 90, 60))
    k.deco(182.5, yv + 0.75, -36.0, 0.3, 0.3, 0.3, (255, 210, 140), emis=1.0)
    k.luz(176.0, yv + 2.4, -40.0, 10.0, (1.3, 0.85, 0.5))
    k.luz(162.0, yv + 2.2, -40.0, 7.0, (1.2, 0.8, 0.5))
    k.deco(162.0, yv + 2.6, -40.0, 0.25, 0.25, 0.25, (255, 214, 150), emis=1.0)
    for x, z in ((142.0, -45.0), (144.0, -34.0), (149.0, -47.0)):
        k.roca(x, z, alt(x, z), k.rng.uniform(1.2, 2.2))

    # ---- ruinas
    rx_, rz_ = RUINAS
    ytop = hr + 4.8
    for (ax, az, bx, bz, hu) in ((rx_ - 3.5, rz_ - 3.5, rx_ + 3.5, rz_ - 3.5, [(rx_ + 0.5, 1.6)]),
                                 (rx_ - 3.5, rz_ + 3.5, rx_ + 3.5, rz_ + 3.5, ()),
                                 (rx_ - 3.5, rz_ - 3.5, rx_ - 3.5, rz_ + 3.5, ()),
                                 (rx_ + 3.5, rz_ - 3.5, rx_ + 3.5, rz_ + 3.5, [(rz_ + 0.5, 1.6)])):
        k.barda(ax, az, bx, bz, 2.6, (150, 146, 128), 0.6, huecos=hu, y=ytop - 0.2)
    k.deco(rx_, ytop + 2.4, rz_, 7.8, 0.5, 7.8, (140, 136, 118))
    k.deco(rx_, ytop + 2.9, rz_, 5.0, 0.6, 5.0, (150, 146, 128))
    for i in range(10):
        k.deco(rx_ + 0.5, hr + i * 0.48 - 0.2, rz_ - 16.5 + i * 1.1, 3.0, 0.3, 1.0, (156, 152, 134))
    for dx, dz in ((-20, -20), (20, -20), (-20, 20), (20, 20), (-8, -21), (9, -21)):
        x, z = rx_ + dx, rz_ + dz
        k.caja(x, alt(x, z) - 0.2, z, 1.1, 3.0, 0.6, (140, 136, 118))
        k.deco(x, alt(x, z) + 1.0, z - 0.31, 0.8, 1.4, 0.04, (110, 106, 92))
        k.deco(x, alt(x, z) + 2.8, z, 1.3, 0.3, 0.8, (130, 126, 110))
    for i in range(16):
        a = k.rng.uniform(0, 2 * PI)
        r = k.rng.uniform(17, 24)
        x, z = rx_ + math.cos(a) * r, rz_ + math.sin(a) * r
        k.caja(x, alt(x, z) - 0.2, z, k.rng.uniform(0.8, 1.6), k.rng.uniform(0.4, 1.0), k.rng.uniform(0.8, 1.6),
               (140, 136, 118), yaw=k.rng.uniform(0, PI))
    for dx, dz in ((-12, 12), (13, 10), (-13, -9)):
        x, z = rx_ + dx, rz_ + dz
        _ceiba(k, x, z, alt(x, z), k.rng.uniform(12, 16))
    k.luz(rx_, ytop + 1.6, rz_, 6.0, (1.2, 0.8, 0.45))
    k.deco(rx_ - 1.5, ytop, rz_ + 1.5, 0.3, 0.4, 0.3, (255, 200, 120), emis=1.0)

    # ---- pista clandestina
    for x in range(int(PISTA_X[0]) + 10, int(PISTA_X[1]) - 5, 12):
        k.deco(x, hs + 0.02, PISTA_Z, 4.0, 0.02, 0.4, (200, 190, 160), var=0.0)
    for x in range(int(PISTA_X[0]), int(PISTA_X[1]) + 1, 16):
        for zz in (PISTA_Z - 8.5, PISTA_Z + 8.5):
            k.deco(x, hs, zz, 0.5, 0.35, 0.5, (230, 230, 230))
    k.avioneta(150, PISTA_Z + 3, -PI / 2, y=hs, color=(236, 236, 230), franja=(150, 30, 30))
    k.cabana(PISTA_X[0] + 12.5, PISTA_Z - 16.5, 6, 4, "n", alt(PISTA_X[0] + 12.5, PISTA_Z - 16.5),
             madera=(110, 84, 58), lamina=(140, 140, 136))
    for i in range(8):
        x = 160 + (i % 4) * 0.7
        z = PISTA_Z - 12 + (i // 4) * 0.7
        k.barril(x, z, alt(x, z), (40, 60, 140), explosivo=i % 3 == 0)
    for i in range(3):
        x = 140 + i * 1.6
        k.caja(x, hs, PISTA_Z - 6.5, 1.2, 0.8, 1.0, (110, 80, 50))
        k.cajas_paquetes(x, PISTA_Z - 6.5, hs + 0.8, 6)
    k.caja(PISTA_X[0] + 30, hs, PISTA_Z - 12, 0.12, 5.0, 0.12, (200, 200, 200))
    k.deco(PISTA_X[0] + 30.9, hs + 4.4, PISTA_Z - 12, 1.6, 0.5, 0.5, (240, 120, 30))
    for x in (PISTA_X[0] + 18, 150.0):
        _lampara(k, x, hs + 3.4, PISTA_Z - 11, 12.0)
        k.caja(x, hs, PISTA_Z - 11, 0.14, 3.5, 0.14, (70, 70, 72))

    # ---- el cerro (mirador)
    ycr = alt(*CERRO)
    yt2 = k.torre(CERRO[0] + 3, CERRO[1] + 3, ycr, 4.5)
    for i in range(6):
        a = i * PI / 3 + 0.3
        x, z = CERRO[0] + math.cos(a) * 6.5, CERRO[1] + math.sin(a) * 6.5
        k.costales(x, z, alt(x, z), 2.6, -a + PI / 2)
    k.deco(CERRO[0] - 2, ycr, CERRO[1] - 2, 0.1, 7.0, 0.1, (70, 70, 70))

    # ---- rio, vado, puente y cascada
    _rio(k, _rio_selva, -214.0, 164.0, alt, ancho=7.0, paso=6.0, evita=((ZP - 6.0, ZP + 6.0),),
         col=(66, 98, 92))
    for i in range(16):
        z = VADO[1] - 6 + k.rng.uniform(0, 12)
        x = float(_rio_selva(z)) + k.rng.uniform(-5, 5)
        k.deco(x, alt(x, z) + 0.1, z, k.rng.uniform(0.6, 1.2), 0.3, k.rng.uniform(0.6, 1.2), (130, 126, 116))
    for i in range(30):
        z = k.rng.uniform(-200, 150)
        if abs(z - ZP) < 12 or abs(z - VADO[1]) < 12:
            continue
        x = float(_rio_selva(z)) + k.rng.choice([-1, 1]) * k.rng.uniform(5, 8)
        k.roca(x, z, alt(x, z), k.rng.uniform(0.8, 1.8))
    px = PUENTE[0]
    for i in range(7):
        x_ = px - 10.5 + i * 3.5
        k.plano(x_ - 1.8, ZP - 2.4, x_ + 1.8, ZP + 2.4, alt(x_, ZP) + 0.06, (120, 88, 58))
        for zz in (ZP - 2.9, ZP + 2.9):
            k.caja(x_, alt(x_, zz) - 0.2, zz, 0.2, 1.3, 0.2, (100, 74, 50))
    for zz in (ZP - 2.75, ZP + 2.75):
        for i in range(3):
            x_ = px - 7 + i * 7
            k.caja(x_, alt(x_, zz) + 0.8, zz, 7.2, 0.14, 0.14, (110, 80, 54))
            k.caja(x_, alt(x_, zz) - 0.1, zz, 7.2, 0.5, 0.1, (110, 80, 54))
    k.deco(px, hL - 3.0, ZP, 1.0, 3.0, 4.0, (100, 74, 50))
    k.deco(px - 5, hL - 3.0, ZP, 1.0, 3.0, 4.0, (100, 74, 50))
    k.deco(px + 5, hL - 3.0, ZP, 1.0, 3.0, 4.0, (100, 74, 50))
    # cascada: cortina de agua desde el risco hasta la poza
    pxp, pzp = POZA
    ytop_c = a0(pxp, pzp + 16)
    k.deco(pxp, hpoza + 0.15, pzp, 16, 0.06, 16, (66, 104, 100), var=0.0)
    for i in range(5):
        ox = -3 + i * 1.5
        k.deco(pxp + ox, hpoza, pzp + 9.5 + (i % 2) * 0.3, 1.3, ytop_c - hpoza + 0.5, 0.4,
               (176, 210, 214) if i % 2 else (196, 224, 226), emis=0.15, var=0.03)
    for i in range(10):
        k.deco(pxp + k.rng.uniform(-5, 5), hpoza + 0.1, pzp + k.rng.uniform(5, 9), 1.2, 0.5, 1.2, (230, 240, 240),
               emis=0.1, yaw=k.rng.uniform(0, 1.5))
    for i in range(14):
        a = k.rng.uniform(-PI, PI)
        x, z = pxp + math.cos(a) * 11.5, pzp + math.sin(a) * 11.5
        k.roca(x, z, alt(x, z), k.rng.uniform(1.0, 2.4))
    k.luz(pxp, hpoza + 2.0, pzp + 4, 9.0, (0.6, 0.8, 0.9))

    # ---- vegetacion: selva densa (llena el presupuesto restante)
    exclu = [(COMUN, 37), (FOB, 31), (CLARO, 22), (MILPA, 21), (CAMP, 27), (CERRO, 9), (RUINAS, 19), (POZA, 13)]
    pts = rng.uniform(-207, 207, (16000, 2))
    px_, pz_ = pts[:, 0], pts[:, 1]
    ok = (_dist_segs(px_, pz_, segs)[0] > 4.5) & (np.abs(px_ - _rio_selva(pz_)) > 9)
    for (cx2, cz2), r in exclu:
        ok &= np.hypot(px_ - cx2, pz_ - cz2) > r
    ok &= ~((px_ > PISTA_X[0] - 6) & (px_ < PISTA_X[1] + 6) & (np.abs(pz_ - PISTA_Z) < 16))
    ok &= ~((px_ > 130) & (px_ < 190) & (pz_ > -52) & (pz_ < -28))
    pts = pts[ok]
    presupuesto = 6950
    i = 0
    while len(k.cajas) < presupuesto - 6 and i < len(pts):
        x, z = float(pts[i, 0]), float(pts[i, 1])
        y = alt(x, z)
        r = k.rng.random()
        if r < 0.22:
            _ceiba(k, x, z, y, k.rng.uniform(13, 20))
        elif r < 0.6:
            k.arbol(x, z, y, k.rng.uniform(9, 15), verdes=((44, 90, 40), (56, 102, 46), (38, 80, 36), (66, 110, 50)))
        elif r < 0.68:
            k.palmera(x, z, y, k.rng.uniform(6, 10))
        elif r < 0.86:
            _helecho(k, x, z, y, k.rng.uniform(0.8, 1.4))
        else:
            _arbusto(k, x, z, y, k.rng.uniform(0.9, 1.6))
        i += 1

    puntos = [dict(clave="base_fob", nombre="Base de operaciones", x=FOB[0], z=FOB[1], radio=18),
              dict(clave="comunidad", nombre="Comunidad Loma del Jaguar", x=COMUN[0], z=COMUN[1], radio=18),
              dict(clave="campamento", nombre="Campamento guerrillero", x=CAMP[0], z=CAMP[1], radio=16),
              dict(clave="cueva", nombre="La cueva", x=CUEVA[0], z=CUEVA[1], radio=9),
              dict(clave="ruinas", nombre="Las ruinas", x=RUINAS[0], z=RUINAS[1], radio=16),
              dict(clave="pista", nombre="Pista clandestina", x=120.0, z=PISTA_Z, radio=18),
              dict(clave="puente", nombre="Puente de madera", x=round(PUENTE[0]) + 0.5, z=ZP, radio=10),
              dict(clave="vado", nombre="El vado", x=round(VADO[0]) + 0.5, z=VADO[1], radio=12),
              dict(clave="cerro", nombre="Cerro del mirador", x=CERRO[0] - 3, z=CERRO[1] - 3, radio=10),
              dict(clave="claro", nombre="Claro de aterrizaje", x=CLARO[0], z=CLARO[1], radio=16),
              dict(clave="milpa", nombre="Milpa", x=MILPA[0], z=MILPA[1] - 16, radio=14),
              dict(clave="cascada", nombre="La cascada", x=round(POZA[0]) - 0.5, z=POZA[1] - 13.5, radio=12)]
    for p in puntos:
        p.update(dueno=None, base=False)
    yaw_m = math.atan2(CLARO[0] - FOB[0], CLARO[1] - FOB[1])
    militares = [(FOB[0] + dx, FOB[1] + dz, yaw_m) for dx in (-3.0, 0.0, 3.0, 6.0) for dz in (-1.0, 2.0, 5.0, 8.0)]
    narcos = [(CAMP[0] + dx, CAMP[1] + dz, k.rng.uniform(-PI, PI), "guardian" if j % 2 else "rondador", None)
              for j, (dx, dz) in enumerate(((-5, 0), (5, 4), (-8, -14), (8, -12), (0, 18), (-16, 4), (16, 0)))]
    narcos += [(176.0, -42.0, -PI / 2, "guardian", None), (178.0, -36.0, -PI / 2, "guardian", None),
               (146.0, -40.0, -PI / 2, "rondador", None),
               (rx_, rz_, PI, "guardian", None), (rx_ - 14, rz_ - 18, PI, "rondador", None),
               (rx_ + 16, rz_ + 4, PI, "rondador", None),
               (100.0, PISTA_Z, -PI / 2, "rondador", None), (140.0, PISTA_Z - 4, -PI / 2, "guardian", None),
               (165.0, PISTA_Z + 6, -PI / 2, "guardian", None),
               (CERRO[0] - 3, CERRO[1] - 3, PI, "guardian", None), (CERRO[0] + 3, CERRO[1] + 3, PI, "guardian", yt2),
               (round(VADO[0]) + 8.5, VADO[1] + 6, -PI / 2, "rondador", None),
               (round(PUENTE[0]) + 14.5, ZP, -PI / 2, "guardian", None),
               (POZA[0] - 14, POZA[1] - 8, PI, "rondador", None),
               (MILPA[0] + 18, MILPA[1] - 18, PI, "rondador", None), (-20.0, 68.0, -PI / 2, "rondador", None),
               (60.0, -96.0, -PI / 2, "rondador", None)]
    vehiculos = [("humvee", FOB[0] + 10, FOB[1] - 4, yaw_m, 0), ("humvee", FOB[0] + 14, FOB[1] + 2, yaw_m, 0),
                 ("tecnica", PISTA_X[0] + 24, PISTA_Z - 4, PI / 2, 1), ("tecnica", CAMP[0] - 14, CAMP[1] - 14, 0.8, 1)]
    campana = dict(lugar="Selva de los Chimalapas, Oaxaca", comunidad="Loma del Jaguar")
    return Nivel(
        nombre="Selva de los Chimalapas",
        descripcion="Mañana húmeda. Selva cerrada entre ríos y cerros: una comunidad, ruinas antiguas, una cueva "
                    "y una pista clandestina.",
        cajas=k.cajas, limites=(-190.0, 190.0, -190.0, 190.0), terreno=ter, color_terreno=color,
        militares=militares, narcos=narcos,
        cielo=(0.66, 0.72, 0.7), niebla_dens=0.0115,
        sol_dir=_norm((-0.55, -0.55, 0.35)), sol_color=(1.05, 1.0, 0.86), ambiente=(0.4, 0.46, 0.44),
        suelo_color=(0.3, 0.36, 0.22), vista=95.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.0,
        hora=(7, 35, 0), gps="N 16°55'18\"  W 94°08'41\"", sonido="grillos",
        centro=(-20.0, -20.0), orbita=(80.0, 45.0), grano=0.05, puntos=puntos, vehiculos=vehiculos, campana=campana)




# ====================================================================== 4. La Barranca del Tigre (Guerrero)
def _rio_barr(x):
    return 5.0 + 18.0 * np.sin(np.asarray(x) * 0.012 + 0.5)


def _helicoptero_caido(k, x, z, y, yaw):
    """Helicoptero militar derribado: fuselaje ladeado, cola rota, aspas regadas."""
    ol, vid, neg = (78, 86, 60), (30, 40, 46), (30, 30, 28)
    c, s_ = math.cos(yaw), math.sin(yaw)

    E = 1.35

    def P(ox, oz):
        return x + c * ox * E + s_ * oz * E, z - s_ * ox * E + c * oz * E
    px, pz = P(0, 0)
    k.caja(px, y - 0.3, pz, 3.4, 3.1, 9.4, ol, yaw=yaw)
    px, pz = P(0, 3.9)
    k.caja(px, y - 0.2, pz, 2.9, 2.4, 1.9, ol, yaw=yaw)
    k.deco(px, y + 0.6, pz, 2.95, 1.3, 1.75, vid, yaw=yaw)
    px, pz = P(1.32, 0.6)
    k.deco(px, y + 0.4, pz, 0.06, 1.8, 2.7, neg, yaw=yaw)
    px, pz = P(0, 0)
    k.deco(px, y + 2.8, pz, 1.6, 0.8, 2.7, ol, yaw=yaw)
    k.deco(px, y + 3.6, pz, 0.5, 0.5, 0.5, neg, yaw=yaw)
    px, pz = P(0.3, -5.6)
    k.caja(px, y + 0.3, pz, 0.9, 1.1, 6.0, ol, yaw=yaw + 0.35)
    px, pz = P(1.8, -8.8)
    k.caja(px, y - 0.1, pz, 0.8, 0.9, 4.3, ol, yaw=yaw + 0.9)
    k.deco(px + 0.8, y + 0.5, pz, 0.14, 2.2, 1.2, ol, yaw=yaw + 0.9)
    for ox, oz, a, L in ((1.0, 1.0, 0.3, 6.5), (-5.0, 3.0, 1.9, 5.0), (4.5, -4.0, 2.6, 4.2), (-2.5, -7.0, 0.9, 3.0)):
        px, pz = P(ox, oz)
        k.deco(px, y + 0.05 if abs(ox) > 2 else y + 3.85, pz, 0.55, 0.1, L * 1.35, neg, yaw=yaw + a)
    for ox in (-1.4, 1.4):
        px, pz = P(ox, 0.5)
        k.deco(px, y - 0.2, pz, 0.12, 0.12, 4.0, (60, 60, 60), yaw=yaw)
    px, pz = P(-1.35, -0.5)
    k.deco(px, y + 0.2, pz, 0.06, 1.6, 1.6, neg, yaw=yaw)
    px, pz = P(0, -1.0)
    k.deco(px, y + 0.9, pz, 0.6, 0.8, 0.04, (240, 240, 236), yaw=yaw + PI / 2)
    for i in range(10):
        a = k.rng.uniform(0, 2 * PI)
        r = k.rng.uniform(4, 11)
        k.deco(x + math.cos(a) * r, y, z + math.sin(a) * r, k.rng.uniform(0.3, 1.0), 0.15, k.rng.uniform(0.3, 1.2),
               k.rng.choice([ol, neg, (90, 90, 90)]), yaw=k.rng.uniform(0, PI))


def nivel_barranca():
    k = Constructor(404)
    XA, XB, ZA, ZB = -200.0, 200.0, -180.0, 180.0
    x0g, z0g, celda = -210.5, -189.0, 3.5
    X, Z = _rejilla(x0g, z0g, 210.5, 189.0, celda)
    PUESTO, AMATES, AMAPOLA, AMAPOLA2 = (-140.0, 120.0), (120.0, -110.0), (-60.0, -110.0), (-10.0, -138.0)
    HELI, MIRADOR, ASERR = (30.0, 132.0), (-40.0, float(_rio_barr(-40)) + 21.0), (150.0, 112.0)
    BARR = (-70.0, float(_rio_barr(-70)) + 3.0)
    VADO = (90.0, float(_rio_barr(90)))
    MINA = (-150.0, -60.0)

    H = (10 * np.sin(X * 0.015 + 0.3) * np.cos(Z * 0.012 + 0.8) + 6 * np.sin(X * 0.034 + Z * 0.027 + 1.4)
         + 2 * np.sin(X * 0.08) * np.cos(Z * 0.07) + 0.7 * np.sin(X * 0.2) * np.cos(Z * 0.19))
    H += 12 * _suave((Z - 10) / 60)
    H += 28 * np.exp(-((X - PUESTO[0]) ** 2 + (Z - PUESTO[1]) ** 2) / (2 * 30 ** 2))
    H += 22 * np.exp(-((X - MINA[0]) ** 2 + (Z - MINA[1] + 12) ** 2) / (2 * 28 ** 2))
    H += np.clip(np.maximum(np.abs(X) - 190, np.abs(Z) - 170), 0, None) * 1.0
    # barranca: fondo que baja hacia el poniente, paredes abruptas al poniente y suaves al oriente
    dz = np.abs(Z - _rio_barr(X))
    hfondo = -30.0 + 26.0 * _suave((X + 40) / 130)
    W = 12.0 + 30.0 * _suave((X + 10) / 90)
    prof = 1 - _suave((dz - 6) / W)
    H = H * (1 - prof) + hfondo * prof
    H -= 1.0 * np.clip(1 - (dz / 4) ** 2, 0, None) * (1 - 0.7 * (1 - _suave((np.abs(X - VADO[0]) - 4) / 8)))
    ter0 = Terreno(x0g, z0g, celda, H)
    a0 = ter0.altura
    for (cx, cz), r, c in ((PUESTO, 14, 8), (AMATES, 32, 14), (AMAPOLA, 17, 12), (AMAPOLA2, 12, 10), (HELI, 14, 10),
                           (ASERR, 22, 12), (MIRADOR, 5, 5)):
        H = _circ(H, X, Z, cx, cz, r, c, a0(cx, cz))
    H = _circ(H, X, Z, BARR[0], BARR[1], 5, 4, a0(*BARR))
    # mina en la ladera (entrada al norte)
    hm = a0(MINA[0], -36.0)
    H += 9.0 * np.exp(-((X - MINA[0]) ** 2 / (2 * 11 ** 2) + (Z - MINA[1]) ** 2 / (2 * 14 ** 2)))
    H = _pad(H, X, Z, MINA[0] - 4.5, -56, MINA[0] + 4.5, -34, hm, 2.5)
    H = _pad(H, X, Z, MINA[0] - 10, -72, MINA[0] + 10, -52, hm, 3.0)
    H = _pad(H, X, Z, MINA[0] - 7, -36, MINA[0] + 7, -24, hm, 8.0)
    # el camino de terraceria (puesto -> mirador -> vado -> Los Amates)
    poli = [(-112, 106), (-86, 98), (-56, 94), (-26, 92), (4, 88), (34, 80), (58, 66), (74, 50), (84, 34), (90, 18),
            (96, -2), (106, -28), (117, -54), (128, -74), (132, -96)]
    ruta = _muestrear(poli, 11.0)
    seg_ruta = list(zip(ruta[:-1], ruta[1:]))
    otros = [[(132, -96), AMATES], [AMATES, (60, -116), (10, -128), AMAPOLA2, (-30, -120), AMAPOLA],
             [AMAPOLA, (-110, -80), (MINA[0], -30)], [(-112, 106), (-128, 112), PUESTO],
             [(34, 80), (34, 110), HELI], [(4, 88), (-20, 70), MIRADOR], [(58, 66), (110, 90), ASERR]]
    segs_otros = _segmentos(otros)
    H = _camino_perfil(H, X, Z, ruta, ancho=4.0, caida=6.0, pendiente=0.2)
    H = _caminos(H, X, Z, x0g, z0g, celda, segs_otros, ancho=2.4, caida=5.0)
    ter = Terreno(x0g, z0g, celda, H)
    alt = ter.altura
    segs = seg_ruta + segs_otros
    rng = np.random.default_rng(41)

    def color(cx, cz, h, ny):
        pasto = np.array((128, 124, 70)) / 255
        seco = np.array((166, 146, 96)) / 255
        tierra = np.array((150, 108, 72)) / 255
        roca = np.array((136, 116, 96)) / 255
        roca2 = np.array((116, 100, 86)) / 255
        arena = np.array((160, 146, 116)) / 255
        camino = np.array((168, 132, 92)) / 255
        quemado = np.array((52, 46, 40)) / 255
        t = np.clip((h + 5) / 40, 0, 1)[:, None]
        col = seco * (1 - t) + pasto * t
        col = np.where((rng.random(len(cx)) < 0.3)[:, None], col * 0.92, col)
        dzr = np.abs(cz - _rio_barr(cx))[:, None]
        col = np.where(dzr < 7, arena, col)
        col = np.where((ny < 0.8)[:, None], roca, col)
        col = np.where((ny < 0.6)[:, None], roca2, col)
        for (px, pz), r in ((AMATES, 30), (ASERR, 20), (PUESTO, 13)):
            col = np.where((np.hypot(cx - px, cz - pz) < r)[:, None], tierra, col)
        for (px, pz), r in ((AMAPOLA, 15), (AMAPOLA2, 10)):
            col = np.where((np.hypot(cx - px, cz - pz) < r)[:, None], tierra * 0.85, col)
        col = np.where((np.hypot(cx - HELI[0], cz - HELI[1]) < 7)[:, None], quemado, col)
        col = np.where((_dist_segs(cx, cz, segs)[0] < 3.4)[:, None], camino, col)
        mina = (np.abs(cx - MINA[0]) < 4.5) & (cz < -36) & (cz > -70)
        col = np.where(mina[:, None], tierra * 0.6, col)
        return col * rng.uniform(0.92, 1.06, (len(cx), 1))

    # ---- puesto militar en el cerro
    yp = alt(*PUESTO)
    _costalera(k, PUESTO[0], PUESTO[1], yp, 12.0, math.atan2(1.0, -0.4), alt=alt)
    P0, P1 = PUESTO
    yt = k.torre(P0 - 7, P1 + 7, yp, 6.0)
    _lampara(k, P0 - 7, yt + 1.9, P1 + 7, 16.0, (1.2, 1.15, 1.0))
    _tienda_militar(k, P0 - 7, P1 - 3, yp, 0.0)
    _tienda_militar(k, P0 + 1, P1 + 8.5, yp, PI / 2, 4.0, 5.0)
    _poste_bandera(k, P0 - 2, P1 + 4.5, yp, 8.0)
    k.deco(P0 - 3, yp, P1 - 8, 0.1, 10.0, 0.1, (70, 70, 70))
    k.caja(P0 - 3, yp, P1 - 7, 1.0, 0.9, 0.8, (70, 76, 56))
    for i in range(4):
        k.caja(P0 + 9.5, yp, P1 + 3.5 + i * 1.2, 1.1, 1.0, 1.1, (90, 96, 64))
    for i in range(6):
        a = i * PI / 3
        k.costales(P0 + 5 + math.cos(a) * 2.0, P1 - 7.5 + math.sin(a) * 2.0, yp, 1.3, -a + PI / 2)
    k.deco(P0 + 5, yp, P1 - 7.5, 0.25, 1.0, 0.25, (50, 54, 44), yaw=0.3)
    _letrero(k, "PUESTO EL TIGRE", P0 - 7, yp + 2.6, P1 + 0.05, 0.0, paso=0.07, col=(240, 240, 230),
             fondo=(60, 70, 50))
    for dx, dz in ((8, -8), (-8, -8), (8, 8)):
        x, z = PUESTO[0] + dx, PUESTO[1] + dz
        k.caja(x, alt(x, z), z, 0.14, 4.0, 0.14, (70, 70, 72))
        _lampara(k, x, alt(x, z) + 3.9, z, 13.0, (1.2, 1.15, 1.0))
    k.humvee(-118, 112, 2.0, y=alt(-118, 112))

    # ---- mirador sobre la barranca
    ym = alt(*MIRADOR)
    for i in range(7):
        x = MIRADOR[0] - 6 + i * 2
        z = MIRADOR[1] - 3.5
        k.deco(x, alt(x, z) - 0.2, z, 0.14, 1.3, 0.14, (100, 76, 52))
    k.deco(MIRADOR[0], ym + 1.0, MIRADOR[1] - 3.5, 12.4, 0.1, 0.1, (100, 76, 52))
    k.caja(MIRADOR[0] + 3, ym, MIRADOR[1] + 2, 1.8, 0.45, 0.5, (120, 90, 60))
    _cruz(k, MIRADOR[0] - 4, MIRADOR[1] + 1.5, ym, 1.0, (240, 240, 236))
    k.deco(MIRADOR[0] - 4, ym, MIRADOR[1] + 1.2, 0.4, 0.3, 0.3, (240, 140, 20))
    k.deco(MIRADOR[0] + 0.5, ym, MIRADOR[1] + 4, 0.1, 2.0, 0.1, (90, 70, 50))
    k.deco(MIRADOR[0] + 0.5, ym + 1.8, MIRADOR[1] + 4, 2.4, 0.6, 0.06, (40, 110, 60))
    _letrero(k, "MIRADOR", MIRADOR[0] + 0.5, ym + 1.78, MIRADOR[1] + 3.95, PI, paso=0.08, col=(240, 240, 230))

    # ---- fondo de la barranca, rio y vado
    _rio_z(k, _rio_barr, -198.0, 198.0, alt, ancho=5.0, paso=6.0, evita=((VADO[0] - 4, VADO[0] + 4),))
    for i in range(70):
        x = k.rng.uniform(-195, 195)
        zz = float(_rio_barr(x)) + k.rng.choice([-1, 1]) * k.rng.uniform(4, 9)
        if abs(x - VADO[0]) < 10:
            continue
        k.roca(x, zz, alt(x, zz), k.rng.uniform(0.8, 2.6))
    for i in range(12):
        x = VADO[0] + k.rng.uniform(-4, 4)
        zz = VADO[1] + k.rng.uniform(-4, 4)
        k.deco(x, alt(x, zz), zz, k.rng.uniform(0.5, 1.0), 0.25, k.rng.uniform(0.5, 1.0), (140, 132, 120))
    k.deco(VADO[0], alt(*VADO) + 0.1, VADO[1], 7.0, 0.05, 7.0, (90, 120, 126), var=0.0)
    for i in range(30):
        x = k.rng.uniform(-190, -20)
        zz = float(_rio_barr(x)) + k.rng.choice([-1, 1]) * k.rng.uniform(10, 18)
        if math.hypot(x - MIRADOR[0], zz - MIRADOR[1]) < 14 or math.hypot(x - BARR[0], zz - BARR[1]) < 8:
            continue
        k.caja(x, alt(x, zz) - 1.0, zz, k.rng.uniform(2, 5), k.rng.uniform(2, 6), k.rng.uniform(2, 5), (128, 108, 90),
               yaw=k.rng.uniform(0, PI))
    yb = alt(*BARR)
    k.caja(BARR[0] + 3, yb, BARR[1] + 2, 1.4, 0.5, 2.4, (100, 76, 52))
    k.fuegos.append(((BARR[0] + 1, yb + 0.1, BARR[1] + 1), 0.5))
    k.luz(BARR[0] + 1, yb + 1.0, BARR[1] + 1, 8.0, (1.4, 0.7, 0.3))

    # ---- Los Amates
    ya = alt(*AMATES)
    ax, az = AMATES
    k.plano(ax - 9, az - 9, ax + 9, az + 9, ya + 0.03, (180, 160, 130))
    k.arbol(ax, az, ya, 9.0, verdes=((60, 100, 50), (70, 108, 54)))
    for i in range(6):
        a = i * PI / 3
        k.caja(ax + math.cos(a) * 3.2, ya, az + math.sin(a) * 3.2, 1.6, 0.45, 0.5, (150, 92, 60), yaw=-a + PI / 2)
    for x, z in ((ax - 9, az - 9), (ax + 9, az - 9), (ax - 9, az + 9), (ax + 9, az + 9)):
        _farol(k, x, z, ya)
    blancos = [(232, 222, 200), (220, 200, 170), (236, 214, 180), (214, 150, 110), (226, 190, 150), (200, 170, 140)]
    casas = [(-27.5, -6.5, 9, 7, "e"), (-26.5, 6.5, 8, 7, "e"), (-23.5, -20.5, 9, 7, "n"), (-10.5, -24.5, 8, 7, "n"),
             (4.5, -24.5, 9, 7, "n"), (18.5, -20.5, 8, 7, "n"), (17.5, -5.5, 8, 9, "o"), (26.5, 8.5, 7, 8, "o"),
             (-20.5, 22.5, 8, 7, "s"), (-29.5, 20.5, 7, 7, "e")]
    for i, (dx, dz, w, d, fr) in enumerate(casas):
        xa, za = ax + dx, az + dz
        y = alt(xa + w / 2, za + d / 2)
        _casa_adobe(k, xa, za, xa + w, za + d, fr, y, k.rng.choice(blancos), teja=k.rng.choice([(168, 80, 52), (150, 70, 48)]),
                    entrable=i % 3 != 2, luz=i % 2 == 0)
    # tienda
    tx0, tz0 = ax + 26.5, az - 8.5
    _casa_adobe(k, tx0, tz0, tx0 + 7, tz0 + 9, "o", ya, (236, 120, 60), entrable=True, luz=True)
    _letrero(k, "TIENDA LOS AMATES", tx0 - 0.2, ya + 2.95, tz0 + 4.5, -PI / 2, paso=0.07, col=(250, 240, 220),
             fondo=(40, 90, 150))
    for i in range(3):
        k.caja(tx0 - 1.0, ya, tz0 + 1.5 + i * 0.9, 0.6, 0.9, 0.6, (200, 40, 40) if i != 1 else (40, 120, 200))
    k.deco(tx0 - 1.4, ya, tz0 + 7.2, 1.0, 1.0, 0.7, (230, 230, 230))
    # iglesia
    ix0, iz0 = ax - 5.5, az + 13.5
    igl = (236, 228, 206)
    k.muro(ix0, iz0, ix0 + 10, iz0, 6.0, igl, 0.5, y=ya, puertas=[(5.0 - 1.25 + 0.5, 2.5)], alto_puerta=3.4)
    k.muro(ix0, iz0 + 18, ix0 + 10, iz0 + 18, 6.0, igl, 0.5, y=ya)
    k.muro(ix0, iz0, ix0, iz0 + 18, 6.0, igl, 0.5, y=ya)
    k.muro(ix0 + 10, iz0, ix0 + 10, iz0 + 18, 6.0, igl, 0.5, y=ya, puertas=[(13.0, 1.5)])
    k.losa(ix0 - 0.3, iz0 - 0.3, ix0 + 10.3, iz0 + 18.3, ya + 6.0, 0.3, (170, 90, 60))
    _tejado(k, ix0, iz0, ix0 + 10, iz0 + 18, ya + 6.1, (170, 90, 60))
    k.deco(ix0 + 5, ya + 6.0, iz0, 6.0, 2.4, 0.5, igl)
    k.deco(ix0 + 5, ya + 8.4, iz0, 2.6, 1.4, 0.5, igl)
    k.deco(ix0 + 5, ya + 8.6, iz0 - 0.28, 1.0, 0.9, 0.1, (40, 36, 34))
    k.deco(ix0 + 5, ya + 8.7, iz0 - 0.32, 0.5, 0.6, 0.1, (196, 160, 60))
    _cruz(k, ix0 + 5, iz0, ya + 9.8, 1.2, (60, 52, 40))
    for zz in np.arange(iz0 + 3.0, iz0 + 14.0, 1.6):
        for xx in (ix0 + 2.6, ix0 + 7.6):
            k.caja(xx, ya, zz, 3.0, 0.45, 0.45, (110, 74, 46))
    k.caja(ix0 + 5, ya, iz0 + 16.4, 2.6, 1.0, 1.0, (230, 226, 210))
    k.deco(ix0 + 5, ya + 0.5, iz0 + 17.6, 4.0, 3.6, 0.2, (190, 150, 60))
    for i in range(6):
        k.deco(ix0 + 4.0 + i * 0.4, ya + 1.0, iz0 + 16.3, 0.06, 0.25, 0.06, (250, 240, 200), emis=1.0, var=0.0)
    k.luz(ix0 + 5, ya + 2.0, iz0 + 15.0, 8.0, (1.3, 0.9, 0.5))
    _foco_pared(k, ix0 + 5.5, ya + 3.9, iz0, PI)
    IGLESIA = (ix0 + 5.0, iz0 + 8.0)
    for x, z in ((ax - 35, az - 2), (ax + 38, az + 14), (ax + 5, az - 36), (ax - 18, az + 36)):
        k.arbol(x, z, alt(x, z), k.rng.uniform(7, 10), verdes=((60, 100, 50), (70, 108, 54)))
    k.caja(ax + 30, alt(ax + 30, az + 22), az + 22, 2.0, 2.4, 2.0, (40, 40, 44))
    k.pickup(ax - 2, az - 36, 0.3, (200, 200, 190), y=alt(ax - 2, az - 36))

    # ---- plantios de amapola
    for (cx, cz), r in ((AMAPOLA, 14), (AMAPOLA2, 9)):
        _amapola(k, cx - r, cz - r * 0.7, cx + r, cz + r * 0.7, alt, paso=1.25, prob=0.75)
    k.cabana(AMAPOLA[0] + 15.5, AMAPOLA[1] + 12.5, 5, 4, "s", alt(AMAPOLA[0] + 15.5, AMAPOLA[1] + 12.5))
    for i in range(3):
        x = AMAPOLA[0] - 16 + i * 1.4
        k.caja(x, alt(x, AMAPOLA[1] + 12), AMAPOLA[1] + 12, 1.0, 0.7, 0.8, (110, 84, 50))
    k.deco(AMAPOLA[0] - 17, alt(AMAPOLA[0] - 17, AMAPOLA[1] - 12), AMAPOLA[1] - 12, 1.2, 1.4, 1.2, (40, 60, 140))
    for dx, dz in ((16, -12), (-17, 10)):
        x, z = AMAPOLA[0] + dx, AMAPOLA[1] + dz
        k.caja(x, alt(x, z), z, 0.14, 3.0, 0.14, (100, 76, 52))
        _lampara(k, x, alt(x, z) + 2.9, z, 10.0, (1.3, 0.9, 0.5))

    # ---- helicoptero caido
    yh = alt(*HELI)
    _helicoptero_caido(k, HELI[0] + 2.0, HELI[1] + 2.5, yh, 0.6)
    k.fuegos.append(((HELI[0] + 0.5, yh + 1.2, HELI[1] + 1.0), 0.8))
    k.luz(HELI[0] + 0.5, yh + 2.0, HELI[1] + 1.0, 10.0, (1.4, 0.7, 0.3))
    for i in range(6):
        a = i * PI / 3 + 0.2
        x, z = HELI[0] + math.cos(a) * 9, HELI[1] + math.sin(a) * 9
        k.pino(x, z, alt(x, z) - 0.2, k.rng.uniform(4, 6))
    k.caja(HELI[0] - 5, yh, HELI[1] - 4, 1.2, 0.6, 0.8, (90, 96, 64))

    # ---- aserradero
    ys = alt(*ASERR)
    sx_, sz_ = ASERR
    for ox in (-8, -2, 4, 10):
        for oz in (-4, 4):
            k.caja(sx_ + ox, ys, sz_ + oz, 0.3, 4.2, 0.3, (100, 76, 52))
    k.deco(sx_ + 1, ys + 4.2, sz_, 20, 0.2, 10, (140, 140, 136))
    k.caja(sx_ + 1, ys, sz_, 9.0, 0.9, 1.4, (110, 84, 58))
    k.deco(sx_ + 1, ys + 0.9, sz_, 1.2, 1.0, 0.06, (180, 180, 186))
    k.caja(sx_ + 7.5, ys, sz_ - 2, 1.6, 1.2, 1.2, (60, 80, 120))
    for j in range(3):
        for i in range(4 - j):
            k.caja(sx_ - 14, ys + j * 0.65, sz_ - 6 + i * 0.68 + j * 0.34, 7.0, 0.65, 0.65, (124, 92, 60))
            k.caja(sx_ + 14, ys + j * 0.65, sz_ + 4 + i * 0.68 + j * 0.34, 7.0, 0.65, 0.65, (118, 88, 58))
    for i in range(4):
        k.caja(sx_ - 3 + i * 2.0, ys, sz_ + 9, 1.6, 0.5 + i * 0.15, 4.0, (196, 160, 110))
    k.plano(sx_ - 9, sz_ - 4, sx_ + 11, sz_ + 4, ys + 0.03, (196, 170, 120))
    k.camion(sx_ - 6, sz_ - 14, PI / 2, y=alt(sx_ - 6, sz_ - 14))
    _letrero(k, "ASERRADERO EL TIGRE", sx_ + 1, ys + 4.45, sz_ - 5.05, PI, paso=0.09, col=(240, 230, 200),
             fondo=(110, 70, 40))
    _lampara(k, sx_ + 1, ys + 4.0, sz_, 12.0)
    _lampara(k, sx_ - 8, ys + 4.0, sz_ - 4, 9.0)

    # ---- la mina
    mx_ = MINA[0]
    madera = (110, 80, 54)
    k.barda(mx_ - 2.5, -54.5, mx_ - 2.5, -36.5, 3.6, (110, 100, 86), 0.6, y=hm - 0.4)
    k.barda(mx_ + 2.5, -54.5, mx_ + 2.5, -36.5, 3.6, (110, 100, 86), 0.6, y=hm - 0.4)
    k.barda(mx_ - 8.5, -54.5, mx_ - 2.5, -54.5, 3.6, (110, 100, 86), 0.8, y=hm - 0.4)
    k.barda(mx_ + 2.5, -54.5, mx_ + 8.5, -54.5, 3.6, (110, 100, 86), 0.8, y=hm - 0.4)
    k.barda(mx_ - 8.5, -69.5, mx_ + 8.5, -69.5, 3.6, (110, 100, 86), 0.8, y=hm - 0.4)
    k.barda(mx_ - 8.5, -69.5, mx_ - 8.5, -54.5, 3.6, (110, 100, 86), 0.8, y=hm - 0.4)
    k.barda(mx_ + 8.5, -69.5, mx_ + 8.5, -54.5, 3.6, (110, 100, 86), 0.8, y=hm - 0.4)
    k.losa(mx_ - 3.0, -55.0, mx_ + 3.0, -36.0, hm + 2.8, 1.8, (104, 94, 80))
    k.losa(mx_ - 9.0, -70.0, mx_ + 9.0, -54.0, hm + 3.2, 2.0, (104, 94, 80))
    for zz in np.arange(-38.0, -54.0, -3.0):
        for sx in (-2.0, 2.0):
            k.caja(mx_ + sx, hm, zz, 0.3, 2.8, 0.3, madera)
        k.deco(mx_, hm + 2.6, zz, 4.2, 0.3, 0.35, madera)
    for sx in (-0.5, 0.5):
        k.deco(mx_ + sx, hm + 0.02, -50, 0.08, 0.08, 32, (90, 90, 96), var=0.0)
    k.caja(mx_, hm, -60.0, 1.3, 1.0, 2.0, (90, 80, 70))
    k.deco(mx_, hm + 1.0, -60.0, 1.1, 0.4, 1.8, (60, 56, 50))
    for x, z in ((mx_ - 6, -67.5), (mx_ - 3, -67.5), (mx_ + 4, -67.5), (mx_ + 6.5, -64.0)):
        k.caja(x, hm, z, 1.4, 0.9, 1.0, (110, 84, 50))
        k.cajas_paquetes(x, z, hm + 0.9, 4)
    k.caja(mx_ - 6.5, hm, -58.0, 0.9, 0.75, 2.0, (120, 90, 60))
    for zz in (-42.0, -60.0):
        k.deco(mx_, hm + 2.3, zz, 0.25, 0.25, 0.25, (255, 214, 150), emis=1.0)
        k.luz(mx_, hm + 2.0, zz, 8.0, (1.3, 0.85, 0.5))
    k.deco(mx_, hm + 2.7, -36.0, 6.4, 0.5, 0.5, madera)
    for sx in (-2.8, 2.8):
        k.deco(mx_ + sx, hm, -36.0, 0.5, 3.0, 0.5, madera)
    _letrero(k, "MINA LA ESPERANZA", mx_, hm + 3.25, -35.7, 0.0, paso=0.06, col=(240, 230, 200), fondo=(90, 64, 40))
    for xc in (mx_ - 6.5, mx_ + 6.5):
        base = min(alt(xc + dx, zc) for dx in (-3, 3) for zc in (-38, -52)) - 0.6
        k.caja(xc, base, -45.0, 7.0, hm + 5.2 - base, 17.0, (116, 102, 88), yaw=k.rng.uniform(-0.06, 0.06))
    k.deco(mx_, hm + 3.0, -35.4, 18.0, 4.0, 1.8, (112, 98, 84))
    k.deco(mx_, hm + 5.0, -52.0, 20.0, 2.6, 22.0, (106, 94, 82), yaw=0.04)
    k.deco(mx_ + 6, hm - 0.2, -31.0, 3.0, 1.2, 3.0, (120, 100, 80))

    # ---- vegetacion: pinos y encinos de la sierra, rocas
    exclu = [(PUESTO, 15), (AMATES, 40), (AMAPOLA, 18), (AMAPOLA2, 12), (HELI, 12), (ASERR, 24), (MIRADOR, 7)]
    pts = rng.uniform((-196, -176), (196, 176), (14000, 2))
    px_, pz_ = pts[:, 0], pts[:, 1]
    ok = (_dist_segs(px_, pz_, seg_ruta)[0] > 7.5) & (_dist_segs(px_, pz_, segs_otros)[0] > 4.5)
    ok &= np.abs(pz_ - _rio_barr(px_)) > 8
    for (cx, cz), r in exclu:
        ok &= np.hypot(px_ - cx, pz_ - cz) > r
    ok &= ~((np.abs(px_ - MINA[0]) < 12) & (pz_ < -26) & (pz_ > -74))
    ok &= np.hypot(px_ - BARR[0], pz_ - BARR[1]) > 7
    pts = pts[ok]
    i = 0
    while len(k.cajas) < 6930 and i < len(pts):
        x, z = float(pts[i, 0]), float(pts[i, 1])
        y = alt(x, z)
        r = k.rng.random()
        if r < 0.5:
            k.pino(x, z, y, k.rng.uniform(8, 14))
        elif r < 0.78:
            k.arbol(x, z, y, k.rng.uniform(6, 10), verdes=((70, 96, 50), (84, 106, 56), (62, 88, 46)))
        elif r < 0.88:
            k.roca(x, z, y, k.rng.uniform(0.8, 2.4))
        elif r < 0.94:
            _maguey(k, x, z, y, k.rng.uniform(0.7, 1.0))
        else:
            _arbusto(k, x, z, y, k.rng.uniform(0.8, 1.3), (96, 110, 60))
        i += 1

    rmid = ruta[len(ruta) // 2]
    puntos = [dict(clave="puesto", nombre="Puesto El Tigre", x=PUESTO[0] + 2.5, z=PUESTO[1] - 0.5, radio=12),
              dict(clave="los_amates", nombre="Los Amates", x=AMATES[0] + 0.5, z=AMATES[1] + 4.5, radio=12),
              dict(clave="iglesia", nombre="Iglesia de Los Amates", x=IGLESIA[0], z=IGLESIA[1], radio=8),
              dict(clave="amapola", nombre="Plantio de amapola", x=AMAPOLA[0], z=AMAPOLA[1], radio=16),
              dict(clave="barranca", nombre="Fondo de la barranca", x=BARR[0], z=BARR[1], radio=14),
              dict(clave="vado", nombre="El vado", x=VADO[0], z=VADO[1], radio=12),
              dict(clave="cueva", nombre="Mina La Esperanza", x=MINA[0] + 0.5, z=-61.5, radio=10),
              dict(clave="helicoptero_caido", nombre="Helicoptero caido", x=HELI[0] - 5.5, z=HELI[1] - 0.5, radio=13),
              dict(clave="mirador", nombre="El mirador", x=MIRADOR[0], z=MIRADOR[1], radio=10),
              dict(clave="camino", nombre="El camino", x=round(rmid[0], 1), z=round(rmid[1], 1), radio=14),
              dict(clave="aserradero", nombre="Aserradero El Tigre", x=ASERR[0], z=ASERR[1] - 7.5, radio=16)]
    for p in puntos:
        p.update(dueno=None, base=False)
    yaw_m = math.atan2(1.0, -0.3)
    militares = [(PUESTO[0] + dx, PUESTO[1] + dz, yaw_m) for dx in (-2.0, 1.0, 4.0, 7.0) for dz in (-3.5, -1.0, 1.5, 4.0)]
    narcos = [(AMATES[0] + dx, AMATES[1] + dz, k.rng.uniform(-PI, PI), "guardian" if j % 2 else "rondador", None)
              for j, (dx, dz) in enumerate(((-12, 0), (12, 2), (0, -14), (0, 12), (-14, -14), (14, -14), (22, 0)))]
    narcos += [(IGLESIA[0], IGLESIA[1] - 12, PI, "guardian", None),
               (AMAPOLA[0] - 8, AMAPOLA[1] + 11, PI, "guardian", None), (AMAPOLA[0] + 10, AMAPOLA[1] - 11, 0.0, "rondador", None),
               (AMAPOLA[0] + 15.5, AMAPOLA[1] + 8.5, PI, "guardian", None), (AMAPOLA2[0], AMAPOLA2[1] + 10, PI, "rondador", None),
               (MINA[0] + 0.5, -61.5, 0.0, "guardian", None), (MINA[0] + 5.5, -65.5, 0.0, "guardian", None),
               (MINA[0] + 0.5, -29.5, 0.0, "rondador", None),
               (ASERR[0] - 4, ASERR[1] - 7, PI, "guardian", None), (ASERR[0] + 8, ASERR[1] + 8, PI, "rondador", None),
               (ASERR[0] - 20, ASERR[1] + 2, -PI / 2, "guardian", None),
               (HELI[0] - 8, HELI[1] - 8, PI, "rondador", None), (VADO[0] + 8, VADO[1] - 8, PI, "guardian", None),
               (BARR[0] + 6, BARR[1], -PI / 2, "rondador", None), (MIRADOR[0] + 4, MIRADOR[1] + 4, PI, "rondador", None),
               (rmid[0] + 6, rmid[1] + 6, PI, "rondador", None), (AMATES[0] - 30, AMATES[1] + 30, PI, "rondador", None)]
    vehiculos = [("humvee", ruta[1][0], ruta[1][1] + 4.0, math.atan2(ruta[2][0] - ruta[1][0], ruta[2][1] - ruta[1][1]), 0),
                 ("tecnica", 99.5, -92.5, PI / 2, 1), ("tecnica", AMATES[0] + 8, AMATES[1] - 32, 0.0, 1),
                 ("suv", ASERR[0] + 14, ASERR[1] - 14, -PI / 2, 1)]
    campana = dict(lugar="Sierra de Guerrero", rutas={"camino": _comprobar_ruta(ruta)})
    return Nivel(
        nombre="La Barranca del Tigre",
        descripcion="Tarde calurosa. Sierra de Guerrero: una barranca profunda, plantíos de amapola y el pueblo "
                    "de Los Amates.",
        cajas=k.cajas, limites=(XA, XB, ZA, ZB), terreno=ter, color_terreno=color,
        militares=militares, narcos=narcos,
        cielo=(0.76, 0.74, 0.68), niebla_dens=0.004,
        sol_dir=_norm((0.6, -0.55, -0.4)), sol_color=(1.25, 1.02, 0.78), ambiente=(0.42, 0.42, 0.46),
        suelo_color=(0.46, 0.38, 0.26), vista=120.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.0,
        hora=(16, 25, 0), gps="N 17°38'10\"  W 100°15'47\"", sonido="viento",
        centro=(0.0, 20.0), orbita=(90.0, 50.0), grano=0.045, puntos=puntos, vehiculos=vehiculos, campana=campana)


MAPAS_A = {"oaxaca": nivel_oaxaca, "cuartel": nivel_cuartel, "selva": nivel_selva, "barranca": nivel_barranca}
