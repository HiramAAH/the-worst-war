"""Armeria: modificacion de armas por ranuras (boca, canon, mira, bajo canon, lateral, culata, cargador).

Cada accesorio cambia las estadisticas del arma y se ve en el modelo 3D. La configuracion del jugador se guarda
en su perfil (cfg["armeria"] = {arma: {ranura: accesorio}}) y se aplica en escaramuza, conquista y campana; los
bots llevan configuraciones al azar de una lista corta (para no multiplicar las mallas).
"""
import dataclasses
import random

from .armas import ARMAS

# ------------------------------------------------------------------ ranuras
RANURAS = ["boca", "canon", "mira", "bajo", "lateral", "culata", "cargador"]
NOMBRE_RANURA = {"boca": "Boca", "canon": "Cañón", "mira": "Mira", "bajo": "Bajo el cañón", "lateral": "Lateral",
                 "culata": "Culata", "cargador": "Cargador"}

# ------------------------------------------------------------------ accesorios
# efectos: dano, dispersion, retroceso, recarga, alcance, ruido, cadencia (multiplicadores); ergonomia, peso
# (sumas); cargador (multiplicador de capacidad); zoom (FOV al apuntar); banderas: silenciado, visor, reticula,
# cadera (dispersion sin apuntar), linterna (multiplicador), bipode, laser
ACCESORIOS = {
    # --- boca
    "ninguno": dict(nombre="Ninguno", desc="Sin accesorio."),
    "apagallamas": dict(nombre="Apagallamas", desc="Oculta el fogonazo. Equilibrado."),
    "freno": dict(nombre="Freno de boca", desc="Mucho menos retroceso, pero más ruido.",
                  retroceso=0.8, ruido=1.15, ergonomia=-2, peso=0.15),
    "freno_pesado": dict(nombre="Freno de boca pesado", desc="Freno de doble cámara para calibres grandes.",
                         retroceso=0.72, ruido=1.2, ergonomia=-4, peso=0.45),
    "compensador": dict(nombre="Compensador", desc="Menos retroceso y mejor agrupación.",
                        retroceso=0.9, dispersion=0.92, ergonomia=-1, peso=0.1),
    "silenciador": dict(nombre="Silenciador táctico", desc="Los enemigos casi no te oyen. Pesado y largo.",
                        silenciado=True, ruido=0.3, retroceso=0.92, dano=0.95, ergonomia=-8, peso=0.45),
    "silenciador_corto": dict(nombre="Silenciador compacto", desc="Silenciador corto para pistolas y subfusiles.",
                              silenciado=True, ruido=0.35, retroceso=0.95, ergonomia=-4, peso=0.2),
    "estrangulador": dict(nombre="Estrangulador", desc="Cierra el cono de perdigones.", dispersion=0.68,
                          ergonomia=-1, peso=0.05),
    # --- canon
    "estandar": dict(nombre="Estándar", desc="De fábrica."),
    "corto": dict(nombre="Cañón corto", desc="Más manejable, menos alcance y precisión.",
                  ergonomia=8, peso=-0.3, dispersion=1.15, alcance=0.85, dano=0.95),
    "largo": dict(nombre="Cañón largo", desc="Más alcance, daño y precisión; más pesado.",
                  ergonomia=-8, peso=0.4, dispersion=0.85, alcance=1.2, dano=1.06),
    "pesado": dict(nombre="Cañón pesado", desc="Grueso: agrupa mejor en ráfagas largas.",
                   ergonomia=-10, peso=0.8, dispersion=0.8, retroceso=0.9, alcance=1.1),
    # --- mira
    "hierro": dict(nombre="Miras de hierro", desc="Alza y guion de fábrica."),
    "punto_rojo": dict(nombre="Punto rojo", desc="Punto luminoso, 1x. Rápida.", zoom=48, reticula="punto",
                       ergonomia=-1, peso=0.1),
    "mini_punto": dict(nombre="Punto rojo compacto", desc="Mira réflex sobre la corredera.", zoom=58,
                       reticula="punto", ergonomia=-1, peso=0.05),
    "holografica": dict(nombre="Mira holográfica", desc="Ventana amplia con anillo, 1x.", zoom=50,
                        reticula="holo", ergonomia=-2, peso=0.3),
    "prisma_2x": dict(nombre="Mira de prisma 2x", desc="Aumento corto con chevrón grabado.", zoom=38, visor=True,
                      reticula="prisma", ergonomia=-4, peso=0.35),
    "combate_4x": dict(nombre="Óptica de combate 4x", desc="Para media distancia.", zoom=30, visor=True,
                       reticula="combate", ergonomia=-6, peso=0.45),
    "telescopio_6x": dict(nombre="Telescopio 6x", desc="Mira de tirador con retícula de puntos.", zoom=24,
                          visor=True, reticula="telescopio", ergonomia=-9, peso=0.6),
    "telescopio_10x": dict(nombre="Telescopio 10x", desc="Gran aumento para larga distancia.", zoom=16,
                           visor=True, reticula="telescopio", ergonomia=-12, peso=0.8),
    # --- bajo el canon
    "agarre_vertical": dict(nombre="Agarre vertical", desc="Controla el retroceso.", retroceso=0.88,
                            ergonomia=-2, peso=0.1),
    "agarre_angular": dict(nombre="Agarre angular", desc="Apuntas más rápido.", retroceso=0.95, ergonomia=6,
                           peso=0.07),
    "bipode": dict(nombre="Bípode", desc="Agachado: mucho menos retroceso y dispersión.", bipode=True,
                   ergonomia=-6, peso=0.4),
    # --- lateral
    "laser": dict(nombre="Láser", desc="Mejor puntería sin apuntar.", cadera=0.6, laser=True, peso=0.1),
    "linterna": dict(nombre="Linterna táctica", desc="Tu linterna [L] alumbra más y más lejos.", linterna=1.7,
                     peso=0.15),
    "combo": dict(nombre="Láser + linterna", desc="Módulo combinado.", cadera=0.65, laser=True, linterna=1.5,
                  ergonomia=-3, peso=0.25),
    # --- culata
    "plegable": dict(nombre="Culata ligera", desc="Esqueleto de alambre: más ágil, más retroceso.",
                     ergonomia=10, retroceso=1.15, peso=-0.3),
    "precision": dict(nombre="Culata de precisión", desc="Con apoyo de mejilla: menos retroceso.",
                      retroceso=0.85, dispersion=0.93, ergonomia=-6, peso=0.35),
    "sin_culata": dict(nombre="Sin culata", desc="Muy ágil y muy inestable.", ergonomia=18, retroceso=1.35,
                       dispersion=1.2, peso=-0.6),
    # --- cargador
    "ampliado": dict(nombre="Cargador ampliado", desc="+50% de balas; recarga más lenta.", cargador=1.5,
                     recarga=1.12, ergonomia=-4, peso=0.2),
    "tambor": dict(nombre="Cargador de tambor", desc="+150% de balas; pesado y lento de recargar.",
                   cargador=2.5, recarga=1.45, ergonomia=-10, peso=0.7),
    "rapido": dict(nombre="Cargadores acoplados", desc="Recarga mucho más rápida.", recarga=0.75, ergonomia=-1,
                   peso=0.1),
    "reducido": dict(nombre="Cargador corto", desc="Menos balas, más ágil y rápido de cambiar.",
                     cargador=0.66, recarga=0.9, ergonomia=5, peso=-0.1),
}
# nombres especiales segun el arma (mismo efecto, otra pieza)
NOMBRE_ESPECIAL = {
    ("escopeta", "ampliado"): "Tubo extendido (+2)",
    ("revolver", "rapido"): "Cargador rápido",
    ("ametralladora", "ampliado"): "Caja de 200 balas",
    ("escopeta", "sin_culata"): "Empuñadura de pistola",
}

