"""Modo zombies: supervivencia por rondas (puntos, puertas, ventanas con tablas, armas en la pared,
caja misteriosa, ventajas, maquina de mejora, energia, potenciadores, secretos y misiones)."""
import dataclasses
import math
import random

import numpy as np
import pygame

from .armas import ARMAS, Arma
from .config import MILITARES, NARCOS
from .efectos import TRANSPARENTE
from . import mallas
from .gore import SANGRE_COL
from .mat import Ry, S, T, a_columnas, normalizar
from .modelos import MODELOS_ARMA, empaquetar, pieza, piezas_arma
from .partida import Partida
from .personaje import APELLIDOS, Soldado
from . import ia
from .vehiculos import Vehiculo

# ------------------------------------------------------------------ datos
VENTAJAS = {
    "coloso": dict(nombre="Coloso", costo=2500, color=(0.75, 0.12, 0.12),
                   desc="Aguantas mucho más daño."),
    "relampago": dict(nombre="Relámpago", costo=3000, color=(0.2, 0.75, 0.3),
                      desc="Recargas al doble de velocidad."),
    "doble_tiro": dict(nombre="Doble Tiro", costo=2000, color=(0.95, 0.6, 0.15),
                       desc="Disparas más rápido y con más daño."),
    "segundo_aliento": dict(nombre="Segundo Aliento", costo=1500, color=(0.25, 0.45, 0.95),
                            desc="Reanimas más rápido; solo: te levantas tú mismo."),
    "pies_ligeros": dict(nombre="Pies Ligeros", costo=2000, color=(0.9, 0.85, 0.25),
                         desc="Corres más rápido y por más tiempo."),
}
MAX_VENTAJAS = 4
COSTO_CAJA = 950
COSTO_MEJORA = 5000
POOL_CAJA = [("ametralladora", 10), ("antimaterial", 6), ("lanzagranadas", 7), ("lanzacohetes", 6), ("revolver", 8),
             ("escopeta", 8), ("carabina", 9), ("tirador", 7), ("cuerno", 9), ("rifle", 8), ("subfusil", 8),
             ("desintegrador", 4)]
NOMBRES_MEJORA = {
    "pistola": "Pistola del Diablo", "subfusil": "Subfusil Huracán", "escopeta": "Escopeta Trueno",
    "rifle": "Rifle Calavera", "carabina": "Carabina Colibrí", "tirador": "Ojo de Halcón",
    "cuerno": "Cuerno de Oro", "revolver": "Revólver Catrina", "ametralladora": "Tormenta de Plomo",
    "antimaterial": "Martillo de Dios", "lanzagranadas": "Piñatero", "lanzacohetes": "Cohete Mariachi",
    "desintegrador": "Desintegrador X-26",
}
POTENCIADORES = {
    "municion": ("MUNICIÓN MÁXIMA", (0.95, 0.85, 0.3)),
    "instakill": ("MUERTE INSTANTÁNEA", (0.95, 0.95, 0.95)),
    "dobles": ("PUNTOS DOBLES", (0.3, 0.9, 0.35)),
    "nuke": ("BOMBA", (1.0, 0.45, 0.15)),
    "carpintero": ("CARPINTERO", (0.65, 0.45, 0.25)),
}
MAX_VIVOS = 24
_MEJORADAS = {}


def mejorada(tipo):
    if tipo.nombre in NOMBRES_MEJORA.values():
        return tipo
    if tipo.clave not in _MEJORADAS:
        _MEJORADAS[tipo.clave] = dataclasses.replace(
            tipo, nombre=NOMBRES_MEJORA.get(tipo.clave, tipo.nombre + " +"), dano=tipo.dano * 2,
            cargador=max(1, int(tipo.cargador * 1.5)), reserva=tipo.reserva * 2, dispersion=tipo.dispersion * 0.7)
    return _MEJORADAS[tipo.clave]


def es_mejorada(tipo):
    return tipo.nombre in NOMBRES_MEJORA.values()


def zombies_en_ronda(r, jugadores):
    tabla = {1: 6, 2: 8, 3: 13, 4: 18, 5: 24}
    base = tabla.get(r, 0.0842 * r * r + 0.1954 * r + 22.05)
    return int(base * (1 + 0.6 * (jugadores - 1)))


def vida_zombie(r):
    if r < 10:
        return 150.0 + 100.0 * (r - 1)
    return 950.0 * 1.1 ** (r - 9)


def _caja_m(c, t, yaw=0.0):
    return (T(*c) @ Ry(yaw) @ S(*t)).astype("f4")


class _ConqVacia:
    """Sustituto del modo conquista (el HUD y la IA lo consultan)."""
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


class Ventana:
    def __init__(self, d):
        self.zona = d["zona"]
        self.x, self.z = float(d["x"]), float(d["z"])
        self.dentro = tuple(d["dentro"])
        self.fuera = tuple(d["fuera"])
        self.yaw = float(d["yaw"])
        self.tablas = 6
        self.t_rep = 0.0
        self.ocupada = None


class Puerta:
    def __init__(self, i, d, cajas):
        self.i = i
        self.nombre = d.get("nombre", "Puerta")
        self.costo = int(d.get("costo", 1000))
        self.zonas = tuple(d.get("zonas", (0, 0)))
        self.electrica = bool(d.get("electrica", False))
        self.p = np.array((d["x"], d.get("y", 1.3), d["z"]), dtype="f8")
        self.cajas = [cajas[k] for k in d.get("cajas", [])]
        self.abierta = False
        ms, cs = [], []
        for c in self.cajas:
            ms.append(_caja_m(c.c, c.t, c.yaw))
            cs.append((*c.color, c.emis))
        self.M = np.stack(ms) if ms else None
        self.C = np.array(cs, "f4") if cs else None


