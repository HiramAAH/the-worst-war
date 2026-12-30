"""Vegetacion menuda instanciada: pasto, flores, arbustos y piedritas sobre el suelo de cada mapa.

Solo es posible con instancing: un mapa lleva decenas de miles de matas que comparten 6 mallas. La
siembra es determinista (misma semilla por mapa) y no toca la fisica ni la navegacion.

Donde se siembra: se rasteriza la superficie superior del nivel (cajas y terreno) en una rejilla de
0.5 m. Solo se siembra donde lo de arriba es el suelo (no dentro de casas, ni sobre calles, autos o
muros) y segun el color de ese suelo: verde = pasto tupido con flores y arbustos; tierra/arena = matas
secas y piedritas; asfalto, concreto, agua = nada.
"""
import math

import numpy as np

from . import mallas_escenario

RES = 0.5               # metros por celda de la rejilla de superficie
MAX_INSTANCIAS = 260000

# (densidad por m2, [(malla, peso, tinte del color del suelo)])
_CLASES = {
    "verde": (1.8, [("pasto", 0.84, (0.95, 1.12, 0.8)), ("flores0", 0.03, None), ("flores1", 0.025, None),
                     ("flores2", 0.025, None), ("arbusto", 0.035, (0.85, 1.05, 0.75)),
                     ("piedritas", 0.045, (1.25, 1.2, 1.15))]),
    "seco": (0.16, [("pasto", 0.55, (1.3, 1.2, 0.72)), ("piedritas", 0.33, (1.25, 1.2, 1.15)),
                    ("arbusto", 0.12, (0.95, 1.15, 0.6))]),
}


def _clase(col, area_grande):
    """0 nada, 1 verde, 2 seco (vectorizado; col en 0..1)."""
    r, g, b = col[:, 0], col[:, 1], col[:, 2]
    lum = (r + g + b) / 3
    verde = (g > r * 1.03) & (g > b * 1.1) & (lum > 0.06)
    seco = ~verde & (r >= g * 0.97) & (r > b * 1.12) & (lum > 0.12) & (lum < 0.75) & area_grande
    return np.where(verde, 1, np.where(seco, 2, 0))


def _suelo(ter, x, z):
    if ter is None:
        return np.zeros_like(x)
    return ter.altura_vec(x, z)