# ------------------------------------------------------------------ armas modificables
_ASALTO = dict(boca=["apagallamas", "freno", "compensador", "silenciador"],
               canon=["estandar", "corto", "largo"],
               mira=["hierro", "punto_rojo", "holografica", "prisma_2x", "combate_4x"],
               bajo=["ninguno", "agarre_vertical", "agarre_angular", "bipode"],
               lateral=["ninguno", "laser", "linterna", "combo"],
               culata=["estandar", "plegable", "precision"],
               cargador=["estandar", "ampliado", "tambor", "rapido", "reducido"])
_SUBFUSIL = dict(boca=["ninguno", "compensador", "silenciador_corto"],
                 mira=["hierro", "punto_rojo", "holografica", "prisma_2x"],
                 bajo=["ninguno", "agarre_vertical", "agarre_angular"],
                 lateral=["ninguno", "laser", "linterna", "combo"],
                 culata=["estandar", "plegable", "precision", "sin_culata"],
                 cargador=["estandar", "ampliado", "tambor", "rapido", "reducido"])
_ESCOPETA = dict(boca=["ninguno", "estrangulador"],
                 canon=["estandar", "corto", "largo"],
                 mira=["hierro", "punto_rojo", "holografica"],
                 lateral=["ninguno", "laser", "linterna", "combo"],
                 culata=["estandar", "plegable", "sin_culata"],
                 cargador=["estandar", "ampliado"])
