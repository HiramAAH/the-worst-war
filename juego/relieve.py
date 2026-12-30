"""Normal maps hechos por codigo (sin imagenes): un mapa de alturas repetible por material -> normales.

Cada capa es RGBA8 de RES x RES: rgb = normal en espacio tangente (0.5 + 0.5 n), a = altura (0..1, cavidades
oscuras). Todas se repiten sin costuras (ruido filtrado con FFT y patrones periodicos), asi que el shader
las aplica con proyeccion triplanar sin UVs. El orden sigue mallas.RELIEVES.
"""
import numpy as np

from . import mallas

RES = 256


def _ruido(rng, beta, ax=1.0, ay=1.0, res=RES):
    """Ruido fractal periodico (espectro 1/f^beta); ax/ay estiran las frecuencias (anisotropia)."""
    fx, fy = np.meshgrid(np.fft.rfftfreq(res) * res * ax, np.fft.fftfreq(res) * res * ay)
    k = np.sqrt(fx * fx + fy * fy)
    k[0, 0] = 1.0
    forma = k.shape
    espectro = (rng.standard_normal(forma, dtype=np.float32)
                + 1j * rng.standard_normal(forma, dtype=np.float32)) * k.astype(np.float32) ** -beta
    espectro[0, 0] = 0.0
    return _norm(np.fft.irfft2(espectro, s=(res, res)))


def _norm(h):
    h = h - h.min()
    return h / max(h.max(), 1e-9)


def _malla(res=RES):
    u = np.arange(res) / res
    return np.meshgrid(u, u)          # U (columnas), V (filas) en [0, 1)


def _celdas(rng, n, res=RES):
    """Distancia al punto mas cercano (Worley periodico) con n puntos: piedritas, hojas, poros."""
    g = max(2, int(round(np.sqrt(n))))           # rejilla g x g con un punto al azar por celda
    off = rng.random((g, g, 2))
    U, V = _malla(res)
    cu, cv = np.floor(U * g).astype(int), np.floor(V * g).astype(int)
    d = np.full((res, res), 9.0)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            ku, kv = cu + i, cv + j
            o = off[kv % g, ku % g]
            dx = (ku + o[..., 0]) / g - U
            dy = (kv + o[..., 1]) / g - V
            d = np.minimum(d, dx * dx + dy * dy)
    return _norm(np.sqrt(d))


def _alturas(rng):
    U, V = _malla()
    pi2 = 2 * np.pi
    capas = {}
    capas["liso"] = np.full((RES, RES), 0.5)
    # yeso / concreto: grumos suaves + poros finos
    capas["yeso"] = 0.7 * _ruido(rng, 1.7) + 0.3 * _ruido(rng, 0.9)
    # tierra: ondulaciones + piedritas
    capas["tierra"] = 0.55 * _ruido(rng, 1.5) + 0.45 * (1 - _celdas(rng, 90)) ** 2
    # madera: vetas a lo largo de U (anillos deformados) + fibras
    def_ = _ruido(rng, 2.0, ax=1.0, ay=0.25)
    vetas = 0.5 + 0.5 * np.sin(pi2 * (V * 9 + def_ * 2.2))
    fibras = _ruido(rng, 1.0, ax=1.0, ay=0.08)
    capas["madera"] = 0.6 * vetas ** 1.5 + 0.4 * fibras
    # tela: tejido sarga (hilos que pasan por encima y por debajo)
    n = 32
    cu, cv = np.floor(U * n), np.floor(V * n)
    hu = np.abs(np.sin(np.pi * V * n))       # hilo horizontal (redondeado a lo ancho)
    hv = np.abs(np.sin(np.pi * U * n))
    arriba = ((cu + cv) % 2) == 0
    tejido = np.where(arriba, 0.55 + 0.45 * hu * (0.6 + 0.4 * np.abs(np.sin(np.pi * U * n))),
                      0.55 + 0.45 * hv * (0.6 + 0.4 * np.abs(np.sin(np.pi * V * n))))
    capas["tela"] = 0.8 * tejido + 0.2 * _ruido(rng, 1.2)
    # metal: rayones finos en una direccion + desgaste leve
    capas["metal"] = 0.55 * _ruido(rng, 1.0, ax=0.04, ay=1.0) + 0.45 * _ruido(rng, 1.8)
    # asfalto: grano fino + gravilla
    capas["asfalto"] = 0.5 * _ruido(rng, 0.6) + 0.5 * (1 - _celdas(rng, 220)) ** 3
    # roca: fractal fuerte con grietas (ruido "ridged")
    r = _ruido(rng, 1.9)
    capas["roca"] = 0.65 * r + 0.35 * (1 - np.abs(2 * _ruido(rng, 1.6) - 1)) ** 4
    # piel: poros muy suaves
    capas["piel"] = 0.6 * _ruido(rng, 1.4) + 0.4 * _celdas(rng, 160) ** 0.5
    # corteza: surcos verticales (a lo largo de V)
    capas["corteza"] = 0.7 * (1 - np.abs(2 * _ruido(rng, 1.6, ax=0.15, ay=1.0) - 1)) + 0.3 * _ruido(rng, 1.2)
    # hojas: manchas de hojas superpuestas
    capas["hojas"] = 0.6 * (1 - _celdas(rng, 70)) + 0.4 * _ruido(rng, 1.3)
    # lamina corrugada: ondas a lo largo de U
    capas["lamina"] = 0.85 * (0.5 + 0.5 * np.sin(pi2 * U * 8)) + 0.15 * _ruido(rng, 1.5)
    # plastico texturizado / pintura mate: granulado fino
    capas["plastico"] = 0.7 * _ruido(rng, 0.5) + 0.3 * _ruido(rng, 1.5)
    # goma: bloques de dibujo de llanta
    bloques = np.clip(np.sin(pi2 * U * 8) * np.sin(pi2 * V * 4) * 3.0, -1.0, 1.0) * 0.5 + 0.5
    capas["goma"] = 0.75 * bloques + 0.25 * _ruido(rng, 0.8)
    # generico: un poco de todo, discreto
    capas["generico"] = 0.6 * _ruido(rng, 1.5) + 0.4 * _ruido(rng, 0.8)
    return capas


# altura (en texeles) del relieve antes de sacar normales: cuanto "sobresale" cada material
_ALTO = {"liso": 0.0, "yeso": 5.0, "tierra": 5.0, "madera": 3.0, "tela": 2.2, "metal": 1.2, "asfalto": 4.0,
         "roca": 10.0, "piel": 1.5, "corteza": 9.0, "hojas": 5.0, "lamina": 7.0, "plastico": 1.6, "goma": 3.0,
         "generico": 3.0}


def generar(semilla=11):
    """Arreglo (capas, RES, RES, 4) uint8 en el orden de mallas.RELIEVES."""
    rng = np.random.default_rng(semilla)
    alturas = _alturas(rng)
    nombres = sorted(mallas.RELIEVES, key=mallas.RELIEVES.get)
    out = np.zeros((len(nombres), RES, RES, 4), dtype=np.uint8)
    for i, nombre in enumerate(nombres):
        h = alturas[nombre]
        k = _ALTO[nombre]
        dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * k
        dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * k
        n = np.stack([-dx, -dy, np.ones_like(h)], axis=-1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        out[i, ..., :3] = np.clip((n * 0.5 + 0.5) * 255 + 0.5, 0, 255).astype(np.uint8)
        out[i, ..., 3] = np.clip(h * 255 + 0.5, 0, 255).astype(np.uint8)
    return out
