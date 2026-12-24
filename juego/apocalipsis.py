"""Modo Apocalipsis: supervivencia zombi en mundo abierto (San Judas del Valle).

Mecanicas (simplificadas):
  * reloj de juego: 1 minuto real = 1 hora de juego; ciclo de dia y noche con luz interpolada;
  * hambre, sed, energia, resistencia e infeccion (las mordidas pueden infectar; el suero cura);
  * saqueo de muebles (E mantenido) con tablas por tipo de mueble y de lugar;
  * armas cuerpo a cuerpo con durabilidad, armas de fuego con municion por calibre;
  * zombis que vagan, oyen (disparos, carreras, motores), ven (menos de noche, mas con linterna) y cazan;
    poblacion dinamica alrededor del jugador, hordas y el helicoptero que atrae a los muertos;
  * dormir en camas, coches con gasolina, rescate por radio y secretos (calaveritas, bunker, maniqui...).

El mapa (juego/mapa_apocalipsis.py) llena Nivel.apocalipsis con:
  inicio, lugares, contenedores, camas, vehiculos, zonas, hordas, secretos, rescate.
"""
import math
import random

import numpy as np
import pygame

from . import ia
from .armas import ARMAS, Arma
from .campana import _ConqVacia, _mat_caja, _modelo_heli, vestir
from .config import MILITARES, NARCOS
from .gore import SANGRE_COL, SANGRE_OSC
from .mat import Rx, Ry, S, T, a_columnas, normalizar
from .modelos import apariencia_civil, apariencia_zombie
from .partida import Partida
from .personaje import Soldado
from .vehiculos import Vehiculo

DENSIDADES = [("Baja", 30), ("Normal", 55), ("Alta", 85), ("Infestada", 120)]
DIFICULTADES_AP = [
    # nombre, prob. corredor, prob. velocista nocturno, dano del golpe, prob. de infeccion por golpe
    ("Superviviente", 0.0, 0.0, 9.0, 0.05),
    ("Normal", 0.1, 0.05, 13.0, 0.10),
    ("Pesadilla", 0.3, 0.25, 19.0, 0.18),
]
VEL_RELOJ = 60.0          # segundos de juego por segundo real
CALIBRE = {"pistola": "9mm", "subfusil": "9mm", "revolver": ".357", "escopeta": "cal. 12", "rifle": "5.56",
           "carabina": "5.56", "cuerno": "7.62", "tirador": ".308", "ametralladora": "5.56"}
NOMBRE_ITEM = {"comida": "Comida", "agua": "Agua", "vendas": "Vendas", "analgesico": "Analgésicos",
               "antibiotico": "Antibióticos", "suero": "Suero experimental", "bateria": "Batería de auto",
               "gasolina": "Bidón de gasolina"}
COMIDAS = ["Lata de frijoles", "Bolsa de papas", "Pan dulce", "Atún en lata", "Carne seca", "Galletas",
           "Chiles en lata", "Sopa instantánea", "Fruta", "Chocolate"]
BEBIDAS = ["Botella de agua", "Refresco", "Jugo de caja", "Garrafón pequeño", "Bebida deportiva"]
NOMBRE_MUEBLE = {"refri": "refrigerador", "alacena": "alacena", "armario": "armario", "cajon": "cajonera",
                 "estante": "estante", "mostrador": "mostrador", "caja": "caja", "botiquin": "botiquín",
                 "casillero": "casillero", "armero": "armero", "escritorio": "escritorio", "cajuela": "cajuela"}
LOOT = {
    "refri": [("comida", 5), ("agua", 5), ("nada", 3)],
    "alacena": [("comida", 6), ("agua", 2), ("analgesico", 1), ("arma:sarten", 0.8), ("arma:cuchillo_cocina", 1),
                ("nada", 3)],
    "armario": [("vendas", 2), ("arma:bate", 0.8), ("mun:9mm", 1), ("arma:pistola", 0.35), ("analgesico", 1),
                ("nada", 4)],
    "cajon": [("vendas", 2), ("analgesico", 2), ("mun:9mm", 1), ("bateria", 0.3), ("arma:cuchillo_cocina", 0.8),
              ("arma:revolver", 0.15), ("nada", 4)],
    "estante": [("comida", 5), ("agua", 4), ("vendas", 1), ("bateria", 0.6), ("nada", 2)],
    "mostrador": [("comida", 2), ("agua", 2), ("mun:9mm", 1), ("arma:pistola", 0.3), ("nada", 3)],
    "caja": [("arma:tubo", 1), ("arma:martillo", 1), ("gasolina", 1), ("bateria", 0.8), ("comida", 1),
             ("mun:5.56", 0.5), ("nada", 3)],
    "botiquin": [("vendas", 4), ("analgesico", 3), ("antibiotico", 2), ("suero", 0.12), ("nada", 1)],
    "casillero": [("mun:9mm", 3), ("arma:pistola", 1), ("vendas", 1), ("arma:tubo", 0.5), ("mun:cal. 12", 1),
                  ("arma:escopeta", 0.3), ("nada", 2)],
    "armero": [("arma:escopeta", 2), ("arma:rifle", 1.4), ("arma:pistola", 2), ("arma:revolver", 1),
               ("arma:cuerno", 0.6), ("arma:tirador", 0.4), ("arma:subfusil", 0.6), ("mun:cal. 12", 3),
               ("mun:5.56", 3), ("mun:9mm", 3), ("mun:.308", 1), ("mun:7.62", 1), ("mun:.357", 1)],
    "escritorio": [("analgesico", 1), ("bateria", 0.6), ("mun:9mm", 0.6), ("comida", 1), ("nada", 4)],
    "cajuela": [("gasolina", 2), ("arma:tubo", 1), ("arma:bate", 0.7), ("bateria", 1), ("agua", 1), ("comida", 1),
                ("nada", 3)],
}
EXTRA_LUGAR = {
    "ferreteria": [("arma:hacha", 1.2), ("arma:machete", 1.4), ("arma:martillo", 1), ("gasolina", 0.6)],
    "taller": [("bateria", 2), ("gasolina", 1.5), ("arma:tubo", 1)],
    "gasolinera": [("gasolina", 2), ("comida", 1.5), ("agua", 1.5)],
    "supermercado": [("comida", 4), ("agua", 3)],
    "centro_comercial": [("comida", 2), ("agua", 2), ("arma:bate", 0.6)],
    "farmacia": [("analgesico", 2), ("antibiotico", 2), ("vendas", 2)],
    "hospital": [("antibiotico", 2), ("vendas", 2), ("suero", 0.35)],
    "comisaria": [("mun:9mm", 2), ("mun:cal. 12", 1), ("arma:pistola", 0.6), ("arma:escopeta", 0.4)],
    "armeria": [("mun:9mm", 2), ("mun:cal. 12", 2), ("mun:.308", 1), ("arma:tirador", 0.4)],
    "base_militar": [("arma:rifle", 1), ("mun:5.56", 3), ("suero", 0.4), ("comida", 1.5), ("vendas", 1.5),
                     ("arma:cuerno", 0.3), ("arma:ametralladora", 0.08)],
    "bar": [("agua", 2), ("arma:bate", 0.8), ("arma:revolver", 0.2)],
    "restaurante": [("comida", 3), ("arma:cuchillo_cocina", 1), ("arma:sarten", 1)],
    "escuela": [("comida", 1), ("analgesico", 1), ("arma:bate", 0.6)],
}
CANTIDAD = {"comida": (1, 2), "agua": (1, 2), "vendas": (1, 3), "analgesico": (1, 2), "antibiotico": (1, 2),
            "suero": (1, 1), "bateria": (1, 1), "gasolina": (1, 1), "9mm": (8, 20), ".357": (6, 12),
            "cal. 12": (4, 10), "5.56": (15, 30), "7.62": (15, 30), ".308": (5, 10)}
TOPE = {"comida": 14, "agua": 12, "analgesico": 10, "antibiotico": 8, "suero": 3, "bateria": 2, "gasolina": 3}
MAX_ARMAS = 6
EPITAFIO = ["«Aquí descansa el Cabo que sobrevivió al Cine Esplendor.",
            "Nunca encontró la salida del Ruta de la Niebla.",
            "Vino a San Judas por unas carnitas. Se quedó para siempre.»"]
TELE = ["...ALERTA DE EMERGENCIA... Valle de San Judas en cuarentena...",
        "...los sobrevivientes deben dirigirse a la estación de radio y llamar en la frecuencia de rescate...",
        "...se requiere una batería de auto para el transmisor de emergencia...",
        "...las calaveritas de azúcar... cinco... la Catrina cuida a quien las junta...",
        "...no salgan de noche. Repito: no salgan de noche..."]


def _rnd_peso(tabla):
    tot = sum(p for _, p in tabla)
    r = random.uniform(0, tot)
    for it, p in tabla:
        r -= p
        if r <= 0:
            return it
    return tabla[-1][0]


def _interp(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b))