def sembrar(nivel, semilla=None):
    """Lista de (tipo de malla, datos (n, 20) f4): 16 de matriz en columnas + color RGBA."""
    x0, x1, z0, z1 = nivel.limites
    nx, nz = int(math.ceil((x1 - x0) / RES)), int(math.ceil((z1 - z0) / RES))
    ter = nivel.terreno
    tope = np.full((nz, nx), -1e9, dtype="f4")
    idx = np.full((nz, nx), -1, dtype=np.int32)
    cajas = [c for c in nivel.cajas]
    if cajas:
        C = np.array([c.c for c in cajas], dtype="f8")
        Tm = np.array([c.t for c in cajas], dtype="f8")
        yaw = np.array([c.yaw for c in cajas], dtype="f8")
        abajo, arriba = C[:, 1] - Tm[:, 1] / 2, C[:, 1] + Tm[:, 1] / 2
        g = _suelo(ter, C[:, 0], C[:, 2])
        # lo que flota (copas, letreros, cables, techos de lamina sobre postes) no tapa el suelo
        apoya = (abajo - g) < 0.8
        ca, sa = np.abs(np.cos(yaw)), np.abs(np.sin(yaw))
        hx = ca * Tm[:, 0] / 2 + sa * Tm[:, 2] / 2
        hz = sa * Tm[:, 0] / 2 + ca * Tm[:, 2] / 2
        i0 = np.clip(((C[:, 0] - hx - x0) / RES).astype(int), 0, nx)
        i1 = np.clip(np.ceil((C[:, 0] + hx - x0) / RES).astype(int), 0, nx)
        j0 = np.clip(((C[:, 2] - hz - z0) / RES).astype(int), 0, nz)
        j1 = np.clip(np.ceil((C[:, 2] + hz - z0) / RES).astype(int), 0, nz)
        for k in np.argsort(arriba, kind="stable"):
            if apoya[k] and i1[k] > i0[k] and j1[k] > j0[k]:
                tope[j0[k]:j1[k], i0[k]:i1[k]] = arriba[k]
                idx[j0[k]:j1[k], i0[k]:i1[k]] = k
        col_caja = np.array([c.color for c in cajas], dtype="f4")
        area = Tm[:, 0] * Tm[:, 2]

    rng = np.random.default_rng(semilla if semilla is not None else hash(nivel.nombre) & 0xFFFFFFFF)
    dmax = max(d for d, _ in _CLASES.values())
    n = int((x1 - x0) * (z1 - z0) * dmax)
    x = rng.uniform(x0, x1, n)
    z = rng.uniform(z0, z1, n)
    i = np.clip(((x - x0) / RES).astype(int), 0, nx - 1)
    j = np.clip(((z - z0) / RES).astype(int), 0, nz - 1)
    g = _suelo(ter, x, z)
    t, k = tope[j, i], idx[j, i]
    sobre_caja = (k >= 0) & (t > g - 0.05)
    # una caja manda solo si es un plano a ras de suelo (pasto, tierra); si es mas alta, tapa
    tapado = sobre_caja & (t > g + 0.4)
    y = np.where(sobre_caja, t, g)
    col = np.zeros((n, 3), dtype="f4")
    grande = np.ones(n, dtype=bool)
    if cajas:
        kk = np.maximum(k, 0)
        col[sobre_caja] = col_caja[kk[sobre_caja]]
        grande[sobre_caja] = area[kk[sobre_caja]] >= 25.0
    libre = ~sobre_caja
    if ter is not None and nivel.color_terreno is not None and libre.any():
        e = 0.6
        hx_ = _suelo(ter, x[libre] + e, z[libre]) - _suelo(ter, x[libre] - e, z[libre])
        hz_ = _suelo(ter, x[libre], z[libre] + e) - _suelo(ter, x[libre], z[libre] - e)
        ny = 2 * e / np.sqrt(hx_ ** 2 + hz_ ** 2 + 4 * e * e)
        col[libre] = np.asarray(nivel.color_terreno(x[libre], z[libre], g[libre], ny), dtype="f4")
        plano = np.ones(n, dtype=bool)
        plano[libre] = ny > 0.82
        tapado |= ~plano
    elif libre.any():
        tapado |= libre                          # sin terreno ni caja debajo: no hay suelo
    clase = np.where(tapado, 0, _clase(col, grande))
    dens = np.array([0.0, _CLASES["verde"][0], _CLASES["seco"][0]])
    keep = rng.random(n) < dens[clase] / dmax
    x, y, z, col, clase = x[keep], y[keep], z[keep], col[keep], clase[keep]
    if len(x) > MAX_INSTANCIAS:
        sel = rng.choice(len(x), MAX_INSTANCIAS, replace=False)
        x, y, z, col, clase = x[sel], y[sel], z[sel], col[sel], clase[sel]

    grupos = {}
    u = rng.random(len(x))
    for ci, nombre_clase in ((1, "verde"), (2, "seco")):
        m = clase == ci
        if not m.any():
            continue
        _, mezcla = _CLASES[nombre_clase]
        pesos = np.cumsum([p for _, p, _ in mezcla])
        pesos /= pesos[-1]
        eleccion = np.searchsorted(pesos, u[m])
        xs, ys, zs, cs = x[m], y[m], z[m], col[m]
        for e_i, (malla, _, tinte) in enumerate(mezcla):
            s = eleccion == e_i
            if not s.any():
                continue
            if tinte is None:
                c = np.ones((s.sum(), 3), dtype="f4") * rng.uniform(0.85, 1.0, (s.sum(), 1))
            else:
                c = np.clip(cs[s] * np.array(tinte, dtype="f4") * rng.uniform(0.85, 1.12, (s.sum(), 1)), 0, 1)
            grupos.setdefault(malla, []).append((xs[s], ys[s], zs[s], c))
    out = []
    for malla, partes in grupos.items():
        xs = np.concatenate([p[0] for p in partes])
        ys = np.concatenate([p[1] for p in partes])
        zs = np.concatenate([p[2] for p in partes])
        cs = np.concatenate([p[3] for p in partes])
        esc = rng.uniform(0.7, 1.3, len(xs))
        alto = esc * rng.uniform(0.8, 1.3, len(xs))
        out.append((mallas_escenario.VEGETACION[malla],
                    datos_instancias(xs, ys - 0.02, zs, rng.uniform(0, 2 * np.pi, len(xs)), esc, alto, esc, cs)))
    return out


def datos_instancias(x, y, z, yaw, sx, sy, sz, col, alfa=0.0):
    """Arreglo (n, 20) de instancias T(x, y, z) @ Ry(yaw) @ S(sx, sy, sz) + color."""
    n = len(x)
    c, s = np.cos(yaw), np.sin(yaw)
    d = np.zeros((n, 20), dtype="f4")
    d[:, 0], d[:, 2] = c * sx, -s * sx            # columna 0
    d[:, 5] = sy                                  # columna 1
    d[:, 8], d[:, 10] = s * sz, c * sz            # columna 2
    d[:, 12], d[:, 13], d[:, 14], d[:, 15] = x, y, z, 1.0
    d[:, 16:19] = col
    d[:, 19] = alfa
    return d
