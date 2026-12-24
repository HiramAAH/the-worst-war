"""Colisiones y rayos contra el escenario (cajas alineadas a ejes + terreno opcional)."""
import math

import numpy as np

TAM_CELDA = 12.0


class Terreno:
    """Campo de alturas. La interpolacion coincide con los triangulos de la malla."""

    def __init__(self, x0, z0, celda, alturas):
        self.x0, self.z0, self.celda = x0, z0, celda
        self.alturas = alturas.astype("f8")
        self.nz = alturas.shape[0] - 1
        self.nx = alturas.shape[1] - 1

    def altura(self, x, z):
        fx = (x - self.x0) / self.celda
        fz = (z - self.z0) / self.celda
        i = min(max(int(math.floor(fx)), 0), self.nx - 1)
        j = min(max(int(math.floor(fz)), 0), self.nz - 1)
        u = min(max(fx - i, 0.0), 1.0)
        v = min(max(fz - j, 0.0), 1.0)
        H = self.alturas
        h00, h10, h11, h01 = H[j, i], H[j, i + 1], H[j + 1, i + 1], H[j + 1, i]
        if u >= v:
            return h00 + u * (h10 - h00) + v * (h11 - h10)
        return h00 + v * (h01 - h00) + u * (h11 - h01)

    def altura_vec(self, xs, zs):
        fx = (xs - self.x0) / self.celda
        fz = (zs - self.z0) / self.celda
        i = np.clip(np.floor(fx).astype(int), 0, self.nx - 1)
        j = np.clip(np.floor(fz).astype(int), 0, self.nz - 1)
        u = np.clip(fx - i, 0, 1)
        v = np.clip(fz - j, 0, 1)
        H = self.alturas
        h00, h10, h11, h01 = H[j, i], H[j, i + 1], H[j + 1, i + 1], H[j + 1, i]
        a = h00 + u * (h10 - h00) + v * (h11 - h10)
        b = h00 + v * (h01 - h00) + u * (h11 - h01)
        return np.where(u >= v, a, b)

    def rayo(self, o, d, maxd, paso=0.6):
        if maxd <= paso:
            return None
        ts = np.arange(paso, maxd, paso)
        pts = o[None, :] + ts[:, None] * d[None, :]
        debajo = pts[:, 1] < self.altura_vec(pts[:, 0], pts[:, 2])
        if not debajo.any():
            return None
        k = int(np.argmax(debajo))
        a, b = (ts[k - 1] if k > 0 else 0.0), ts[k]
        for _ in range(6):
            m = (a + b) / 2
            p = o + d * m
            if p[1] < self.altura(p[0], p[2]):
                b = m
            else:
                a = m
        return b


def _slab(o, inv, mins, maxs):
    t1 = (mins - o) * inv
    t2 = (maxs - o) * inv
    tn = np.minimum(t1, t2)
    tf = np.maximum(t1, t2)
    return tn, tn.max(axis=1), tf.min(axis=1)