# luz por hora del dia: (hora, cielo, niebla, sol_color, ambiente, altura del sol)
LUZ_HORAS = [
    (0.0, (0.02, 0.025, 0.04), 0.018, (0.24, 0.28, 0.42), (0.12, 0.13, 0.19), -0.9),
    (5.0, (0.025, 0.03, 0.045), 0.018, (0.24, 0.28, 0.42), (0.12, 0.13, 0.19), -0.9),
    (6.4, (0.6, 0.5, 0.52), 0.012, (1.1, 0.72, 0.52), (0.3, 0.29, 0.34), 0.12),
    (8.5, (0.64, 0.7, 0.8), 0.008, (1.25, 1.1, 0.92), (0.42, 0.43, 0.48), 0.45),
    (12.5, (0.6, 0.69, 0.82), 0.0065, (1.32, 1.2, 1.02), (0.46, 0.46, 0.5), 0.85),
    (16.5, (0.68, 0.66, 0.64), 0.007, (1.26, 1.0, 0.76), (0.4, 0.4, 0.44), 0.5),
    (19.0, (0.56, 0.38, 0.34), 0.01, (1.1, 0.55, 0.36), (0.28, 0.25, 0.3), 0.12),
    (20.3, (0.03, 0.035, 0.055), 0.017, (0.24, 0.28, 0.42), (0.12, 0.13, 0.19), -0.9),
    (24.0, (0.02, 0.025, 0.04), 0.018, (0.24, 0.28, 0.42), (0.12, 0.13, 0.19), -0.9),
]


