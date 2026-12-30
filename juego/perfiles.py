"""Perfiles de jugador: progreso de la campana, estadisticas, ajustes del menu y partida guardada de apocalipsis.

Cada perfil es un JSON en la carpeta perfiles/ (junto al .exe o en la raiz del proyecto). Se escribe de forma
atomica (archivo temporal + reemplazo) y se conserva una copia .bak por si el archivo principal se dana.
La variable de entorno TWW_PERFILES cambia la carpeta (la usan las pruebas para no tocar los perfiles reales).
"""
import copy
import json
import os
import re
import sys
import time

MAX_NOMBRE = 16
MAX_HISTORIAL = 12
VERSION = 1

NOMBRES_MODO = {"conquista": "Conquista", "escaramuza": "Escaramuza", "zombies": "Zombis", "campana": "Campaña",
                "apocalipsis": "Apocalipsis", "royale": "Battle royale"}
# ajustes del menu que se recuerdan por perfil
CLAVES_AJUSTES = ("modo", "militares", "narcos", "dificultad", "rol", "tickets", "veh_mil", "veh_nar", "arsenal",
                  "arma", "densidad", "dif_ap", "cabezones", "nivel", "terror", "graficos", "pbr", "relieve", "instancing", "nubes_vol", "csm", "gi", "ssr", "particulas", "bloom", "armeria", "rivales")


def _base():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def carpeta():
    return os.environ.get("TWW_PERFILES") or os.path.join(_base(), "perfiles")


RUTA_VIEJA = os.path.join(_base(), "guardado_campana.json")


def _ruta(slug):
    return os.path.join(carpeta(), slug + ".json")


def _ruta_activo():
    return os.path.join(carpeta(), "_activo.txt")


def _ahora():
    return time.strftime("%Y-%m-%d %H:%M")


def campana_vacia():
    return dict(desbloqueada=0, completadas={}, dificultad=1, alebrijes=[])


def stats_vacias():
    return dict(
        tiempo=0.0, partidas=0, victorias=0, derrotas=0, abandonos=0, abatidos=0, muertes=0, disparos=0, impactos=0,
        desmembrados=0, reanimados=0, arrestados=0, rendidos=0,
        modos={},  # modo -> dict(partidas, victorias, abatidos, tiempo)
        zombies=dict(mejor_ronda=0, mejor_mapa="", eliminados=0, eggs=0),
        campana=dict(misiones_jugadas=0, misiones_ganadas=0),
        apocalipsis=dict(partidas=0, mejor_horas=0.0, rescates=0, muertes=0, zombis=0, registrados=0,
                         calaveritas_max=0),
        historial=[],  # [fecha, modo, mapa, resultado, bajas, segundos]
    )


def perfil_nuevo(nombre):
    return dict(version=VERSION, nombre=nombre, creado=_ahora(), ultimo=_ahora(), campana=campana_vacia(),
                stats=stats_vacias(), ajustes={}, apocalipsis=None)


def _completar(d, plantilla):
    """Rellena las claves que falten (perfiles de versiones anteriores) sin tocar las existentes."""
    for k, v in plantilla.items():
        if k not in d:
            d[k] = copy.deepcopy(v)
        elif isinstance(v, dict):
            if not isinstance(d[k], dict):
                d[k] = copy.deepcopy(v)
            elif k not in ("modos", "completadas", "ajustes"):
                _completar(d[k], v)
        elif isinstance(v, list) and not isinstance(d[k], list):
            d[k] = copy.deepcopy(v)
        elif isinstance(v, (int, float)) and not isinstance(d[k], (int, float)):
            d[k] = copy.deepcopy(v)
    return d