class PartidaZombies(Partida):
    sin_fin = True

    # =============================================================== creacion
    def _crear_soldados(self):
        zd = self.nivel.zombies
        cfg = self.config
        n_jug = max(1, min(4, int(cfg.get("militares") or 1)))
        inicio = zd.get("inicio") or self.nivel.militares
        nombres = random.sample(APELLIDOS, n_jug)
        for i in range(n_jug):
            x, z, yaw = inicio[i % len(inicio)]
            if i:
                x += random.uniform(-0.6, 0.6)
                z += random.uniform(-0.6, 0.6)
            s = Soldado(MILITARES, x, z, yaw, ("Sdo. " if i else "Cabo ") + nombres[i],
                        "fusilero" if i == 0 else "medico", "militar", arsenal="zombies")
            if i:
                s.armas = [Arma(ARMAS[random.choice(["subfusil", "rifle", "escopeta"])], 3), Arma(ARMAS["pistola"], 3),
                           Arma(ARMAS["botiquin"])]
                s.armas[-1].cargador = 99
                s.idx_arma = 0
            s.puntos = 500
            s.ventajas = set()
            s.vida_max = 150.0
            s.vida = 150.0
            s.t_sin_dano = 0.0
            s.autorevivir = 0
            s.t_autorevivir = 0.0
            s.y = self.fis.altura(s.x, s.z)
            s.ia = ia.EstadoIA("militar", s.x, s.z, s.yaw)
            self.militares.append(s)
        self.soldados = list(self.militares)

    def _iniciar_guerra(self):
        zd = self.nivel.zombies
        self.modo = "zombies"
        self.tam = {MILITARES: len(self.militares), NARCOS: 0}
        self.conq = _ConqVacia()
        self.orden = "seguir"
        self.vehiculos = []
        self.despliegue_sel = 0
        self.t_despliegue = 0.0
        self.ronda = 0
        self.t_entre = 6.0
        self.por_generar = 0
        self.t_gen = 0.0
        self.muertos_ronda = 0
        self.max_potenciadores = 4
        self.potenciadores_ronda = 0
        self.potenciadores = []      # [tipo, pos, t]
        self.efectos_z = {}          # tipo -> tiempo restante
        self.energia = False
        self.zonas_abiertas = {0} | set(zd.get("zonas_abiertas", []))
        self.zonas = list(zd.get("zonas", ["Inicio"]))
        cajas = self.nivel.cajas
        self.puertas = [Puerta(i, d, cajas) for i, d in enumerate(zd.get("puertas", []))]
        self.ventanas = [Ventana(d) for d in zd.get("ventanas", [])]
        self.brotes = list(zd.get("brotes", []))
        self.armas_pared = list(zd.get("armas_pared", []))
        self.lugares_caja = list(zd.get("caja", []))
        self.caja_idx = int(zd.get("caja_inicial", 0)) if self.lugares_caja else -1
        self.caja = dict(estado="cerrada", t=0.0, arma=None, usos=0, dueno=None)
        self.maquinas = list(zd.get("ventajas", []))
        self.mejora = zd.get("mejora")
        self.mejorando = None        # [soldado, arma, t]
        self.interruptor = zd.get("energia")
        self.secretos = [dict(d, hecho=False) for d in zd.get("secretos", [])]
        self.mision = dict(zd.get("mision") or {})
        self.mision_estado = dict(fase=0, items=0, completada=False, t=0.0, almas={}, jefe=None, construida=False,
                                  reles=set(), reliquia=False)
        self.cancion = False
        self.campos_z = {}           # id(objetivo) -> (campo, t)
        self.t_campo = 0.0
        self.t_niebla = 0.0
        self.kills_total = 0
        self.t_regen = 0.0
        self.inter = None
        self.mantener = 0.0
        self._ultima_ronda = 0
        self.t_gruñido = 0.0
        if self.mision.get("tipo") == "ruta":
            ruta = self.mision["ruta"]
            (x0, z0), (x1, z1) = ruta[0], ruta[1]
            bus = Vehiculo("autobus", x0, z0, math.atan2(x1 - x0, z1 - z0), MILITARES, self.fis)
            bus.autonomo = True
            bus.vida = bus.vida_max = 1e9
            bus.wp = 1
            bus.t_parada = 0.0
            self.vehiculos.append(bus)
            self.bus = bus
            self.paradas_wp = {p["waypoint"]: p for p in self.mision.get("paradas", [])}
        else:
            self.bus = None
        # malla de tablas de ventana precalculada
        self._luces_maquinas()

    def _luces_maquinas(self):
        self.luces_z = []
        for m in self.maquinas:
            col = VENTAJAS.get(m["tipo"], VENTAJAS["coloso"])["color"]
            fx, fz = math.sin(m.get("yaw", 0)), math.cos(m.get("yaw", 0))
            self.luces_z.append(((m["x"] + fx * 0.9, 1.6, m["z"] + fz * 0.9), 5.0, tuple(c * 1.6 for c in col)))

    def comenzar(self):
        self.preview = False
        self.orden = "seguir"
        self.audio.ambiente(self.nivel.sonido, 0.3)
        self.anunciar(f"{self.nivel.nombre.upper()} · SOBREVIVE", 4.0)
        self.n_jugadores = len(self.militares)

    # =============================================================== consultas
    def jugadores(self):
        return [s for s in self.militares if s.vivo]

    def sumar(self, s, pts):
        if s is None or s.equipo != MILITARES or not hasattr(s, "puntos"):
            return
        if "dobles" in self.efectos_z and pts > 0:
            pts *= 2
        s.puntos += pts

    def pagar(self, s, costo):
        if s.puntos < costo:
            self.anunciar("NO TIENES SUFICIENTES PUNTOS", 1.2)
            self.audio.reproducir("vacio", None, 0.6)
            return False
        s.puntos -= costo
        self.audio.reproducir("compra", None, 0.8)
        return True

    def avisar(self, atacante, victima, detalle):
        if victima.clase == "zombie":
            return
        super().avisar(atacante, victima, detalle)

    # =============================================================== dano y puntos
    def herir(self, v, dano, atacante, zona, punto, d, arma=None, dist=0.0, origen=None):
        if v.clase == "zombie" and atacante is not None and atacante.equipo == MILITARES:
            if "instakill" in self.efectos_z:
                dano = 1e6
            elif "doble_tiro" in getattr(atacante, "ventajas", ()):
                dano *= 1.35
            viva = v.vivo
            super().herir(v, dano, atacante, zona, punto, d, arma, dist, origen)
            if viva and v.vivo:
                self.sumar(atacante, 10)
            return
        if v.equipo == MILITARES and v.clase != "zombie":
            v.t_sin_dano = 0.0
        super().herir(v, dano, atacante, zona, punto, d, arma, dist, origen)

    def matar(self, v, atacante, zona, d, arma=None, dist=0.0, origen=None):
        if v.clase == "zombie" and v.vivo:
            self.kills_total += 1
            self.muertos_ronda += 1
            if atacante is not None and atacante.equipo == MILITARES:
                if arma is not None and arma.clave == "cuchillo":
                    self.sumar(atacante, 130)
                elif zona == "cabeza":
                    self.sumar(atacante, 100)
                else:
                    self.sumar(atacante, 60)
                atacante.bajas_z = getattr(atacante, "bajas_z", 0) + 1
            self._tal_vez_potenciador(v)
            self._almas(v)
            if v is self.mision_estado.get("jefe"):
                self._jefe_muerto(v)
        super().matar(v, atacante, zona, d, arma, dist, origen)

    def derribar(self, v, atacante, d):
        super().derribar(v, atacante, d)
        if v.equipo != MILITARES:
            return
        v.t_desangre = 45.0
        perdio = getattr(v, "ventajas", set())
        solo = not any(m.activo for m in self.militares if m is not v)
        if "segundo_aliento" in perdio and solo:
            v.t_autorevivir = 5.0
        v.ventajas = set()
        self._aplicar_ventajas(v)
        if v.es_jugador:
            self.anunciar("¡ESTÁS DERRIBADO!" + ("  ·  te levantas solo..." if v.t_autorevivir > 0 else ""), 3.0)

    def revivir(self, medico, v):
        super().revivir(medico, v)
        if v.equipo == MILITARES:
            v.vida = getattr(v, "vida_max", 100) * 0.5
            if medico is not None and medico is not v:
                self.sumar(medico, 50)

    def _aplicar_ventajas(self, s):
        v = getattr(s, "ventajas", set())
        s.vida_max = 250.0 if "coloso" in v else 150.0
        s.vida = min(s.vida, s.vida_max)
        s.mult_vel = 1.18 if "pies_ligeros" in v else 1.0
        for a in s.armas:
            a.mult_recarga = 0.5 if "relampago" in v else 1.0
            a.mult_cadencia = 0.75 if "doble_tiro" in v else 1.0

    def golpe_zombie(self, z, v, dano):
        if not v.activo:
            return
        v.vida -= dano
        v.t_sin_dano = 0.0
        p = v.pecho()
        d = normalizar(p - z.pecho())
        self.part.emitir(p, 10, vel=d * 2 + (0, 1, 0), disp=1.2, tam=(0.03, 0.06), color=SANGRE_COL,
                         vida=(0.3, 0.8), grav=9.8, suelo=v.y + 0.01)
        self.audio.reproducir("carne", p, vol=0.9, alcance=12)
        self.audio.reproducir("zombi", p, vol=0.8, alcance=15)
        if v.es_jugador:
            self.dano_pantalla = min(1.0, self.dano_pantalla + 0.6)
            self.temblor = max(self.temblor, 0.7)
            self._salpicar_lente(p, 0.4)
        if v.vida <= 0:
            self.derribar(v, z, d)

    # =============================================================== armas y compras
    def dar_arma(self, s, clave, mejor=False):
        tipo = ARMAS[clave]
        if mejor:
            tipo = mejorada(tipo)
        for a in s.armas:
            if a.tipo.clave == clave:
                a.tipo = tipo if (mejor or not es_mejorada(a.tipo)) else a.tipo
                a.cargador = a.tipo.cargador
                a.reserva = a.tipo.reserva
                return
        nueva = Arma(tipo)
        fuego = [i for i, a in enumerate(s.armas) if not a.tipo.herramienta]
        if len(fuego) >= 2:
            i = s.idx_arma if not s.arma.tipo.herramienta else fuego[0]
            s.armas[i] = nueva
            s.idx_arma = i
        else:
            k = (fuego[-1] + 1) if fuego else 0
            s.armas.insert(k, nueva)
            s.idx_arma = k
        s.t_cambio = 0.45
        self._aplicar_ventajas(s)
        if s.es_jugador:
            self.audio.reproducir("equipar", None, 0.7)

    def _municion_maxima(self):
        for s in self.militares:
            if not s.vivo:
                continue
            for a in s.armas:
                if not a.tipo.herramienta:
                    a.cargador = a.tipo.cargador
                    a.reserva = a.tipo.reserva
            s.frag = max(s.frag, 4)

    # =============================================================== interacciones
    def _interactuables(self, j):
        """Lista de (distancia, texto, accion, mantener)."""
        out = []
        jx, jz = j.x, j.z

        def cerca(x, z, r):
            d2 = (x - jx) ** 2 + (z - jz) ** 2
            return d2 < r * r, math.sqrt(d2)

        for p in self.puertas:
            if p.abierta:
                continue
            ok, d = cerca(p.p[0], p.p[2], 2.6)
            if ok:
                if p.electrica:
                    out.append((d, f"{p.nombre}: necesita energía", None, False))
                else:
                    out.append((d, f"[E] Abrir {p.nombre.lower()} · {p.costo}", lambda p=p: self.abrir_puerta(p, j), False))
        for w in self.armas_pared:
            ok, d = cerca(w["x"], w["z"], 1.8)
            if ok:
                tiene = j.arma_de(w["arma"])
                nombre = ARMAS[w["arma"]].nombre
                if tiene is None:
                    out.append((d, f"[E] Comprar {nombre} · {w['costo']}", lambda w=w: self.comprar_pared(j, w), False))
                else:
                    c = w["costo"] // 2 if not es_mejorada(tiene.tipo) else 2500
                    out.append((d, f"[E] Munición de {nombre} · {c}", lambda w=w: self.comprar_pared(j, w), False))
        if self.caja_idx >= 0:
            c = self.lugares_caja[self.caja_idx]
            ok, d = cerca(c["x"], c["z"], 2.0)
            if ok:
                st = self.caja["estado"]
                if st == "cerrada":
                    out.append((d, f"[E] Caja misteriosa · {COSTO_CAJA}", lambda: self.abrir_caja(j), False))
                elif st == "lista" and self.caja["dueno"] is j:
                    nombre = ARMAS[self.caja["arma"]].nombre
                    out.append((d, f"[E] Tomar {nombre}", lambda: self.tomar_caja(j), False))
        for m in self.maquinas:
            ok, d = cerca(m["x"], m["z"], 1.9)
            if ok:
                info = VENTAJAS[m["tipo"]]
                costo = self.costo_ventaja(m["tipo"])
                if m["tipo"] in j.ventajas:
                    continue
                if not self.energia and not self._sin_energia_ok(m["tipo"]):
                    out.append((d, f"{info['nombre']}: necesita energía", None, False))
                else:
                    out.append((d, f"[E] {info['nombre']} · {costo} — {info['desc']}",
                                lambda m=m: self.comprar_ventaja(j, m["tipo"]), False))
        if self.mejora is not None:
            ok, d = cerca(self.mejora["x"], self.mejora["z"], 2.0)
            if ok:
                if not self.energia:
                    out.append((d, "Altar de mejora: necesita energía", None, False))
                elif self.mejorando is None:
                    if not j.arma.tipo.herramienta and not es_mejorada(j.arma.tipo):
                        out.append((d, f"[E] Mejorar {j.arma.tipo.nombre} · {COSTO_MEJORA}", lambda: self.mejorar(j), False))
                elif self.mejorando[0] is j and self.mejorando[2] <= 0:
                    out.append((d, f"[E] Tomar {self.mejorando[1].tipo.nombre}", lambda: self.tomar_mejora(j), False))
        if self.interruptor is not None and not self.energia:
            ok, d = cerca(self.interruptor["x"], self.interruptor["z"], 2.0)
            if ok:
                out.append((d, "[E] Encender la energía", self.encender, False))
        for w in self.ventanas:
            if w.tablas < 6:
                ok, d = cerca(w.dentro[0], w.dentro[1], 1.8)
                if ok:
                    out.append((d + 0.5, "[Mantén E] Reparar ventana", lambda w=w: self.reparar(j, w), True))
        for sec in self.secretos:
            if sec["hecho"]:
                continue
            ok, d = cerca(sec["x"], sec["z"], 1.7)
            if ok:
                txt, acc = self._texto_secreto(sec, j)
                if txt:
                    out.append((d, txt, acc, False))
        out += self._interactuables_mision(j, cerca)
        if self.bus is not None:
            b = self.bus
            if b.contiene(np.array((j.x, j.y + 1.0, j.z)), margen=2.0) and b.libre("p") is not None:
                out.append((0.5, "[E] Subir al autobús", lambda: self.subir(j, b, b.libre("p")), False))
        return out

    def _sin_energia_ok(self, tipo):
        return tipo == "segundo_aliento" and len(self.militares) == 1

    def costo_ventaja(self, tipo):
        if tipo == "segundo_aliento" and len(self.militares) == 1:
            return 500
        return VENTAJAS[tipo]["costo"]

    def abrir_puerta(self, p, j, gratis=False):
        if p.abierta or (not gratis and not self.pagar(j, p.costo)):
            return
        p.abierta = True
        for c in p.cajas:
            if c.idx_fis >= 0:
                self.fis.desactivar(c.idx_fis)
        self._liberar_nav(p)
        for zz in p.zonas:
            if zz not in self.zonas_abiertas:
                self.zonas_abiertas.add(zz)
        self.campos_z.clear()
        self.audio.reproducir("impacto", p.p, vol=1.0, alcance=30)
        self.part.emitir(p.p, 25, vel=(0, 1, 0), disp=2.5, tam=(0.2, 0.5), color=(0.5, 0.45, 0.4), alfa=0.4,
                         vida=(0.8, 1.6), modo=TRANSPARENTE, crece=1.0)
        if not gratis:
            nombre = " / ".join(self.zonas[z] for z in p.zonas if z < len(self.zonas))
            self.anunciar(f"ABIERTO: {nombre.upper()}", 2.0)

    def _liberar_nav(self, p):
        nav = self.nav
        fis = self.fis
        r = 0.35
        for c in p.cajas:
            hx, hz = c.t[0] / 2 + r, c.t[2] / 2 + r
            if c.yaw:
                ca, sa = abs(math.cos(c.yaw)), abs(math.sin(c.yaw))
                hx, hz = ca * hx + sa * hz, sa * hx + ca * hz
            i0, j0 = nav.a_celda(c.c[0] - hx, c.c[2] - hz)
            i1, j1 = nav.a_celda(c.c[0] + hx, c.c[2] + hz)
            for jj in range(j0, j1 + 1):
                for ii in range(i0, i1 + 1):
                    x, z = nav.centro(ii, jj)
                    g = fis.altura(x, z)
                    mn, mx = fis.s_min, fis.s_max
                    bloq = bool(((mn[:, 0] < x + r) & (mx[:, 0] > x - r) & (mn[:, 2] < z + r) & (mx[:, 2] > z - r)
                                 & (mx[:, 1] > g + 0.4) & (mn[:, 1] < g + 1.7)).any())
                    nav.bloq[jj, ii] = bloq
                    nav.libre[jj * nav.nx + ii] = not bloq
                    nav.libre_pad[(jj + 1) * nav.W + ii + 1] = not bloq
        nav._libre_veh = None

    def comprar_pared(self, j, w):
        tiene = j.arma_de(w["arma"])
        if tiene is None:
            if self.pagar(j, w["costo"]):
                self.dar_arma(j, w["arma"])
        else:
            c = w["costo"] // 2 if not es_mejorada(tiene.tipo) else 2500
            if tiene.reserva >= tiene.tipo.reserva:
                self.anunciar("MUNICIÓN LLENA", 1.0)
            elif self.pagar(j, c):
                tiene.reserva = tiene.tipo.reserva
                tiene.cargador = tiene.tipo.cargador

    def comprar_ventaja(self, j, tipo):
        if len(j.ventajas) >= MAX_VENTAJAS:
            self.anunciar(f"MÁXIMO {MAX_VENTAJAS} VENTAJAS", 1.5)
            return
        if not self.pagar(j, self.costo_ventaja(tipo)):
            return
        j.ventajas.add(tipo)
        self._aplicar_ventajas(j)
        if tipo == "coloso":
            j.vida = j.vida_max
        self.audio.reproducir("potenciador", None, 0.8)
        self.anunciar(f"{VENTAJAS[tipo]['nombre'].upper()}", 2.0)

    def abrir_caja(self, j):
        if self.caja["estado"] != "cerrada" or not self.pagar(j, COSTO_CAJA):
            return
        self.caja.update(estado="girando", t=0.0, dueno=j, arma=None)
        self.caja["usos"] += 1
        self.audio.reproducir("caja", self._pos_caja(), vol=1.0, alcance=25)

    def tomar_caja(self, j):
        self.dar_arma(j, self.caja["arma"])
        self.caja.update(estado="cerrada", arma=None, dueno=None)

    def mejorar(self, j):
        a = j.arma
        if a.tipo.herramienta or not self.pagar(j, COSTO_MEJORA):
            return
        j.armas.remove(a)
        j.idx_arma = 0
        self.mejorando = [j, a, 4.5]
        self.audio.reproducir("caja", (self.mejora["x"], 1.0, self.mejora["z"]), vol=1.0, alcance=25)
        self.anunciar("MEJORANDO...", 2.0)

    def tomar_mejora(self, j):
        _, a, _ = self.mejorando
        self.mejorando = None
        self.dar_arma(j, a.tipo.clave, mejor=True)
        self.anunciar(f"{mejorada(a.tipo).nombre.upper()}", 2.0)

    def encender(self):
        if self.energia:
            return
        self.energia = True
        self.audio.reproducir("explosion", None, 0.4)
        self.audio.reproducir("radio", None, 0.9)
        self.anunciar("¡ENERGÍA RESTABLECIDA!", 3.0)
        self.flash = 0.4
        for p in self.puertas:
            if p.electrica:
                self.abrir_puerta(p, self.jugador, gratis=True)

    def reparar(self, j, w):
        w.t_rep += 1 / 60
        if self.mantener >= 0.6 and w.tablas < 6:
            self.mantener = 0.0
            w.tablas += 1
            self.sumar(j, 10)
            self.audio.reproducir("impacto", (w.x, 1.2, w.z), vol=0.6, alcance=15)

    # ---------------------------------------------------------- secretos y misiones
    def _texto_secreto(self, sec, j):
        t = sec["tipo"]
        if t == "radio":
            return "[E] Radio vieja", lambda: self._radio(sec)
        return "", None

    def _radio(self, sec):
        sec["hecho"] = True
        self.audio.reproducir("radio", (sec["x"], sec.get("y", 1), sec["z"]), vol=1.0, alcance=20)
        hechos = sum(1 for s in self.secretos if s["tipo"] == "radio" and s["hecho"])
        total = sum(1 for s in self.secretos if s["tipo"] == "radio")
        if hechos >= total and not self.cancion:
            self.cancion = True
            self.audio.ambiente("cancion", 0.5)
            self.anunciar("♪ CANCIÓN SECRETA ♪", 4.0)
            for s in self.jugadores():
                self.sumar(s, 1000)
        else:
            self.anunciar(f"· {hechos}/{total} ·", 1.5)

    def _interactuables_mision(self, j, cerca):
        m = self.mision
        me = self.mision_estado
        out = []
        tipo = m.get("tipo")
        if me["completada"]:
            if me["reliquia"] and "reliquia" in m:
                x, y, z = m["reliquia"]
                ok, d = cerca(x, z, 2.0)
                if ok:
                    out.append((d, "[E] Tomar la recompensa", lambda: self._recompensa(j), False))
            return out
        if tipo == "cine":
            for i, (x, y, z) in enumerate(m.get("rollos", [])):
                if i in me["almas"]:
                    continue
                ok, d = cerca(x, z, 1.7)
                if ok:
                    out.append((d, "[E] Recoger rollo de película", lambda i=i: self._recoger(i, "ROLLO"), False))
            if "proyector" in m:
                x, y, z = m["proyector"]
                ok, d = cerca(x, z, 2.0)
                if ok and me["fase"] == 0:
                    n = len(m.get("rollos", []))
                    if me["items"] < n:
                        out.append((d, f"Proyector: faltan rollos ({me['items']}/{n})", None, False))
                    elif not self.energia:
                        out.append((d, "Proyector: necesita energía", None, False))
                    else:
                        out.append((d, "[E] Iniciar la función especial", self._iniciar_evento, False))
        elif tipo == "ruta":
            for i, (x, y, z) in enumerate(m.get("piezas", [])):
                if i in me["almas"]:
                    continue
                ok, d = cerca(x, z, 1.7)
                if ok:
                    out.append((d, "[E] Recoger pieza de la antena", lambda i=i: self._recoger(i, "PIEZA"), False))
            for i, (x, y, z) in enumerate(m.get("reles", [])):
                if i in me["reles"]:
                    continue
                ok, d = cerca(x, z, 1.7)
                if ok:
                    if self.energia:
                        out.append((d, "[E] Activar relé", lambda i=i: self._rele(i), False))
                    else:
                        out.append((d, "Relé: necesita energía", None, False))
            if "antena" in m:
                x, z = m["antena"]
                ok, d = cerca(x, z, 2.5)
                if ok and me["fase"] == 0:
                    n = len(m.get("piezas", []))
                    if not me["construida"]:
                        if me["items"] >= n:
                            out.append((d, "[E] Construir la antena", self._construir_antena, False))
                        else:
                            out.append((d, f"Antena: faltan piezas ({me['items']}/{n})", None, False))
                    elif len(me["reles"]) < len(m.get("reles", [])):
                        out.append((d, f"Antena: activa los relés ({len(me['reles'])}/{len(m.get('reles', []))})", None, False))
                    else:
                        out.append((d, "[E] Iniciar la transmisión de rescate", self._iniciar_evento, False))
        elif tipo == "hacienda":
            for i, (x, y, z) in enumerate(m.get("altares", [])):
                if i in me["almas"]:
                    continue
                ok, d = cerca(x, z, 1.8)
                if ok:
                    out.append((d, "[E] Encender las velas del altar", lambda i=i: self._altar(i), False))
        return out

    def _recoger(self, i, nombre):
        me = self.mision_estado
        me["almas"][i] = True
        me["items"] += 1
        self.audio.reproducir("potenciador", None, 0.7)
        self.anunciar(f"{nombre} {me['items']}", 1.8)

    def _rele(self, i):
        me = self.mision_estado
        me["reles"].add(i)
        x, y, z = self.mision["reles"][i]
        self.audio.reproducir("radio", (x, y, z), vol=1.0, alcance=20)
        self.luces_temp.append([np.array((x, y + 0.5, z)), 6.0, (0.6, 1.2, 2.4), 1.0, 1.0])
        self.anunciar(f"RELÉ ACTIVADO {len(me['reles'])}/{len(self.mision['reles'])}", 2.0)

    def _construir_antena(self):
        self.mision_estado["construida"] = True
        self.audio.reproducir("compra", None, 0.8)
        self.anunciar("ANTENA CONSTRUIDA · activa los relés de la ruta", 3.0)

    def _altar(self, i):
        me = self.mision_estado
        me["almas"][i] = 0
        x, y, z = self.mision["altares"][i]
        self.fuegos_temp.append([np.array((x, y + 0.9, z)), 0.25, 1e9])
        self.audio.reproducir("siseo", (x, y, z), vol=0.6, alcance=15)
        self.anunciar("EL ALTAR PIDE ALMAS · elimina zombis cerca", 3.0)

    def _almas(self, v):
        """Hacienda: los zombis que mueren junto a un altar encendido lo alimentan."""
        m, me = self.mision, self.mision_estado
        if m.get("tipo") != "hacienda" or me["completada"] or me["jefe"] is not None:
            return
        for i, n in list(me["almas"].items()):
            if n is True or n >= 12:
                continue
            x, y, z = m["altares"][i]
            if (v.x - x) ** 2 + (v.z - z) ** 2 < 12 ** 2:
                me["almas"][i] = n + 1
                self.part.emitir(v.pecho(), 6, vel=(0, 3, 0), disp=1, tam=(0.05, 0.1), color=(0.5, 0.8, 1.0),
                                 vida=(0.5, 1.0), emis=1.0)
                if n + 1 >= 12:
                    self.audio.reproducir("campana", (x, y, z), vol=1.0, alcance=60)
                    llenos = sum(1 for k in me["almas"].values() if k is not True and k >= 12)
                    self.anunciar(f"ALTAR COMPLETO {llenos}/{len(m['altares'])}", 2.5)
                    if llenos >= len(m["altares"]):
                        self._invocar_jefe()
                break

    def _invocar_jefe(self):
        x, z = self.mision["jefe"]
        j = self._crear_zombie(x, z, jefe=True)
        self.mision_estado["jefe"] = j
        self.audio.reproducir("campana", None, 1.0)
        self.anunciar("¡EL CHARRO NEGRO HA DESPERTADO!", 4.0)

    def _jefe_muerto(self, v):
        me = self.mision_estado
        me["completada"] = True
        me["reliquia"] = True
        self.audio.reproducir("campana", None, 1.0)
        self.anunciar("EL CHARRO NEGRO CAYÓ · reclama la reliquia", 4.0)

    def _iniciar_evento(self):
        me = self.mision_estado
        me["fase"] = 1
        me["t"] = 75.0 if self.mision.get("tipo") == "cine" else 90.0
        self.audio.reproducir("campana", None, 1.0)
        if self.mision.get("tipo") == "cine":
            self.anunciar("FUNCIÓN ESPECIAL · ¡sobrevive hasta que termine la película!", 4.0)
        else:
            self.anunciar("TRANSMITIENDO · defiende la antena 90 s", 4.0)

    def _evento(self, dt):
        me = self.mision_estado
        if me["fase"] != 1:
            return
        me["t"] -= dt
        extras = sum(1 for s in self.narcos if s.vivo and getattr(s, "extra", False))
        if random.random() < dt * 0.45 and extras < 10 and self._vivos_z() < MAX_VIVOS:
            self._generar_zombie(extra=True)
        if me["t"] <= 0:
            me["fase"] = 2
            me["completada"] = True
            self.audio.reproducir("campana", None, 1.0)
            if self.mision.get("tipo") == "cine":
                self.anunciar("FIN DE LA FUNCIÓN · EASTER EGG COMPLETADO", 5.0)
            else:
                self.anunciar("RESCATE EN CAMINO · EASTER EGG COMPLETADO", 5.0)
            for s in self.jugadores():
                self._recompensa(s, silencio=True)

    def _recompensa(self, j, silencio=False):
        me = self.mision_estado
        me["reliquia"] = False
        for t in VENTAJAS:
            j.ventajas.add(t)
        self._aplicar_ventajas(j)
        j.vida = j.vida_max
        if not silencio:
            self.dar_arma(j, "desintegrador", mejor=True)
            self.anunciar("RECOMPENSA: TODAS LAS VENTAJAS + DESINTEGRADOR X-26 · EASTER EGG COMPLETADO", 5.0)
        else:
            self.sumar(j, 5000)
        self.audio.reproducir("potenciador", None, 1.0)

    # =============================================================== controles
    def controlar(self, e, dt):
        j = self.jugador
        self.inter = None
        if not j.derribado and j.vehiculo is None:
            lista = self._interactuables(j)
            if lista:
                self.inter = min(lista, key=lambda t: t[0])
            if self.inter is not None:
                _, _, accion, mantener = self.inter
                if mantener:
                    if e.teclas[pygame.K_e] and accion is not None:
                        self.mantener += dt
                        accion()
                    else:
                        self.mantener = 0.0
                elif pygame.K_e in e.pulsadas and accion is not None:
                    e.pulsadas.discard(pygame.K_e)
                    accion()
                    lista = self._interactuables(j)
                    self.inter = min(lista, key=lambda t: t[0]) if lista else None
                if self.inter is not None and self.inter[3]:
                    e.pulsadas.discard(pygame.K_e)
            if pygame.K_q in e.pulsadas:
                e.pulsadas.discard(pygame.K_q)
                self.cuchillazo(j)
        elif j.vehiculo is not None and j.vehiculo is self.bus:
            pass
        super().controlar(e, dt)
        if self.inter is not None and not j.derribado and j.vehiculo is None and j.accion is None:
            self.prompt = self.inter[1]

    def cuchillazo(self, j):
        if getattr(j, "t_cuchillo", 0) > 0:
            return
        j.t_cuchillo = 0.5
        self.vm_kick = 1.0
        self.audio.reproducir("silbido", None, 0.5)
        ojo = j.ojo()
        d = j.direccion()
        mejor, md = None, 2.2
        for s in self.soldados:
            if s.clase != "zombie" or not s.vivo:
                continue
            v = s.pecho() - ojo
            dist = float(np.linalg.norm(v))
            if dist < md and float(v @ d) / max(dist, 0.01) > 0.6:
                mejor, md = s, dist
        if mejor is not None:
            self.herir(mejor, 150 if "doble_tiro" not in j.ventajas else 200, j, "torso", mejor.pecho(), d,
                       arma=ARMAS["cuchillo"])

    def _usar_herramienta(self, j):
        if j.arma.tipo.herramienta == "cuchillo":
            self.cuchillazo(j)
            return
        super()._usar_herramienta(j)

    # =============================================================== zombis
    def _crear_zombie(self, x, z, jefe=False, estado="caza", ventana=None):
        r = max(1, self.ronda)
        s = Soldado(NARCOS, x, z, random.uniform(0, 6.28), "Charro Negro" if jefe else "Zombi", "zombie", "zombie")
        s.y = self.fis.altura(x, z)
        s.vida = vida_zombie(r) * (25 if jefe else 1) + (8000 if jefe else 0)
        s.chaleco = s.casco = False
        s.vida_ini = s.vida
        s.ia = ia.EstadoIA("zombie", x, z, s.yaw)
        if jefe:
            s.ap.sombrero = (0.06, 0.05, 0.05)
            s.ap.camisa = (0.08, 0.07, 0.07)
            s.ap.pantalon = (0.06, 0.05, 0.05)
            s.ap.cadena = True
            s.ap.gorra = None
            s.ap.casco = None
            from .modelos import partes_superiores
            sup = partes_superiores(s.ap)
            s.m_torso = empaquetar(sup["torso"])
            s.m_cabeza = empaquetar(sup["cabeza"])
            s._brazos = {}
            vel = 4.2
        else:
            p_correr = 0.0 if r < 3 else min(0.85, 0.15 * (r - 2))
            p_sprint = 0.0 if r < 8 else min(0.4, 0.06 * (r - 7))
            u = random.random()
            vel = 5.0 if u < p_sprint else (3.3 if u < p_correr else random.uniform(0.9, 1.3))
        s.zvel = vel
        s.zestado = estado
        s.zventana = ventana
        s.zt = 0.0
        s.t_golpe = 0.0
        s.jefe = jefe
        s.t_atasco_z = 0.0
        s.pos_ant_z = (x, z)
        self.narcos.append(s)
        self.soldados.append(s)
        return s

    def _vivos_z(self, ronda=False):
        if ronda:
            return sum(1 for s in self.narcos if s.vivo and not getattr(s, "extra", False))
        return sum(1 for s in self.narcos if s.vivo)

    def _generar_zombie(self, extra=False):
        jug = [s for s in self.militares if s.activo] or [s for s in self.militares if s.vivo]
        if not jug:
            return False
        cand = []
        for w in self.ventanas:
            if w.zona in self.zonas_abiertas and w.ocupada is None:
                d = min(math.hypot(w.x - p.x, w.z - p.z) for p in jug)
                if 6 < d < 70:
                    cand.append((d, "v", w))
        for b in self.brotes:
            if b["zona"] in self.zonas_abiertas or self.bus is not None:
                d = min(math.hypot(b["x"] - p.x, b["z"] - p.z) for p in jug)
                if 9 < d < 60:
                    cand.append((d, "b", b))
        if not cand:
            # niebla / zonas sin puntos: brotar cerca de un jugador
            p = random.choice(jug)
            for _ in range(12):
                a = random.uniform(0, 6.28)
                r = random.uniform(14, 26)
                x, z = p.x + math.cos(a) * r, p.z + math.sin(a) * r
                if self.nav.es_libre(*self.nav.a_celda(x, z)):
                    cand.append((r, "b", dict(x=x, z=z, zona=-1)))
                    break
        if not cand:
            return False
        cand.sort(key=lambda c: c[0])
        _, tipo, obj = random.choice(cand[:6])
        if tipo == "v":
            s = self._crear_zombie(obj.fuera[0], obj.fuera[1], estado="afuera", ventana=obj)
            obj.ocupada = s
        else:
            s = self._crear_zombie(obj["x"], obj["z"], estado="brotando")
            s.y -= 1.7
            self.part.emitir((obj["x"], s.y + 1.7, obj["z"]), 18, vel=(0, 2.5, 0), disp=1.2, tam=(0.06, 0.16),
                             color=(0.32, 0.26, 0.18), vida=(0.6, 1.3), grav=9.8, suelo=s.y + 1.7)
        s.extra = extra
        return True

    def _objetivo_z(self, b):
        jug = [s for s in self.militares if s.activo]
        if not jug:
            return None
        return min(jug, key=lambda s: (s.x - b.x) ** 2 + (s.z - b.z) ** 2)

    def _campo_hacia(self, obj):
        c = self.campos_z.get(id(obj))
        if c is None or (self.tiempo - c[1] > 1.2 and self.t_campo <= 0) or \
                (c[2][0] - obj.x) ** 2 + (c[2][1] - obj.z) ** 2 > 36:
            if c is not None and self.t_campo > 0:
                return c[0]
            self.t_campo = 0.25
            campo = self.nav.campo(obj.x, obj.z, maxd=int(90 / self.nav.celda))
            c = (campo, self.tiempo, (obj.x, obj.z))
            self.campos_z[id(obj)] = c
        return c[0]

    def ia_zombie(self, b, dt):
        st = b.zestado
        b.zt += dt
        b.t_golpe -= dt
        if st == "brotando":
            suelo = self.fis.altura(b.x, b.z)
            b.y = min(suelo, b.y + dt * 1.3)
            if random.random() < dt * 10:
                self.part.emitir((b.x, suelo + 0.05, b.z), 2, vel=(0, 1.5, 0), disp=0.8, tam=(0.05, 0.12),
                                 color=(0.32, 0.26, 0.18), vida=(0.4, 0.9), grav=9.8, suelo=suelo)
            if b.y >= suelo - 1e-3:
                b.zestado = "caza"
            return
        if st == "afuera":
            w = b.zventana
            tx, tz = w.x - math.sin(w.yaw) * 0.6, w.z - math.cos(w.yaw) * 0.6
            dx, dz = tx - b.x, tz - b.z
            d = math.hypot(dx, dz)
            b.yaw = math.atan2(dx, dz) if d > 0.1 else w.yaw
            if d > 0.15:
                paso = min(d, max(1.0, b.zvel * 0.8) * dt)
                b.x += dx / d * paso
                b.z += dz / d * paso
                b.vx, b.vz = dx / d * b.zvel, dz / d * b.zvel
                b.fase += paso * 2.7
                b.ang_pierna = math.sin(b.fase) * 0.5
                b.y = self.fis.altura(b.x, b.z)
            else:
                b.vx = b.vz = 0.0
                b.zestado = "tablas"
                b.zt = 0.0
            return
        if st == "tablas":
            w = b.zventana
            b.yaw = w.yaw
            if w.tablas > 0:
                if b.zt > 1.1:
                    b.zt = 0.0
                    w.tablas -= 1
                    self.audio.reproducir("impacto", (w.x, 1.3, w.z), vol=0.8, alcance=20)
                    self.part.emitir((w.x, 1.4, w.z), 6, vel=(math.sin(w.yaw) * 2, 1, math.cos(w.yaw) * 2), disp=1,
                                     tam=(0.04, 0.12), color=(0.45, 0.32, 0.2), vida=(0.6, 1.2), grav=9.8, suelo=0.02)
                # un jugador junto a la ventana recibe zarpazos a traves de ella
                for p in self.militares:
                    if p.activo and (p.x - w.x) ** 2 + (p.z - w.z) ** 2 < 1.4 ** 2 and b.t_golpe <= 0:
                        b.t_golpe = 1.2
                        self.golpe_zombie(b, p, 30)
            elif b.zt > 0.4:
                b.zestado = "trepando"
                b.zt = 0.0
                b.z0 = (b.x, b.z)
            return
        if st == "trepando":
            w = b.zventana
            k = min(1.0, b.zt / 1.0)
            x0, z0 = b.z0
            b.x = x0 + (w.dentro[0] - x0) * k
            b.z = z0 + (w.dentro[1] - z0) * k
            b.y = self.fis.altura(b.x, b.z) + math.sin(k * math.pi) * 0.9
            if k >= 1.0:
                b.zestado = "caza"
                w.ocupada = None
                b.zventana = None
                b.y = self.fis.altura(b.x, b.z)
            return
        # caza
        obj = self._objetivo_z(b)
        if obj is None:
            b.mover(self.fis, 0, 0, dt, 0)
            return
        dx, dz = obj.x - b.x, obj.z - b.z
        d = math.hypot(dx, dz)
        # zombi perdido o atorado lejos de todos: se recicla y vuelve a salir cerca
        if not b.jefe:
            mejor = getattr(b, "d_min_z", 1e9)
            if d < mejor - 2.0 or d < 3.0 or (d < 12 and getattr(b, "t_perdido", 0.0) > 4.0
                                                and self.nav.linea_libre(b.x, b.z, obj.x, obj.z)):
                b.d_min_z = d
                b.t_perdido = 0.0
            else:
                b.t_perdido = getattr(b, "t_perdido", 0.0) + dt
                if b.t_perdido > (25.0 if d > 20 else 40.0):
                    b.vivo = False
                    b.t_muerte = 99.0
                    if b in self.narcos:
                        self.narcos.remove(b)
                    if b in self.soldados:
                        self.soldados.remove(b)
                    if not getattr(b, "extra", False):
                        self.por_generar += 1
                    return
        alcance = 1.6 if b.jefe else 1.15
        if d < alcance and abs(obj.y - b.y) < 1.6:
            ia.orientar(b, math.atan2(dx, dz), 0.0, dt, 8)
            b.mover(self.fis, 0, 0, dt, 0)
            if b.t_golpe <= 0:
                b.t_golpe = 1.0 if not b.jefe else 0.8
                self.golpe_zombie(b, obj, 80 if b.jefe else 50)
            return
        if d < 14 and self.nav.linea_libre(b.x, b.z, obj.x, obj.z):
            mx, mz = dx, dz
        else:
            res = self.nav.siguiente(self._campo_hacia(obj), b.x, b.z, pasos=4)
            if res is None:
                mx, mz = dx, dz
            else:
                (wx, wz), _ = res
                mx, mz = wx - b.x, wz - b.z
        n = math.hypot(mx, mz) or 1.0
        ia.orientar(b, math.atan2(mx, mz), 0.0, dt, 6)
        self.paso(b, b.mover(self.fis, mx / n, mz / n, dt, b.zvel))
        # atasco: empujon lateral
        b.t_atasco_z += dt
        if b.t_atasco_z > 1.5:
            px, pz = b.pos_ant_z
            if math.hypot(b.x - px, b.z - pz) < 0.3:
                a = random.uniform(0, 6.28)
                b.x, b.z = self.fis.mover(b.x, b.z, b.y, 0.32, math.cos(a) * 0.5, math.sin(a) * 0.5)
            b.t_atasco_z = 0.0
            b.pos_ant_z = (b.x, b.z)

    # =============================================================== bucle
    def actualizar(self, dt, entrada=None):
        if self.preview:
            super().actualizar(dt, entrada)
            return
        for s in self.militares:
            if s.es_jugador:
                s.t_cuchillo = max(0.0, getattr(s, "t_cuchillo", 0.0) - dt)
        super().actualizar(dt, entrada)
        if self.estado in ("victoria", "derrota"):
            return
        self.t_campo -= dt
        self._rondas(dt)
        self._jugadores_z(dt)
        self._caja_z(dt)
        self._potenciadores(dt)
        self._evento(dt)
        self._autobus(dt)
        if self.mejorando is not None:
            self.mejorando[2] -= dt
            if self.mejorando[2] < -14:
                # nadie la recogio: se pierde
                self.mejorando = None
        self.t_gruñido -= dt
        if self.t_gruñido <= 0:
            self.t_gruñido = random.uniform(1.0, 3.0)
            vivos = [s for s in self.narcos if s.vivo and s.zestado == "caza"]
            if vivos:
                s = random.choice(vivos)
                self.audio.reproducir("zombi", s.ojo(), vol=0.7, alcance=18)

    def _rondas(self, dt):
        if self.por_generar <= 0 and self._vivos_z(True) == 0 and self.ronda > 0 and self.t_entre <= 0:
            # fin de ronda
            self.t_entre = 9.0
            self.audio.reproducir("campana", None, 1.0)
            self.anunciar(f"RONDA {self.ronda} SUPERADA", 3.0)
        if self.t_entre > 0:
            self.t_entre -= dt
            if self.t_entre <= 0:
                self.ronda += 1
                n = len([s for s in self.militares if s.vivo])
                self.por_generar = zombies_en_ronda(self.ronda, max(1, n))
                self.potenciadores_ronda = 0
                self.audio.reproducir("campana", None, 1.0)
                self.anunciar(f"RONDA {self.ronda}", 3.5)
                self._reaparecer_caidos()
                for s in self.militares:
                    if s.vivo:
                        s.frag = min(4, s.frag + 2)
                        if not s.es_jugador:
                            for a in s.armas:
                                if not a.tipo.herramienta:
                                    a.reserva = a.tipo.reserva * 3
                            if self.ronda % 5 == 0:
                                s.armas[0] = Arma(ARMAS[random.choice(["ametralladora", "rifle", "carabina", "escopeta"])], 3)
                                if self.ronda >= 15:
                                    s.armas[0].tipo = mejorada(s.armas[0].tipo)
            return
        if self.por_generar > 0:
            self.t_gen -= dt
            if self.t_gen <= 0 and self._vivos_z() < MAX_VIVOS:
                if self._generar_zombie():
                    self.por_generar -= 1
                self.t_gen = max(0.25, 2.0 * 0.95 ** (self.ronda - 1))
        # niebla del mapa de la ruta: lejos de las paradas brotan zombis extra
        if self.mision.get("tipo") == "ruta":
            j = self.jugador
            if j.activo and j.vehiculo is None:
                lejos = all(math.hypot(p["x"] - j.x, p["z"] - j.z) > 45 for p in self.mision.get("paradas", []))
                if lejos:
                    self.t_niebla -= dt
                    if self.t_niebla <= 0 and self._vivos_z() < MAX_VIVOS:
                        self.t_niebla = 5.0
                        self._generar_zombie(extra=True)

    def _reaparecer_caidos(self):
        vivos = [s for s in self.militares if s.vivo]
        faltan = getattr(self, "n_jugadores", len(self.militares)) - len(vivos)
        if faltan <= 0 or not vivos:
            return
        ref = random.choice([s for s in vivos if s.activo] or vivos)
        for _ in range(faltan):
            x, z = self._libre_cerca(ref.x, ref.z, 4.0)
            s = Soldado(MILITARES, x, z, ref.yaw, "Sdo. " + random.choice(APELLIDOS), "medico", "militar",
                        arsenal="zombies")
            s.armas = [Arma(ARMAS["pistola"], 2), Arma(ARMAS["botiquin"])]
            s.armas[-1].cargador = 99
            s.idx_arma = 0
            s.puntos = 0
            s.ventajas = set()
            s.vida_max = s.vida = 150.0
            s.t_sin_dano = 0.0
            s.t_autorevivir = 0.0
            s.y = self.fis.altura(x, z)
            s.ia = ia.EstadoIA("militar", x, z, s.yaw)
            self.militares.append(s)
            self.soldados.append(s)
            self.anunciar(f"RONDA {self.ronda} · {s.nombre.upper()} SE UNE AL GRUPO", 3.0)

    def _jugadores_z(self, dt):
        for s in self.militares:
            if not s.vivo:
                continue
            if s.derribado:
                if getattr(s, "t_autorevivir", 0) > 0:
                    s.t_autorevivir -= dt
                    if s.t_autorevivir <= 0:
                        self.revivir(s, s)
                        if s.es_jugador:
                            self.anunciar("¡DE PIE!", 1.5)
                continue
            s.t_sin_dano = getattr(s, "t_sin_dano", 0.0) + dt
            s.sangrado = 0.0
            vm = getattr(s, "vida_max", 150.0)
            if s.t_sin_dano > 3.0 and s.vida < vm:
                s.vida = min(vm, s.vida + 70 * dt)

    def _fin_zombies(self, dt):
        if self.estado in ("victoria", "derrota"):
            self.t_estado += dt
            if self.t_estado > 4.0:
                self.terminada = True
            return
        if self.estado in ("jugando", "caido"):
            vivos = [s for s in self.militares if s.vivo]
            pie = [s for s in vivos if s.activo or getattr(s, "t_autorevivir", 0) > 0]
            if not pie:
                self.estado = "derrota"
                self.t_estado = 0.0
                self.audio.reproducir("campana", None, 1.0)
                self.anunciar(f"FIN DEL JUEGO · SOBREVIVISTE {max(0, self.ronda - 1)} RONDAS", 7.0)

    def _transferir(self):
        vivos = [m for m in self.militares if m.activo]
        if not vivos:
            self.estado = "derrota"
            self.t_estado = 0.0
            self.anunciar(f"FIN DEL JUEGO · SOBREVIVISTE {max(0, self.ronda - 1)} RONDAS", 7.0)
            return
        super()._transferir()

    def _caja_z(self, dt):
        c = self.caja
        if c["estado"] == "girando":
            c["t"] += dt
            if c["t"] >= 4.0:
                calaca = c["usos"] > 4 and len(self.lugares_caja) > 1 and random.random() < 0.17
                if calaca:
                    c.update(estado="calaca", t=0.0)
                    self.sumar(c["dueno"], COSTO_CAJA)
                    self.anunciar("¡LA CALACA! · la caja se va a otro lugar (puntos devueltos)", 3.0)
                    self.audio.reproducir("campana", self._pos_caja(), vol=1.0, alcance=40)
                else:
                    total = sum(p for _, p in POOL_CAJA)
                    r = random.uniform(0, total)
                    for k, p in POOL_CAJA:
                        r -= p
                        if r <= 0:
                            break
                    if c["dueno"] is not None and c["dueno"].arma_de(k) is not None:
                        k = random.choice([a for a, _ in POOL_CAJA if c["dueno"].arma_de(a) is None] or [k])
                    c.update(estado="lista", t=0.0, arma=k)
            elif int(c["t"] / 0.12) != int((c["t"] - dt) / 0.12):
                c["arma"] = random.choice(POOL_CAJA)[0]
        elif c["estado"] == "lista":
            c["t"] += dt
            if c["t"] > 10.0:
                c.update(estado="cerrada", arma=None, dueno=None)
        elif c["estado"] == "calaca":
            c["t"] += dt
            if c["t"] > 3.0:
                otros = [i for i in range(len(self.lugares_caja)) if i != self.caja_idx]
                self.caja_idx = random.choice(otros)
                c.update(estado="cerrada", t=0.0, usos=0, arma=None, dueno=None)

    def _pos_caja(self):
        c = self.lugares_caja[self.caja_idx]
        return (c["x"], self.fis.altura(c["x"], c["z"]) + 0.8, c["z"])

    def _tal_vez_potenciador(self, v):
        if self.potenciadores_ronda >= self.max_potenciadores or random.random() > 0.03:
            return
        self.potenciadores_ronda += 1
        tipo = random.choice(list(POTENCIADORES))
        self.potenciadores.append([tipo, np.array((v.x, self.fis.altura(v.x, v.z) + 0.9, v.z)), 26.0])

    def _potenciadores(self, dt):
        for k in list(self.efectos_z):
            self.efectos_z[k] -= dt
            if self.efectos_z[k] <= 0:
                del self.efectos_z[k]
        for p in list(self.potenciadores):
            p[2] -= dt
            if p[2] <= 0:
                self.potenciadores.remove(p)
                continue
            for s in self.militares:
                if s.activo and (s.x - p[1][0]) ** 2 + (s.z - p[1][2]) ** 2 < 1.6:
                    self.potenciadores.remove(p)
                    self._activar_potenciador(p[0], p[1])
                    break

    def _activar_potenciador(self, tipo, pos):
        nombre = POTENCIADORES[tipo][0]
        self.anunciar(nombre, 2.5)
        self.audio.reproducir("potenciador", None, 1.0)
        if tipo == "municion":
            self._municion_maxima()
        elif tipo in ("instakill", "dobles"):
            self.efectos_z[tipo] = 30.0
        elif tipo == "nuke":
            self.flash = 1.0
            for s in list(self.narcos):
                if s.vivo and not getattr(s, "jefe", False):
                    self.matar(s, None, "explosion", np.array((0.0, 0.3, 1.0)))
            self.por_generar = max(0, self.por_generar)
            for s in self.jugadores():
                self.sumar(s, 400)
        elif tipo == "carpintero":
            for w in self.ventanas:
                w.tablas = 6
            for s in self.jugadores():
                self.sumar(s, 200)

    # ---------------------------------------------------------- autobus de la ruta
    def _autobus(self, dt):
        b = self.bus
        if b is None:
            return
        ruta = self.mision["ruta"]
        if b.t_parada > 0:
            b.t_parada -= dt
            b.acel, b.giro, b.freno = 0.0, 0.0, True
            if 4.9 < b.t_parada < 5.0 + dt:
                self.anunciar("EL AUTOBÚS SALE EN 5 SEGUNDOS", 2.0)
                self.audio.reproducir("radio", (b.x, 2, b.z), vol=1.0, alcance=60)
            return
        wx, wz = ruta[b.wp]
        d = math.hypot(wx - b.x, wz - b.z)
        if d < 5.0:
            if b.wp in self.paradas_wp:
                b.t_parada = 16.0
                par = self.paradas_wp[b.wp]
                if any(s.vehiculo is b for s in self.militares):
                    self.anunciar(f"PARADA · {par['nombre'].upper()}", 2.5)
            b.wp = (b.wp + 1) % len(ruta)
            return
        dif = ia._ang(math.atan2(wx - b.x, wz - b.z) - b.yaw)
        b.giro = max(-1.0, min(1.0, dif * 2.0))
        b.acel = 0.8 if abs(dif) < 0.4 else 0.35
        b.freno = False
        # el jugador que va en el autobus puede bajarse con E (controlado por guerra)

    # =============================================================== escena
    def escena(self, ancho, alto, orbita=False):
        e = super().escena(ancho, alto, orbita)
        if self.mision.get("tipo") == "ruta" and not orbita and self.mision.get("paradas"):
            ojo = e["cam_pos"]
            d = min(math.hypot(p["x"] - ojo[0], p["z"] - ojo[2]) for p in self.mision["paradas"])
            k = min(1.0, max(0.0, (d - 35.0) / 30.0))
            self.niebla_k = getattr(self, "niebla_k", 0.0)
            self.niebla_k += (k - self.niebla_k) * 0.03
            e["niebla_dens"] = e["niebla_dens"] * (1 + 5 * self.niebla_k)
        extra_m, extra_c = [], []
        for p in self.puertas:
            if not p.abierta and p.M is not None:
                extra_m.append(p.M)
                extra_c.append(p.C)
        m, c = self._mallas_dinamicas()
        extra_m += m
        extra_c += c
        if extra_m:
            M = np.concatenate(extra_m).astype("f4")
            C = np.concatenate(extra_c).astype("f4")
            datos = np.concatenate([a_columnas(M), C], axis=1)
            e["cajas"] = datos if e.get("cajas") is None else np.concatenate([e["cajas"], datos])
        return e

    def _luces(self, ojo):
        pos, col, n = super()._luces(ojo)
        if not self.energia:
            return pos, col, n
        cand = [(tuple(pos[i, :3]), float(pos[i, 3]), tuple(col[i])) for i in range(n)]
        cand += self.luces_z
        cand.sort(key=lambda c: math.dist(c[0], ojo) - c[1])
        pos = np.zeros((8, 4), "f4")
        col = np.zeros((8, 3), "f4")
        for i, (p, r, c) in enumerate(cand[:8]):
            pos[i] = (*p, r)
            col[i] = c
        return pos, col, min(len(cand), 8)

    def _mallas_dinamicas(self):
        Ms, Cs = [], []

        def caja(c, t, color, yaw=0.0, emis=0.0):
            Ms.append(_caja_m(c, t, yaw)[None])
            Cs.append(np.array([(*color, emis)], "f4"))

        # tablas de las ventanas
        for w in self.ventanas:
            fx, fz = math.sin(w.yaw), math.cos(w.yaw)
            g = self.fis.altura(w.x, w.z)
            for k in range(w.tablas):
                y = g + 1.15 + k * 0.17
                inc = 0.18 if k % 2 else -0.18
                M = (T(w.x - fx * 0.12, y, w.z - fz * 0.12) @ Ry(w.yaw + math.pi / 2) @ T(0, 0, 0)
                     @ np.array(((math.cos(inc), -math.sin(inc), 0, 0), (math.sin(inc), math.cos(inc), 0, 0),
                                 (0, 0, 1, 0), (0, 0, 0, 1)), "f4") @ S(1.55, 0.13, 0.04))
                Ms.append(M.astype("f4")[None])
                Cs.append(np.array([(0.42, 0.3, 0.18, 0.0)], "f4"))
        # caja misteriosa
        if self.caja_idx >= 0:
            c = self.lugares_caja[self.caja_idx]
            g = self.fis.altura(c["x"], c["z"])
            yaw = c.get("yaw", 0.0)
            st = self.caja["estado"]
            if st != "calaca" or self.caja["t"] < 1.5:
                caja((c["x"], g + 0.3, c["z"]), (1.6, 0.6, 0.8), (0.32, 0.2, 0.1), yaw)
                caja((c["x"], g + 0.62, c["z"]), (1.5, 0.04, 0.7), (0.9, 0.75, 0.2), yaw, 1.0 if st != "cerrada" else 0.4)
                tapa_y = g + 0.66 + (0.5 if st in ("girando", "lista") else 0.0)
                caja((c["x"], tapa_y, c["z"]), (1.62, 0.1, 0.82), (0.36, 0.22, 0.12), yaw)
                caja((c["x"], g + 0.3, c["z"]), (0.25, 0.25, 0.84), (0.85, 0.85, 0.8), yaw)
            if st in ("girando", "lista") and self.caja["arma"]:
                sube = min(1.0, self.caja["t"] / 2.0) if st == "girando" else 1.0
                self._modelo_flotante(Ms, Cs, self.caja["arma"], (c["x"], g + 0.9 + sube * 0.5, c["z"]), yaw + math.pi / 2)
            if st == "calaca":
                caja((c["x"], g + 1.2 + self.caja["t"] * 2, c["z"]), (0.4, 0.45, 0.4), (0.92, 0.9, 0.85),
                     self.caja["t"] * 3, 0.6)
        # altar de mejora
        if self.mejora is not None:
            m = self.mejora
            g = self.fis.altura(m["x"], m["z"])
            yaw = m.get("yaw", 0.0)
            caja((m["x"], g + 0.55, m["z"]), (1.4, 1.1, 0.9), (0.2, 0.12, 0.25), yaw)
            caja((m["x"], g + 1.25, m["z"]), (1.1, 0.3, 0.7), (0.55, 0.2, 0.65), yaw, 1.0 if self.energia else 0.0)
            caja((m["x"], g + 1.7, m["z"]), (0.3, 0.6, 0.3), (0.9, 0.75, 0.2), yaw, 0.6 if self.energia else 0.0)
            if self.mejorando is not None:
                self._modelo_flotante(Ms, Cs, self.mejorando[1].tipo.clave, (m["x"], g + 1.55, m["z"]),
                                      yaw + math.pi / 2)
        # interruptor de energia
        if self.interruptor is not None:
            p = self.interruptor
            ang = -0.6 if self.energia else 0.6
            caja((p["x"], p.get("y", 1.4) + 0.2 * math.sin(ang), p["z"]), (0.08, 0.5, 0.08), (0.75, 0.1, 0.1),
                 p.get("yaw", 0.0), 0.3)
        # potenciadores
        for tipo, pos, t in self.potenciadores:
            if t < 6 and int(t * 6) % 2 == 0:
                continue
            col = POTENCIADORES[tipo][1]
            caja((pos[0], pos[1] + 0.12 * math.sin(self.tiempo * 3), pos[2]), (0.5, 0.5, 0.5), col, self.tiempo * 2, 1.0)
        # secretos
        for sec in self.secretos:
            if sec["tipo"] == "radio":
                caja((sec["x"], sec.get("y", 1.0), sec["z"]), (0.45, 0.3, 0.22), (0.35, 0.22, 0.12))
                caja((sec["x"], sec.get("y", 1.0) + 0.03, sec["z"]), (0.12, 0.12, 0.24),
                     (0.9, 0.7, 0.3) if sec["hecho"] else (0.2, 0.2, 0.2), 0.0, 1.0 if sec["hecho"] else 0.0)
        self._mallas_mision(caja)
        return Ms, Cs

    def _modelo_flotante(self, Ms, Cs, clave, pos, yaw):
        info = MODELOS_ARMA.get(clave)
        if info is None:
            return
        M, C = empaquetar(piezas_arma(clave))
        G = (T(*pos) @ Ry(yaw + self.tiempo * 0.0) @ S(1.6, 1.6, 1.6)).astype("f4")
        Ms.append(G @ M)
        C = C.copy()
        mallas.emis_minimo(C, 0.25)
        Cs.append(C)

    def _mallas_mision(self, caja):
        m, me = self.mision, self.mision_estado
        tipo = m.get("tipo")
        if tipo == "cine":
            for i, (x, y, z) in enumerate(m.get("rollos", [])):
                if i not in me["almas"]:
                    caja((x, y, z), (0.32, 0.32, 0.06), (0.12, 0.12, 0.13), self.tiempo)
            pan = m.get("pantalla")
            if pan and me["fase"] >= 1:
                parpadeo = 0.7 + 0.3 * math.sin(self.tiempo * 23)
                cx, cz = (pan["x0"] + pan["x1"]) / 2, (pan["z0"] + pan["z1"]) / 2
                w = max(abs(pan["x1"] - pan["x0"]), 0.06)
                dz = max(abs(pan["z1"] - pan["z0"]), 0.06)
                h = pan["y1"] - pan["y0"]
                caja((cx, pan["y0"] + h / 2, cz), (w, h, dz), (0.8 * parpadeo, 0.85 * parpadeo, 0.9), 0.0, 1.0)
        elif tipo == "ruta":
            for i, (x, y, z) in enumerate(m.get("piezas", [])):
                if i not in me["almas"]:
                    caja((x, y, z), (0.4, 0.15, 0.4), (0.5, 0.52, 0.55), self.tiempo)
            for i, (x, y, z) in enumerate(m.get("reles", [])):
                on = i in me["reles"]
                caja((x, y, z), (0.5, 0.8, 0.3), (0.3, 0.32, 0.3))
                caja((x, y + 0.45, z), (0.12, 0.12, 0.32), (0.3, 0.7, 1.0) if on else (0.6, 0.1, 0.1), 0.0, 1.0)
            if "antena" in m and me["construida"]:
                x, z = m["antena"]
                g = self.fis.altura(x, z)
                caja((x, g + 3.0, z), (0.18, 6.0, 0.18), (0.5, 0.5, 0.52))
                caja((x, g + 6.1, z), (0.25, 0.25, 0.25), (1.0, 0.2, 0.2), 0.0, 1.0 if int(self.tiempo * 2) % 2 else 0.2)
                caja((x, g + 0.4, z), (1.2, 0.8, 0.8), (0.35, 0.37, 0.3))
        elif tipo == "hacienda":
            for i, (x, y, z) in enumerate(m.get("altares", [])):
                caja((x, y + 0.4, z), (1.2, 0.8, 0.6), (0.4, 0.36, 0.32))
                n = me["almas"].get(i)
                if n is not None and n is not True:
                    lleno = min(1.0, n / 12)
                    caja((x, y + 0.85 + lleno * 0.4, z), (0.1, 0.1 + lleno * 0.8, 0.1), (0.4, 0.7, 1.0), 0.0, 1.0)
            if me["reliquia"] and "reliquia" in m:
                x, y, z = m["reliquia"]
                caja((x, y + 0.3 * math.sin(self.tiempo * 2), z), (0.4, 0.6, 0.4), (0.95, 0.8, 0.25), self.tiempo, 1.0)
