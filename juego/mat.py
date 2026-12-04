"""Matematica 3D minima con numpy. Convencion: Y arriba, yaw 0 mira hacia +Z."""
import math

import numpy as np


def T(x, y, z):
    m = np.eye(4, dtype="f4")
    m[0, 3], m[1, 3], m[2, 3] = x, y, z
    return m


def S(x, y, z):
    m = np.eye(4, dtype="f4")
    m[0, 0], m[1, 1], m[2, 2] = x, y, z
    return m


def Rx(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4, dtype="f4")
    m[1, 1], m[1, 2], m[2, 1], m[2, 2] = c, -s, s, c
    return m


def Ry(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4, dtype="f4")
    m[0, 0], m[0, 2], m[2, 0], m[2, 2] = c, s, -s, c
    return m


def Rz(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4, dtype="f4")
    m[0, 0], m[0, 1], m[1, 0], m[1, 1] = c, -s, s, c
    return m


def direccion(yaw, pitch):
    cp = math.cos(pitch)
    return np.array((math.sin(yaw) * cp, math.sin(pitch), math.cos(yaw) * cp), dtype="f8")


def normalizar(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else v


def angulos(d):
    """yaw, pitch de un vector direccion."""
    return math.atan2(d[0], d[2]), math.asin(max(-1.0, min(1.0, float(d[1]))))


def alinear(d):
    """Rotacion que lleva +Z a la direccion d (normalizada)."""
    yaw, pitch = angulos(d)
    return Ry(yaw) @ Rx(-pitch)


def perspectiva(fov_grados, aspecto, cerca, lejos):
    f = 1.0 / math.tan(math.radians(fov_grados) / 2)
    m = np.zeros((4, 4), dtype="f4")
    m[0, 0] = f / aspecto
    m[1, 1] = f
    m[2, 2] = (lejos + cerca) / (cerca - lejos)
    m[2, 3] = 2 * lejos * cerca / (cerca - lejos)
    m[3, 2] = -1.0
    return m


def mirar(ojo, frente, arriba=(0.0, 1.0, 0.0)):
    ojo = np.asarray(ojo, dtype="f8")
    f = normalizar(np.asarray(frente, dtype="f8"))
    s = normalizar(np.cross(f, np.asarray(arriba, dtype="f8")))
    u = np.cross(s, f)
    m = np.eye(4, dtype="f4")
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[0, 3], m[1, 3], m[2, 3] = -s @ ojo, -u @ ojo, f @ ojo
    return m


def a_columnas(M):
    """(n,4,4) en orden de filas -> (n,16) en orden de columnas (formato OpenGL)."""
    return M.transpose(0, 2, 1).reshape(len(M), 16)


def perturbar(d, sigma):
    """Desvia una direccion con ruido gaussiano (dispersion del arma)."""
    if sigma <= 0:
        return d
    yaw, pitch = angulos(d)
    return direccion(yaw + np.random.normal(0, sigma), pitch + np.random.normal(0, sigma))
