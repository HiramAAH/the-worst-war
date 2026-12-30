"""Volumen de ruido 3D para las nubes volumetricas (sin imagenes: todo por codigo, repetible sin costuras).

Canales (RES^3, RGBA8):
  r: Perlin-Worley (forma base: ruido fractal "inflado" con Worley -> coliflor de cumulos)
  g, b, a: Worley invertido a frecuencia 4, 8 y 16 (detalle que erosiona los bordes)
"""
import numpy as np

RES = 64


def _fractal(rng, beta, res=RES):
    f = np.fft.fftfreq(res) * res
    fr = np.fft.rfftfreq(res) * res
    fx, fy, fz = np.meshgrid(f, f, fr, indexing="ij")
    k = np.sqrt(fx * fx + fy * fy + fz * fz)
    k[0, 0, 0] = 1.0
    esp = (rng.standard_normal(k.shape, dtype=np.float32)
           + 1j * rng.standard_normal(k.shape, dtype=np.float32)) * k.astype(np.float32) ** -beta
    esp[0, 0, 0] = 0
    h = np.fft.irfftn(esp, s=(res, res, res))
    h -= h.min()
    return h / max(h.max(), 1e-9)


def _worley(rng, celdas, res=RES):
    """Distancia al punto mas cercano (periodica), invertida y normalizada: 1 en los centros."""
    c, s = celdas, res // celdas
    off = rng.random((c, c, c, 3)).astype(np.float32)
    # voxel dentro de su celda (en unidades de celda), con forma (1, s, 1, s, 1, s) para difundir por bloques
    loc = (np.arange(s, dtype=np.float32) + 0.5) / s
    lx = loc.reshape(1, s, 1, 1, 1, 1)
    ly = loc.reshape(1, 1, 1, s, 1, 1)
    lz = loc.reshape(1, 1, 1, 1, 1, s)
    d = np.full((c, s, c, s, c, s), 9.0, dtype=np.float32)
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for k in (-1, 0, 1):
                o = np.roll(off, (-i, -j, -k), axis=(0, 1, 2))      # punto de la celda vecina
                px = (o[..., 0] + i).reshape(c, 1, c, 1, c, 1)
                py = (o[..., 1] + j).reshape(c, 1, c, 1, c, 1)
                pz = (o[..., 2] + k).reshape(c, 1, c, 1, c, 1)
                d = np.minimum(d, (px - lx) ** 2 + (py - ly) ** 2 + (pz - lz) ** 2)
    d = np.sqrt(d.reshape(res, res, res))
    return 1.0 - np.clip(d / max(float(d.max()), 1e-9), 0, 1)


def _remap(v, a, b, c, d):
    return c + (v - a) * (d - c) / (b - a)


def generar(semilla=23):
    rng = np.random.default_rng(semilla)
    perlin = _fractal(rng, 2.3)
    w1, w2, w3 = _worley(rng, 4), _worley(rng, 8), _worley(rng, 16)
    wfbm = w1 * 0.625 + w2 * 0.25 + w3 * 0.125
    pw = np.clip(_remap(perlin, wfbm - 1.0, 1.0, 0.0, 1.0), 0, 1)
    vol = np.stack([pw, w1, w2, w3], axis=-1)
    # orden (z, y, x) que espera una textura 3D de OpenGL
    vol = vol.transpose(2, 1, 0, 3)
    return np.ascontiguousarray((vol * 255 + 0.5).clip(0, 255).astype(np.uint8))
