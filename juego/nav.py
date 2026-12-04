"""Rejilla de navegacion + A* para los bots."""
import heapq
import math

import numpy as np

VECINOS = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
           (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]


class Navegacion:
    def __init__(self, fis, limites, celda, radio=0.35):
        self.xmin, xmax, self.zmin, zmax = limites
        self.celda = celda
        self.nx = max(1, int((xmax - self.xmin) / celda))
        self.nz = max(1, int((zmax - self.zmin) / celda))
        bloq = np.zeros((self.nz, self.nx), dtype=bool)
        for k in np.nonzero(fis.solida)[0]:
            mn, mx = fis.mins[k], fis.maxs[k]
            g = fis.altura((mn[0] + mx[0]) / 2, (mn[2] + mx[2]) / 2)
            if mx[1] < g + 0.4 or mn[1] > g + 1.7:
                continue
            i0 = max(0, math.ceil((mn[0] - radio - self.xmin) / celda - 0.5))
            i1 = min(self.nx - 1, math.floor((mx[0] + radio - self.xmin) / celda - 0.5))
            j0 = max(0, math.ceil((mn[2] - radio - self.zmin) / celda - 0.5))
            j1 = min(self.nz - 1, math.floor((mx[2] + radio - self.zmin) / celda - 0.5))
            if i0 <= i1 and j0 <= j1:
                bloq[j0:j1 + 1, i0:i1 + 1] = True
        self.bloq = bloq
        self.libre = (~bloq).ravel().tolist()
        # rejilla con borde bloqueado para el A* (evita comprobar limites)
        self.W = self.nx + 2
        pad = np.zeros((self.nz + 2, self.W), dtype=bool)
        pad[1:-1, 1:-1] = ~bloq
        self.libre_pad = pad.ravel().tolist()
        self.N = len(self.libre_pad)
        W = self.W
        self.vec_pad = [(1, 1.0, 0), (-1, 1.0, 0), (W, 1.0, 0), (-W, 1.0, 0),
                        (W + 1, 1.4142, (1, W)), (W - 1, 1.4142, (-1, W)),
                        (-W + 1, 1.4142, (1, -W)), (-W - 1, 1.4142, (-1, -W))]

    def a_celda(self, x, z):
        i = int((x - self.xmin) / self.celda)
        j = int((z - self.zmin) / self.celda)
        return min(max(i, 0), self.nx - 1), min(max(j, 0), self.nz - 1)

    def centro(self, i, j):
        return self.xmin + (i + 0.5) * self.celda, self.zmin + (j + 0.5) * self.celda

    def es_libre(self, i, j):
        return 0 <= i < self.nx and 0 <= j < self.nz and self.libre[j * self.nx + i]

    def libre_cercana(self, i, j, rmax=8):
        if self.es_libre(i, j):
            return i, j
        for r in range(1, rmax + 1):
            for di in range(-r, r + 1):
                for dj in (-r, r):
                    if self.es_libre(i + di, j + dj):
                        return i + di, j + dj
            for dj in range(-r + 1, r):
                for di in (-r, r):
                    if self.es_libre(i + di, j + dj):
                        return i + di, j + dj
        return None

    def linea_libre(self, x0, z0, x1, z1):
        d = math.hypot(x1 - x0, z1 - z0)
        pasos = max(1, int(d / (self.celda * 0.4)))
        for k in range(pasos + 1):
            t = k / pasos
            i, j = self.a_celda(x0 + (x1 - x0) * t, z0 + (z1 - z0) * t)
            if not self.libre[j * self.nx + i]:
                return False
        return True

    def ruta(self, x0, z0, x1, z1, max_nodos=3500):
        """Lista de puntos (x, z) hasta el destino (o hasta lo mas cerca que llego), o None."""
        if self.linea_libre(x0, z0, x1, z1):
            return [(x1, z1)]
        ini = self.libre_cercana(*self.a_celda(x0, z0))
        fin = self.libre_cercana(*self.a_celda(x1, z1))
        if ini is None or fin is None:
            return None
        W = self.W
        libre = self.libre_pad
        inicio = (ini[1] + 1) * W + ini[0] + 1
        meta = (fin[1] + 1) * W + fin[0] + 1
        fi, fj = fin[0] + 1, fin[1] + 1
        g = {inicio: 0.0}
        padre = {inicio: -1}
        cerrados = set()
        abiertos = [(0.0, inicio)]
        mejor, mejor_h = inicio, 1e9
        pop, push = heapq.heappop, heapq.heappush
        while abiertos and len(cerrados) < max_nodos:
            _, actual = pop(abiertos)
            if actual == meta:
                mejor = meta
                break
            if actual in cerrados:
                continue
            cerrados.add(actual)
            ga = g[actual]
            for dk, coste, esquina in self.vec_pad:
                k = actual + dk
                if not libre[k] or k in cerrados:
                    continue
                if esquina and not (libre[actual + esquina[0]] and libre[actual + esquina[1]]):
                    continue
                ng = ga + coste
                if ng < g.get(k, 1e18):
                    g[k] = ng
                    padre[k] = actual
                    ddx, ddz = abs(k % W - fi), abs(k // W - fj)
                    h = (ddx + ddz - 0.5858 * min(ddx, ddz)) * 1.6
                    if h < mejor_h:
                        mejor, mejor_h = k, h
                    push(abiertos, (ng + h, k))
        celdas = []
        k = mejor
        while k != -1:
            celdas.append(self.centro(k % W - 1, k // W - 1))
            k = padre[k]
        celdas.reverse()
        if mejor == meta:
            celdas[-1] = (x1, z1)
        # suavizado: saltar puntos con linea libre
        puntos = []
        actual = (x0, z0)
        i = 0
        while i < len(celdas):
            j = min(len(celdas) - 1, i + 14)
            while j > i and not self.linea_libre(actual[0], actual[1], *celdas[j]):
                j -= 1
            actual = celdas[j]
            puntos.append(actual)
            i = j + 1
        return puntos