class Fisica:
    def __init__(self, cajas, terreno, limites, suelo_color):
        fis = [c for c in cajas if c.solida or c.bala or c.vista]
        self.terreno = terreno
        self.limites = limites
        self.suelo_color = np.array(suelo_color, dtype="f4")
        n = len(fis)
        mins = np.zeros((n, 3))
        maxs = np.zeros((n, 3))
        for k, c in enumerate(fis):
            hx, hy, hz = c.t[0] / 2, c.t[1] / 2, c.t[2] / 2
            if c.yaw:
                ca, sa = abs(math.cos(c.yaw)), abs(math.sin(c.yaw))
                hx, hz = ca * hx + sa * hz, sa * hx + ca * hz
            mins[k] = (c.c[0] - hx, c.c[1] - hy, c.c[2] - hz)
            maxs[k] = (c.c[0] + hx, c.c[1] + hy, c.c[2] + hz)
        self.mins, self.maxs = mins, maxs
        self.ultimo = -1
        for k, c in enumerate(fis):
            if getattr(c, "dinamica", False) or getattr(c, "grupo", None) is not None:
                c.idx_fis = k
        self.solida = np.array([c.solida for c in fis], dtype=bool)
        self.bala = np.array([c.bala for c in fis], dtype=bool)
        self.vista = np.array([c.vista for c in fis], dtype=bool)
        self.color = np.array([c.color for c in fis], dtype="f4").reshape(n, 3)
        s = np.nonzero(self.solida)[0]
        self.s_min, self.s_max = mins[s], maxs[s]
        self._rejilla_solidos()

        # agrupacion por celdas para acelerar los rayos
        grandes, celdas = [], {}
        for k in range(n):
            if maxs[k, 0] - mins[k, 0] > TAM_CELDA or maxs[k, 2] - mins[k, 2] > TAM_CELDA:
                grandes.append(k)
            else:
                cx = (mins[k, 0] + maxs[k, 0]) / 2
                cz = (mins[k, 2] + maxs[k, 2]) / 2
                celdas.setdefault((int(cx // TAM_CELDA), int(cz // TAM_CELDA)), []).append(k)
        self.grandes = np.array(grandes, dtype=int)
        self.c_idx = [np.array(v, dtype=int) for v in celdas.values()]
        self.c_min = np.array([mins[v].min(axis=0) for v in self.c_idx]).reshape(-1, 3)
        self.c_max = np.array([maxs[v].max(axis=0) for v in self.c_idx]).reshape(-1, 3)

    def altura(self, x, z):
        return self.terreno.altura(x, z) if self.terreno is not None else 0.0

    def rayo(self, o, d, maxd, modo="bala"):
        """Devuelve (distancia, normal o None, color o None)."""
        o = np.asarray(o, dtype="f8")
        d = np.asarray(d, dtype="f8")
        inv = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d)
        mejor, normal, color = maxd, None, None
        self.ultimo = -1
        partes = [self.grandes]
        if len(self.c_min):
            _, tmin, tmax = _slab(o, inv, self.c_min, self.c_max)
            ok = (tmax >= np.maximum(tmin, 0.0)) & (tmin < maxd)
            partes.extend(self.c_idx[k] for k in np.nonzero(ok)[0])
        idx = np.concatenate(partes) if len(partes) > 1 else self.grandes
        if len(idx):
            idx = idx[(self.bala if modo == "bala" else self.vista)[idx]]
        if len(idx):
            tn, tmin, tmax = _slab(o, inv, self.mins[idx], self.maxs[idx])
            golpe = (tmax >= tmin) & (tmin > 1e-4) & (tmin < mejor)
            if golpe.any():
                cand = np.where(golpe, tmin, np.inf)
                k = int(np.argmin(cand))
                mejor = float(cand[k])
                eje = int(np.argmax(tn[k]))
                normal = np.zeros(3)
                normal[eje] = -1.0 if d[eje] > 0 else 1.0
                color = self.color[idx[k]]
                self.ultimo = int(idx[k])
        if self.terreno is not None:
            tt = self.terreno.rayo(o, d, mejor)
            if tt is not None and tt < mejor:
                mejor, normal, color = tt, np.array((0.0, 1.0, 0.0)), self.suelo_color
                self.ultimo = -1
        elif d[1] < -1e-6:
            tg = -o[1] / d[1]
            if 0 < tg < mejor:
                mejor, normal, color = tg, np.array((0.0, 1.0, 0.0)), self.suelo_color
                self.ultimo = -1
        return mejor, normal, color

    def desactivar(self, k):
        """Quita una caja (barril destruido) de colisiones y rayos."""
        self.solida[k] = self.bala[k] = self.vista[k] = False
        s = np.nonzero(self.solida)[0]
        self.s_min, self.s_max = self.mins[s], self.maxs[s]
        self._rejilla_solidos()

    def _rejilla_solidos(self, tam=4.0):
        """Indice espacial de cajas solidas para el movimiento (celdas de 4 m)."""
        self.r_tam = tam
        rej = {}
        for mn, mx in zip(self.s_min.tolist(), self.s_max.tolist()):
            caja = (mn[0], mn[1], mn[2], mx[0], mx[1], mx[2])
            for i in range(int(mn[0] // tam), int(mx[0] // tam) + 1):
                for j in range(int(mn[2] // tam), int(mx[2] // tam) + 1):
                    rej.setdefault((i, j), []).append(caja)
        self.rejilla = rej

    def visible(self, a, b):
        a = np.asarray(a, dtype="f8")
        v = np.asarray(b, dtype="f8") - a
        largo = float(np.linalg.norm(v))
        if largo < 1e-6:
            return True
        t, _, _ = self.rayo(a, v / largo, largo, "vista")
        return t >= largo - 0.05

    def mover(self, x, z, y_pies, radio, dx, dz):
        x += dx
        z += dz
        lo, hi = y_pies + 0.4, y_pies + 1.7
        tam = self.r_tam
        rej = self.rejilla
        i0, i1 = int((x - radio) // tam), int((x + radio) // tam)
        j0, j1 = int((z - radio) // tam), int((z + radio) // tam)
        if i0 == i1 and j0 == j1:
            cand = rej.get((i0, j0), ())
        else:
            vistos = {}
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    for c in rej.get((i, j), ()):
                        vistos[id(c)] = c
            cand = vistos.values()
        r2 = radio * radio
        for x0, y0, z0, x1, y1, z1 in cand:
            if y0 >= hi or y1 <= lo or x0 >= x + radio or x1 <= x - radio or z0 >= z + radio or z1 <= z - radio:
                continue
            cx = x0 if x < x0 else (x1 if x > x1 else x)
            cz = z0 if z < z0 else (z1 if z > z1 else z)
            ddx, ddz = x - cx, z - cz
            d2 = ddx * ddx + ddz * ddz
            if d2 > 1e-10:
                if d2 < r2:
                    d = math.sqrt(d2)
                    x += ddx / d * (radio - d)
                    z += ddz / d * (radio - d)
            else:
                pen = ((x - x0 + radio, -1, 0), (x1 - x + radio, 1, 0),
                       (z - z0 + radio, 0, -1), (z1 - z + radio, 0, 1))
                p, sx, sz = min(pen)
                x += sx * p
                z += sz * p
        xmin, xmax, zmin, zmax = self.limites
        return min(max(x, xmin + radio), xmax - radio), min(max(z, zmin + radio), zmax - radio)

    def punto_en_caja(self, p):
        m = self.bala & (self.mins <= p).all(axis=1) & (self.maxs >= p).all(axis=1)
        idx = np.nonzero(m)[0]
        return int(idx[0]) if len(idx) else -1