def _normalizar(d):
    base = perfil_nuevo(d.get("nombre") or "Jugador")
    _completar(d, base)
    c = d["campana"]
    c["desbloqueada"] = int(c.get("desbloqueada", 0))
    c["dificultad"] = int(c.get("dificultad", 1))
    c["completadas"] = {str(k): int(v) for k, v in dict(c.get("completadas", {})).items()}
    c["alebrijes"] = sorted({int(a) for a in c.get("alebrijes", [])})
    return d


# ------------------------------------------------------------------ disco
def _leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def _escribir(ruta, datos):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    if os.path.exists(ruta):
        try:
            os.replace(ruta, ruta + ".bak")
        except OSError:
            pass
    os.replace(tmp, ruta)


def cargar(slug):
    for ruta in (_ruta(slug), _ruta(slug) + ".bak"):
        try:
            d = _leer(ruta)
            if isinstance(d, dict):
                d = _normalizar(d)
                d["slug"] = slug
                return d
        except (OSError, ValueError, TypeError):
            continue
    return None


def guardar(perfil):
    if not perfil or not perfil.get("slug"):
        return False
    perfil["ultimo"] = _ahora()
    datos = {k: v for k, v in perfil.items() if k != "slug"}
    try:
        _escribir(_ruta(perfil["slug"]), datos)
        return True
    except OSError:
        return False


def listar():
    """Perfiles existentes, el usado mas recientemente primero."""
    res = []
    try:
        nombres = os.listdir(carpeta())
    except OSError:
        return res
    for n in nombres:
        if n.endswith(".json") and not n.startswith("_"):
            slug = n[:-5]
            p = cargar(slug)
            if p:
                res.append(p)
    res.sort(key=lambda p: p.get("ultimo", ""), reverse=True)
    return res


def _slug(nombre):
    s = nombre.lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ü", "u"), ("ñ", "n")):
        s = s.replace(a, b)
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_") or "perfil"
    base, i = s, 2
    while os.path.exists(_ruta(s)):
        s = f"{base}_{i}"
        i += 1
    return s


def nombre_valido(nombre):
    nombre = nombre.strip()
    if not nombre:
        return "Escribe un nombre."
    if len(nombre) > MAX_NOMBRE:
        return f"Máximo {MAX_NOMBRE} caracteres."
    if any(p["nombre"].lower() == nombre.lower() for p in listar()):
        return "Ya existe un perfil con ese nombre."
    return ""


def crear(nombre):
    nombre = nombre.strip()[:MAX_NOMBRE]
    p = perfil_nuevo(nombre)
    p["slug"] = _slug(nombre)
    guardar(p)
    return p


def borrar(slug):
    for ruta in (_ruta(slug), _ruta(slug) + ".bak", _ruta(slug) + ".tmp"):
        try:
            os.remove(ruta)
        except OSError:
            pass
    if leer_activo() == slug:
        try:
            os.remove(_ruta_activo())
        except OSError:
            pass


