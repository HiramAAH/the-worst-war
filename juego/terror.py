"""Modo terror: una capa que se activa desde el menu y vale para todos los modos de juego.

- niebla espesa que se mueve a jirones (de dia blanca-gris, de noche negrura casi total)
- el cielo desaparece: sin sol, luna, estrellas ni nubes; luz difusa y enfermiza
- ceniza que cae lentamente alrededor de la camara
- gradacion de color desaturada y oscura, vineta pesada y mas grano
- la bodycam sufre interferencias cuando hay enemigos cerca; el corazon se acelera
- ambiente sonoro: un zumbido grave constante y ruidos lejanos (golpes metalicos, arrastres, susurros)
- los enemigos tambien ven menos entre la niebla
"""
import math
import random

import numpy as np

from .mat import a_columnas

# niebla de dia / de noche
NIEBLA_DIA = (0.56, 0.56, 0.54)
NIEBLA_NOCHE = (0.018, 0.018, 0.022)
DENS_DIA = 0.085
DENS_NOCHE = 0.075
DENS_MENU = 0.03           # en el menu la camara orbita lejos: niebla mas ligera para que se vea el mapa
VISTA_MAX = 26.0           # metros que ven los bots
N_CENIZA = 260
CAJA_CENIZA = 22.0         # lado del volumen de ceniza alrededor de la camara

SONIDOS_LEJANOS = ["terror_metal", "terror_golpe", "terror_arrastre", "terror_susurro"]


def iniciar(pt):
    """Se llama al crear la partida si el modo terror esta activo."""
    pt.terror = True
    n = pt.nivel
    n.vista = min(getattr(n, "vista", 60.0), VISTA_MAX)
    n.sonido = "terror_amb"
    n.grano = max(getattr(n, "grano", 0.1), 0.16)
    pt.linterna = True
    pt.t_terror_sonido = random.uniform(6.0, 14.0)
    pt.t_terror_latido = 0.0
    pt.interferencia = 0.0
    pt.t_glitch = random.uniform(8.0, 20.0)
    rnd = np.random.default_rng(1234)
    pt._ceniza = dict(base=rnd.uniform(0.0, 1.0, (N_CENIZA, 3)), vel=rnd.uniform(0.25, 0.6, N_CENIZA),
                      fase=rnd.uniform(0.0, 6.283, N_CENIZA), tam=rnd.uniform(0.018, 0.045, N_CENIZA))


def _noche(cielo):
    lum = float(np.dot(np.asarray(cielo, dtype="f8"), (0.299, 0.587, 0.114)))
    dia = float(np.clip((lum - 0.06) / 0.19, 0.0, 1.0))
    return 1.0 - dia * dia * (3 - 2 * dia)


