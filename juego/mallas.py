"""Mallas detalladas hechas por codigo (sin Blender) y su registro.

Cada malla se identifica con un numero de tipo (1, 2, ...; el 0 es el cubo unitario de siempre). El tipo
viaja en el canal alfa del color de cada instancia: alfa = emisivo + BASE * tipo (el emisivo siempre es
< BASE). Las matrices no se tocan, asi que todo el codigo que arma personajes, trozos de gore o vehiculos
sigue igual. El renderizador separa las instancias por tipo, deja solo el emisivo y dibuja cada grupo con
su propia malla.

Hay dos clases de mallas:
  - "unitarias": viven en la caja [-0.5, 0.5]^3 y sustituyen 1:1 a una pieza de caja (misma matriz).
  - "locales": estan en metros en el marco del objeto (p. ej. un arma completa) y se usan con la
    matriz del objeto y color blanco (los colores van en los vertices).
El color de la instancia multiplica el color de los vertices.
"""
import math
from contextlib import contextmanager

import numpy as np

ACTIVO = True          # Graficos: Detallado (True) / Clasico (False)

_FABRICAS = []         # tipo-1 -> funcion que construye la malla
_DATOS = {}            # tipo -> arreglo (n, 10) f4: pos, normal, color, material (ver mat)
_NOMBRES = {}          # nombre -> tipo
LOD = {}               # tipo -> tipo simplificado para lejos (0 = cubo unitario)
LOD_DIST = 32.0        # metros


def definir(nombre, fabrica, lod=None):
    """Registra una malla (se construye la primera vez que se pide). Devuelve su tipo.

    lod: tipo que se usa a mas de LOD_DIST metros (0 = cubo, solo para mallas unitarias)."""
    if nombre in _NOMBRES:
        return _NOMBRES[nombre]
    _FABRICAS.append(fabrica)
    t = len(_FABRICAS)
    _NOMBRES[nombre] = t
    if lod is not None:
        LOD[t] = lod
    return t


def tabla_lod():
    """Arreglo tipo -> tipo lejano (identidad si no tiene)."""
    n = len(_FABRICAS) + 1
    tab = np.arange(n, dtype=np.int32)
    for t, l in LOD.items():
        tab[t] = l
    return tab


def tipo(nombre):
    return _NOMBRES[nombre]


def datos(t):
    if t not in _DATOS:
        v = _FABRICAS[t - 1]()
        if isinstance(v, Malla):
            v = v.resultado()
        v = np.asarray(v, dtype="f4")
        if v.ndim == 2 and v.shape[1] == 9:
            v = np.concatenate([v, np.zeros((len(v), 1), "f4")], axis=1)
        v = np.ascontiguousarray(v, dtype="f4").reshape(-1, 10)
        if len(v) == 0:
            v = np.zeros((3, 10), dtype="f4")    # malla vacia: un triangulo degenerado (no se ve)
        _DATOS[t] = v
    return _DATOS[t]


BASE = 100.0
BASE_MAT = 10.0

# --- materiales PBR ---------------------------------------------------------------------------------
# Por instancia: un preset (0-9) en el alfa: alfa = emisivo + BASE_MAT * preset + BASE * tipo.
# Por vertice: un flotante mat(rugosidad, metal, relieve) = 1 + rug*100 + 1000 * metal*100 + 200000 * relieve
# (0 = sin especificar). El relieve es la capa del normal map (ver RELIEVES y render.texturas_relieve).
# Prioridad en el shader: preset de instancia != 0 > material del vertice > valor por defecto.
PRESETS = {"normal": 0, "metal": 1, "metal_rugoso": 2, "pintura": 3, "plastico": 4, "tela": 5,
           "vidrio": 6, "quemado": 7, "piel": 8, "oro": 9}
# (rugosidad, metal) de cada preset (el shader lleva la misma tabla)
PRESET_RM = [(0.75, 0.0), (0.25, 1.0), (0.55, 1.0), (0.35, 0.0), (0.5, 0.0), (0.92, 0.0),
             (0.06, 0.0), (0.97, 0.0), (0.5, 0.0), (0.3, 1.0)]


