"""Mapas de la campana (parte B): Carretera de la Frontera Chica, Puerto Ventura y Rancho El Mirador.

Convenciones:
  * x crece hacia el este, z hacia el norte; yaw 0 mira a +z, yaw pi/2 mira a +x.
  * todo lo que se camina en alto es terreno (los personajes no saltan ni trepan cajas).
  * las puertas de 1.5 m se centran en coordenadas x.5 (centros de la rejilla de navegacion de 1 m).
  * `campana["rutas"]` son listas de waypoints (x, z) a 8-15 m entre si, aptas para un convoy de humvees.
"""
import math

import numpy as np

from .fisica import Terreno
from .niveles import Constructor, Nivel, _alin, _aplanar, _dist_segs, _norm, _suave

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


def _letrero(k, texto, x, y, z, yaw, paso=0.2, col=(240, 230, 200), emis=0.0):
    """Texto de pixeles sobre un plano vertical que mira hacia `yaw` (se lee de izquierda a derecha
    para quien lo mira de frente). Las filas de pixeles contiguos se funden en una sola caja."""
    rx, rz = math.cos(yaw), -math.sin(yaw)          # derecha de quien lo mira (la derecha de +z es -x)
    n = len(texto)
    ancho = n * 4 * paso - paso
    for i, ch in enumerate(texto.upper()):
        filas = _FUENTE.get(ch, _FUENTE[" "])
        for fr, fila in enumerate(filas):
            c = 0
            while c < 3:
                if fila[c] != "1":
                    c += 1
                    continue
                c1 = c
                while c1 + 1 < 3 and fila[c1 + 1] == "1":
                    c1 += 1
                u = -ancho / 2 + (i * 4 + (c + c1 + 1) / 2) * paso
                w = (c1 - c + 1) * paso * 0.92
                k.deco(x + rx * u, y + (4 - fr) * paso, z + rz * u, w, paso * 0.9, 0.05, col, yaw=yaw, var=0.0,
                       emis=emis)
                c = c1 + 1


def _remuestrear(pts, paso):
    """Puntos a distancia `paso` a lo largo de una polilinea (incluye el primero y el ultimo)."""
    pts = [tuple(map(float, p)) for p in pts]
    seg = [math.dist(a, b) for a, b in zip(pts[:-1], pts[1:])]
    total = sum(seg)
    n = max(1, round(total / paso))
    paso = total / n
    out, acum, i = [], 0.0, 0
    for k in range(n + 1):
        s = k * paso
        while i < len(seg) - 1 and acum + seg[i] < s - 1e-9:
            acum += seg[i]
            i += 1
        t = 0.0 if seg[i] == 0 else min(1.0, (s - acum) / seg[i])
        a, b = pts[i], pts[i + 1]
        out.append((round(a[0] + (b[0] - a[0]) * t, 2), round(a[1] + (b[1] - a[1]) * t, 2)))
    return out


def _suavizar(pts, iter_=3):
    """Chaikin: redondea las esquinas de una polilinea conservando los extremos."""
    pts = [tuple(p) for p in pts]
    for _ in range(iter_):
        nuevo = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            nuevo.append((0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]))
            nuevo.append((0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1]))
        nuevo.append(pts[-1])
        pts = nuevo
    return pts


def _aplanar_rect(H, X, Z, x0, z0, x1, z1, caida, h):
    d = np.maximum(np.maximum(x0 - X, X - x1), np.maximum(z0 - Z, Z - z1))
    w = _suave(d / caida)
    return h + (H - h) * w


def _dist_rej(X, Z, segs, margen, alturas=None):
    """Como _dist_segs pero sobre una malla regular y solo cerca de cada segmento (rapido).
    Fuera del margen la distancia vale 1e6. Con `alturas` (una por vertice de la polilinea, segs consecutivos)
    devuelve tambien la altura interpolada del eje en el punto proyectado."""
    xs, zs = X[0, :], Z[:, 0]
    d = np.full(X.shape, 1e6)
    qx, qz = X.astype("f8").copy(), Z.astype("f8").copy()
    hc = np.zeros(X.shape)
    for k, ((ax, az), (bx, bz)) in enumerate(segs):
        i0 = int(np.searchsorted(xs, min(ax, bx) - margen))
        i1 = int(np.searchsorted(xs, max(ax, bx) + margen))
        j0 = int(np.searchsorted(zs, min(az, bz) - margen))
        j1 = int(np.searchsorted(zs, max(az, bz) + margen))
        if i1 <= i0 or j1 <= j0:
            continue
        px, pz = X[j0:j1, i0:i1], Z[j0:j1, i0:i1]
        dx, dz = bx - ax, bz - az
        t = np.clip(((px - ax) * dx + (pz - az) * dz) / max(1e-9, dx * dx + dz * dz), 0, 1)
        cx, cz = ax + t * dx, az + t * dz
        dd = np.hypot(px - cx, pz - cz)
        sd = d[j0:j1, i0:i1]
        m = dd < sd
        sd[m] = dd[m]
        qx[j0:j1, i0:i1][m] = cx[m]
        qz[j0:j1, i0:i1][m] = cz[m]
        if alturas is not None:
            hc[j0:j1, i0:i1][m] = (alturas[k] + t * (alturas[k + 1] - alturas[k]))[m]
    return d, qx, qz, hc


def _perfil(ter, pl, sigma):
    """Alturas del terreno a lo largo de una polilinea, suavizadas (sigma en metros)."""
    pts = np.array(pl, dtype="f8")
    h = ter.altura_vec(pts[:, 0], pts[:, 1])
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
    out = np.empty_like(h)
    for i in range(len(h)):
        w = np.exp(-0.5 * ((s - s[i]) / sigma) ** 2)
        out[i] = (w * h).sum() / w.sum()
    return out


def _caminos_h(H, X, Z, ter, polis, ancho, caida, margen=None, sigma=30.0, fijos=()):
    """Aplana la seccion transversal de unos caminos con un perfil longitudinal suave.
    `fijos`: [(x, z, h, radio)] fuerza la altura del perfil cerca de esos puntos."""
    margen = margen if margen is not None else ancho + caida + 4
    d = np.full(X.shape, 1e6)
    hc = np.zeros(X.shape)
    for pl in polis:
        alt = _perfil(ter, pl, sigma)
        pts = np.array(pl)
        for fx, fz, fh, fr in fijos:
            w = _suave((np.hypot(pts[:, 0] - fx, pts[:, 1] - fz) - fr) / 90.0)
            alt = fh + (alt - fh) * w
        dd, _, _, hh = _dist_rej(X, Z, _segs(pl), margen, alt)
        m = dd < d
        d[m] = dd[m]
        hc[m] = hh[m]
    w = _suave((d - ancho) / caida)
    return hc + (H - hc) * w, d


def _segs(pl):
    return list(zip(pl[:-1], pl[1:]))


def _mezquite(k, x, z, y, h):
    """Mezquite: tronco torcido y copa baja, aplanada y de verde seco."""
    k.caja(x, y - 0.3, z, 0.3, h * 0.45 + 0.3, 0.3, (88, 70, 52))
    v = k.rng.choice([(104, 112, 60), (92, 104, 58), (118, 120, 70), (84, 96, 54)])
    a = h * k.rng.uniform(0.9, 1.3)
    yaw = k.rng.uniform(0, 1.5)
    k.caja(x, y + h * 0.42, z, a, h * 0.3, a * 0.8, v, yaw=yaw, solida=False, bala=False, vista=True)
    k.deco(x + 0.3, y + h * 0.66, z, a * 0.6, h * 0.2, a * 0.6, v, yaw=yaw + 0.8)


def _matorral(k, x, z, y):
    v = k.rng.choice([(120, 116, 70), (104, 104, 62), (132, 120, 78)])
    s = k.rng.uniform(0.6, 1.3)
    k.caja(x, y - 0.1, z, s * 1.2, s * 0.7, s, v, yaw=k.rng.uniform(0, 3), solida=False, bala=False, vista=True,
           var=0.1)


def _llantas(k, x, z, y, n=4):
    for i in range(n):
        k.caja(x + k.rng.uniform(-0.3, 0.3), y + i * 0.28, z + k.rng.uniform(-0.3, 0.3), 0.75, 0.28, 0.75,
               (26, 26, 26), yaw=k.rng.uniform(0, 1.5), var=0.05)


def _farol(k, x, z, y, alto=5.5, col_luz=(1.25, 0.85, 0.5), radio=16.0, dir_=0.0, brazo=1.0):
    k.poste(x, z, y=y, altura=alto, brazo=brazo, dir_brazo=dir_, luz=False)
    bx, bz = math.sin(dir_) * brazo, math.cos(dir_) * brazo
    k.luz(x + bx, y + alto - 0.6, z + bz, radio, col_luz)


def _lampara(k, x, y, z, radio=10.0, col=(1.3, 1.0, 0.7), tam=0.4):
    """Foco emisivo colgado + luz puntual."""
    k.deco(x, y, z, tam, 0.12, tam, (255, 230, 170), emis=1.0, var=0.0)
    k.luz(x, y - 0.3, z, radio, col)


_REJ = [0.0, 0.0, 1.0]   # origen x, origen z y celda de la rejilla de navegacion del mapa en construccion


def _rejilla(xmin, zmin, celda):
    _REJ[:] = [xmin, zmin, celda]


def _sx(v):
    """Lleva una coordenada x al centro de celda mas cercano: un muro delgado ahi siempre bloquea esa columna."""
    o, c = _REJ[0], _REJ[2]
    return o + c * (round((v - o) / c - 0.5) + 0.5)


def _sz(v):
    o, c = _REJ[1], _REJ[2]
    return o + c * (round((v - o) / c - 0.5) + 0.5)


def _costales(k, x, z, y, largo, yaw):
    """Parapeto de costales (0.85 m de fondo para que la rejilla de 1.5 m lo vea siempre)."""
    for i in range(2):
        k.caja(x, y + i * 0.4, z, largo, 0.4, 0.85 - i * 0.15, (150, 135, 95), yaw=yaw, var=0.1)


DW = 2.3        # ancho de puerta: pasa siempre al menos una celda con rejillas de 1 o 1.5 m


def _casa(k, x0, z0, x1, z1, alto, color, frente="s", y=0.0, techo=(100, 95, 90), noche=False, pretil=False,
          divisiones=True, muebles=True, puerta_trasera=True, piso=(150, 138, 118), entrable=True):
    """Como Constructor.casa pero con puertas de 2.3 m (no dependen de la alineacion de la rejilla)."""
    if not entrable:
        k.casa(x0, z0, x1, z1, alto, color, frente=frente, entrable=False, y=y, techo=techo, noche=noche,
               pretil=pretil)
        return
    x0, x1, z0, z1 = _sx(x0), _sx(x1), _sz(z0), _sz(z1)
    ancho, fondo = x1 - x0, z1 - z0
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    L, cara = k._cara(frente, x0, z0, x1, z1)
    p_enc = 0.35 if noche else 0.0
    interior = tuple(min(255, int(c * 1.08) + 10) for c in color)
    k.plano(x0, z0, x1, z1, y + 0.01, piso)

    def hueco(a0, a1, frac):
        c = a0 + (a1 - a0) * frac
        c = min(max(c, a0 + DW / 2 + 0.35), a1 - DW / 2 - 0.35)
        return [(c - DW / 2 - a0, DW)]

    horiz = frente in "sn"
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
            if lg >= 8:
                ve = [(0.5, 1.2), (lg - 1.7, 1.2)]
        elif es_t:
            if puerta_trasera and lg >= 4.5:
                pu = hueco(s0, s1, 0.75)
            if lg >= 8:
                ve = [(0.6, 1.2)]
        elif lg >= 5:
            ve = [(lg / 2 - 0.6, 1.2)]
        k.muro(a1, b1, a2, b2, alto, color, 0.2, y=y, puertas=pu, ventanas=ve)
        if es_f:
            for pp, w in ve:
                if k.rng.random() < p_enc:
                    cara(pp + w / 2, y + 1.0, w, 1.0, (240, 200, 130), 1.0)
    prof = fondo if horiz else ancho
    if divisiones and prof >= 7:
        if horiz:
            zm = _sz(cz)
            k.muro(x0, zm, x1, zm, alto, interior, 0.15, y=y, puertas=hueco(x0, x1, 0.3))
        else:
            xm = _sx(cx)
            k.muro(xm, z0, xm, z1, alto, interior, 0.15, y=y, puertas=hueco(z0, z1, 0.3))
    if pretil:
        k.caja(cx, y + alto, cz, ancho + 0.1, 0.2, fondo + 0.1, techo)
        k._pretil(x0, z0, x1, z1, y + alto + 0.2, color)
    else:
        k.techo(x0, z0, x1, z1, y + alto, techo, 0.2, 0.3)
    if muebles:
        if horiz:
            mx = x0 + 0.8
            mz = (z1 - 0.7) if frente == "s" else (z0 + 0.7)
        else:
            mz = z0 + 0.8
            mx = (x1 - 0.7) if frente == "o" else (x0 + 0.7)
        k.caja(mx, y, mz, 0.9, 0.75, 0.9, (110, 75, 45))


def _cabana(k, px, pz, ancho, fondo, puerta_lado, y, madera=(112, 80, 54), lamina=(145, 145, 140)):
    """Cabana de madera con puerta de 2.3 m."""
    xa, xb, za, zb = _sx(px - ancho / 2), _sx(px + ancho / 2), _sz(pz - fondo / 2), _sz(pz + fondo / 2)
    ancho, fondo = xb - xa, zb - za
    k.plano(xa, za, xb, zb, y, (95, 70, 50))
    pu_x, pu_z = [(ancho / 2 - DW / 2, DW)], [(fondo / 2 - DW / 2, DW)]
    k.muro(xa, za, xb, za, 2.6, madera, 0.15, y=y, puertas=pu_x if puerta_lado == "s" else (),
           ventanas=[(0.5, 1.0)] if puerta_lado != "s" else ())
    k.muro(xa, zb, xb, zb, 2.6, madera, 0.15, y=y, puertas=pu_x if puerta_lado == "n" else (),
           ventanas=[(ancho - 1.5, 1.0)] if puerta_lado != "n" else ())
    k.muro(xa, za, xa, zb, 2.6, madera, 0.15, y=y, puertas=pu_z if puerta_lado == "o" else (),
           ventanas=[(0.5, 1.0)] if puerta_lado != "o" else ())
    k.muro(xb, za, xb, zb, 2.6, madera, 0.15, y=y, puertas=pu_z if puerta_lado == "e" else ())
    k.techo(xa, za, xb, zb, y + 2.6, lamina, 0.08, 0.5)
    mx = xb - 0.7 if puerta_lado != "e" else xa + 0.7
    mz = zb - 0.6 if puerta_lado != "n" else za + 0.6
    k.caja(mx, y, mz, 0.8, 0.75, 0.6, madera)
    k.cajas_paquetes(mx, mz, y + 0.75, 4)


def _verificar_libre(n, nombre):
    """Sin uso en tiempo de juego: ayuda para depurar (ver scripts de validacion)."""
    return nombre


# ====================================================================== mapa 1: carretera
def _zc(x):
    """Eje de la carretera federal (z en funcion de x)."""
    return 10.0 * np.sin(0.008 * x) + 38.0 * np.exp(-((x - 215.0) / 50.0) ** 2)


def _rio_c(z):
    return 92.0 + 8.0 * np.sin(0.02 * z)