_PRECISION = dict(boca=["freno", "compensador", "silenciador"],
                  canon=["estandar", "largo", "pesado"],
                  mira=["telescopio_6x", "telescopio_10x", "combate_4x", "prisma_2x", "punto_rojo"],
                  bajo=["bipode", "ninguno"],
                  culata=["estandar", "precision"],
                  cargador=["estandar", "ampliado"])
_PISTOLA = dict(boca=["ninguno", "compensador", "silenciador_corto"],
                mira=["hierro", "mini_punto"],
                lateral=["ninguno", "laser", "linterna", "combo"],
                cargador=["estandar", "ampliado"])

COMPATIBLES = {
    "rifle": _ASALTO,
    "carabina": _ASALTO,
    "cuerno": dict(_ASALTO, culata=["estandar", "plegable", "precision", "sin_culata"]),
    "cuerno_corto": dict(_ASALTO, culata=["plegable", "estandar", "precision", "sin_culata"],
                         canon=["corto", "estandar", "largo"]),
    "batalla": dict(_ASALTO, cargador=["estandar", "ampliado", "rapido", "reducido"],
                    mira=_ASALTO["mira"] + ["telescopio_6x"]),
    "bullpup": dict(_ASALTO, culata=["estandar"], canon=["estandar", "largo"]),
    "subfusil": _SUBFUSIL,
    "pdw": dict(_SUBFUSIL, cargador=["estandar", "reducido"], culata=["estandar", "sin_culata"]),
    "escopeta": _ESCOPETA,
    "escopeta_auto": dict(_ESCOPETA, bajo=["ninguno", "agarre_vertical", "agarre_angular"],
                          cargador=["estandar", "ampliado", "tambor"]),
    "tirador": _PRECISION,
    "dmr": dict(_PRECISION, mira=["combate_4x", "telescopio_6x", "telescopio_10x", "prisma_2x", "punto_rojo",
                                  "holografica"],
                bajo=["ninguno", "bipode", "agarre_vertical", "agarre_angular"],
                lateral=["ninguno", "laser", "linterna", "combo"],
                culata=["estandar", "precision", "plegable"], cargador=["estandar", "ampliado", "reducido"]),
    "antimaterial": dict(boca=["freno_pesado", "silenciador"], mira=["telescopio_10x", "telescopio_6x",
                                                                    "combate_4x"],
                         bajo=["bipode", "ninguno"], cargador=["estandar", "ampliado"]),
    "ametralladora": dict(boca=["apagallamas", "freno", "silenciador"], canon=["estandar", "corto", "pesado"],
                          mira=["hierro", "punto_rojo", "holografica", "combate_4x"],
                          bajo=["bipode", "ninguno", "agarre_vertical"],
                          lateral=["ninguno", "laser", "linterna", "combo"],
                          culata=["estandar", "plegable"], cargador=["estandar", "ampliado"]),
    "pistola": _PISTOLA,
    "pistola_auto": dict(_PISTOLA, cargador=["estandar", "ampliado", "tambor"],
                         culata=["sin_culata", "plegable"]),
    "pistola_pesada": dict(_PISTOLA, canon=["estandar", "largo"]),
    "revolver": dict(canon=["estandar", "corto", "largo"], mira=["hierro", "mini_punto"],
                     lateral=["ninguno", "laser"], cargador=["estandar", "rapido"]),
}
# accesorio de fabrica cuando no es el primero de la lista
DEFECTO = {
    "carabina": dict(mira="punto_rojo", bajo="agarre_vertical", boca="compensador"),
    "subfusil": dict(boca="ninguno"),
    "pdw": dict(mira="holografica"),
    "dmr": dict(mira="combate_4x", bajo="bipode"),
    "tirador": dict(mira="telescopio_6x", bajo="bipode"),
    "antimaterial": dict(mira="telescopio_10x"),
    "batalla": dict(boca="freno"),
    "escopeta_auto": dict(mira="punto_rojo"),
}
MODIFICABLES = list(COMPATIBLES)
# orden de la lista de la armeria: principales primero, cortas al final
ORDEN_ARMERIA = ["rifle", "carabina", "batalla", "bullpup", "cuerno", "cuerno_corto", "subfusil", "pdw",
                 "escopeta", "escopeta_auto", "dmr", "tirador", "antimaterial", "ametralladora", "pistola",
                 "pistola_auto", "pistola_pesada", "revolver"]
