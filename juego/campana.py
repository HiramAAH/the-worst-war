"""Modo campana: 50 misiones con fases, dialogos, progresion de experiencia y dificultad creciente.

La historia (textos, misiones, fases) vive en juego/campana_datos.py; aqui esta el motor.
"""
import dataclasses
import json
import math
import os
import sys
import random

import numpy as np
import pygame

from . import armeria, ia
from .armas import ARMAS, Arma
from .config import FOV_BASE, MILITARES, NARCOS, SENSIBILIDAD
from .efectos import TRANSPARENTE
from .mat import Rx, Ry, S, T, a_columnas, normalizar
from .modelos import (apariencia_civil, apariencia_elite, apariencia_guerrilla, apariencia_militar, apariencia_murcielago,
                      apariencia_narco, c, empaquetar, partes_pierna, partes_superiores, pieza)
from .partida import Partida
from .personaje import ALIAS, APELLIDOS, Soldado
from .vehiculos import Vehiculo

DIFICULTADES_CAMPANA = ["Fácil", "Medio", "Difícil", "Locura", "Realismo"]
DESC_DIFICULTAD = [
    "Enemigos torpes y pocos. Para disfrutar la historia.",
    "La experiencia pensada: exigente pero justa.",
    "Enemigos más certeros y numerosos.",
    "Muchos enemigos, reaccionan rápido y pegan duro.",
    "Una o dos balas te tumban. Sin margen de error.",
]
# por dificultad: (cantidad de enemigos, error de punteria (menor = mas certero), dano que recibes)
_BASE = [(0.7, 1.55, 0.55), (1.0, 1.0, 1.0), (1.22, 0.8, 1.3), (1.5, 0.62, 1.75), (1.25, 0.7, 3.3)]
RANGOS = ["Soldado", "Soldado de primera", "Cabo artillero", "Sargento", "Murciélago"]
NIVEL_EXP = ["Novato", "Soldado de línea", "Artillero", "Veterano", "Fuerzas especiales"]
RUTA_GUARDADO = os.path.join((os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "guardado_campana.json")

# claves de los puntos en los mapas que ya existian (en el orden de nivel.puntos)
CLAVES_VIEJAS = {
    "colonia": ["base", "bodega", "casa", "cancha", "taller", "abarrotes", "escuela"],
    "sierra": ["base", "rancho", "laboratorio", "torre", "plantio", "cabanas", "vado"],
    "ciudad": ["base", "bodegas", "convoy", "plaza", "mercado", "gasolinera", "estacionamiento"],
    "pueblo": ["garita", "yonke", "plaza", "iglesia", "cantina", "panteon", "arroyo"],
    "pista": ["base", "rancho", "hangares", "avioneta", "combustible", "plantio", "cerro"],
}

HORAS = {
    "dia": dict(cielo=(0.6, 0.71, 0.86), niebla_dens=0.004, sol_dir=(0.35, -0.82, -0.3), sol_color=(1.35, 1.22, 1.02),
                ambiente=(0.46, 0.46, 0.5), noche=False, vista=72.0, hora=(12, 14, 3)),
    "manana": dict(cielo=(0.66, 0.73, 0.84), niebla_dens=0.005, sol_dir=(0.62, -0.45, 0.4), sol_color=(1.25, 1.1, 0.9),
                   ambiente=(0.42, 0.44, 0.5), noche=False, vista=68.0, hora=(8, 22, 40)),
    "tarde": dict(cielo=(0.72, 0.69, 0.66), niebla_dens=0.005, sol_dir=(-0.5, -0.5, -0.6), sol_color=(1.28, 0.98, 0.74),
                  ambiente=(0.4, 0.4, 0.44), noche=False, vista=66.0, hora=(16, 41, 12)),
    "atardecer": dict(cielo=(0.6, 0.42, 0.38), niebla_dens=0.007, sol_dir=(0.75, -0.22, 0.3),
                      sol_color=(1.12, 0.6, 0.38), ambiente=(0.3, 0.27, 0.32), noche=False, vista=56.0, hora=(19, 8, 51)),
    "amanecer": dict(cielo=(0.62, 0.55, 0.56), niebla_dens=0.008, sol_dir=(-0.85, -0.25, 0.25),
                     sol_color=(1.12, 0.8, 0.6), ambiente=(0.34, 0.34, 0.4), noche=False, vista=58.0, hora=(6, 37, 2)),
    "noche": dict(cielo=(0.022, 0.027, 0.042), niebla_dens=0.02, sol_dir=(0.3, -1.0, 0.45), sol_color=(0.26, 0.3, 0.44),
                  ambiente=(0.14, 0.15, 0.21), noche=True, vista=46.0, hora=(2, 14, 33)),
    "niebla": dict(cielo=(0.55, 0.57, 0.58), niebla_dens=0.032, sol_dir=(0.3, -0.9, 0.2), sol_color=(0.62, 0.64, 0.66),
                   ambiente=(0.42, 0.43, 0.45), noche=False, vista=34.0, hora=(7, 2, 19)),
    "tormenta": dict(cielo=(0.17, 0.19, 0.22), niebla_dens=0.024, sol_dir=(0.2, -0.9, 0.3), sol_color=(0.3, 0.32, 0.37),
                     ambiente=(0.2, 0.21, 0.25), noche=True, vista=40.0, hora=(21, 47, 5)),
}


def _norm3(v):
    v = np.asarray(v, dtype="f8")
    return tuple(v / np.linalg.norm(v))


def aplicar_hora(n, hora):
    p = HORAS.get(hora)
    if not p:
        return n
    for k, v in p.items():
        setattr(n, k, _norm3(v) if k == "sol_dir" else v)
    if hora in ("noche", "tormenta"):
        n.sonido = "grillos"
    return n


# ------------------------------------------------------------------ guardado
def cargar_progreso():
    """Progreso de la campana del perfil activo (o uno vacio si se juega sin perfil)."""
    from . import perfiles
    return perfiles.progreso_campana()


# easter egg: diez alebrijes tallados por el papa de Mateo, escondidos a lo largo de la campana
MISIONES_ALEBRIJE = [3, 8, 13, 17, 22, 27, 31, 36, 42, 47]
COLORES_ALEBRIJE = [(0.95, 0.3, 0.5), (0.2, 0.7, 0.95), (1.0, 0.8, 0.1), (0.4, 0.9, 0.35), (0.95, 0.5, 0.1)]


def guardar_progreso(prog):
    from . import perfiles
    perfiles.guardar_campana(prog)


def fabrica_mapa(clave):
    from .niveles import NIVELES
    viejos = dict(zip(["colonia", "sierra", "ciudad", "pueblo", "pista"], NIVELES))
    if clave in viejos:
        return viejos[clave]
    try:
        from .mapas_campana_a import MAPAS_A
    except ImportError:
        MAPAS_A = {}
    try:
        from .mapas_campana_b import MAPAS_B
    except ImportError:
        MAPAS_B = {}
    f = MAPAS_A.get(clave) or MAPAS_B.get(clave)
    if f is None:
        # mapa aun no disponible: usa uno parecido
        return {"oaxaca": viejos["pueblo"], "cuartel": viejos["pista"], "selva": viejos["pista"],
                "barranca": viejos["sierra"], "carretera": viejos["ciudad"], "puerto": viejos["ciudad"],
                "rancho": viejos["sierra"]}.get(clave, viejos["colonia"])
    return f


# ------------------------------------------------------------------ modelos dinamicos
def _modelo_heli():
    ol, osc, vid = c(66, 74, 54), c(30, 32, 30), c(40, 60, 70)
    p = [pieza((0, 1.65, 0.2), (2.2, 2.0, 5.0), ol), pieza((0, 1.95, 2.75), (1.9, 1.25, 0.6), vid, emis=0.05),
         pieza((0, 2.2, -4.3), (0.55, 0.55, 5.0), ol), pieza((0, 3.0, -6.6), (0.15, 1.5, 0.9), ol),
         pieza((0.25, 2.9, -6.9), (0.05, 1.0, 0.18), osc), pieza((0, 2.85, 0.2), (0.3, 0.45, 0.3), osc),
         pieza((0, 0.72, 0.6), (2.0, 0.25, 3.0), osc)]
    for x in (-1.15, 1.15):
        p.append(pieza((x, 0.15, 0.2), (0.12, 0.12, 4.8), osc))
        for z in (-1.0, 1.4):
            p.append(pieza((x * 0.9, 0.45, z), (0.08, 0.6, 0.08), osc))
    p.append(pieza((1.11, 1.6, 0.6), (0.02, 1.2, 1.6), osc))     # puerta abierta
    return empaquetar(p)


def _modelo_avion():
    g = c(80, 86, 78)
    p = [pieza((0, 0, 0), (3.4, 3.2, 22), g), pieza((0, 0.6, 0), (30, 0.35, 4.0), g),
         pieza((0, 2.6, -9.5), (0.3, 4.0, 3.0), g), pieza((0, 0.4, -9.5), (10, 0.3, 2.4), g)]
    for x in (-6, -11, 6, 11):
        p.append(pieza((x, -0.2, 1.2), (1.0, 1.0, 2.6), c(50, 54, 50)))
    return empaquetar(p)


_HELI = None
_AVION = None
COLORES = {"rojo": (1.0, 0.2, 0.15), "verde": (0.4, 1.0, 0.4)}


def _mat_caja(cx, cy, cz, sx, sy, sz, yaw=0.0):
    return (T(cx, cy, cz) @ Ry(yaw) @ S(sx, sy, sz)).astype("f4")


class _ConqVacia:
    activo = False
    puntos = []
    escuadras = {MILITARES: [], NARCOS: []}
    tickets = {MILITARES: 0, NARCOS: 0}

    def actualizar(self, dt):
        pass

    def evaluar(self, dt):
        pass

    def armar_escuadras(self, *a, **k):
        pass

    def puntos_para_aparecer(self, eq):
        return []


def vestir(s, ap):
    s.ap = ap
    if ap.casco is None and ap.sombrero is None and ap.gorra is None and ap.pelo is None:
        ap.pelo = (0.1, 0.08, 0.07)   # corte de pelon
    sup = partes_superiores(ap)
    s.m_torso = empaquetar(sup["torso"])
    s.m_cabeza = empaquetar(sup["cabeza"])
    s.m_pierna = empaquetar(partes_pierna(ap))
    s._brazos = {}
    s._cache = None
    s.chaleco = ap.chaleco is not None
    s.casco = ap.casco is not None


def escalar_modelo(s, k):
    """Personaje mas pequeno (ninos)."""
    original = s.matrices

    def matrices():
        M, C = original()
        if M is None:
            return M, C
        G = (T(s.x, s.y, s.z) @ S(k, k, k) @ T(-s.x, -s.y, -s.z)).astype("f4")
        return G @ M, C
    s.matrices = matrices


# ====================================================================== partida
class PartidaCampana(Partida):
    sin_fin = True

    def __init__(self, fabrica, audio, preview=True, config=None):
        from .campana_datos import MISIONES, PERSONAJES
        cfg = dict(config or {})
        self.idx = int(cfg.get("mision", 0))
        self.m = MISIONES[self.idx]
        self.fecha_iso = "2019-01-01"
        try:
            meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                     "octubre", "noviembre", "diciembre"]
            pal = self.m["fecha"].lower().split()
            dia = int(pal[0]) if pal[0].isdigit() else 1
            mes = next(i + 1 for i, n in enumerate(meses) if n in pal)
            anio = int(pal[-1])
            self.fecha_iso = f"{anio}-{mes:02d}-{dia:02d}"
        except Exception:
            pass
        self.PERS = PERSONAJES
        self.dif = int(cfg.get("dif_campana", 1))
        self.tier = min(4, self.idx // 10)
        prog = self.idx / max(1, len(MISIONES) - 1)
        self.prog = prog
        b = _BASE[self.dif]
        self.k_cantidad = b[0] * (0.85 + 0.65 * prog)
        self.k_error = b[1] * (1.18 - 0.42 * prog)
        self.k_dano = b[2] * (1.0 + 0.3 * prog)
        self.p_chaleco = min(0.8, 0.08 + 0.55 * prog + (0.1 if self.dif >= 3 else 0.0))
        mapa = self.m["mapa"]
        hora = self.m.get("hora")
        base = fabrica_mapa(mapa)

        def fab():
            n = base()
            return aplicar_hora(n, hora) if hora else n
        cfg.setdefault("modo", "campana")
        cfg["dificultad"] = 1
        super().__init__(fab, audio, preview=preview, config=cfg)
        self.dificultad = self.k_error

    # ============================================================ puntos
    def _mapear_puntos(self):
        n = self.nivel
        self.P = {}
        viejas = CLAVES_VIEJAS.get(self.m["mapa"])
        for i, p in enumerate(n.puntos):
            clave = p.get("clave") or (viejas[i] if viejas and i < len(viejas) else f"p{i}")
            self.P[clave] = p

    def punto(self, clave):
        """(x, z, radio) de una clave del mapa; acepta tuplas (x, z)."""
        if isinstance(clave, (tuple, list)):
            return float(clave[0]), float(clave[1]), 10.0
        p = self.P.get(clave)
        if p is None:
            # clave desconocida: un punto cualquiera para no romper la mision
            p = next(iter(self.P.values())) if self.P else dict(x=self.nivel.centro[0], z=self.nivel.centro[1], radio=10)
        return float(p["x"]), float(p["z"]), float(p.get("radio", 10))

    # ============================================================ creacion
    def _crear_soldados(self):
        self._mapear_puntos()
        m = self.m
        self.tags = {}
        self.civiles = {}
        ini = m.get("inicio", "base")
        if isinstance(ini, dict):
            clave_ini = ini.get("en", "base")
        else:
            clave_ini = ini
        x0, z0, r0 = self.punto(clave_ini)
        hacia = m.get("mirar")
        if hacia:
            hx, hz, _ = self.punto(hacia)
        else:
            hx, hz = self.nivel.centro
        yaw = math.atan2(hx - x0, hz - z0)
        # jugador
        j = Soldado(MILITARES, x0, z0, yaw, self.PERS["mateo"][0], "fusilero", "militar")
        j.y = self.fis.altura(x0, z0)
        j.ia = ia.EstadoIA("militar", x0, z0, yaw)
        j.heroe = False
        self._equipar_jugador(j)
        self.militares.append(j)
        # aliados con nombre (heroes de la historia) y genericos
        al = m.get("aliados", {})
        claves = list(al.get("nombres", []))
        n_gen = int(al.get("n", 0))
        estilo = al.get("estilo", "murcielago" if self.tier >= 4 else "militar")
        apellidos = random.sample(APELLIDOS, len(APELLIDOS))
        for i in range(len(claves) + n_gen):
            x, z = self._libre_cerca(x0, z0, 4.0 + i * 0.4)
            if i < len(claves):
                nombre = self.PERS[claves[i]][0]
                clase = self.PERS[claves[i]][2] if len(self.PERS[claves[i]]) > 2 else "fusilero"
            else:
                nombre = ("Sdo. " if self.tier < 4 else "Sgto. ") + apellidos[i % len(apellidos)]
                clase = ["fusilero", "medico", "fusilero", "granadero", "fusilero", "medico", "comandante"][i % 7]
            s = Soldado(MILITARES, x, z, yaw, nombre, clase, "militar", mult_reserva=3)
            if estilo == "murcielago":
                vestir(s, apariencia_murcielago(clase))
                if s.armas and s.armas[0].tipo.clave in ("rifle", "cuerno"):
                    s.armas[0] = Arma(ARMAS["carabina"], 3)
            s.y = self.fis.altura(x, z)
            s.ia = ia.EstadoIA("militar", x, z, yaw)
            s.heroe = i < len(claves)
            if s.heroe:
                s.clave_pers = claves[i]
            self.militares.append(s)
        self.soldados = list(self.militares)
        # civiles con nombre (familia, gente del pueblo)
        for cv in m.get("civiles", []):
            self._crear_civil(cv)
        # enemigos iniciales de la mision
        for g in m.get("grupos", []):
            self.generar_grupo(g)

    def _equipar_jugador(self, j):
        t = self.tier
        m = self.m
        armas = m.get("armas") or [["rifle", "pistola"], ["rifle", "pistola"], ["carabina", "pistola"],
                                   ["carabina", "escopeta", "pistola"], ["carabina", "subfusil", "pistola"]][t]
        k_disp = [1.35, 1.18, 1.05, 0.93, 0.82][t]
        k_rec = [1.3, 1.15, 1.0, 0.9, 0.8][t]
        j.armas = []
        for clave in armas:
            tipo = armeria.tipo_jugador(clave)        # con los accesorios de la armeria
            if not tipo.herramienta:
                tipo = dataclasses.replace(tipo, dispersion=tipo.dispersion * k_disp, retroceso=tipo.retroceso * k_disp)
            a = Arma(tipo, 2)
            a.mult_recarga = k_rec
            j.armas.append(a)
        j.idx_arma = 0
        j.frag = m.get("frag", [1, 2, 3, 3, 4][t])
        j.gas = m.get("gas", [0, 1, 1, 2, 2][t])
        j.vendas = [2, 3, 3, 4, 4][t]
        if t >= 4:
            vestir(j, apariencia_murcielago("fusilero"))
        else:
            ap = j.ap
            if t == 0:
                ap.chaleco = None
                ap.casco = ap.casco if m.get("casco", True) else None
            vestir(j, ap)

    def _crear_civil(self, cv):
        x, z, r = self.punto(cv.get("en", "base"))
        n = int(cv.get("n", 1))
        for k in range(n):
            px, pz = (x, z) if (k == 0 and cv.get("exacto", True)) else self._libre_cerca(x, z, max(3.0, r * 0.6))
            if k == 0 and cv.get("exacto", True):
                px, pz = self._libre_cerca(x, z, 1.5)
            clave = cv.get("clave")
            nombre = self.PERS[clave][0] if clave in self.PERS else cv.get("nombre", "Vecino")
            s = Soldado(MILITARES, px, pz, random.uniform(0, 6.28), nombre, "civil", "militar")
            if cv.get("estilo") == "militar":
                vestir(s, apariencia_militar("comandante"))
            else:
                vestir(s, apariencia_civil(cv.get("estilo", "hombre")))
            s.armas = [Arma(ARMAS["manos"])]
            s.idx_arma = 0
            s.frag = s.gas = 0
            s.pose = "manos"
            s.y = self.fis.altura(px, pz)
            s.ia = ia.EstadoIA("militar", px, pz, s.yaw)
            s.control = self._ia_civil
            s.casa = (px, pz)
            s.heroe = bool(clave)
            s.tag = cv.get("tag", "civiles")
            s.en_convoy = bool(cv.get("convoy"))
            if cv.get("escala"):
                escalar_modelo(s, cv["escala"])
            if clave:
                self.civiles[clave] = s
            self.tags.setdefault(s.tag, []).append(s)
            self.militares.append(s)
            self.soldados.append(s)

    # ------------------------------------------------------------ enemigos
    def generar_grupo(self, g, escalar=True):
        fac = g.get("fac", "cartel")
        n = g.get("n", 4)
        if escalar and not g.get("fijo"):
            n = max(1, int(round(n * self.k_cantidad)))
        vivos = sum(1 for s in self.narcos if s.vivo)
        n = max(0 if vivos > 70 else 1, min(n, 75 - vivos))
        x, z, r = self.punto(g.get("en", "base"))
        radio = g.get("radio", max(6.0, r * 0.8))
        rol = g.get("rol", "guardian")
        tag = g.get("tag", "enemigos")
        lista = self.tags.setdefault(tag, [])
        creados = []
        for i in range(n):
            px, pz = self._libre_cerca(x, z, radio)
            s = self._crear_enemigo(fac, px, pz, rol, i)
            s.tag = tag
            if rol in ("cazador", "rondador") or g.get("alerta"):
                s.ia.alerta = 1.0 if g.get("alerta", rol == "cazador") else 0.0
            lista.append(s)
            creados.append(s)
        capo = g.get("capo")
        if capo:
            px, pz = self._libre_cerca(x, z, 2.0)
            s = self._crear_enemigo(fac, px, pz, "guardian", 0, capo=capo)
            s.tag = tag
            lista.append(s)
            creados.append(s)
            self.tags.setdefault("capo", []).append(s)
        reh = g.get("rehenes")
        if reh:
            for k in range(int(reh.get("n", 1))):
                px, pz = self._libre_cerca(x, z, 3.0)
                self._crear_rehen(px, pz, reh, k)
        return creados

    def _crear_enemigo(self, fac, x, z, rol, i, capo=None):
        yaw = random.uniform(0, 6.28)
        especial = random.random()
        clase = "fusilero"
        if especial < 0.06 + 0.1 * self.prog:
            clase = "granadero"
        elif especial < 0.14 + 0.1 * self.prog:
            clase = "medico"
        if capo:
            clase = "comandante"
        nombre = capo["nombre"] if capo else {"ejlnz": "Insurgente", "gavilla": "Gavillero"}.get(fac, random.choice(ALIAS))
        s = Soldado(NARCOS, x, z, yaw, nombre, clase, rol, mult_reserva=3)
        if fac == "ejlnz":
            vestir(s, apariencia_guerrilla(clase))
            s.armas[0] = Arma(ARMAS[random.choice(["carabina", "rifle", "escopeta", "cuerno", "rifle"])], 3)
        elif fac == "gavilla":
            ap = apariencia_narco(clase)
            ap.sombrero = ap.sombrero or (random.choice([c(205, 185, 130), c(60, 45, 35)]) if random.random() < 0.5 else None)
            if ap.sombrero is not None:
                ap.gorra = None
            vestir(s, ap)
            if s.armas[0].tipo.clave not in ("lanzagranadas", "lanzacohetes"):
                s.armas[0] = Arma(ARMAS[random.choice(["cuerno", "escopeta", "cuerno", "rifle"])], 3)
        elif fac == "elite":
            vestir(s, apariencia_elite())
            if s.armas[0].tipo.clave not in ("lanzagranadas", "lanzacohetes"):
                s.armas[0] = Arma(ARMAS[random.choice(["rifle", "carabina", "ametralladora", "rifle"])], 3)
        if capo:
            ap = apariencia_narco("comandante")
            if capo.get("sombrero"):
                ap.sombrero = c(*capo["sombrero"])
            vestir(s, ap)
            s.vida = 160.0
            s.capo = True
            s.huida = capo.get("huida")
            s.vivo_requerido = capo.get("vivo", True)
        elif fac != "ejlnz" and random.random() < self.p_chaleco and s.ap.chaleco is None:
            ap = s.ap
            ap.chaleco = random.choice([c(30, 30, 32), c(64, 58, 44)])
            vestir(s, ap)
        s.y = self.fis.altura(x, z)
        s.ia = ia.EstadoIA(rol, x, z, yaw)
        self.narcos.append(s)
        self.soldados.append(s)
        return s

    def _crear_rehen(self, x, z, reh, k):
        nombres = reh.get("nombres") or []
        nombre = nombres[k] if k < len(nombres) else reh.get("nombre", "Rehén")
        if nombre in self.PERS:
            nombre = self.PERS[nombre][0]
        s = Soldado(MILITARES, x, z, random.uniform(0, 6.28), nombre, "civil", "militar")
        if reh.get("estilo") == "soldado":
            vestir(s, apariencia_murcielago() if reh.get("murcielago") else s.ap)
        else:
            vestir(s, apariencia_civil(reh.get("estilo", "hombre")))
        s.armas = [Arma(ARMAS["manos"])]
        s.idx_arma = 0
        s.frag = s.gas = 0
        s.pose = "atado"
        s.rendido = True
        s.agachado = True
        s.rehen = True
        s.libre = False
        s.y = self.fis.altura(x, z)
        s.ia = ia.EstadoIA("militar", x, z, s.yaw)
        s.control = self._ia_rehen
        s.tag = "rehenes"
        s.vida = 90.0
        self.tags.setdefault("rehenes", []).append(s)
        self.militares.append(s)
        self.soldados.append(s)
        return s

    def _crear_diana(self, x, z, yaw):
        s = Soldado(NARCOS, x, z, yaw, "Blanco", "fusilero", "guardian")
        ap = apariencia_civil("hombre")
        ap.camisa = c(150, 110, 70)
        ap.pantalon = c(120, 88, 56)
        ap.piel = c(200, 170, 120)
        ap.pelo = c(150, 110, 70)
        ap.sombrero = None
        ap.botas = c(90, 70, 50)
        vestir(s, ap)
        s.armas = [Arma(ARMAS["manos"])]
        s.idx_arma = 0
        s.pose = "manos"
        s.diana = True
        s.y = self.fis.altura(x, z)
        s.ia = ia.EstadoIA("guardian", x, z, yaw)
        s.control = self._ia_quieto
        s.tag = "dianas"
        s.frag = 0
        self.tags.setdefault("dianas", []).append(s)
        self.narcos.append(s)
        self.soldados.append(s)
        return s

    # ============================================================ inicio de la mision
    def _poner_alebrije(self):
        self.alebrije = None
        if self.idx not in MISIONES_ALEBRIJE or self.idx in cargar_progreso().get("alebrijes", []):
            return
        rnd = random.Random(self.idx * 977)
        claves = sorted(self.P)
        j = self.jugador
        for _ in range(30):
            x, z, r = self.punto(rnd.choice(claves))
            a = rnd.uniform(0, 6.28)
            px, pz = self._libre_cerca(x + math.cos(a) * r * 0.8, z + math.sin(a) * r * 0.8, 6.0)
            if math.hypot(px - j.x, pz - j.z) > 20:
                self.alebrije = dict(x=px, z=pz, y=self.fis.altura(px, pz) + 0.35, k=MISIONES_ALEBRIJE.index(self.idx))
                return

    def _tomar_alebrije(self):
        prog = cargar_progreso()
        al = set(prog.get("alebrijes", []))
        al.add(self.idx)
        prog["alebrijes"] = sorted(al)
        guardar_progreso(prog)
        self.alebrije = None
        n = len(al)
        self.audio.reproducir("caja", None, 0.9)
        frases = ["Un alebrije... como los que tallaba mi papá en el corredor.",
                  "Otro alebrije. ¿Quién los anda dejando por aquí?",
                  "Mi papá decía que los alebrijes cuidan a los que andan lejos de casa.",
                  "Este tiene alas de murciélago. Qué cosas."]
        self.subs.append(["Mateo", frases[min(n - 1, 3)] if n < 10 else "Los diez. Papá, ya los junté todos.",
                          (230, 220, 160), 5.0])
        self.anunciar(f"ALEBRIJE {n}/10" + (" · ¡LOS JUNTASTE TODOS!" if n >= 10 else ""), 4.0)
        if n >= 10:
            self.audio.reproducir("cancion", None, 0.8)

    def _iniciar_guerra(self):
        self.modo = "campana"
        self.tam = {MILITARES: len(self.militares), NARCOS: len(self.narcos)}
        self.conq = _ConqVacia()
        self.vehiculos = []
        self.despliegue_sel = 0
        self.t_despliegue = 0.0
        self.convoy = None
        self.fase_i = -1
        self.fase = None
        self.fase_t = 0.0
        self.fase_estado = {}
        self.cola_dlg = []
        self.t_dlg = 0.0
        self.dlg_actual = None
        self.marcas = []
        self.objetivo_txt = ""
        self.progreso_txt = ""
        self.fallo = ""
        self.t_fallo = 0.0
        self.completada = False
        self.helis = []          # dict(x, z, y, yaw, t, modo)
        self.avion = None
        self.items = {}          # clave -> dict(tipo, x, y, z, hecho)
        self.cargas = []         # [x, y, z, t]
        self.t_explotar = -1.0
        self.accion_c = None
        self.t_rayo = random.uniform(8, 20)
        self.t_lluvia = 0.0
        self._prompt_c = ""
        m = self.m
        if m.get("convoy"):
            self._crear_convoy(m["convoy"])

    def comenzar(self):
        self._poner_alebrije()
        self.preview = False
        self.orden = "seguir"
        self.audio.ambiente(self.nivel.sonido, 0.3)
        self.audio.reproducir("radio", None, 0.8)
        m = self.m
        self.anunciar(f"MISIÓN {self.idx + 1} · {m['titulo'].upper()}", 4.0)
        ini = m.get("inicio")
        if isinstance(ini, dict) and ini.get("tipo") == "paracaidas":
            self._iniciar_salto(ini)
        elif isinstance(ini, dict) and ini.get("tipo") == "helicoptero":
            x, z, _ = self.punto(ini.get("en", "base"))
            self.helis.append(dict(x=x + 6, z=z + 6, y=0.0, yaw=self.jugador.yaw, t=0.0, modo="sale"))
        if self.convoy is not None:
            self._abordar_convoy()
        self._siguiente_fase()

    # ============================================================ dialogos
    def dialogo(self, lineas):
        for ln in lineas or []:
            if isinstance(ln, str):
                ln = ("radio", ln)
            self.cola_dlg.append(ln)

    def _dialogos(self, dt):
        self.t_dlg -= dt
        if self.t_dlg > 0 or not self.cola_dlg:
            if self.t_dlg <= 0:
                self.dlg_actual = None
            return
        quien, texto = self.cola_dlg.pop(0)[:2]
        p = self.PERS.get(quien, (quien, (220, 220, 210)))
        nombre, col = p[0], p[1]
        dur = 2.2 + len(texto) * 0.055
        self.t_dlg = dur
        self.dlg_actual = (nombre, texto, col)
        self.subs.append([nombre, texto, tuple(col), dur])
        self.subs = self.subs[-3:]
        if quien in ("radio", "piloto", "centauro") or self.PERS.get(quien, (0, 0, ""))[2:3] == ("radio",):
            self.audio.reproducir("radio", None, 0.6)

    def dialogo_pendiente(self):
        return bool(self.cola_dlg) or self.t_dlg > 0.4

    def decir(self, s, texto, forzar=False):
        # durante un dialogo de la historia los gritos de combate no tapan los subtitulos
        if self.dialogo_pendiente() and not forzar:
            return
        super().decir(s, texto, forzar)

    # ============================================================ fases
    def _siguiente_fase(self):
        fases = self.m["fases"]
        if self.fase is not None:
            self.dialogo(self.fase.get("fin_dlg"))
        self.fase_i += 1
        self.fase_t = 0.0
        self.fase_estado = {}
        self.marcas = []
        if self.fase_i >= len(fases):
            self.fase = None
            self._victoria()
            return
        f = self.fase = fases[self.fase_i]
        self.objetivo_txt = f.get("texto", "")
        self.dialogo(f.get("dlg"))
        for g in f.get("spawn", []):
            self.generar_grupo(g)
        for cv in f.get("civiles", []):
            self._crear_civil(cv)
        tipo = f["tipo"]
        if tipo in ("recoger",):
            for k in f["claves"]:
                x, z, _ = self.punto(k)
                self.items[k] = dict(tipo=f.get("objeto", "documentos"), x=x, z=z, y=self.fis.altura(x, z) + 0.85,
                                     hecho=False)
        elif tipo == "destruir":
            self.fase_estado["puestas"] = set()
        elif tipo == "tiro":
            self._poner_dianas(f)
        elif tipo == "extraer":
            x, z, _ = self.punto(f["en"])
            if f.get("heli", True):
                self.helis.append(dict(x=x, z=z, y=60.0, yaw=random.uniform(0, 6.28), t=0.0, modo="llega"))
        elif tipo == "defender":
            self.fase_estado["t_ola"] = 3.0
        elif tipo == "pista":
            self.fase_estado["k"] = 0

    def _poner_dianas(self, f):
        camp = self.nivel.campana or {}
        lista = list(camp.get(f.get("lista", "dianas"), []))
        if not lista:
            x, z, r = self.punto(f.get("en", "base"))
            jx, jz = self.jugador.x, self.jugador.z
            for _ in range(f.get("n", 8)):
                px, pz = self._libre_cerca(x, z, r)
                lista.append((px, pz, math.atan2(jx - px, jz - pz)))
        random.shuffle(lista)
        for x, z, yaw in lista[:f.get("n", len(lista))]:
            self._crear_diana(x, z, yaw)

    def _vivos_tag(self, tags):
        res = []
        for t in tags:
            res += [s for s in self.tags.get(t, []) if s.vivo and not s.rendido and not s.arrestado and not s.derribado]
        return res

    def _actualizar_fase(self, dt):
        f = self.fase
        if f is None:
            return
        self.fase_t += dt
        j = self.jugador
        tipo = f["tipo"]
        hecho = False
        self.progreso_txt = ""
        self.marcas = []
        limite = f.get("limite")
        if limite:
            resta = limite - self.fase_t
            self.progreso_txt = f"Tiempo {int(max(0, resta)) // 60}:{int(max(0, resta)) % 60:02d}"
            if resta <= 0:
                self.fallar(f.get("fallo_tiempo", "Se acabó el tiempo."))
                return
        if tipo == "dialogo":
            hecho = not self.dialogo_pendiente() and self.fase_t > 0.5
        elif tipo == "esperar":
            hecho = self.fase_t >= f.get("t", 5)
        elif tipo == "ir":
            x, z, r = self.punto(f["en"])
            radio = f.get("radio", max(4.0, min(r * 0.6, 9.0)))
            self.marcas.append(((x, self.fis.altura(x, z) + 1.5, z), f.get("marca", "IR")))
            hecho = math.hypot(j.x - x, j.z - z) < radio and (not f.get("esperar_dlg") or not self.dialogo_pendiente())
        elif tipo == "eliminar":
            tags = f.get("tags") or [f.get("tag", "enemigos")]
            vivos = self._vivos_tag(tags)
            total = sum(len(self.tags.get(t, [])) for t in tags)
            self.progreso_txt = f"Hostiles restantes: {len(vivos)}"
            if vivos and (len(vivos) <= 3 or self.fase_t > 150):
                for s in vivos[:6]:
                    self.marcas.append(((s.x, s.y + 2.2, s.z), "HOSTIL"))
            hecho = (not vivos and self.fase_t > 1.0) or (total and len(vivos) <= total * (1 - f.get("minimo", 1.0)))
        elif tipo == "defender":
            x, z, r = self.punto(f["en"])
            resta = f.get("tiempo", 90) - self.fase_t
            self.progreso_txt = f"Resiste: {int(max(0, resta)) // 60}:{int(max(0, resta)) % 60:02d}"
            self.marcas.append(((x, self.fis.altura(x, z) + 1.5, z), "DEFENDER"))
            ol = f.get("oleadas")
            if ol:
                self.fase_estado["t_ola"] -= dt
                if self.fase_estado["t_ola"] <= 0 and resta > 8:
                    self.fase_estado["t_ola"] = ol.get("cada", 25)
                    desde = random.choice(ol.get("desde", ["base"]))
                    self.generar_grupo(dict(n=ol.get("n", 4), en=desde, rol="cazador", fac=ol.get("fac", "cartel"),
                                            tag=f.get("tag", "oleada"), alerta=True))
            if f.get("proteger"):
                vivos = [s for s in self.tags.get(f["proteger"], []) if s.vivo]
                if not vivos:
                    self.fallar(f.get("fallo", "No pudiste protegerlos."))
                    return
            hecho = resta <= 0
        elif tipo == "capturar":
            capos = self.tags.get("capo", [])
            capo = capos[-1] if capos else None
            if capo is None:
                hecho = True
            else:
                if capo.arrestado:
                    hecho = True
                elif not capo.vivo:
                    if getattr(capo, "vivo_requerido", True):
                        self.fallar(f"{capo.nombre} murió. Lo necesitábamos vivo.")
                        return
                    hecho = True
                else:
                    txt = "ESPOSAR" if (capo.derribado or capo.rendido) else capo.nombre.upper()
                    self.marcas.append(((capo.x, capo.y + 2.3, capo.z), txt))
                    self.progreso_txt = "Derríbalo (piernas) o haz que se rinda, luego espósalo [E]"
                    if getattr(capo, "control", None) == self._ia_huida:
                        resta = max(0, self.T_ESCAPE - getattr(capo, "t_huida", 0.0))
                        self.progreso_txt = f"¡Está huyendo! Escapa en {int(resta)} s   ·   " + self.progreso_txt
        elif tipo == "rescatar":
            rehs = [s for s in self.tags.get("rehenes", [])]
            libres = [s for s in rehs if getattr(s, "libre", False)]
            for s in rehs:
                if s.vivo and not s.libre:
                    self.marcas.append(((s.x, s.y + 1.6, s.z), "REHÉN"))
            self.progreso_txt = f"Liberados {len(libres)}/{len(rehs)}"
            hecho = rehs and len(libres) == len(rehs)
        elif tipo == "extraer":
            x, z, r = self.punto(f["en"])
            self.marcas.append(((x, self.fis.altura(x, z) + 1.5, z), "EXTRACCIÓN"))
            rehs = [s for s in self.tags.get("rehenes", []) if s.vivo and getattr(s, "libre", False)]
            lejos = [s for s in rehs if math.hypot(s.x - x, s.z - z) > 14]
            if rehs:
                self.progreso_txt = f"Rehenes en la zona: {len(rehs) - len(lejos)}/{len(rehs)}"
            heli_ok = all(h["modo"] != "llega" for h in self.helis) if f.get("heli", True) else True
            hecho = math.hypot(j.x - x, j.z - z) < 9 and not lejos and heli_ok
            if hecho and f.get("heli", True):
                for h in self.helis:
                    h["modo"] = "sale"
                    h["t"] = 0.0
        elif tipo == "destruir":
            puestas = self.fase_estado["puestas"]
            claves = f["claves"]
            for k in claves:
                if k not in puestas:
                    x, z, _ = self.punto(k)
                    self.marcas.append(((x, self.fis.altura(x, z) + 1.5, z), "COLOCAR CARGA"))
            self.progreso_txt = f"Cargas colocadas {len(puestas)}/{len(claves)}"
            if len(puestas) == len(claves) and self.t_explotar < 0 and not self.fase_estado.get("boom"):
                self.t_explotar = f.get("mecha", 10.0)
                self.fase_estado["boom"] = True
                self.anunciar(f"¡CARGAS LISTAS! ¡ALÉJATE! ({int(self.t_explotar)} s)", 3.0)
                self.dialogo([("mateo", "¡Cargas puestas! ¡Todos fuera, ya!")])
            if self.fase_estado.get("boom"):
                if self.t_explotar >= 0:
                    self.progreso_txt = f"Detonación en {self.t_explotar:.0f} s"
                hecho = self.t_explotar < 0 and self.fase_estado.get("exploto")
        elif tipo == "recoger":
            pend = [k for k in f["claves"] if not self.items.get(k, {}).get("hecho")]
            for k in pend:
                it = self.items[k]
                self.marcas.append(((it["x"], it["y"] + 0.8, it["z"]), f.get("marca", "INTELIGENCIA")))
            self.progreso_txt = f"Recuperado {len(f['claves']) - len(pend)}/{len(f['claves'])}"
            hecho = not pend
        elif tipo == "hablar":
            s = self.civiles.get(f["con"])
            if s is None or not s.vivo:
                hecho = True
            else:
                if not self.fase_estado.get("hablo"):
                    self.marcas.append(((s.x, s.y + 2.1, s.z), s.nombre.upper()))
                hecho = self.fase_estado.get("hablo") and not self.dialogo_pendiente()
        elif tipo == "tiro":
            vivas = [s for s in self.tags.get("dianas", []) if s.vivo]
            total = len(self.tags.get("dianas", []))
            self.progreso_txt = f"Blancos {total - len(vivas)}/{total}" + (f"   ·   {self.progreso_txt}" if limite else "")
            if len(vivas) <= 4:
                for s in vivas:
                    self.marcas.append(((s.x, s.y + 2.0, s.z), "BLANCO"))
            hecho = not vivas
        elif tipo == "pista":
            pts = (self.nivel.campana or {}).get("obstaculos") or [self.punto(k)[:2] for k in f.get("claves", [])]
            k = self.fase_estado["k"]
            if k < len(pts):
                x, z = pts[k]
                self.marcas.append(((x, self.fis.altura(x, z) + 1.5, z), f"PUESTO {k + 1}"))
                if math.hypot(j.x - x, j.z - z) < 3.0:
                    self.fase_estado["k"] = k + 1
                    self.audio.reproducir("pin", None, 0.6)
            self.progreso_txt = f"Puestos {self.fase_estado['k']}/{len(pts)}" + (f"   ·   {self.progreso_txt}" if limite else "")
            hecho = self.fase_estado["k"] >= len(pts)
        elif tipo == "convoy":
            hecho = self._fase_convoy(dt)
            if hecho and self.convoy is not None and not f.get("quedarse"):
                sig = self.m["fases"][self.fase_i + 1]["tipo"] if self.fase_i + 1 < len(self.m["fases"]) else None
                for v in self.convoy["vs"]:
                    v.acel, v.giro, v.freno = 0.0, 0.0, True
                if sig != "convoy":
                    # al llegar, todos abajo
                    for s in list(self.soldados):
                        if s.vivo and s.vehiculo is not None and s.vehiculo in self.convoy["vs"]:
                            self.bajar(s, forzado=True)
                            if getattr(s, "control", None) == self._ia_pasajero:
                                s.control = self._ia_civil if s.clase == "civil" else None
                    if self.tercera != getattr(self, "_tercera_previa", self.tercera):
                        self.tercera = self._tercera_previa
                    self.anunciar("¡TODOS ABAJO!", 1.5)
        elif tipo == "paracaidas":
            x, z, r = self.punto(f.get("en", "lz"))
            self.marcas.append(((x, self.fis.altura(x, z) + 1.0, z), "ZONA DE ATERRIZAJE"))
            caida = getattr(j, "caida", None)
            if caida is not None:
                alt = j.y - self.fis.altura(j.x, j.z)
                self.progreso_txt = f"Altitud {int(alt)} m" + ("" if caida["abierto"] else "   ·   [Espacio] abrir paracaídas")
            hecho = caida is None and self.fase_t > 1.0
            if hecho and math.hypot(j.x - x, j.z - z) > max(40.0, r * 3):
                self.anunciar("ATERRIZASTE LEJOS DE LA ZONA", 2.5)
        # condiciones de proteccion generales
        if f.get("proteger") and tipo != "defender":
            if not any(s.vivo for s in self.tags.get(f["proteger"], [])):
                self.fallar(f.get("fallo", "No pudiste protegerlos."))
                return
        if f.get("min_dlg") and self.dialogo_pendiente():
            hecho = False
        if hecho:
            self._siguiente_fase()

    # ============================================================ fallos y victoria
    def fallar(self, motivo):
        if self.fallo or self.completada:
            return
        self.fallo = motivo
        self.estado = "derrota"
        self.t_estado = 0.0
        self.audio.reproducir("radio", None, 0.8)
        self.anunciar("MISIÓN FALLIDA", 5.0)

    def _victoria(self):
        self.completada = True
        self.estado = "victoria"
        self.t_estado = -4.0 if self.cola_dlg else 0.0
        self.audio.reproducir("radio", None, 0.8)
        self.anunciar("MISIÓN CUMPLIDA", 5.0)

    def _fin_zombies(self, dt):
        """Gancho de Partida (sin_fin): fin de la mision."""
        if self.estado in ("victoria", "derrota"):
            self.t_estado += dt
            if self.t_estado > 4.0 and (self.estado == "derrota" or not self.dialogo_pendiente()):
                self.terminada = True
            return
        j = self.jugador
        if not j.vivo:
            self.fallar("Caíste en combate. Mateo no volverá a casa.")
        for s in self.tags.get("rehenes", []):
            if not s.vivo:
                self.fallar(f"{s.nombre} murió.")
                return
        for clave, s in self.civiles.items():
            if not s.vivo and self.m.get("proteger_familia"):
                self.fallar(f"{s.nombre} murió.")
                return

    def _transferir(self):
        # en la campana no hay relevo: si Mateo cae, se acaba
        self.fallar("Caíste en combate. Mateo no volverá a casa.")

    # ============================================================ dano
    def herir(self, v, dano, atacante, zona, punto, d, arma=None, dist=0.0, origen=None):
        if getattr(v, "diana", False):
            if v.vivo:
                v.vivo = False
                v.t_muerte = 0.0
                v.caida_dir = 1
                self.part.emitir(punto, 10, vel=np.asarray(d) * 2 + (0, 1, 0), disp=1.2, tam=(0.03, 0.08),
                                 color=(0.6, 0.45, 0.28), vida=(0.4, 1.0), grav=9.8, suelo=v.y + 0.01)
                self.audio.reproducir("impacto", punto, vol=0.8, alcance=30)
                if atacante is not None and atacante.es_jugador:
                    self.stats["impactos"] += 1
            return
        if v.es_jugador:
            dano *= self.k_dano
        elif v.equipo == MILITARES and getattr(v, "rehen", False):
            dano *= 0.6
        if getattr(v, "capo", False) and zona == "cabeza":
            dano *= 0.3
            zona = "torso"
        rehen = getattr(v, "rehen", False)
        protegido = ((getattr(v, "heroe", False) and v.clase != "civil") or rehen
                     or (getattr(v, "capo", False) and getattr(v, "vivo_requerido", True)))
        if protegido and zona == "explosion":
            dano *= 0.5
        if protegido and v.vivo and not v.derribado and v.vida - dano * 1.2 <= 0:
            # heroes de la historia y capos caen heridos en vez de morir
            super().herir(v, min(dano, max(0.0, v.vida - 1)), atacante, zona, punto, d, arma, dist, origen)
            if v.vivo and not v.derribado:
                self.derribar(v, atacante, np.asarray(d, dtype="f8"))
            return
        if protegido and v.derribado:
            return
        super().herir(v, dano, atacante, zona, punto, d, arma, dist, origen)

    def derribar(self, v, atacante, d):
        super().derribar(v, atacante, d)
        if getattr(v, "heroe", False) or getattr(v, "capo", False) or getattr(v, "rehen", False):
            v.t_desangre = 9999.0
            v.t_auto = 22.0 if not getattr(v, "capo", False) else 0.0
            if getattr(v, "capo", False):
                v.control = None
                self.dialogo([("mateo", f"¡{v.nombre} está en el suelo! ¡Voy por él!")])

    def matar(self, v, atacante, zona, d, arma=None, dist=0.0, origen=None):
        if getattr(v, "diana", False):
            return
        super().matar(v, atacante, zona, d, arma, dist, origen)

    # ============================================================ IA especial
    def _ia_quieto(self, b, dt):
        ia.orientar(b, b.ia.yaw_guardia, 0.0, dt, 2)
        b.mover(self.fis, 0, 0, dt, 0)

    def _ia_civil(self, b, dt):
        j = self.jugador
        amenaza = any(s.activo and (s.x - b.x) ** 2 + (s.z - b.z) ** 2 < 900 for s in self.narcos
                      if not getattr(s, "diana", False))
        if amenaza and getattr(b, "huye_a", None) is None:
            refugios = [p for k, p in self.P.items()]
            if refugios:
                p = random.choice(refugios)
                b.huye_a = (p["x"], p["z"])
        if amenaza and b.huye_a:
            b.agachado = False
            if ia._ir_a(b, self, b.huye_a, dt, 3.6, umbral=3.0):
                b.huye_a = None
                b.agachado = True
            return
        d = math.hypot(j.x - b.x, j.z - b.z)
        if d < 6:
            ia.orientar(b, math.atan2(j.x - b.x, j.z - b.z), 0.0, dt, 3)
        seguir = getattr(b, "seguir", None)
        if seguir is not None and d > 3.5:
            ia._ir_a(b, self, (j.x, j.z), dt, 3.2 if d > 8 else 2.0, umbral=2.5)
            return
        b.mover(self.fis, 0, 0, dt, 0)

    def _ia_rehen(self, b, dt):
        if not b.libre:
            b.mover(self.fis, 0, 0, dt, 0)
            return
        j = self.jugador
        d = math.hypot(j.x - b.x, j.z - b.z)
        b.agachado = j.agachado
        if d > 3.0:
            ia._ir_a(b, self, (j.x, j.z), dt, 4.0 if d > 9 else 2.6, umbral=2.4)
        else:
            ia.orientar(b, math.atan2(j.x - b.x, j.z - b.z), 0.0, dt, 3)
            b.mover(self.fis, 0, 0, dt, 0)

    def _ia_huida(self, b, dt):
        if b.rendido or b.arrestado:
            ia._rendido(b, self, dt)
            return
        x, z, _ = self.punto(b.huida)
        b.t_huida = getattr(b, "t_huida", 0.0) + dt
        if ia._ir_a(b, self, (x, z), dt, 3.4, umbral=3.5):
            # llego a su salida: espera el transporte; todavia se le puede atrapar
            b.agachado = True
            if b.t_huida >= self.T_ESCAPE:
                self.fallar(f"{b.nombre} escapó.")

    T_ESCAPE = 45.0

    def _capos(self, dt):
        for b in self.tags.get("capo", []):
            if not b.vivo or b.derribado or b.arrestado or not getattr(b, "huida", None):
                continue
            if getattr(b, "control", None) is None and (b.ia.alerta > 0 or b.ia.objetivo is not None):
                b.control = self._ia_huida
                self.dialogo([("radio", f"¡{b.nombre} va huyendo! ¡No lo dejen escapar!")])

    def _heroes(self, dt):
        for s in self.militares:
            if s.vivo and s.derribado and (getattr(s, "heroe", False) or getattr(s, "rehen", False)) \
                    and not s.es_jugador:
                s.t_auto = getattr(s, "t_auto", 22.0) - dt
                if s.t_auto <= 0:
                    self.revivir(s, s)

    # ============================================================ interacciones
    def _interacciones(self, j):
        """(texto, callback, segundos_mantener) de la accion mas cercana."""
        f = self.fase
        if f is None:
            return None
        cand = []
        tipo = f["tipo"]
        if tipo == "destruir":
            for k in f["claves"]:
                if k in self.fase_estado["puestas"]:
                    continue
                x, z, _ = self.punto(k)
                d = math.hypot(j.x - x, j.z - z)
                if d < 3.2:
                    cand.append((d, "[Mantén E] Colocar carga", lambda k=k: self._poner_carga(k), 2.5))
        elif tipo == "recoger":
            for k in f["claves"]:
                it = self.items[k]
                if it["hecho"]:
                    continue
                d = math.hypot(j.x - it["x"], j.z - it["z"])
                if d < 2.6:
                    cand.append((d, f"[E] Tomar {it['tipo']}", lambda k=k: self._tomar_item(k), 0))
        elif tipo == "hablar":
            s = self.civiles.get(f["con"])
            if s is not None and s.vivo and not self.fase_estado.get("hablo"):
                d = math.hypot(j.x - s.x, j.z - s.z)
                if d < 2.8:
                    cand.append((d, f"[E] Hablar con {s.nombre}", self._hablar, 0))
        al = getattr(self, "alebrije", None)
        if al is not None:
            d = math.hypot(j.x - al["x"], j.z - al["z"])
            if d < 2.2:
                cand.append((d, "[E] Tomar el alebrije", self._tomar_alebrije, 0))
        for s in self.tags.get("rehenes", []):
            if s.vivo and not s.libre:
                d = math.hypot(j.x - s.x, j.z - s.z)
                if d < 2.2:
                    cand.append((d, f"[Mantén E] Liberar a {s.nombre}", lambda s=s: self._liberar(s), 1.6))
        if not cand:
            return None
        return min(cand, key=lambda c: c[0])[1:]

    def _poner_carga(self, k):
        self.fase_estado["puestas"].add(k)
        x, z, _ = self.punto(k)
        self.cargas.append([x, self.fis.altura(x, z) + 0.6, z])
        self.audio.reproducir("pin", None, 0.8)
        self.anunciar("CARGA COLOCADA", 1.5)

    def _tomar_item(self, k):
        self.items[k]["hecho"] = True
        self.audio.reproducir("equipar", None, 0.8)
        self.anunciar(f"{self.items[k]['tipo'].upper()} RECUPERADO", 1.6)

    def _hablar(self):
        f = self.fase
        self.fase_estado["hablo"] = True
        self.dialogo(f.get("charla"))

    def _liberar(self, s):
        s.libre = True
        s.rendido = False
        s.agachado = False
        s.pose = "manos"
        self.audio.reproducir("venda", s.ojo(), 0.7, 8)
        frases = ["¡Gracias a Dios!", "¡Sáquenme de aquí!", "No me dejen...", "¡Pensé que nadie vendría!"]
        self.subs.append([s.nombre, random.choice(frases), (200, 220, 255), 3.0])

    # ============================================================ controles
    def controlar(self, e, dt):
        j = self.jugador
        if getattr(j, "caida", None) is not None:
            self._controlar_caida(e, dt)
            return
        inter = None if (j.derribado or j.vehiculo is not None) else self._interacciones(j)
        if inter is not None:
            texto, accion, mantener = inter
            if mantener:
                if e.teclas[pygame.K_e]:
                    if self.accion_c is None:
                        a = dict(tipo="campana", t=0.0, total=mantener, obj=None)
                        j.accion = a
                        self.accion_c = (a, accion)
                    e.pulsadas.discard(pygame.K_e)
                elif self.accion_c is not None:
                    j.accion = None
                    self.accion_c = None
            elif pygame.K_e in e.pulsadas:
                e.pulsadas.discard(pygame.K_e)
                accion()
                inter = None
        super().controlar(e, dt)
        if inter is not None and j.accion is None:
            self.prompt = inter[0]
        elif self.accion_c is not None:
            self.prompt = ""

    def _accion_campana(self):
        if self.accion_c is None:
            return
        a, cb = self.accion_c
        if self.jugador.accion is a:
            return
        self.accion_c = None
        if a["t"] >= a["total"] - 1e-3:
            cb()

    # ============================================================ paracaidas
    def _iniciar_salto(self, ini):
        x, z, r = self.punto(ini.get("en", "lz"))
        alto = ini.get("altura", 320)
        ang = random.uniform(0, 6.28)
        dist = ini.get("deriva", 70)
        bx, bz = x - math.sin(ang) * dist, z - math.cos(ang) * dist
        for i, s in enumerate([m for m in self.militares if not getattr(m, "rehen", False) and m.clase != "civil"]):
            ox, oz = (i % 3 - 1) * 9, (i // 3) * 9
            s.x, s.z = bx + ox, bz + oz
            s.y = self.fis.altura(x, z) + alto + i * 6
            s.yaw = ang
            s.caida = dict(abierto=False, vy=-20.0, destino=self._libre_cerca(x, z, max(6.0, r)),
                           abrir=random.uniform(110, 150))
            if not s.es_jugador:
                s.control = self._ia_caida
        self.avion = dict(x=bx, z=bz, y=self.fis.altura(x, z) + alto + 25, yaw=ang + math.pi, t=0.0)
        self.anunciar("¡SALTA! · WASD dirigir · [Espacio] abrir paracaídas", 4.0)

    def _fisica_caida(self, s, dt, mx, mz):
        cd = s.caida
        suelo = self.fis.altura(s.x, s.z)
        if cd["abierto"]:
            cd["vy"] += (-5.0 - cd["vy"]) * min(1.0, dt * 1.5)
            vel_h = 7.0
        else:
            cd["vy"] = max(-52.0, cd["vy"] - 9.8 * dt)
            vel_h = 15.0
        s.x += mx * vel_h * dt
        s.z += mz * vel_h * dt
        xmin, xmax, zmin, zmax = self.nivel.limites
        s.x = min(max(s.x, xmin + 2), xmax - 2)
        s.z = min(max(s.z, zmin + 2), zmax - 2)
        s.y += cd["vy"] * dt
        if s.y <= suelo:
            s.y = suelo
            fuerte = cd["vy"] < -15
            s.caida = None
            s.control = None
            s.vx = s.vz = 0.0
            # si cae sobre algo solido, lo empuja a un lugar libre
            if not self.nav.es_libre(*self.nav.a_celda(s.x, s.z)):
                s.x, s.z = self._libre_cerca(s.x, s.z, 3.0)
                s.y = self.fis.altura(s.x, s.z)
            if fuerte:
                if s.es_jugador:
                    self.matar(s, None, "explosion", np.array((0.0, -1.0, 0.0)))
                    self.fallar("No abriste el paracaídas a tiempo.")
                else:
                    s.vida = 40.0
            elif s.es_jugador:
                self.temblor = max(self.temblor, 0.5)
                self.audio.reproducir("paso", None, 1.0)
                self.anunciar("EN TIERRA", 1.5)

    def _controlar_caida(self, e, dt):
        j = self.jugador
        j.yaw -= e.dx * SENSIBILIDAD
        j.pitch = max(-1.45, min(1.45, j.pitch - e.dy * SENSIBILIDAD))
        t = e.teclas
        adel = int(t[pygame.K_w]) - int(t[pygame.K_s])
        lat = int(t[pygame.K_d]) - int(t[pygame.K_a])
        fx, fz = j.adelante()
        rx, rz = j.derecha()
        mx, mz = fx * adel + rx * lat, fz * adel + rz * lat
        if j.caida["abierto"]:
            mx, mz = mx + fx * 0.6, mz + fz * 0.6
        n = math.hypot(mx, mz)
        if n > 1:
            mx, mz = mx / n, mz / n
        alt = j.y - self.fis.altura(j.x, j.z)
        if not j.caida["abierto"] and (pygame.K_SPACE in e.pulsadas or alt < 70):
            j.caida["abierto"] = True
            self.audio.reproducir("venda", None, 1.0)
            self.temblor = 0.8
            self.anunciar("PARACAÍDAS ABIERTO", 1.5)
        self.prompt = "" if j.caida["abierto"] else "[Espacio] abrir paracaídas"
        self.ads = 0.0
        self._fisica_caida(j, dt, mx, mz)

    def _ia_caida(self, b, dt):
        cd = b.caida
        if cd is None:
            b.control = None
            return
        alt = b.y - self.fis.altura(b.x, b.z)
        if not cd["abierto"] and alt < cd["abrir"]:
            cd["abierto"] = True
        dx, dz = cd["destino"][0] - b.x, cd["destino"][1] - b.z
        d = math.hypot(dx, dz)
        mx, mz = (dx / d, dz / d) if d > 2 else (0.0, 0.0)
        if d > 2:
            b.yaw = math.atan2(dx, dz)
        self._fisica_caida(b, dt, mx * min(1.0, d / 10), mz * min(1.0, d / 10))

    # ============================================================ convoy
    def _ruta_convoy(self, cv):
        ruta = cv.get("ruta")
        camp = self.nivel.campana or {}
        if isinstance(ruta, str) and ruta in camp.get("rutas", {}):
            return [tuple(p) for p in camp["rutas"][ruta]]
        claves = cv.get("por") or [cv.get("desde", "base"), cv.get("hasta", "base")]
        nav = self.nav
        # margen amplio para el ancho del humvee; si no hay paso, el margen minimo
        rejillas = [nav.libre_vehiculos(max(1, int(math.ceil(1.3 / nav.celda)))), nav.libre_vehiculos(1)]
        x, z, _ = self.punto(claves[0])
        pts = []
        for k in claves[1:]:
            hx, hz, _ = self.punto(k)
            tramo = None
            for libre in rejillas:
                tramo = self._tramo_vehiculo(x, z, hx, hz, libre)
                if tramo is not None:
                    break
            if tramo is None:
                tramo = ([(hx, hz)], False)
            seg, movido = tramo
            if not pts:
                pts.append(seg[0] if movido else (x, z))
            pts.extend(seg[1:] if movido else seg)
            x, z = pts[-1]
        # sin puntos repetidos
        limpia = [pts[0]]
        for p in pts[1:]:
            if math.hypot(p[0] - limpia[-1][0], p[1] - limpia[-1][1]) > 0.5:
                limpia.append(p)
        return limpia

    def _tramo_vehiculo(self, x, z, hx, hz, libre):
        """Camino para vehiculos de (x, z) a (hx, hz). Devuelve (puntos, movido) o None si no llega.
        movido=True si el inicio estaba bloqueado y el primer punto es la celda libre mas cercana."""
        nav = self.nav
        campo = nav.campo(hx, hz, libre=libre)
        pts = []
        movido = False
        W = nav.W
        i0, j0 = nav.a_celda(x, z)
        if not (0 <= i0 < nav.nx and 0 <= j0 < nav.nz) or campo[(j0 + 1) * W + i0 + 1] < 0:
            mejor = None
            for r in range(1, 60):
                for di in range(-r, r + 1):
                    for dj in range(-r, r + 1):
                        if max(abs(di), abs(dj)) != r:
                            continue
                        i, j = i0 + di, j0 + dj
                        if 0 <= i < nav.nx and 0 <= j < nav.nz and campo[(j + 1) * W + i + 1] >= 0:
                            d = di * di + dj * dj
                            if mejor is None or d < mejor[0]:
                                mejor = (d, i, j)
                if mejor is not None:
                    break
            if mejor is None:
                return None
            x, z = nav.centro(mejor[1], mejor[2])
            movido = True
        pts.append((x, z))
        for _ in range(600):
            res = nav.siguiente(campo, x, z, pasos=10)
            if res is None:
                break
            (nx, nz), resta = res
            if math.hypot(nx - x, nz - z) < 0.5:
                break
            x, z = nx, nz
            pts.append((x, z))
            if resta < 6:
                break
        if math.hypot(x - hx, z - hz) > 14:
            return None
        # el destino exacto puede estar dentro de un obstaculo (un kiosco, una fuente): solo si hay paso
        if nav.linea_libre(x, z, hx, hz):
            pts.append((hx, hz))
        return pts, movido

    # radio (m) del corredor que se despeja a cada lado de la ruta del convoy
    CORREDOR = 2.4

    def _despejar_ruta(self, ruta):
        """Quita postes, autos quemados, basura y barriles que estorban a los vehiculos sobre la ruta.
        Nunca toca edificios ni muros (objetos grandes). Devuelve cuantas cajas quito."""
        n = self.nivel
        cajas = n.cajas
        if len(ruta) < 2 or not cajas:
            return 0
        C = np.array([c.c for c in cajas], dtype="f8")
        Tm = np.array([c.t for c in cajas], dtype="f8")
        yaw = np.array([c.yaw or 0.0 for c in cajas], dtype="f8")
        ca, sa = np.abs(np.cos(yaw)), np.abs(np.sin(yaw))
        h = np.stack([ca * Tm[:, 0] / 2 + sa * Tm[:, 2] / 2, Tm[:, 1] / 2, sa * Tm[:, 0] / 2 + ca * Tm[:, 2] / 2], 1)
        mins, maxs = C - h, C + h
        pequena = (np.maximum(Tm[:, 0], Tm[:, 2]) <= 7.5) & (Tm[:, 1] <= 9.5) & (Tm[:, 1] > 0.2)
        solida = np.array([bool(c.solida) for c in cajas])
        cand = np.nonzero(pequena & solida)[0]
        if not len(cand):
            return 0
        quitar = np.zeros(len(cajas), dtype=bool)
        r = self.CORREDOR
        for k in range(len(ruta) - 1):
            (ax, az), (bx, bz) = ruta[k], ruta[k + 1]
            seg = math.hypot(bx - ax, bz - az)
            m = max(1, int(seg / 0.6))
            for s in range(m + 1):
                x, z = ax + (bx - ax) * s / m, az + (bz - az) * s / m
                y = self.fis.altura(x, z)
                mn, mx = mins[cand], maxs[cand]
                cx = np.clip(x, mn[:, 0], mx[:, 0])
                cz = np.clip(z, mn[:, 2], mx[:, 2])
                g = ((cx - x) ** 2 + (cz - z) ** 2 < r * r) & (mn[:, 1] < y + 2.0) & (mx[:, 1] > y + 0.35)
                quitar[cand[g]] = True
        if not quitar.any():
            return 0
        # el resto del mismo objeto: ruedas, cabina, brazo y foco de la lampara, letreros...
        for _ in range(2):
            for q in np.nonzero(quitar)[0]:
                pegada = ((mins[:, 0] <= maxs[q, 0] + 0.3) & (maxs[:, 0] >= mins[q, 0] - 0.3)
                          & (mins[:, 2] <= maxs[q, 2] + 0.3) & (maxs[:, 2] >= mins[q, 2] - 0.3)
                          & (mins[:, 1] <= maxs[q, 1] + 0.3) & (maxs[:, 1] >= mins[q, 1] - 0.3) & pequena)
                quitar |= pegada
        quitadas = np.nonzero(quitar)[0]
        centros = C[quitadas]
        n.cajas = [c for k, c in enumerate(cajas) if not quitar[k]]

        def cerca(pos, radio=2.5):
            d = (centros[:, 0] - pos[0]) ** 2 + (centros[:, 2] - pos[2]) ** 2
            return bool((d < radio * radio).any())

        n.fuegos = [f for f in n.fuegos if not cerca(f[0])]
        n.luces = [lz for lz in n.luces if not cerca(lz[0], 1.5)]
        self._reconstruir_mundo()
        return len(quitadas)

    def _crear_convoy(self, cv):
        ruta = self._ruta_convoy(cv)
        if len(ruta) < 2:
            return
        self.despejadas = self._despejar_ruta(ruta)
        n = cv.get("n", 3)
        vs = []

        def sobre_ruta(dist):
            # punto a 'dist' metros del inicio siguiendo la ruta: (x, z, yaw, indice del siguiente)
            for k in range(len(ruta) - 1):
                (ax, az), (bx, bz) = ruta[k], ruta[k + 1]
                seg = math.hypot(bx - ax, bz - az)
                if dist <= seg or k == len(ruta) - 2:
                    f = min(1.0, dist / seg) if seg > 1e-6 else 0.0
                    return ax + (bx - ax) * f, az + (bz - az) * f, math.atan2(bx - ax, bz - az), k + 1
                dist -= seg
            return ruta[0][0], ruta[0][1], 0.0, 1

        for i in range(n):
            # el lider va adelante; los demas detras, todos sobre la ruta (nunca fuera del mapa)
            x, z, yaw, wp = sobre_ruta(11.0 * (n - 1 - i))
            tipo = cv.get("tipos", ["humvee"] * n)[i] if i < len(cv.get("tipos", [])) else "humvee"
            v = Vehiculo(tipo, x, z, yaw, MILITARES, self.fis)
            v.autonomo = True
            v.vida = v.vida_max = v.vida_max * 2.5
            v.wp = wp
            v.freno = True
            vs.append(v)
            self.vehiculos.append(v)
        self.convoy = dict(ruta=ruta, vs=vs, alto=False, emb=list(cv.get("emboscadas", [])), lider=0,
                           tag_bloqueo=None, a_pie=False)

    def _abordar_convoy(self):
        cv = self.convoy
        vs = cv["vs"]
        mio = vs[min(1, len(vs) - 1)]
        j = self.jugador
        k = mio.idx_artillero if (self.m["convoy"].get("artillero", True) and mio.idx_artillero >= 0) else mio.libre("pc")
        self.subir(j, mio, k)
        self._tercera_previa = self.tercera
        self._yaw_veh_prev = mio.yaw
        for s in [s for s in self.militares if getattr(s, "en_convoy", False)]:
            k3 = mio.libre("p")
            if k3 is not None:
                self.subir(s, mio, k3)
                s.control = self._ia_pasajero
        resto = [s for s in self.militares if s is not j and s.clase != "civil" and not getattr(s, "rehen", False)]
        # conductores (los heroes primero en el vehiculo del jugador) y artilleros
        orden = sorted(resto, key=lambda s: not getattr(s, "heroe", False))
        for v in [mio] + [v for v in vs if v is not mio]:
            for tipo in ("c", "a", "p", "p"):
                if not orden:
                    break
                k2 = v.libre(tipo)
                if k2 is None:
                    continue
                s = orden.pop(0)
                self.subir(s, v, k2)
                if tipo != "a":
                    s.control = self._ia_pasajero
        for s in orden:
            s.control = None

    def _ia_pasajero(self, b, dt):
        v = b.vehiculo
        if v is None or v.destruido:
            b.control = self._ia_civil if b.clase == "civil" else None
            return
        b.mover(self.fis, 0, 0, dt, 0)

    def _fase_convoy(self, dt):
        cv = self.convoy
        if cv is None:
            return True
        ruta = cv["ruta"]
        vs = [v for v in cv["vs"] if not v.destruido]
        j = self.jugador
        if j.vehiculo is None or j.vehiculo.destruido:
            # el jugador perdio su vehiculo: sigue a pie hasta el final de la ruta
            if not cv["a_pie"]:
                cv["a_pie"] = True
                self.objetivo_txt = "¡Vehículo destruido! Llega a pie al punto de reunión"
                self.dialogo([("mateo", "¡Nos dieron! ¡Fuera del vehículo, fuera!")])
            x, z = ruta[-1]
            self.marcas.append(((x, self.fis.altura(x, z) + 1.5, z), "REUNIÓN"))
            return math.hypot(j.x - x, j.z - z) < 10
        if not vs:
            self.fallar("Destruyeron el convoy.")
            return False
        # emboscadas por avance del lider
        lider = vs[0]
        avance = lider.wp / max(1, len(ruta) - 1)
        for em in list(cv["emb"]):
            if avance >= em.get("en", 0.5):
                cv["emb"].remove(em)
                g = dict(em.get("grupo", {}))
                g.setdefault("tag", f"emb{id(em) % 9999}")
                g.setdefault("rol", "cazador")
                g.setdefault("alerta", True)
                self.generar_grupo(g)
                self.dialogo(em.get("dlg"))
                if em.get("bloqueo"):
                    cv["alto"] = True
                    cv["tag_bloqueo"] = g["tag"]
                    self.objetivo_txt = em.get("texto", "¡Bloqueo! Elimina a los atacantes desde la torreta")
        if cv["alto"]:
            vivos = self._vivos_tag([cv["tag_bloqueo"]])
            total = len(self.tags.get(cv["tag_bloqueo"], []))
            self.progreso_txt = f"Atacantes restantes: {len(vivos)}"
            for s in vivos[:5] if len(vivos) <= 3 else ():
                self.marcas.append(((s.x, s.y + 2.2, s.z), "HOSTIL"))
            if len(vivos) <= max(0, int(total * 0.15)):
                cv["alto"] = False
                self.objetivo_txt = self.fase.get("texto", "")
                self.dialogo([("radio", "Zona despejada. Convoy, continúen la marcha.")])
        fin = True
        for i, v in enumerate(vs):
            if v.wp >= len(ruta):
                v.acel, v.giro, v.freno = 0.0, 0.0, True
                continue
            fin = False
            if i > 0 and vs[i - 1].wp >= len(ruta) and v.wp >= len(ruta) - 2 \
                    and math.hypot(vs[i - 1].x - v.x, vs[i - 1].z - v.z) < 18:
                v.wp = len(ruta)     # se estaciona detras del que ya llego
                v.acel, v.giro, v.freno = 0.0, 0.0, True
                continue
            # si ya rebaso el punto (lo paso de lado), avanza al siguiente
            while 0 < v.wp < len(ruta) - 1:
                ax, az = ruta[v.wp - 1]
                bx, bz = ruta[v.wp]
                if (v.x - bx) * (bx - ax) + (v.z - bz) * (bz - az) > 0:
                    v.wp += 1
                else:
                    break
            wx, wz = ruta[v.wp]
            # en el ultimo punto los vehiculos se estacionan en fila, no todos encima del destino
            umbral = 6.5 if v.wp < len(ruta) - 1 else 7.0 + 12.0 * i
            if math.hypot(wx - v.x, wz - v.z) < umbral:
                v.wp += 1
                continue
            dif = ia._ang(math.atan2(wx - v.x, wz - v.z) - v.yaw)
            v.giro = max(-1.0, min(1.0, dif * 2.2))
            v.acel = 0.75 if abs(dif) < 0.35 else 0.35
            v.freno = False
            if cv["alto"]:
                v.acel, v.freno = 0.0, True
            if i > 0:
                prev = vs[i - 1]
                if math.hypot(prev.x - v.x, prev.z - v.z) < 13:
                    v.acel, v.freno = 0.0, True
            # atascado: reversa breve
            if abs(v.vel) < 0.3 and not v.freno:
                v.t_atasco_c = getattr(v, "t_atasco_c", 0.0) + dt
                v.t_atasco_total = getattr(v, "t_atasco_total", 0.0) + dt
                if v.t_atasco_c > 3:
                    v.acel = -0.6
                    v.giro = -v.giro
                    if v.t_atasco_c > 4.5:
                        v.t_atasco_c = 0.0
                if v.t_atasco_total > 14:
                    # atorado sin remedio (obstaculo del mapa): se reubica en la ruta
                    v.t_atasco_total = 0.0
                    k = min(v.wp, len(ruta) - 1)
                    nx, nz = ruta[k]
                    if k + 1 < len(ruta):
                        v.yaw = math.atan2(ruta[k + 1][0] - nx, ruta[k + 1][1] - nz)
                    v.x, v.z = nx, nz
                    v.y = self.fis.altura(nx, nz)
                    v.vel = 0.0
                    v.wp = min(k + 1, len(ruta))
            else:
                v.t_atasco_c = 0.0
                v.t_atasco_total = max(0.0, getattr(v, "t_atasco_total", 0.0) - dt * 0.5)
        mio = j.vehiculo
        if mio in vs and mio.wp >= len(ruta) and not cv["alto"]:
            fin = True
        x, z = ruta[-1]
        self.marcas.append(((x, self.fis.altura(x, z) + 2, z), "DESTINO"))
        if not cv["alto"]:
            resta = sum(math.hypot(ruta[k + 1][0] - ruta[k][0], ruta[k + 1][1] - ruta[k][1])
                        for k in range(min(lider.wp, len(ruta) - 1), len(ruta) - 1))
            self.progreso_txt = f"Distancia al destino: {int(resta)} m"
        return fin

    # ============================================================ bucle
    def actualizar(self, dt, entrada=None):
        if self.preview:
            super().actualizar(dt, entrada)
            return
        super().actualizar(dt, entrada)
        self._accion_campana()
        self._dialogos(dt)
        if self.estado in ("victoria", "derrota"):
            self._helis(dt)
            return
        self._capos(dt)
        self._heroes(dt)
        self._actualizar_fase(dt)
        self._helis(dt)
        self._explosivos(dt)
        self._clima(dt)
        if self.avion is not None:
            self.avion["t"] += dt
            a = self.avion
            a["x"] += math.sin(a["yaw"]) * 60 * dt
            a["z"] += math.cos(a["yaw"]) * 60 * dt
            if a["t"] > 12:
                self.avion = None

    def _explosivos(self, dt):
        if self.t_explotar >= 0:
            prev = self.t_explotar
            self.t_explotar -= dt
            if int(prev) != int(self.t_explotar) and self.t_explotar > 0:
                self.audio.reproducir("pin", None, 0.4)
            if self.t_explotar < 0:
                for x, y, z in self.cargas:
                    self.explosion(np.array((x, y, z)), 9.0, 320.0, self.jugador, fuerza=1.6)
                    self.fuegos_temp.append([np.array((x, y - 0.4, z)), 1.4, 60.0])
                self.cargas = []
                self.fase_estado["exploto"] = True
                self.temblor = 1.0

    def _helis(self, dt):
        for h in list(self.helis):
            h["t"] += dt
            suelo = self.fis.altura(h["x"], h["z"])
            if h["modo"] == "llega":
                h["y"] = max(0.0, h["y"] - dt * 9)
                if h["y"] <= 0.0:
                    h["modo"] = "posado"
                    self.audio.reproducir("radio", None, 0.7)
            elif h["modo"] == "sale":
                h["y"] += dt * (6 + h["t"] * 2)
                h["x"] += math.sin(h["yaw"]) * dt * h["t"] * 4
                h["z"] += math.cos(h["yaw"]) * dt * h["t"] * 4
                if h["t"] > 14:
                    self.helis.remove(h)
            h["suelo"] = suelo
            if h["t"] % 0.5 < dt and h["y"] < 12:
                self.part.emitir((h["x"], suelo + 0.2, h["z"]), 8, vel=(0, 0.5, 0), disp=6.0, tam=(0.4, 0.9),
                                 color=(0.55, 0.5, 0.42), alfa=0.25, vida=(0.8, 1.6), modo=TRANSPARENTE, crece=1.5)

    def _clima(self, dt):
        if self.m.get("hora") != "tormenta":
            return
        ojo = self.jugador.ojo()
        for _ in range(3):
            p = (ojo[0] + random.uniform(-14, 14), ojo[1] + random.uniform(4, 9), ojo[2] + random.uniform(-14, 14))
            self.part.emitir(p, 6, vel=(1.5, -22, 0.5), disp=12.0, tam=(0.012, 0.022), color=(0.7, 0.75, 0.85),
                             alfa=0.45, vida=(0.5, 0.7), modo=TRANSPARENTE, suelo=self.fis.altura(p[0], p[2]))
        self.t_rayo -= dt
        if self.t_rayo <= 0:
            self.t_rayo = random.uniform(9, 22)
            self.flash = 0.55
            self.audio.reproducir("explosion", None, 0.22)

    # ============================================================ escena
    def escena(self, ancho, alto, orbita=False):
        e = super().escena(ancho, alto, orbita)
        if self.m.get("hora") == "tormenta":
            e["mojado"] = 1.0                      # piso mojado y charcos (los reflejos SSR los aprovechan)
        Ms, Cs = [], []
        global _HELI, _AVION
        if _HELI is None:
            _HELI = _modelo_heli()
            _AVION = _modelo_avion()
        for h in self.helis:
            G = (T(h["x"], h.get("suelo", 0.0) + h["y"], h["z"]) @ Ry(h["yaw"])).astype("f4")
            Ms.append(G @ _HELI[0])
            Cs.append(_HELI[1])
            ang = self.tiempo * 23
            for k in range(2):
                R = (G @ T(0, 3.15, 0.2) @ Ry(ang + k * math.pi / 2) @ S(11.5, 0.06, 0.4)).astype("f4")
                Ms.append(R[None])
                Cs.append(np.array([(0.12, 0.12, 0.12, 0.0)], "f4"))
            R = (G @ T(0.35, 2.9, -6.9) @ Rx(ang * 1.3) @ S(0.04, 2.2, 0.25)).astype("f4")
            Ms.append(R[None])
            Cs.append(np.array([(0.12, 0.12, 0.12, 0.0)], "f4"))
        if self.avion is not None:
            a = self.avion
            G = (T(a["x"], a["y"], a["z"]) @ Ry(a["yaw"])).astype("f4")
            Ms.append(G @ _AVION[0])
            Cs.append(_AVION[1])
        # paracaidas abiertos
        for s in self.soldados:
            cd = getattr(s, "caida", None)
            if cd is None or not cd["abierto"]:
                continue
            G = (T(s.x, s.y, s.z) @ Ry(s.yaw)).astype("f4")
            col = (0.22, 0.25, 0.2) if self.tier < 4 else (0.1, 0.1, 0.11)
            for M in (G @ T(0, 5.0, 0) @ S(4.2, 0.35, 2.0), G @ T(-2.3, 4.8, 0) @ S(0.6, 0.3, 2.0),
                      G @ T(2.3, 4.8, 0) @ S(0.6, 0.3, 2.0)):
                Ms.append(M.astype("f4")[None])
                Cs.append(np.array([(*col, 0.0)], "f4"))
            for sx in (-1.8, 1.8):
                for sz in (-0.8, 0.8):
                    M = G @ T(sx * 0.5, 3.2, sz * 0.5) @ S(0.02, 3.2, 0.02)
                    Ms.append(M.astype("f4")[None])
                    Cs.append(np.array([(0.8, 0.8, 0.75, 0.0)], "f4"))
        # objetos de mision
        f = self.fase
        if f is not None and f["tipo"] == "recoger":
            for k, it in self.items.items():
                if it["hecho"]:
                    continue
                Ms.append(_mat_caja(it["x"], it["y"], it["z"], 0.42, 0.05, 0.3, self.tiempo * 0.5)[None])
                Cs.append(np.array([(0.15, 0.15, 0.17, 0.0)], "f4"))
                Ms.append(_mat_caja(it["x"], it["y"] + 0.04, it["z"], 0.36, 0.01, 0.24, self.tiempo * 0.5)[None])
                Cs.append(np.array([(0.5, 0.8, 1.0, 1.0)], "f4"))
        al = getattr(self, "alebrije", None)
        if al is not None:
            G = T(al["x"], al["y"] + 0.05 * math.sin(self.tiempo * 2), al["z"]) @ Ry(self.tiempo * 0.7)
            cols = COLORES_ALEBRIJE
            k = al["k"]
            for i, M in enumerate((S(0.32, 0.16, 0.14), T(0.2, 0.1, 0) @ S(0.12, 0.13, 0.12),
                                   T(-0.2, 0.06, 0) @ S(0.16, 0.05, 0.05), T(0.1, -0.12, 0.05) @ S(0.04, 0.1, 0.04),
                                   T(-0.1, -0.12, -0.05) @ S(0.04, 0.1, 0.04), T(0, 0.12, 0.1) @ S(0.08, 0.04, 0.22),
                                   T(0, 0.12, -0.1) @ S(0.08, 0.04, 0.22), T(0.24, 0.18, 0) @ S(0.03, 0.08, 0.03))):
                c = cols[(k + i) % len(cols)]
                Ms.append(np.asarray(G @ M, "f4")[None])
                Cs.append(np.array([(*c, 0.35)], "f4"))
        for x, y, z in self.cargas:
            Ms.append(_mat_caja(x, y, z, 0.3, 0.18, 0.2)[None])
            Cs.append(np.array([(0.35, 0.32, 0.22, 0.0)], "f4"))
            on = int(self.tiempo * (4 if self.t_explotar >= 0 else 1.5)) % 2 == 0
            Ms.append(_mat_caja(x, y + 0.11, z, 0.06, 0.04, 0.06)[None])
            Cs.append(np.array([(1.0, 0.15, 0.1, 1.0 if on else 0.0)], "f4"))
        if Ms:
            M = np.concatenate(Ms).astype("f4")
            C = np.concatenate(Cs).astype("f4")
            datos = np.concatenate([a_columnas(M), C], axis=1)
            e["cajas"] = datos if e.get("cajas") is None else np.concatenate([e["cajas"], datos])
        return e

    def camara(self):
        ojo, frente, arriba = super().camara()
        return ojo, frente, arriba
