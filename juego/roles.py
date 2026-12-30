"""Roles de cada bando: equipo inicial segun el arsenal elegido y reparto segun el tamano del escuadron."""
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

# arsenales elegibles en el menu (como los "loadouts" de Ravenfield)
ARSENALES = [
    ("estandar", "Estándar", "Rifles, carabinas, ametralladoras y explosivos."),
    ("pesado", "Pesado", "Ametralladoras, antimaterial y muchos explosivos."),
    ("ligero", "Ligero", "Pistolas, revólveres, subfusiles y escopetas."),
    ("tiradores", "Francotiradores", "Rifles de tirador y antimaterial."),
    ("sin_explosivos", "Sin explosivos", "Sin granadas de fragmentación ni lanzadores."),
]
CLAVES_ARSENAL = [a[0] for a in ARSENALES]

# arma principal que puede elegir el jugador ("" = segun su rol)
ARMAS_JUGADOR = ["", "rifle", "carabina", "batalla", "bullpup", "cuerno", "cuerno_corto", "subfusil", "pdw",
                 "escopeta", "escopeta_auto", "dmr", "tirador", "antimaterial", "ametralladora", "revolver",
                 "pistola_pesada", "pistola_auto"]

# (arma, peso) de primarias por arsenal y bando
PRIMARIAS = {
    "estandar": {MILITARES: [("rifle", 32), ("carabina", 20), ("bullpup", 8), ("batalla", 7), ("ametralladora", 10),
                             ("escopeta", 7), ("escopeta_auto", 4), ("tirador", 6), ("dmr", 5), ("antimaterial", 3),
                             ("pdw", 4)],
                 NARCOS: [("cuerno", 42), ("cuerno_corto", 14), ("subfusil", 11), ("escopeta", 9), ("ametralladora", 7),
                          ("rifle", 6), ("revolver", 4), ("batalla", 4), ("pistola_pesada", 3)]},
    "pesado": {MILITARES: [("ametralladora", 38), ("rifle", 15), ("batalla", 15), ("antimaterial", 17),
                           ("escopeta_auto", 15)],
               NARCOS: [("ametralladora", 38), ("cuerno", 30), ("batalla", 8), ("antimaterial", 9), ("escopeta", 15)]},
    "ligero": {MILITARES: [("subfusil", 32), ("pdw", 18), ("escopeta", 22), ("revolver", 8), ("pistola", 10),
                           ("pistola_auto", 10)],
               NARCOS: [("subfusil", 28), ("escopeta", 22), ("revolver", 16), ("pistola", 12), ("pistola_auto", 12),
                        ("pistola_pesada", 10)]},
    "tiradores": {MILITARES: [("tirador", 42), ("dmr", 25), ("antimaterial", 20), ("carabina", 13)],
                  NARCOS: [("tirador", 45), ("dmr", 15), ("antimaterial", 18), ("cuerno", 22)]},
    "sin_explosivos": None,   # igual que estandar
}


def _elegir(tabla):
    total = sum(p for _, p in tabla)
    r = random.uniform(0, total)
    for arma, p in tabla:
        r -= p
        if r <= 0:
            return arma
    return tabla[-1][0]


def _sin_dup(lista):
    vistos, res = set(), []
    for a in lista:
        if a not in vistos:
            vistos.add(a)
            res.append(a)
    return res


def equipo_rol(equipo, rol, estatico=False, arsenal="estandar", primaria=""):
    """Devuelve dict(armas, primaria, frag, gas, vendas)."""
    if rol == "zombie":
        return dict(armas=["garras"], primaria=0, frag=0, gas=0, vendas=0)
    if arsenal == "zombies":
        # modo zombies: todos empiezan con pistola; el resto se compra en las paredes o la caja
        return dict(armas=["pistola", "cuchillo"], primaria=0, frag=2, gas=0, vendas=0)
    tabla = (PRIMARIAS.get(arsenal) or PRIMARIAS["estandar"])[equipo]
    explosivos = arsenal != "sin_explosivos"
    ligero = arsenal == "ligero"
    pesado = arsenal == "pesado"
    corta = "revolver" if (equipo == NARCOS and random.random() < 0.35) else "pistola"
    prim = primaria or _elegir(tabla)
    if equipo == MILITARES:
        lanzador = "lanzagranadas"
        frag = 0 if not explosivos else (4 if pesado else 2)
        if rol == "granadero":
            armas = [prim if primaria else ("rifle" if not ligero else "subfusil"),
                     lanzador if explosivos else "ametralladora", "escopeta", corta]
            return dict(armas=_sin_dup(armas), primaria=0, frag=frag + 2 if explosivos else 0, gas=1, vendas=2)
        if rol == "medico":
            armas = [prim if primaria else ("subfusil" if not pesado else "carabina"), "escopeta", corta, "botiquin"]
            return dict(armas=_sin_dup(armas), primaria=0, frag=min(frag, 1), gas=2, vendas=4)
        if rol == "comandante":
            armas = [prim if primaria else ("carabina" if not ligero else "subfusil"), "subfusil", corta, "radio"]
            return dict(armas=_sin_dup(armas), primaria=0, frag=frag, gas=2, vendas=2)
        resto = ["rifle", "tirador", "escopeta", "subfusil"] if not ligero else ["subfusil", "escopeta", "revolver"]
        armas = _sin_dup([prim] + [a for a in resto if a != prim][:3] + [corta])
        if pesado and explosivos and random.random() < 0.3:
            armas.insert(1, lanzador)
        return dict(armas=armas, primaria=0, frag=frag, gas=1, vendas=2)
    # narcos
    frag_n = 0 if not explosivos else (2 if pesado else (1 if random.random() < 0.3 else 0))
    if estatico:
        arma = "antimaterial" if (arsenal in ("pesado", "tiradores") and random.random() < 0.4) else "tirador"
        if ligero:
            arma = "escopeta"
        return dict(armas=[arma, corta], primaria=0, frag=0, gas=0, vendas=1)
    if rol == "granadero":
        armas = [prim if primaria else "cuerno", "lanzacohetes" if explosivos else "ametralladora", corta]
        return dict(armas=_sin_dup(armas), primaria=0, frag=2 if explosivos else 0, gas=0, vendas=1)
    if rol == "medico":
        armas = [prim if primaria else "subfusil", corta, "botiquin"]
        return dict(armas=_sin_dup(armas), primaria=0, frag=0, gas=0, vendas=3)
    if rol == "comandante":
        armas = [prim if primaria else "cuerno", corta]
        return dict(armas=_sin_dup(armas), primaria=0, frag=frag_n + 1 if explosivos else 0, gas=0, vendas=2)
    armas = [prim] if prim in ("pistola", "revolver", "pistola_auto", "pistola_pesada") else [prim, corta]
    return dict(armas=armas, primaria=0, frag=frag_n, gas=0, vendas=1)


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


def rol_aleatorio(n_equipo, conteo):
    """Rol para un refuerzo en conquista, manteniendo las proporciones del reparto."""
    objetivo = asignar_roles(max(n_equipo, 1))
    deseado = {r: objetivo.count(r) for r in ROLES}
    faltan = [r for r in ROLES if conteo.get(r, 0) < deseado.get(r, 0)]
    return random.choice(faltan) if faltan else "fusilero"