CATEGORIA = {"rifle": "Fusil de asalto", "carabina": "Carabina", "batalla": "Rifle de batalla",
             "bullpup": "Fusil bullpup", "cuerno": "Fusil de asalto", "cuerno_corto": "Carabina",
             "subfusil": "Subfusil", "pdw": "Arma de defensa personal", "escopeta": "Escopeta",
             "escopeta_auto": "Escopeta", "dmr": "Rifle de tirador designado", "tirador": "Rifle de cerrojo",
             "antimaterial": "Rifle antimaterial", "ametralladora": "Ametralladora ligera", "pistola": "Pistola",
             "pistola_auto": "Pistola automática", "pistola_pesada": "Pistola", "revolver": "Revólver"}
CORTAS = ("pistola", "pistola_auto", "pistola_pesada", "revolver")
SUBFUSILES = ("subfusil", "pdw")
NUEVAS = ("batalla", "bullpup", "pdw", "dmr", "escopeta_auto", "pistola_auto", "cuerno_corto", "pistola_pesada")


def defecto(clave):
    """Configuracion de fabrica completa del arma."""
    comp = COMPATIBLES.get(clave)
    if not comp:
        return {}
    d = {r: lista[0] for r, lista in comp.items()}
    d.update(DEFECTO.get(clave, {}))
    return d


def normalizar(clave, cfg):
    """Configuracion completa y valida: lo desconocido o incompatible vuelve al de fabrica."""
    d = defecto(clave)
    for r, acc in (cfg or {}).items():
        if r in d and acc in COMPATIBLES[clave][r]:
            d[r] = acc
    return d


def nombre_acc(clave, acc):
    return NOMBRE_ESPECIAL.get((clave, acc), ACCESORIOS[acc]["nombre"])


def clave_modelo(clave, cfg):
    """Clave de la malla: "rifle" si es de fabrica, "rifle|boca=silenciador,mira=holografica" si no."""
    d = normalizar(clave, cfg)
    fab = defecto(clave)
    dif = [f"{r}={d[r]}" for r in RANURAS if r in d and d[r] != fab[r]]
    return clave + ("|" + ",".join(dif) if dif else "")


def leer_modelo(modelo):
    """Inverso de clave_modelo: (clave, cfg completa)."""
    if "|" not in modelo:
        return modelo, defecto(modelo)
    clave, resto = modelo.split("|", 1)
    cfg = dict(p.split("=", 1) for p in resto.split(",") if "=" in p)
    return clave, normalizar(clave, cfg)