def escena(pt, e, orbita):
    """Modifica el dict de escena (no toca el nivel: el apocalipsis cambia la luz cada cuadro)."""
    noche = _noche(e["cielo"])
    col = tuple(NIEBLA_DIA[i] * (1 - noche) + NIEBLA_NOCHE[i] * noche for i in range(3))
    dens = DENS_DIA * (1 - noche) + DENS_NOCHE * noche
    if orbita:
        dens = DENS_MENU
    e["cielo"] = col
    e["niebla_color"] = col
    e["niebla_dens"] = dens
    # luz plana y fria, casi sin sol directo (sin sombras marcadas)
    sc = np.asarray(e["sol_color"], dtype="f8")
    e["sol_color"] = tuple(sc * 0.22 * (1 - noche) + sc * 0.05 * noche)
    am = np.asarray(e["ambiente"], dtype="f8")
    gris = float(am.mean())
    e["ambiente"] = tuple(np.array((gris * 0.95, gris, gris * 0.98)) * (1.05 if noche < 0.5 else 0.6))
    e["nubes"] = 0.0
    e["astros"] = 0.0
    e["sombras"] = False
    e["niebla_mov"] = 1.0
    e["tiempo"] = pt.tiempo
    e["bloom"] = 0.18
    # ceniza alrededor de la camara
    c = getattr(pt, "_ceniza", None)
    if c is not None and not orbita:
        ojo = np.asarray(e["cam_pos"], dtype="f8")
        t = pt.tiempo
        L = CAJA_CENIZA
        p = c["base"] * L
        p[:, 1] = (p[:, 1] - t * c["vel"]) % L
        p[:, 0] += np.sin(t * 0.4 + c["fase"]) * 0.6 + t * 0.15
        p[:, 2] += np.cos(t * 0.33 + c["fase"]) * 0.6
        # envolver alrededor del ojo
        rel = (p - ojo + L / 2) % L - L / 2
        rel[:, 1] = (p[:, 1] - (ojo[1] % L) + L / 2) % L - L / 2
        pos = ojo + rel
        n = len(pos)
        M = np.zeros((n, 4, 4), dtype="f4")
        s = c["tam"]
        giro = t * 1.3 + c["fase"]
        cg, sg = np.cos(giro), np.sin(giro)
        M[:, 0, 0] = cg * s
        M[:, 0, 2] = sg * s
        M[:, 2, 0] = -sg * s
        M[:, 2, 2] = cg * s
        M[:, 1, 1] = s * 0.35
        M[:, 0, 3], M[:, 1, 3], M[:, 2, 3] = pos[:, 0], pos[:, 1], pos[:, 2]
        M[:, 3, 3] = 1.0
        cols = np.empty((n, 4), dtype="f4")
        cols[:] = (0.62, 0.6, 0.57, 0.05) if noche < 0.5 else (0.3, 0.29, 0.28, 0.02)
        extra = np.concatenate([a_columnas(M), cols], axis=1)
        e["cajas"] = extra if e.get("cajas") is None else np.concatenate([e["cajas"], extra])
    return e


def post(pt, p, menu):
    p["terror"] = 1.0
    p["interferencia"] = 0.0 if menu else float(getattr(pt, "interferencia", 0.0))
    return p


def actualizar(pt, dt):
    """Sonidos y la interferencia de la camara segun los enemigos cercanos."""
    if pt.preview:
        return
    j = pt.jugador
    if not j.vivo:
        pt.interferencia = max(0.0, pt.interferencia - dt)
        return
    d_min = 999.0
    for s in pt.narcos:
        if s.vivo and not getattr(s, "rendido", False):
            d = (s.x - j.x) ** 2 + (s.z - j.z) ** 2
            if d < d_min:
                d_min = d
    d_min = math.sqrt(d_min)
    objetivo = float(np.clip((18.0 - d_min) / 14.0, 0.0, 1.0))
    pt.interferencia += (objetivo - pt.interferencia) * min(1.0, dt * 2.5)
    # latido cuando algo se acerca
    pt.t_terror_latido -= dt
    if objetivo > 0.15 and pt.t_terror_latido <= 0:
        pt.t_terror_latido = 1.1 - 0.55 * objetivo
        pt.audio.reproducir("latido", None, 0.25 + 0.45 * objetivo)
    # interferencias sueltas de la bodycam, aunque no haya nada cerca
    pt.t_glitch -= dt
    if pt.t_glitch <= 0:
        pt.t_glitch = random.uniform(10.0, 28.0)
        pt.estatica = max(pt.estatica, random.uniform(0.25, 0.5))
    # ruidos lejanos en la niebla
    pt.t_terror_sonido -= dt
    if pt.t_terror_sonido <= 0:
        pt.t_terror_sonido = random.uniform(12.0, 32.0)
        a = random.uniform(0, 6.283)
        r = random.uniform(14.0, 32.0)
        pos = (j.x + math.cos(a) * r, j.y + 1.0, j.z + math.sin(a) * r)
        pt.audio.reproducir(random.choice(SONIDOS_LEJANOS), pos, vol=0.9, alcance=30.0)