def nivel_carretera():
    k = Constructor(801)
    XA, XB, ZA, ZB = -400.0, 400.0, -130.0, 130.0
    _rejilla(XA, ZA, 1.5)
    x0, z0, celda = -440.0, -170.0, 2.0
    nx, nz = 440, 170
    xs = x0 + np.arange(nx + 1) * celda
    zs = z0 + np.arange(nz + 1) * celda
    X, Z = np.meshgrid(xs, zs)

    def zc(x):
        return float(_zc(x))

    RETEN = (-365.0, zc(-365.0))
    GAS = (-285.0, zc(-285.0) - 22.0)
    CASETA = (-185.0, zc(-185.0))
    POBLADO = (-60.0, 38.0)
    PLAZA = (-30.0, 60.0)
    XR = float(_rio_c(zc(93.0)))
    PUENTE = (XR, zc(XR))
    RANCHO = (140.0, 95.0)
    LOMA = (215.0, 20.0)
    CURVA = (215.0, zc(215.0))
    DESTINO = (372.0, zc(372.0))

    # ---------------------------------------------------------------- polilineas
    hx = np.arange(-440.0, 441.0, 5.0)
    carretera = [(float(x), zc(x)) for x in hx]
    seg_hw = _segs(carretera)
    desvio_pl = [(-150.0, zc(-150.0)), (-132.0, zc(-132.0)), (-114.0, 0.0), (-98.0, 18.0), (-84.0, 32.0),
                 (-70.0, 38.0), (-4.0, 38.0), (10.0, 30.0), (24.0, 14.0), (38.0, zc(38.0) + 2.0),
                 (52.0, zc(52.0)), (66.0, zc(66.0))]
    desvio = _suavizar(desvio_pl, 3)
    seg_dv = _segs(desvio)
    cam_rancho = [(140.0, zc(140.0)), (138.0, 40.0), (134.0, 62.0), (138.0, 82.0)]
    callejones = [[(-48.0, 38.0), (-48.0, 100.0)], [(-12.0, 38.0), (-12.0, 100.0)], [(-90.0, 38.0), (-90.0, 72.0)],
                  [(-90.0, 72.0), (20.0, 72.0)]]
    seg_tierra = _segs(cam_rancho) + [s for c in callejones for s in _segs(c)]

    # ---------------------------------------------------------------- terreno
    H = (2.5 * np.sin(X * 0.013 + 1.0) * np.cos(Z * 0.017) + 1.0 * np.sin(X * 0.031 + Z * 0.027)
         + 0.5 * np.sin(X * 0.11) * np.cos(Z * 0.09))
    H = H + np.clip(np.abs(Z) - 95, 0, None) * 0.45 + 6 * np.exp(-((X + 220) ** 2 + (Z - 120) ** 2) / (2 * 40 ** 2))
    H = H + 9 * np.exp(-((X - 40) ** 2 + (Z + 125) ** 2) / (2 * 45 ** 2))
    H = H + np.clip(np.abs(X) - 400, 0, None) * 0.4
    H = H + 15 * np.exp(-((X - LOMA[0]) ** 2 + (Z - LOMA[1] + 4) ** 2) / (2 * 22 ** 2))
    H = H + 10 * np.exp(-((X - 240) ** 2 + (Z - 95) ** 2) / (2 * 26 ** 2))
    ter0 = Terreno(x0, z0, celda, H)
    perfil_hw = _perfil(ter0, carretera, 35.0)
    h_hw = lambda x: float(np.interp(x, hx, perfil_hw))  # noqa: E731
    fijos = [(RETEN[0], RETEN[1], h_hw(RETEN[0]), 30), (CASETA[0], CASETA[1], h_hw(CASETA[0]), 34),
             (DESTINO[0], DESTINO[1], h_hw(DESTINO[0]), 30)]
    h_pue = _altura_en(ter0, -40, 50)
    for (cx, cz), r in [(RETEN, 30), (RANCHO, 30), (LOMA, 11), (DESTINO, 24)]:
        H = _aplanar(H, X, Z, cx, cz, r, 12, h_hw(cx) if cx != LOMA[0] and cx != RANCHO[0]
                     else _altura_en(ter0, cx, cz))
    H = _aplanar(H, X, Z, GAS[0], GAS[1], 24, 14, h_hw(GAS[0]))
    H = _aplanar_rect(H, X, Z, -215, -34, -155, 14, 10, h_hw(CASETA[0]))
    H = _aplanar_rect(H, X, Z, -95, 12, 24, 104, 14, h_pue)
    H = _aplanar_rect(H, X, Z, 378, -60, 410, 60, 8, h_hw(384.0))
    H, d_hw = _caminos_h(H, X, Z, ter0, [carretera], 8.0, 8.0, margen=64.0, sigma=35.0, fijos=fijos)
    ter0 = Terreno(x0, z0, celda, H)
    fijos_dv = [(-70.0, 38.0, h_pue, 2.0), (-4.0, 38.0, h_pue, 2.0)]
    H, d_dv = _caminos_h(H, X, Z, ter0, [desvio], 6.0, 6.0, sigma=14.0, fijos=fijos_dv)
    ter0 = Terreno(x0, z0, celda, H)
    H, d_ti = _caminos_h(H, X, Z, ter0, [cam_rancho] + callejones, 3.5, 5.0, sigma=10.0)
    # paredes de roca de la curva de la emboscada
    vent = _suave((40 - np.abs(X - 217)) / 12)
    norte = np.where(Z > _zc(X), 1.0, 0.45)
    pared = 6.5 * norte * _suave((d_hw - 9.5) / 2.2) * _suave((60 - d_hw) / 20) * vent
    H = H + pared
    # arroyo seco (el puente es terraplen: la calzada sigue siendo terreno)
    dr = np.abs(X - _rio_c(Z))
    corte = 4.2 * _suave((13 - dr) / 4.5)
    en_puente = d_hw < 7.6
    H = np.where(en_puente, H, H - corte)
    ter = Terreno(x0, z0, celda, H)
    alt = ter.altura
    # campos auxiliares para el color (interpolados por el mismo Terreno)
    f_hw = Terreno(x0, z0, celda, d_hw)
    f_dv = Terreno(x0, z0, celda, d_dv)
    f_ti = Terreno(x0, z0, celda, d_ti)
    rng = np.random.default_rng(81)

    def lado_de(x, off):
        """Punto a `off` metros del eje (perpendicular, + = norte) y rumbo de la carretera en x."""
        m = (zc(x + 0.5) - zc(x - 0.5))
        L = math.hypot(1.0, m)
        return x - off * m / L, zc(x) + off / L, math.atan2(1.0, m)


    def color(cx, cz, h, ny):
        desierto = np.array((176, 150, 108)) / 255
        seco = np.array((158, 140, 96)) / 255
        verde = np.array((132, 128, 82)) / 255
        roca = np.array((136, 112, 90)) / 255
        asfalto = np.array((62, 62, 64)) / 255
        acot = np.array((112, 106, 96)) / 255
        tierra = np.array((150, 118, 84)) / 255
        empedrado = np.array((128, 116, 104)) / 255
        arena = np.array((196, 178, 140)) / 255
        concreto = np.array((150, 148, 140)) / 255
        n = np.sin(cx * 0.05) * np.cos(cz * 0.043) + 0.6 * np.sin(cx * 0.17 + cz * 0.11)
        col = np.where((n > 0.4)[:, None], verde, np.where((n < -0.6)[:, None], seco, desierto))
        dr = np.abs(cx - _rio_c(cz))[:, None]
        col = np.where(dr < 7.5, arena, col)
        dti = f_ti.altura_vec(cx, cz)[:, None]
        col = np.where(dti < 3.3, tierra, col)
        ddv = f_dv.altura_vec(cx, cz)[:, None]
        pueblo = ((cx > -95) & (cx < 22) & (cz > 20) & (cz < 50))[:, None]
        col = np.where((ddv < 5.5) & pueblo, empedrado, np.where(ddv < 4.0, tierra, col))
        plaza = ((cx > -46) & (cx < -14) & (cz > 46) & (cz < 74))[:, None]
        col = np.where(plaza, concreto * 1.02, col)
        caseta = ((cx > -212) & (cx < -158) & (np.abs(cz - CASETA[1]) < 22))[:, None]
        gas = ((cx > -306) & (cx < -264) & (cz < GAS[1] + 12) & (cz > GAS[1] - 20))[:, None]
        reten = ((np.abs(cx - RETEN[0]) < 16) & (cz > RETEN[1] + 8) & (cz < RETEN[1] + 34))[:, None]
        base = (cx > 382)[:, None]
        col = np.where(caseta | gas | base, concreto, col)
        col = np.where(reten, tierra, col)
        dhw = f_hw.altura_vec(cx, cz)[:, None]
        col = np.where(dhw < 7.2, acot, col)
        col = np.where(dhw < 5.4, asfalto, col)
        col = np.where(caseta & (dhw < 7.2), asfalto, col)
        col = np.where((ny < 0.78)[:, None], roca, col)
        return col * rng.uniform(0.93, 1.06, (len(cx), 1))

    asf_y = lambda x, z: alt(x, z)  # noqa: E731
    ocupado = []          # (x0, z0, x1, z1) zonas sin vegetacion

    def libre_de(x, z, m=0.0):
        return not any(a - m <= x <= c + m and b - m <= z <= d + m for a, b, c, d in ocupado)

    # ---------------------------------------------------------------- marcas viales, postes de luz y telefono
    blanco, amarillo = (226, 224, 214), (226, 184, 52)
    x = -398.0
    while x < 398:
        z1, z2 = zc(x), zc(x + 4.0)
        yaw = math.atan2(4.0, z2 - z1)
        mx, mz = x + 2.0, (z1 + z2) / 2
        if not (-212 < mx < -158):
            k.deco(mx, alt(mx, mz) - 0.02, mz, 0.14, 0.08, 2.6, amarillo, yaw=yaw, var=0.0)
        L = math.hypot(4.0, z2 - z1)
        nxv, nzv = -(z2 - z1) / L, 4.0 / L          # normal hacia el norte
        for lado in (-1, 1):
            px, pz = mx + nxv * lado * 5.25, mz + nzv * lado * 5.25
            k.deco(px, min(alt(px, pz), alt(x, zc(x)), alt(x + 4, zc(x + 4))) - 0.02, pz, 0.14, 0.12, L + 0.1, blanco, yaw=yaw, var=0.0)
        x += 4.0
    # postes de telefono (madera, lado norte) con cables
    prev = None
    for x in np.arange(-390, 391, 32.0):
        x = float(x)
        if -215 < x < -155 or 80 < x < 108:
            prev = None
            continue
        pz = zc(x) + 11.5
        if 190 < x < 245:
            pz = zc(x) - 11.5 + (0 if x < 0 else 0)
            prev = None
            continue
        y = alt(x, pz)
        k.caja(x, y - 0.3, pz, 0.22, 8.3, 0.22, (96, 74, 52))
        k.deco(x, y + 7.4, pz, 1.6, 0.1, 0.1, (96, 74, 52))
        if prev is not None:
            ax, az, ay = prev
            L = math.hypot(x - ax, pz - az)
            k.deco((x + ax) / 2, (y + ay) / 2 + 7.2, (pz + az) / 2, 0.03, 0.03, L, (30, 30, 30),
                   yaw=math.atan2(x - ax, pz - az), var=0.0)
        prev = (x, pz, y)
    # cercas de alambre (postes) a ambos lados
    for x in np.arange(-396, 396, 6.0):
        x = float(x)
        if -215 < x < -155 or 76 < x < 110 or -100 < x < 30 or 186 < x < 250 or x > 376 or abs(x - RETEN[0]) < 20:
            continue
        for lado in (-1, 1):
            pz = zc(x) + lado * 15.0
            if lado < 0 and -310 < x < -260:
                continue
            if lado > 0 and 130 < x < 150:
                continue
            k.deco(x, alt(x, pz) - 0.1, pz, 0.1, 1.4, 0.1, (110, 90, 64))
            if int(x) % 12 == 0:
                z2 = zc(x + 6) + lado * 15.0
                k.deco(x + 3, alt(x, pz) + 1.0, (pz + z2) / 2, 0.02, 0.02, 6.0, (60, 60, 60),
                       yaw=math.atan2(6, z2 - pz), var=0.0)
                k.deco(x + 3, alt(x, pz) + 0.6, (pz + z2) / 2, 0.02, 0.02, 6.0, (60, 60, 60),
                       yaw=math.atan2(6, z2 - pz), var=0.0)
    # senales de kilometro y senalamientos
    for i, x in enumerate((-330.0, -240.0, -130.0, 40.0, 160.0, 290.0)):
        pz = zc(x) - 8.0
        y = alt(x, pz)
        k.caja(x, y, pz, 0.1, 1.2, 0.1, (200, 200, 200))
        k.deco(x, y + 1.2, pz, 0.05, 0.6, 0.45, (40, 110, 60))
        _letrero(k, str(112 + i * 9), x - 0.04, y + 1.27, pz, -PI / 2, paso=0.06, col=(240, 240, 240))
    for x, txt in ((-345.0, "ALTO"), (-215.0, "CASETA 1 KM"), (-141.0, "SAN ISIDRO"), (70.0, "PUENTE"),
                   (180.0, "CURVA PELIGROSA"), (330.0, "ZONA MILITAR")):
        pz = zc(x) + (8.5 if x != -141.0 else -8.5)
        y = alt(x, pz)
        for dx in (-1.4, 1.4):
            k.caja(x + dx, y, pz, 0.12, 2.6, 0.12, (170, 170, 170))
        k.deco(x, y + 2.2, pz, len(txt) * 0.26 + 0.6, 1.0, 0.06, (36, 96, 60) if x < 300 else (200, 160, 30))
        _letrero(k, txt, x, y + 2.35, pz - 0.05, PI, paso=0.065, col=(240, 240, 240))

    # ---------------------------------------------------------------- reten militar (oeste)
    rx, rz = RETEN
    y = alt(rx, rz)
    ocupado.append((rx - 30, rz - 30, rx + 30, rz + 36))
    for dx in (-8.0, 8.0):
        for lado in (-1, 1):
            _costales(k, rx + dx, rz + lado * 8.6, alt(rx + dx, rz + lado * 8.6), 3.0, 0.0)
            _costales(k, rx + dx + lado * 1.4, rz + lado * 10.0, alt(rx + dx, rz + lado * 10), 2.6, PI / 2)
    for i, dx in enumerate((-14.0, -4.0, 4.0, 14.0)):
        lado = 1 if i % 2 else -1
        pz = rz + lado * 7.0
        k.caja(rx + dx, alt(rx + dx, pz), pz, 2.4, 0.85, 0.6, (176, 172, 160))
        k.deco(rx + dx, alt(rx + dx, pz) + 0.85, pz, 2.4, 0.06, 0.4, (176, 172, 160))
    # plumas levantadas y conos
    for lado in (-1, 1):
        pz = rz + lado * 7.6
        k.caja(rx, alt(rx, pz), pz, 0.4, 1.1, 0.4, (60, 64, 50))
        for i in range(6):
            k.deco(rx, alt(rx, pz) + 1.1 + i * 0.7, pz, 0.12, 0.7, 0.12, (220, 40, 30) if i % 2 else (235, 235, 235))
    for dx in (-24, -20, 18, 22):
        for lado in (-1, 1):
            pz = rz + lado * 4.8
            k.deco(rx + dx, alt(rx + dx, pz), pz, 0.3, 0.6, 0.3, (240, 110, 30))
    # caseta de revision (sur) y carpas (norte)
    _cabana(k, rx + 2, rz - 15, 4, 4, "n", alt(rx + 2, rz - 15), madera=(96, 102, 74), lamina=(88, 94, 66))
    for dx in (-10, 0, 10):
        px, pz = rx + dx, rz + 26
        k.carpa(px, pz, alt(px, pz), 5.0, 6.5)
    k.carpa(rx - 12, rz + 15, alt(rx - 12, rz + 15), 4.0, 4.0, (96, 100, 70))
    px, pz = rx + 13, rz + 14
    k.caja(px, alt(px, pz), pz, 0.12, 8, 0.12, (190, 190, 190))
    k.deco(px + 0.75, alt(px, pz) + 6.9, pz, 1.4, 0.9, 0.04, (30, 120, 60))
    k.deco(px + 0.75, alt(px, pz) + 7.05, pz, 0.46, 0.6, 0.05, (240, 240, 240))
    for i in range(5):
        px, pz = rx + 18 + (i % 3) * 1.2, rz + 22 + (i // 3) * 1.2
        k.caja(px, alt(px, pz), pz, 1.1, 1.1, 1.1, (90, 96, 64))
    k.camion(rx - 20, rz + 20, PI / 2, y=alt(rx - 20, rz + 20))
    for dx, lado in ((-12, -1), (12, 1), (-12, 1), (12, -1)):
        _farol(k, rx + dx, rz + lado * 9.5, alt(rx + dx, rz + lado * 9.5), 6.0, dir_=PI if lado > 0 else 0.0)
    k.deco(rx - 3, y + 2.4, rz - 9.3, 3.4, 1.0, 0.08, (200, 30, 30))
    _letrero(k, "ALTO", rx - 3, y + 2.55, rz - 9.38, PI, paso=0.13, col=(250, 250, 250))
    _letrero(k, "RETEN MILITAR", rx - 3, y + 1.6, rz - 9.38, PI, paso=0.06, col=(250, 250, 250))
    k.deco(rx - 3, y + 1.4, rz - 9.3, 3.4, 0.6, 0.06, (60, 66, 48))
    for dx in (-4.6, -1.4):
        k.caja(rx + dx, y, rz - 9.3, 0.12, 2.4, 0.12, (90, 90, 90))

    # ---------------------------------------------------------------- gasolinera abandonada
    gx, gz = GAS
    gy = alt(gx, gz)
    ocupado.append((gx - 24, gz - 22, gx + 24, gz + 18))
    k.plano(gx - 20, gz - 16, gx + 20, gz + 13, gy + 0.02, (138, 136, 130))
    # techumbre sobre bombas
    for sx in (-6.5, 6.5):
        for sz in (-2.5, 2.5):
            k.caja(gx + sx, gy, gz + 4 + sz, 0.45, 5.2, 0.45, (200, 200, 196))
    k.caja(gx, gy + 5.2, gz + 4, 17.0, 0.5, 8.5, (230, 228, 220))
    k.deco(gx, gy + 5.25, gz + 8.28, 17.0, 0.5, 0.06, (40, 120, 70))
    k.deco(gx, gy + 5.25, gz - 0.28, 17.0, 0.5, 0.06, (40, 120, 70))
    for sx in (-4.0, 0.0, 4.0):
        k.caja(gx + sx, gy, gz + 4, 1.0, 0.2, 3.6, (170, 166, 158))
        k.caja(gx + sx, gy + 0.2, gz + 4, 0.7, 1.5, 0.5, (40, 120, 70) if sx else (180, 40, 40))
        k.deco(gx + sx, gy + 1.15, gz + 4.26, 0.4, 0.3, 0.04, (30, 30, 30))
        _lampara(k, gx + sx, gy + 5.0, gz + 4, 11.0, (1.2, 1.15, 1.0), 0.8)
    # tienda de la gasolinera (entrable)
    _casa(k, gx - 16, gz - 14, gx - 4, gz - 6, 3.2, (222, 220, 210), frente="n", y=gy, techo=(120, 120, 116),
           pretil=True)
    k.deco(gx - 10, gy + 3.4, gz - 5.92, 10, 0.7, 0.06, (40, 120, 70))
    _letrero(k, "EL HALCON", gx - 10, gy + 3.5, gz - 5.85, 0.0, paso=0.11, col=(250, 240, 200))
    k.caja(gx - 13.5, gy, gz - 12.8, 2.0, 1.0, 0.6, (90, 90, 96))
    k.caja(gx - 7.0, gy, gz - 12.8, 1.6, 1.9, 0.6, (200, 200, 205))
    # anuncio alto
    k.caja(gx + 14, gy, gz + 10, 0.4, 9.0, 0.4, (150, 150, 150))
    k.caja(gx + 14, gy + 9.0, gz + 10, 0.4, 3.0, 3.6, (40, 120, 70))
    _letrero(k, "GAS", gx + 13.78, gy + 10.0, gz + 10, -PI / 2, paso=0.22, col=(250, 240, 200))
    _letrero(k, "GAS", gx + 14.22, gy + 10.0, gz + 10, PI / 2, paso=0.22, col=(250, 240, 200))
    # lavado / taller al este
    _casa(k, gx + 8, gz - 15, gx + 18, gz - 7, 3.6, (196, 186, 160), frente="n", y=gy, techo=(150, 150, 146),
           divisiones=False)
    k.pickup(gx + 11, gz + 9, 1.2, (40, 60, 120), y=gy, quemado=True)
    k.sedan(gx - 14, gz + 6, 0.3, (150, 40, 40), y=gy, quemado=True)
    for i in range(7):
        k.barril(gx + 18 + (i % 3) * 0.7, gz - 4 + (i // 3) * 0.7, gy, (60, 70, 90), explosivo=i % 2 == 0)
    _llantas(k, gx - 19, gz - 3, gy, 5)
    _llantas(k, gx - 18, gz - 1.5, gy, 3)
    _farol(k, gx - 18, gz + 11, gy, 7.0, dir_=PI / 2)
    _farol(k, gx + 18, gz + 11, gy, 7.0, dir_=-PI / 2)

    # ---------------------------------------------------------------- caseta de cobro
    cx_, cz_ = CASETA
    cy = alt(cx_, cz_)
    ocupado.append((cx_ - 30, cz_ - 34, cx_ + 30, cz_ + 26))
    for off in (-6.5, 6.5):
        k.caja(cx_, cy, cz_ + off, 13.0, 0.22, 1.6, (200, 196, 80))
        for dx in (-6.2, 6.2):
            k.caja(cx_ + dx, cy, cz_ + off, 0.6, 0.9, 0.6, (230, 200, 40))
        k.caja(cx_, cy + 0.22, cz_ + off, 2.6, 2.6, 1.4, (226, 226, 220))
        k.deco(cx_, cy + 1.4, cz_ + off - 0.72, 2.2, 0.9, 0.04, (60, 80, 100))
        k.deco(cx_, cy + 1.4, cz_ + off + 0.72, 2.2, 0.9, 0.04, (60, 80, 100))
        k.deco(cx_, cy + 2.82, cz_ + off, 2.9, 0.2, 1.7, (200, 40, 40))
        for dx in (-4.6, 4.6):
            k.caja(cx_ + dx, cy + 0.22, cz_ + off, 0.5, 5.6, 0.5, (210, 210, 205))
        # pluma levantada
        k.deco(cx_ + 1.6, cy + 1.0, cz_ + off + (1.2 if off < 0 else -1.2), 0.12, 3.0, 0.12, (230, 40, 30))
    for off in (-21.0, 21.0):
        k.caja(cx_, cy, cz_ + off, 13.0, 0.6, 0.6, (186, 184, 176))
    k.caja(cx_, cy + 5.8, cz_, 15.0, 0.6, 46.0, (220, 220, 214))
    k.deco(cx_ - 7.53, cy + 5.8, cz_, 0.06, 0.6, 46.0, (200, 40, 40))
    k.deco(cx_ + 7.53, cy + 5.8, cz_, 0.06, 0.6, 46.0, (200, 40, 40))
    _letrero(k, "CASETA LA PALMA", cx_ - 7.58, cy + 5.86, cz_, -PI / 2, paso=0.09, col=(250, 250, 250))
    for dz in (-15.0, -4.0, 4.0, 15.0):
        _lampara(k, cx_, cy + 5.75, cz_ + dz, 13.0, (1.2, 1.15, 1.0), 0.9)
    _casa(k, cx_ - 8, cz_ - 34, cx_ + 8, cz_ - 25, 3.2, (210, 206, 196), frente="n", y=alt(cx_, cz_ - 28),
           techo=(110, 110, 110), pretil=True)
    _letrero(k, "ADMINISTRACION", cx_, alt(cx_, cz_ - 28) + 3.3, cz_ - 24.9, 0.0, paso=0.07, col=(60, 60, 60))
    for dx in (-24.0, 24.0):
        for lado in (-1, 1):
            _farol(k, cx_ + dx, cz_ + lado * 23.5, alt(cx_ + dx, cz_ + lado * 23.5), 8.0,
                   dir_=PI if lado > 0 else 0.0, brazo=2.0)
    k.sedan(cx_ - 12, cz_ + 14, 1.4, (200, 200, 205), y=cy)
    k.sedan(cx_ + 16, cz_ - 16, 1.7, (40, 40, 44), y=cy, quemado=True)

    # ---------------------------------------------------------------- poblado San Isidro
    py0 = alt(-40, 50)
    ocupado.append((-96, 14, 24, 104))
    cal = [(214, 196, 160), (196, 120, 90), (226, 210, 180), (180, 196, 170), (210, 170, 120), (160, 180, 200),
           (230, 220, 200), (200, 150, 150)]
    techos = [(150, 70, 50), (120, 110, 100), (140, 90, 60)]
    sur = [(-64, -54), (-52, -42), (-40, -30), (-28, -18), (-16, -6)]
    for i, (a, b) in enumerate(sur):
        _casa(k, a, 19, b, 30, 3.0 + (i % 2) * 0.3, cal[i % len(cal)], frente="n", y=py0, techo=techos[i % 3],
               pretil=i % 2 == 0, noche=True)
    _casa(k, -80, 46, -68, 56, 3.1, cal[5], frente="s", y=py0, techo=techos[1], pretil=True)
    _casa(k, -64, 46, -52, 56, 3.4, (230, 226, 210), frente="s", y=py0, techo=(120, 120, 116), pretil=True,
           divisiones=False)
    _casa(k, -10, 46, 0, 56, 3.0, cal[6], frente="s", y=py0, techo=techos[0])
    _casa(k, 2, 46, 12, 56, 3.2, cal[7], frente="s", y=py0, techo=techos[2], pretil=True)
    _casa(k, -78, 62, -68, 70, 2.9, cal[2], frente="o", y=py0, techo=techos[0])
    _casa(k, 0, 60, 12, 68, 3.0, cal[3], frente="e", y=py0, techo=techos[1], pretil=True)
    _casa(k, -8, 78, 4, 88, 2.8, cal[4], frente="s", entrable=False, y=py0, techo=techos[0])
    _casa(k, -80, 78, -68, 88, 2.8, cal[1], frente="s", entrable=False, y=py0, techo=techos[2])
    _casa(k, -60, 82, -50, 92, 2.8, cal[0], frente="e", entrable=False, y=py0, techo=techos[1])
    # tienda de abarrotes y cantina
    k.deco(-58, py0 + 3.5, 45.9, 11, 0.9, 0.08, (200, 40, 40))
    _letrero(k, "ABARROTES LUPITA", -58, py0 + 3.62, 45.82, PI, paso=0.1, col=(250, 240, 200), emis=0.4)
    k.caja(-61.5, py0, 47.0, 2.0, 0.9, 0.6, (120, 80, 50))
    k.caja(-55.0, py0, 53.0, 3.0, 1.8, 0.9, (150, 150, 150))
    k.deco(-35, py0 + 3.0, 30.1, 9, 0.8, 0.08, (40, 90, 160))
    _letrero(k, "CANTINA EL OASIS", -35, py0 + 3.08, 30.17, 0.0, paso=0.09, col=(250, 240, 120), emis=0.6)
    # plaza y kiosco
    k.plano(-46, 46, -14, 74, py0 + 0.03, (168, 162, 150))
    for sx in (-3.2, 3.2):
        for sz in (-3.2, 3.2):
            k.caja(PLAZA[0] + sx, py0, PLAZA[1] + sz, 0.3, 3.4, 0.3, (236, 236, 228))
    k.plano(PLAZA[0] - 4, PLAZA[1] - 4, PLAZA[0] + 4, PLAZA[1] + 4, py0 + 0.06, (196, 120, 100))
    k.caja(PLAZA[0], py0 + 3.4, PLAZA[1], 8.4, 0.3, 8.4, (60, 120, 90))
    k.deco(PLAZA[0], py0 + 3.7, PLAZA[1], 5.0, 0.6, 5.0, (60, 120, 90))
    k.deco(PLAZA[0], py0 + 4.3, PLAZA[1], 2.0, 0.6, 2.0, (60, 120, 90))
    _lampara(k, PLAZA[0], py0 + 3.3, PLAZA[1], 12.0)
    for sx, sz, yaw in ((-10, 0, PI / 2), (10, 0, PI / 2), (0, -9, 0), (0, 9, 0)):
        k.caja(PLAZA[0] + sx, py0, PLAZA[1] + sz, 2.2, 0.45, 0.6, (120, 84, 56), yaw=yaw)
    for sx, sz in ((-13, -10), (13, -10), (-13, 10), (13, 10), (-6, -11.5), (6, 11.5)):
        k.arbol(PLAZA[0] + sx, PLAZA[1] + sz, py0, k.rng.uniform(6, 8))
    for sx, sz in ((-15.5, -13.5), (15.5, -13.5), (-15.5, 13.5), (15.5, 13.5)):
        _farol(k, PLAZA[0] + sx, PLAZA[1] + sz, py0, 4.5, dir_=0.0, brazo=0.4, radio=13.0)
    # iglesia
    _casa(k, -38, 76, -22, 98, 6.5, (236, 224, 196), frente="s", y=py0, techo=(200, 190, 170), pretil=True,
           divisiones=False, muebles=False)
    k.caja(-41, py0, 79, 4.0, 13.0, 4.0, (236, 224, 196))
    k.caja(-41, py0 + 13.0, 79, 3.0, 2.5, 3.0, (236, 224, 196))
    k.deco(-41, py0 + 13.8, 76.95, 1.0, 1.2, 0.06, (40, 40, 40))
    k.deco(-41, py0 + 15.5, 79, 1.4, 1.4, 1.4, (200, 120, 80))
    k.deco(-41, py0 + 16.9, 79, 0.15, 1.4, 0.15, (60, 60, 60))
    k.deco(-41, py0 + 17.7, 79, 0.8, 0.15, 0.15, (60, 60, 60))
    k.deco(-30, py0 + 6.6, 75.92, 3.0, 2.2, 0.08, (236, 224, 196))
    k.deco(-30, py0 + 7.6, 75.88, 0.15, 1.2, 0.06, (80, 60, 40))
    k.deco(-30, py0 + 8.0, 75.88, 0.7, 0.15, 0.06, (80, 60, 40))
    k.deco(-30, py0 + 4.3, 75.9, 1.2, 1.2, 0.05, (90, 140, 190), emis=0.3)
    for fila in range(6):
        zf = 82 + fila * 2.2
        for xa, xb in ((-36.6, -31.6), (-28.4, -23.4)):
            k.caja((xa + xb) / 2, py0, zf, xb - xa, 0.5, 0.45, (110, 76, 48))
    k.caja(-30, py0, 95.8, 3.0, 1.0, 1.0, (230, 230, 230))
    _lampara(k, -30, py0 + 6.0, 88, 11.0, (1.3, 1.0, 0.6))
    # calle principal: faroles y bancas
    for x in (-82.0, -62.0, -42.0, -22.0, -12.0):
        _farol(k, x, 31.5, py0, 5.0, dir_=0.0, brazo=1.0, radio=15.0)
    for x in (-70.0, -8.0):
        _farol(k, x, 44.5, py0, 5.0, dir_=PI, brazo=1.0, radio=15.0)
    k.pickup(-70, 58, 0.0, (200, 196, 180), y=py0)
    k.sedan(-84, 47, PI / 2, (120, 30, 30), y=py0)
    k.sedan(14, 40, 0.2, (36, 36, 40), y=py0, quemado=True)
    _llantas(k, -60, 14, py0)
    for x, z in ((-86, 58), (-100, 52), (18, 60), (16, 76), (-60, 74), (-16, 100), (-96, 90)):
        k.arbol(x, z, alt(x, z), k.rng.uniform(5, 8), verdes=((96, 110, 60), (84, 104, 56), (110, 118, 64)))
    for i in range(10):
        x = -74 + i * 7.0
        if -48 < x < -10:
            continue
        k.deco(x, py0 - 0.1, 101.5, 0.12, 1.3, 0.12, (110, 90, 64))

    # ---------------------------------------------------------------- puente sobre el arroyo
    bx, bz = PUENTE
    for i in range(10):
        xa, xb = bx - 15 + i * 3.0, bx - 12 + i * 3.0
        za, zb = zc(xa), zc(xb)
        yaw = math.atan2(3.0, zb - za)
        mx, mz = (xa + xb) / 2, (za + zb) / 2
        for lado in (-1, 1):
            pz = mz + lado * 6.8
            yy = alt(mx, mz)
            k.caja(mx, yy, pz, 0.35, 1.0, 3.02, (176, 174, 166), yaw=yaw)
            k.deco(mx, yy - 1.4, mz + lado * 7.2, 0.5, 1.4, 3.0, (150, 148, 140), yaw=yaw)
    for dx in (-6.0, 6.0):
        for lado in (-1, 1):
            px, pz = bx + dx, zc(bx + dx) + lado * 7.0
            k.deco(px, alt(px, pz) - 4.0, pz, 1.4, 3.8, 1.4, (140, 138, 130))
    for lado in (-1, 1):
        _farol(k, bx + lado * 17, zc(bx + lado * 17) + lado * 7.5, alt(bx + lado * 17, zc(bx) + 7.5), 7.0,
               dir_=PI if lado > 0 else 0.0, brazo=1.5)
    # hilo de agua en el lecho
    for i in range(-26, 27):
        z = i * 5.0
        if abs(z - bz) < 9:
            continue
        xa, xb = float(_rio_c(z)), float(_rio_c(z + 5))
        k.deco((xa + xb) / 2, alt(xa, z) + 0.03, z + 2.5, 1.6, 0.03, 5.2, (90, 120, 130), yaw=math.atan2(xb - xa, 5),
               var=0.02)
    for i in range(30):
        z = k.rng.uniform(-125, 125)
        if abs(z - bz) < 14:
            continue
        x = float(_rio_c(z)) + k.rng.uniform(-6, 6)
        k.roca(x, z, alt(x, z), k.rng.uniform(0.5, 1.4))
    ocupado.append((bx - 20, bz - 12, bx + 20, bz + 12))

    # ---------------------------------------------------------------- rancho Los Alamos
    ax_, az_ = RANCHO
    ay = alt(ax_, az_)
    ocupado.append((ax_ - 32, az_ - 32, ax_ + 32, az_ + 32))
    _casa(k, ax_ - 14, az_ + 4, ax_ + 2, az_ + 14, 3.0, (220, 204, 176), frente="s", y=ay, techo=(150, 70, 50),
           noche=True)
    for px in (ax_ - 13.5, ax_ - 6.0, ax_ + 1.5):
        k.caja(px, ay, az_ + 1.5, 0.25, 2.8, 0.25, (100, 74, 50))
    k.deco(ax_ - 6, ay + 2.8, az_ + 2.6, 16.5, 0.15, 3.0, (150, 70, 50))
    _lampara(k, ax_ - 6, ay + 2.7, az_ + 2.0, 12.0)
    k.hangar(_sx(ax_ + 8), _sz(az_ + 2), _sx(ax_ + 22), _sz(az_ + 16), 4.6, (150, 100, 70), abierto="o", y=ay, techo=(140, 140, 134))
    for i in range(6):
        k.caja(ax_ + 18 + (i % 2) * 1.6, ay, az_ + 5 + (i // 2) * 2.2, 1.4, 0.9, 2.0, (190, 170, 100))
    # corral
    cx0, cz0, cx1, cz1 = _sx(ax_ - 26), _sz(az_ - 24), _sx(ax_ - 6), _sz(az_ - 8)
    for (a, b, c, d) in ((cx0, cz0, cx1, cz0), (cx0, cz1, cx1, cz1), (cx0, cz0, cx0, cz1), (cx1, cz0, cx1, cz1)):
        huecos = [((a + c) / 2, 3.0)] if (b == d == cz1) else ()
        k.barda(a, b, c, d, 1.3, (120, 92, 64), grosor=0.12, huecos=huecos, y=ay)
    for i in range(4):
        px, pz = cx0 + 4 + i * 4.5, cz0 + 5 + (i % 2) * 4
        k.caja(px, ay, pz, 0.7, 1.0, 1.8, (60, 40, 30) if i % 2 else (230, 230, 220), yaw=0.3 * i)
        k.deco(px, ay + 1.0, pz + 1.0, 0.4, 0.5, 0.6, (60, 40, 30) if i % 2 else (230, 230, 220), yaw=0.3 * i)
    # tinaco elevado y papalote
    tx, tz = ax_ + 6, az_ - 14
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            k.caja(tx + sx, ay, tz + sz, 0.18, 5.0, 0.18, (100, 100, 100))
    k.caja(tx, ay + 5.0, tz, 2.8, 2.2, 2.8, (140, 150, 160))
    wx, wz = ax_ - 24, az_ + 14
    k.caja(wx, ay, wz, 0.4, 9.0, 0.4, (130, 130, 130))
    for a in range(0, 360, 45):
        r = math.radians(a)
        k.deco(wx, ay + 9.0 + math.cos(r) * 1.2, wz + 0.3 + 0 * r, 0.3, 2.2, 0.04, (190, 190, 190), yaw=0)
    k.deco(wx, ay + 9.0, wz - 1.2, 0.08, 0.6, 2.0, (190, 190, 190))
    k.pickup(ax_ - 2, az_ - 6, 2.4, (40, 40, 46), y=ay)
    _costales(k, ax_ + 4, az_ - 22, ay, 3.0, 0.2)
    _costales(k, ax_ - 30, az_ - 2, alt(ax_ - 30, az_ - 2), 3.0, 1.4)
    for i in range(6):
        k.barril(ax_ + 10 + (i % 3) * 0.7, az_ - 4 + (i // 3) * 0.7, ay, (40, 60, 120), explosivo=i % 2 == 1)
    _farol(k, ax_ + 4, az_ - 10, ay, 6.0, dir_=PI)
    _farol(k, ax_ - 4, az_ + 20, ay, 6.0, dir_=0.0)
    for i in range(12):
        a = i / 12 * 2 * PI
        px, pz = ax_ + math.cos(a) * 31, az_ + math.sin(a) * 31
        k.arbol(px, pz, alt(px, pz), k.rng.uniform(7, 10), verdes=((90, 112, 60), (100, 120, 66)))

    # ---------------------------------------------------------------- la loma (punto de emboscada)
    lx, lz = LOMA
    ly = alt(lx, lz)
    ocupado.append((lx - 8, lz - 8, lx + 8, lz + 8))
    for a in (20, 80, 140, 200, 260, 320):
        r = math.radians(a)
        px, pz = lx + math.cos(r) * 6.5, lz + math.sin(r) * 6.5
        _costales(k, px, pz, alt(px, pz), 2.6, -r + PI / 2)
    _cabana(k, lx - 2, lz - 4.5, 4.5, 3.6, "n", ly, madera=(110, 92, 70))
    k.caja(lx + 3, ly, lz + 2, 1.2, 0.7, 0.8, (80, 90, 60))
    for i in range(70):
        a = k.rng.uniform(0, 2 * PI)
        r = k.rng.uniform(9, 30)
        px, pz = lx + math.cos(a) * r, lz + math.sin(a) * r * 0.9
        if math.hypot(px - lx, pz - (zc(px))) and abs(pz - zc(px)) < 12:
            continue
        if k.rng.random() < 0.5 or pz > lz + 4:
            _matorral(k, px, pz, alt(px, pz))
        else:
            _mezquite(k, px, pz, alt(px, pz), k.rng.uniform(2.5, 4.0))

    # ---------------------------------------------------------------- la curva: rocas sobre los cortes
    emboscada = [(CURVA[0] - 8, CURVA[1] + 14), (CURVA[0] + 12, CURVA[1] + 13), (CURVA[0] + 2, CURVA[1] - 7)]
    for i in range(90):
        x = k.rng.uniform(180, 255)
        lado = k.rng.choice((-1, 1))
        x, z, _ = lado_de(x, lado * k.rng.uniform(11.5, 16))
        if any(math.hypot(x - qx, z - qz) < 4.5 for qx, qz in emboscada):
            continue
        if lado < 0 and abs(x - LOMA[0]) < 16:
            continue
        k.roca(x, z, alt(x, z), k.rng.uniform(1.2, 3.2))
    px, pz = CURVA[0] - 18, zc(CURVA[0] - 18) + 8.6
    y = alt(px, pz)
    k.caja(px, y, pz, 1.2, 1.4, 0.9, (226, 220, 210))
    k.deco(px, y + 1.4, pz, 1.4, 0.2, 1.1, (90, 130, 180))
    k.deco(px, y + 0.7, pz - 0.47, 0.5, 0.5, 0.04, (200, 140, 60), emis=0.6)
    px, pz, rumbo = lado_de(CURVA[0] + 18, -10.8)
    k.camion(px, pz, rumbo + 0.15, y=alt(px, pz), quemado=True)

    # ---------------------------------------------------------------- autos quemados y puntos de bloqueo
    for x, lado, tipo in ((-240.0, 1, "s"), (-232.0, 1, "p"), (-130.0, -1, "s"), (50.0, 1, "p"), (160.0, -1, "s"),
                          (168.0, 1, "s"), (285.0, -1, "p"), (296.0, -1, "s"), (330.0, 1, "s")):
        px, pz, rumbo = lado_de(x, lado * 9.6)
        yaw = rumbo + k.rng.uniform(-0.35, 0.35)
        if tipo == "s":
            k.sedan(px, pz, yaw, (40, 40, 40), y=alt(px, pz), quemado=True)
        else:
            k.pickup(px, pz, yaw, (40, 40, 40), y=alt(px, pz), quemado=True)
        qx, qz, _ = lado_de(x + 4.0, lado * 10.0)
        _llantas(k, qx, qz, alt(qx, qz), 3)
    for x in (-236.0, 161.0, 290.0):
        for lado in (-1, 1):
            for j in range(3):
                px, pz, rumbo = lado_de(x + j * 0.6, lado * (7.6 + j * 0.9))
                k.caja(px, alt(px, pz), pz, 2.0, 0.8, 0.55, (176, 172, 160), yaw=rumbo + 0.5 * lado)

    # ---------------------------------------------------------------- base militar (destino, este)
    dx_, dz_ = DESTINO
    gate_x = _sx(384.0)
    by = alt(gate_x, zc(gate_x))
    ocupado.append((360, -130, 400, 130))
    zg = zc(gate_x)
    k.barda(gate_x, -128, gate_x, zg - 9.0, 3.4, (200, 194, 170), grosor=0.5, alt=alt)
    k.barda(gate_x, zg + 9.0, gate_x, 128, 3.4, (200, 194, 170), grosor=0.5, alt=alt)
    for z in np.arange(-126, 127, 4.0):
        z = float(z)
        if abs(z - zg) < 10:
            continue
        k.deco(gate_x, alt(gate_x, z) + 3.4, z, 0.6, 0.12, 4.0, (120, 120, 120))
    for lado in (-1, 1):
        pz = zg + lado * 9.5
        k.caja(gate_x, by, pz, 1.6, 6.0, 1.6, (180, 172, 140))
        k.deco(gate_x - 0.82, by + 4.2, pz, 0.05, 1.2, 1.0, (30, 100, 50))
        k.deco(gate_x + 2, by, pz + lado * 5.0, 0.3, 2.6, 9.0, (70, 76, 54))
    k.deco(gate_x, by + 6.0, zg, 1.2, 1.4, 20.6, (180, 172, 140))
    k.deco(gate_x - 0.62, by + 6.15, zg, 0.05, 1.1, 14.0, (40, 90, 50))
    _letrero(k, "CAMPO MILITAR 8-B", gate_x - 0.66, by + 6.25, zg, -PI / 2, paso=0.15, col=(250, 240, 200))
    for lado in (-1, 1):
        y_t = k.torre(gate_x + 4, zg + lado * 16, alt(gate_x + 4, zg + lado * 16), 5.0)
    for dz in (-6.0, 6.0):
        _farol(k, gate_x - 3, zg + dz * 1.6, by, 7.0, dir_=-PI / 2 if dz < 0 else -PI / 2, brazo=1.5)
    _cabana(k, gate_x + 8, zg - 15, 4, 4, "n", alt(gate_x + 8, zg - 15), madera=(180, 172, 140), lamina=(90, 96, 70))
    for x, z, w, d in ((392, zg + 26, 12, 14), (394, zg - 30, 10, 16)):
        k.caja(x, alt(x, z) - 0.3, z, w, 4.0, d, (196, 190, 168))
        k.deco(x, alt(x, z) + 3.7, z, w + 0.6, 0.3, d + 0.6, (110, 116, 90))
    px, pz = 396.0, zg + 8
    k.caja(px, by, pz, 0.15, 12, 0.15, (200, 200, 200))
    k.deco(px, by + 10.6, pz + 1.3, 0.04, 1.6, 2.6, (240, 240, 240))
    k.deco(px, by + 10.6, pz + 0.43, 0.04, 1.6, 0.87, (30, 120, 60))
    k.deco(px, by + 10.6, pz + 2.17, 0.04, 1.6, 0.87, (190, 30, 40))
    for i in range(3):
        k.humvee(392 + (i % 2) * 3, zg - 8 + i * 3.6 - (0 if i < 2 else 12), 0.0, y=by)
    for dz in (-4.0, 4.0):
        for j in range(4):
            px, pz = gate_x - 22 - j * 1.6, zg + dz * 2.2 + (j % 2) * 0.4
            _costales(k, px, pz, alt(px, pz), 1.8, PI / 2)

    # ---------------------------------------------------------------- vegetacion del desierto
    pts = rng.uniform((XA + 2, ZA + 2), (XB - 2, ZB - 2), (9000, 2))
    px, pz = pts[:, 0], pts[:, 1]
    dhw = f_hw.altura_vec(px, pz)
    ddv = f_dv.altura_vec(px, pz)
    dti = f_ti.altura_vec(px, pz)
    drio = np.abs(px - _rio_c(pz))
    ok = (dhw > 16) & (ddv > 9) & (dti > 6) & (drio > 3)
    pts = pts[ok]
    puestos = 0
    n_mez, n_nop, n_cac, n_roc, n_mat = 0, 0, 0, 0, 0
    for x, z in pts:
        x, z = float(x), float(z)
        if not libre_de(x, z, 2.0):
            continue
        y = alt(x, z)
        r = k.rng.random()
        if r < 0.30 and n_mez < 360:
            _mezquite(k, x, z, y, k.rng.uniform(2.5, 4.8))
            n_mez += 1
        elif r < 0.50 and n_nop < 170:
            k.nopal(x, z, y)
            n_nop += 1
        elif r < 0.60 and n_cac < 100:
            k.cactus(x, z, y, k.rng.uniform(1.6, 3.2))
            n_cac += 1
        elif r < 0.76 and n_roc < 220:
            k.roca(x, z, y, k.rng.uniform(0.4, 1.6))
            n_roc += 1
        elif n_mat < 300:
            _matorral(k, x, z, y)
            n_mat += 1
        puestos += 1
        if puestos > 1150:
            break
    # sierras lejanas fuera de los limites
    k.siluetas(XA, XB, ZA, ZB, 34, (164, 146, 124), 10, 24, paso=70, prof=(30, 60), giro=0.4)

    # ---------------------------------------------------------------- tropa, narcos, vehiculos
    militares = []
    for i in range(18):
        fila, col = divmod(i, 6)
        militares.append((RETEN[0] - 7.5 + col * 3.0, RETEN[1] + 13.0 + fila * 2.5, PI / 2))
    narcos = [
        (GAS[0] - 8, GAS[1] + 2, -PI / 2, "guardian", None), (GAS[0] + 6, GAS[1] - 3, -PI / 2, "guardian", None),
        (GAS[0] - 10, GAS[1] - 3.5, PI, "rondador", None), (GAS[0] + 16, GAS[1] + 6, -PI / 2, "rondador", None),
        (CASETA[0] + 3, CASETA[1] - 14, -PI / 2, "guardian", None), (CASETA[0] - 2, CASETA[1] + 14, -PI / 2, "guardian", None),
        (CASETA[0] + 10, CASETA[1] - 30, -PI / 2, "rondador", None),
        (-58.5, 33.5, -PI / 2, "guardian", None), (-24.5, 34.5, -PI / 2, "guardian", None), (-4.5, 42.5, -PI / 2, "rondador", None),
        (-75.5, 51.5, PI, "guardian", None), (-35.5, 24.5, 0.0, "guardian", None), (-59.5, 51.5, PI, "guardian", None),
        (PLAZA[0] + 8, PLAZA[1] - 4, -PI / 2, "rondador", None), (-30.5, 86.5, PI, "guardian", None),
        (PUENTE[0] + 12, PUENTE[1] + 10, -PI / 2, "guardian", None), (PUENTE[0] - 18, PUENTE[1] - 9, -PI / 2, "rondador", None),
        (RANCHO[0] - 10, RANCHO[1] + 6.5, PI, "guardian", None), (RANCHO[0] + 14, RANCHO[1] + 8, -PI / 2, "guardian", None),
        (RANCHO[0] - 2, RANCHO[1] - 2, PI, "rondador", None), (RANCHO[0] + 2, RANCHO[1] - 18, PI, "rondador", None),
        (LOMA[0] + 2, LOMA[1] + 4, 0.0, "guardian", None), (LOMA[0] - 5, LOMA[1] + 1, 0.0, "guardian", None),
        (LOMA[0] + 10, LOMA[1] - 10, 0.0, "rondador", None),
        (CURVA[0] - 8, CURVA[1] + 14, PI, "guardian", None), (CURVA[0] + 12, CURVA[1] + 13, PI, "guardian", None),
        (CURVA[0] + 2, CURVA[1] - 7, 0.0, "rondador", None)]
    puntos = [
        dict(clave="reten", nombre="Retén militar", x=RETEN[0], z=RETEN[1], radio=16, dueno=None, base=False),
        dict(clave="gasolinera", nombre="Gasolinera El Halcón", x=GAS[0], z=GAS[1] + 2, radio=16, dueno=None, base=False),
        dict(clave="caseta", nombre="Caseta La Palma", x=CASETA[0], z=CASETA[1], radio=16, dueno=None, base=False),
        dict(clave="poblado", nombre="San Isidro", x=POBLADO[0], z=POBLADO[1], radio=16, dueno=None, base=False),
        dict(clave="plaza_poblado", nombre="Plaza de San Isidro", x=PLAZA[0], z=PLAZA[1], radio=14, dueno=None, base=False),
        dict(clave="puente", nombre="Puente del arroyo", x=PUENTE[0], z=PUENTE[1], radio=14, dueno=None, base=False),
        dict(clave="rancho", nombre="Rancho Los Álamos", x=RANCHO[0] - 8, z=RANCHO[1] - 3, radio=16, dueno=None, base=False),
        dict(clave="loma", nombre="La loma", x=LOMA[0], z=LOMA[1], radio=11, dueno=None, base=False),
        dict(clave="curva", nombre="Curva del Diablo", x=CURVA[0], z=CURVA[1], radio=14, dueno=None, base=False),
        dict(clave="destino", nombre="Campo Militar 8-B", x=DESTINO[0], z=DESTINO[1], radio=14, dueno=None, base=False)]
    vehiculos = [("humvee", RETEN[0] - 8 - i * 9.0, zc(RETEN[0] - 8 - i * 9.0), PI / 2, 0) for i in range(3)]
    vehiculos += [("tecnica", RANCHO[0] + 2, RANCHO[1] - 12, PI, 1), ("tecnica", -84.0, 64.0, PI / 2, 1),
                  ("tecnica", 236.0, -22.0, -PI / 2, 1)]
    ida = _remuestrear(carretera_entre(zc, RETEN[0] - 4, DESTINO[0]), 12.0)
    vuelta = list(reversed(ida))
    pob = _remuestrear([(-175.0, zc(-175.0))] + [p for p in desvio if p[0] > -150] + [(80.0, zc(80.0))], 11.0)
    campana = dict(lugar="Frontera Chica, Tamaulipas",
                   rutas=dict(ida=ida, vuelta=vuelta, poblado=pob))
    return Nivel(
        nombre="Carretera de la Frontera Chica",
        descripcion="Tarde de calor. Ochocientos metros de carretera federal entre mezquites: retén, caseta, "
                    "un pueblo, un puente y la curva donde emboscan los convoyes.",
        cajas=k.cajas, limites=(XA, XB, ZA, ZB), terreno=ter, color_terreno=color,
        militares=militares, narcos=narcos,
        cielo=(0.80, 0.78, 0.70), niebla_dens=0.0042,
        sol_dir=_norm((-0.35, -0.75, -0.3)), sol_color=(1.3, 1.12, 0.88), ambiente=(0.42, 0.42, 0.44),
        suelo_color=(0.6, 0.52, 0.38), vista=150.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.5,
        hora=(15, 47, 22), gps="N 26°24'18\"  W 99°01'47\"", sonido="viento",
        centro=(0.0, 20.0), orbita=(110.0, 60.0), grano=0.05, puntos=puntos, vehiculos=vehiculos,
        campana=campana)


# ====================================================================== mapa 2: puerto
COLS_CONT = [(176, 62, 44), (40, 92, 150), (206, 146, 44), (58, 118, 72), (150, 150, 148), (118, 44, 88),
             (214, 212, 202), (70, 72, 82), (34, 112, 122), (196, 92, 40)]
SODIO = (1.45, 0.82, 0.36)


def _contenedor(k, x, z, y, color, eje_x=True):
    """Contenedor de 40 pies (12.2 x 2.6 x 2.44) con marcos oscuros en las puertas."""
    osc = tuple(int(c * 0.62) for c in color)
    if eje_x:
        k.caja(x, y, z, 12.2, 2.59, 2.44, color, var=0.05)
        k.deco(x - 6.12, y + 0.02, z, 0.06, 2.55, 2.4, osc, var=0.02)
        k.deco(x + 6.12, y + 0.02, z, 0.06, 2.55, 2.4, osc, var=0.02)
    else:
        k.caja(x, y, z, 2.44, 2.59, 12.2, color, var=0.05)
        k.deco(x, y + 0.02, z - 6.12, 2.4, 2.55, 0.06, osc, var=0.02)
        k.deco(x, y + 0.02, z + 6.12, 2.4, 2.55, 0.06, osc, var=0.02)


def _tanque(k, x, z, y, r, h, color):
    lado = r * 2 / (1 + math.sqrt(2)) * (1 + math.sqrt(2)) / math.sqrt(2) * 0.92
    k.caja(x, y, z, lado, h, lado, color, var=0.03)
    k.caja(x, y, z, lado, h, lado, color, yaw=PI / 4, var=0.03)
    k.deco(x, y + h, z, lado * 0.8, 0.6, lado * 0.8, tuple(int(c * 0.9) for c in color), yaw=PI / 8)
    for i in range(int(h / 0.8)):
        k.deco(x + r * 0.68, y + i * 0.8 + 0.4, z - r * 0.68, 0.6, 0.06, 0.06, (60, 60, 60), yaw=PI / 4)
    k.deco(x + r * 0.7, y, z - r * 0.7, 0.06, h, 0.06, (60, 60, 60))


def _lancha(k, x, z, y, yaw, color):
    c, s = math.cos(yaw), math.sin(yaw)
    k.grupo(x, y, z, yaw, [(0, 0, 0, 1.9, 0.75, 5.0, color, "s"),
                          (0, 0.02, 2.9, 1.3, 0.7, 1.2, color, "d"),
                          (0, 0.0, 3.6, 0.7, 0.6, 0.6, color, "d"),
                          (0, 0.72, 0, 2.0, 0.08, 5.1, (230, 230, 226), "d"),
                          (0, 0.5, -0.4, 1.6, 0.12, 0.35, (120, 90, 60), "d"),
                          (0, 0.5, 1.0, 1.6, 0.12, 0.35, (120, 90, 60), "d"),
                          (0, 0.3, -2.6, 0.3, 0.9, 0.3, (40, 40, 40), "d")])


def _bodega(k, x0, z0, x1, z1, alto, color, y, puertas, nombre, techo=(120, 124, 128)):
    """Nave entrable. puertas = {lado: [(centro, ancho)]} (centro absoluto sobre el eje del muro)."""
    x0, x1, z0, z1 = _sx(x0), _sx(x1), _sz(z0), _sz(z1)
    lados = {"s": (x0, z0, x1, z0), "n": (x0, z1, x1, z1), "o": (x0, z0, x0, z1), "e": (x1, z0, x1, z1)}
    for lado, (a, b, c, d) in lados.items():
        hs = puertas.get(lado, [])
        k.barda(a, b, c, d, alto + 0.3, color, 0.3, y=y - 0.3, huecos=hs)
        for cen, w in hs:
            alto_p = 2.6 if w < 3 else 5.0
            if lado in "sn":
                k.caja(cen, y + alto_p, b, w, alto - alto_p, 0.3, color)
                k.deco(cen, y + alto_p - 0.15, b + (0.2 if lado == "n" else -0.2), w + 0.3, 0.2, 0.1, (60, 60, 60))
                if w >= 3:
                    k.deco(cen, y + alto_p, b + (0.18 if lado == "n" else -0.18), w, 0.6, 0.06, (150, 150, 150))
            else:
                k.caja(a, y + alto_p, cen, 0.3, alto - alto_p, w, color)
                k.deco(a + (0.2 if lado == "e" else -0.2), y + alto_p - 0.15, cen, 0.1, 0.2, w + 0.3, (60, 60, 60))
                if w >= 3:
                    k.deco(a + (0.18 if lado == "e" else -0.18), y + alto_p, cen, 0.06, 0.6, w, (150, 150, 150))
    # franja de ventanas altas
    for zz, sgn in ((z0, -1), (z1, 1)):
        k.deco((x0 + x1) / 2, y + alto - 1.6, zz + sgn * 0.17, x1 - x0 - 2, 0.7, 0.05, (60, 70, 80))
    k.losa(x0 - 0.3, z0 - 0.3, x1 + 0.3, z1 + 0.3, y + alto, 0.3, techo)
    k.plano(x0, z0, x1, z1, y + 0.02, (118, 118, 114))
    for xx in np.arange(x0 + 4, x1 - 2, 6.0):
        k.deco(float(xx), y + 0.025, (z0 + z1) / 2, 0.15, 0.01, z1 - z0 - 2, (200, 180, 40), var=0.0)


def _estante(k, x, z, y, largo, eje_x=True):
    """Rack metalico con tarimas: bloquea al nivel del suelo, mercancia arriba."""
    azul, nar = (50, 80, 150), (210, 120, 40)
    n = max(1, int(largo / 3.0))
    if eje_x:
        for i in range(n + 1):
            k.caja(x - largo / 2 + i * largo / n, y, z, 0.12, 4.3, 1.2, azul if i % 2 == 0 else nar)
        for hh in (1.45, 2.9, 4.2):
            k.deco(x, y + hh, z, largo, 0.08, 1.2, nar)
        for i in range(n):
            cx = x - largo / 2 + (i + 0.5) * largo / n
            col = k.rng.choice([(150, 116, 74), (196, 180, 150), (120, 96, 66), (90, 110, 140)])
            k.caja(cx, y, z, largo / n - 0.4, 1.2, 1.1, col)
            if k.rng.random() < 0.8:
                k.deco(cx, y + 1.53, z, largo / n - 0.5, 1.1, 1.0, k.rng.choice([(150, 116, 74), (220, 220, 214)]))
            if k.rng.random() < 0.6:
                k.deco(cx, y + 2.98, z, largo / n - 0.6, 1.0, 1.0, (150, 116, 74))
    else:
        for i in range(n + 1):
            k.caja(x, y, z - largo / 2 + i * largo / n, 1.2, 4.3, 0.12, azul if i % 2 == 0 else nar)
        for hh in (1.45, 2.9, 4.2):
            k.deco(x, y + hh, z, 1.2, 0.08, largo, nar)
        for i in range(n):
            cz = z - largo / 2 + (i + 0.5) * largo / n
            col = k.rng.choice([(150, 116, 74), (196, 180, 150), (120, 96, 66), (90, 110, 140)])
            k.caja(x, y, cz, 1.1, 1.2, largo / n - 0.4, col)
            if k.rng.random() < 0.8:
                k.deco(x, y + 1.53, cz, 1.0, 1.1, largo / n - 0.5, k.rng.choice([(150, 116, 74), (220, 220, 214)]))


def _poste_alto(k, x, z, y, alto=11.0, n=2, col=SODIO, radio=24.0):
    """Torre de iluminacion con reflectores de sodio."""
    k.caja(x, y, z, 0.35, alto, 0.35, (90, 92, 96))
    k.deco(x, y + alto, z, 2.4, 0.15, 0.4, (90, 92, 96))
    for i in range(n):
        dx = (-0.8 + 1.6 * i / max(1, n - 1)) if n > 1 else 0.0
        k.deco(x + dx, y + alto - 0.3, z, 0.55, 0.3, 0.45, (255, 200, 120), emis=1.0, var=0.0)
    k.luz(x, y + alto - 1.0, z, radio, col)


def nivel_puerto():
    k = Constructor(902)
    XA, XB, ZA, ZB = -180.0, 180.0, -129.0, 150.0
    _rejilla(XA, ZA, 1.5)
    x0, z0, celda = -230.0, -210.0, 2.0
    nx, nz = 230, 200
    X, Z = np.meshgrid(x0 + np.arange(nx + 1) * celda, z0 + np.arange(nz + 1) * celda)
    AGUA = -1.8
    ZQ = -129.5               # canto del muelle

    ENTRADA = (37.0, 129.0)
    ADUANA = (10.0, 103.0)
    BOD_N = (-85.0, 45.0)
    BOD_S = (-85.0, -60.0)
    CONT = (11.0, -51.0)
    MUELLE = (0.0, -118.0)
    BARCO = (20.0, -123.0)
    GRUA = (55.0, -119.5)
    TANQ = (137.5, 70.0)
    PUEBLO = (-150.0, -96.0)
    FARO = (164.0, -105.0)
    PLAYA = (-135.0, -121.0)

    # ---------------------------------------------------------------- terreno
    H = np.zeros(X.shape)
    playa = X < -104
    t_playa = _suave((-82 - Z) / 47.0)
    H = np.where(playa, -2.3 * t_playa + 0.25 * np.sin(X * 0.21) * np.cos(Z * 0.17) * (1 - t_playa), H)
    trans = _suave((X + 104) / 6.0)
    H = np.where((X >= -104) & (X < -98), H * (1 - trans), H)
    punta = 10.5 * np.exp(-(((X - 163) / 24.0) ** 2 + ((Z + 116) / 22.0) ** 2))
    punta = punta + 1.2 * np.sin(X * 0.3) * np.cos(Z * 0.27) * _suave(punta / 3.0)
    H = np.where(punta > 0.05, np.maximum(H, punta), H)
    mar = (Z < ZQ) & (X >= -100) & (X < 140)
    H = np.where(mar, -6.0, H)
    H = np.where((Z < ZQ) & (X >= 140), H - 0.5 * (ZQ - Z), H)
    H = np.where(Z < -140, np.minimum(H, -1.8 - (-140 - Z) * 0.3), H)
    H = H + np.clip(Z - 160, 0, None) * 0.3
    ter = Terreno(x0, z0, celda, H)
    alt = ter.altura
    rng = np.random.default_rng(92)

    def color(cx, cz, h, ny):
        concreto = np.array((96, 96, 98)) / 255
        concreto2 = np.array((108, 106, 102)) / 255
        asfalto = np.array((58, 58, 62)) / 255
        arena = np.array((198, 182, 140)) / 255
        mojada = np.array((150, 136, 104)) / 255
        roca = np.array((128, 112, 92)) / 255
        pasto = np.array((86, 104, 60)) / 255
        seco = np.array((126, 122, 76)) / 255
        grava = np.array((112, 104, 96)) / 255
        col = np.where(((np.floor(cx / 6) + np.floor(cz / 6)) % 2 == 0)[:, None], concreto, concreto2)
        col = np.where((np.abs(cx - 37) < 6.5)[:, None] & (cz > -96)[:, None], asfalto, col)
        col = np.where((np.abs(cz - 95) < 2.2)[:, None], grava, col)
        col = np.where((cz > 135)[:, None], asfalto, col)
        col = np.where((cz > 143)[:, None], pasto, col)
        col = np.where(((cx > 108) & (cz > 36) & (cz < 104))[:, None], grava, col)
        col = np.where((cx < -104)[:, None] & (cz < -78)[:, None], np.where((h < -1.4)[:, None], mojada, arena), col)
        col = np.where(((h > 0.6) | (ny < 0.85))[:, None] & (cx > 120)[:, None], roca, col)
        col = np.where(((h > 3.5) & (ny > 0.93) & (cx > 120))[:, None], seco, col)
        col = np.where((h < -2.5)[:, None], roca * 0.7, col)
        return col * rng.uniform(0.94, 1.05, (len(cx), 1))

    # ---------------------------------------------------------------- mar, muelle y defensas
    k.deco(0, AGUA - 0.1, -300, 900, 0.1, 340, (22, 48, 66), var=0.0)
    for i in range(48):
        x = k.rng.uniform(-400, 400)
        z = k.rng.uniform(-420, -135)
        k.deco(x, AGUA - 0.02, z, k.rng.uniform(4, 12), 0.04, 0.3, (60, 96, 112), var=0.1)
    for xa in np.arange(-100.0, 140.0, 10.0):
        k.deco(float(xa) + 5, AGUA - 4, ZQ - 0.4, 10.0, 6.0, 0.8, (82, 82, 84))
        k.deco(float(xa) + 5, AGUA + 0.2, ZQ - 0.9, 0.6, 0.9, 0.5, (20, 20, 20))
    for x in np.arange(-96.0, 136.0, 9.0):
        x = float(x)
        k.caja(x, 0, ZQ + 0.7, 0.45, 0.6, 0.45, (40, 40, 44))
        k.deco(x, 0.6, ZQ + 0.7, 0.65, 0.12, 0.65, (40, 40, 44))
    k.deco(20, 0.012, ZQ + 1.6, 236, 0.01, 0.25, (210, 190, 40), var=0.0)
    for zz in (-126.5, -111.5):
        k.deco(20, 0.015, zz, 236, 0.02, 0.12, (120, 120, 124), var=0.0)
    # rompeolas con tetrapodos al oeste del muelle
    for i in range(26):
        x = -101 + k.rng.uniform(-3, 3)
        z = -128 - i * 1.4
        k.deco(x, AGUA - 1.5, z, 2.4, 2.4, 2.4, (150, 146, 136), yaw=k.rng.uniform(0, 3), var=0.08)

    # ---------------------------------------------------------------- el barco
    bx0, bx1, bz0, bz1 = -42.0, 88.0, -153.0, -133.0
    casco, franja, fondo = (36, 54, 88), (236, 236, 230), (150, 40, 34)
    for xa in np.arange(bx0, bx1, 13.0):
        xa = float(xa)
        k.caja(xa + 6.5, AGUA - 5, (bz0 + bz1) / 2, 13.0, 3.2, bz1 - bz0, fondo, var=0.02)
        k.caja(xa + 6.5, AGUA - 1.8, (bz0 + bz1) / 2, 13.0, 10.6, bz1 - bz0, casco, var=0.02)
    for xx, w in ((bx1 + 4, 8.0), (bx1 + 9, 4.0)):
        k.caja(xx, AGUA - 2.5, (bz0 + bz1) / 2, 8.0, 11.3, w * 2.2, casco, var=0.02)
    k.deco((bx0 + bx1) / 2 + 5, AGUA + 8.2, bz1 + 0.05, bx1 - bx0 + 10, 0.5, 0.08, franja, var=0.0)
    _letrero(k, "MAR DE CORTES", 60, AGUA + 6.5, bz1 + 0.12, 0.0, paso=0.35, col=(240, 240, 236))
    yd = AGUA + 8.8
    k.deco((bx0 + bx1) / 2, yd, (bz0 + bz1) / 2, bx1 - bx0, 0.1, bz1 - bz0, (120, 64, 50), var=0.0)
    # castillo de popa
    for i, (w, d) in enumerate(((14.0, 19.0), (12.0, 17.0), (12.0, 15.0), (10.0, 13.0), (9.0, 11.0))):
        yy = yd + i * 2.8
        k.caja(bx0 + 8, yy, (bz0 + bz1) / 2, w, 2.8, d, (232, 230, 222), var=0.02)
        for zz in (bz1 - (bz1 - bz0 - d) / 2 + 0.05,):
            for j in range(int(w / 2)):
                lit = k.rng.random() < 0.35
                k.deco(bx0 + 8 - w / 2 + 1 + j * 2, yy + 1.2, zz, 1.0, 0.8, 0.06,
                       (250, 210, 140) if lit else (40, 50, 60), emis=1.0 if lit else 0.0, var=0.0)
    k.deco(bx0 + 8, yd + 14.2, (bz0 + bz1) / 2, 14, 0.4, 23, (232, 230, 222))
    k.deco(bx0 + 3, yd + 14.6, (bz0 + bz1) / 2, 3.5, 6.0, 3.5, (40, 40, 44))
    k.deco(bx0 + 3, yd + 18.6, (bz0 + bz1) / 2, 3.6, 1.2, 3.6, (200, 40, 34))
    k.luz(bx0 + 10, yd + 12, bz1 + 1, 18.0, (1.2, 1.1, 0.9))
    # carga en cubierta
    for xa in np.arange(bx0 + 20, bx1 - 4, 13.0):
        for zz in np.arange(bz0 + 2.0, bz1 - 1.0, 2.5):
            nivs = k.rng.randint(1, 4)
            for l in range(nivs):
                k.deco(float(xa) + 6.1, yd + l * 2.6, float(zz) + 0.4, 12.2, 2.59, 2.44, k.rng.choice(COLS_CONT),
                       var=0.05)
    for xx in (bx0 + 30, bx0 + 72):
        k.deco(xx, yd, bz1 - 3, 1.0, 14.0, 1.0, (210, 180, 40))
        k.deco(xx + 6, yd + 13.0, bz1 - 3, 12.0, 0.6, 0.6, (210, 180, 40), yaw=0.2)
    # pasarela
    for i in range(6):
        k.deco(BARCO[0], 0.6 + i * 1.35, ZQ - 0.8 - i * 0.62, 1.2, 0.1, 0.8, (150, 150, 150))
    k.deco(BARCO[0] + 0.6, 4.6, ZQ - 2.3, 0.05, 1.0, 4.5, (150, 150, 150))
    for zz, xx in ((ZQ - 1.0, BARCO[0] - 30), (ZQ - 1.0, BARCO[0] + 40)):
        k.deco(xx, 0.25, zz - 1.5, 0.15, 0.15, 4.0, (200, 196, 150), yaw=0.4)

    # ---------------------------------------------------------------- gruas portico
    def grua(gx, color=(220, 110, 30)):
        for lx in (gx - 7.0, gx + 7.0):
            for lz in (-127.5, -111.5):
                k.caja(lx, 0, lz, 1.2, 1.6, 1.8, (60, 60, 64))
                k.caja(lx, 1.6, lz, 1.0, 26.4, 1.0, color)
            k.caja(lx, 12.0, -119.5, 0.6, 0.8, 16.0, color)
            k.caja(lx, 26.0, -119.5, 1.0, 1.4, 16.0, color)
        k.caja(gx, 28.0, -138.0, 15.0, 2.0, 66.0, color)
        k.caja(gx, 30.0, -112.0, 10.0, 3.0, 9.0, (230, 230, 226))
        k.deco(gx + 3, 25.6, -132.0, 2.2, 2.2, 2.4, (230, 230, 226))
        k.deco(gx + 3, 26.0, -130.78, 1.8, 1.2, 0.05, (250, 220, 160), emis=1.0)
        k.deco(gx, 20.0, -140.0, 0.1, 8.0, 0.1, (30, 30, 30))
        k.deco(gx, 19.0, -140.0, 2.6, 0.6, 12.2, (60, 60, 60))
        for lz in (-127.0, -112.0):
            k.deco(gx, 27.6, lz, 3.0, 0.4, 0.5, (255, 220, 150), emis=1.0)
            k.luz(gx, 22.0, lz, 42.0, (1.3, 1.15, 0.9))
        _letrero(k, "PV-0" + ("1" if gx < 0 else "2"), gx - 7.6, 29.2, -119.5, -PI / 2, paso=0.3,
                 col=(240, 240, 240))
    grua(-50.0)
    grua(GRUA[0])

    # ---------------------------------------------------------------- patio de contenedores
    columnas = [(-48.0, 2), (-17.0, 2), (14.0, 1), (48.0, 2), (80.0, 2)]
    filas_b = [-96.0, -80.0, -64.0, -48.0, -32.0, -16.0, 0.0]
    for zb in filas_b:
        for cx0, nlen in columnas:
            for j in range(nlen):
                xc = cx0 + 6.1 + j * 12.6
                pasillo = k.rng.random() < 0.28
                for r in range(4):
                    zc_ = zb + 1.25 + r * 2.5
                    if pasillo:
                        continue
                    if r in (0, 3) and k.rng.random() < 0.22:
                        continue
                    nivs = k.rng.choice([1, 1, 2, 2, 2, 3, 3])
                    for l in range(nivs):
                        _contenedor(k, xc, zc_, l * 2.59, k.rng.choice(COLS_CONT))
    for x in (-56.0, 10.8, 44.5):
        for zb in filas_b[1:]:
            _poste_alto(k, x, zb - 3.0, 0.0, 14.0, 2)
    # contenedores vacios en la explanada norte (cobertura dispersa)
    for gx0, gx1 in ((-48.0, 22.0), (52.0, 104.0)):
        for zz in (30.0, 48.0, 66.0):
            x = gx0
            while x < gx1 - 6:
                if k.rng.random() < 0.6:
                    eje = k.rng.random() < 0.6
                    xc = x + (6.1 if eje else 1.3)
                    zc_ = zz + k.rng.uniform(-2.0, 2.0)
                    for l in range(k.rng.choice([1, 1, 2, 3])):
                        _contenedor(k, xc, zc_, l * 2.59, k.rng.choice(COLS_CONT), eje_x=eje)
                    x += (12.2 if eje else 2.6) + k.rng.uniform(3.0, 7.0)
                else:
                    x += 8.0
    # contenedores sueltos y equipo
    for x, z, yaw in ((48.0, -100.0, 0.0), (-22.0, -101.0, 0.0), (90.0, -103.0, 0.0)):
        _contenedor(k, x, z, 0.0, k.rng.choice(COLS_CONT))
    for x, z in ((25.0, 28.0), (52.0, 30.0)):
        k.grupo(x, 0, z, PI / 2, [(0, 0, 0, 3.4, 3.2, 5.0, (220, 170, 30), "s"), (0, 3.2, -0.5, 2.6, 1.6, 2.4, (40, 50, 60), "s"),
                                 (0, 3.0, 4.5, 0.5, 0.5, 9.0, (220, 170, 30), "d")])

    # ---------------------------------------------------------------- bodegas
    yb = 0.0
    _bodega(k, -105, 30, -65, 60, 8.0, (170, 176, 182), yb,
            {"e": [(45.0, 6.0)], "o": [(40.0, DW)], "s": [(-75.0, DW), (-96.0, 6.0)], "n": [(-85.0, DW)]}, "B-1")
    _bodega(k, -105, -75, -65, -45, 8.0, (182, 170, 150), yb,
            {"e": [(-60.0, 6.0)], "o": [(-55.0, DW)], "s": [(-85.0, 6.0), (-74.0, DW)], "n": [(-95.0, DW)]}, "B-2")
    for (bx_, bz_), nombre in ((BOD_N, "BODEGA 1"), (BOD_S, "BODEGA 2")):
        z_a, z_b = bz_ - 15, bz_ + 15
        for dz in (4.0, 8.5, 21.5, 26.0):
            for xc in (-98.5, -87.0, -75.5):
                _estante(k, xc, z_a + dz, yb, 9.0)
        for i in range(5):
            px, pz = bx_ - 6 + i * 2.8, bz_ + 4.0 + k.rng.uniform(-0.5, 0.5)
            if abs(px - bx_) < 2.5:
                continue
            for l in range(k.rng.randint(1, 3)):
                k.caja(px, yb + l * 1.0, pz, 1.2, 1.0, 1.1, (150, 116, 74))
        k.grupo(bx_ + 8, yb, bz_ - 4, 0.6, [(0, 0, 0, 1.2, 1.3, 2.2, (220, 170, 30), "s"), (0, 1.3, -0.4, 1.1, 1.1, 1.2, (40, 40, 40), "d"),
                                           (0, 0.1, 1.5, 1.0, 0.1, 1.0, (60, 60, 60), "d")])
        for xx in (-95.0, -75.0):
            for zz in (bz_ - 7.0, bz_ + 7.0):
                _lampara(k, xx, yb + 7.6, zz, 14.0, (1.25, 1.15, 0.95), 1.0)
        k.deco(-64.8, yb + 6.0, bz_, 0.06, 1.2, 10.0, (40, 70, 130))
        _letrero(k, nombre, -64.75, yb + 6.12, bz_, PI / 2, paso=0.18, col=(240, 240, 240))
        for i in range(6):
            k.barril(-63.0, bz_ + 6 + (i % 3) * 0.7, yb, (40, 60, 120), explosivo=i % 2 == 0)
    k.caja(-87.5, 0, -7.5, 35.0, 7.0, 31.0, (196, 196, 190))
    k.deco(-87.5, 7.0, -7.5, 35.5, 0.5, 31.5, (120, 124, 128))
    for zz in (-18.0, -8.0, 2.0):
        k.caja(-69.0, 0, zz, 2.0, 1.2, 3.6, (110, 110, 106))
        k.deco(-69.95, 0.4, zz, 0.06, 2.8, 3.0, (80, 84, 90))
    _letrero(k, "CONGELADORA DEL PACIFICO", -69.93, 5.2, -7.5, PI / 2, paso=0.16, col=(30, 60, 120))
    k.camion(-60.0, 12.0, PI / 2, y=0.0)

    # ---------------------------------------------------------------- aduana, porton y cerca
    _casa(k, -2, 108, 22, 120, 3.6, (226, 220, 200), frente="s", y=0.0, techo=(110, 110, 110), pretil=True,
          noche=True)
    k.deco(10, 3.9, 107.85, 10, 0.9, 0.08, (30, 70, 50))
    _letrero(k, "ADUANA", 10, 4.0, 107.8, PI, paso=0.13, col=(240, 240, 240), emis=0.5)
    k.caja(-6, 0, 112, 0.15, 9.0, 0.15, (200, 200, 200))
    k.deco(-5.2, 7.6, 112, 1.5, 1.0, 0.04, (30, 120, 60))
    for xx in (28.5, 45.5):
        for zz in (113.0, 121.0):
            k.caja(xx, 0, zz, 0.5, 5.6, 0.5, (200, 200, 196))
    k.caja(37, 5.6, 117, 18.5, 0.5, 10.0, (226, 226, 220))
    k.deco(37, 5.65, 111.97, 18.5, 0.45, 0.06, (30, 70, 50))
    for zz in (114.0, 120.0):
        _lampara(k, 37, 5.55, zz, 14.0, (1.2, 1.15, 1.0), 0.9)
    k.barda(XA, _sz(135.0), XB, _sz(135.0), 2.6, (150, 154, 158), grosor=0.12, huecos=[(37.0, 14.0)])
    for x in np.arange(-178.0, 180.0, 6.0):
        x = float(x)
        if 29 < x < 45:
            continue
        k.deco(x, 0, 135.0, 0.12, 3.0, 0.12, (90, 92, 96))
    for xx in (29.0, 45.0):
        k.caja(xx, 0, 135.0, 1.0, 4.0, 1.0, (190, 186, 176))
    k.deco(37, 4.0, 135.0, 17.0, 1.2, 0.6, (190, 186, 176))
    _letrero(k, "PUERTO VENTURA", 37, 4.15, 135.33, 0.0, paso=0.15, col=(30, 50, 90))
    _letrero(k, "PUERTO VENTURA", 37, 4.15, 134.67, PI, paso=0.15, col=(30, 50, 90))
    _cabana(k, 49.5, 131.0, 4.0, 3.6, "o", 0.0, madera=(210, 206, 196), lamina=(80, 80, 84))
    k.deco(44.6, 1.0, 129.5, 0.15, 1.0, 0.15, (60, 60, 60))
    for i in range(7):
        k.deco(44.6, 1.0 + i * 0.7, 129.5, 0.12, 0.7, 0.12, (220, 40, 30) if i % 2 else (235, 235, 235))
    _poste_alto(k, 27.0, 128.0, 0.0, 10.0, 2)
    _poste_alto(k, 47.0, 140.0, 0.0, 10.0, 2)
    # calle exterior
    for x in np.arange(-170.0, 171.0, 4.0):
        if abs(x - 37) > 8:
            k.deco(float(x), 0.012, 142.5, 2.2, 0.02, 0.14, (226, 224, 214), var=0.0)
    # ciudad al fondo (norte, oeste y este; nunca sobre el mar)
    x = -260.0
    while x < 260:
        w = k.rng.uniform(10, 20)
        k.deco(x + w / 2, 0, ZB + 14 + k.rng.uniform(0, 12), w, k.rng.uniform(8, 26), k.rng.uniform(10, 16),
               (64, 60, 62), var=0.12)
        x += w + k.rng.uniform(1, 4)
    for lado, xx, z_ini in ((-1, XA - 14, -70.0), (1, XB + 14, -60.0)):
        z = z_ini
        while z < ZB + 10:
            w = k.rng.uniform(10, 18)
            k.deco(xx + lado * k.rng.uniform(0, 10), 0, z + w / 2, k.rng.uniform(10, 16), k.rng.uniform(6, 20), w,
                   (64, 60, 62), var=0.12)
            z += w + k.rng.uniform(1, 4)
    for x in np.arange(-170.0, 171.0, 40.0):
        _farol(k, float(x) + 13, 147.5, 0.0, 7.0, col_luz=SODIO, radio=18.0, dir_=PI, brazo=1.5)

    # ---------------------------------------------------------------- via del tren
    for zz in (94.3, 95.7):
        k.deco(0, 0.08, zz, 360, 0.12, 0.1, (110, 100, 92), var=0.0)
    for x in np.arange(-178.0, 179.0, 2.4):
        k.deco(float(x), 0.0, 95.0, 0.3, 0.08, 2.6, (84, 66, 50), var=0.1)
    for i, x in enumerate((-160.0, -145.0, -130.0, -115.0)):
        k.grupo(x, 0, 95.0, PI / 2, [(0, 0.8, 0, 3.0, 3.4, 13.4, [(150, 70, 40), (60, 80, 110), (140, 140, 130)][i % 3], "s"),
                                     (0, 0.2, 5, 2.0, 0.6, 1.4, (30, 30, 30), "d"), (0, 0.2, -5, 2.0, 0.6, 1.4, (30, 30, 30), "d")])
    for x in (75.0, 90.0, 105.0):
        k.grupo(x, 0, 95.0, PI / 2, [(0, 0.8, 0, 2.8, 0.4, 13.0, (40, 40, 40), "s"),
                                     (0, 1.2, 0, 2.8, 2.8, 11.0, (210, 210, 206), "s"),
                                     (0, 4.0, 0, 0.8, 0.4, 0.8, (60, 60, 60), "d")])

    # ---------------------------------------------------------------- tanques de combustible
    for (tx, tz), col in (((125.0, 57.0), (226, 226, 220)), ((150.0, 57.0), (214, 214, 206)),
                          ((125.0, 83.0), (220, 220, 214)), ((150.0, 83.0), (230, 228, 220))):
        _tanque(k, tx, tz, 0.0, 8.5, k.rng.uniform(9, 12), col)
    k.barda(_sx(110.0), _sz(40.0), _sx(166.0), _sz(40.0), 1.0, (150, 150, 146), grosor=0.4, huecos=[(137.5, 6.0)])
    k.barda(_sx(110.0), _sz(100.0), _sx(166.0), _sz(100.0), 1.0, (150, 150, 146), grosor=0.4, huecos=[(120.0, 5.0)])
    k.barda(_sx(110.0), _sz(40.0), _sx(110.0), _sz(100.0), 1.0, (150, 150, 146), grosor=0.4, huecos=[(70.0, 6.0)])
    k.barda(_sx(166.0), _sz(40.0), _sx(166.0), _sz(100.0), 1.0, (150, 150, 146), grosor=0.4, huecos=[(70.0, 5.0)])
    for zz in (68.5, 71.5):
        k.deco(137.5, 2.6, zz, 50.0, 0.4, 0.4, (160, 160, 50))
    for xx in (135.5, 139.5):
        k.caja(xx, 0, 70.0, 0.3, 2.6, 0.3, (100, 100, 100))
    for i in range(14):
        px, pz = 116.0 + (i % 7) * 0.75, 46.0 + (i // 7) * 0.75
        k.barril(px, pz, 0.0, (40, 60, 140), explosivo=True)
    for i in range(10):
        px, pz = 158.0 + (i % 5) * 0.75, 95.0 - (i // 5) * 0.75
        k.barril(px, pz, 0.0, (40, 60, 140), explosivo=i % 3 != 0)
    for x in (122.0, 152.0):
        k.deco(x, 0.5, 40.2, 5.0, 1.2, 0.06, (220, 190, 30))
        _letrero(k, "PELIGRO", x, 0.75, 39.95, PI, paso=0.12, col=(30, 30, 30))
    k.pickup(140.0, 33.0, PI / 2, (230, 230, 230), y=0.0)
    for (xx, zz) in ((112.0, 38.0), (164.0, 38.0), (112.0, 102.0), (164.0, 102.0)):
        _poste_alto(k, xx, zz, 0.0, 12.0, 2)

    # ---------------------------------------------------------------- pueblo pesquero y playa
    colores = [(64, 170, 170), (220, 120, 150), (230, 200, 70), (110, 160, 90), (90, 120, 200), (230, 140, 70)]
    chozas = [(-170.0, -88.0, "s"), (-160.0, -86.0, "s"), (-150.0, -88.5, "s"), (-140.0, -86.0, "s"),
              (-168.0, -103.0, "e"), (-128.0, -98.0, "o"), (-118.0, -88.0, "s")]
    for i, (cx_, cz_, lado) in enumerate(chozas):
        _cabana(k, cx_, cz_, 5.0, 4.4, lado, alt(cx_, cz_), madera=colores[i % len(colores)],
                lamina=(150, 140, 120))
        _lampara(k, cx_ + (2.0 if lado != "e" else -2.0), alt(cx_, cz_) + 2.4, cz_ - 2.6 if lado == "s" else cz_,
                 8.0, (1.3, 0.9, 0.5), 0.3)
    k.palmera(-178.0, -96.0, alt(-178, -96), 8.0)
    for x, z in ((-156.0, -80.0), (-134.0, -80.0), (-122.0, -108.0), (-174.0, -116.0), (-112.0, -80.0)):
        k.palmera(x, z, alt(x, z), k.rng.uniform(6.5, 9.0))
    # palapa
    px, pz = -146.0, -108.0
    py = alt(px, pz)
    for sx in (-3.0, 3.0):
        for sz in (-2.5, 2.5):
            k.caja(px + sx, py - 0.2, pz + sz, 0.25, 2.9, 0.25, (110, 84, 56))
    k.deco(px, py + 2.6, pz, 8.0, 0.5, 7.0, (176, 150, 90))
    k.deco(px, py + 3.1, pz, 5.0, 0.6, 4.4, (176, 150, 90))
    for sx in (-1.5, 1.5):
        k.caja(px + sx, py, pz, 1.0, 0.75, 1.0, (130, 96, 60))
    _lampara(k, px, py + 2.5, pz, 10.0, (1.3, 0.9, 0.5), 0.3)
    for i, (x, z, yaw) in enumerate(((-170.0, -122.0, 0.3), (-162.0, -120.0, -0.2), (-152.0, -124.0, 0.5),
                                     (-128.0, -114.0, 2.8), (-118.0, -120.0, 0.1), (-178.0, -112.0, 1.4))):
        _lancha(k, x, z, alt(x, z), yaw, [(240, 240, 236), (60, 120, 190), (220, 80, 60), (70, 160, 120)][i % 4])
    for x, z in ((-158.0, -112.0), (-136.0, -108.0)):
        y = alt(x, z)
        for sx in (-2.0, 2.0):
            k.caja(x + sx, y - 0.2, z, 0.12, 2.2, 0.12, (110, 84, 56))
        k.deco(x, y + 1.0, z, 4.0, 1.2, 0.05, (90, 110, 100))
    for i in range(10):
        x, z = k.rng.uniform(-176, -112), k.rng.uniform(-126, -80)
        if any(abs(x - cx_) < 5 and abs(z - cz_) < 5 for cx_, cz_, _ in chozas):
            continue
        k.caja(x, alt(x, z), z, 0.6, 0.5, 0.45, (110, 90, 60), yaw=k.rng.uniform(0, 3))

    # ---------------------------------------------------------------- faro en la punta rocosa
    fx, fz = 163.0, -116.0
    fy = alt(fx, fz)
    for i in range(7):
        w = 4.2 - i * 0.28
        col = (236, 236, 230) if i % 2 == 0 else (196, 50, 40)
        k.caja(fx, fy - 0.4 + i * 2.6, fz, w, 2.6, w, col, var=0.02)
        k.caja(fx, fy - 0.4 + i * 2.6, fz, w, 2.6, w, col, yaw=PI / 4, var=0.02)
    yt = fy - 0.4 + 7 * 2.6
    k.deco(fx, yt, fz, 3.4, 0.25, 3.4, (60, 60, 64))
    k.deco(fx, yt + 0.25, fz, 1.8, 1.6, 1.8, (255, 236, 180), emis=1.0)
    k.deco(fx, yt + 1.85, fz, 2.2, 0.4, 2.2, (196, 50, 40))
    k.luz(fx, yt + 1.0, fz, 40.0, (1.6, 1.4, 1.0))
    _cabana(k, fx - 8.0, fz + 9.0, 5.0, 4.0, "n", alt(fx - 8, fz + 9), madera=(230, 228, 220), lamina=(196, 50, 40))
    for i in range(36):
        a = k.rng.uniform(0, 2 * PI)
        r = k.rng.uniform(12, 30)
        x, z = fx + math.cos(a) * r, fz + math.sin(a) * r * 0.8
        if z > -95 or x > 179 or (x < 140 and z > -122) or math.hypot(x - FARO[0], z - FARO[1]) < 7:
            continue
        k.roca(x, z, alt(x, z), k.rng.uniform(1.0, 2.6))

    # ---------------------------------------------------------------- iluminacion general y detalles
    for z in np.arange(-80.0, 131.0, 26.0):
        for x in (28.5, 45.5):
            _farol(k, x, float(z), 0.0, 9.0, col_luz=SODIO, radio=20.0, dir_=PI / 2 if x < 37 else -PI / 2, brazo=1.6)
    for x in (-80.0, -20.0, 80.0, 120.0):
        _poste_alto(k, x, -104.0, 0.0, 14.0, 3)
    for x in (-75.0, -25.0, 15.0, 90.0, 125.0):
        _farol(k, x, -125.0, 0.0, 7.0, col_luz=SODIO, radio=18.0, dir_=PI, brazo=1.0)
    for x, z in ((-40.0, 70.0), (80.0, 70.0), (-140.0, 70.0), (-150.0, 20.0), (-30.0, 30.0)):
        _poste_alto(k, x, z, 0.0, 12.0, 2)
    # remolques estacionados
    for i in range(6):
        x = -170.0 + i * 8.0
        k.grupo(x, 0, 50.0, 0.0, [(0, 0.4, 0, 2.6, 3.0, 13.0, k.rng.choice(COLS_CONT), "s"),
                                  (0, 0, 5.8, 0.4, 1.0, 0.4, (40, 40, 40), "d")])
    for i in range(4):
        x = -165.0 + i * 10.0
        k.grupo(x, 0, 15.0, 0.0, [(0, 0, 0, 2.5, 2.8, 3.4, k.rng.choice([(200, 40, 40), (240, 240, 240), (40, 80, 160)]), "s"),
                                  (0, 1.2, 1.72, 2.2, 1.0, 0.05, (40, 48, 56), "d")])
    k.casa(-170, -40, -150, -25, 3.2, (210, 200, 180), frente="e", entrable=False, techo=(90, 90, 90), noche=True)
    _letrero(k, "CAPITANIA DE PUERTO", -149.9, 2.4, -32.5, PI / 2, paso=0.1, col=(40, 50, 70))
    _casa(k, -172, 84, -154, 92, 3.0, (200, 196, 186), frente="s", techo=(100, 100, 100), pretil=True, noche=True)
    _letrero(k, "COMEDOR", -163, 3.1, 83.9, PI, paso=0.12, col=(200, 60, 40))
    for i in range(3):
        k.grupo(-140.0 + i * 9.0, 0, -60.0, 0.0, [(0, 0.0, 0, 2.5, 2.8, 3.4, (230, 230, 230), "s"),
                                                (0, 0.4, -6.2, 2.6, 3.0, 9.0, k.rng.choice(COLS_CONT), "s")])
    for x, z in ((-120.0, 0.0), (-135.0, 30.0), (-160.0, -10.0)):
        for l in range(2):
            _contenedor(k, x, z, l * 2.59, k.rng.choice(COLS_CONT), eje_x=False)

    # ---------------------------------------------------------------- tropa, narcos, vehiculos
    militares = []
    for i in range(18):
        fila, col = divmod(i, 6)
        militares.append((29.5 + col * 3.0, 139.5 + fila * 3.0, PI))
    narcos = [
        (ADUANA[0] - 6, ADUANA[1] + 1, PI, "guardian", None), (ADUANA[0] + 8, 113.5, PI, "guardian", None),
        (-85.0, 45.0, PI / 2, "guardian", None), (-93.0, 51.0, PI / 2, "guardian", None), (-81.0, 42.5, PI / 2, "rondador", None),
        (-85.0, -60.0, PI / 2, "guardian", None), (-93.0, -54.0, PI / 2, "guardian", None), (-78.0, -60.0, PI / 2, "rondador", None),
        (CONT[0], CONT[1], 0.0, "guardian", None), (-20.0, -67.0, 0.0, "rondador", None), (64.0, -35.0, 0.0, "guardian", None),
        (95.0, -19.0, 0.0, "rondador", None), (-30.0, -3.0, 0.0, "guardian", None), (11.0, 13.0, 0.0, "rondador", None),
        (MUELLE[0] - 10, MUELLE[1], PI, "guardian", None), (BARCO[0] + 4, BARCO[1] + 2, PI, "guardian", None),
        (GRUA[0], GRUA[1], PI, "guardian", None), (90.0, -115.0, PI, "rondador", None),
        (TANQ[0], TANQ[1], -PI / 2, "guardian", None), (137.5, 44.0, PI, "guardian", None), (118.0, 70.0, -PI / 2, "rondador", None),
        (PUEBLO[0], PUEBLO[1], 0.0, "guardian", None), (-146.0, -104.0, 0.0, "rondador", None), (-128.0, -92.0, 0.0, "guardian", None),
        (FARO[0], FARO[1], -PI / 2, "guardian", None), (158.0, -112.0, -PI / 2, "rondador", None),
        (PLAYA[0] - 10, PLAYA[1] + 3, 0.0, "rondador", None)]
    puntos = [
        dict(clave="entrada_puerto", nombre="Acceso al puerto", x=ENTRADA[0], z=ENTRADA[1], radio=14, dueno=None, base=False),
        dict(clave="aduana", nombre="Aduana", x=ADUANA[0], z=ADUANA[1], radio=13, dueno=None, base=False),
        dict(clave="bodega_norte", nombre="Bodega 1", x=BOD_N[0], z=BOD_N[1], radio=16, dueno=None, base=False),
        dict(clave="bodega_sur", nombre="Bodega 2", x=BOD_S[0], z=BOD_S[1], radio=16, dueno=None, base=False),
        dict(clave="contenedores", nombre="Patio de contenedores", x=CONT[0], z=CONT[1], radio=16, dueno=None, base=False),
        dict(clave="muelle", nombre="Muelle 3", x=MUELLE[0], z=MUELLE[1], radio=14, dueno=None, base=False),
        dict(clave="barco", nombre="Buque Mar de Cortés", x=BARCO[0], z=BARCO[1], radio=12, dueno=None, base=False),
        dict(clave="grua", nombre="Grúa PV-02", x=GRUA[0], z=GRUA[1], radio=12, dueno=None, base=False),
        dict(clave="tanques", nombre="Tanques de combustible", x=TANQ[0], z=TANQ[1], radio=15, dueno=None, base=False),
        dict(clave="pueblo_pesquero", nombre="Pueblo pesquero", x=PUEBLO[0], z=PUEBLO[1], radio=16, dueno=None, base=False),
        dict(clave="faro", nombre="El faro", x=FARO[0], z=FARO[1], radio=12, dueno=None, base=False),
        dict(clave="playa", nombre="La playa", x=PLAYA[0], z=PLAYA[1], radio=14, dueno=None, base=False)]
    vehiculos = [("humvee", 10.0 - i * 9.0, 144.5, PI / 2, 0) for i in range(3)]
    vehiculos += [("tecnica", 20.0, 40.0, PI, 1), ("suv", -60.0, 22.0, PI, 1), ("tecnica", 100.0, -100.0, -PI / 2, 1)]
    ruta = _remuestrear(_suavizar([(37.0, 146.0), (37.0, -86.0), (34.0, -98.0), (25.0, -109.0), (13.0, -116.0),
                                   (MUELLE[0], MUELLE[1])], 3), 12.0)
    campana = dict(lugar="Puerto Ventura, Michoacán", rutas=dict(puerto=ruta))
    return Nivel(
        nombre="Puerto Ventura",
        descripcion="Noche. Un puerto del Pacífico bajo luces de sodio: contenedores, bodegas, grúas y un buque "
                    "cargado que no debería zarpar.",
        cajas=k.cajas, limites=(XA, XB, ZA, ZB), terreno=ter, color_terreno=color,
        militares=militares, narcos=narcos,
        cielo=(0.03, 0.04, 0.07), niebla_dens=0.011,
        sol_dir=_norm((0.3, -0.6, 0.5)), sol_color=(0.14, 0.16, 0.24), ambiente=(0.08, 0.09, 0.13),
        suelo_color=(0.3, 0.3, 0.3), noche=True, vista=110.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.5,
        hora=(2, 17, 40), gps="N 17°57'26\"  W 102°11'03\"", sonido="viento",
        centro=(20.0, -20.0), orbita=(80.0, 45.0), grano=0.07, puntos=puntos, vehiculos=vehiculos,
        campana=campana)


# ====================================================================== mapa 3: rancho
def _pino(k, x, z, y, h):
    """Pino economico (3 cajas): tronco solido y dos conos de follaje."""
    k.caja(x, y - 0.3, z, 0.5, h * 0.45 + 0.3, 0.5, (84, 60, 40))
    v = k.rng.choice([(38, 66, 40), (48, 78, 44), (32, 58, 38), (56, 84, 48)])
    a = h * 0.36
    yaw = k.rng.uniform(0, 1.5)
    k.caja(x, y + h * 0.3, z, a, h * 0.38, a, v, yaw=yaw, solida=False, bala=False, vista=True)
    k.caja(x, y + h * 0.62, z, a * 0.58, h * 0.36, a * 0.58, v, yaw=yaw + 0.6, solida=False, bala=False, vista=True)


def _caballo(k, x, z, y, yaw, color):
    k.grupo(x, y, z, yaw, [(0, 0.85, 0, 0.6, 0.75, 1.9, color, "s"),
                          (0, 1.35, 1.05, 0.35, 0.8, 0.45, color, "d"),
                          (0, 1.95, 1.35, 0.3, 0.32, 0.75, color, "d"),
                          (0.2, 0, 0.7, 0.14, 0.9, 0.14, color, "d"), (-0.2, 0, 0.7, 0.14, 0.9, 0.14, color, "d"),
                          (0.2, 0, -0.7, 0.14, 0.9, 0.14, color, "d"), (-0.2, 0, -0.7, 0.14, 0.9, 0.14, color, "d"),
                          (0, 1.0, -1.05, 0.12, 0.6, 0.12, (30, 24, 20), "d")])


def _helicoptero(k, x, z, y, yaw):
    neg, vid = (26, 30, 38), (40, 60, 80)
    k.grupo(x, y, z, yaw, [(0, 0.45, 0.4, 2.0, 1.9, 4.6, neg, "s"),
                          (0, 0.9, 2.5, 1.7, 1.2, 1.2, vid, "d"),
                          (0, 1.2, -3.6, 0.5, 0.55, 5.4, neg, "d"),
                          (0, 1.2, -6.2, 0.12, 1.6, 0.9, neg, "d"),
                          (0.3, 1.9, -6.3, 0.05, 1.6, 0.25, (60, 60, 60), "d"),
                          (0, 2.45, 0.3, 0.3, 0.3, 0.3, (40, 40, 40), "d"),
                          (0, 2.6, 0.3, 11.0, 0.06, 0.35, (40, 40, 40), "d"),
                          (0, 2.6, 0.3, 0.35, 0.06, 11.0, (40, 40, 40), "d"),
                          (0.95, 0, 0.4, 0.1, 0.1, 4.0, (60, 60, 60), "d"),
                          (-0.95, 0, 0.4, 0.1, 0.1, 4.0, (60, 60, 60), "d"),
                          (0, 0.6, 0.4, 2.04, 0.3, 4.4, (200, 160, 40), "d")])


def _pared(k, x1, z1, x2, z2, alto, color, y=0.0, puertas=(), ventanas=(), grosor=0.25, alto_puerta=2.4):
    """Muro con huecos dados por centro absoluto: puertas/ventanas = [(centro, ancho)]."""
    base = min(x1, x2) if abs(z2 - z1) < 1e-6 else min(z1, z2)
    k.muro(x1, z1, x2, z2, alto, color, grosor, y=y, puertas=[(c - w / 2 - base, w) for c, w in puertas],
           ventanas=[(c - w / 2 - base, w) for c, w in ventanas], alto_puerta=alto_puerta)


def nivel_rancho():
    k = Constructor(1103)
    XA, XB, ZA, ZB = -210.0, 210.0, -210.0, 210.0
    _rejilla(XA, ZA, 1.5)
    x0, z0, celda = -246.0, -246.0, 3.0
    n = 164
    X, Z = np.meshgrid(x0 + np.arange(n + 1) * celda, z0 + np.arange(n + 1) * celda)

    LZ = (0.0, -178.0)
    SENDERO = (-46.0, -134.0)
    PORTON = (_sx(0.0) if False else 0.75, -64.0)
    PISTA = (140.0, 0.0)
    LAB = (-131.0, 18.0)
    MIRADOR = (-140.0, 150.0)
    WX0, WX1, WZ0, WZ1 = _sx(-72.0), _sx(72.0), _sz(-56.0), _sz(75.0)

    # ---------------------------------------------------------------- terreno
    H = (9 * np.sin(X * 0.012 + 0.6) * np.cos(Z * 0.011 + 0.3) + 5 * np.sin(X * 0.027 + Z * 0.021 + 1.1)
         + 2 * np.sin(X * 0.07 + 2) * np.cos(Z * 0.06 + 1) + 0.7 * np.sin(X * 0.19) * np.cos(Z * 0.17))
    H = H + 30 * np.exp(-((X - MIRADOR[0]) ** 2 + (Z - MIRADOR[1]) ** 2) / (2 * 38 ** 2))
    H = H + 18 * np.exp(-((X - 90) ** 2 + (Z - 175) ** 2) / (2 * 40 ** 2))
    H = H + 14 * np.exp(-((X + 175) ** 2 + (Z + 120) ** 2) / (2 * 40 ** 2))
    H = H + np.clip(np.maximum(np.abs(X), np.abs(Z)) - 205, 0, None) * 0.9
    ter0 = Terreno(x0, z0, celda, H)
    h_pl = _altura_en(ter0, 0, 10)
    H = _aplanar_rect(H, X, Z, WX0 - 10, WZ0 - 10, WX1 + 10, WZ1 + 8, 22, h_pl)
    h_lz = h_pl - 7.0
    H = _aplanar(H, X, Z, LZ[0], LZ[1], 26, 18, h_lz)
    H = _aplanar(H, X, Z, MIRADOR[0], MIRADOR[1], 7, 10, _altura_en(ter0, *MIRADOR))
    ter0 = Terreno(x0, z0, celda, H)
    zs_p = np.linspace(-160, 115, 40)
    h_pi = float(np.median(ter0.altura_vec(np.full(40, 140.0), zs_p)))
    H = _aplanar_rect(H, X, Z, 127, -165, 153, 118, 14, h_pi)
    # caminos: el principal (lz -> porton), al taller de la pista y veredas en el bosque
    gx = _sx(0.0)
    camino = _suavizar([(0.0, -200.0), (0.0, -186.0), (-14.0, -152.0), (-10.0, -118.0), (5.0, -90.0),
                        (gx, -72.0), (gx, -40.0)], 3)
    cam_pista = _suavizar([(WX1 - 2, 20.0), (100.0, 22.0), (127.0, 16.0)], 2)
    veredas = [_suavizar([LZ, (-40.0, -140.0), (-90.0, -92.0), (-126.0, -46.0), (-131.0, 0.0)], 2),
               _suavizar([(-128.0, 40.0), (-122.0, 80.0), (-134.0, 118.0), MIRADOR], 2),
               _suavizar([(_sx(19.5), 100.0), (40.0, 130.0), (90.0, 128.0), (140.0, 112.0)], 2),
               _suavizar([LZ, (60.0, -160.0), (120.0, -150.0), (140.0, -140.0)], 2)]
    ter0 = Terreno(x0, z0, celda, H)
    pc_ = np.array(camino)
    s_ = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(pc_, axis=0).T))])
    i_lz = int(np.argmin(np.hypot(pc_[:, 0] - LZ[0], pc_[:, 1] - LZ[1])))
    i_po = int(np.argmin(np.abs(pc_[:, 1] - (WZ0 - 6))))
    t_ = np.clip((s_ - s_[i_lz]) / (s_[i_po] - s_[i_lz]), 0, 1)
    perfil_cam = h_lz + (h_pl - h_lz) * t_
    d_cam, _, _, hcam = _dist_rej(X, Z, _segs(camino), 15.5, perfil_cam)
    w_ = _suave((d_cam - 4.5) / 9.0)
    H = hcam + (H - hcam) * w_
    ter0 = Terreno(x0, z0, celda, H)
    H, d_cp = _caminos_h(H, X, Z, ter0, [cam_pista], 4.5, 7.0, sigma=25.0)
    d_cam = np.minimum(d_cam, d_cp)
    # rampa suave bajo el tunel de escape (de la meseta a la salida en el bosque)
    tc_x = _sx(18.0) + 1.5
    tun_pl = [(tc_x, 20.0), (tc_x, 75.0), (tc_x, 106.0)]
    d_t, _, _, h_t = _dist_rej(X, Z, _segs(tun_pl), 16.0, np.array([h_pl, h_pl, h_pl - 4.5]))
    H = h_t + (H - h_t) * _suave((d_t - 3.0) / 9.0)
    ter0 = Terreno(x0, z0, celda, H)
    H, d_ver = _caminos_h(H, X, Z, ter0, veredas, 1.6, 4.0, sigma=12.0)
    # el canon del laboratorio
    canon = _suavizar([(-127.0, -52.0), (-131.0, -10.0), (-129.0, 40.0), (-121.0, 72.0)], 2)
    ter0 = Terreno(x0, z0, celda, H)
    piso_c = _perfil(ter0, canon, 10.0)
    pc = np.array(canon)
    dc, _, _, hc = _dist_rej(X, Z, _segs(canon), 40.0, np.minimum(piso_c, piso_c[0]) - 9.0 * _suave(
        (pc[:, 1] + 50) / 30.0) + 0.04 * (pc[:, 1] + 52))
    paredes_c = hc + np.clip(dc - 9.0, 0, None) * 2.4
    H = np.where(dc < 40, np.minimum(H, paredes_c), H)
    ter = Terreno(x0, z0, celda, H)
    alt = ter.altura
    f_cam = Terreno(x0, z0, celda, d_cam)
    f_ver = Terreno(x0, z0, celda, d_ver)
    f_can = Terreno(x0, z0, celda, np.where(dc < 40, dc, 1e6))
    rng = np.random.default_rng(113)

    def color(cx, cz, h, ny):
        pasto = np.array((78, 96, 52)) / 255
        hojas = np.array((62, 80, 44)) / 255
        tierra = np.array((132, 102, 72)) / 255
        roca = np.array((118, 106, 94)) / 255
        empedrado = np.array((150, 138, 120)) / 255
        piso = np.array((170, 156, 130)) / 255
        nn = np.sin(cx * 0.045) * np.cos(cz * 0.05) + 0.5 * np.sin(cx * 0.13 + cz * 0.09)
        col = np.where((nn > 0.2)[:, None], hojas, pasto)
        dentro = ((cx > WX0) & (cx < WX1) & (cz > WZ0) & (cz < WZ1))[:, None]
        col = np.where(dentro, pasto * 1.12, col)
        dcam = f_cam.altura_vec(cx, cz)[:, None]
        col = np.where(dcam < 4.8, tierra, col)
        col = np.where(dentro & (dcam < 6), empedrado, col)
        col = np.where((f_ver.altura_vec(cx, cz) < 1.9)[:, None], tierra * 0.95, col)
        dlz = np.hypot(cx - LZ[0], cz - LZ[1])[:, None]
        col = np.where(dlz < 24, pasto * 1.15, col)
        pista = ((np.abs(cx - 140) < 11) & (cz > -160) & (cz < 112))[:, None]
        col = np.where(pista, tierra * 1.08, col)
        canf = (f_can.altura_vec(cx, cz) < 9.5)[:, None]
        col = np.where(canf, tierra * 0.9, col)
        col = np.where((ny < 0.75)[:, None], roca, col)
        cerca_casa = ((np.abs(cx) < 34) & (cz > -14) & (cz < 28))[:, None]
        col = np.where(cerca_casa, piso, col)
        return col * rng.uniform(0.92, 1.07, (len(cx), 1))

    yp = h_pl
    piedra, cal, teja = (150, 136, 116), (236, 226, 204), (150, 70, 46)
    madera = (100, 70, 46)
    ocupado = []

    # ---------------------------------------------------------------- muralla, porton y servicio
    tc0 = _sx(18.0)
    tc1 = tc0 + 3.0
    tc = (tc0 + tc1) / 2
    k.barda(WX0, WZ0, WX1, WZ0, 3.4, piedra, grosor=0.6, huecos=[(gx, 13.0)], alt=alt)
    k.barda(WX0, WZ1, WX1, WZ1, 3.4, piedra, grosor=0.6, huecos=[(tc, tc1 - tc0)], alt=alt)
    k.barda(WX0, WZ0, WX0, WZ1, 3.4, piedra, grosor=0.6, alt=alt)
    k.barda(WX1, WZ0, WX1, WZ1, 3.4, piedra, grosor=0.6, huecos=[(_sz(20.0), 6.0)], alt=alt)
    for x in np.arange(WX0, WX1 + 0.1, 6.0):
        k.deco(float(x), alt(float(x), WZ0) + 3.4, WZ0, 0.8, 0.25, 0.8, (120, 110, 96))
    ocupado.append((WX0 - 6, WZ0 - 6, WX1 + 6, WZ1 + 6))
    for lado in (-1, 1):
        px = gx + lado * 7.3
        k.caja(px, yp, WZ0, 1.6, 5.2, 1.6, (176, 160, 136))
        k.deco(px, yp + 5.2, WZ0, 2.0, 0.4, 2.0, (120, 110, 96))
        _lampara(k, px, yp + 4.4, WZ0 - 0.9, 12.0, (1.3, 0.95, 0.55), 0.35)
        k.deco(gx + lado * 5.4, yp, WZ0 + 2.6, 0.12, 2.8, 4.2, (40, 40, 40), yaw=lado * 0.6)
    k.deco(gx, yp + 5.4, WZ0, 16.2, 0.8, 0.5, (100, 70, 46))
    _letrero(k, "EL MIRADOR", gx, yp + 5.5, WZ0 - 0.27, PI, paso=0.13, col=(230, 200, 120))
    k.deco(WX1, yp + 3.6, _sz(20.0), 0.7, 0.5, 7.0, (100, 70, 46))

    # ---------------------------------------------------------------- torres
    ts = (_sx(-14.0), _sz(-47.0))
    tn = (_sx(-2.0), _sz(69.0))
    y_ts = k.torre(ts[0], ts[1], yp, 6.0)
    y_tn = k.torre(tn[0], tn[1], yp, 6.0)
    for tx, tz in (ts, tn):
        _lampara(k, tx, yp + 8.4, tz, 20.0, (1.4, 1.3, 1.1), 0.5)

    # ---------------------------------------------------------------- patio delantero y fuente
    for i in range(8):
        a = i * PI / 4
        k.caja(math.cos(a) * 3.2, yp, -22.0 + math.sin(a) * 3.2, 0.5, 0.7, 2.7, (200, 190, 170), yaw=-a)
    k.caja(0.0, yp, -22.0, 1.0, 2.2, 1.0, (210, 200, 180))
    k.deco(0.0, yp + 2.2, -22.0, 2.2, 0.3, 2.2, (210, 200, 180))
    k.deco(0.0, yp + 0.55, -22.0, 5.6, 0.1, 5.6, (60, 110, 150), var=0.0)
    for x in (-20.0, -12.0, 12.0, 20.0):
        k.palmera(x, -30.0, yp, k.rng.uniform(7, 9))
    # jardin: setos, arriates y bancas
    for lado in (-1, 1):
        for z0_, z1_ in ((-52.0, -44.0), (-40.0, -32.0)):
            k.caja(gx + lado * 10.5, yp, (z0_ + z1_) / 2, 1.0, 0.9, z1_ - z0_, (52, 92, 46), var=0.08)
            k.deco(gx + lado * 12.5, yp, (z0_ + z1_) / 2, 2.4, 0.25, z1_ - z0_, (96, 70, 46))
            for i in range(5):
                k.deco(gx + lado * 12.5 + k.rng.uniform(-0.8, 0.8), yp + 0.25, k.rng.uniform(z0_ + 0.5, z1_ - 0.5),
                       0.3, 0.3, 0.3, k.rng.choice([(220, 60, 80), (240, 200, 60), (230, 120, 200), (250, 250, 240)]))
    for x, z, yaw in ((-30.0, -6.0, 0.0), (30.0, -6.0, 0.0), (-8.0, 34.0, PI / 2), (-40.0, -8.0, PI / 2)):
        k.caja(x, yp, z, 2.0, 0.45, 0.6, (120, 84, 56), yaw=yaw)
    for x, z in ((-50.0, 10.0), (-30.0, 60.0), (60.0, 15.0), (-60.0, 66.0), (40.0, 70.0), (-46.0, -10.0)):
        k.arbol(x, z, yp, k.rng.uniform(6, 9), verdes=((60, 100, 50), (72, 112, 54), (50, 90, 46)))
    for z in (-50.0, -38.0):
        for x in (-6.5, 6.5):
            _farol(k, x, z, yp, 4.0, col_luz=(1.3, 0.95, 0.55), radio=12.0, dir_=0.0, brazo=0.3)

    # ---------------------------------------------------------------- la casa grande
    MX0, MX1, MZ0, MZ1 = _sx(-26.0), _sx(26.0), _sz(-8.0), _sz(22.0)
    HX0, HX1 = _sx(-5.0), _sx(5.0)
    CZ0, CZ1 = _sz(6.0), _sz(9.5)
    S1, S2, S3 = _sx(-13.0), _sx(0.0), _sx(13.0)
    AL = 4.0
    k.plano(MX0, MZ0, MX1, MZ1, yp + 0.02, (214, 204, 186))
    k.plano(HX0, MZ0, HX1, CZ1, yp + 0.025, (180, 60, 50))
    cx_m = (HX0 + HX1) / 2
    _pared(k, MX0, MZ0, MX1, MZ0, AL, cal, yp, puertas=[(cx_m, 3.0)],
           ventanas=[(MX0 + 4, 1.6), (MX0 + 10, 1.6), (HX0 - 3, 1.6), (HX1 + 3, 1.6), (MX1 - 10, 1.6), (MX1 - 4, 1.6)])
    _pared(k, MX0, MZ1, MX1, MZ1, AL, cal, yp, puertas=[(tc, DW)],
           ventanas=[((MX0 + S1) / 2, 1.4), ((S1 + S2) / 2, 1.4), ((S2 + S3) / 2, 1.4)])
    _pared(k, MX0, MZ0, MX0, MZ1, AL, cal, yp, puertas=[((CZ0 + CZ1) / 2, DW)],
           ventanas=[((MZ0 + CZ0) / 2, 1.6), ((CZ1 + MZ1) / 2, 1.4)])
    _pared(k, MX1, MZ0, MX1, MZ1, AL, cal, yp, puertas=[((CZ0 + CZ1) / 2, DW)],
           ventanas=[((MZ0 + CZ0) / 2, 1.6), ((CZ1 + MZ1) / 2, 1.4)])
    inter = (226, 214, 190)
    _pared(k, HX0, MZ0, HX0, CZ0, AL, inter, yp, puertas=[((MZ0 + CZ0) / 2, DW)], grosor=0.2)
    _pared(k, HX1, MZ0, HX1, CZ0, AL, inter, yp, puertas=[((MZ0 + CZ0) / 2, DW)], grosor=0.2)
    _pared(k, MX0, CZ0, HX0, CZ0, AL, inter, yp, puertas=[((MX0 + HX0) / 2, DW)], grosor=0.2)
    _pared(k, HX1, CZ0, MX1, CZ0, AL, inter, yp, puertas=[((HX1 + MX1) / 2, DW)], grosor=0.2)
    _pared(k, MX0, CZ1, MX1, CZ1, AL, inter, yp, grosor=0.2,
           puertas=[((MX0 + S1) / 2, DW), ((S1 + S2) / 2, DW), ((S2 + S3) / 2, DW), ((S3 + MX1) / 2, DW)])
    for sx_ in (S1, S2, S3):
        _pared(k, sx_, CZ1, sx_, MZ1, AL, inter, yp, grosor=0.2)
    k.losa(MX0 - 0.4, MZ0 - 0.4, MX1 + 0.4, MZ1 + 0.4, yp + AL, 0.3, (190, 180, 162))
    k._pretil(MX0 - 0.4, MZ0 - 0.4, MX1 + 0.4, MZ1 + 0.4, yp + AL + 0.3, cal, 0.7)
    for x in np.arange(MX0, MX1 + 0.1, 4.0):
        k.deco(float(x), yp + AL + 0.3, MZ0 - 0.55, 4.0, 0.25, 0.5, teja)
    # portal con columnas
    for x in (MX0 + 1, HX0 - 4, HX0, HX1, HX1 + 4, MX1 - 1):
        k.caja(x, yp, MZ0 - 3.2, 0.5, 3.8, 0.5, (240, 234, 220))
    k.caja((MX0 + MX1) / 2, yp + 3.8, MZ0 - 1.7, MX1 - MX0 + 1, 0.3, 3.6, teja)
    for x in (HX0 - 2, HX1 + 2):
        _lampara(k, x, yp + 3.7, MZ0 - 1.8, 11.0, (1.3, 0.95, 0.55), 0.3)
    _letrero(k, "EL MIRADOR", cx_m, yp + 4.2, MZ0 - 3.53, PI, paso=0.09, col=(90, 50, 30))
    # sala
    sx0, sz0 = MX0, MZ0
    k.caja((MX0 + HX0) / 2, yp, sz0 + 2.0, 6.0, 0.8, 1.0, (120, 40, 40))
    k.caja(MX0 + 2.0, yp, (MZ0 + CZ0) / 2, 1.0, 0.8, 4.0, (120, 40, 40))
    k.caja((MX0 + HX0) / 2, yp, (MZ0 + CZ0) / 2, 2.0, 0.45, 1.2, (90, 60, 40))
    k.caja((MX0 + HX0) / 2, yp, CZ0 - 0.5, 3.0, 1.6, 0.4, (30, 30, 30))
    k.deco((MX0 + HX0) / 2, yp + 0.03, (MZ0 + CZ0) / 2, 8.0, 0.01, 5.0, (150, 110, 60), var=0.0)
    _lampara(k, (MX0 + HX0) / 2, yp + 3.8, (MZ0 + CZ0) / 2, 11.0, (1.3, 1.0, 0.7), 0.5)
    # comedor
    k.caja((HX1 + MX1) / 2, yp, (MZ0 + CZ0) / 2, 7.0, 0.8, 1.6, (110, 70, 40))
    for i in range(6):
        for lado in (-1, 1):
            k.caja((HX1 + MX1) / 2 - 2.8 + i * 1.12, yp, (MZ0 + CZ0) / 2 + lado * 1.25, 0.5, 1.0, 0.5,
                   (90, 56, 34))
    k.caja(MX1 - 0.6, yp, (MZ0 + CZ0) / 2, 0.6, 2.0, 3.0, (100, 64, 40))
    _lampara(k, (HX1 + MX1) / 2, yp + 3.6, (MZ0 + CZ0) / 2, 11.0, (1.4, 1.1, 0.7), 0.7)
    # recamaras
    for xa, xb, col in ((MX0, S1, (150, 60, 80)), (S1, S2, (60, 90, 140)), (S2, S3, (200, 190, 170))):
        k.caja((xa + xb) / 2, yp, MZ1 - 2.0, 2.4, 0.6, 2.6, col)
        k.deco((xa + xb) / 2, yp + 0.6, MZ1 - 0.9, 2.4, 0.5, 0.3, (100, 64, 40))
        k.caja(xa + 0.6, yp, MZ1 - 1.2, 0.8, 2.2, 1.4, (100, 64, 40))
        _lampara(k, (xa + xb) / 2, yp + 3.8, (CZ1 + MZ1) / 2, 9.0, (1.3, 1.0, 0.7), 0.35)
    # despacho
    dcx, dcz = (S3 + MX1) / 2, (CZ1 + MZ1) / 2
    k.caja(dcx - 1.5, yp, dcz - 1.0, 2.6, 0.8, 1.2, (80, 50, 30))
    k.caja(dcx - 1.5, yp, dcz + 0.2, 0.7, 1.1, 0.7, (40, 30, 26))
    k.caja(MX1 - 0.5, yp, dcz, 0.6, 2.6, 4.0, (90, 60, 36))
    for i in range(4):
        k.deco(MX1 - 0.82, yp + 0.4 + i * 0.6, dcz, 0.06, 0.4, 3.6,
               k.rng.choice([(150, 40, 40), (40, 80, 120), (200, 180, 120), (60, 100, 60)]))
    k.caja(S3 + 0.7, yp, MZ1 - 1.0, 1.0, 1.1, 1.0, (60, 64, 70))
    k.deco(tc - 2.2, yp, MZ1 - 0.7, 1.4, 2.6, 0.5, (90, 60, 36), yaw=0.5)
    k.deco(dcx - 1.5, yp + 0.8, dcz - 1.0, 0.6, 0.15, 0.4, (60, 130, 60))
    k.deco(dcx - 0.8, yp + 0.8, dcz - 1.1, 0.4, 0.2, 0.3, (60, 130, 60))
    k.deco(S3 + 0.12, yp + 1.6, dcz, 0.05, 1.2, 2.0, (200, 196, 180))
    _lampara(k, dcx, yp + 3.8, dcz, 9.0, (1.3, 1.0, 0.7), 0.35)
    ocupado.append((MX0 - 6, MZ0 - 6, MX1 + 6, MZ1 + 4))

    # ---------------------------------------------------------------- tunel de escape
    ZE = 98.0
    z = MZ1
    while z < ZE - 0.1:
        z2 = min(ZE, z + 6.0)
        zm = (z + z2) / 2
        y = alt(tc, zm)
        for xw in (tc0, tc1):
            k.caja(xw, y - 0.6, zm, 0.3, 3.2, z2 - z + 0.05, piedra if z < WZ1 else (110, 100, 88))
        k.caja(tc, y + 2.6, zm, tc1 - tc0 + 0.3, 0.25, z2 - z + 0.05, (96, 90, 80))
        if z >= WZ1:
            k.deco(tc, y + 2.85, zm, tc1 - tc0 + 2.6, 0.9, z2 - z + 0.4, (92, 80, 56), var=0.12)
            if k.rng.random() < 0.6:
                _matorral(k, tc + k.rng.uniform(-1.5, 1.5), zm, y + 3.5)
        else:
            k.deco(tc, y + 2.85, zm, tc1 - tc0 + 0.4, 0.2, z2 - z + 0.05, (120, 110, 96))
        k.plano(tc0, z, tc1, z2, y + 0.03, (70, 64, 56))
        z = z2
    for zz in np.arange(MZ1 + 6, ZE, 12.0):
        y = alt(tc, float(zz))
        _lampara(k, tc, y + 2.45, float(zz), 6.0, (1.2, 0.9, 0.5), 0.2)
    ye = alt(tc, ZE)
    for xw in (tc0 - 0.4, tc1 + 0.4):
        k.caja(xw, ye - 0.4, ZE, 0.6, 3.4, 0.6, (120, 120, 116))
    k.deco(tc, ye + 2.9, ZE, tc1 - tc0 + 1.4, 0.4, 0.7, (120, 120, 116))
    k.deco(tc1 - 0.2, ye, ZE + 1.0, 0.08, 2.4, 2.4, (70, 74, 70), yaw=-0.9)
    TUNEL = (tc, ZE + 3.5)

    # ---------------------------------------------------------------- alberca y palapa
    ax, az = 44.0, -18.0
    k.plano(ax - 13, az - 9, ax + 13, az + 9, yp + 0.03, (214, 206, 190))
    k.caja(ax, yp, az, 16.0, 0.45, 8.0, (40, 130, 170))
    for (px, pz, w, d) in ((ax, az - 4.15, 16.6, 0.3), (ax, az + 4.15, 16.6, 0.3), (ax - 8.15, az, 0.3, 8.0),
                           (ax + 8.15, az, 0.3, 8.0)):
        k.caja(px, yp, pz, w, 0.6, d, (226, 222, 210))
    k.deco(ax, yp + 0.46, az, 15.6, 0.02, 7.6, (80, 190, 220), emis=0.35, var=0.0)
    k.luz(ax, yp + 1.0, az, 10.0, (0.5, 0.9, 1.3))
    pax, paz = ax + 12.0, az - 13.0
    for sx_ in (-3.0, 3.0):
        for sz_ in (-3.0, 3.0):
            k.caja(pax + sx_, yp - 0.2, paz + sz_, 0.25, 3.0, 0.25, (110, 84, 56))
    k.deco(pax, yp + 2.7, paz, 8.4, 0.5, 8.4, (176, 150, 90))
    k.deco(pax, yp + 3.2, paz, 5.4, 0.6, 5.4, (176, 150, 90))
    k.deco(pax, yp + 3.8, paz, 2.4, 0.5, 2.4, (176, 150, 90))
    k.caja(pax, yp, paz + 1.6, 3.6, 1.1, 0.6, (120, 84, 56))
    for i in range(3):
        k.caja(pax - 1.2 + i * 1.2, yp, paz + 0.6, 0.4, 0.75, 0.4, (90, 60, 40))
    for i in range(4):
        k.caja(ax - 6 + i * 3.6, yp, az + 6.0, 0.8, 0.4, 2.0, (236, 236, 230))
    _lampara(k, pax, yp + 2.6, paz, 10.0, (1.3, 0.95, 0.55), 0.3)
    ALBERCA = (ax - 2.0, az - 8.0)

    # ---------------------------------------------------------------- caballerizas
    cbx0, cbx1, cbz0, cbz1 = _sx(-68.0), _sx(-44.0), _sz(20.0), _sz(34.0)
    _pared(k, cbx0, cbz0, cbx1, cbz0, 3.2, (150, 104, 70), yp, grosor=0.3)
    _pared(k, cbx0, cbz1, cbx1, cbz1, 3.2, (150, 104, 70), yp, grosor=0.3)
    _pared(k, cbx0, cbz0, cbx0, cbz1, 3.2, (150, 104, 70), yp, grosor=0.3, puertas=[((cbz0 + cbz1) / 2, DW)])
    for zz in np.arange(cbz0 + 3.5, cbz1 - 1.0, 3.5):
        k.caja(cbx0 + 2.0, yp, float(zz), 4.0, 1.4, 0.15, madera)
    for i, zz in enumerate(np.arange(cbz0 + 1.75, cbz1 - 1.0, 3.5)):
        if i % 3 != 2:
            _caballo(k, cbx0 + 1.8, float(zz), yp, PI / 2 + k.rng.uniform(-0.2, 0.2),
                     k.rng.choice([(90, 60, 36), (60, 40, 30), (150, 120, 90), (230, 226, 216)]))
    k.caja((cbx0 + cbx1) / 2, yp + 3.2, (cbz0 + cbz1) / 2, cbx1 - cbx0 + 1.2, 0.2, cbz1 - cbz0 + 1.2, (130, 90, 60))
    for zz in (cbz0 + 0.3, cbz1 - 0.3):
        k.caja(cbx1 - 0.3, yp, zz, 0.3, 3.2, 0.3, madera)
    k.caja(cbx1 - 0.3, yp, (cbz0 + cbz1) / 2, 0.3, 3.2, 0.3, madera)
    for i in range(5):
        k.caja(cbx0 + 6 + (i % 3) * 1.3, yp + (i // 3) * 0.9, cbz1 - 1.5, 1.2, 0.9, 0.9, (210, 190, 100))
    # corral
    co = (_sx(-68.0), _sz(40.0), _sx(-44.0), _sz(62.0))
    for (a, b, c, d) in ((co[0], co[1], co[2], co[1]), (co[0], co[3], co[2], co[3]), (co[0], co[1], co[0], co[3]),
                         (co[2], co[1], co[2], co[3])):
        hs = [((a + c) / 2, 3.0)] if (b == d == co[1]) else ()
        k.barda(a, b, c, d, 1.3, (120, 92, 64), grosor=0.15, huecos=hs, y=yp)
    for i in range(3):
        _caballo(k, co[0] + 6 + i * 6, co[1] + 8 + (i % 2) * 6, yp, k.rng.uniform(0, 6),
                 k.rng.choice([(90, 60, 36), (60, 40, 30), (150, 120, 90)]))
    _lampara(k, cbx1 + 0.5, yp + 3.0, (cbz0 + cbz1) / 2, 11.0, (1.3, 0.95, 0.55), 0.3)
    CABALL = (cbx1 + 6.0, (cbz0 + cbz1) / 2)

    # ---------------------------------------------------------------- helipuerto
    hx, hz = 46.0, 50.0
    k.plano(hx - 10, hz - 10, hx + 10, hz + 10, yp + 0.03, (120, 120, 118))
    for (px, pz, w, d) in ((hx - 2.5, hz, 0.8, 7.0), (hx + 2.5, hz, 0.8, 7.0), (hx, hz, 4.2, 0.8)):
        k.deco(px, yp + 0.045, pz, w, 0.01, d, (240, 240, 236), var=0.0)
    for i in range(8):
        a = i * PI / 4
        k.deco(hx + math.cos(a) * 9.5, yp + 0.05, hz + math.sin(a) * 9.5, 0.3, 0.15, 0.3, (255, 200, 80), emis=1.0)
    k.luz(hx, yp + 3.0, hz, 14.0, (1.2, 1.1, 0.8))
    _helicoptero(k, hx, hz + 2.0, yp, 0.3)
    k.caja(hx + 11.5, yp, hz - 6, 1.2, 1.4, 2.0, (200, 40, 30))
    for i in range(4):
        k.barril(hx + 12 + (i % 2) * 0.7, hz - 2 + (i // 2) * 0.7, yp, (40, 60, 140), explosivo=True)
    HELI = (hx - 1.0, hz - 7.5)

    # ---------------------------------------------------------------- capilla
    _casa(k, -26.0, 48.0, -12.0, 66.0, 5.6, (240, 232, 214), frente="s", y=yp, techo=(170, 160, 140), pretil=True,
          divisiones=False, muebles=False, puerta_trasera=False, piso=(170, 150, 120))
    k.deco(_sx(-19.0), yp + 5.8, _sz(48.0), 4.0, 2.6, 0.4, (240, 232, 214))
    k.deco(_sx(-19.0), yp + 7.0, _sz(48.0) - 0.22, 0.9, 1.0, 0.05, (60, 50, 40))
    k.deco(_sx(-19.0), yp + 8.4, _sz(48.0), 0.15, 1.4, 0.15, (60, 50, 40))
    k.deco(_sx(-19.0), yp + 9.0, _sz(48.0), 0.8, 0.15, 0.15, (60, 50, 40))
    for fila in range(5):
        zf = _sz(48.0) + 3.5 + fila * 2.2
        for xa, xb in ((-24.8, -20.6), (-17.4, -13.2)):
            k.caja((xa + xb) / 2, yp, zf, xb - xa, 0.5, 0.45, (110, 76, 48))
    k.caja(_sx(-19.0), yp, _sz(66.0) - 1.2, 2.4, 1.0, 1.0, (236, 236, 236))
    for i in range(6):
        k.deco(_sx(-19.0) - 1.0 + i * 0.4, yp + 1.0, _sz(66.0) - 1.1, 0.06, 0.25, 0.06, (255, 220, 150), emis=1.0)
    k.deco(_sx(-19.0), yp + 2.4, _sz(66.0) - 0.2, 1.6, 2.0, 0.06, (200, 170, 80), emis=0.3)
    k.luz(_sx(-19.0), yp + 2.0, _sz(66.0) - 2.0, 9.0, (1.4, 0.9, 0.5))
    CAPILLA = (_sx(-19.0), _sz(48.0) - 4.0)

    # ---------------------------------------------------------------- casas de la servidumbre
    for (a, b, c, d, fr) in ((-68.0, -50.0, -58.0, -42.0, "e"), (-68.0, -38.0, -58.0, -30.0, "e"),
                             (-50.0, -50.0, -40.0, -42.0, "n")):
        _casa(k, a, b, c, d, 2.9, (210, 190, 160), frente=fr, y=yp, techo=(130, 120, 110), noche=True)
    k.deco(-54.0, yp, -26.0, 0.1, 2.0, 0.1, (90, 90, 90))
    k.deco(-50.0, yp, -26.0, 0.1, 2.0, 0.1, (90, 90, 90))
    k.deco(-52.0, yp + 1.8, -26.0, 4.0, 0.02, 0.02, (200, 200, 200))
    for i in range(3):
        k.deco(-53.2 + i * 1.1, yp + 1.2, -26.0, 0.8, 0.6, 0.03, k.rng.choice([(200, 60, 60), (60, 90, 200), (230, 230, 230)]))
    _lampara(k, -56.0, yp + 2.8, -40.0, 10.0, (1.3, 0.95, 0.55), 0.3)

    # ---------------------------------------------------------------- vehiculos estacionados y detalles del patio
    k.suv(-24.0, -40.0, 0.0, y=yp)
    k.suv(28.0, -46.0, 0.2, (200, 200, 205), y=yp)
    for x, z in ((-40.0, 0.0), (-40.0, 12.0), (38.0, 12.0), (60.0, 0.0), (-62.0, 0.0), (60.0, 28.0)):
        k.arbol(x, z, yp, k.rng.uniform(7, 10))
    for x, z in ((-34.0, -20.0), (34.0, 28.0), (-34.0, 40.0), (8.0, 46.0), (-60.0, -16.0), (62.0, -40.0)):
        _farol(k, x, z, yp, 4.5, col_luz=(1.3, 0.95, 0.55), radio=13.0, dir_=0.0, brazo=0.3)
    for i in range(6):
        k.barril(64.0 + (i % 3) * 0.7, 60.0 + (i // 3) * 0.7, yp, (40, 60, 140), explosivo=i % 2 == 0)
    k.cabana(62.0, 66.0, 5.0, 4.0, "o", yp) if False else _cabana(k, 63.0, 66.0, 5.0, 4.0, "o", yp)

    # ---------------------------------------------------------------- pista de aterrizaje
    for z in np.arange(-150.0, 106.0, 14.0):
        k.deco(140.0, h_pi + 0.02, float(z), 0.6, 0.03, 5.0, (230, 226, 210), var=0.0)
    for z in np.arange(-158.0, 112.0, 24.0):
        for x in (129.0, 151.0):
            k.deco(x, h_pi, float(z), 0.35, 0.3, 0.35, (255, 220, 120), emis=1.0)
    k.avioneta(140.0, -110.0, 0.0, y=h_pi, color=(236, 236, 232), franja=(160, 30, 30))
    _cabana(k, 160.0, -60.0, 6.0, 5.0, "o", h_pi, madera=(140, 140, 136), lamina=(110, 110, 106))
    for i in range(8):
        k.barril(156.0 + (i % 4) * 0.7, -52.0 + (i // 4) * 0.7, h_pi, (40, 60, 140), explosivo=i % 2 == 0)
    k.caja(140.0, h_pi, 112.0, 0.12, 5.0, 0.12, (200, 200, 200))
    k.deco(140.9, h_pi + 4.4, 112.0, 1.6, 0.5, 0.5, (240, 120, 30))
    k.pickup(156.0, -70.0, 0.3, (40, 40, 46), y=h_pi)
    _farol(k, 156.0, -48.0, h_pi, 6.0, col_luz=(1.3, 0.95, 0.55), radio=14.0, dir_=-PI / 2)
    ocupado.append((124.0, -166.0, 156.0, 118.0))
    ocupado.append((150.0, -70.0, 170.0, -45.0))

    # ---------------------------------------------------------------- laboratorio en el canon
    ly_ = alt(*LAB)
    ocupado.append((LAB[0] - 12, LAB[1] - 24, LAB[0] + 12, LAB[1] + 24))
    for dz, lado in ((-10.0, "e"), (8.0, "e")):
        _cabana(k, LAB[0] - 4.0, LAB[1] + dz, 5.0, 5.0, lado, alt(LAB[0] - 4, LAB[1] + dz), madera=(120, 96, 70))
    for dz in (-2.0, 16.0):
        px, pz = LAB[0] + 4.0, LAB[1] + dz
        y = alt(px, pz)
        for sx_ in (-1.8, 1.8):
            for sz_ in (-1.8, 1.8):
                k.caja(px + sx_, y, pz + sz_, 0.12, 2.3, 0.12, (90, 70, 50))
        k.deco(px, y + 2.3, pz, 4.2, 0.06, 4.2, (40, 80, 150))
        k.caja(px, y, pz, 2.0, 0.85, 0.9, (100, 75, 50))
        k.cajas_paquetes(px, pz, y + 0.85, 8)
    for i in range(10):
        px, pz = LAB[0] + 6.5 + (i % 2) * 0.7, LAB[1] + 4 + (i // 2) * 0.75
        k.barril(px, pz, alt(px, pz), (40, 60, 140), explosivo=i % 3 == 0)
    k.caja(LAB[0] - 6.0, ly_, LAB[1] - 2.0, 1.4, 1.0, 1.0, (200, 180, 40))
    k.pickup(LAB[0] + 3.0, LAB[1] - 16.0, 0.2, (230, 230, 230), y=alt(LAB[0] + 3, LAB[1] - 16))
    fx_, fz_ = LAB[0] + 1.0, LAB[1] + 6.0
    fy_ = alt(fx_, fz_)
    for i in range(6):
        a = i * PI / 3
        k.caja(fx_ + math.cos(a) * 0.7, fy_, fz_ + math.sin(a) * 0.7, 0.35, 0.25, 0.35, (90, 90, 90))
    k.fuegos.append(((fx_, fy_ + 0.2, fz_), 0.8))
    k.luz(fx_, fy_ + 1.2, fz_, 10.0, (1.4, 0.7, 0.3))
    _lampara(k, LAB[0] + 4.0, ly_ + 2.2, LAB[1] - 2.0, 9.0, (1.2, 1.2, 1.0), 0.3)
    for i in range(46):
        zz = k.rng.uniform(-50, 72)
        xc = float(np.interp(zz, pc[:, 1], pc[:, 0]))
        lado = k.rng.choice((-1, 1))
        x = xc + lado * k.rng.uniform(11.5, 15.0)
        k.roca(x, zz, alt(x, zz), k.rng.uniform(1.0, 2.6))

    # ---------------------------------------------------------------- mirador
    mx_, mz_ = MIRADOR
    my_ = alt(mx_, mz_)
    ocupado.append((mx_ - 9, mz_ - 9, mx_ + 9, mz_ + 9))
    y_mir = k.torre(_sx(mx_ + 4.0), _sz(mz_ - 3.0), alt(mx_ + 4, mz_ - 3), 4.0)
    for a in (30, 110, 200, 290):
        r = math.radians(a)
        px, pz = mx_ + math.cos(r) * 6.0, mz_ + math.sin(r) * 6.0
        _costales(k, px, pz, alt(px, pz), 2.6, -r + PI / 2)
    k.carpa(mx_ - 3.0, mz_ + 3.0, my_, 3.0, 3.0, (70, 80, 60))

    # ---------------------------------------------------------------- zona de aterrizaje
    for i in range(6):
        a = i * PI / 3 + 0.3
        px, pz = LZ[0] + math.cos(a) * 20.0, LZ[1] + math.sin(a) * 20.0
        k.deco(px, alt(px, pz), pz, 0.4, 0.3, 0.4, (255, 120, 40), emis=0.8)
    ocupado.append((LZ[0] - 30, LZ[1] - 30, LZ[0] + 30, LZ[1] + 30))

    # ---------------------------------------------------------------- bosque
    pts = rng.uniform((XA + 2, ZA + 2), (XB - 2, ZB - 2), (9000, 2))
    px_, pz_ = pts[:, 0], pts[:, 1]
    ok = (f_cam.altura_vec(px_, pz_) > 8) & (f_ver.altura_vec(px_, pz_) > 3.5) & (f_can.altura_vec(px_, pz_) > 13)
    ok &= ~((np.abs(px_ - tc) < 5) & (pz_ > WZ1) & (pz_ < ZE + 6))
    pts = pts[ok]
    n_p = 0
    for x, z in pts:
        x, z = float(x), float(z)
        if any(a - 2 <= x <= c + 2 and b - 2 <= z <= d + 2 for a, b, c, d in ocupado):
            continue
        y = alt(x, z)
        r = k.rng.random()
        if r < 0.78:
            _pino(k, x, z, y, k.rng.uniform(8, 15))
        elif r < 0.88:
            k.roca(x, z, y, k.rng.uniform(0.6, 2.2))
        else:
            _matorral(k, x, z, y)
        n_p += 1
        if n_p > 1250:
            break
    k.siluetas(XA, XB, ZA, ZB, 40, (52, 62, 58), 20, 45, paso=50, prof=(30, 50), giro=0.5)

    # ---------------------------------------------------------------- tropa, narcos, vehiculos
    militares = []
    for i in range(18):
        fila, col = divmod(i, 6)
        militares.append((LZ[0] - 7.5 + col * 3.0, LZ[1] - 6.0 + fila * 3.0, 0.0))
    MANSION = (cx_m, (MZ0 + CZ0) / 2)
    DESPACHO = (tc, dcz + 1.5)
    narcos = [
        (PORTON[0] - 4, WZ0 + 4, PI, "guardian", None), (PORTON[0] + 4, WZ0 + 4, PI, "guardian", None),
        (ts[0], ts[1], PI, "guardian", y_ts), (tn[0], tn[1], 0.0, "guardian", y_tn),
        (MANSION[0], MANSION[1], PI, "guardian", None), ((MX0 + HX0) / 2, MZ0 + 4.5, PI, "guardian", None),
        ((HX1 + MX1) / 2, MZ0 + 4.5, PI, "guardian", None), (DESPACHO[0], DESPACHO[1], PI, "guardian", None),
        ((S1 + S2) / 2, (CZ0 + CZ1) / 2, PI / 2, "rondador", None), (cx_m + 3, MZ0 - 6, PI, "guardian", None),
        (ALBERCA[0], ALBERCA[1], PI, "guardian", None), (pax - 2, paz - 4, PI, "rondador", None),
        (CABALL[0], CABALL[1], -PI / 2, "guardian", None), (co[2] + 4, co[1] + 6, -PI / 2, "rondador", None),
        (HELI[0], HELI[1], PI, "guardian", None), (CAPILLA[0] + 4, CAPILLA[1], PI, "rondador", None),
        (-50.0, -36.0, PI, "rondador", None), (40.0, -40.0, PI, "rondador", None),
        (TUNEL[0], TUNEL[1] + 2, PI, "guardian", None),
        (LAB[0], LAB[1], PI, "guardian", None), (LAB[0] + 2, LAB[1] - 9, PI, "guardian", None),
        (LAB[0] - 2, LAB[1] + 20, PI, "rondador", None),
        (MIRADOR[0], MIRADOR[1], -PI / 2, "guardian", None), (PISTA[0] - 4, PISTA[1] - 104, PI, "guardian", None),
        (PISTA[0] + 2, PISTA[1], PI, "rondador", None), (160.0, -56.0, -PI / 2, "guardian", None),
        (SENDERO[0] + 2, SENDERO[1] + 2, PI, "rondador", None), (PORTON[0] + 2, PORTON[1] - 14, PI, "rondador", None)]
    puntos = [
        dict(clave="lz", nombre="Zona de aterrizaje", x=LZ[0], z=LZ[1], radio=18, dueno=None, base=False),
        dict(clave="sendero", nombre="La vereda", x=SENDERO[0], z=SENDERO[1], radio=12, dueno=None, base=False),
        dict(clave="porton", nombre="El portón", x=PORTON[0], z=PORTON[1], radio=12, dueno=None, base=False),
        dict(clave="mansion", nombre="La casa grande", x=MANSION[0], z=MANSION[1], radio=14, dueno=None, base=False),
        dict(clave="despacho", nombre="El despacho", x=DESPACHO[0], z=DESPACHO[1], radio=8, dueno=None, base=False),
        dict(clave="tunel_salida", nombre="Salida del túnel", x=TUNEL[0], z=TUNEL[1], radio=10, dueno=None, base=False),
        dict(clave="alberca", nombre="La alberca", x=ALBERCA[0], z=ALBERCA[1], radio=13, dueno=None, base=False),
        dict(clave="caballerizas", nombre="Caballerizas", x=CABALL[0], z=CABALL[1], radio=13, dueno=None, base=False),
        dict(clave="helipuerto", nombre="Helipuerto", x=HELI[0], z=HELI[1], radio=13, dueno=None, base=False),
        dict(clave="pista", nombre="Pista de aterrizaje", x=PISTA[0], z=PISTA[1], radio=16, dueno=None, base=False),
        dict(clave="capilla", nombre="La capilla", x=CAPILLA[0], z=CAPILLA[1], radio=11, dueno=None, base=False),
        dict(clave="laboratorio", nombre="Laboratorio del cañón", x=LAB[0], z=LAB[1], radio=16, dueno=None, base=False),
        dict(clave="mirador", nombre="El mirador", x=MIRADOR[0], z=MIRADOR[1], radio=10, dueno=None, base=False),
        dict(clave="torre_n", nombre="Torre norte", x=tn[0], z=tn[1], radio=9, dueno=None, base=False),
        dict(clave="torre_s", nombre="Torre sur", x=ts[0], z=ts[1], radio=9, dueno=None, base=False)]
    vehiculos = [("suv", 14.0, -44.0, 0.0, 1), ("suv", -14.0, -30.0, 0.0, 1), ("tecnica", 40.0, -48.0, 0.0, 1)]
    vehiculos += [("humvee", LZ[0] + 14.0, LZ[1] - 6.0, 0.0, 0), ("humvee", LZ[0] - 14.0, LZ[1] - 6.0, 0.0, 0)]
    ruta = _remuestrear([p for p in camino if p[1] >= -184.0], 12.0)
    campana = dict(lugar="Sierra de Badiraguato, Sinaloa", rutas=dict(camino=ruta),
                   tunel=dict(entrada=DESPACHO, salida=TUNEL, eje_x=tc, z0=MZ1, z1=ZE))
    return Nivel(
        nombre="Rancho El Mirador",
        descripcion="Noche cerrada en la sierra. La casa grande del capo, amurallada sobre una meseta: "
                    "caballerizas, capilla, helipuerto, una pista y un túnel que nadie debería conocer.",
        cajas=k.cajas, limites=(XA, XB, ZA, ZB), terreno=ter, color_terreno=color,
        militares=militares, narcos=narcos,
        cielo=(0.03, 0.04, 0.07), niebla_dens=0.010,
        sol_dir=_norm((0.35, -0.55, 0.45)), sol_color=(0.16, 0.18, 0.28), ambiente=(0.08, 0.09, 0.13),
        suelo_color=(0.28, 0.3, 0.22), noche=True, vista=110.0, luces=k.luces, fuegos=k.fuegos, celda_nav=1.5,
        hora=(1, 48, 3), gps="N 25°22'40\"  W 107°33'12\"", sonido="grillos",
        centro=(0.0, 0.0), orbita=(90.0, 50.0), grano=0.07, puntos=puntos, vehiculos=vehiculos,
        campana=campana)


def _altura_en(ter, x, z):
    return float(ter.altura(x, z))


def carretera_entre(zc, xa, xb, paso=2.0):
    xs = np.arange(xa, xb + 1e-6, paso)
    return [(float(x), zc(float(x))) for x in xs]


MAPAS_B = {"carretera": nivel_carretera, "puerto": nivel_puerto, "rancho": nivel_rancho}
