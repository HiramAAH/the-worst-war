"""Modo Battle royale ("Último en pie"): todos contra todos hasta que quede uno.

Mecanicas:
  * todos empiezan en un avion que cruza el mapa; cada quien salta cuando quiere (caida libre y paracaidas);
  * se aterriza solo con una pistola: el resto se saquea del suelo (armas con accesorios de la armeria,
    municion por familia, chaleco, casco, botiquines, vendas, granadas y accesorios sueltos);
  * una zona circular se cierra por fases y hace dano fuera de ella;
  * los bots saltan, saquean, huyen de la zona, se pelean entre ellos y van por el ruido de los disparos;
  * los caidos sueltan todo su equipo.

Cada soldado tiene su propio "equipo" (id unico), asi el resto del juego (balas, IA, ruido) los trata
como enemigos entre si sin cambios.
"""
import math
import random
from collections import defaultdict

import numpy as np
import pygame

from . import armeria, ia
from .armas import ARMAS, Arma
from .campana import _ConqVacia, _mat_caja, _modelo_avion, vestir
from .config import FOV_BASE, MILITARES, NARCOS, SENSIBILIDAD
from .mat import Ry, Rz, S, T, a_columnas, direccion, normalizar
from .modelos import apariencia_civil, empaquetar, piezas_arma
from .partida import Partida
from .personaje import ALIAS, APELLIDOS, Soldado
from .vehiculos import Vehiculo

RIVALES = [9, 19, 29, 39, 49, 59]
ALTURA_AVION = 150.0
VEL_AVION = 36.0
CAIDA_LIBRE = 30.0           # m/s de bajada en caida libre
VEL_LIBRE = 16.0             # m/s de desplazamiento en caida libre
CAIDA_PARACAIDAS = 5.5
VEL_PARACAIDAS = 12.0
ABRIR = 55.0                 # el paracaidas se abre solo a esta altura
# fases de la zona: (espera, cierre, radio final como fraccion del mapa, dano por segundo fuera)
FASES = [(110, 60, 0.55, 1.0), (60, 45, 0.32, 2.0), (50, 40, 0.18, 4.0), (40, 35, 0.09, 7.0),
         (30, 30, 0.035, 11.0), (20, 30, 0.0, 16.0)]
MAX_ARMAS = 3

# armas del botin: nivel (0 comun .. 4 legendario), peso de aparicion
NIVEL_ARMA = {"pistola": 0, "revolver": 0, "pistola_auto": 1, "pistola_pesada": 1, "subfusil": 1, "escopeta": 1,
              "pdw": 2, "cuerno_corto": 2, "carabina": 2, "escopeta_auto": 2, "rifle": 3, "cuerno": 3,
              "bullpup": 3, "batalla": 3, "tirador": 3, "dmr": 4, "ametralladora": 4, "antimaterial": 4}
PESO_NIVEL = [30, 28, 20, 14, 5]
RAREZA = ["Común", "Poco común", "Raro", "Épico", "Legendario"]
COLOR_RAREZA = [(0.78, 0.78, 0.76), (0.3, 0.9, 0.35), (0.3, 0.6, 1.0), (0.72, 0.35, 1.0), (1.0, 0.72, 0.15)]
FAMILIA = {"pistola": "ligera", "pistola_auto": "ligera", "pistola_pesada": "ligera", "revolver": "ligera",
           "subfusil": "ligera", "pdw": "ligera", "rifle": "media", "carabina": "media", "bullpup": "media",
           "cuerno": "media", "cuerno_corto": "media", "batalla": "media", "ametralladora": "media",
           "tirador": "pesada", "dmr": "pesada", "antimaterial": "pesada", "escopeta": "cartuchos",
           "escopeta_auto": "cartuchos"}
NOMBRE_FAMILIA = {"ligera": "Munición ligera", "media": "Munición media", "pesada": "Munición pesada",
                  "cartuchos": "Cartuchos"}
CANT_FAMILIA = {"ligera": 30, "media": 30, "pesada": 10, "cartuchos": 12}
COLOR_FAMILIA = {"ligera": (0.85, 0.75, 0.3), "media": (0.35, 0.75, 0.4), "pesada": (0.35, 0.5, 0.95),
                 "cartuchos": (0.9, 0.3, 0.25)}
NOMBRE_ITEM = {"chaleco": "Chaleco balístico", "casco": "Casco", "botiquin": "Botiquín", "vendas": "Vendas",
               "granada": "Granada de fragmentación"}
# objetos que no son armas: peso de aparicion
OTROS = [("mun", 34), ("chaleco", 7), ("casco", 7), ("botiquin", 9), ("vendas", 10), ("granada", 7), ("acc", 8)]
# accesorios sueltos (ranura, accesorio)
ACC_SUELTOS = [("mira", "punto_rojo"), ("mira", "holografica"), ("mira", "prisma_2x"), ("mira", "combate_4x"),
               ("boca", "silenciador"), ("boca", "compensador"), ("boca", "apagallamas"), ("bajo", "vertical"),
               ("bajo", "angular"), ("lateral", "laser"), ("lateral", "linterna"), ("cargador", "extendido"),
               ("culata", "precision")]
LUGARES_BUENOS = ("base_militar", "comisaria", "armeria", "carcel", "hospital")


def _elegir(tabla):
    tot = sum(p for _, p in tabla)
    r = random.uniform(0, tot)
    for it, p in tabla:
        r -= p
        if r <= 0:
            return it
    return tabla[-1][0]


def nombre_item(it):
    t = it["tipo"]
    if t == "arma":
        return it["arma"].nombre
    if t == "mun":
        return f"{NOMBRE_FAMILIA[it['fam']]} ×{it['cant']}"
    if t == "acc":
        return armeria.ACCESORIOS[it["acc"]]["nombre"]
    if t in ("vendas", "granada", "botiquin") and it.get("cant", 1) > 1:
        return f"{NOMBRE_ITEM[t]} ×{it['cant']}"
    return NOMBRE_ITEM[t]


def detalle_arma(tipo):
    """Accesorios distintos a los de fabrica, en texto."""
    clave = tipo.clave
    if clave not in armeria.COMPATIBLES:
        return ""
    _, cfg = armeria.leer_modelo(tipo.modelo or clave)
    fab = armeria.defecto(clave)
    return ", ".join(armeria.nombre_acc(clave, cfg[r]).lower() for r in armeria.RANURAS
                     if r in cfg and cfg[r] != fab[r])