# capas del normal map (0 = superficie lisa, sin relieve)
RELIEVES = {"liso": 0, "yeso": 1, "tierra": 2, "madera": 3, "tela": 4, "metal": 5, "asfalto": 6, "roca": 7,
            "piel": 8, "corteza": 9, "hojas": 10, "lamina": 11, "plastico": 12, "goma": 13, "generico": 14}
N_RELIEVES = 15
# relieve de cada preset de instancia (el shader lleva la misma tabla)
PRESET_RELIEVE = [14, 5, 5, 0, 12, 4, 0, 7, 8, 5]


def relieve(k):
    return RELIEVES[k] if isinstance(k, str) else int(k)


def mat(rug, metal=0.0, rel=0):
    """Codigo de material por vertice."""
    return (1.0 + round(max(0.0, min(1.0, rug)) * 100) + 1000.0 * round(max(0.0, min(1.0, metal)) * 100)
            + 200000.0 * relieve(rel))


def mat_preset(nombre):
    i = PRESETS[nombre]
    return mat(*PRESET_RM[i], PRESET_RELIEVE[i])


_MAT_COLOR = {}        # color (redondeado) -> codigo de material: los colores con nombre llevan su material


def _clave(col):
    return tuple(round(float(x), 3) for x in col[:3])


def material_color(col, rug, metal=0.0, rel=0):
    """Asocia un material a un color de paleta (se aplica al agregar con ese color). Devuelve col."""
    _MAT_COLOR[_clave(col)] = mat(rug, metal, rel)
    return col


def mat_de_color(col, defecto=0.0):
    return _MAT_COLOR.get(_clave(col), defecto)


def color(col, emis, t, preset=0):
    """Color de instancia (r, g, b, alfa) que lleva el tipo de malla t (y un preset de material)."""
    if isinstance(preset, str):
        preset = PRESETS[preset]
    return (*col[:3], float(emis) + BASE_MAT * preset + BASE * t)


def separar(alfa):
    """alfa codificado -> (tipo entero, resto = emisivo + BASE_MAT * preset)."""
    t = np.floor((np.asarray(alfa, dtype="f8") + 1e-3) / BASE)
    return t.astype(np.int32), (alfa - t * BASE).astype("f4")


def emis_de(alfa):
    """Solo el emisivo de un alfa codificado."""
    a = np.asarray(alfa, dtype="f8")
    return a - BASE_MAT * np.floor((a + 1e-3) / BASE_MAT)


def emis_minimo(C, v):
    """Sube el emisivo de cada instancia a por lo menos v sin perder el tipo de malla ni el material."""
    a = C[:, 3].astype("f8")
    k = np.floor((a + 1e-3) / BASE_MAT) * BASE_MAT
    C[:, 3] = k + np.maximum(a - k, v)
    return C


def con_preset(C, preset):
    """Pone el preset de material a todas las instancias (arreglo (n, 4) o (n, 20) de colores)."""
    if isinstance(preset, str):
        preset = PRESETS[preset]
    a = C[:, -1].astype("f8")
    t = np.floor((a + 1e-3) / BASE)
    C[:, -1] = t * BASE + BASE_MAT * preset + emis_de(a - t * BASE)
    return C


def con_material(fabrica, rug, metal=0.0, rel=0):
    """Envuelve una fabrica de malla: los vertices sin material propio toman (rug, metal, relieve)."""
    def f():
        v = fabrica()
        v = v.resultado() if isinstance(v, Malla) else np.asarray(v, dtype="f4")
        v = np.array(v, dtype="f4").reshape(len(v), -1)
        if v.shape[1] == 9:
            v = np.concatenate([v, np.zeros((len(v), 1), "f4")], axis=1)
        v[v[:, 9] < 0.5, 9] = mat(rug, metal, rel)
        return v
    return f