class PartidaApocalipsis(Partida):
    sin_fin = True

    # =============================================================== creacion
    def _crear_soldados(self):
        ad = self.nivel.apocalipsis or {}
        inicio = ad.get("inicio") or self.nivel.militares
        x, z, yaw = random.choice(inicio)
        j = Soldado(MILITARES, x, z, yaw, "Sobreviviente", "fusilero", "militar")
        self.sexo_j = random.choice(["hombre", "mujer"])
        vestir(j, apariencia_civil(self.sexo_j))
        j.armas = [Arma(ARMAS["manos"]), Arma(ARMAS["cuchillo_cocina"])]
        j.idx_arma = 1
        j.frag = 0
        j.gas = 0
        j.vendas = 1
        j.y = self.fis.altura(x, z)
        j.ia = ia.EstadoIA("militar", x, z, yaw)
        self.militares.append(j)
        self.soldados = list(self.militares)

    def _iniciar_guerra(self):
        ad = self.nivel.apocalipsis or {}
        cfg = self.config
        self.modo = "apocalipsis"
        self.tam = {MILITARES: 1, NARCOS: 0}
        self.conq = _ConqVacia()
        self.orden = "seguir"
        self.despliegue_sel = 0
        self.t_despliegue = 0.0
        dens_i = int(cfg.get("densidad", 1)) % len(DENSIDADES)
        dif_i = int(cfg.get("dif_ap", 1)) % len(DIFICULTADES_AP)
        self.densidad = DENSIDADES[dens_i][1]
        self.dif = DIFICULTADES_AP[dif_i]
        # reloj
        h = self.nivel.hora
        self.reloj = h[0] * 3600 + h[1] * 60 + h[2]
        self.dia = 1
        self.fecha_iso = "2027-10-01"
        # supervivencia
        self.hambre = 85.0
        self.sed = 80.0
        self.energia = 90.0
        self.resistencia = 100.0
        self.infeccion = None        # dict(t, total, sintomas)
        self.inv = dict(comida=1, agua=1, analgesico=0, antibiotico=0, suero=0, bateria=0, gasolina=0)
        self.mun = {}                # calibre -> balas
        self.matados = 0
        self.causa = ""
        self.inventario_abierto = False
        self.registrados = set()
        self.notas = []              # [texto, t]  (mensajes de saqueo)
        self.accion_c = None
        self.dormir = None           # dict(t, horas)
        self.t_cansancio_msg = 0.0
        # mundo
        self.lugares = list(ad.get("lugares", []))
        self.contenedores = list(ad.get("contenedores", []))
        self.camas = [tuple(cm) for cm in ad.get("camas", [])]
        self.zonas_d = list(ad.get("zonas", []))
        self.puntos_horda = [tuple(p) for p in ad.get("hordas", [])]
        self.secretos = [dict(sc, hecho=False) for sc in ad.get("secretos", [])]
        self.rescate = dict(ad.get("rescate") or {})
        self.rescate_estado = None  # None | "llamado" | "llegando" | "aterrizado" | "hecho"
        self.t_rescate = 0.0
        self.calaveritas = 0
        self.maniqui = None
        for sc in self.secretos:
            if sc["tipo"] == "maniqui":
                self.maniqui = dict(x=sc["x"], z=sc["z"], y=sc.get("y", 0.0), yaw=0.0, pasos=0, visto=True)
        # zombis
        self.campo_j = None
        self.t_campo_j = 0.0
        self.campos_ruido = {}       # clave -> (campo, t)
        self.ruidos_ap = []          # [x, z, radio, t]
        self.t_gen = 0.0
        self.t_horda = random.uniform(240, 420)
        self.helis = []
        self.t_heli_evento = random.uniform(1.4, 2.6) * 24 * 60   # segundos reales (dias 2-3)
        self.heli_evento = None
        self.t_ruido_pasos = 0.0
        # vehiculos conducibles con gasolina
        self.vehiculos = []
        for tipo, x, z, yaw in ad.get("vehiculos", []):
            v = Vehiculo(tipo, x, z, yaw, MILITARES, self.fis)
            v.gasolina = random.uniform(0.08, 0.7)
            self.vehiculos.append(v)
        # cadaveres preexistentes en las calles (mundo muerto)
        self.t_cadaveres = 0.0

    def comenzar(self):
        self.preview = False
        self.audio.ambiente(self.nivel.sonido, 0.3)
        self.anunciar("SAN JUDAS DEL VALLE · DÍA 1", 5.0)
        self.notas.append(["Busca comida, agua y algo con qué defenderte. [E] registrar · [I] inventario", 9.0])
        # una primera poblacion lejos del jugador
        for _ in range(int(self.densidad * 0.6)):
            self._generar_zombie(r_min=35, r_max=110, visible_ok=False)

    # =============================================================== guardado
    def puede_guardar(self):
        j = self.jugador
        return (not self.preview and j.vivo and not self.terminada and self.estado == "jugando"
                and self.dormir is None and self.rescate_estado != "hecho")

    def exportar(self):
        """Estado del mundo y del sobreviviente en un dict serializable a JSON."""
        j = self.jugador
        x, z, yaw = j.x, j.z, j.yaw
        if j.vehiculo is not None:
            v = j.vehiculo
            x, z = v.x + math.cos(v.yaw) * 2.6, v.z - math.sin(v.yaw) * 2.6
        armas = [[a.tipo.clave, int(a.cargador), int(a.reserva)] for a in j.armas]
        return dict(
            version=1, fecha=__import__("time").strftime("%Y-%m-%d %H:%M"),
            config=dict(densidad=int(self.config.get("densidad", 1)), dif_ap=int(self.config.get("dif_ap", 1))),
            reloj=float(self.reloj), dia=int(self.dia), t_partida=float(self.t_partida),
            hambre=float(self.hambre), sed=float(self.sed), energia=float(self.energia),
            resistencia=float(self.resistencia), infeccion=dict(self.infeccion) if self.infeccion else None,
            inv=dict(self.inv), mun=dict(self.mun), matados=int(self.matados), registrados=sorted(self.registrados),
            secretos=[bool(sc["hecho"]) for sc in self.secretos], calaveritas=int(self.calaveritas),
            maniqui=dict(self.maniqui) if self.maniqui else None,
            rescate_estado=self.rescate_estado, t_rescate=float(self.t_rescate),
            t_heli_evento=float(self.t_heli_evento), t_horda=float(self.t_horda), linterna=bool(self.linterna),
            stats=dict(self.stats),
            jugador=dict(x=float(x), z=float(z), yaw=float(yaw), vida=float(j.vida), sangrado=float(j.sangrado),
                         vendas=int(j.vendas), armas=armas, idx_arma=int(j.idx_arma), sexo=self.sexo_j),
            vehiculos=[dict(x=float(v.x), z=float(v.z), yaw=float(v.yaw), gasolina=float(getattr(v, "gasolina", 0.0)),
                            vida=float(v.vida), destruido=bool(v.destruido)) for v in self.vehiculos],
        )

    def importar(self, d):
        """Restaura una partida guardada (llamar despues de comenzar())."""
        j = self.jugador
        for s in list(self.narcos):
            self._quitar(s)
        self.reloj = float(d.get("reloj", self.reloj))
        self.dia = int(d.get("dia", 1))
        self.t_partida = float(d.get("t_partida", 0.0))
        for k in ("hambre", "sed", "energia", "resistencia"):
            setattr(self, k, float(d.get(k, getattr(self, k))))
        self.infeccion = dict(d["infeccion"]) if d.get("infeccion") else None
        self.inv.update({k: int(v) for k, v in d.get("inv", {}).items()})
        self.mun = {k: int(v) for k, v in d.get("mun", {}).items()}
        self.matados = int(d.get("matados", 0))
        self.registrados = {int(i) for i in d.get("registrados", []) if 0 <= int(i) < len(self.contenedores)}
        for sc, hecho in zip(self.secretos, d.get("secretos", [])):
            sc["hecho"] = bool(hecho)
        self.calaveritas = int(d.get("calaveritas", 0))
        if d.get("maniqui") and self.maniqui is not None:
            self.maniqui.update(d["maniqui"])
        est = d.get("rescate_estado")
        self.t_rescate = float(d.get("t_rescate", 0.0))
        if est in ("llegando", "aterrizado"):
            # el helicoptero vuelve a aproximarse al cargar
            est, self.t_rescate = "llamado", 20.0
        self.rescate_estado = est if est in (None, "llamado") else None
        self.t_heli_evento = float(d.get("t_heli_evento", self.t_heli_evento))
        self.t_horda = float(d.get("t_horda", self.t_horda))
        self.linterna = bool(d.get("linterna", False))
        for k, v in d.get("stats", {}).items():
            self.stats[k] = v
        dj = d.get("jugador", {})
        if dj.get("sexo") in ("hombre", "mujer") and dj["sexo"] != self.sexo_j:
            self.sexo_j = dj["sexo"]
            vestir(j, apariencia_civil(self.sexo_j))
        x, z = float(dj.get("x", j.x)), float(dj.get("z", j.z))
        if not self.nav.es_libre(*self.nav.a_celda(x, z)):
            # punto libre mas cercano (por si quedo dentro de un mueble o coche)
            mejor = None
            for r in range(1, 12):
                for k in range(16):
                    a = k * math.pi / 8
                    px, pz = x + math.cos(a) * r * 0.75, z + math.sin(a) * r * 0.75
                    if self.nav.es_libre(*self.nav.a_celda(px, pz)):
                        mejor = (px, pz)
                        break
                if mejor:
                    break
            if mejor:
                x, z = mejor
        j.x, j.z = x, z
        j.y = self.fis.altura(x, z)
        j.yaw = float(dj.get("yaw", j.yaw))
        j.vida = max(1.0, float(dj.get("vida", j.vida)))
        j.sangrado = float(dj.get("sangrado", 0.0))
        j.vendas = int(dj.get("vendas", j.vendas))
        armas = []
        for clave, carg, res in dj.get("armas", []):
            if clave in ARMAS:
                a = Arma(ARMAS[clave])
                a.cargador, a.reserva = int(carg), int(res)
                armas.append(a)
        if armas:
            j.armas = armas
            j.idx_arma = max(0, min(len(armas) - 1, int(dj.get("idx_arma", 0))))
        for v, dv in zip(self.vehiculos, d.get("vehiculos", [])):
            v.x, v.z, v.yaw = float(dv["x"]), float(dv["z"]), float(dv["yaw"])
            v.y = self.fis.altura(v.x, v.z)
            v.vel = 0.0
            v.gasolina = float(dv.get("gasolina", 0.0))
            v.vida = float(dv.get("vida", v.vida))
            if dv.get("destruido"):
                v.destruido = True
                v.vida = 0.0
                v._construir(v.color, quemado=True)
        self._luz()
        self.campo_j = None
        for _ in range(int(self.densidad * 0.6)):
            self._generar_zombie(r_min=35, r_max=110, visible_ok=False)
        self.notas = []
        self.anunciar(f"SAN JUDAS DEL VALLE · DÍA {self.dia}", 4.0)
        self.nota("Partida cargada. Sigues con vida... por ahora.", 5.0)

    # =============================================================== utilidades
    @property
    def hora_f(self):
        return (self.reloj % 86400) / 3600.0

    def es_noche(self):
        h = self.hora_f
        return h >= 20.3 or h < 6.0

    def nota(self, texto, dur=4.0):
        self.notas.append([texto, dur])
        self.notas = self.notas[-6:]

    def ruido(self, x, z, radio):
        self.ruidos_ap.append([x, z, radio, 0.0])

    def disparar(self, s, d, extra=0.0):
        super().disparar(s, d, extra)
        if s.es_jugador:
            self.ruido(s.x, s.z, s.arma.tipo.ruido * 1.3)

    # =============================================================== dia y noche
    def _luz(self):
        h = self.hora_f
        for i in range(len(LUZ_HORAS) - 1):
            a, b = LUZ_HORAS[i], LUZ_HORAS[i + 1]
            if a[0] <= h <= b[0]:
                k = (h - a[0]) / max(1e-6, b[0] - a[0])
                break
        else:
            a = b = LUZ_HORAS[0]
            k = 0.0
        n = self.nivel
        n.cielo = _interp(a[1], b[1], k)
        n.niebla_dens = a[2] + (b[2] - a[2]) * k
        n.sol_color = _interp(a[3], b[3], k)
        n.ambiente = _interp(a[4], b[4], k)
        alt = a[5] + (b[5] - a[5]) * k
        ang = (h - 6.0) / 14.0 * math.pi           # el sol cruza de este a oeste
        if alt < 0:
            # luna
            sd = np.array((0.3, -1.0, 0.45))
        else:
            sd = np.array((-math.cos(ang), -max(0.15, alt), 0.35))
        n.sol_dir = tuple(sd / np.linalg.norm(sd))
        n.noche = self.es_noche()

    # =============================================================== jugador
    def controlar(self, e, dt):
        j = self.jugador
        if self.dormir is not None:
            e.pulsadas.clear()
            return
        # agotado: no puede correr
        if self.resistencia < 3 and e.teclas is not None:
            orig = e.teclas

            class _T:
                def __getitem__(self, k):
                    return False if k == pygame.K_LSHIFT else orig[k]
            e.teclas = _T()
        for k in list(e.pulsadas):
            if k == pygame.K_i:
                self.inventario_abierto = not self.inventario_abierto
                e.pulsadas.discard(k)
            elif k == pygame.K_h:
                e.pulsadas.discard(k)
                self._comer()
            elif k == pygame.K_j:
                e.pulsadas.discard(k)
                self._beber()
            elif k == pygame.K_k:
                e.pulsadas.discard(k)
                self._medicina()
            elif k == pygame.K_g and j.vehiculo is None and j.frag <= 0:
                e.pulsadas.discard(k)
        inter = None if (j.vehiculo is not None or not j.vivo) else self._interacciones(j)
        if inter is not None:
            texto, accion, mantener = inter
            if mantener:
                if e.teclas[pygame.K_e]:
                    if self.accion_c is None:
                        a = dict(tipo="apocalipsis", t=0.0, total=mantener, obj=None)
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
        # empujon con clic derecho cuando se lleva arma cuerpo a cuerpo
        if j.vehiculo is None and j.arma.tipo.herramienta in ("melee", "manos") and e.der:
            if getattr(j, "t_empuje", 0.0) <= 0 and self.resistencia > 5:
                self._empujar(j)
        super().controlar(e, dt)
        if inter is not None and j.accion is None:
            self.prompt = inter[0]
        elif self.accion_c is not None:
            self.prompt = ""

    def _accion_ap(self):
        if self.accion_c is None:
            return
        a, cb = self.accion_c
        if self.jugador.accion is a:
            return
        self.accion_c = None
        if a["t"] >= a["total"] - 1e-3:
            cb()

    def _usar_herramienta(self, j):
        h = j.arma.tipo.herramienta
        if h in ("melee", "manos"):
            self._golpear(j)
            return
        super()._usar_herramienta(j)

    def _golpear(self, j):
        arma = j.arma
        tipo = arma.tipo
        manos = tipo.herramienta == "manos"
        cad = 0.55 if manos else tipo.cadencia
        if getattr(j, "t_golpe_m", 0.0) > 0 or self.resistencia < 2:
            return
        cad *= 1.0 if self.resistencia > 25 else 1.5
        j.t_golpe_m = cad
        self.vm_golpe = 1.0
        self.resistencia = max(0.0, self.resistencia - (4 if manos else 6 + tipo.dano * 0.03))
        self.audio.reproducir("silbido", None, 0.5)
        ojo = j.ojo()
        d = j.direccion()
        alcance = 1.5 if manos else tipo.alcance
        golpeados = []
        for s in self.soldados:
            if s.clase != "zombie" or not s.vivo:
                continue
            v = s.pecho() - ojo
            dist = float(np.linalg.norm(v))
            if dist < alcance + 0.4 and float(v @ d) / max(dist, 0.01) > 0.55:
                golpeados.append((dist, s))
        golpeados.sort(key=lambda g: g[0])
        # las armas grandes pueden pegarle a dos
        maxi = 2 if tipo.clave in ("bate", "hacha", "tubo", "machete_oro") else 1
        for dist, s in golpeados[:maxi]:
            cabeza = j.pitch > -0.05 and random.random() < 0.45
            dano = 14 if manos else tipo.dano * random.uniform(0.85, 1.15)
            zona = "cabeza" if cabeza else "torso"
            punto = s.ojo() if cabeza else s.pecho()
            self.herir(s, dano * (0.6 if cabeza else 1.0), j, zona, punto, d, arma=None if manos else tipo, dist=dist)
            if s.vivo and not manos and tipo.clave in ("bate", "tubo", "sarten", "martillo") and cabeza \
                    and random.random() < 0.15:
                self.reventar_cabeza(s, d)
                self.matar(s, j, "cabeza", d)
            self._aturdir(s, d, 0.6 if manos else 1.0)
            self.ruido(j.x, j.z, 7.0)
            if not manos:
                arma.cargador -= 1
                # filos: desmiembran con facilidad
                if s.vivo is False and tipo.clave in ("machete", "hacha", "machete_oro") and random.random() < 0.5:
                    parte = random.choice(["cabeza", "brazo_d", "brazo_i"])
                    self.desprender(s, parte, d * random.uniform(3, 6) + (0, 2, 0))
                elif s.vivo and tipo.clave in ("machete", "hacha", "machete_oro") and random.random() < 0.2:
                    self.desprender(s, random.choice(["brazo_d", "brazo_i"]), d * 3 + (0, 1.5, 0))
        if golpeados:
            self.audio.reproducir("carne", golpeados[0][1].pecho(), vol=0.9, alcance=10)
            self.temblor = max(self.temblor, 0.25)
        if not manos and arma.cargador <= 0:
            self.nota(f"¡Se rompió tu {tipo.nombre.lower()}!", 3.0)
            self.audio.reproducir("impacto", None, 0.7)
            j.armas.remove(arma)
            j.idx_arma = 0
            j.t_cambio = 0.45

    def _empujar(self, j):
        j.t_empuje = 0.8
        self.vm_golpe = 0.7
        self.resistencia = max(0.0, self.resistencia - 8)
        d = j.direccion()
        for s in self.soldados:
            if s.clase != "zombie" or not s.vivo:
                continue
            v = s.pecho() - j.ojo()
            dist = float(np.linalg.norm(v))
            if dist < 1.9 and float(v @ d) / max(dist, 0.01) > 0.4:
                self._aturdir(s, d, 1.4, empuje=1.2)
                if random.random() < 0.35:
                    s.tirado = 1.6   # cae al suelo un momento

    def _aturdir(self, s, d, t, empuje=0.5):
        s.t_aturdido = max(getattr(s, "t_aturdido", 0.0), t)
        s.x, s.z = self.fis.mover(s.x, s.z, s.y, 0.3, d[0] * empuje, d[2] * empuje)

    # --- consumibles
    def _comer(self):
        if self.inv["comida"] <= 0:
            self.nota("No tienes comida.", 2.0)
            return
        if self.hambre > 95:
            self.nota("No tienes hambre.", 2.0)
            return
        self.inv["comida"] -= 1
        self.hambre = min(100.0, self.hambre + 35)
        self.audio.reproducir("equipar", None, 0.5)
        self.nota(f"Comiste: {random.choice(COMIDAS).lower()}.", 2.5)

    def _beber(self):
        if self.inv["agua"] <= 0:
            self.nota("No tienes agua.", 2.0)
            return
        if self.sed > 96:
            self.nota("No tienes sed.", 2.0)
            return
        self.inv["agua"] -= 1
        self.sed = min(100.0, self.sed + 45)
        self.audio.reproducir("equipar", None, 0.5)
        self.nota(f"Bebiste: {random.choice(BEBIDAS).lower()}.", 2.5)

    def _medicina(self):
        j = self.jugador
        if self.inv["suero"] > 0 and self.infeccion is not None:
            self.inv["suero"] -= 1
            self.infeccion = None
            self.nota("Te inyectas el suero experimental. La fiebre cede... estás curado.", 5.0)
            self.audio.reproducir("venda", None, 0.7)
            return
        if self.inv["antibiotico"] > 0 and self.infeccion is not None and not self.infeccion.get("frenada"):
            self.inv["antibiotico"] -= 1
            self.infeccion["t"] -= 3 * 3600 / VEL_RELOJ
            self.infeccion["frenada"] = True
            self.nota("Los antibióticos frenan un poco la fiebre... pero no la curan.", 4.0)
            return
        if self.inv["analgesico"] > 0 and j.vida < 100:
            self.inv["analgesico"] -= 1
            j.vida = min(100.0, j.vida + 25)
            self.nota("Tomaste analgésicos (+25 de salud).", 2.5)
            return
        self.nota("No tienes medicina útil ahora.", 2.0)

    # =============================================================== interacciones
    def _interacciones(self, j):
        cand = []
        for i, c in enumerate(self.contenedores):
            dx, dz = c["x"] - j.x, c["z"] - j.z
            if abs(dx) > 2.2 or abs(dz) > 2.2:
                continue
            d = math.hypot(dx, dz)
            if d < 2.0 and abs(c.get("y", 1.0) - (j.y + 1.0)) < 2.2:
                nombre = NOMBRE_MUEBLE.get(c["tipo"], c["tipo"])
                if i in self.registrados:
                    cand.append((d + 1.0, f"{nombre.capitalize()} (vacío)", lambda: None, 0))
                else:
                    t = 1.6 if c["tipo"] in ("armero", "caja", "cajuela") else 1.0
                    cand.append((d, f"[Mantén E] Registrar {nombre}", lambda i=i: self._registrar(i), t))
        for cx, cz in self.camas:
            d = math.hypot(cx - j.x, cz - j.z)
            if d < 2.0:
                cand.append((d + 0.3, "[E] Dormir", self._intentar_dormir, 0))
        for sc in self.secretos:
            if sc["hecho"] and sc["tipo"] not in ("lapida", "tele"):
                continue
            d = math.hypot(sc["x"] - j.x, sc["z"] - j.z)
            if d < 2.0:
                txt = {"calaverita": "[E] Tomar la calaverita", "bunker": "[Mantén E] Abrir la escotilla",
                       "lapida": "[E] Leer la lápida", "tele": "[E] Mirar la televisión"}.get(sc["tipo"])
                if txt:
                    t = 2.0 if sc["tipo"] == "bunker" else 0
                    cand.append((d, txt, lambda sc=sc: self._secreto(sc), t))
        tr = self.rescate.get("transmisor")
        if tr and self.rescate_estado is None and math.hypot(tr[0] - j.x, tr[2] - j.z) < 2.2:
            if self.inv["bateria"] > 0:
                cand.append((0.5, "[Mantén E] Conectar la batería y pedir rescate", self._llamar_rescate, 3.0))
            else:
                cand.append((0.5, "Transmisor de emergencia (sin energía · necesitas una batería de auto)",
                             lambda: None, 0))
        # gasolina para los coches
        if self.inv["gasolina"] > 0:
            for v in self.vehiculos:
                if not v.destruido and math.hypot(v.x - j.x, v.z - j.z) < 3.4 and v.gasolina < 0.95:
                    cand.append((2.0, "[Mantén E] Echar gasolina al coche", lambda v=v: self._repostar(v), 2.0))
                    break
        for lg in self.lugares:
            if lg.get("tipo") == "gasolinera" and math.hypot(lg["x"] - j.x, lg["z"] - j.z) < lg.get("radio", 10):
                if self.inv["gasolina"] < TOPE["gasolina"] and self.reloj - lg.get("t_bomba", -1e9) > 1800:
                    cand.append((3.0, "[Mantén E] Llenar un bidón en la bomba", lambda lg=lg: self._bomba(lg), 2.5))
        if not cand:
            return None
        return min(cand, key=lambda c: c[0])[1:]

    def _registrar(self, i):
        c = self.contenedores[i]
        self.registrados.add(i)
        lugar = self.lugares[c["lugar"]] if 0 <= c.get("lugar", -1) < len(self.lugares) else {}
        tabla = list(LOOT.get(c["tipo"], LOOT["caja"])) + EXTRA_LUGAR.get(lugar.get("tipo"), [])
        tiradas = random.choice((1, 1, 2, 2, 3)) + (1 if c["tipo"] in ("estante", "armero") else 0)
        hallado = []
        for _ in range(tiradas):
            it = _rnd_peso(tabla)
            r = self._dar(it)
            if r:
                hallado.append(r)
        self.audio.reproducir("equipar", None, 0.6)
        if hallado:
            self.nota("Encontraste: " + ", ".join(hallado), 4.5)
        else:
            self.nota(f"El {NOMBRE_MUEBLE.get(c['tipo'], 'mueble')} está vacío.", 2.0)

    def _dar(self, it, cantidad=None):
        j = self.jugador
        if it == "nada":
            return None
        if it.startswith("arma:"):
            clave = it[5:]
            tipo = ARMAS[clave]
            ya = j.arma_de(clave)
            if ya is not None:
                if tipo.herramienta == "melee":
                    ya.cargador = max(ya.cargador, tipo.cargador)
                    return f"{tipo.nombre} (reparado)"
                cal = CALIBRE.get(clave)
                if cal:
                    n = random.randint(*CANTIDAD.get(cal, (5, 10)))
                    self.mun[cal] = self.mun.get(cal, 0) + n
                    return f"{n} balas {cal}"
                return None
            if len(j.armas) >= MAX_ARMAS:
                return f"{tipo.nombre} (no cabe en la mochila)"
            a = Arma(tipo)
            if tipo.herramienta == "melee":
                a.cargador = int(tipo.cargador * random.uniform(0.5, 1.0))
            else:
                a.cargador = random.randint(0, tipo.cargador)
                a.reserva = 0
            j.armas.append(a)
            self.audio.reproducir("equipar", None, 0.8)
            return tipo.nombre
        if it.startswith("mun:"):
            cal = it[4:]
            n = cantidad or random.randint(*CANTIDAD.get(cal, (5, 10)))
            self.mun[cal] = self.mun.get(cal, 0) + n
            return f"{n} balas {cal}"
        n = cantidad or random.randint(*CANTIDAD.get(it, (1, 1)))
        if it == "vendas":
            j.vendas = min(12, j.vendas + n)
            return f"{n} vendas"
        tope = TOPE.get(it, 99)
        if self.inv.get(it, 0) >= tope:
            return None
        self.inv[it] = min(tope, self.inv.get(it, 0) + n)
        nombre = NOMBRE_ITEM.get(it, it)
        if it == "comida":
            nombre = random.choice(COMIDAS)
        elif it == "agua":
            nombre = random.choice(BEBIDAS)
        return f"{nombre}" + (f" ×{n}" if n > 1 else "")

    def _intentar_dormir(self):
        j = self.jugador
        cerca = [s for s in self.narcos if s.vivo and math.hypot(s.x - j.x, s.z - j.z) < 22]
        if cerca:
            self.nota("No puedes dormir con muertos tan cerca.", 2.5)
            return
        if self.energia > 70:
            self.nota("No tienes sueño.", 2.0)
            return
        horas = min(9.0, (100 - self.energia) / 11.0 + 1.0)
        self.dormir = dict(t=0.0, horas=horas, total=3.5)
        self.nota(f"Duermes... ({horas:.0f} horas)", 3.0)

    def _actualizar_sueno(self, dt):
        d = self.dormir
        d["t"] += dt
        j = self.jugador
        avance = d["horas"] * 3600 / d["total"] * dt
        self.reloj += avance
        self.hambre = max(0.0, self.hambre - avance / 3600 * 1.2)
        self.sed = max(0.0, self.sed - avance / 3600 * 1.8)
        self.energia = min(100.0, self.energia + avance / 3600 * 12)
        j.vida = min(100.0, j.vida + avance / 3600 * 4)
        if self.infeccion is not None:
            self.infeccion["t"] += avance / VEL_RELOJ
        if d["t"] >= d["total"]:
            self.dormir = None
            # el mundo se movio mientras dormias
            for s in list(self.narcos):
                if s.vivo and math.hypot(s.x - j.x, s.z - j.z) > 35:
                    self._quitar(s)
            if random.random() < 0.18:
                for _ in range(random.randint(3, 6)):
                    self._generar_zombie(r_min=12, r_max=24, visible_ok=True, estado="investigar")
                self.nota("¡Algo te despertó! Se oyen golpes y gemidos muy cerca...", 4.0)
                self.audio.reproducir("zombi", None, 1.0)
            else:
                self.nota("Despiertas. Te sientes descansado.", 3.0)
            self.pedir_guardado = True

    def _secreto(self, sc):
        j = self.jugador
        t = sc["tipo"]
        if t == "calaverita":
            sc["hecho"] = True
            self.calaveritas += 1
            self.audio.reproducir("caja", None, 0.9)
            if self.calaveritas >= 5:
                self.anunciar("LA CATRINA TE SONRÍE", 5.0)
                self.nota("Las cinco calaveritas se encienden. En tus manos aparece el Machete de la Catrina.", 7.0)
                self.audio.reproducir("cancion", None, 0.9)
                j.armas.append(Arma(ARMAS["machete_oro"]))
                j.cambiar_arma(len(j.armas) - 1)
            else:
                self.nota(f"Una calaverita de azúcar... ({self.calaveritas}/5). Alguien las escondió a propósito.", 4.0)
        elif t == "bunker":
            sc["hecho"] = True
            self.audio.reproducir("caja", None, 0.9)
            hall = [self._dar("arma:escopeta"), self._dar("arma:rifle"), self._dar("mun:cal. 12", 24),
                    self._dar("mun:5.56", 60), self._dar("suero"), self._dar("comida", 4), self._dar("agua", 4)]
            self.nota("El búnker de un paranoico: " + ", ".join(h for h in hall if h), 7.0)
            self.anunciar("BÚNKER SECRETO", 3.0)
        elif t == "lapida":
            for k, linea in enumerate(EPITAFIO):
                self.subs.append(["Lápida", linea, (210, 205, 190), 5.0 + k])
        elif t == "tele":
            linea = TELE[sc.get("k", 0) % len(TELE)]
            sc["k"] = sc.get("k", 0) + 1
            self.subs.append(["Televisión", linea, (150, 200, 255), 6.0])
            self.audio.reproducir("radio", None, 0.6)
            self.ruido(j.x, j.z, 18.0)

    def _repostar(self, v):
        self.inv["gasolina"] -= 1
        v.gasolina = min(1.0, v.gasolina + 0.45)
        self.nota(f"Gasolina: {int(v.gasolina * 100)}%", 2.5)
        self.audio.reproducir("equipar", None, 0.6)

    def _bomba(self, lg):
        lg["t_bomba"] = self.reloj
        self.inv["gasolina"] += 1
        self.nota("Llenaste un bidón con lo que quedaba en la bomba.", 3.0)
        self.ruido(lg["x"], lg["z"], 20.0)

    def _llamar_rescate(self):
        self.inv["bateria"] -= 1
        self.rescate_estado = "llamado"
        self.t_rescate = 10 * 3600 / VEL_RELOJ      # 10 horas de juego
        self.subs.append(["Radio", "...Aquí Base Halcón. Te escuchamos, sobreviviente.", (150, 220, 150), 5.0])
        self.subs.append(["Radio", "Mandaremos un helicóptero en diez horas al punto de aterrizaje. Mantente vivo.",
                          (150, 220, 150), 7.0])
        self.audio.reproducir("radio", None, 0.9)
        self.anunciar("RESCATE EN CAMINO · 10 HORAS", 5.0)
        self.ruido(self.jugador.x, self.jugador.z, 40.0)

    # =============================================================== dano y muerte
    def avisar(self, atacante, victima, detalle):
        if victima.clase == "zombie":
            return
        super().avisar(atacante, victima, detalle)

    def herir(self, v, dano, atacante, zona, punto, d, arma=None, dist=0.0, origen=None):
        filo = arma is not None and arma.clave in ("machete", "hacha", "machete_oro")
        super().herir(v, dano, atacante, zona, punto, d, arma, dist, origen)
        # los filos decapitan
        if filo and zona == "cabeza" and v.clase == "zombie" and not v.vivo and "cabeza" not in v.perdidos \
                and random.random() < 0.6:
            self.desprender(v, "cabeza", np.asarray(d) * 4 + (0, 2, 0))

    def matar(self, v, atacante, zona, d, arma=None, dist=0.0, origen=None):
        if v.clase == "zombie" and v.vivo:
            self.matados += 1
        if v.es_jugador and v.vivo and not self.causa:
            self.causa = "Te devoraron los muertos." if (atacante is not None and atacante.clase == "zombie") \
                else "Moriste."
        super().matar(v, atacante, zona, d, arma, dist, origen)

    def derribar(self, v, atacante, d):
        # en el apocalipsis no hay medicos: caer es morir
        self.matar(v, atacante, "torso", d)

    def golpe_zombie(self, z, v, dano):
        if not v.activo:
            return
        if v.vehiculo is not None:
            return
        noche = 1.2 if self.es_noche() else 1.0
        v.vida -= dano * noche
        p = v.pecho()
        d = normalizar(p - z.pecho())
        self.part.emitir(p, 14, vel=d * 2 + (0, 1, 0), disp=1.2, tam=(0.03, 0.07), color=SANGRE_COL,
                         vida=(0.3, 0.9), grav=9.8, suelo=v.y + 0.01)
        self.calc.agregar((v.x + random.gauss(0, 0.3), v.y + 0.013, v.z + random.gauss(0, 0.3)),
                          (0.25, 0.006, 0.25), SANGRE_OSC)
        self.audio.reproducir("carne", p, vol=0.9, alcance=12)
        self.audio.reproducir("zombi", p, vol=0.8, alcance=15)
        if v.es_jugador:
            self.dano_pantalla = min(1.0, self.dano_pantalla + 0.6)
            self.temblor = max(self.temblor, 0.7)
            self._salpicar_lente(p, 0.6)
            v.sangrado = min(4.0, v.sangrado + 0.6)
            if self.infeccion is None and random.random() < self.dif[4]:
                tot = random.uniform(6, 10) * 3600 / VEL_RELOJ
                self.infeccion = dict(t=0.0, total=tot, sintomas=False)
            herida = random.choice(["Un rasguño en el brazo.", "¡Te mordió!", "Un desgarrón en la pierna.",
                                    "Te arrancó un pedazo de piel."])
            self.nota(herida, 2.0)
        if v.vida <= 0:
            self.causa = "Te devoraron los muertos."
            self.matar(v, z, "torso", d)

    def _fin_zombies(self, dt):
        if self.estado in ("victoria", "derrota"):
            self.t_estado += dt
            if self.t_estado > 5.0:
                self.terminada = True
            return
        if self.estado in ("jugando", "caido") and not self.jugador.vivo:
            self.estado = "derrota"
            self.t_estado = 0.0
            self.audio.reproducir("campana", None, 1.0)

    def _transferir(self):
        self.estado = "derrota"
        self.t_estado = 0.0

    # =============================================================== zombis
    def _peso_zona(self, x, z):
        w = 0.25
        for zd in self.zonas_d:
            d = math.hypot(zd["x"] - x, zd["z"] - z)
            r = zd.get("radio", 40)
            if d < r * 1.5:
                w += zd.get("densidad", 1.0) * max(0.0, 1 - d / (r * 1.5))
        return w

    def _crear_zombie(self, x, z, estado="vagar"):
        s = Soldado(NARCOS, x, z, random.uniform(0, 6.28), "Zombi", "zombie", "zombie")
        s.y = self.fis.altura(x, z)
        tipo = "comun"
        cerca_base = any(lg.get("tipo") in ("base_militar", "comisaria", "hospital") and
                         math.hypot(lg["x"] - x, lg["z"] - z) < lg.get("radio", 20) + 25 for lg in self.lugares)
        u = random.random()
        if cerca_base and u < 0.35:
            tipo = "uniformado"
        elif u < 0.12:
            tipo = "civil"
        if tipo != "comun":
            ap = apariencia_zombie()
            if tipo == "uniformado":
                ap.camisa = random.choice([(0.2, 0.24, 0.16), (0.12, 0.14, 0.22), (0.75, 0.78, 0.76)])
                ap.pantalon = (ap.camisa[0] * 0.8, ap.camisa[1] * 0.8, ap.camisa[2] * 0.8)
                if random.random() < 0.4:
                    ap.casco = (0.22, 0.25, 0.17)
                    ap.gorra = None
                    ap.sombrero = None
            else:
                ap.camisa = random.choice([(0.6, 0.15, 0.2), (0.2, 0.35, 0.55), (0.7, 0.62, 0.4), (0.82, 0.8, 0.75)])
            vestir(s, ap)
        s.vida = 160.0 if s.casco else random.uniform(95, 125)
        s.chaleco = False
        s.ia = ia.EstadoIA("zombie", x, z, s.yaw)
        r_corre, r_noct = self.dif[1], self.dif[2]
        u = random.random()
        s.zcorre = u < r_corre
        s.znoct = u < r_corre + r_noct
        s.zvel_base = random.uniform(0.75, 1.25) if not s.zcorre else random.uniform(3.0, 3.8)
        s.zest = estado
        s.zobj = None
        s.t_ia = random.uniform(0, 0.3)
        s.t_vagar = 0.0
        s.t_golpe = 0.0
        s.t_perdido = 0.0
        s.t_atasco_z = 0.0
        s.pos_ant_z = (x, z)
        s.t_gemido = random.uniform(2, 12)
        self.narcos.append(s)
        self.soldados.append(s)
        return s

    def _generar_zombie(self, r_min=48, r_max=96, visible_ok=False, estado="vagar", cerca=None):
        j = self.jugador
        cx, cz = cerca if cerca is not None else (j.x, j.z)
        lx0, lx1, lz0, lz1 = self.nivel.limites
        for _ in range(8):
            a = random.uniform(0, 6.283)
            r = random.uniform(r_min, r_max)
            x, z = cx + math.cos(a) * r, cz + math.sin(a) * r
            if not (lx0 + 3 < x < lx1 - 3 and lz0 + 3 < z < lz1 - 3):
                continue
            if not self.nav.es_libre(*self.nav.a_celda(x, z)):
                continue
            dj = math.hypot(x - j.x, z - j.z)
            if not visible_ok and dj < 75 and self.nav.linea_libre(x, z, j.x, j.z):
                continue
            if random.random() > min(1.0, self._peso_zona(x, z)):
                continue
            s = self._crear_zombie(x, z, estado)
            if estado == "investigar":
                s.zobj = (j.x + random.gauss(0, 6), j.z + random.gauss(0, 6))
            return s
        return None

    def _quitar(self, s):
        s.vivo = False
        if s in self.narcos:
            self.narcos.remove(s)
        if s in self.soldados:
            self.soldados.remove(s)

    def _poblacion(self, dt):
        j = self.jugador
        vivos = [s for s in self.narcos if s.vivo]
        cerca = 0
        for s in vivos:
            d = math.hypot(s.x - j.x, s.z - j.z)
            if d > 150 and s.zest != "caza":
                self._quitar(s)
            elif d < 105:
                cerca += 1
        meta = self.densidad * (1.35 if self.es_noche() else 1.0) * min(1.6, 0.8 + self._peso_zona(j.x, j.z) * 0.4)
        self.t_gen -= dt
        if cerca < meta and self.t_gen <= 0:
            self.t_gen = 0.35
            self._generar_zombie()
        # cadaveres: se limpian los viejos y lejanos
        self.t_cadaveres -= dt
        if self.t_cadaveres <= 0:
            self.t_cadaveres = 3.0
            muertos = [s for s in self.soldados if not s.vivo and s.clase == "zombie"]
            if len(muertos) > 70:
                muertos.sort(key=lambda s: -math.hypot(s.x - j.x, s.z - j.z))
                for s in muertos[:len(muertos) - 70]:
                    if math.hypot(s.x - j.x, s.z - j.z) > 30:
                        self.soldados.remove(s)
        # hordas
        self.t_horda -= dt
        if self.t_horda <= 0:
            self.t_horda = random.uniform(300, 520) * (0.7 if self.es_noche() else 1.0)
            n = random.randint(12, 22)
            a = random.uniform(0, 6.283)
            cx, cz = j.x + math.cos(a) * 100, j.z + math.sin(a) * 100
            if self.puntos_horda:
                cx, cz = min(self.puntos_horda, key=lambda p: abs(math.hypot(p[0] - j.x, p[1] - j.z) - 90))
            # se reparte la creacion en varios cuadros para no trabar el juego
            self.cola_horda = getattr(self, "cola_horda", []) + [(cx, cz)] * n
            self.nota("A lo lejos se oye un coro de gemidos. Una horda viene en camino...", 5.0)
            self.audio.reproducir("zombi", (cx, 1.5, cz), vol=1.0, alcance=200)
        cola = getattr(self, "cola_horda", [])
        for _ in range(2):
            if not cola:
                break
            cx, cz = cola.pop()
            for _ in range(3):
                s = self._generar_zombie(r_min=0, r_max=14, visible_ok=True, estado="investigar", cerca=(cx, cz))
                if s is not None:
                    s.zobj = (j.x + random.gauss(0, 10), j.z + random.gauss(0, 10))
                    break

    def _campo_jugador(self):
        j = self.jugador
        c = self.campo_j
        if c is None or (self.tiempo - c[1] > 0.7 and (c[2][0] - j.x) ** 2 + (c[2][1] - j.z) ** 2 > 2.0) \
                or self.tiempo - c[1] > 3.0:
            campo = self.nav.campo(j.x, j.z, maxd=int(70 / self.nav.celda))
            self.campo_j = c = (campo, self.tiempo, (j.x, j.z))
        return c[0]

    def _ve_jugador(self, b, d):
        j = self.jugador
        if not j.vivo:
            return False
        noche = self.es_noche()
        rango = 11.0 if noche else 24.0
        if noche and self.linterna:
            rango = 30.0
        if j.agachado:
            rango *= 0.55
        if j.vehiculo is not None:
            rango *= 1.3
        if d > rango:
            return False
        # vision frontal amplia, o muy cerca en cualquier direccion
        if d > 3.5:
            fx, fz = math.sin(b.yaw), math.cos(b.yaw)
            if ((j.x - b.x) * fx + (j.z - b.z) * fz) / d < -0.2:
                return False
        return self.nav.linea_libre(b.x, b.z, j.x, j.z)

    def ia_zombie(self, b, dt):
        j = self.jugador
        dx, dz = j.x - b.x, j.z - b.z
        d = math.hypot(dx, dz)
        # lejos: se actualiza a saltos (ahorra tiempo)
        b.t_ia -= dt
        acum = getattr(b, "acum_ia", 0.0) + dt
        if d > 60 and b.zest != "caza":
            b.acum_ia = acum
            if b.t_ia > 0:
                return
            b.t_ia = 0.45
            dt = min(acum, 0.6)
            b.acum_ia = 0.0
        else:
            b.acum_ia = 0.0
        b.t_golpe -= dt
        tirado = getattr(b, "tirado", 0.0)
        if tirado > 0:
            b.tirado = tirado - dt
            b.agachado = True
            b.mover(self.fis, 0, 0, dt, 0)
            return
        if getattr(b, "t_aturdido", 0.0) > 0:
            b.t_aturdido -= dt
            b.agachado = False
            b.mover(self.fis, 0, 0, dt, 0)
            return
        b.agachado = False
        # gemidos
        b.t_gemido -= dt
        if b.t_gemido <= 0:
            b.t_gemido = random.uniform(5, 14)
            if d < 30:
                self.audio.reproducir("zombi", b.ojo(), vol=0.55, alcance=22)
        noche = self.es_noche()
        vel = b.zvel_base
        if noche and b.znoct:
            vel = max(vel, 3.4)
        elif noche:
            vel *= 1.15
        # percepcion
        if b.t_ia <= 0 or d < 60:
            if b.t_ia <= 0:
                b.t_ia = 0.25
                if b.zest != "caza" and self._ve_jugador(b, d):
                    b.zest = "caza"
                    b.t_perdido = 0.0
                    if d < 20:
                        self.audio.reproducir("zombi", b.ojo(), vol=0.9, alcance=25)
                elif b.zest != "caza":
                    for rx, rz, radio, _ in self.ruidos_ap:
                        if (rx - b.x) ** 2 + (rz - b.z) ** 2 < radio * radio:
                            b.zest = "investigar"
                            b.zobj = (rx + random.gauss(0, 3), rz + random.gauss(0, 3))
                            break
        st = b.zest
        if st == "caza":
            if not j.vivo or (j.vehiculo is not None and d > 25):
                b.zest = "vagar"
                return
            if d < 1.25 and abs(j.y - b.y) < 1.6:
                ia.orientar(b, math.atan2(dx, dz), 0.0, dt, 8)
                b.mover(self.fis, 0, 0, dt, 0)
                if b.t_golpe <= 0:
                    b.t_golpe = random.uniform(0.9, 1.3)
                    self.golpe_zombie(b, j, self.dif[3])
                return
            ve = d < 14 and self.nav.linea_libre(b.x, b.z, j.x, j.z)
            if ve:
                b.t_perdido = 0.0
                mx, mz = dx, dz
            else:
                b.t_perdido += dt
                if b.t_perdido > 10 or d > 75:
                    b.zest = "investigar"
                    b.zobj = (j.x, j.z)
                    return
                res = self.nav.siguiente(self._campo_jugador(), b.x, b.z, pasos=4) if d < 68 else None
                if res is None:
                    mx, mz = dx, dz
                else:
                    (wx, wz), _ = res
                    mx, mz = wx - b.x, wz - b.z
            self._andar(b, mx, mz, vel * (1.0 if b.zcorre or (noche and b.znoct) else 1.1), dt)
            return
        if st == "investigar" and b.zobj is not None:
            ox, oz = b.zobj
            ddx, ddz = ox - b.x, oz - b.z
            dd = math.hypot(ddx, ddz)
            if dd < 2.5:
                b.zest = "vagar"
                b.zobj = None
                return
            self._andar(b, ddx, ddz, vel * 0.9, dt)
            return
        # vagar: pasos cortos sin rumbo; a veces se quedan quietos o se agachan sobre un cadaver
        b.t_vagar -= dt
        if b.t_vagar <= 0:
            b.t_vagar = random.uniform(3, 9)
            if random.random() < 0.4:
                b.zobj = None
            else:
                a = random.uniform(0, 6.283)
                r = random.uniform(4, 14)
                x, z = b.x + math.cos(a) * r, b.z + math.sin(a) * r
                b.zobj = (x, z) if self.nav.es_libre(*self.nav.a_celda(x, z)) else None
        if b.zobj is None:
            b.mover(self.fis, 0, 0, dt, 0)
            return
        ox, oz = b.zobj
        if math.hypot(ox - b.x, oz - b.z) < 1.0:
            b.zobj = None
            return
        self._andar(b, ox - b.x, oz - b.z, min(vel, 1.0) * 0.6, dt)

    def _andar(self, b, mx, mz, vel, dt):
        n = math.hypot(mx, mz) or 1.0
        ia.orientar(b, math.atan2(mx, mz), 0.0, dt, 5)
        self.paso(b, b.mover(self.fis, mx / n, mz / n, dt, vel))
        b.t_atasco_z += dt
        if b.t_atasco_z > 1.5:
            px, pz = b.pos_ant_z
            if math.hypot(b.x - px, b.z - pz) < 0.3:
                a = random.uniform(0, 6.28)
                b.x, b.z = self.fis.mover(b.x, b.z, b.y, 0.32, math.cos(a) * 0.6, math.sin(a) * 0.6)
                if b.zest == "vagar":
                    b.zobj = None
            b.t_atasco_z = 0.0
            b.pos_ant_z = (b.x, b.z)

    # =============================================================== maniqui y helicoptero
    def _maniqui(self, dt):
        m = self.maniqui
        if m is None:
            return
        j = self.jugador
        d = math.hypot(m["x"] - j.x, m["z"] - j.z)
        if d > 30:
            m["visto"] = True
            return
        ver = self.cam_dir
        dirv = np.array((m["x"] - j.x, 0.0, m["z"] - j.z)) / max(d, 0.01)
        mirando = float(dirv @ np.array((ver[0], 0.0, ver[2]))) > 0.5 and \
            self.nav.linea_libre(j.x, j.z, m["x"], m["z"])
        if mirando:
            m["visto"] = True
        elif m["visto"] and d > 2.0:
            # cuando no lo miras, se acerca
            m["visto"] = False
            paso = min(d - 1.6, random.uniform(1.5, 3.0))
            nx, nz = m["x"] - dirv[0] * paso, m["z"] - dirv[2] * paso
            if self.nav.es_libre(*self.nav.a_celda(nx, nz)):
                m["x"], m["z"] = nx, nz
                m["y"] = self.fis.altura(nx, nz)
                m["pasos"] += 1
        m["yaw"] = math.atan2(j.x - m["x"], j.z - m["z"])
        if m["pasos"] >= 6 and d < 2.6:
            # se revela
            s = self._crear_zombie(m["x"], m["z"], "caza")
            s.zvel_base = 4.6
            s.zcorre = True
            s.vida = 300
            s.nombre = "Maniquí"
            self.maniqui = None
            self.audio.reproducir("zombi", s.ojo(), vol=1.2, alcance=30)
            self.dano_pantalla = 0.8
            self.nota("¡El maniquí no era un maniquí!", 3.0)

    def _helicoptero(self, dt):
        j = self.jugador
        # evento: helicoptero militar que vuela en circulos y atrae a todos los muertos
        if self.heli_evento is None and self.rescate_estado is None:
            self.t_heli_evento -= dt
            if self.t_heli_evento <= 0:
                self.t_heli_evento = random.uniform(1.6, 2.8) * 24 * 60
                self.heli_evento = dict(t=0.0, cx=j.x, cz=j.z)
                self.helis.append(dict(x=j.x - 200, z=j.z, y=45.0, yaw=0.0, t=0.0, modo="evento"))
                self.nota("Un helicóptero... ¡pero no aterriza! Da vueltas sobre ti y el ruido atrae a todo.", 6.0)
        if self.heli_evento is not None:
            ev = self.heli_evento
            ev["t"] += dt
            ev["cx"] += (j.x - ev["cx"]) * min(1.0, dt * 0.15)
            ev["cz"] += (j.z - ev["cz"]) * min(1.0, dt * 0.15)
            if int(ev["t"] * 2) != int((ev["t"] - dt) * 2):
                self.ruido(ev["cx"], ev["cz"], 120.0)
            if ev["t"] > 70:
                self.heli_evento = None
                self.helis = [h for h in self.helis if h["modo"] != "evento"]
        # rescate
        if self.rescate_estado == "llamado":
            self.t_rescate -= dt
            if self.t_rescate <= 0:
                hx, hz = self.rescate["helipuerto"]
                self.rescate_estado = "llegando"
                self.helis.append(dict(x=hx - 150, z=hz, y=60.0, yaw=math.pi / 2, t=0.0, modo="rescate"))
                self.anunciar("¡EL HELICÓPTERO DE RESCATE LLEGA AL PUNTO DE ATERRIZAJE!", 5.0)
                self.subs.append(["Piloto", "Sobreviviente, vamos llegando. Tienes noventa segundos.",
                                  (150, 220, 150), 6.0])
                self.t_rescate = 90.0
        elif self.rescate_estado in ("llegando", "aterrizado"):
            hx, hz = self.rescate["helipuerto"]
            self.t_rescate -= dt
            if int(self.t_rescate) != int(self.t_rescate + dt):
                self.ruido(hx, hz, 140.0)
            if math.hypot(j.x - hx, j.z - hz) < 7 and self.rescate_estado == "aterrizado" and j.vivo:
                self.rescate_estado = "hecho"
                self.estado = "victoria"
                self.t_estado = 0.0
                self.audio.reproducir("radio", None, 0.9)
                self.anunciar("RESCATADO", 6.0)
            elif self.t_rescate <= 0:
                self.rescate_estado = None
                self.helis = [h for h in self.helis if h["modo"] != "rescate"]
                self.subs.append(["Piloto", "No podemos esperar más. Lo siento.", (150, 220, 150), 5.0])
                self.nota("El helicóptero se fue. Necesitarás otra batería para volver a llamar.", 6.0)
        for h in self.helis:
            h["t"] += dt
            if h["modo"] == "evento":
                ev = self.heli_evento
                if ev is None:
                    continue
                a = h["t"] * 0.35
                h["x"] += (ev["cx"] + math.cos(a) * 35 - h["x"]) * min(1.0, dt * 0.8)
                h["z"] += (ev["cz"] + math.sin(a) * 35 - h["z"]) * min(1.0, dt * 0.8)
                h["yaw"] = a + math.pi
            elif h["modo"] == "rescate":
                hx, hz = self.rescate["helipuerto"]
                dxh, dzh = hx - h["x"], hz - h["z"]
                dd = math.hypot(dxh, dzh)
                if dd > 1.0:
                    h["x"] += dxh / dd * min(dd, 30 * dt)
                    h["z"] += dzh / dd * min(dd, 30 * dt)
                    h["yaw"] = math.atan2(dxh, dzh)
                else:
                    suelo = self.fis.altura(hx, hz)
                    h["y"] = max(0.0, h["y"] - 9 * dt)
                    h["suelo"] = suelo
                    if h["y"] <= 0.01:
                        self.rescate_estado = "aterrizado"
        self.marcas = []
        if self.rescate_estado in ("llegando", "aterrizado"):
            hx, hz = self.rescate["helipuerto"]
            self.marcas.append(((hx, self.fis.altura(hx, hz) + 2, hz), "RESCATE"))

    # =============================================================== bucle
    def actualizar(self, dt, entrada=None):
        if self.preview:
            super().actualizar(dt, entrada)
            return
        j = self.jugador
        if self.dormir is not None:
            self._actualizar_sueno(dt)
        # municion compartida por calibre
        for a in j.armas:
            cal = CALIBRE.get(a.tipo.clave)
            if cal:
                a.reserva = self.mun.get(cal, 0)
        j.t_golpe_m = max(0.0, getattr(j, "t_golpe_m", 0.0) - dt)
        j.t_empuje = max(0.0, getattr(j, "t_empuje", 0.0) - dt)
        # agarrado por varios zombis: lento
        cerca = sum(1 for s in self.narcos if s.vivo and s.zest == "caza" and
                    abs(s.x - j.x) < 1.4 and abs(s.z - j.z) < 1.4)
        j.mult_vel = max(0.45, 1.0 - 0.2 * cerca) * (0.8 if self.energia < 15 else 1.0)
        super().actualizar(dt, entrada)
        cal = CALIBRE.get(j.arma.tipo.clave)
        if cal:
            self.mun[cal] = j.arma.reserva
        self._accion_ap()
        if self.estado in ("victoria", "derrota"):
            return
        if self.dormir is None:
            self.reloj += dt * VEL_RELOJ
        dia = int(self.reloj // 86400) + 1
        if dia != self.dia:
            self.dia = dia
            self.fecha_iso = f"2027-10-{min(31, dia):02d}"
            self.anunciar(f"DÍA {dia}", 4.0)
        self._luz()
        self._supervivencia(dt)
        for r in self.ruidos_ap:
            r[3] += dt
        self.ruidos_ap = [r for r in self.ruidos_ap if r[3] < 0.5]
        # pasos del jugador corriendo y motores
        self.t_ruido_pasos -= dt
        if self.t_ruido_pasos <= 0:
            self.t_ruido_pasos = 0.5
            if j.vehiculo is not None and abs(j.vehiculo.vel) > 0.5:
                self.ruido(j.x, j.z, 32.0)
            elif j.corriendo:
                self.ruido(j.x, j.z, 10.0)
        # coches: gasolina
        for v in self.vehiculos:
            if v.conductor is not None and v.conductor.es_jugador:
                if v.gasolina <= 0:
                    v.acel = 0.0
                    if self.t_mensaje <= 0:
                        self.anunciar("SIN GASOLINA", 1.5)
                elif abs(v.acel) > 0.05:
                    v.gasolina = max(0.0, v.gasolina - dt * 0.0035 * abs(v.acel))
        self._poblacion(dt)
        self._maniqui(dt)
        self._helicoptero(dt)
        for nt in self.notas:
            nt[1] -= dt
        self.notas = [nt for nt in self.notas if nt[1] > 0]

    def _supervivencia(self, dt):
        j = self.jugador
        if not j.vivo or self.dormir is not None:
            return
        h = dt * VEL_RELOJ / 3600.0          # horas de juego transcurridas
        self.hambre = max(0.0, self.hambre - 2.2 * h)
        self.sed = max(0.0, self.sed - 3.2 * h * (1.4 if j.corriendo else 1.0))
        self.energia = max(0.0, self.energia - 4.4 * h)
        if j.corriendo:
            self.resistencia = max(0.0, self.resistencia - 14 * dt)
        else:
            self.resistencia = min(100.0, self.resistencia + (9 if self.hambre > 20 else 4) * dt)
        # salud
        if self.hambre <= 0 or self.sed <= 0:
            j.vida -= 0.35 * dt
            if j.vida <= 0:
                self.causa = "Moriste de hambre y sed." if self.hambre <= 0 else "Moriste de sed."
                self.matar(j, None, "desangrado", np.array((0.0, 0.0, 1.0)))
                return
        elif self.hambre > 40 and self.sed > 40 and j.sangrado <= 0 and self.infeccion is None:
            j.vida = min(100.0, j.vida + 0.22 * dt)
        if self.energia <= 0:
            self.t_cansancio_msg -= dt
            if self.t_cansancio_msg <= 0:
                self.t_cansancio_msg = 20
                self.nota("Estás exhausto. Necesitas dormir en una cama.", 3.0)
        # infeccion
        inf = self.infeccion
        if inf is not None:
            inf["t"] += dt
            k = inf["t"] / inf["total"]
            if k > 0.45 and not inf["sintomas"]:
                inf["sintomas"] = True
                self.nota("Tienes fiebre. La herida está negra... la mordida te está infectando.", 6.0)
            if inf["sintomas"]:
                self.gas_vista = max(self.gas_vista, 0.15 + 0.35 * (k - 0.45))
                j.vida -= 0.08 * dt * (1 + 3 * max(0.0, k - 0.7))
            if k >= 1.0 or j.vida <= 0:
                self.causa = "La infección te consumió. Ahora caminas con ellos."
                self.matar(j, None, "desangrado", np.array((0.0, 0.0, 1.0)))

    # =============================================================== escena
    def escena(self, ancho, alto, orbita=False):
        if not self.preview:
            self._luz()
        e = super().escena(ancho, alto, orbita)
        Ms, Cs = [], []
        global _HELI_AP
        if _HELI_AP is None:
            _HELI_AP = _modelo_heli()
        for h in self.helis:
            G = (T(h["x"], h.get("suelo", self.fis.altura(h["x"], h["z"])) + h["y"], h["z"]) @ Ry(h["yaw"])).astype("f4")
            Ms.append(G @ _HELI_AP[0])
            Cs.append(_HELI_AP[1])
            ang = self.tiempo * 23
            for k in range(2):
                R = (G @ T(0, 3.15, 0.2) @ Ry(ang + k * math.pi / 2) @ S(11.5, 0.06, 0.4)).astype("f4")
                Ms.append(R[None])
                Cs.append(np.array([(0.12, 0.12, 0.12, 0.0)], "f4"))
        # secretos que el mapa no dibuja con detalle: brillo de calaveritas y el maniqui
        for sc in self.secretos:
            if sc["tipo"] == "calaverita" and not sc["hecho"]:
                y = sc.get("y", self.fis.altura(sc["x"], sc["z"]) + 0.2)
                brillo = 0.5 + 0.5 * math.sin(self.tiempo * 3 + sc["x"])
                Ms.append(_mat_caja(sc["x"], y + 0.2, sc["z"], 0.03, 0.03, 0.03)[None])
                Cs.append(np.array([(1.0, 0.5, 0.9, brillo)], "f4"))
        m = self.maniqui
        if m is not None:
            G = (T(m["x"], m["y"] if m["y"] else self.fis.altura(m["x"], m["z"]), m["z"]) @ Ry(m["yaw"])).astype("f4")
            piel = (0.86, 0.82, 0.76, 0.0)
            for M in (G @ T(0, 0.45, 0) @ S(0.32, 0.9, 0.2), G @ T(0, 1.2, 0) @ S(0.42, 0.62, 0.24),
                      G @ T(0, 1.68, 0) @ S(0.22, 0.26, 0.22), G @ T(-0.27, 1.15, 0.05) @ S(0.1, 0.6, 0.1),
                      G @ T(0.27, 1.15, 0.05) @ S(0.1, 0.6, 0.1)):
                Ms.append(M.astype("f4")[None])
                Cs.append(np.array([piel], "f4"))
        if Ms:
            M = np.concatenate(Ms).astype("f4")
            C = np.concatenate(Cs).astype("f4")
            datos = np.concatenate([a_columnas(M), C], axis=1)
            e["cajas"] = datos if e.get("cajas") is None else np.concatenate([e["cajas"], datos])
        if self.dormir is not None:
            e["sol_color"] = (0.0, 0.0, 0.0)
        return e

    def post_params(self, menu=False):
        p = super().post_params(menu)
        if self.dormir is not None:
            k = self.dormir["t"] / self.dormir["total"]
            p["dano"] = 0.0
            p["estatica"] = max(p.get("estatica", 0.0), 0.6 * math.sin(math.pi * min(1.0, k)))
        return p


_HELI_AP = None


def fabrica_apocalipsis():
    try:
        from .mapa_apocalipsis import nivel_apocalipsis
    except ImportError as e:
        if "mapa_apocalipsis" in str(e) or (getattr(e, "name", "") or "").endswith("mapa_apocalipsis"):
            return _nivel_prueba_real()
        raise
    return nivel_apocalipsis()


def _nivel_prueba_real():
    from .fisica import Fisica
    from .nav import Navegacion
    from .niveles import NIVELES
    n = NIVELES[2]()
    fis = Fisica(n.cajas, n.terreno, n.limites, n.suelo_color)
    nav = Navegacion(fis, n.limites, n.celda_nav)
    rnd = random.Random(7)
    lx0, lx1, lz0, lz1 = n.limites

    def libre():
        while True:
            x, z = rnd.uniform(lx0 + 5, lx1 - 5), rnd.uniform(lz0 + 5, lz1 - 5)
            if nav.es_libre(*nav.a_celda(x, z)):
                return x, z
    tipos = ["casa", "supermercado", "farmacia", "comisaria", "ferreteria", "gasolinera"]
    lugares = []
    for k in range(12):
        x, z = libre()
        lugares.append(dict(nombre=f"Lugar {k}", tipo=tipos[k % len(tipos)], x=x, z=z, radio=12))
    cont = []
    for k in range(120):
        x, z = libre()
        cont.append(dict(x=x, y=1.0, z=z, tipo=rnd.choice(list(LOOT)), lugar=k % 12, yaw=0.0))
    ini = [n.militares[0][:3]]
    sec = []
    for t in ["calaverita"] * 5 + ["bunker", "lapida", "tele", "maniqui"]:
        x, z = libre()
        sec.append(dict(tipo=t, x=x, y=fis.altura(x, z) + 0.3, z=z))
    tx, tz = libre()
    hx, hz = libre()
    n.apocalipsis = dict(inicio=ini, lugares=lugares, contenedores=cont, camas=[libre() for _ in range(6)],
                         vehiculos=[], zonas=[dict(x=0, z=0, radio=60, densidad=1.0)], hordas=[libre()],
                         secretos=sec, rescate=dict(transmisor=(tx, 1.0, tz), helipuerto=(hx, hz)))
    n.noche = False
    n.hora = (8, 10, 0)
    n.puntos = []
    n.nombre = "San Judas del Valle (provisional)"
    return n


def reloj_texto(pt):
    h = pt.hora_f
    return f"{int(h):02d}:{int((h % 1) * 60):02d}"