# ------------------------------------------------------------------ geometria (boca y linea de mira)
# largo de cada dispositivo de boca (m) y variacion del largo del canon
LARGO_BOCA = {"ninguno": 0.0, "apagallamas": 0.04, "freno": 0.05, "freno_pesado": 0.09, "compensador": 0.045,
              "silenciador": 0.17, "silenciador_corto": 0.11, "estrangulador": 0.03}
DELTA_CANON = {"estandar": 0.0, "corto": -0.08, "largo": 0.09, "pesado": 0.04}
DELTA_CANON_CORTA = {"estandar": 0.0, "corto": -0.04, "largo": 0.05}
# linea de mira sobre la base del riel; las de visor van al centro del tubo
ALTURA_MIRA = {"punto_rojo": 0.044, "mini_punto": 0.017, "holografica": 0.015, "prisma_2x": 0.006,
               "combate_4x": 0.017, "telescopio_6x": 0.035, "telescopio_10x": 0.025}


def delta_canon(clave, acc):
    return (DELTA_CANON_CORTA if clave in CORTAS else DELTA_CANON).get(acc, 0.0)


def geometria(clave, cfg, montaje, boca, mira):
    """(boca, mira) del arma modificada a partir de los de fabrica (los de MODELOS_ARMA)."""
    fab = defecto(clave)
    d = normalizar(clave, cfg)
    bz = boca[2]
    if "canon" in d:
        bz += delta_canon(clave, d["canon"]) - delta_canon(clave, fab["canon"])
    if "boca" in d:
        bz += LARGO_BOCA[d["boca"]] - LARGO_BOCA[fab["boca"]]
    if "mira" in d and d["mira"] != "hierro":
        mira = montaje["riel"] + ALTURA_MIRA[d["mira"]]
    elif "mira" in d and fab["mira"] != "hierro":
        mira = montaje.get("hierro", mira)
    return (boca[0], boca[1], bz), mira


# FOV con miras de hierro de las armas que traen optica de fabrica
ZOOM_HIERRO = {"carabina": 60, "tirador": 50, "antimaterial": 46, "dmr": 54, "escopeta_auto": 64, "pdw": 60}

# ------------------------------------------------------------------ estadisticas
def _efectos(d):
    """Multiplicadores y sumas de una configuracion completa."""
    k = dict(dano=1.0, dispersion=1.0, retroceso=1.0, recarga=1.0, alcance=1.0, ruido=1.0, cadencia=1.0,
             cargador=1.0, ergonomia=0.0, peso=0.0)
    for r in RANURAS:
        acc = d.get(r)
        if acc is None:
            continue
        a = ACCESORIOS[acc]
        for c in k:
            if c in a:
                k[c] = k[c] + a[c] if c in ("ergonomia", "peso") else k[c] * a[c]
    return k


def _aplicar(tipo, clave, d):
    # las estadisticas de ARMAS ya son las del arma de fabrica: se aplica la diferencia con ella
    kd, kf = _efectos(d), _efectos(defecto(clave))
    k = {c: (kd[c] - kf[c]) if c in ("ergonomia", "peso") else kd[c] / kf[c] for c in kd}
    ergo, peso = tipo.ergonomia + k["ergonomia"], tipo.peso + k["peso"]
    extra = dict(silenciado=False, visor=False, reticula="", cadera=1.0, linterna=1.0, bipode=False, laser=False)
    zoom = tipo.zoom
    for r in RANURAS:
        acc = d.get(r)
        if acc is None:
            continue
        a = ACCESORIOS[acc]
        if "zoom" in a:
            zoom = a["zoom"]
        elif acc == "hierro" and clave in ZOOM_HIERRO:
            zoom = ZOOM_HIERRO[clave]
        for c in ("silenciado", "visor", "bipode", "laser"):
            extra[c] = extra[c] or a.get(c, False)
        if a.get("reticula"):
            extra["reticula"] = a["reticula"]
        extra["cadera"] *= a.get("cadera", 1.0)
        extra["linterna"] = max(extra["linterna"], a.get("linterna", 1.0))
    sonido, ruido = tipo.sonido, tipo.ruido * k["ruido"]
    if extra["silenciado"]:
        sonido = "sup_pistola" if (clave in CORTAS or clave in SUBFUSILES) else "sup_fusil"
    if clave == "escopeta" and d.get("cargador") == "ampliado":
        cap = tipo.cargador + 2
    else:
        cap = max(1, int(round(tipo.cargador * k["cargador"])))
    return dataclasses.replace(
        tipo, dano=tipo.dano * k["dano"], dispersion=tipo.dispersion * k["dispersion"],
        retroceso=tipo.retroceso * k["retroceso"], recarga=tipo.recarga * k["recarga"],
        alcance=tipo.alcance * k["alcance"], cadencia=tipo.cadencia * k["cadencia"], cargador=cap,
        reserva=max(tipo.reserva, cap * 4), zoom=zoom, sonido=sonido, ruido=ruido,
        ergonomia=max(0.0, min(100.0, ergo)), peso=max(0.3, peso), modelo=clave_modelo(clave, d),
        **extra)