def triangulos():
    """Total de triangulos de las mallas ya construidas (diagnostico)."""
    return {n: len(datos(t)) // 3 for n, t in _NOMBRES.items()}


# ------------------------------------------------------------------ utilidades
def _ear_clip(pts):
    """Triangula un poligono simple (lista de (x, y)). Devuelve indices."""
    n = len(pts)
    if n < 3:
        return []
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    idx = list(range(n)) if area > 0 else list(range(n))[::-1]
    tris = []

    def dentro(p, a, b, c):
        def s(p1, p2, p3):
            return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
        d1, d2, d3 = s(p, a, b), s(p, b, c), s(p, c, a)
        return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))

    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        m = len(idx)
        hecho = False
        for i in range(m):
            ia, ib, ic = idx[(i - 1) % m], idx[i], idx[(i + 1) % m]
            a, b, c = pts[ia], pts[ib], pts[ic]
            cruz = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if cruz <= 1e-12:
                continue
            if any(dentro(pts[j], a, b, c) for j in idx if j not in (ia, ib, ic)):
                continue
            tris.append((ia, ib, ic))
            idx.pop(i)
            hecho = True
            break
        if not hecho:
            break
    if len(idx) == 3:
        tris.append(tuple(idx))
    elif len(idx) > 3:          # poligono raro: abanico de respaldo
        for i in range(1, len(idx) - 1):
            tris.append((idx[0], idx[i], idx[i + 1]))
    return tris


def _rot_normal(M):
    A = np.asarray(M, dtype="f8")[:3, :3]
    try:
        return np.linalg.inv(A).T
    except np.linalg.LinAlgError:
        return A