class PartidaRoyale(Partida):
    sin_fin = True       # el fin lo decide _fin_zombies (gancho de Partida)

    # =============================================================== creacion
    def _crear_soldados(self):
        cfg = self.config
        n = int(cfg.get("rivales", 39))
        xmin, xmax, zmin, zmax = self.nivel.limites
        cx, cz = (xmin + xmax) / 2, (zmin + zmax) / 2
        nombres = Partida._nombres(ALIAS + APELLIDOS, n)
        j = Soldado(MILITARES, cx, cz, 0.0, "Tú", "fusilero", "royale")
        j.nombre = "Tú"
        try:
            from . import perfiles
            if perfiles.ACTUAL:
                j.nombre = perfiles.ACTUAL.get("nombre", "Tú")[:16]
        except Exception:
            pass
        bots = []
        for i in range(n):
            r = random.random()
            s = Soldado(MILITARES if r < 0.35 else NARCOS, cx, cz, 0.0, nombres[i], "fusilero", "royale")
            if r > 0.75:
                vestir(s, apariencia_civil(random.choice(["hombre", "mujer"])))
            s.equipo = 100 + i
            bots.append(s)
        for s in [j] + bots:
            self._equipo_inicial(s)
            s.ia = ia.EstadoIA("royale", cx, cz, 0.0)
            s.br = "avion"
            s.br_bajas = 0
            s.br_agresivo = random.random()
        self.militares = [j]
        self.narcos = bots
        self.soldados = []              # se llena conforme saltan del avion
        self.pasajeros = [j] + bots

    def _equipo_inicial(self, s):
        a = Arma(ARMAS["pistola"])
        a.reserva = 45
        s.armas = [a]
        s.idx_arma = 0
        s.frag = 0
        s.gas = 0
        s.vendas = 1
        s.botiquines = 0
        s.chaleco = False
        s.casco = False

    def _iniciar_guerra(self):
        cfg = self.config
        self.modo = "royale"
        # el jugador es militares[0]: su pistola trae menos reserva que la de los bots
        self.militares[0].armas[0].reserva = 15
        self.tam = {MILITARES: 1, NARCOS: len(self.narcos)}
        self.nivel.vista = min(self.nivel.vista, 85.0)      # la IA ve menos lejos: hay tiempo de saquear
        self.total_br = 1 + len(self.narcos)
        self.conq = _ConqVacia()
        self.moral = defaultdict(lambda: 1.0)
        self.t_mortero = defaultdict(float)
        self.despliegue_sel = 0
        self.t_despliegue = 0.0
        self.botin = []
        self.mun_j = defaultdict(int)       # municion del jugador sin arma de esa familia
        self.puesto = None
        self.asesino = None
        self.t_zona_aviso = 0.0
        self.fuera_zona = 0.0
        self.avion = None
        self.vehiculos = []
        ad = self.nivel.apocalipsis or {}
        lista = list(ad.get("vehiculos", [])) or [(v[0], v[1], v[2], v[3]) for v in self.nivel.vehiculos]
        for tipo, x, z, yaw in lista[:8]:
            self.vehiculos.append(Vehiculo(tipo, x, z, yaw, MILITARES, self.fis))
        # zona
        xmin, xmax, zmin, zmax = self.nivel.limites
        self.mitad = min(xmax - xmin, zmax - zmin) / 2
        cx, cz = (xmin + xmax) / 2, (zmin + zmax) / 2
        r0 = math.hypot(xmax - xmin, zmax - zmin) / 2 + 5
        self.zona = dict(cx=cx, cz=cz, r=r0, cx0=cx, cz0=cz, r0=r0, cx1=cx, cz1=cz, r1=r0, fase=-1,
                         estado="espera", t=0.0, dps=0.0)
        self._siguiente_fase()

    # =============================================================== inicio
    def comenzar(self):
        self.preview = False
        self.audio.ambiente("avion", 0.45)
        self.audio.reproducir("radio", None, 0.8)
        self._generar_botin()
        self._precargar()
        self._iniciar_avion()
        self.anunciar(f"ÚLTIMO EN PIE · {self.total_br} JUGADORES", 4.5)

    def nombre_rol(self, s):
        return "Superviviente"

    def decir(self, s, texto, forzar=False):
        if s.es_jugador and forzar:
            super().decir(s, texto, forzar)

    def gritar(self, s):
        pass

    # =============================================================== botin
    def _punto_libre(self, x, z, r=3):
        c = self.nav.libre_cercana(*self.nav.a_celda(x, z), r)
        if c is None:
            return None
        return self.nav.centro(*c)

    def _generar_botin(self):
        n = self.nivel
        ad = n.apocalipsis or {}
        xmin, xmax, zmin, zmax = n.limites
        lugares = list(ad.get("lugares", []))
        conts = list(ad.get("contenedores", []))
        n_spots = int(70 + 5.5 * self.total_br)
        spots = []
        if conts:
            random.shuffle(conts)
            for ct in conts[:int(n_spots * 0.75)]:
                p = self._punto_libre(ct["x"], ct["z"], 3)
                if p is None:
                    continue
                lug = lugares[ct["lugar"]] if isinstance(ct.get("lugar"), int) and ct["lugar"] < len(lugares) else {}
                spots.append((p[0], p[1], 1 if lug.get("tipo") in LUGARES_BUENOS else 0))
        calientes = [(p.get("x", 0), p.get("z", 0)) for p in (n.puntos or [])]
        calientes += [(a[0], a[1]) for a in (list(n.militares) + list(n.narcos))[:12]]
        intentos = 0
        while len(spots) < n_spots and intentos < n_spots * 30:
            intentos += 1
            if calientes and random.random() < 0.35:
                hx, hz = random.choice(calientes)
                x, z = hx + random.uniform(-25, 25), hz + random.uniform(-25, 25)
            else:
                x, z = random.uniform(xmin + 6, xmax - 6), random.uniform(zmin + 6, zmax - 6)
            if not (xmin + 3 < x < xmax - 3 and zmin + 3 < z < zmax - 3):
                continue
            if not self.nav.es_libre(*self.nav.a_celda(x, z)):
                continue
            spots.append((x, z, 0))
        for x, z, bueno in spots:
            k = random.random()
            if k < 0.42 or bueno:
                it = self._item_arma(self._arma_aleatoria(bueno))
                self._soltar(it, x, z)
                fam = FAMILIA[it["arma"].clave]
                self._soltar(dict(tipo="mun", fam=fam, cant=CANT_FAMILIA[fam]), x + 0.5, z + 0.3)
                if random.random() < 0.3:
                    self._soltar(self._item_otro(), x - 0.4, z + 0.5)
            else:
                for i in range(1 + (random.random() < 0.35)):
                    self._soltar(self._item_otro(), x + i * 0.6, z)

    def _arma_aleatoria(self, bueno=0):
        tabla = [(k, PESO_NIVEL[min(4, v + bueno)] / sum(1 for w in NIVEL_ARMA.values() if w == v))
                 for k, v in NIVEL_ARMA.items()]
        return _elegir(tabla)

    def _item_arma(self, clave, nivel_acc=None):
        if nivel_acc is None:
            nivel_acc = _elegir([(0, 55), (1, 30), (2, 15)])
        cfg = self.presets_br.get(clave, [{}])[nivel_acc] if clave in self.presets_br else {}
        tipo = armeria.tipo_modificado(clave, cfg) if clave in armeria.COMPATIBLES else ARMAS[clave]
        rareza = min(4, NIVEL_ARMA.get(clave, 0) + (1 if nivel_acc >= 1 else 0))
        return dict(tipo="arma", arma=tipo, cargador=tipo.cargador, reserva=tipo.cargador, rareza=rareza)

    def _item_otro(self):
        t = _elegir(OTROS)
        if t == "mun":
            fam = _elegir([("ligera", 3), ("media", 4), ("pesada", 1.2), ("cartuchos", 1.5)])
            return dict(tipo="mun", fam=fam, cant=CANT_FAMILIA[fam], rareza=0)
        if t == "acc":
            r, acc = random.choice(ACC_SUELTOS)
            return dict(tipo="acc", ranura=r, acc=acc, rareza=2 if r == "mira" else 1)
        rar = {"chaleco": 2, "casco": 1, "botiquin": 1, "vendas": 0, "granada": 1}[t]
        cant = 2 if t == "vendas" else 1
        return dict(tipo=t, cant=cant, rareza=rar)

    def _soltar(self, it, x, z, y=None):
        if y is None:
            p = self._punto_libre(x, z, 2)
            if p is not None:
                x, z = p
            y = self.fis.altura(x, z)
        it.setdefault("rareza", 0)
        it.update(x=float(x), z=float(z), y=float(y), yaw=random.uniform(0, 2 * math.pi))
        self.botin.append(it)
        return it

    def _precargar(self):
        """Construye de una vez las mallas de las armas del botin (no trabar la partida al verlas)."""
        for clave, lista in self.presets_br.items():
            for cfg in lista:
                piezas_arma(armeria.clave_modelo(clave, cfg))
        piezas_arma("pistola")

    @property
    def presets_br(self):
        if not hasattr(self, "_presets_br"):
            p = {}
            for clave in armeria.ORDEN_ARMERIA:
                comp = armeria.COMPATIBLES.get(clave)
                if not comp:
                    continue
                fab = armeria.defecto(clave)
                ligero, completo = {}, {}
                for r, ops in comp.items():
                    otras = [o for o in ops if o != fab[r]]
                    if not otras:
                        continue
                    if r in ("mira", "boca"):
                        ligero[r] = random.choice(otras)
                    completo[r] = random.choice(otras) if random.random() < 0.8 else fab[r]
                if "mira" in ligero:
                    completo["mira"] = ligero["mira"]
                p[clave] = [{}, ligero, completo]
            self._presets_br = p
        return self._presets_br

    def botin_cercano(self, s, radio=2.0):
        mejor, md = None, radio * radio
        for it in self.botin:
            dx, dz = it["x"] - s.x, it["z"] - s.z
            d2 = dx * dx + dz * dz
            if d2 < md and abs(it["y"] - s.y) < 2.2:
                mejor, md = it, d2
        return mejor

    def _apuntado(self, j, radio=2.4):
        """Objeto del suelo al que mira el jugador (o el mas cercano)."""
        ojo = j.ojo()
        d = j.direccion()
        mejor, mp = None, -1.0
        for it in self.botin:
            dx, dz = it["x"] - j.x, it["z"] - j.z
            if dx * dx + dz * dz > radio * radio or abs(it["y"] - j.y) > 2.2:
                continue
            v = np.array((it["x"], it["y"] + 0.1, it["z"])) - ojo
            n = float(np.linalg.norm(v)) or 1.0
            p = float(v @ d) / n - n * 0.02
            if p > mp:
                mejor, mp = it, p
        return mejor

    # ------------------------------------------------------------- tomar
    def tomar(self, s, it):
        """s recoge it. Devuelve un texto (o None si no lo quiso)."""
        t = it["tipo"]
        txt = nombre_item(it)
        if t == "arma":
            tipo = it["arma"]
            fam = FAMILIA.get(tipo.clave)
            igual = next((a for a in s.armas if a.tipo is tipo), None)
            if igual is not None:
                igual.reserva += it["cargador"] + it["reserva"]
                txt = f"Munición de {tipo.nombre} +{it['cargador'] + it['reserva']}"
            else:
                a = Arma(tipo)
                a.cargador = min(tipo.cargador, it["cargador"])
                a.reserva = it["reserva"]
                if s.es_jugador and fam and self.mun_j[fam]:
                    a.reserva += self.mun_j[fam]
                    self.mun_j[fam] = 0
                if not s.es_jugador:
                    a.reserva = max(a.reserva, tipo.cargador * 3)
                if len(s.armas) < MAX_ARMAS:
                    s.armas.append(a)
                    s.cambiar_arma(len(s.armas) - 1)
                else:
                    i = s.idx_arma if s.es_jugador else min(range(len(s.armas)),
                                                              key=lambda k: NIVEL_ARMA.get(s.armas[k].tipo.clave, 0))
                    vieja = s.armas[i]
                    vieja.cancelar_recarga()
                    s.armas[i] = a
                    s.idx_arma = i
                    s.t_cambio = 0.45
                    self._soltar(dict(tipo="arma", arma=vieja.tipo, cargador=vieja.cargador, reserva=vieja.reserva,
                                      rareza=self._rareza_tipo(vieja.tipo)), s.x + 0.4, s.z + 0.4, y=s.y)
                det = detalle_arma(tipo)
                if det:
                    txt += f" ({det})"
        elif t == "mun":
            fam = it["fam"]
            armas = [a for a in s.armas if FAMILIA.get(a.tipo.clave) == fam]
            if armas:
                a = s.arma if s.arma in armas else armas[0]
                a.reserva += it["cant"]
            elif s.es_jugador:
                self.mun_j[fam] += it["cant"]
            else:
                return None
        elif t == "chaleco":
            if s.chaleco:
                return None
            s.chaleco = True
        elif t == "casco":
            if s.casco:
                return None
            s.casco = True
        elif t == "botiquin":
            s.botiquines += it.get("cant", 1)
        elif t == "vendas":
            s.vendas += it.get("cant", 2)
        elif t == "granada":
            s.frag += it.get("cant", 1)
        elif t == "acc":
            res = self._montar(s, it["ranura"], it["acc"])
            if res is None:
                return None
            txt = res
        if it in self.botin:
            self.botin.remove(it)
        return txt

    def _montar(self, s, ranura, acc):
        """Monta un accesorio suelto en el arma actual (o en otra compatible)."""
        orden = [s.idx_arma] + [i for i in range(len(s.armas)) if i != s.idx_arma]
        for i in orden:
            a = s.armas[i]
            clave = a.tipo.clave
            comp = armeria.COMPATIBLES.get(clave, {})
            if acc not in comp.get(ranura, ()):
                continue
            _, cfg = armeria.leer_modelo(a.tipo.modelo or clave)
            if cfg.get(ranura) == acc:
                continue
            cfg = dict(cfg)
            cfg[ranura] = acc
            armeria._cambiar_tipo(a, armeria.tipo_modificado(clave, cfg))
            return f"{armeria.nombre_acc(clave, acc)} montado en {a.tipo.nombre}"
        return None

    @staticmethod
    def _rareza_tipo(tipo):
        extra = 1 if detalle_arma(tipo) else 0
        return min(4, NIVEL_ARMA.get(tipo.clave, 0) + extra)

    def _soltar_todo(self, v):
        """Al caer, el equipo queda alrededor del cuerpo."""
        items = []
        for a in v.armas:
            if a.tipo.herramienta or a.tipo.proyectil:
                continue
            items.append(dict(tipo="arma", arma=a.tipo, cargador=a.cargador, reserva=a.reserva,
                              rareza=self._rareza_tipo(a.tipo)))
        if v.es_jugador:
            for fam, n in self.mun_j.items():
                if n:
                    items.append(dict(tipo="mun", fam=fam, cant=n))
        if v.chaleco:
            items.append(dict(tipo="chaleco", rareza=2))
        if v.casco:
            items.append(dict(tipo="casco", rareza=1))
        if getattr(v, "botiquines", 0):
            items.append(dict(tipo="botiquin", cant=v.botiquines, rareza=1))
        if v.frag:
            items.append(dict(tipo="granada", cant=v.frag, rareza=1))
        if v.vendas:
            items.append(dict(tipo="vendas", cant=v.vendas))
        y = v.y if abs(v.y - self.fis.altura(v.x, v.z)) < 1.5 else None
        for k, it in enumerate(items):
            ang = k * 2.4
            r = 0.5 + 0.18 * k
            self._soltar(it, v.x + math.cos(ang) * r, v.z + math.sin(ang) * r, y=y)

    # =============================================================== avion y caida
    def _iniciar_avion(self):
        xmin, xmax, zmin, zmax = self.nivel.limites
        cx, cz = (xmin + xmax) / 2, (zmin + zmax) / 2
        a = random.uniform(0, 2 * math.pi)
        dx, dz = math.sin(a), math.cos(a)
        off = random.uniform(-0.3, 0.3) * self.mitad
        ox, oz = cx - dz * off, cz + dx * off
        largo = math.hypot(xmax - xmin, zmax - zmin) / 2 + 20
        alt = max(self.fis.altura(ox + dx * t, oz + dz * t) for t in np.linspace(-largo, largo, 40))
        self.avion = dict(x0=ox - dx * largo, z0=oz - dz * largo, dx=dx, dz=dz, largo=2 * largo,
                          y=alt + ALTURA_AVION, t=0.0)
        self._pos_avion()
        # abriendo el paracaidas al salir se planea hasta ~300 m: los bots se reparten por todo el mapa
        alcance = (ALTURA_AVION - 10) / CAIDA_PARACAIDAS * VEL_PARACAIDAS * 0.85
        for s in self.pasajeros:
            s.x, s.z, s.y = self.avion["x"], self.avion["z"], self.avion["y"]
            s.yaw = a
            s.pitch = -0.35
            if s.es_jugador:
                continue
            # cada bot elige donde caer: un punto con botin cerca del recorrido
            for _ in range(25):
                u = random.uniform(0.12, 0.9) * self.avion["largo"]
                px, pz = self.avion["x0"] + dx * u, self.avion["z0"] + dz * u
                lado = random.uniform(-alcance, alcance) * random.choice((0.35, 0.8, 1.0))
                tx, tz = px - dz * lado, pz + dx * lado
                if not (xmin + 8 < tx < xmax - 8 and zmin + 8 < tz < zmax - 8):
                    continue
                if self.botin and random.random() < 0.8:
                    it = min(random.sample(self.botin, min(12, len(self.botin))),
                             key=lambda b: (b["x"] - tx) ** 2 + (b["z"] - tz) ** 2)
                    if math.hypot(it["x"] - px, it["z"] - pz) < alcance and math.hypot(it["x"] - tx, it["z"] - tz) < 40:
                        tx, tz = it["x"], it["z"]
                p = self._punto_libre(tx, tz, 4)
                if p is None:
                    continue
                s.br_u = max(0.0, u - random.uniform(0, 15))
                s.br_destino = p
                break
            else:
                s.br_u = random.uniform(0.2, 0.9) * self.avion["largo"]
                s.br_destino = None

    def _pos_avion(self):
        a = self.avion
        a["x"] = a["x0"] + a["dx"] * a["t"]
        a["z"] = a["z0"] + a["dz"] * a["t"]

    def saltar(self, s):
        a = self.avion
        if s not in self.pasajeros:
            return
        self.pasajeros.remove(s)
        s.x = a["x"] + random.uniform(-2, 2)
        s.z = a["z"] + random.uniform(-2, 2)
        s.y = a["y"] - 3.0
        s.br = "caida"
        s.paracaidas = False
        s.br_dir = (0.0, 0.0)
        if not s.es_jugador:
            s.control = self._control_caida
        self.soldados.append(s)
        if s.es_jugador:
            self.audio.ambiente(self.nivel.sonido, 0.3)
            self.audio.reproducir("paracaidas", None, 0.9)
            self.anunciar("¡SALTASTE! · WASD planear · ESPACIO abrir paracaídas", 3.0)

    def _control_caida(self, b, dt):
        """IA durante la caida: el movimiento lo hace _caidas."""
        dest = getattr(b, "br_destino", None)
        if dest is None:
            b.br_dir = (0.0, 0.0)
            return
        dx, dz = dest[0] - b.x, dest[1] - b.z
        d = math.hypot(dx, dz)
        if d < 2.0:
            b.br_dir = (0.0, 0.0)
        else:
            k = min(1.0, d / 12.0)
            b.br_dir = (dx / d * k, dz / d * k)
            b.yaw = math.atan2(dx, dz)
        # abre antes si en caida libre ya no llegaria (planea mas)
        alt = b.y - self.fis.altura(b.x, b.z)
        if not b.paracaidas and d > max(0.0, alt - ABRIR) / CAIDA_LIBRE * VEL_LIBRE + \
                ABRIR / CAIDA_PARACAIDAS * VEL_PARACAIDAS:
            b.paracaidas = True

    def _avion(self, dt):
        a = self.avion
        if a is None:
            return
        a["t"] += VEL_AVION * dt
        self._pos_avion()
        fin = a["t"] >= a["largo"]
        for s in list(self.pasajeros):
            s.x, s.z, s.y = a["x"], a["z"], a["y"]
            if fin or (not s.es_jugador and a["t"] >= s.br_u):
                self.saltar(s)
        if fin:
            self.avion = None

    def _caidas(self, dt):
        xmin, xmax, zmin, zmax = self.nivel.limites
        for s in self.soldados:
            if getattr(s, "br", "suelo") != "caida":
                continue
            suelo = self.fis.altura(s.x, s.z)
            if not s.paracaidas and s.y - suelo < ABRIR:
                s.paracaidas = True
                if s.es_jugador:
                    self.audio.reproducir("paracaidas", None, 1.0)
            vy = CAIDA_PARACAIDAS if s.paracaidas else CAIDA_LIBRE
            vel = VEL_PARACAIDAS if s.paracaidas else VEL_LIBRE
            ux, uz = s.br_dir
            s.x = min(xmax - 2, max(xmin + 2, s.x + ux * vel * dt))
            s.z = min(zmax - 2, max(zmin + 2, s.z + uz * vel * dt))
            s.vx, s.vz = ux * vel, uz * vel
            s.y -= vy * dt
            if s.vivo and s.y <= self.fis.altura(s.x, s.z) + 0.05:
                self._aterrizar(s)

    def _aterrizar(self, s):
        p = self._punto_libre(s.x, s.z, 6)
        if p is not None:
            s.x, s.z = p
        s.y = self.fis.altura(s.x, s.z)
        s.br = "suelo"
        s.paracaidas = False
        s.vx = s.vz = 0.0
        s.control = None
        s.ia.guardia = (s.x, s.z)
        s.ia.destino = None
        s.ia.ruta = []
        s.ia.t_paseo = 0.0
        self.audio.reproducir("paso", s.ojo(), vol=1.0, alcance=20)
        if s.es_jugador:
            self.temblor = max(self.temblor, 0.4)
            self.anunciar("EN TIERRA · busca armas y equipo [E]", 2.5)

    # =============================================================== zona
    def _siguiente_fase(self):
        z = self.zona
        z["fase"] += 1
        if z["fase"] >= len(FASES):
            z["estado"] = "final"
            return
        espera, cierre, frac, dps = FASES[z["fase"]]
        z["cx0"], z["cz0"], z["r0"] = z["cx"], z["cz"], z["r"]
        r1 = frac * self.mitad
        # el nuevo centro cae dentro del circulo actual, en un lugar caminable
        xmin, xmax, zmin, zmax = self.nivel.limites
        for _ in range(40):
            ang = random.uniform(0, 2 * math.pi)
            dmax = max(0.0, min(z["r"], self.mitad) - r1) * 0.85
            dd = math.sqrt(random.random()) * dmax
            x, zz = z["cx"] + math.cos(ang) * dd, z["cz"] + math.sin(ang) * dd
            if not (xmin + r1 * 0.5 < x < xmax - r1 * 0.5 and zmin + r1 * 0.5 < zz < zmax - r1 * 0.5):
                continue
            if z["fase"] >= 3 and not self.nav.es_libre(*self.nav.a_celda(x, zz)):
                continue
            break
        else:
            x, zz = z["cx"], z["cz"]
        z.update(cx1=x, cz1=zz, r1=r1, estado="espera", t=espera, cierre=cierre, dps_sig=dps)
        if z["fase"] > 0 and not self.preview:
            self.anunciar(f"NUEVA ZONA · FASE {z['fase'] + 1} · se cierra en {int(espera)} s", 3.5)
            self.audio.reproducir("zona", None, 0.8)

    def _zona(self, dt):
        z = self.zona
        if z["estado"] == "espera":
            z["t"] -= dt
            if z["t"] <= 0:
                z["estado"] = "cierre"
                z["t"] = z["cierre"]
                z["dps"] = z["dps_sig"]
                self.anunciar("¡LA ZONA SE ESTÁ CERRANDO!", 3.0)
                self.audio.reproducir("zona", None, 1.0)
        elif z["estado"] == "cierre":
            z["t"] -= dt
            k = 1.0 - max(0.0, z["t"]) / z["cierre"]
            z["cx"] = z["cx0"] + (z["cx1"] - z["cx0"]) * k
            z["cz"] = z["cz0"] + (z["cz1"] - z["cz0"]) * k
            z["r"] = z["r0"] + (z["r1"] - z["r0"]) * k
            if z["t"] <= 0:
                self._siguiente_fase()
        # dano fuera
        if z["dps"] <= 0:
            return
        for s in self.soldados:
            if not s.vivo or getattr(s, "br", "suelo") == "avion":
                continue
            d = math.hypot(s.x - z["cx"], s.z - z["cz"])
            if d <= z["r"]:
                continue
            s.vida -= z["dps"] * dt
            if s.es_jugador:
                self.dano_pantalla = min(0.7, self.dano_pantalla + dt * 0.6)
            if s.vida <= 0:
                if s.derribado:
                    s.derribado = False
                self.matar(s, None, "zona", np.array((0.0, 0.0, 1.0)))

    def fuera_de_zona(self, s):
        z = self.zona
        return math.hypot(s.x - z["cx"], s.z - z["cz"]) > z["r"]

    # =============================================================== IA (ganchos de ia.py)
    def _centro_objetivo(self):
        z = self.zona
        if z["estado"] == "cierre" or (z["estado"] == "espera" and z["t"] < 35) or z["estado"] == "final":
            return z["cx1"], z["cz1"], z["r1"]
        return z["cx"], z["cz"], z["r"]

    def _paso_hacia(self, b, cx, cz, largo=40.0):
        """Punto caminable a lo mas a `largo` m en direccion a (cx, cz) (rutas cortas en mapas grandes)."""
        dx, dz = cx - b.x, cz - b.z
        d = math.hypot(dx, dz) or 1.0
        k = min(1.0, largo / d)
        x, z = b.x + dx * k, b.z + dz * k
        p = self._punto_libre(x, z, 6)
        return p if p is not None else (cx, cz)

    def zona_urgente(self, b, dt):
        """Fuera de la zona y sin enemigo encima: corre hacia adentro."""
        z = self.zona
        if z["dps"] <= 0 or not self.fuera_de_zona(b):
            return False
        obj = b.ia.objetivo
        if obj is not None and b.ia.t_sin_ver < 0.8 and (obj.x - b.x) ** 2 + (obj.z - b.z) ** 2 < 15 ** 2:
            return False
        dest = b.ia.__dict__.get("br_paso")
        if dest is None or math.hypot(dest[0] - b.x, dest[1] - b.z) < 3 or random.random() < dt * 0.3:
            dest = self._paso_hacia(b, z["cx"], z["cz"])
            b.ia.br_paso = dest
        b.agachado = False
        ia._ir_a(b, self, dest, dt, 4.6, umbral=2.0)
        return True

    def br_cazar(self, b):
        """Ir tras un ruido o un enemigo que se perdio de vista: solo los bien armados o los agresivos."""
        mejor = max((NIVEL_ARMA.get(a.tipo.clave, 0) for a in b.armas), default=0)
        if b.vida < 45:
            return False
        return mejor >= 2 or b.br_agresivo > 0.8 or self.vivos() <= 6

    def _quiere(self, b, it):
        t = it["tipo"]
        if t == "arma":
            mejor = max((NIVEL_ARMA.get(a.tipo.clave, 0) for a in b.armas), default=-1)
            return NIVEL_ARMA.get(it["arma"].clave, 0) > mejor or len(b.armas) < 2
        if t == "mun":
            return any(FAMILIA.get(a.tipo.clave) == it["fam"] and a.reserva < a.tipo.cargador * 3 for a in b.armas)
        if t == "chaleco":
            return not b.chaleco
        if t == "casco":
            return not b.casco
        if t == "botiquin":
            return b.botiquines < 2
        if t == "granada":
            return b.frag < 2
        if t == "vendas":
            return b.vendas < 3
        return False

    def ia_royale(self, b, dt):
        st = b.ia
        # curarse si esta tranquilo
        if b.vida < 65 and b.botiquines > 0 and b.accion is None:
            if self.iniciar_accion(b, "autocurar", 3.0):
                return
        cx, cz, r = self._centro_objetivo()
        d = math.hypot(b.x - cx, b.z - cz)
        if d > r * 0.85 and r > 2:
            dest = st.__dict__.get("br_paso")
            if dest is None or math.hypot(dest[0] - b.x, dest[1] - b.z) < 3:
                dest = self._paso_hacia(b, cx, cz)
                st.br_paso = dest
            b.agachado = False
            if ia._ir_a(b, self, dest, dt, 3.8 if d - r < 60 else 4.4, umbral=2.0):
                st.br_paso = None
            return
        # saqueo
        it = st.__dict__.get("br_item")
        if it is not None and (it not in self.botin or random.random() < dt * 0.04):
            it = st.br_item = None
        st.t_buscar = st.__dict__.get("t_buscar", 0.0) - dt
        if it is None and st.t_buscar <= 0:
            st.t_buscar = random.uniform(1.2, 2.4)
            mejor, md = None, 42.0 ** 2
            for x in self.botin:
                dx, dz = x["x"] - b.x, x["z"] - b.z
                d2 = dx * dx + dz * dz
                if d2 < md and abs(x["y"] - b.y) < 3 and self._quiere(b, x):
                    if math.hypot(x["x"] - cx, x["z"] - cz) > r:
                        continue
                    mejor, md = x, d2
            it = st.br_item = mejor
        if it is not None:
            b.agachado = False
            if math.hypot(it["x"] - b.x, it["z"] - b.z) < 1.3:
                b.mover(self.fis, 0, 0, dt, 0)
                if self._quiere(b, it):
                    self.tomar(b, it)
                st.br_item = None
                st.t_buscar = 0.4
            else:
                ia._ir_a(b, self, (it["x"], it["z"]), dt, 3.4, umbral=1.0)
            return
        # paseo dentro de la zona
        st.t_paseo -= dt
        if st.destino is None or st.t_paseo <= 0:
            st.t_paseo = random.uniform(8, 18)
            st.destino = None
            for _ in range(8):
                ang = random.uniform(0, 2 * math.pi)
                rr = min(r * 0.7, 45.0) * math.sqrt(random.random())
                x, z = b.x + math.cos(ang) * rr, b.z + math.sin(ang) * rr
                if math.hypot(x - cx, z - cz) > r * 0.8:
                    continue
                if self.nav.es_libre(*self.nav.a_celda(x, z)):
                    st.destino = (x, z)
                    break
            b.agachado = random.random() < 0.25
        if st.destino is not None and not ia._ir_a(b, self, st.destino, dt, 1.7 if b.agachado else 2.6):
            return
        st.t_mirar -= dt
        if st.t_mirar <= 0:
            st.t_mirar = random.uniform(1.5, 4)
            st.yaw_obj = b.yaw + random.uniform(-1.6, 1.6)
        ia.orientar(b, st.yaw_obj, 0.0, dt, 1.8)
        b.mover(self.fis, 0, 0, dt, 0)

    # =============================================================== heridas y bajas
    def derribar(self, v, atacante, d):
        # sin escuadra no hay quien te levante: caer es morir
        self.matar(v, atacante, "torso", d)

    def _acciones(self, dt):
        fin = [s for s in self.soldados if s.accion is not None and s.accion["tipo"] == "autocurar" and s.activo
               and s.accion["t"] + dt >= s.accion["total"]]
        super()._acciones(dt)
        for s in fin:
            if s.accion is None:
                s.botiquines = max(0, s.botiquines - 1)
                if s.es_jugador:
                    self.anunciar("CURADO +45", 1.5)

    def matar(self, v, atacante, zona, d, arma=None, dist=0.0, origen=None):
        if not v.vivo:
            return
        if getattr(v, "br", "suelo") == "caida":
            v.br = "suelo"
            v.paracaidas = False
            v.y = self.fis.altura(v.x, v.z)
            v.control = None
        vivos_antes = self.vivos()
        super().matar(v, atacante, zona, d, arma=arma, dist=dist, origen=origen)
        if zona == "zona" and self.feed:
            self.feed[-1][4] = "la zona"
        v.br_puesto = vivos_antes
        if atacante is not None and atacante is not v:
            atacante.br_bajas = getattr(atacante, "br_bajas", 0) + 1
            if atacante.es_jugador:
                self.stats["bajas_jugador"] += 1
                self.stats["abatidos"] += 1
                self.anunciar(f"ELIMINASTE A {v.nombre.upper()} · quedan {self.vivos()}", 2.0)
        if v.es_jugador:
            self.puesto = vivos_antes
            self.asesino = (atacante.nombre if atacante is not None and atacante is not v
                            else ("la zona" if zona == "zona" else ""))
        self._soltar_todo(v)
        v.armas = [Arma(ARMAS["manos"])]
        v.idx_arma = 0
        v.chaleco = v.casco = False
        v.botiquines = v.frag = v.vendas = 0

    def vivos(self):
        return sum(1 for s in self.soldados if s.vivo) + len(self.pasajeros)

    def _transferir(self):
        """El jugador cayo: no hay otra camara, se acaba la partida."""
        self.estado = "derrota"
        self.t_estado = 0.0
        p = self.puesto or self.vivos() + 1
        self.anunciar(f"ELIMINADO · PUESTO #{p} DE {self.total_br}", 6.0)

    def _fin_zombies(self, dt):
        if self.estado == "jugando":
            if self.jugador.vivo and self.vivos() <= 1:
                self.estado = "victoria"
                self.t_estado = 0.0
                self.puesto = 1
                self.audio.reproducir("radio", None, 0.9)
                self.anunciar("¡ÚLTIMO EN PIE! · VICTORIA", 6.0)
        elif self.estado in ("victoria", "derrota"):
            self.t_estado += dt
            if self.t_estado > 5.0:
                self.terminada = True

    # =============================================================== control del jugador
    def controlar(self, e, dt):
        j = self.jugador
        br = getattr(j, "br", "suelo")
        if br == "avion":
            j.yaw -= e.dx * SENSIBILIDAD
            j.pitch = max(-1.2, min(0.6, j.pitch - e.dy * SENSIBILIDAD))
            self.prompt = "[ESPACIO / E] Saltar del avión"
            if pygame.K_SPACE in e.pulsadas or pygame.K_e in e.pulsadas:
                self.saltar(j)
            return
        if br == "caida":
            j.yaw -= e.dx * SENSIBILIDAD
            j.pitch = max(-1.45, min(1.0, j.pitch - e.dy * SENSIBILIDAD))
            t = e.teclas
            adel = int(t[pygame.K_w]) - int(t[pygame.K_s])
            lat = int(t[pygame.K_d]) - int(t[pygame.K_a])
            fx, fz = j.adelante()
            rx, rz = j.derecha()
            mx, mz = fx * adel + rx * lat, fz * adel + rz * lat
            n = math.hypot(mx, mz)
            j.br_dir = (mx / n, mz / n) if n else (0.0, 0.0)
            if pygame.K_SPACE in e.pulsadas and not j.paracaidas:
                j.paracaidas = True
                self.audio.reproducir("paracaidas", None, 1.0)
            alt = j.y - self.fis.altura(j.x, j.z)
            self.prompt = "" if j.paracaidas else f"[ESPACIO] Abrir paracaídas · {int(alt)} m"
            return
        it = self._apuntado(j) if j.vehiculo is None and not j.derribado else None
        if it is not None and pygame.K_e in e.pulsadas:
            e.pulsadas.discard(pygame.K_e)
            txt = self.tomar(j, it)
            if txt:
                self.audio.reproducir("equipar", None, 0.7)
                self.notas_br = [txt, 2.5]
            else:
                self.audio.reproducir("vacio", None, 0.5)
                self.notas_br = ["No lo necesitas" if it["tipo"] != "acc" else "No es compatible con tus armas", 1.6]
            it = self._apuntado(j)
        if pygame.K_h in e.pulsadas and j.vehiculo is None and not j.derribado:
            if j.botiquines > 0 and j.vida < 100:
                self.iniciar_accion(j, "autocurar", 3.0)
            elif j.botiquines <= 0:
                self.anunciar("SIN BOTIQUINES", 1.2)
        super().controlar(e, dt)
        if it is not None and not self.prompt and j.accion is None:
            nombre = nombre_item(it)
            if it["tipo"] == "arma":
                det = detalle_arma(it["arma"])
                nombre += f" · {RAREZA[it['rareza']]}" + (f" · {det}" if det else "")
                if len(j.armas) >= MAX_ARMAS and not any(a.tipo is it["arma"] for a in j.armas):
                    nombre += f"  (cambia tu {j.arma.tipo.nombre})"
            self.prompt = f"[E] {nombre}"

    def camara(self):
        j = self.jugador
        if getattr(j, "br", "suelo") == "avion" and self.avion is not None and self.estado == "jugando":
            a = self.avion
            d = direccion(j.yaw, j.pitch)
            piv = np.array((a["x"], a["y"], a["z"]))
            return piv - d * 30 + np.array((0.0, 6.0, 0.0)), d, np.array((0.0, 1.0, 0.0))
        return super().camara()

    # =============================================================== bucle
    def actualizar(self, dt, entrada=None):
        if not self.preview and self.estado in ("jugando", "caido"):
            self._avion(dt)
            self._caidas(dt)
            self._zona(dt)
            nb = getattr(self, "notas_br", None)
            if nb:
                nb[1] -= dt
                if nb[1] <= 0:
                    self.notas_br = None
        super().actualizar(dt, entrada)
        if not self.preview:
            j = self.jugador
            self.fuera_zona = 1.0 if (j.vivo and getattr(j, "br", "") == "suelo" and self.fuera_de_zona(j)
                                      and self.zona["dps"] > 0) else 0.0
            if getattr(j, "br", "") == "caida":
                self.fov += (FOV_BASE + 12 - self.fov) * min(1.0, dt * 3)

    # =============================================================== escena
    def escena(self, ancho, alto, orbita=False):
        e = super().escena(ancho, alto, orbita)
        if self.preview or orbita:
            return e
        if getattr(self.jugador, "br", "") == "avion":
            e["vm"] = e["vp_vm"] = None
        # desde el avion o en caida la niebla del nivel taparia el suelo: se aclara con la altura
        alt = e["cam_pos"][1] - self.fis.altura(e["cam_pos"][0], e["cam_pos"][2])
        if alt > 15:
            k = min(1.0, (alt - 15) / 90)
            e["niebla_dens"] = e["niebla_dens"] * (1 - 0.8 * k)
        ojo = e["cam_pos"]
        Ms, Cs = [], []
        # avion
        a = self.avion
        if a is not None:
            global _AVION
            if _AVION is None:
                _AVION = _modelo_avion()
            G = (T(a["x"], a["y"], a["z"]) @ Ry(math.atan2(a["dx"], a["dz"]))).astype("f4")
            Ms.append(G @ _AVION[0])
            Cs.append(_AVION[1])
        # paracaidas
        for s in self.soldados:
            if getattr(s, "br", "suelo") != "caida" or not s.paracaidas:
                continue
            col = _color_tela(id(s))
            G = T(s.x, s.y, s.z) @ Ry(s.yaw)
            Ms.append((G @ T(0, 4.6, 0) @ S(3.6, 0.3, 2.0)).astype("f4")[None])
            Cs.append(np.array([(*col, 0.0)], "f4"))
            for lx in (-1.6, 1.6):
                Ms.append((G @ T(lx * 0.55, 3.1, 0) @ Rz(math.atan2(lx * 0.9, 3.0)) @ S(0.02, 3.2, 0.02))
                          .astype("f4")[None])
                Cs.append(np.array([(0.85, 0.85, 0.82, 0.0)], "f4"))
        # botin cercano
        lejos2 = 55.0 ** 2
        for it in self.botin:
            dx, dz = it["x"] - ojo[0], it["z"] - ojo[2]
            if dx * dx + dz * dz > lejos2:
                continue
            m, c = _malla_item(it, self.tiempo)
            Ms.append(m)
            Cs.append(c)
        # muro de la zona
        m, c = self._muro_zona(ojo)
        if m is not None:
            Ms.append(m)
            Cs.append(c)
        if Ms:
            M = np.concatenate(Ms).astype("f4")
            C = np.concatenate(Cs).astype("f4")
            datos = np.concatenate([a_columnas(M), C], axis=1)
            e["cajas"] = datos if e.get("cajas") is None else np.concatenate([e["cajas"], datos])
        return e

    def _muro_zona(self, ojo):
        z = self.zona
        r = z["r"]
        if r < 1.0:
            return None, None
        cx, cz = z["cx"], z["cz"]
        dcam = math.hypot(ojo[0] - cx, ojo[2] - cz)
        if abs(dcam - r) > 170:
            return None, None
        paso = 4.0
        n = max(12, int(2 * math.pi * r / paso))
        ang_cam = math.atan2(ojo[2] - cz, ojo[0] - cx)
        # solo el arco cercano a la camara
        arco = min(math.pi, 175.0 / max(r, 1.0))
        k0 = int((ang_cam - arco) / (2 * math.pi) * n)
        k1 = int((ang_cam + arco) / (2 * math.pi) * n)
        base = self.fis.altura(cx, cz)
        Ms = []
        alto = 70.0
        ancho = 2 * math.pi * r / n
        fase = self.tiempo * 0.35
        for k in range(k0, k1 + 1):
            ang = k / n * 2 * math.pi
            x, zz = cx + math.cos(ang) * r, cz + math.sin(ang) * r
            yaw = math.atan2(math.cos(ang), -math.sin(ang))
            G = T(x, base, zz) @ Ry(yaw)
            Ms.append(G @ T(0, alto / 2 - 10, 0) @ S(0.11, alto, 0.11))
            for h in range(-1, 8):
                y = ((h * 8.0 + fase * 8.0) % 72.0) - 10.0
                Ms.append(G @ T(0, y, 0) @ S(ancho, 0.1, 0.05))
        if not Ms:
            return None, None
        M = np.stack(Ms).astype("f4")
        # azul saturado y poco emisivo: se distingue tanto contra edificios como contra el cielo claro
        C = np.tile(np.array([(0.08, 0.28, 0.95, 0.45)], "f4"), (len(Ms), 1))
        return M, C