_CACHE = {}


def tipo_modificado(clave, cfg=None):
    """TipoArma con los accesorios aplicados (la misma clave: el resto del juego lo reconoce igual)."""
    base = ARMAS[clave]
    if clave not in COMPATIBLES:
        return base
    d = normalizar(clave, cfg)
    llave = (clave, tuple(sorted(d.items())))
    t = _CACHE.get(llave)
    if t is None:
        t = _CACHE[llave] = _aplicar(base, clave, d)
    return t


# ------------------------------------------------------------------ jugador y bots
ARMERIA = {}          # configuracion del jugador (la pone main desde el perfil)
MODOS = ("escaramuza", "conquista", "campana")


def config_jugador(clave):
    return ARMERIA.get(clave)


def tipo_jugador(clave):
    return tipo_modificado(clave, ARMERIA.get(clave)) if clave in COMPATIBLES else ARMAS[clave]


def _cambiar_tipo(a, tipo):
    if a.tipo is tipo:
        return
    lleno = a.cargador >= a.tipo.cargador
    total = a.cargador + a.reserva
    a.tipo = tipo
    a.cargador = min(tipo.cargador, total) if lleno else min(a.cargador, tipo.cargador)
    a.reserva = max(0, total - a.cargador)


def equipar_jugador(s):
    """Monta la configuracion de la armeria en las armas del jugador."""
    for a in s.armas:
        if a.tipo.clave in COMPATIBLES and not a.tipo.herramienta:
            _cambiar_tipo(a, tipo_jugador(a.tipo.clave))


# configuraciones de bots: unas pocas por arma (cada una es una malla)
_PRESETS = {}


def _presets(clave):
    if clave not in _PRESETS:
        rng = random.Random(hash(clave) & 0xffff)
        comp = COMPATIBLES[clave]
        lista = [{}]
        for _ in range(2):
            c = {}
            for r, accs in comp.items():
                if rng.random() < 0.45:
                    c[r] = rng.choice(accs)
            lista.append(c)
        _PRESETS[clave] = lista
    return _PRESETS[clave]


def precargar(arsenal):
    """Construye de antemano las mallas de las configuraciones de bots (conquista: los refuerzos llegan
    durante la partida y no deben trabarla construyendo mallas)."""
    from . import mallas
    from .modelos import piezas_arma
    from .roles import PRIMARIAS
    if not mallas.ACTIVO:
        return
    tabla = PRIMARIAS.get(arsenal) or PRIMARIAS["estandar"]
    claves = {k for eq in tabla.values() for k, _ in eq}
    claves |= {"subfusil", "escopeta", "pistola", "revolver", "rifle", "carabina", "cuerno", "tirador"}
    for k in sorted(claves):
        if k in COMPATIBLES:
            for c in _presets(k)[1:]:
                piezas_arma(tipo_modificado(k, c).modelo)


def variar_bot(s):
    """Accesorios al azar para un bot (60% de fabrica)."""
    for a in s.armas:
        k = a.tipo.clave
        if k in COMPATIBLES and not a.tipo.herramienta and random.random() < 0.4:
            _cambiar_tipo(a, tipo_modificado(k, random.choice(_presets(k)[1:])))