class Malla:
    """Constructor de mallas: acumula triangulos (pos, normal, color) con una pila de transformaciones."""

    def __init__(self):
        self.partes = []
        self.M = np.eye(4)
        self.mat = None          # material fijo (codigo de mat()) mientras dure `material`

    @contextmanager
    def material(self, rug, metal=0.0, rel=0):
        prev = self.mat
        self.mat = mat(rug, metal, rel)
        try:
            yield self
        finally:
            self.mat = prev

    @contextmanager
    def local(self, m):
        prev = self.M
        self.M = prev @ np.asarray(m, dtype="f8")
        try:
            yield self
        finally:
            self.M = prev

    def agregar(self, pos, nor, col, m=None):
        """pos/nor (n,3) en orden de triangulos; col (3,) o (n,3); m = codigo de material (o por color)."""
        pos = np.asarray(pos, dtype="f8").reshape(-1, 3)
        nor = np.asarray(nor, dtype="f8").reshape(-1, 3)
        P = pos @ self.M[:3, :3].T + self.M[:3, 3]
        Nn = nor @ _rot_normal(self.M).T
        Nn /= np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-9)
        col = np.asarray(col, dtype="f8")
        if m is None:
            m = self.mat
        if m is None:
            m = mat_de_color(col) if col.ndim == 1 else 0.0
        if col.ndim == 1:
            col = np.broadcast_to(col, (len(P), 3))
        mm = np.full((len(P), 1), float(m))
        self.partes.append(np.concatenate([P, Nn, col, mm], axis=1))
        return self

    def resultado(self):
        if not self.partes:
            return np.zeros((0, 10), dtype="f4")
        return np.concatenate(self.partes).astype("f4")

    # -------------------------------------------------------------- primitivas
    def caja(self, centro, tam, col, r=0.0, k=2):
        """Caja de tamano completo `tam`; con r > 0 las aristas quedan redondeadas (radio r)."""
        h = np.asarray(tam, dtype="f8") * 0.5
        c0 = np.asarray(centro, dtype="f8")
        r = float(min(r, h.min()))
        if r <= 1e-6:
            pos, nor = [], []
            for eje in range(3):
                u, v = (eje + 1) % 3, (eje + 2) % 3
                for s in (-1, 1):
                    q = []
                    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1)):
                        p = np.zeros(3)
                        p[eje] = s * h[eje]
                        p[u] = a * h[u]
                        p[v] = b * h[v]
                        q.append(p)
                    n = np.zeros(3)
                    n[eje] = s
                    pos += q
                    nor += [n] * 6
            return self.agregar(np.array(pos) + c0, nor, col)
        inner = h - r
        t = np.tan(np.linspace(0, math.pi / 4, k + 1)) * r
        pos, nor = [], []
        for eje in range(3):
            u, v = (eje + 1) % 3, (eje + 2) % 3
            cu = np.concatenate([-(inner[u] + t[::-1]), inner[u] + t])
            cv = np.concatenate([-(inner[v] + t[::-1]), inner[v] + t])
            for s in (-1, 1):
                U, V = np.meshgrid(cu, cv, indexing="ij")
                Q = np.zeros(U.shape + (3,))
                Q[..., eje] = s * h[eje]
                Q[..., u] = U
                Q[..., v] = V
                C = np.clip(Q, -inner, inner)
                D = Q - C
                L = np.maximum(np.linalg.norm(D, axis=-1, keepdims=True), 1e-12)
                N = D / L
                P = C + N * r
                a, b = P[:-1, :-1], P[1:, :-1]
                cc, d = P[1:, 1:], P[:-1, 1:]
                na, nb, nc, nd = N[:-1, :-1], N[1:, :-1], N[1:, 1:], N[:-1, 1:]
                pos.append(np.stack([a, b, cc, a, cc, d], axis=2).reshape(-1, 3))
                nor.append(np.stack([na, nb, nc, na, nc, nd], axis=2).reshape(-1, 3))
        return self.agregar(np.concatenate(pos) + c0, np.concatenate(nor), col)

    def cilindro(self, a, b, r1, col, r2=None, lados=12, tapas=True, col_tapa=None, fase=0.0):
        """Tronco de cono de a a b (radios r1 -> r2) con normales suaves en el costado."""
        r2 = r1 if r2 is None else r2
        a = np.asarray(a, dtype="f8")
        b = np.asarray(b, dtype="f8")
        d = b - a
        largo = float(np.linalg.norm(d))
        if largo < 1e-9:
            return self
        w = d / largo
        ref = np.array((0.0, 1.0, 0.0)) if abs(w[1]) < 0.9 else np.array((1.0, 0.0, 0.0))
        u = np.cross(w, ref)
        u /= np.linalg.norm(u)
        v = np.cross(w, u)
        ang = np.linspace(0, 2 * math.pi, lados + 1) + fase
        cs, sn = np.cos(ang), np.sin(ang)
        rad = np.outer(cs, u) + np.outer(sn, v)          # (lados+1, 3)
        pend = (r1 - r2) / largo
        nl = rad + w * pend
        nl /= np.linalg.norm(nl, axis=1, keepdims=True)
        A = a + rad * r1
        B = b + rad * r2
        pos = np.stack([A[:-1], A[1:], B[1:], A[:-1], B[1:], B[:-1]], axis=1).reshape(-1, 3)
        nor = np.stack([nl[:-1], nl[1:], nl[1:], nl[:-1], nl[1:], nl[:-1]], axis=1).reshape(-1, 3)
        self.agregar(pos, nor, col)
        if tapas:
            ct = col if col_tapa is None else col_tapa
            for centro, R, s in ((a, A, -1.0), (b, B, 1.0)):
                if (r1 if s < 0 else r2) <= 1e-6:
                    continue
                p = np.stack([np.broadcast_to(centro, (lados, 3)), R[:-1], R[1:]], axis=1).reshape(-1, 3)
                self.agregar(p, np.broadcast_to(w * s, (len(p), 3)), ct)
        return self

    def elipsoide(self, centro, radios, col, seg=12, anillos=None, y0=-1.0, y1=1.0):
        """Elipsoide (o una franja: y0..y1 en [-1, 1] recorta polos) con normales suaves."""
        anillos = anillos or max(4, seg // 2)
        c0 = np.asarray(centro, dtype="f8")
        R = np.asarray(radios, dtype="f8")
        ph = np.linspace(math.asin(max(-1, y0)), math.asin(min(1, y1)), anillos + 1)
        th = np.linspace(0, 2 * math.pi, seg + 1)
        PH, TH = np.meshgrid(ph, th, indexing="ij")
        D = np.stack([np.cos(PH) * np.sin(TH), np.sin(PH), np.cos(PH) * np.cos(TH)], axis=-1)
        P = D * R + c0
        N = D / R
        N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-12)
        a, b, cc, d = P[:-1, :-1], P[1:, :-1], P[1:, 1:], P[:-1, 1:]
        na, nb, nc, nd = N[:-1, :-1], N[1:, :-1], N[1:, 1:], N[:-1, 1:]
        pos = np.stack([a, b, cc, a, cc, d], axis=2).reshape(-1, 3)
        nor = np.stack([na, nb, nc, na, nc, nd], axis=2).reshape(-1, 3)
        return self.agregar(pos, nor, col)

    def extruir(self, perfil, x0, x1, col, col_lado=None, eje="x", bisel=0.0):
        """Extruye un poligono 2D (lista de (z, y)) entre x0 y x1.

        Con eje="y" el perfil es (x, z) y se extruye en Y; con eje="z" el perfil es (x, y)."""
        pts = [tuple(map(float, p)) for p in perfil]
        n = len(pts)
        tris = _ear_clip(pts)

        def P3(p, x):
            if eje == "x":
                return (x, p[1], p[0])
            if eje == "y":
                return (p[0], x, p[1])
            return (p[0], p[1], x)

        def N3(nx, ny, nw):     # (normal en el plano del perfil (nx, ny), normal en el eje de extrusion)
            if eje == "x":
                return (nw, ny, nx)
            if eje == "y":
                return (nx, nw, ny)
            return (nx, ny, nw)
        pos, nor = [], []
        cl = col if col_lado is None else col_lado
        area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
        orient = 1.0 if area > 0 else -1.0
        for i in range(n):
            p, q = pts[i], pts[(i + 1) % n]
            ex, ey = q[0] - p[0], q[1] - p[1]
            L = math.hypot(ex, ey)
            if L < 1e-9:
                continue
            nx, ny = ey / L * orient, -ex / L * orient
            a0, a1, b0, b1 = P3(p, x0), P3(p, x1), P3(q, x0), P3(q, x1)
            pos += [a0, b0, b1, a0, b1, a1]
            nor += [N3(nx, ny, 0.0)] * 6
        self.agregar(pos, nor, cl)
        pos, nor = [], []
        for x, s in ((x0, -1.0), (x1, 1.0)):
            for t in tris:
                pos += [P3(pts[j], x) for j in t]
                nor += [N3(0.0, 0.0, s)] * 3
        if pos:
            self.agregar(pos, nor, col)
        return self

    def superficie(self, fn, nu, nv, col, cerrada_u=True, colfn=None):
        """Superficie parametrica P = fn(u, v) con u, v en [0, 1] (arreglos), normales suaves.

        cerrada_u: u da la vuelta (u=0 y u=1 coinciden). colfn(u, v) -> multiplicador de color."""
        u = np.linspace(0.0, 1.0, nu + 1)
        v = np.linspace(0.0, 1.0, nv + 1)
        U, V = np.meshgrid(u, v, indexing="ij")
        P = np.asarray(fn(U, V), dtype="f8")                   # (nu+1, nv+1, 3)
        eps = 1e-4
        du = np.asarray(fn(np.clip(U + eps, 0, 1), V), dtype="f8") - np.asarray(fn(np.clip(U - eps, 0, 1), V), dtype="f8")
        dv = np.asarray(fn(U, np.clip(V + eps, 0, 1)), dtype="f8") - np.asarray(fn(U, np.clip(V - eps, 0, 1)), dtype="f8")
        N = np.cross(du, dv)
        L = np.linalg.norm(N, axis=-1, keepdims=True)
        # en polos (derivada nula) se usa la direccion desde el centro
        centro = P.reshape(-1, 3).mean(axis=0)
        radial = P - centro
        radial /= np.maximum(np.linalg.norm(radial, axis=-1, keepdims=True), 1e-9)
        N = np.where(L > 1e-12, N / np.maximum(L, 1e-12), radial)
        if (np.sum(N * radial, axis=-1) < 0).mean() > 0.5:
            N = -N
        if cerrada_u:
            N[-1] = N[0] = (N[0] + N[-1]) / np.maximum(np.linalg.norm(N[0] + N[-1], axis=-1, keepdims=True), 1e-9)
        C = np.broadcast_to(np.asarray(col, dtype="f8"), P.shape).copy()
        if colfn is not None:
            C *= np.asarray(colfn(U, V), dtype="f8")[..., None]
        a, b, cc, d = (slice(None, -1), slice(None, -1)), (slice(1, None), slice(None, -1)), \
            (slice(1, None), slice(1, None)), (slice(None, -1), slice(1, None))
        pos = np.stack([P[a], P[b], P[cc], P[a], P[cc], P[d]], axis=2).reshape(-1, 3)
        nor = np.stack([N[a], N[b], N[cc], N[a], N[cc], N[d]], axis=2).reshape(-1, 3)
        cols = np.stack([C[a], C[b], C[cc], C[a], C[cc], C[d]], axis=2).reshape(-1, 3)
        m = self.mat if self.mat is not None else mat_de_color(np.asarray(col, dtype="f8").reshape(-1)[:3])
        return self.agregar(pos, nor, cols, m)

    def loft(self, secciones, col, seg=16, p=2.0, colfn=None, tapa_abajo=True, tapa_arriba=True):
        """Solido de secciones horizontales (superelipses).

        secciones: lista de (y, rx, rz) o (y, rx, rz, dz) de abajo hacia arriba; p = exponente (2 elipse,
        mayor = mas cuadrado). u = angulo (0 = frente +Z), v = seccion. Con tapas cierra en un punto."""
        S = [tuple(s) + (0.0,) * (4 - len(s)) for s in secciones]
        if tapa_abajo:
            y, rx, rz, dz = S[0]
            S.insert(0, (y - 1e-4, 0.0, 0.0, dz))
        if tapa_arriba:
            y, rx, rz, dz = S[-1]
            S.append((y + 1e-4, 0.0, 0.0, dz))
        Sa = np.array(S, dtype="f8")
        k = len(S) - 1
        e = 2.0 / p

        def f(U, V):
            idx = V * k
            i0 = np.clip(np.floor(idx).astype(int), 0, k - 1)
            t = idx - i0
            # interpolacion suave (Catmull-Rom sencillo con extremos repetidos)
            def g(j):
                return Sa[np.clip(j, 0, k)]
            p0, p1, p2, p3 = g(i0 - 1), g(i0), g(i0 + 1), g(i0 + 2)
            tt = t[..., None]
            q = 0.5 * ((2 * p1) + (-p0 + p2) * tt + (2 * p0 - 5 * p1 + 4 * p2 - p3) * tt ** 2
                       + (-p0 + 3 * p1 - 3 * p2 + p3) * tt ** 3)
            q[..., 1:3] = np.maximum(q[..., 1:3], 0.0)
            th = U * 2 * math.pi
            sn, cs = np.sin(th), np.cos(th)
            x = q[..., 1] * np.sign(sn) * np.abs(sn) ** e
            z = q[..., 2] * np.sign(cs) * np.abs(cs) ** e + q[..., 3]
            return np.stack([x, q[..., 0], z], axis=-1)
        nv = max(k * 3, 6)
        return self.superficie(f, seg, nv, col, colfn=colfn)

    def facetar(self, desde=0):
        """Normales planas (una por triangulo) para las partes agregadas desde el indice `desde`."""
        for i in range(desde, len(self.partes)):
            v = self.partes[i]
            P = v[:, :3].reshape(-1, 3, 3)
            n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
            L = np.linalg.norm(n, axis=1, keepdims=True)
            vieja = v[:, 3:6].reshape(-1, 3, 3).mean(axis=1)
            n = np.where(L > 1e-12, n / np.maximum(L, 1e-12), vieja)
            n *= np.where(np.sum(n * vieja, axis=1, keepdims=True) < 0, -1.0, 1.0)
            v[:, 3:6] = np.repeat(n, 3, axis=0)
        return self

    def fila(self, n, paso, fn):
        """Repite fn(i, desplazamiento) n veces (rieles, ranuras, remaches)."""
        for i in range(n):
            fn(i, np.asarray(paso, dtype="f8") * i)
        return self


def desde_piezas(piezas):
    """Hornea piezas de caja (matriz, color) en una malla local (para niveles de detalle lejanos)."""
    m = Malla()
    for M, col in piezas:
        with m.local(M):
            m.caja((0, 0, 0), (1, 1, 1), col[:3])
    return m


def oscuro(col, k):
    return tuple(max(0.0, min(1.0, v * k)) for v in col)