_AVION = None
_TELAS = [(0.9, 0.35, 0.2), (0.2, 0.5, 0.9), (0.95, 0.8, 0.2), (0.3, 0.75, 0.35), (0.85, 0.85, 0.82),
          (0.7, 0.3, 0.8)]
_CACHE_ITEM = {}


def _color_tela(i):
    return _TELAS[(i // 16) % len(_TELAS)]


def _caja(cx, cy, cz, sx, sy, sz, col, emis=0.0):
    return _mat_caja(cx, cy, cz, sx, sy, sz), (*col, emis)


def _forma(tipo, it):
    """Piezas locales (matriz, color) de un objeto que no es arma."""
    if tipo == "mun":
        fc = COLOR_FAMILIA[it["fam"]]
        return [_caja(0, 0.08, 0, 0.32, 0.16, 0.22, (0.3, 0.33, 0.24)),
                _caja(0, 0.08, 0.112, 0.33, 0.05, 0.01, fc, 0.3)]
    if tipo == "chaleco":
        return [_caja(0, 0.05, 0, 0.5, 0.1, 0.58, (0.22, 0.25, 0.2)),
                _caja(0, 0.11, 0.1, 0.36, 0.04, 0.2, (0.18, 0.2, 0.16))]
    if tipo == "casco":
        return [_caja(0, 0.09, 0, 0.27, 0.16, 0.3, (0.26, 0.3, 0.22)),
                _caja(0, 0.02, 0, 0.31, 0.03, 0.34, (0.22, 0.25, 0.19))]
    if tipo == "botiquin":
        return [_caja(0, 0.08, 0, 0.32, 0.16, 0.22, (0.92, 0.92, 0.9)),
                _caja(0, 0.165, 0, 0.16, 0.012, 0.05, (0.85, 0.1, 0.1), 0.2),
                _caja(0, 0.165, 0, 0.05, 0.012, 0.16, (0.85, 0.1, 0.1), 0.2)]
    if tipo == "vendas":
        return [_caja(-0.06, 0.05, 0, 0.1, 0.1, 0.12, (0.93, 0.92, 0.88)),
                _caja(0.07, 0.05, 0.02, 0.1, 0.1, 0.12, (0.93, 0.92, 0.88))]
    if tipo == "granada":
        return [_caja(0, 0.06, 0, 0.08, 0.12, 0.08, (0.2, 0.26, 0.16)),
                _caja(0, 0.135, 0, 0.03, 0.03, 0.03, (0.5, 0.5, 0.48)),
                _caja(0.12, 0.06, 0.05, 0.08, 0.12, 0.08, (0.2, 0.26, 0.16))]
    # accesorio
    return [_caja(0, 0.04, 0, 0.12, 0.08, 0.2, (0.08, 0.08, 0.09)),
            _caja(0, 0.09, 0.07, 0.05, 0.03, 0.03, (0.2, 0.5, 0.9), 0.5)]


def _malla_item(it, tiempo):
    t = it["tipo"]
    if t == "arma":
        clave = it["arma"].modelo or it["arma"].clave
        if ("arma", clave) not in _CACHE_ITEM:
            _CACHE_ITEM[("arma", clave)] = empaquetar(piezas_arma(clave))
        loc = _CACHE_ITEM[("arma", clave)]
        G = (T(it["x"], it["y"] + 0.06, it["z"]) @ Ry(it["yaw"]) @ Rz(math.pi / 2)).astype("f4")
    else:
        k = (t, it.get("fam", ""))
        if k not in _CACHE_ITEM:
            _CACHE_ITEM[k] = empaquetar(_forma(t, it))
        loc = _CACHE_ITEM[k]
        G = (T(it["x"], it["y"], it["z"]) @ Ry(it["yaw"])).astype("f4")
    Ms = [G @ loc[0]]
    Cs = [loc[1]]
    # brillo de rareza: un disco en el suelo y, en lo raro, una columna de luz
    rz = it.get("rareza", 0)
    col = COLOR_RAREZA[rz]
    pulso = 0.35 + 0.15 * math.sin(tiempo * 3 + it["x"])
    Ms.append(_mat_caja(it["x"], it["y"] + 0.008, it["z"], 0.55, 0.008, 0.55, it["yaw"])[None])
    Cs.append(np.array([(*col, pulso)], "f4"))
    if rz >= 3:
        Ms.append(_mat_caja(it["x"], it["y"] + 1.6, it["z"], 0.035, 3.2, 0.035)[None])
        Cs.append(np.array([(*col, 1.2)], "f4"))
    return np.concatenate(Ms), np.concatenate(Cs)


def mapas_royale():
    from .apocalipsis import fabrica_apocalipsis
    from .niveles import NIVELES

    def ciudad():
        n = fabrica_apocalipsis()
        n.descripcion = "Ciudad abandonada del valle: casas, bodegas, base militar y cárcel para saquear."
        n.nombre = "San Judas del Valle"
        return n
    return [ciudad] + [f for f in NIVELES if f.__name__ != "nivel_casa"]


MAPAS_ROYALE = mapas_royale()
