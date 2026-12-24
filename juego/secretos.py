"""Easter eggs compartidos: piñatas escondidas (escaramuza y conquista) y el modo cabezón."""
import math
import random

import numpy as np

from . import personaje
from .mat import Ry, S, T

COLORES_PINATA = [(0.95, 0.2, 0.55), (1.0, 0.75, 0.1), (0.2, 0.75, 0.95), (0.35, 0.9, 0.3), (0.95, 0.45, 0.1)]


def poner_pinatas(pt):
    """Tres piñatas en lugares apartados del mapa (siempre las mismas para cada mapa)."""
    pt.pinatas = []
    pt.pinatas_rotas = 0
    if pt.modo not in ("conquista", "escaramuza"):
        return
    rnd = random.Random(sum(map(ord, pt.nivel.nombre)) * 7919)
    lx0, lx1, lz0, lz1 = pt.nivel.limites
    j = pt.jugador
    for intento in range(600):
        if len(pt.pinatas) >= 3:
            break
        x, z = rnd.uniform(lx0 + 8, lx1 - 8), rnd.uniform(lz0 + 8, lz1 - 8)
        if not pt.nav.es_libre(*pt.nav.a_celda(x, z)):
            continue
        if math.hypot(x - j.x, z - j.z) < 30:
            continue
        if any(math.hypot(x - p["x"], z - p["z"]) < 40 for p in pt.pinatas):
            continue
        # preferir rincones: junto a algo solido
        cerca = sum(0 if pt.nav.es_libre(*pt.nav.a_celda(x + dx, z + dz)) else 1
                    for dx, dz in ((2, 0), (-2, 0), (0, 2), (0, -2)))
        if cerca < (2 if intento < 300 else 0):
            continue
        y = pt.fis.altura(x, z) + 1.5
        pt.pinatas.append(dict(x=x, y=y, z=z, color=COLORES_PINATA[len(pt.pinatas) % 5], viva=True,
                               fase=rnd.uniform(0, 6.28)))


def disparo(pt, s, d):
    """El jugador disparo en direccion d: ¿le dio a una piñata?"""
    if not getattr(pt, "pinatas", None) or not s.es_jugador:
        return
    ojo = s.ojo()
    d = np.asarray(d, "f8")
    d = d / (np.linalg.norm(d) or 1.0)
    t_pared, _, _ = pt.fis.rayo(ojo, d, 300.0)
    for p in pt.pinatas:
        if not p["viva"]:
            continue
        c = np.array((p["x"], p["y"], p["z"]))
        t = float((c - ojo) @ d)
        if t < 0 or (t_pared is not None and t > t_pared + 0.3):
            continue
        if float(np.linalg.norm(ojo + d * t - c)) < 0.5:
            romper(pt, p)
            return


def romper(pt, p):
    p["viva"] = False
    pt.pinatas_rotas += 1
    pos = (p["x"], p["y"], p["z"])
    for col in COLORES_PINATA:
        pt.part.emitir(pos, 14, vel=(0, 2.5, 0), disp=3.5, tam=(0.03, 0.07), color=col, vida=(1.5, 3.0), grav=6.0,
                       emis=0.4, suelo=p["y"] - 1.45, arrastre=1.5)
    pt.audio.reproducir("caja", pos, vol=1.0, alcance=40)
    if pt.pinatas_rotas >= 3:
        personaje.CABEZONES[0] = not personaje.CABEZONES[0]
        pt.anunciar("¡DALE, DALE, DALE! · MODO CABEZÓN" if personaje.CABEZONES[0] else "MODO CABEZÓN DESACTIVADO", 5.0)
        pt.audio.reproducir("cancion", None, 0.8)
    else:
        pt.anunciar(f"¡PIÑATA ROTA! ({pt.pinatas_rotas}/3)", 2.5)


def mallas(pt):
    Ms, Cs = [], []
    for p in getattr(pt, "pinatas", []) or []:
        if not p["viva"]:
            continue
        a = pt.tiempo * 0.8 + p["fase"]
        G = T(p["x"], p["y"] + 0.06 * math.sin(a * 2), p["z"]) @ Ry(a)
        col = (*p["color"], 0.15)
        piezas = [(G @ S(0.42, 0.42, 0.42), col)]
        # picos de la estrella
        for M in (T(0.33, 0, 0) @ S(0.3, 0.14, 0.14), T(-0.33, 0, 0) @ S(0.3, 0.14, 0.14),
                  T(0, 0, 0.33) @ S(0.14, 0.14, 0.3), T(0, 0, -0.33) @ S(0.14, 0.14, 0.3),
                  T(0, 0.32, 0) @ S(0.14, 0.26, 0.14), T(0, -0.32, 0) @ S(0.14, 0.26, 0.14)):
            piezas.append((G @ M, (*COLORES_PINATA[(int(p["fase"] * 10) + len(piezas)) % 5], 0.15)))
        piezas.append((T(p["x"], p["y"] + 1.2, p["z"]) @ S(0.015, 2.0, 0.015), (0.85, 0.8, 0.7, 0.0)))
        for M, c in piezas:
            Ms.append(np.asarray(M, "f4")[None])
            Cs.append(np.array([c], "f4"))
    return Ms, Cs