# ------------------------------------------------------------------ fichas para la armeria
def ficha(tipo):
    """Valores comparables (mas alto = mejor salvo retroceso, peso, recarga y ruido)."""
    return dict(
        dano=tipo.dano * tipo.perdigones,
        cadencia=60.0 / tipo.cadencia,
        precision=1.0 / max(tipo.dispersion, 1e-4),
        retroceso=tipo.retroceso * 1000,
        ergonomia=tipo.ergonomia,
        alcance=tipo.alcance,
        cargador=tipo.cargador,
        recarga=tipo.recarga,
        peso=tipo.peso,
        ruido=tipo.ruido,
    )


# ------------------------------------------------------------------ pantalla de la armeria
import math as _math

# (clave de ficha, etiqueta, escala, mas alto es mejor, formato)
STATS = [
    ("dano", "Daño", 150.0, True, "{:.0f}"),
    ("cadencia", "Cadencia", 1250.0, True, "{:.0f} dpm"),
    ("precision", "Precisión", None, True, "{:.0f}"),
    ("retroceso", "Retroceso", 120.0, False, "{:.0f}"),
    ("ergonomia", "Ergonomía", 100.0, True, "{:.0f}"),
    ("alcance", "Alcance", 700.0, True, "{:.0f} m"),
    ("cargador", "Cargador", 120.0, True, "{:.0f}"),
    ("recarga", "Recarga", 6.0, False, "{:.1f} s"),
    ("peso", "Peso", 14.0, False, "{:.1f} kg"),
    ("ruido", "Ruido", 140.0, False, "{:.0f} m"),
]


def _frac(clave, v, escala):
    if clave == "precision":          # escala logaritmica: 1/dispersion entre 10 y 1000
        return max(0.0, min(1.0, _math.log(max(v, 10.0) / 10.0) / _math.log(100.0)))
    return max(0.0, min(1.0, v / escala))


def datos_pantalla(clave, cfg):
    """Todo lo que dibuja la pantalla de la armeria para el arma `clave` con la configuracion `cfg`."""
    d = normalizar(clave, cfg)
    fab = defecto(clave)
    t = tipo_modificado(clave, d)
    f, f0 = ficha(t), ficha(ARMAS[clave])
    stats = []
    for k, etq, esc, alto, fmt in STATS:
        v, v0 = f[k], f0[k]
        dif = v - v0
        mejor = (dif > 0) == alto
        if abs(dif) < 1e-6 or (k != "recarga" and k != "peso" and abs(dif) < 0.5 and k != "precision"):
            txt_dif = ""
        else:
            txt_dif = ("+" if dif > 0 else "−") + fmt.split(" ")[0].format(abs(dif))
        stats.append(dict(etiqueta=etq, valor=fmt.format(v), frac=_frac(k, v, esc), frac0=_frac(k, v0, esc),
                          dif=txt_dif, mejor=mejor))
    ranuras = []
    for r in RANURAS:
        if r not in d:
            continue
        lista = COMPATIBLES[clave][r]
        acc = d[r]
        ranuras.append(dict(ranura=NOMBRE_RANURA[r], clave_ranura=r, nombre=nombre_acc(clave, acc),
                            desc=ACCESORIOS[acc]["desc"], i=lista.index(acc), n=len(lista),
                            cambiado=acc != fab[r]))
    etiquetas = []
    if t.silenciado:
        etiquetas.append("SILENCIADA")
    if t.visor:
        etiquetas.append("ÓPTICA DE AUMENTO")
    if t.bipode:
        etiquetas.append("BÍPODE")
    if t.laser:
        etiquetas.append("LÁSER")
    if t.linterna > 1.0:
        etiquetas.append("LINTERNA")
    etiquetas.append("AUTOMÁTICA" if t.auto else "SEMIAUTOMÁTICA")
    return dict(clave=clave, nombre=t.nombre, categoria=CATEGORIA.get(clave, ""), stats=stats, ranuras=ranuras,
                etiquetas=etiquetas, nueva=clave in NUEVAS, modelo=t.modelo)
