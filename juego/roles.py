"""Roles de cada bando: equipo inicial y reparto segun el tamano del escuadron."""
import random

from .config import MILITARES, NARCOS

ROLES = ["fusilero", "medico", "granadero", "comandante"]

NOMBRE_ROL = {
    MILITARES: {"fusilero": "Fusilero", "medico": "Médico", "granadero": "Granadero", "comandante": "Comandante"},
    NARCOS: {"fusilero": "Sicario", "medico": "Curandero", "granadero": "Granadero", "comandante": "Jefe de plaza"},
}

DESCRIPCION_ROL = {
    "fusilero": "Arsenal completo de 5 armas y más munición.",
    "medico": "Revive derribados y cura heridos [E]. Botiquín: clic para curarte.",
    "granadero": "Lanzagranadas de 40 mm y 4 granadas de fragmentación.",
    "comandante": "Pide fuego de mortero [X] y mejora la puntería de los cercanos.",
}


def equipo_rol(equipo, rol, estatico=False):
    """Devuelve dict(armas, primaria, frag, gas, vendas)."""
    if equipo == MILITARES:
        if rol == "granadero":
            return dict(armas=["rifle", "lanzagranadas", "escopeta", "pistola"], primaria=0, frag=4, gas=1, vendas=2)
        if rol == "medico":
            return dict(armas=["subfusil", "escopeta", "pistola", "botiquin"], primaria=0, frag=1, gas=2, vendas=4)
        if rol == "comandante":
            return dict(armas=["rifle", "subfusil", "pistola", "radio"], primaria=0, frag=2, gas=2, vendas=2)
        armas = ["rifle", "tirador", "escopeta", "subfusil", "pistola"]
        prim = random.choice([0, 0, 0, 1, 2, 3])
        return dict(armas=armas, primaria=prim, frag=2, gas=1, vendas=2)
    if estatico:
        return dict(armas=["tirador", "pistola"], primaria=0, frag=0, gas=0, vendas=1)
    if rol == "granadero":
        return dict(armas=["cuerno", "lanzacohetes", "pistola"], primaria=0, frag=2, gas=0, vendas=1)
    if rol == "medico":
        return dict(armas=["subfusil", "pistola", "botiquin"], primaria=0, frag=0, gas=0, vendas=3)
    if rol == "comandante":
        return dict(armas=["cuerno", "pistola"], primaria=0, frag=1, gas=0, vendas=2)
    r = random.random()
    prim = "cuerno" if r < 0.6 else ("subfusil" if r < 0.75 else ("escopeta" if r < 0.9 else "pistola"))
    armas = [prim] if prim == "pistola" else [prim, "pistola"]
    return dict(armas=armas, primaria=0, frag=1 if random.random() < 0.3 else 0, gas=0, vendas=1)


def asignar_roles(n):
    """Reparto tipo Ravenfield: 1 comandante, ~18% medicos, ~15% granaderos, el resto fusileros."""
    if n <= 0:
        return []
    roles = []
    if n >= 3:
        roles.append("comandante")
    medicos = max(1 if n >= 2 else 0, round(n * 0.18))
    granaderos = max(1 if n >= 4 else 0, round(n * 0.15))
    roles += ["medico"] * medicos + ["granadero"] * granaderos
    roles = roles[:n]
    roles += ["fusilero"] * (n - len(roles))
    return roles