def leer_activo():
    try:
        with open(_ruta_activo(), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def fijar_activo(slug):
    try:
        os.makedirs(carpeta(), exist_ok=True)
        with open(_ruta_activo(), "w", encoding="utf-8") as f:
            f.write(slug)
    except OSError:
        pass


def migrar():
    """Si existe el guardado viejo de la campana y aun no hay perfiles, lo convierte en el perfil 'Jugador'."""
    if not os.path.exists(RUTA_VIEJA) or listar():
        return None
    try:
        d = _leer(RUTA_VIEJA)
    except (OSError, ValueError):
        return None
    p = crear("Jugador")
    p["campana"].update(desbloqueada=int(d.get("desbloqueada", 0)), completadas=dict(d.get("completadas", {})),
                        dificultad=int(d.get("dificultad", 1)), alebrijes=sorted(set(d.get("alebrijes", []))))
    _normalizar(p)
    guardar(p)
    fijar_activo(p["slug"])
    try:
        os.replace(RUTA_VIEJA, RUTA_VIEJA + ".migrado")
    except OSError:
        pass
    return p


# ------------------------------------------------------------------ perfil en uso
ACTUAL = None             # dict del perfil activo (o None: se juega sin guardar)
_SIN_PERFIL = campana_vacia()


def usar(perfil):
    global ACTUAL
    ACTUAL = perfil
    if perfil:
        fijar_activo(perfil["slug"])


def progreso_campana():
    return copy.deepcopy(ACTUAL["campana"] if ACTUAL else _SIN_PERFIL)


def guardar_campana(prog):
    global _SIN_PERFIL
    destino = ACTUAL["campana"] if ACTUAL else _SIN_PERFIL
    destino.clear()
    destino.update(copy.deepcopy(prog))
    if ACTUAL:
        _normalizar(ACTUAL)
        guardar(ACTUAL)


def guardar_ajustes(cfg):
    if ACTUAL:
        ACTUAL["ajustes"] = {k: cfg[k] for k in CLAVES_AJUSTES if k in cfg}
        guardar(ACTUAL)


def guardar_apocalipsis(datos):
    if ACTUAL:
        ACTUAL["apocalipsis"] = datos
        return guardar(ACTUAL)
    return False


def apocalipsis_guardado():
    return ACTUAL.get("apocalipsis") if ACTUAL else None


# ------------------------------------------------------------------ estadisticas
def _contadores(pt):
    """Valores acumulativos de una partida (se registran por diferencia para no contar dos veces)."""
    st = getattr(pt, "stats", {}) or {}
    j = pt.jugador
    bajas = st.get("bajas_jugador", 0)
    if pt.modo == "zombies":
        bajas = max(bajas, getattr(j, "bajas_z", 0))
    if pt.modo == "apocalipsis":
        bajas = max(bajas, getattr(pt, "matados", 0))
    return dict(tiempo=float(getattr(pt, "t_partida", 0.0)), abatidos=int(bajas), muertes=int(st.get("muertes", 0)),
                disparos=int(st.get("disparos", 0)), impactos=int(st.get("impactos", 0)),
                desmembrados=int(st.get("desmembrados", 0)), reanimados=int(st.get("reanimados", 0)),
                arrestados=int(st.get("arrestados", 0)), rendidos=int(st.get("rendidos", 0)))


def marcar_base(pt):
    """Tras cargar una partida guardada: lo que ya traia se conto antes, solo se suma lo nuevo."""
    pt._reg_base = _contadores(pt)
    pt._reg_muebles = len(getattr(pt, "registrados", ()))
    pt._reg_kz = int(getattr(pt, "kills_total", 0))


def resultado_partida(pt):
    """'victoria', 'derrota' o '' (partida sin terminar)."""
    m = pt.modo
    if m == "campana":
        if pt.completada and not pt.fallo:
            return "victoria"
        return "derrota" if (pt.fallo or pt.terminada) else ""
    if m == "apocalipsis":
        if pt.rescate_estado == "hecho":
            return "victoria"
        return "derrota" if (pt.terminada or not pt.jugador.vivo) else ""
    if m == "zombies":
        return "derrota" if pt.terminada else ""
    if pt.estado == "victoria":
        return "victoria"
    return "derrota" if (pt.estado == "derrota" or pt.terminada) else ""


def registrar(pt, final=True):
    """Suma a las estadisticas del perfil lo ocurrido desde el ultimo registro de esta partida.
    final=True cierra la partida (cuenta como jugada); final=False solo guarda lo acumulado (apocalipsis)."""
    if ACTUAL is None or pt is None or getattr(pt, "preview", True) or getattr(pt, "_registrada", False):
        return
    s = ACTUAL["stats"]
    ahora = _contadores(pt)
    antes = getattr(pt, "_reg_base", None) or {k: 0 for k in ahora}
    delta = {k: max(0, ahora[k] - antes.get(k, 0)) for k in ahora}
    pt._reg_base = ahora
    for k, v in delta.items():
        s[k] = s.get(k, 0) + v
    m = pt.modo
    sm = s["modos"].setdefault(m, dict(partidas=0, victorias=0, abatidos=0, tiempo=0.0))
    sm["abatidos"] += delta["abatidos"]
    sm["tiempo"] += delta["tiempo"]
    if m == "apocalipsis":
        a = s["apocalipsis"]
        a["zombis"] += delta["abatidos"]
        horas = max(0.0, (pt.reloj - pt.nivel.hora[0] * 3600 - pt.nivel.hora[1] * 60) / 3600.0)
        a["mejor_horas"] = max(a["mejor_horas"], round(horas, 2))
        a["calaveritas_max"] = max(a["calaveritas_max"], int(pt.calaveritas))
        reg = len(pt.registrados)
        a["registrados"] += max(0, reg - getattr(pt, "_reg_muebles", 0))
        pt._reg_muebles = reg
    if m == "zombies":
        z = s["zombies"]
        z["eliminados"] += int(getattr(pt, "kills_total", 0)) - getattr(pt, "_reg_kz", 0)
        pt._reg_kz = int(getattr(pt, "kills_total", 0))
        rondas = max(0, getattr(pt, "ronda", 1) - 1)
        if rondas > z["mejor_ronda"]:
            z["mejor_ronda"] = rondas
            z["mejor_mapa"] = pt.nivel.nombre
    if final:
        pt._registrada = True
        res = resultado_partida(pt)
        s["partidas"] += 1
        sm["partidas"] += 1
        if res == "victoria":
            s["victorias"] += 1
            sm["victorias"] += 1
        elif res == "derrota":
            s["derrotas"] += 1
        else:
            s["abandonos"] += 1
        if m == "campana":
            s["campana"]["misiones_jugadas"] += 1
            if res == "victoria":
                s["campana"]["misiones_ganadas"] += 1
        if m == "zombies" and getattr(pt, "mision_estado", {}).get("completada"):
            s["zombies"]["eggs"] += 1
        if m == "apocalipsis":
            a = s["apocalipsis"]
            a["partidas"] += 1
            if res == "victoria":
                a["rescates"] += 1
            elif res == "derrota":
                a["muertes"] += 1
        if m == "royale" and getattr(pt, "puesto", None):
            r = s.setdefault("royale", dict(mejor_puesto=0, top5=0))
            if not r["mejor_puesto"] or pt.puesto < r["mejor_puesto"]:
                r["mejor_puesto"] = pt.puesto
            if pt.puesto <= 5:
                r["top5"] += 1
        nombre = pt.nivel.nombre
        if m == "campana":
            nombre = f"{pt.idx + 1}. {pt.m['titulo']}"
        if m == "zombies":
            det = f"ronda {max(0, getattr(pt, 'ronda', 1) - 1)}"
        elif m == "royale":
            det = f"puesto #{pt.puesto} de {pt.total_br}" if getattr(pt, "puesto", None) else "abandonada"
        elif m == "apocalipsis":
            h = max(0.0, (pt.reloj - pt.nivel.hora[0] * 3600 - pt.nivel.hora[1] * 60) / 3600.0)
            det = f"{int(h) // 24}d {int(h) % 24}h"
        else:
            det = {"victoria": "victoria", "derrota": "derrota"}.get(res, "abandonada")
        if m == "apocalipsis":
            det = ("rescatado · " if res == "victoria" else ("muerto · " if res == "derrota" else "guardada · ")) + det
        elif m == "zombies" and not res:
            det = "abandonada · " + det
        s["historial"].insert(0, [_ahora(), m, nombre, det, ahora["abatidos"], int(ahora["tiempo"])])
        del s["historial"][MAX_HISTORIAL:]
    guardar(ACTUAL)


def formato_tiempo(seg):
    seg = int(seg)
    h, r = divmod(seg, 3600)
    m = r // 60
    return f"{h} h {m:02d} min" if h else f"{m} min"
