"""Una partida de escaramuza: militares contra narcos, una vida por soldado."""
import math
import random

import numpy as np
import pygame

from . import armeria, ia
from .config import (COLOR_EQUIPO, FOV_BASE, FOV_VM, MILITARES, NARCOS, SENSIBILIDAD)
from .efectos import (TRANSPARENTE, SANGRE, Calcomanias, Granada, NubeGas, Particulas, Proyectil,
                      Trazadoras)
from .fisica import Fisica
from .guerra import ModoGuerra
from .gore import SANGRE_COL, SANGRE_OSC, Trozos, grupo_visceras
from .mat import (Rx, Ry, Rz, S, T, a_columnas, direccion, mirar, normalizar, perspectiva, perturbar)
from .modelos import empaquetar, pieza
from .nav import Navegacion
from .personaje import ALIAS, APELLIDOS, CARNE, HUESO, PUNTO_CHORRO, Soldado
from . import personaje as _personaje
from . import secretos
from . import terror
from . import mallas, mallas_escenario
from . import render as _render
from .render import instancias_cajas, malla_cajas, malla_terreno
from .roles import NOMBRE_ROL, asignar_roles

GRITOS_JUGADOR = ["¡Ejército Mexicano! ¡Suelten las armas!", "¡Al suelo! ¡Manos arriba!",
                  "¡Ríndanse, están rodeados!", "¡Tiren el arma, ya!"]
DIFICULTADES = [("Fácil", 1.6), ("Normal", 1.0), ("Difícil", 0.7)]
MORTERO_ESPERA = 70.0
EXTREMIDADES = ["brazo_d", "brazo_i", "pierna_d", "pierna_i"]

_BARRIL = empaquetar([
    pieza((0, 0, 0), (1, 1, 1), (0.65, 0.12, 0.1)),
    pieza((0, 0.28, 0), (1.03, 0.06, 1.03), (0.3, 0.06, 0.05)),
    pieza((0, -0.28, 0), (1.03, 0.06, 1.03), (0.3, 0.06, 0.05)),
    pieza((0, 0.05, 0.505), (0.5, 0.18, 0.02), (0.9, 0.75, 0.1)),
])


class Entrada:
    def __init__(self):
        self.teclas = None
        self.pulsadas = set()
        self.dx = self.dy = 0
        self.izq = self.der = False
        self.clic_izq = False
        self.rueda = 0


class Barril:
    def __init__(self, caja):
        self.caja = caja
        self.vida = random.uniform(18, 32)
        self.activo = True
        self.t_mecha = None
        self.atacante = None
        c, t = caja.c, caja.t
        self.centro = np.array(c, "f8")
        self.M = (T(*c) @ S(*t)).astype("f4") @ _BARRIL[0]
        self.C = _BARRIL[1].copy()
        if mallas.ACTIVO:
            # barril detallado (costillas y tapa) con la etiqueta de peligro encima
            self.C[0] = mallas.color(self.C[0, :3], 0.0, mallas_escenario.tipo("barril"))
            self.M, self.C = self.M[[0, 3]], self.C[[0, 3]]


class Partida(ModoGuerra):
    sin_fin = False      # modo zombies: no hay victoria por eliminar al rival
    def __init__(self, fabrica_nivel, audio, preview=True, config=None):
        cfg = dict(militares=None, narcos=None, dificultad=1, rol="fusilero", modo="conquista", tickets=0,
                   arsenal="estandar", arma="", veh_mil=None, veh_nar=None)
        cfg.update(config or {})
        self.config = cfg
        armeria.BOTS = cfg["modo"] in armeria.MODOS       # accesorios: solo escaramuza, conquista y campana
        self.dificultad = DIFICULTADES[cfg["dificultad"]][1]
        self.nivel = n = fabrica_nivel()
        self.audio = audio
        self.preview = preview
        self.fis = Fisica(n.cajas, n.terreno, n.limites, n.suelo_color)
        self.nav = Navegacion(self.fis, n.limites, n.celda_nav)
        self._mallas_estaticas()
        self.barriles = [Barril(c) for c in n.cajas if c.dinamica and c.idx_fis >= 0]
        self.barril_idx = {b.caja.idx_fis: b for b in self.barriles}
        self.part = Particulas()
        self.calc = Calcomanias()
        self.traz = Trazadoras()
        self.trozos = Trozos()
        self.granadas, self.nubes, self.luces_temp = [], [], []
        self.proyectiles, self.morteros, self.fuegos_temp = [], [], []
        self.ruidos, self.feed, self.subs = [], [], []
        self.lente = []
        self.vitrina = None      # armeria: (modelo, centro_z, centro_y, largo) del arma que se muestra en el menu
        self.soldados, self.militares, self.narcos = [], [], []
        self.moral = {MILITARES: 1.0, NARCOS: 1.0}
        self.t_mortero = {MILITARES: 0.0, NARCOS: 0.0}
        self.llamada_medico = -99.0
        self._crear_soldados()
        self.jugador = self.militares[0]
        self.jugador.es_jugador = True
        if armeria.BOTS and cfg["modo"] != "campana":
            armeria.equipar_jugador(self.jugador)
        _personaje.CABEZONES[0] = bool(cfg.get("cabezones", False))
        self._iniciar_guerra()
        secretos.poner_pinatas(self)
        self.estado = "jugando"
        self.t_estado = 0.0
        self.tiempo = 0.0
        self.t_partida = 0.0
        self.tercera = False
        self.linterna = n.noche
        self.orden = "avanzar"
        self.ads = 0.0
        self.fov = FOV_BASE
        self.dano_pantalla = self.flash = self.temblor = self.estatica = self.gas_vista = 0.0
        self.vm_kick = 0.0
        self.vm_golpe = 0.0      # golpe cuerpo a cuerpo (1 -> 0)
        self.t_impacto = 0.0
        self.t_grito = 0.0
        self.t_latido = 0.0
        self.mensaje, self.t_mensaje = "", 0.0
        self.prompt = ""
        self.stats = dict(abatidos=0, arrestados=0, rendidos=0, bajas_propias=0, bajas_jugador=0,
                          injustificados=0, disparos=0, impactos=0, reanimados=0, desmembrados=0, muertes=0)
        self.presupuesto_rutas = 3
        self.boca_vm = None
        self.sway = np.zeros(2)
        self.camara_muerto = None
        self.terminada = False
        self.vp_ultimo = None
        self.cam_dir = np.array((0.0, 0.0, 1.0))
        self.terror = False
        self.interferencia = 0.0
        if cfg.get("terror"):
            terror.iniciar(self)

    # =============================================================== creacion
    def _puntos(self, anclas, n, tomar_primeros):
        """Elige n posiciones: las del nivel y, si faltan, puntos libres alrededor de ellas."""
        if n <= len(anclas):
            return list(anclas[:n]) if tomar_primeros else random.sample(anclas, n)
        puntos = list(anclas)
        moviles = [a for a in anclas if len(a) < 5 or a[4] is None] or list(anclas)
        usados = [(a[0], a[1]) for a in anclas]
        xmin, xmax, zmin, zmax = self.nivel.limites
        i = 0
        while len(puntos) < n:
            a = moviles[i % len(moviles)]
            i += 1
            for intento in range(40):
                r = 1.3 + intento * 0.25
                ang = random.uniform(0, 2 * math.pi)
                x, z = a[0] + math.cos(ang) * r, a[1] + math.sin(ang) * r
                if not (xmin + 1 < x < xmax - 1 and zmin + 1 < z < zmax - 1):
                    continue
                if not self.nav.es_libre(*self.nav.a_celda(x, z)):
                    continue
                if any((x - u[0]) ** 2 + (z - u[1]) ** 2 < 0.9 for u in usados):
                    continue
                usados.append((x, z))
                if len(a) >= 5:
                    puntos.append((x, z, a[2] + random.uniform(-0.6, 0.6), random.choice(["guardian", "rondador"]), None))
                else:
                    puntos.append((x, z, a[2]))
                break
            else:
                if i > n * 4:
                    break
        return puntos

    @staticmethod
    def _nombres(base, n):
        orden = random.sample(base, len(base))
        nombres = []
        for i in range(n):
            nombre = orden[i % len(orden)]
            vuelta = i // len(orden)
            if vuelta:
                nombre = f"{nombre} {vuelta + 1}"
            nombres.append(nombre)
        return nombres

    def _crear_soldados(self):
        n, cfg = self.nivel, self.config
        nm = max(1, cfg["militares"] or len(n.militares))
        nn = max(1, cfg["narcos"] or len(n.narcos))
        if cfg["modo"] == "conquista" and n.puntos:
            pos_m, pos_n = self._puntos_conquista(nm, nn)
        else:
            pos_m = self._puntos(n.militares, nm, True)
            pos_n = self._puntos(n.narcos, nn, False)
        roles = asignar_roles(len(pos_m))
        rol_j = cfg["rol"]
        if rol_j in roles:
            roles.remove(rol_j)
        elif "fusilero" in roles:
            roles.remove("fusilero")
        else:
            roles.pop()
        roles.insert(0, rol_j)
        apellidos = self._nombres(APELLIDOS, len(pos_m))
        for i, (x, z, yaw) in enumerate(pos_m):
            clase = roles[i]
            rango = "Tte." if clase == "comandante" else ("Cabo" if i < 3 else "Sdo.")
            s = Soldado(MILITARES, x, z, yaw, f"{rango} {apellidos[i]}", clase,
                        "asalto" if cfg["modo"] == "conquista" else "militar",
                        mult_reserva=1 if i == 0 else 2, arsenal=cfg["arsenal"], primaria=cfg["arma"] if i == 0 else "")
            self.militares.append(s)
        # roles narcos: los especiales van a los que pueden moverse
        roles_n = asignar_roles(len(pos_n))
        especiales = [r for r in roles_n if r != "fusilero"]
        moviles = [i for i, p in enumerate(pos_n) if p[4] is None]
        random.shuffle(moviles)
        clases = ["fusilero"] * len(pos_n)
        for i, r in zip(moviles, especiales):
            clases[i] = r
        alias = self._nombres(ALIAS, len(pos_n))
        for i, (x, z, yaw, rol, yf) in enumerate(pos_n):
            self.narcos.append(Soldado(NARCOS, x, z, yaw, alias[i], clases[i], rol, y_fija=yf, mult_reserva=3,
                                       arsenal=cfg["arsenal"]))
        self.soldados = self.militares + self.narcos
        for s in self.soldados:
            if not s.estatico:
                s.y = self.fis.altura(s.x, s.z)
            s.ia = ia.EstadoIA(s.rol, s.x, s.z, s.yaw)

    def _puntos_conquista(self, nm, nn):
        """Militares en su base; narcos en su base y en los puntos que ya controlan."""
        n = self.nivel
        base_m = next((p for p in n.puntos if p.get("base") and p.get("dueno") == MILITARES), n.puntos[0])
        narcos = [p for p in n.puntos if p.get("dueno") == NARCOS] or [n.puntos[-1]]
        pos_m, pos_n = [], []
        for i in range(nm):
            x, z = self._libre_cerca(base_m["x"], base_m["z"], base_m.get("radio", 12) * 0.8)
            pos_m.append((x, z, math.atan2(n.centro[0] - x, n.centro[1] - z)))
        for i in range(nn):
            p = narcos[i % len(narcos)]
            x, z = self._libre_cerca(p["x"], p["z"], p.get("radio", 12) * 0.8)
            pos_n.append((x, z, math.atan2(n.centro[0] - x, n.centro[1] - z), "asalto", None))
        return pos_m, pos_n

    def _libre_cerca(self, cx, cz, radio):
        for _ in range(40):
            a = random.uniform(0, 2 * math.pi)
            r = math.sqrt(random.random()) * radio
            x, z = cx + math.cos(a) * r, cz + math.sin(a) * r
            if self.nav.es_libre(*self.nav.a_celda(x, z)):
                return x, z
        c = self.nav.libre_cercana(*self.nav.a_celda(cx, cz), 20)
        return self.nav.centro(*c) if c else (cx, cz)

    def comenzar(self):
        self.preview = False
        self.audio.ambiente(self.nivel.sonido, 0.3)
        self.audio.reproducir("radio", None, 0.8)
        rol = NOMBRE_ROL[MILITARES][self.jugador.clase].upper()
        self.anunciar(f"DESPLIEGUE · {self.nivel.nombre.upper()} · {rol}", 4.0)

    def anunciar(self, texto, dur=3.0):
        self.mensaje, self.t_mensaje = texto, dur

    def nombre_rol(self, s):
        return NOMBRE_ROL[s.equipo][s.clase]

    # =============================================================== consultas para la IA
    def linea_vista(self, a, b):
        return self.fis.visible(a, b) and not self.gas_bloquea(a, b)

    def gas_bloquea(self, a, b):
        for nb in self.nubes:
            if nb.radio < 1.5 or nb.fuerza < 0.3:
                continue
            ab = b - a
            largo2 = float(ab @ ab)
            if largo2 < 1e-6:
                continue
            t = max(0.0, min(1.0, float((nb.p + (0, 1.0, 0) - a) @ ab) / largo2))
            p = a + ab * t - (nb.p + (0, 1.0, 0))
            if float(p @ p) < (nb.radio * 0.7) ** 2:
                return True
        return False

    def amigo_en_linea(self, b, o, d, dist):
        for a in self.soldados:
            if a is b or a.equipo != b.equipo or not a.vivo:
                continue
            t = a.rayo(o, d, dist)
            if t is not None and t < dist:
                return True
        return False

    def amigos_cerca(self, b, x, z, radio):
        r2 = radio * radio
        return any(a.vivo and a.equipo == b.equipo and (a.x - x) ** 2 + (a.z - z) ** 2 < r2 for a in self.soldados)

    def alertar_aliados(self, b, enemigo):
        for a in self.soldados:
            if a is b or a.equipo != b.equipo or not a.activo or a.es_jugador:
                continue
            if (a.x - b.x) ** 2 + (a.z - b.z) ** 2 < 22 ** 2 and a.ia.objetivo is None:
                a.ia.ult_pos = (enemigo.x, enemigo.z)
                a.ia.t_sin_ver = min(a.ia.t_sin_ver, 1.5)
                a.ia.alerta = 1.0

    def narco_mas_cercano(self, b):
        vivos = [n for n in self.narcos if n.activo]
        if not vivos:
            return None
        return min(vivos, key=lambda n: (n.x - b.x) ** 2 + (n.z - b.z) ** 2)

    def rendido_cercano(self, b, radio):
        """Narco rendido o derribado al que se puede arrestar."""
        mejor, md = None, radio * radio
        for n in self.narcos:
            if n.vivo and (n.rendido or n.derribado) and not n.arrestado:
                d = (n.x - b.x) ** 2 + (n.z - b.z) ** 2
                if d < md:
                    mejor, md = n, d
        return mejor

    def aliado_derribado(self, b, radio):
        mejor, md = None, radio * radio
        for a in self.soldados:
            if a is b or a.equipo != b.equipo or not a.vivo or not a.derribado or a.arrestado:
                continue
            d = (a.x - b.x) ** 2 + (a.z - b.z) ** 2
            if a.es_jugador and self.tiempo - self.llamada_medico < 20:
                d *= 0.3
            if d < md:
                mejor, md = a, d
        return mejor

    def aliado_herido(self, b, radio, umbral=60):
        mejor, md = None, radio * radio
        for a in self.soldados:
            if a is b or a.equipo != b.equipo or not a.activo:
                continue
            if a.vida >= umbral and a.sangrado < 0.5:
                continue
            d = (a.x - b.x) ** 2 + (a.z - b.z) ** 2
            if d < md:
                mejor, md = a, d
        return mejor

    def comandante_cerca(self, b, radio=22):
        for a in self.soldados:
            if a is not b and a.equipo == b.equipo and a.clase == "comandante" and a.activo \
                    and (a.x - b.x) ** 2 + (a.z - b.z) ** 2 < radio * radio:
                return True
        return False

    def nube_cercana(self, b):
        ojo = b.ojo()
        for nb in self.nubes:
            if nb.contiene(ojo):
                return nb
        return None

    def peligros(self):
        """Puntos que los bots deben evitar: granadas con mecha y morteros por caer."""
        out = [(g.p[0], g.p[2], 7.0) for g in self.granadas if g.tipo == "frag" and g.t > 0.3]
        out += [(m[1], m[2], 10.0) for m in self.morteros if m[0] < 2.0]
        return out

    # =============================================================== voz y sonido
    def decir(self, s, texto, forzar=False):
        if s.t_voz > 0 and not forzar:
            return
        s.t_voz = 3.0
        d = float(np.linalg.norm(s.ojo() - self.audio.pos))
        if d < 40 or s.es_jugador:
            self.subs.append([s.nombre, texto, s.equipo, 3.5])
            self.subs = self.subs[-4:]
        self.audio.reproducir("grito", s.ojo(), vol=0.8, alcance=18)
        self.ruidos.append((s.x, s.z, 22.0, s.equipo, self.tiempo, s))

    def paso(self, s, piso):
        if piso:
            self.audio.reproducir("paso", (s.x, s.y, s.z), vol=0.6 if s.es_jugador else 0.5, alcance=6)

    def avisar(self, atacante, victima, detalle):
        ca = COLOR_EQUIPO[atacante.equipo] if atacante is not None else (220, 220, 220)
        self.feed.append([atacante.nombre if atacante is not None else "", victima.nombre, ca,
                          COLOR_EQUIPO[victima.equipo], detalle, 6.0])
        self.feed = self.feed[-6:]

    # =============================================================== combate
    def boca(self, s):
        v = s.vehiculo
        if v is not None and s.asiento == v.idx_artillero:
            return v.boca_mg()
        if s.es_jugador and not self.tercera and self.boca_vm is not None:
            return self.boca_vm
        return s.boca()

    def disparar(self, s, d, extra=0.0):
        arma = s.arma
        tipo = arma.tipo
        if tipo.herramienta or not arma.listo():
            return False
        arma.disparar()
        ojo = s.ojo()
        boca = self.boca(s)
        dd = np.asarray(d, dtype="f8")
        if s.es_jugador:
            self.stats["disparos"] += 1
            secretos.disparo(self, s, dd)
        if tipo.proyectil:
            dp = perturbar(dd, max(0.0, tipo.dispersion + extra))
            salida = boca + dp * 0.1
            self.proyectiles.append(Proyectil(tipo.proyectil, salida, dp * tipo.vel_proyectil,
                                              tipo.grav_proyectil, s))
            self.part.emitir(boca, 8, vel=dp * 1.5 + (0, 0.4, 0), disp=0.5, tam=(0.15, 0.3),
                             color=(0.6, 0.6, 0.58), alfa=0.4, vida=(0.8, 1.6), modo=TRANSPARENTE, crece=1.2)
            if tipo.proyectil == "cohete":
                atras = boca - dp * 1.3
                self.part.emitir(atras, 22, vel=-dp * 7, disp=1.6, tam=(0.3, 0.6), color=(0.7, 0.68, 0.62),
                                 alfa=0.45, vida=(0.8, 1.8), modo=TRANSPARENTE, crece=1.0, arrastre=3)
                self.part.emitir(atras, 10, vel=-dp * 9, disp=1.2, tam=(0.1, 0.2), color=(1, 0.6, 0.2),
                                 vida=(0.05, 0.15), emis=1.0)
            self.luces_temp.append([boca, 8.0, (1.6, 1.1, 0.5), 0.06, 0.06])
            self.audio.reproducir(tipo.sonido, boca, vol=1.0, alcance=50)
            self.ruidos.append((s.x, s.z, tipo.ruido, s.equipo, self.tiempo, s))
            return True
        sigma = max(0.0, tipo.dispersion + extra)
        for k in range(tipo.perdigones):
            self._bala(s, ojo, boca, perturbar(dd, sigma), tipo, traza=k < 3)
        if not tipo.silenciado:
            self.part.emitir(boca + dd * 0.05, 4, vel=dd * 2, disp=0.6, tam=(0.03, 0.07), color=(1, 0.8, 0.35),
                             vida=(0.03, 0.06), emis=1.0)
        self.part.emitir(boca, 2, vel=dd * 0.5 + (0, 0.3, 0), disp=0.2, tam=(0.08, 0.15), color=(0.5, 0.5, 0.5),
                         alfa=0.25, vida=(0.4, 0.8), modo=TRANSPARENTE, crece=1.5)
        rx, rz = s.derecha()
        self.part.emitir(boca - dd * 0.35, 1, vel=(rx * 2, 1.6, rz * 2), disp=0.5, tam=(0.015, 0.022),
                         color=(0.8, 0.62, 0.2), vida=(0.8, 1.2), grav=9.8, suelo=s.y + 0.01)
        if not tipo.silenciado:
            self.luces_temp.append([boca, 7.0, (1.6, 1.1, 0.5), 0.05, 0.05])
        self.audio.reproducir(tipo.sonido, boca, vol=1.0 if s.es_jugador else 0.85,
                              alcance=22 if tipo.silenciado else 55)
        if random.random() < 0.3:
            self.audio.reproducir("casquillo", (s.x, s.y, s.z), vol=0.5, alcance=5)
        self.ruidos.append((s.x, s.z, tipo.ruido, s.equipo, self.tiempo, s))
        return True

    def _bala(self, s, ojo, boca, d, tipo, traza=True):
        t_m, normal, color = self.fis.rayo(ojo, d, tipo.alcance)
        idx_caja = self.fis.ultimo
        victima, t_v = None, t_m
        veh = None
        for v in self.vehiculos:
            if v is s.vehiculo:
                continue
            tv = v.rayo(ojo, d, t_v)
            if tv is not None and tv < t_v:
                veh, t_v = v, tv
        for e in self.soldados:
            if e is s or e.equipo == s.equipo or e.oculto:  # sin fuego amigo de balas (como en Ravenfield)
                continue
            t = e.rayo(ojo, d, t_v)
            if t is not None and t < t_v:
                victima, t_v = e, t
        fin = ojo + d * t_v
        if traza and (s.es_jugador or random.random() < 0.55):
            self.traz.agregar(boca, fin)
        if victima is None and veh is not None:
            if veh.equipo != s.equipo or veh.equipo is None:
                mult = 0.6 if tipo.clave == "antimaterial" else veh.t["blindaje"]
                self.danar_vehiculo(veh, tipo.dano * mult, s, fin)
            self.part.emitir(fin, 6, vel=-d * 3, disp=2.0, tam=(0.015, 0.035), color=(1, 0.85, 0.5),
                             vida=(0.05, 0.2), emis=1.0, grav=6)
            self.audio.reproducir("rebote", fin, vol=0.5, alcance=14)
        elif victima is not None:
            zona = victima.zona_impacto(fin)
            caida = max(0.6, 1.0 - t_v / tipo.alcance * 0.5)
            self.herir(victima, tipo.dano * caida, s, zona, fin, d, arma=tipo, dist=t_v)
            if s.es_jugador:
                self.t_impacto = 0.15
                self.stats["impactos"] += 1
        elif normal is not None:
            col = tuple(color) if color is not None else (0.5, 0.5, 0.5)
            self.part.emitir(fin + normal * 0.05, 6, vel=normal * 2.5, disp=1.2, tam=(0.02, 0.05), color=col,
                             vida=(0.2, 0.5), grav=9.8, suelo=fin[1] - 2)
            self.part.emitir(fin + normal * 0.1, 2, vel=normal * 0.6, disp=0.3, tam=(0.1, 0.2), color=col,
                             alfa=0.4, vida=(0.5, 1.0), modo=TRANSPARENTE, crece=1.2)
            self.calc.superficie(fin, normal, random.uniform(0.05, 0.08), (0.08, 0.07, 0.06))
            self.audio.reproducir("impacto", fin, vol=0.6, alcance=12)
            b = self.barril_idx.get(idx_caja)
            if b is not None:
                self.danar_barril(b, tipo.dano, s)
        # supresion y alerta para quien escucha la bala pasar
        seg = fin - ojo
        largo2 = float(seg @ seg) or 1.0
        for e in self.soldados:
            if e is s or e is victima or not e.activo or e.equipo == s.equipo:
                continue
            p = e.pecho()
            t = max(0.0, min(1.0, float((p - ojo) @ seg) / largo2))
            q = ojo + seg * t - p
            if float(q @ q) < 6.0:
                e.supresion = min(1.0, e.supresion + 0.3)
                if e.es_jugador:
                    self.audio.reproducir("silbido", q + p, vol=0.7, alcance=4)
                elif e.ia.objetivo is None:
                    e.ia.ult_pos = (s.x, s.z)
                    e.ia.t_sin_ver = min(e.ia.t_sin_ver, 1.0)
                    e.ia.alerta = 1.0

    def _sangre(self, punto, d, n, suelo, fuerza=1.0):
        n = int(n * 1.8)
        self.part.emitir(punto, n, vel=d * 3.6 * fuerza + (0, 1.3, 0), disp=1.7 * fuerza, tam=(0.025, 0.07),
                         color=SANGRE_COL, vida=(0.5, 1.6), grav=9.8, modo=SANGRE, suelo=suelo)
        # chorro de salida: la sangre sale por detras del impacto
        self.part.emitir(punto, n // 2, vel=d * 6.5 * fuerza + (0, 0.6, 0), disp=0.9, tam=(0.02, 0.05),
                         color=(0.36, 0.01, 0.01), vida=(0.4, 1.1), grav=9.8, modo=SANGRE, suelo=suelo)
        self.part.emitir(punto, max(3, n // 4), vel=d * 0.9, disp=0.5, tam=(0.14, 0.28), color=(0.48, 0.03, 0.03),
                         alfa=0.55, vida=(0.3, 0.7), modo=TRANSPARENTE, crece=1.8)

    def _visceras(self, p, d, n, sangra=3.5):
        """Lanza entranas, carne y astillas de hueso como trozos fisicos."""
        p = np.asarray(p, "f8")
        d = np.asarray(d, "f8")
        for _ in range(n):
            M = np.eye(4)
            M[:3, 3] = p + np.random.normal(0, 0.08, 3)
            vel = d * random.uniform(1.5, 4.5) + np.random.normal(0, 1.4, 3) + (0, random.uniform(1.0, 3.2), 0)
            self.trozos.agregar(grupo_visceras(), M, (0, 0, 0), vel, giro=random.uniform(4, 12),
                                sangra=sangra, radio=0.05)

    def _herida_cuerpo(self, v, punto, tam):
        """Mancha de herida pegada al cuerpo (se ve en el cadaver)."""
        if len(v.heridas) >= 14 or v.desintegrado:
            return
        try:
            inv = np.linalg.inv(v.marco("sup"))
        except np.linalg.LinAlgError:
            return
        loc = (inv @ np.array((*punto, 1.0)))[:3]
        if not (-0.4 < loc[0] < 0.4 and 0.6 < loc[1] < 1.85 and -0.35 < loc[2] < 0.35):
            return
        v.heridas.append((tuple(float(c) for c in loc), tam))

    def herir(self, v, dano, atacante, zona, punto, d, arma=None, dist=0.0, origen=None):
        """origen = (punto, radio) de una explosion."""
        if not v.vivo:
            return
        mult = {"cabeza": 2.2 if v.casco else 3.5, "torso": 0.62 if v.chaleco else 1.0,
                "piernas": 0.65, "explosion": 0.85 if v.chaleco else 1.0}[zona]
        if v.derribado:
            mult = max(mult, 1.0)
        real = dano * mult
        v.vida -= real
        if atacante is not None and atacante is not v:
            v.ult_atacante = atacante
        d = np.asarray(d, dtype="f8")
        suelo = v.y + 0.012
        self._sangre(punto, d, 12 + (14 if zona == "cabeza" else 0) + int(min(real, 80) * 0.2), suelo)
        if zona in ("torso", "cabeza"):
            self._herida_cuerpo(v, punto, random.uniform(0.06, 0.1) + min(real, 80) * 0.0008)
        # salpicadura en la pared de atras (varias manchas, mas grandes con mas dano)
        t, normal, _ = self.fis.rayo(punto, d, 3.6)
        if normal is not None and zona != "explosion":
            base = punto + d * t
            self.calc.superficie(base, normal, random.uniform(0.35, 0.8) + min(real, 80) * 0.006, SANGRE_OSC)
            for _ in range(random.randint(1, 3)):
                off = np.random.normal(0, 0.25, 3)
                off -= normal * float(off @ normal)
                self.calc.superficie(base + off, normal, random.uniform(0.12, 0.3), SANGRE_OSC)
        # manchas en el suelo bajo la herida
        if random.random() < 0.6:
            gx, gz = punto[0] + random.gauss(0, 0.3), punto[2] + random.gauss(0, 0.3)
            gy = (v.y if v.estatico else self.fis.altura(gx, gz)) + 0.013
            gs = random.uniform(0.18, 0.4)
            self.calc.agregar((gx, gy, gz), (gs, 0.006, gs * random.uniform(0.6, 1.2)), SANGRE_OSC)
        # torso reventado por impactos muy fuertes (escopeta cerca, calibres grandes)
        if zona == "torso" and real >= 50 and not v.eviscerado and random.random() < 0.55:
            v.eviscerado = True
            self._visceras(v.pecho() + (0, -0.2, 0), d, random.randint(2, 4))
            self.audio.reproducir("gore", v.pecho(), vol=0.9, alcance=16)
        # piernas arrancadas por armas pesadas o escopeta a quemarropa
        if zona == "piernas" and arma is not None and v.vivo and \
                ((arma.perdigones > 1 and dist < 6 and random.random() < 0.35)
                 or (arma.dano >= 45 and random.random() < 0.25)):
            lado = random.choice(("pierna_d", "pierna_i"))
            if lado not in v.perdidos:
                self.desprender(v, lado, d * 3 + (0, 1.5, 0))
                if v.vida > 0 and not v.derribado and v.clase != "zombie":
                    v.vida = min(v.vida, 20.0)
                    v.sangrado = 4.0
        self.audio.reproducir("carne", punto, vol=0.8, alcance=10)
        self._salpicar_lente(punto, 0.6)
        v.supresion = 1.0
        if v.es_jugador:
            self.dano_pantalla = min(1.0, self.dano_pantalla + 0.55)
            self.temblor = max(self.temblor, 0.6)
            if random.random() < 0.4:
                self._gotas_lente(random.randint(1, 3))
        if v.derribado:
            if v.vida <= 0 or zona == "cabeza":
                self.matar(v, atacante, zona, d, arma=arma, dist=dist, origen=origen)
            return
        if v.vida <= 0:
            exceso = -v.vida
            mortal = (zona == "cabeza" or exceso > 60 or v.arrestado or v.rendido or v.clase == "zombie"
                      or (origen is not None and float(np.linalg.norm(v.pecho() - origen[0])) < origen[1] * 0.5))
            if mortal:
                self.matar(v, atacante, zona, d, arma=arma, dist=dist, origen=origen)
            else:
                self.derribar(v, atacante, d)
            return
        if real > 12:
            v.sangrado = min(4.0, v.sangrado + real * 0.025)
        if v.accion is not None and v.accion["tipo"] in ("vendar", "autocurar"):
            v.accion = None
        if v.t_dolor <= 0:
            v.t_dolor = 0.7
            self.audio.reproducir("dolor", v.ojo(), vol=0.9, alcance=20)
            if not v.es_jugador and v.clase != "zombie" and random.random() < 0.35:
                self.decir(v, random.choice(ia.FRASES["herido_mil" if v.equipo == MILITARES else "herido_narco"]))
        if not v.es_jugador and atacante is not None and atacante.equipo != v.equipo and v.activo:
            v.ia.ult_pos = (atacante.x, atacante.z)
            v.ia.t_sin_ver = min(v.ia.t_sin_ver, 1.0)
            v.ia.alerta = 1.0
            if v.ia.objetivo is None:
                v.ia.yaw_obj = math.atan2(atacante.x - v.x, atacante.z - v.z)

    # --------------------------------------------------------------- heridas
    def derribar(self, v, atacante, d):
        if v.vehiculo is not None:
            self.bajar(v, forzado=True)
        self._soltar_arma(v, d)
        v.derribado = True
        v.vida = 30.0
        v.t_desangre = 35.0 if v.es_jugador else 28.0
        v.t_muerte = 0.0
        v.sangrado = 0.0
        v.agachado = False
        v.accion = None
        v.rendido = False
        fx, fz = v.adelante()
        v.caida_dir = 1 if (d[0] * fx + d[2] * fz) > 0 else -1
        self.audio.reproducir("muerte", v.ojo(), vol=0.8, alcance=25)
        self.avisar(atacante, v, "derribado")
        if v.equipo == MILITARES and not v.es_jugador and random.random() < 0.7:
            self.decir(v, random.choice(ia.FRASES["medico"]), forzar=True)
        if v.es_jugador:
            self.ads = 0.0
            self.dano_pantalla = 1.0
            self.t_mensaje = 0.0

    def revivir(self, medico, v):
        v.derribado = False
        v.vida = 45.0
        v.sangrado = 0.0
        v.t_levantar = 0.6
        v.t_muerte = 0.0
        v.agachado = True
        v.ia.objetivo = None
        if "arma" in v.perdidos:
            v.perdidos.discard("arma")
        i = v.arma_con_municion()
        if i is not None:
            v.idx_arma = i
        self.avisar(medico, v, "reanimado")
        if v.equipo == MILITARES:
            self.stats["reanimados"] += 1
        self.decir(medico, random.choice(ia.FRASES["reanima"]), forzar=True)
        self.audio.reproducir("venda", v.ojo(), vol=0.7, alcance=8)
        if v.es_jugador:
            self.estatica = 0.6
            self.anunciar("REANIMADO", 2.0)

    def iniciar_accion(self, s, tipo, total, obj=None):
        if s.accion is not None:
            return False
        s.accion = dict(tipo=tipo, t=0.0, total=total, obj=obj)
        s.arma.cancelar_recarga()
        self.audio.reproducir("venda", s.ojo(), vol=0.6, alcance=8)
        if tipo == "revivir" and obj is not None and obj.es_jugador:
            self.anunciar(f"{s.nombre.upper()} TE ESTÁ REANIMANDO", 2.0)
        return True

    def _acciones(self, dt):
        for s in self.soldados:
            a = s.accion
            if a is None:
                continue
            if not s.activo:
                s.accion = None
                continue
            obj = a["obj"]
            if obj is not None:
                ok = obj.vivo and (obj.x - s.x) ** 2 + (obj.z - s.z) ** 2 < 2.6 ** 2
                ok = ok and (obj.derribado if a["tipo"] == "revivir" else obj.activo)
                if not ok:
                    s.accion = None
                    continue
            a["t"] += dt
            if a["t"] < a["total"]:
                continue
            s.accion = None
            botiquin = s.arma_de("botiquin")
            if a["tipo"] == "revivir":
                self.revivir(s, obj)
                if botiquin is not None:
                    botiquin.cargador = max(0, botiquin.cargador - 1)
            elif a["tipo"] == "curar":
                obj.vida = min(100.0, obj.vida + 45)
                obj.sangrado = 0.0
                if botiquin is not None:
                    botiquin.cargador = max(0, botiquin.cargador - 1)
                self.decir(s, random.choice(["Listo, ya estás.", "Te parché, sigue.", "Herida cerrada."]))
                if obj.es_jugador:
                    self.anunciar("CURADO +45", 1.5)
            elif a["tipo"] == "autocurar":
                s.vida = min(100.0, s.vida + 45)
                s.sangrado = 0.0
                if botiquin is not None:
                    botiquin.cargador = max(0, botiquin.cargador - 1)
            elif a["tipo"] == "vendar":
                s.vendas -= 1
                s.sangrado = 0.0
                s.vida = min(100.0, s.vida + 8)

    def _heridas(self, dt):
        j = self.jugador
        for s in self.soldados:
            if not s.vivo:
                continue
            if s.derribado:
                if s.t_desangre <= 0:
                    self.matar(s, s.ult_atacante, "desangrado", np.array((0.0, 0.0, 1.0)))
                    continue
                s.t_quejido -= dt
                if s.t_quejido <= 0:
                    s.t_quejido = random.uniform(4, 8)
                    self.audio.reproducir("quejido", s.ojo(), vol=0.7, alcance=14)
                    if not s.es_jugador and random.random() < 0.4:
                        self.decir(s, random.choice(ia.FRASES["medico"]))
            elif s.vida <= 0:
                self.derribar(s, s.ult_atacante, np.array((0.0, 0.0, 1.0)))
            if s.sangrado > 0 or s.derribado:
                s.t_goteo -= dt
                if s.t_goteo <= 0:
                    s.t_goteo = 0.35 / (s.sangrado + 0.6)
                    self.part.emitir(s.pecho(), 2, vel=(0, -0.5, 0), disp=0.25, tam=(0.03, 0.06),
                                     color=SANGRE_COL, vida=(1, 2), grav=9.8, modo=SANGRE, suelo=s.y + 0.012)
                    if random.random() < 0.35:
                        gs = random.uniform(0.12, 0.3) + 0.06 * s.sangrado
                        self.calc.agregar((s.x + random.gauss(0, 0.2), s.y + 0.013, s.z + random.gauss(0, 0.2)),
                                          (gs, 0.006, gs * random.uniform(0.6, 1.6)), SANGRE_OSC)
        # latido del jugador
        if j.vivo and (j.derribado or j.vida < 30):
            self.t_latido -= dt
            if self.t_latido <= 0:
                self.t_latido = 0.75 if j.derribado else 1.0
                self.audio.reproducir("latido", None, 0.8)
        # chorros de sangre de los munones (cada dos cuadros)
        self._par = not getattr(self, "_par", False)
        for s in self.soldados if self._par else ():
            for parte, t in s.chorros:
                marco, local = PUNTO_CHORRO[parte]
                M = s.marco(marco)
                p = (M @ np.array((*local, 1.0)))[:3]
                eje = M[:3, 1] if parte == "cabeza" else (M[:3, 0] * (1 if parte.endswith("_i") else -1))
                pulso = 0.6 + 0.4 * math.sin(self.tiempo * 9 + id(s) % 7)
                fuerza = min(1.0, t / 2.0) * pulso
                self.part.emitir(p, 3, vel=normalizar(eje) * 2.6 * fuerza + (0, 0.6, 0), disp=0.45,
                                 tam=(0.025, 0.05), color=SANGRE_COL, vida=(0.5, 1.2), grav=9.8, modo=SANGRE,
                                 suelo=self.fis.altura(p[0], p[2]) + 0.012 if not s.estatico else s.y + 0.012)

    # --------------------------------------------------------------- gore
    def _salpicar_lente(self, p, fuerza):
        cam = self.audio.pos
        dvec = np.asarray(p, "f8") - cam
        dist = float(np.linalg.norm(dvec))
        if dist > 4.5 or dist < 1e-3 or float(dvec @ self.cam_dir) / dist < 0.15:
            return
        if random.random() < fuerza * 1.4 * (1 - dist / 4.5):
            self._gotas_lente(int(1 + fuerza * 6 * (1 - dist / 4.5)))

    def _gotas_lente(self, n):
        for _ in range(n):
            r = random.uniform(0.012, 0.045)
            manchas = [(random.gauss(0, r * 0.9), random.gauss(0, r * 0.6), r * random.uniform(0.35, 0.8))
                       for _ in range(random.randint(3, 7))]
            escurre = random.uniform(0.02, 0.12) if random.random() < 0.6 else 0.0
            self.lente.append([random.uniform(0.08, 0.92), random.uniform(0.08, 0.85), r,
                               random.uniform(0.55, 0.85), random.uniform(5, 9), manchas, escurre])
        self.lente = self.lente[-40:]

    def _soltar_arma(self, v, d):
        """El arma cae al suelo como un trozo suelto."""
        if v.tendido or v.rendido or v.arrestado or "arma" in v.perdidos:
            return
        grupos, _, _ = v.brazos()
        g = grupos.get("arma")
        if g is None:
            return
        vel = np.asarray(d, "f8") * 1.5 + np.random.normal(0, 0.8, 3) + (0, 1.5, 0)
        self.trozos.agregar(g, v.matriz_brazos(), (-0.1, -0.08, 0.35), vel, giro=5, sangra=0, radio=0.05)

    def desprender(self, v, parte, vel, sangra=3.0, chorro=True):
        if parte in v.perdidos or v.desintegrado:
            return
        grupo, marco, centro = v.grupo_local(parte)
        if grupo is None:
            return
        W = v.marco(marco)
        self.trozos.agregar(grupo, W, centro, vel, giro=random.uniform(6, 14), sangra=sangra,
                            radio=0.12 if parte != "torso" else 0.2)
        v.perdidos.add(parte)
        if chorro and parte != "torso":
            v.chorros.append([parte, random.uniform(3.5, 6.5)])
        p = (W @ np.array((*centro, 1.0)))[:3]
        self._sangre(p, normalizar(np.asarray(vel, "f8")), 40, self.fis.altura(p[0], p[2]) + 0.012, 1.6)
        self.part.emitir(p, 14, vel=np.asarray(vel) * 0.4 + (0, 2, 0), disp=2.2, tam=(0.03, 0.08), color=CARNE,
                         vida=(3, 6), grav=9.8, suelo=self.fis.altura(p[0], p[2]) + 0.03)
        self.part.emitir(p, 5, vel=np.asarray(vel) * 0.4 + (0, 2, 0), disp=2.0, tam=(0.02, 0.05), color=HUESO,
                         vida=(3, 6), grav=9.8, suelo=self.fis.altura(p[0], p[2]) + 0.03)
        self._visceras(p, normalizar(np.asarray(vel, "f8")), random.randint(1, 2), sangra=2.5)
        gy = self.fis.altura(p[0], p[2]) + 0.014
        s0 = random.uniform(0.5, 0.9)
        self.calc.agregar((p[0], gy, p[2]), (0.2, 0.006, 0.2), SANGRE_OSC, objetivo=(s0, 0.006, s0), tasa=0.6)
        self.audio.reproducir("gore", p, vol=0.9, alcance=16)
        self._salpicar_lente(p, 1.0)
        if v.equipo == NARCOS or v.equipo == MILITARES:
            self.stats["desmembrados"] += 1

    def reventar_cabeza(self, v, d):
        """Escopetazo a quemarropa: la cabeza estalla."""
        if "cabeza" in v.perdidos:
            return
        p = (v.marco("sup") @ np.array((0, 1.65, 0, 1.0)))[:3]
        v.perdidos.add("cabeza")
        v.chorros.append(["cabeza", random.uniform(4, 7)])
        suelo = v.y + 0.012
        self.part.emitir(p, 140, vel=d * 5.5 + (0, 1.5, 0), disp=3.0, tam=(0.03, 0.09), color=SANGRE_COL,
                         vida=(0.6, 1.8), grav=9.8, modo=SANGRE, suelo=suelo)
        self.part.emitir(p, 30, vel=d * 4.5 + (0, 2, 0), disp=2.8, tam=(0.03, 0.07), color=CARNE,
                         vida=(4, 8), grav=9.8, suelo=suelo + 0.02)
        self.part.emitir(p, 16, vel=d * 4.5 + (0, 2, 0), disp=2.8, tam=(0.02, 0.05), color=HUESO,
                         vida=(4, 8), grav=9.8, suelo=suelo + 0.02)
        self.part.emitir(p, 10, vel=d * 3 + (0, 1.5, 0), disp=2.0, tam=(0.03, 0.05), color=(0.85, 0.7, 0.68),
                         vida=(4, 8), grav=9.8, suelo=suelo + 0.02)
        self._visceras(p, d, random.randint(2, 3), sangra=2.0)
        for _ in range(3):
            q = p + d * random.uniform(0.8, 2.6) + np.random.normal(0, 0.5, 3)
            gy = self.fis.altura(q[0], q[2]) + 0.014
            s0 = random.uniform(0.3, 0.7)
            self.calc.agregar((q[0], gy, q[2]), (s0, 0.006, s0 * random.uniform(0.5, 1.4)), SANGRE_OSC)
        self.part.emitir(p, 8, vel=d * 1.5, disp=0.6, tam=(0.2, 0.35), color=(0.45, 0.04, 0.04), alfa=0.5,
                         vida=(0.4, 0.8), modo=TRANSPARENTE, crece=1.6)
        t, normal, _ = self.fis.rayo(p, d, 4.0)
        if normal is not None:
            self.calc.superficie(p + d * t, normal, random.uniform(0.6, 1.0), SANGRE_OSC)
        self.audio.reproducir("gore", p, vol=1.0, alcance=18)
        self._salpicar_lente(p, 1.6)
        self.stats["desmembrados"] += 1

    def desintegrar(self, v, origen):
        """Explosion casi encima: el cuerpo vuela en pedazos."""
        if v.desintegrado:
            return
        base = v.pecho()
        for parte in ["cabeza"] + EXTREMIDADES + ["torso"]:
            if parte in v.perdidos:
                continue
            grupo, marco, centro = v.grupo_local(parte)
            if grupo is None:
                continue
            W = v.marco(marco)
            p = (W @ np.array((*centro, 1.0)))[:3]
            dirv = normalizar(p - origen + np.random.normal(0, 0.3, 3))
            vel = dirv * random.uniform(6, 11) + (0, random.uniform(3, 7), 0)
            self.trozos.agregar(grupo, W, centro, vel, giro=random.uniform(8, 18), sangra=4.0,
                                radio=0.12 if parte != "torso" else 0.2)
            v.perdidos.add(parte)
        v.desintegrado = True
        v.chorros = []
        suelo = self.fis.altura(base[0], base[2]) + 0.012
        self.part.emitir(base, 220, vel=(0, 3, 0), disp=6, tam=(0.03, 0.1), color=SANGRE_COL,
                         vida=(0.6, 2.0), grav=9.8, modo=SANGRE, suelo=suelo)
        self.part.emitir(base, 70, vel=(0, 4, 0), disp=6, tam=(0.03, 0.09), color=CARNE, vida=(5, 10),
                         grav=9.8, suelo=suelo + 0.02)
        self.part.emitir(base, 25, vel=(0, 4, 0), disp=5, tam=(0.02, 0.06), color=HUESO, vida=(5, 10),
                         grav=9.8, suelo=suelo + 0.02)
        self._visceras(base, np.array((0.0, 1.0, 0.0)), random.randint(5, 8), sangra=4.0)
        for _ in range(6):
            q = base + np.random.normal(0, 2.2, 3)
            gy = self.fis.altura(q[0], q[2]) + 0.014
            s0 = random.uniform(0.4, 1.0)
            self.calc.agregar((q[0], gy, q[2]), (s0, 0.006, s0 * random.uniform(0.5, 1.5)), SANGRE_OSC)
        self.part.emitir(base, 10, vel=(0, 1, 0), disp=1.5, tam=(0.3, 0.6), color=(0.4, 0.03, 0.03), alfa=0.55,
                         vida=(0.5, 1.0), modo=TRANSPARENTE, crece=1.4)
        s = random.uniform(3.0, 4.2)
        self.calc.agregar((base[0], suelo + 0.002, base[2]), (0.3, 0.006, 0.3), SANGRE_OSC,
                          objetivo=(s, 0.006, s), tasa=2.5)
        self.audio.reproducir("gore", base, vol=1.0, alcance=20)
        self._salpicar_lente(base, 2.0)
        self.stats["desmembrados"] += 1

    def _gore_explosion(self, v, origen, radio):
        dist = float(np.linalg.norm(v.pecho() - origen))
        if dist < radio * 0.3:
            self.desintegrar(v, origen)
        elif dist < radio * 0.7:
            if not v.eviscerado and random.random() < 0.55:
                v.eviscerado = True
                self._visceras(v.pecho(), normalizar(v.pecho() - origen), random.randint(2, 4))
            opciones = [p for p in EXTREMIDADES + ["cabeza"] if p not in v.perdidos]
            random.shuffle(opciones)
            for parte in opciones[:random.choice((1, 2, 2, 3, 3, 4))]:
                grupo, marco, centro = v.grupo_local(parte)
                if grupo is None:
                    continue
                p = (v.marco(marco) @ np.array((*centro, 1.0)))[:3]
                vel = normalizar(p - origen) * random.uniform(5, 9) + (0, random.uniform(2.5, 5), 0)
                self.desprender(v, parte, vel)

    # --------------------------------------------------------------- muerte
    def matar(self, v, atacante, zona, d, arma=None, dist=0.0, origen=None):
        if v.vehiculo is not None:
            self.bajar(v, forzado=True)
        if self.conq.activo and v.vivo:
            self.conq.tickets[v.equipo] = max(0, self.conq.tickets[v.equipo] - 1)
        era_derribado = v.derribado
        injusto = ((v.rendido or (v.derribado and origen is None)) and atacante is not None
                   and atacante.equipo == MILITARES)
        d = np.asarray(d, dtype="f8")
        self._soltar_arma(v, d)
        v.vivo = False
        v.derribado = False
        v.vida = 0.0
        v.accion = None
        if not era_derribado:
            v.t_muerte = 0.0
            fx, fz = v.adelante()
            v.caida_dir = 1 if (d[0] * fx + d[2] * fz) > 0 else -1
        v.agachado = False
        # gore
        if zona == "cabeza" and arma is not None:
            if arma.perdigones > 1 and dist < 11:
                self.reventar_cabeza(v, d)
            elif arma.clave in ("tirador", "dmr"):
                if random.random() < 0.55:
                    self.reventar_cabeza(v, d)
                else:
                    self.desprender(v, "cabeza", d * random.uniform(5, 8) + (0, 2.5, 0))
            elif arma.dano >= 30 and random.random() < 0.35:
                self.reventar_cabeza(v, d)
            elif arma.dano >= 30 and random.random() < 0.2:
                self.desprender(v, "cabeza", d * random.uniform(5, 8) + (0, 2.5, 0))
        elif zona == "torso" and arma is not None and not v.eviscerado and \
                ((arma.perdigones > 1 and dist < 8) or (arma.dano >= 45 and random.random() < 0.4)
                 or random.random() < 0.08):
            v.eviscerado = True
            self._visceras(v.pecho() + (0, -0.2, 0), d, random.randint(2, 4))
            self.part.emitir(v.pecho(), 60, vel=d * 3 + (0, 1, 0), disp=2.0, tam=(0.03, 0.08), color=SANGRE_COL,
                             vida=(0.5, 1.5), grav=9.8, modo=SANGRE, suelo=v.y + 0.012)
            self.audio.reproducir("gore", v.pecho(), vol=0.9, alcance=16)
        if origen is not None:
            self._gore_explosion(v, origen[0], origen[1])
        if zona != "cabeza" or random.random() < 0.3:
            if not v.desintegrado and "cabeza" not in v.perdidos:
                self.audio.reproducir("muerte", v.ojo(), vol=1.0, alcance=28)
        if zona == "cabeza" and "cabeza" not in v.perdidos:
            self.part.emitir(v.ojo(), 25, vel=d * 4 + (0, 1.5, 0), disp=2.0, tam=(0.03, 0.08), color=SANGRE_COL,
                             vida=(0.5, 1.4), grav=9.8, modo=SANGRE, suelo=v.y + 0.012)
        if not v.desintegrado and not era_derribado:
            fx, fz = v.adelante()
            cx, cz = v.x + fx * v.caida_dir * 0.9, v.z + fz * v.caida_dir * 0.9
            y = (v.y if v.estatico else self.fis.altura(cx, cz)) + 0.013 + random.uniform(0, 0.004)
            self.calc.agregar((cx, y, cz), (0.2, 0.006, 0.2), SANGRE_OSC,
                              objetivo=(random.uniform(1.8, 2.8), 0.006, random.uniform(1.8, 2.8)), tasa=0.3)
            # charco mas oscuro y espeso al centro
            self.calc.agregar((cx, y + 0.001, cz), (0.1, 0.006, 0.1), (0.16, 0.005, 0.005),
                              objetivo=(random.uniform(0.9, 1.3), 0.006, random.uniform(0.9, 1.3)), tasa=0.12)
        if v.desintegrado:
            detalle = "despedazado"
        elif zona == "desangrado":
            detalle = "se desangró"
        elif "cabeza" in v.perdidos:
            detalle = "decapitado"
        else:
            detalle = {"cabeza": "cabeza", "explosion": "explosión", "atropellado": "atropellado"}.get(zona, "")
        self.avisar(atacante, v, detalle)
        if v.equipo == NARCOS:
            self.stats["abatidos"] += 1
            if injusto:
                self.stats["injustificados"] += 1
            if atacante is not None and atacante.equipo == MILITARES and not atacante.es_jugador \
                    and random.random() < 0.3:
                self.decir(atacante, random.choice(ia.FRASES["abatido"]))
        else:
            self.stats["bajas_propias"] += 1
            testigos = [m for m in self.militares if m.activo and m is not v and not m.es_jugador
                        and (m.x - v.x) ** 2 + (m.z - v.z) ** 2 < 400]
            if testigos:
                frase = ia.FRASES["comandante"] if v.clase == "comandante" else ia.FRASES["caido"]
                self.decir(random.choice(testigos), random.choice(frase))
        if v.clase == "comandante":
            self.moral[v.equipo] = max(0.5, self.moral[v.equipo] - 0.3)
            if v.equipo == NARCOS:
                self.anunciar("JEFE DE PLAZA ABATIDO · los narcos dudan", 3.0)
            else:
                self.anunciar("COMANDANTE CAÍDO · sin apoyo de mortero", 3.0)
        if atacante is not None and atacante.es_jugador and v.equipo == NARCOS:
            self.stats["bajas_jugador"] += 1
        if v.es_jugador:
            self.stats["muertes"] = self.stats.get("muertes", 0) + 1
            self.estado = "caido"
            self.t_estado = 0.0
            self.camara_muerto = v
            self.dano_pantalla = 1.0
            self.ads = 0.0

    def _transferir(self):
        if self.conq.activo:
            self.estado = "despliegue"
            self.t_despliegue = 0.0
            self.despliegue_sel = 0
            self.prompt = ""
            return
        vivos = [m for m in self.militares if m.activo]
        if not vivos:
            self.estado = "derrota"
            self.t_estado = 0.0
            self.anunciar("MISIÓN FALLIDA · SIN UNIDADES", 6.0)
            return
        muerto = self.camara_muerto
        nuevo = min(vivos, key=lambda m: (m.x - muerto.x) ** 2 + (m.z - muerto.z) ** 2)
        self.jugador.es_jugador = False
        nuevo.es_jugador = True
        if armeria.BOTS and self.config["modo"] != "campana":
            armeria.equipar_jugador(nuevo)
        nuevo.ia.ruta = []
        nuevo.agachado = False
        nuevo.accion = None
        self.jugador = nuevo
        self.camara_muerto = None
        self.estado = "jugando"
        self.estatica = 1.0
        self.ads = 0.0
        self.lente = []
        self.audio.reproducir("radio", None, 0.8)
        self.anunciar(f"TRANSMISIÓN · {nuevo.nombre.upper()} · {self.nombre_rol(nuevo).upper()}", 3.0)

    # =============================================================== explosiones
    def explosion(self, p, radio, dano, atacante, fuerza=1.0):
        p = np.asarray(p, dtype="f8")
        suelo = self.fis.altura(p[0], p[2])
        for s in self.soldados:
            if s.desintegrado:
                continue
            pecho = s.pecho()
            dist = float(np.linalg.norm(pecho - p))
            if not s.vivo:
                if dist < radio * 0.55:
                    self._gore_explosion(s, p, radio)
                continue
            if s.oculto:
                if dist < radio:
                    self.herir(s, dano * (1 - dist / radio) ** 1.5 * 0.2, atacante, "explosion", pecho,
                               normalizar(pecho - p))
                continue
            if dist < radio and self.fis.visible(p + (0, 0.3, 0), pecho):
                k = 1 - dist / radio
                self.herir(s, dano * k ** 1.5, atacante, "explosion", pecho, normalizar(pecho - p),
                           origen=(p, radio))
                s.supresion = 1.0
        self.trozos.empujar(p, radio * 1.3, fuerza)
        self._explosion_vehiculos(p, radio, dano, atacante)
        for b in self.barriles:
            if b.activo and b.t_mecha is None:
                dist = float(np.linalg.norm(b.centro - p))
                if dist < radio * 0.8:
                    b.t_mecha = random.uniform(0.12, 0.4)
                    b.atacante = atacante
        f = fuerza
        cerca_suelo = p[1] - suelo < 0.8
        # bola de fuego
        self.part.emitir(p + (0, 0.3, 0), int(55 * f), vel=(0, 4, 0), disp=5 * f, tam=(0.3 * f, 0.7 * f),
                         color=(1, 0.55, 0.15), vida=(0.15, 0.5), emis=1.0, arrastre=3, crece=1.6)
        self.part.emitir(p + (0, 0.5, 0), int(20 * f), vel=(0, 2, 0), disp=2.5 * f, tam=(0.5, 1.0),
                         color=(1, 0.8, 0.35), vida=(0.08, 0.2), emis=1.0, crece=3)
        # onda expansiva
        for i in range(16):
            a = i / 16 * 2 * math.pi
            v = (math.cos(a) * 14 * f, 0.3, math.sin(a) * 14 * f)
            self.part.emitir(p + (0, 0.25, 0), 1, vel=v, disp=0.5, tam=(0.4, 0.7), color=(0.72, 0.68, 0.6),
                             alfa=0.35, vida=(0.35, 0.6), modo=TRANSPARENTE, crece=2.2, arrastre=4)
        # columna de humo
        self.part.emitir(p + (0, 0.8, 0), int(20 * f), vel=(0, 3.2, 0), disp=1.4, tam=(0.9, 1.7),
                         color=(0.14, 0.13, 0.12), alfa=0.75, vida=(3.5, 7.0), modo=TRANSPARENTE, crece=0.35,
                         arrastre=0.8)
        self.part.emitir(p + (0, 0.6, 0), int(10 * f), vel=(0, 1.0, 0), disp=3.0, tam=(0.8, 1.5),
                         color=(0.3, 0.28, 0.25), alfa=0.55, vida=(2.0, 4.0), modo=TRANSPARENTE, crece=0.4,
                         arrastre=1.5)
        # escombros y chispas
        self.part.emitir(p, int(45 * f), vel=(0, 7, 0), disp=5, tam=(0.05, 0.16), color=(0.3, 0.25, 0.18),
                         vida=(1.0, 2.5), grav=9.8, suelo=suelo)
        self.part.emitir(p, int(30 * f), vel=(0, 3, 0), disp=10, tam=(0.02, 0.04), color=(1, 0.9, 0.5),
                         vida=(0.2, 0.6), emis=1.0, grav=4)
        if cerca_suelo:
            self.calc.agregar((p[0], suelo + 0.013, p[2]), (2.8 * f, 0.006, 2.8 * f), (0.05, 0.045, 0.04))
        self.luces_temp.append([p + (0, 1, 0), 20.0 * f, (3.0, 1.8, 0.8), 0.4, 0.4])
        self.audio.reproducir("explosion", p, vol=min(1.0, 0.85 * f + 0.15), alcance=80)
        eq = atacante.equipo if atacante is not None else NARCOS
        self.ruidos.append((p[0], p[2], 120.0, eq, self.tiempo, atacante))
        cam = self.audio.pos
        dc = float(np.linalg.norm(cam - p))
        self.temblor = max(self.temblor, 2.2 * f * max(0.0, 1 - dc / 35))
        if dc < 14 and self.fis.visible(p + (0, 0.5, 0), cam):
            self.flash = max(self.flash, 0.9 * (1 - dc / 14))
        if dc < radio * 1.2 and self.jugador.vivo:
            self.audio.zumbido(1 - dc / (radio * 1.2))

    def danar_barril(self, b, dano, atacante):
        if not b.activo:
            return
        b.vida -= dano
        self.part.emitir(b.centro + (0, 0.2, 0), 5, vel=(0, 2, 0), disp=2, tam=(0.02, 0.04), color=(1, 0.8, 0.4),
                         vida=(0.1, 0.3), emis=1.0, grav=6)
        if b.vida <= 0 and b.t_mecha is None:
            b.t_mecha = random.uniform(0.05, 0.25)
            b.atacante = atacante

    def _barriles(self, dt):
        for b in self.barriles:
            if not b.activo or b.t_mecha is None:
                continue
            b.t_mecha -= dt
            self.part.emitir(b.centro + (0, 0.5, 0), 2, vel=(0, 2, 0), disp=0.5, tam=(0.1, 0.2), color=(1, 0.5, 0.1),
                             vida=(0.1, 0.25), emis=1.0)
            if b.t_mecha <= 0:
                b.activo = False
                self.fis.desactivar(b.caja.idx_fis)
                c = b.centro
                self.explosion(c, 7.5, 230, b.atacante, 1.3)
                base = (c[0], c[1] - b.caja.t[1] / 2 + 0.05, c[2])
                self.fuegos_temp.append([base, 0.8, random.uniform(10, 16)])
                for _ in range(4):
                    vel = np.random.normal(0, 4, 3) + (0, 7, 0)
                    g = empaquetar([pieza((0, 0, 0), (random.uniform(0.2, 0.45), 0.04, random.uniform(0.2, 0.4)),
                                          tuple(b.C[0, :3]))])
                    self.trozos.agregar(g, T(*c), (0, 0, 0), vel, giro=12, sangra=0, radio=0.04)

    def explosion_plasma(self, p, pr):
        """Arma maravillosa del modo zombies: estallido verde que solo dana al bando contrario."""
        p = np.asarray(p, dtype="f8")
        radio = 4.5 if not getattr(pr, "mejorada", False) else 6.5
        for s in list(self.soldados):
            if not s.vivo or s.equipo == pr.lanzador.equipo:
                continue
            dist = float(np.linalg.norm(s.pecho() - p))
            if dist < radio:
                self.herir(s, 2200 * (1 - dist / radio * 0.5), pr.lanzador, "explosion", s.pecho(),
                           normalizar(s.pecho() - p + (0, 0.5, 0)), origen=(p, radio))
        self.part.emitir(p, 40, vel=(0, 2, 0), disp=6, tam=(0.1, 0.3), color=(0.3, 1.0, 0.4), vida=(0.2, 0.6),
                         emis=1.0, arrastre=3)
        self.luces_temp.append([p + (0, 0.5, 0), 12.0, (0.6, 2.4, 0.8), 0.3, 0.3])
        self.audio.reproducir("explosion", p, vol=0.6, alcance=50)

    def _explotar(self, g):
        self.explosion(g.p, 9.0, 230, g.lanzador, 1.0)

    def _proyectiles(self, dt):
        for pr in list(self.proyectiles):
            antes = pr.p.copy()
            paso = float(np.linalg.norm(pr.v)) * dt
            dv = normalizar(pr.v)
            golpe_v = None
            for v in self.vehiculos:
                if pr.lanzador is not None and v is pr.lanzador.vehiculo:
                    continue
                tv = v.rayo(antes, dv, paso + 0.3)
                if tv is not None and (golpe_v is None or tv < golpe_v[0]):
                    golpe_v = (tv, v)
            if golpe_v is not None:
                pr.p = antes + dv * golpe_v[0]
                pr.recorrido += golpe_v[0]
                res = (pr.p.copy(), None)
                if pr.armada:
                    self.danar_vehiculo(golpe_v[1], 260 if pr.tipo == "cohete" else 150, pr.lanzador)
            else:
                res = pr.actualizar(dt, self.fis, [x for x in self.soldados if not x.oculto])
            if pr.tipo == "cohete":
                self.part.emitir(antes, 3, vel=-pr.v * 0.05, disp=0.25, tam=(0.18, 0.35), color=(0.72, 0.7, 0.66),
                                 alfa=0.45, vida=(1.2, 2.4), modo=TRANSPARENTE, crece=0.8, radio=0.05)
                self.part.emitir(antes, 2, vel=-pr.v * 0.2, disp=0.5, tam=(0.08, 0.15), color=(1, 0.65, 0.2),
                                 vida=(0.04, 0.1), emis=1.0)
                self.luces_temp.append([pr.p.copy(), 6.0, (1.4, 0.8, 0.3), 0.03, 0.03])
            else:
                self.part.emitir(antes, 1, vel=(0, 0.2, 0), disp=0.05, tam=(0.05, 0.08), color=(0.6, 0.6, 0.6),
                                 alfa=0.2, vida=(0.3, 0.6), modo=TRANSPARENTE, crece=0.6)
            if res is None:
                continue
            self.proyectiles.remove(pr)
            punto, victima = res
            d = normalizar(pr.v)
            if not pr.armada:
                # sin armar: golpe seco, sin explosion
                if victima is not None and victima.vivo:
                    self.herir(victima, 60, pr.lanzador, "torso", victima.pecho(), d)
                self.part.emitir(punto, 8, vel=-d * 2, disp=1.5, tam=(0.03, 0.06), color=(0.4, 0.38, 0.3),
                                 vida=(0.3, 0.6), grav=9.8, suelo=punto[1] - 2)
                self.audio.reproducir("impacto", punto, vol=0.9, alcance=15)
                continue
            if victima is not None and victima.vivo and pr.tipo != "plasma":
                self.herir(victima, 120, pr.lanzador, "explosion", victima.pecho(), d, origen=(punto, 1.0))
            if pr.tipo == "plasma":
                self.explosion_plasma(punto, pr)
            elif pr.tipo == "cohete":
                self.explosion(punto, 7.5, 270, pr.lanzador, 1.4)
            else:
                self.explosion(punto, 6.0, 190, pr.lanzador, 1.0)

    # =============================================================== mortero
    def mortero_listo(self, equipo):
        return self.t_mortero[equipo] <= 0

    def pedir_mortero(self, s, x, z):
        if not self.mortero_listo(s.equipo) or s.clase != "comandante":
            return False
        self.t_mortero[s.equipo] = MORTERO_ESPERA
        for i in range(5):
            a = random.uniform(0, 2 * math.pi)
            r = random.uniform(0, 7)
            self.morteros.append([4.0 + i * 0.9 + random.uniform(0, 0.4), x + math.cos(a) * r,
                                  z + math.sin(a) * r, s, False])
        self.decir(s, random.choice(ia.FRASES["mortero"]), forzar=True)
        self.audio.reproducir("radio", s.ojo() if not s.es_jugador else None, 0.8, alcance=20)
        if s.es_jugador:
            self.anunciar("MORTERO EN CAMINO · 5 PROYECTILES", 2.5)
        return True

    def _morteros(self, dt):
        for equipo in self.t_mortero:
            self.t_mortero[equipo] = max(0.0, self.t_mortero[equipo] - dt)
        for m in list(self.morteros):
            m[0] -= dt
            if m[0] < 1.6 and not m[4]:
                m[4] = True
                self.audio.reproducir("mortero", (m[1], self.fis.altura(m[1], m[2]) + 8, m[2]), vol=1.0, alcance=45)
            if m[0] <= 0:
                self.morteros.remove(m)
                t, _, _ = self.fis.rayo((m[1], 80.0, m[2]), (0.0, -1.0, 0.0), 200)
                y = 80.0 - t
                self.explosion((m[1], y + 0.1, m[2]), 8.5, 270, m[3], 1.5)

    def punto_apuntado(self, alcance=300):
        ojo, frente, _ = self.camara()
        t, normal, _ = self.fis.rayo(ojo, frente, alcance)
        if normal is None:
            return None
        return ojo + frente * t

    # =============================================================== granadas, gritos, arrestos
    def lanzar_granada(self, s, tipo, objetivo=None):
        if tipo == "frag":
            if s.frag <= 0:
                return False
            s.frag -= 1
        else:
            if s.gas <= 0:
                return False
            s.gas -= 1
        o = s.ojo() + s.direccion() * 0.4
        if objetivo is None:
            v = s.direccion() * 13.0 + np.array((s.vx, 2.5, s.vz))
        else:
            dx, dz = objetivo[0] - o[0], objetivo[2] - o[2]
            dist = math.hypot(dx, dz) or 1.0
            dy = objetivo[1] - o[1]
            th = 0.6
            c = math.cos(th)
            den = 2 * c * c * (dist * math.tan(th) - dy)
            vel = min(math.sqrt(9.8 * dist * dist / den), 18.0) if den > 0.1 else 14.0
            v = np.array((dx / dist * vel * c, vel * math.sin(th), dz / dist * vel * c))
        self.granadas.append(Granada(tipo, o, v, s))
        if s.equipo == MILITARES:
            frase = "¡Granada fuera!" if tipo == "frag" else "¡Gas, gas, gas!"
        else:
            frase = "¡Ahí les va!"
        self.decir(s, frase, forzar=s.es_jugador)
        self.audio.reproducir("pin", s.ojo(), vol=0.6, alcance=8)
        return True

    def gritar(self, s):
        if self.t_grito > 0:
            return
        self.t_grito = 1.6
        self.decir(s, random.choice(GRITOS_JUGADOR), forzar=True)
        d = s.direccion()
        cerca = [m for m in self.militares if m.activo]
        for n in self.narcos:
            if not n.activo:
                continue
            dist = math.hypot(n.x - s.x, n.z - s.z)
            if dist > 16 or not self.linea_vista(s.ojo(), n.ojo()):
                continue
            hacia = normalizar(n.pecho() - s.ojo())
            apuntado = float(hacia @ d) > 0.97
            aliados = sum(1 for m in cerca if (m.x - n.x) ** 2 + (m.z - n.z) ** 2 < 100)
            prob = (0.08 + 0.45 * (1 - n.vida / 100) + 0.45 * n.en_gas + 0.25 * n.supresion
                    + (0.2 if (n.arma.recargando or n.arma.cargador == 0) else 0.0)
                    + (0.15 if apuntado else 0.0) + 0.08 * max(0, aliados - 1)
                    + 0.6 * (1 - self.moral[NARCOS]))
            if n.estatico:
                prob *= 0.5
            if n.clase == "comandante":
                prob *= 0.4
            elif self.comandante_cerca(n, 15):
                prob *= 0.55
            if random.random() < min(prob, 0.9):
                self.rendir(n)
            else:
                n.ia.ult_pos = (s.x, s.z)
                n.ia.t_sin_ver = min(n.ia.t_sin_ver, 1.0)
                n.ia.alerta = 1.0
                if random.random() < 0.5:
                    self.decir(n, random.choice(ia.FRASES["niega"]))

    def rendir(self, n):
        n.rendido = True
        n.agachado = True
        n.accion = None
        n.ia.objetivo = None
        n.ia.t_rendicion = random.uniform(8, 16)
        self.stats["rendidos"] += 1
        self.decir(n, random.choice(ia.FRASES["rinde"]), forzar=True)
        self.avisar(None, n, "se rindió")

    def traicion(self, n):
        n.rendido = False
        n.agachado = False
        i = n.idx_de("pistola")
        if i is not None:
            n.idx_arma = i
        n.ia.t_reaccion = 0.2
        n.ia.alerta = 1.0
        self.decir(n, random.choice(ia.FRASES["traicion"]), forzar=True)

    def arrestar(self, s, n):
        n.arrestado = True
        n.rendido = True
        n.accion = None
        self.stats["arrestados"] += 1
        self.decir(s, random.choice(["Asegurado.", "Detenido, lo tengo.", "Sospechoso asegurado."]), forzar=True)
        self.avisar(s, n, "arrestado")

    # =============================================================== jugador
    def direccion_apuntado(self):
        j = self.jugador
        if not self.tercera:
            return j.direccion()
        ojo, frente, _ = self.camara()
        t, _, _ = self.fis.rayo(ojo, frente, 300)
        for e in self.soldados:
            if e is j:
                continue
            te = e.rayo(ojo, frente, t)
            if te is not None and te < t:
                t = te
        return normalizar(ojo + frente * t - j.ojo())

    def objetivo_medico(self, j):
        """(tipo, soldado, duracion) que el medico jugador puede atender, o None."""
        if j.clase != "medico":
            return None
        bot = j.arma_de("botiquin")
        if bot is None or bot.cargador <= 0:
            return None
        a = self.aliado_derribado(j, 2.2)
        if a is not None:
            return ("revivir", a, 3.5)
        a = self.aliado_herido(j, 2.2, umbral=85)
        if a is not None:
            return ("curar", a, 2.0)
        return None

    def _controlar_derribado(self, e, dt):
        j = self.jugador
        j.yaw -= e.dx * SENSIBILIDAD * 0.5
        j.pitch = max(-0.3, min(1.2, j.pitch - e.dy * SENSIBILIDAD * 0.5))
        j.mover(self.fis, 0, 0, dt, 0)
        self.prompt = "[F] Pedir médico   ·   [Espacio] Rendirse"
        for k in e.pulsadas:
            if k == pygame.K_f and self.t_grito <= 0:
                self.t_grito = 3.0
                self.llamada_medico = self.tiempo
                self.decir(j, random.choice(ia.FRASES["medico"]), forzar=True)
            elif k == pygame.K_SPACE:
                self.matar(j, None, "desangrado", np.array((0.0, 0.0, 1.0)))

    def controlar(self, e, dt):
        j = self.jugador
        if j.derribado:
            self._controlar_derribado(e, dt)
            return
        if j.vehiculo is not None:
            if self._controlar_vehiculo(e, dt) and j.vehiculo is not None:
                self._gatillo(e, j, False)
            return
        fovf = self.fov / FOV_BASE
        j.yaw -= e.dx * SENSIBILIDAD * fovf
        j.pitch = max(-1.45, min(1.45, j.pitch - e.dy * SENSIBILIDAD * fovf))
        self.sway = np.clip(self.sway + np.array((-e.dx, e.dy)) * 0.0003, -0.03, 0.03)
        t = e.teclas
        adel = int(t[pygame.K_w]) - int(t[pygame.K_s])
        lat = int(t[pygame.K_d]) - int(t[pygame.K_a])
        if j.accion is not None and (adel or lat):
            j.accion = None
        fx, fz = j.adelante()
        rx, rz = j.derecha()
        mx, mz = fx * adel + rx * lat, fz * adel + rz * lat
        n = math.hypot(mx, mz)
        apuntando = e.der and j.t_cambio <= 0 and not j.arma.tipo.herramienta
        ergo = j.arma.tipo.ergonomia
        self.ads += ((1.0 if apuntando else 0.0) - self.ads) * min(1.0, dt * 12 * (0.55 + ergo / 100 * 0.9))
        correr = bool(t[pygame.K_LSHIFT]) and adel > 0 and not apuntando and not e.izq
        if correr:
            j.agachado = False
        vel = 5.4 if correr else (1.7 if j.agachado else (2.2 if self.ads > 0.5 else 3.4))
        vel *= max(0.86, 1.0 - max(0.0, j.arma.tipo.peso - 3.5) * 0.02)       # armas pesadas
        self.paso(j, j.mover(self.fis, mx / n, mz / n, dt, vel) if n else j.mover(self.fis, 0, 0, dt, 0))
        j.corriendo = correr

        teclas_armas = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2, pygame.K_4: 3, pygame.K_5: 4}
        arresto = self.rendido_cercano(j, 2.4)
        for k in e.pulsadas:
            if k in (pygame.K_c, pygame.K_LCTRL):
                j.agachado = not j.agachado
            elif k in teclas_armas:
                if j.cambiar_arma(teclas_armas[k]):
                    self.audio.reproducir("equipar", None, 0.6)
            elif k == pygame.K_r:
                if j.arma.recargar():
                    self.audio.reproducir("recarga", None, 0.7)
            elif k == pygame.K_g:
                self.lanzar_granada(j, "frag")
            elif k == pygame.K_t:
                self.lanzar_granada(j, "gas")
            elif k == pygame.K_f:
                self.gritar(j)
            elif k == pygame.K_e:
                if arresto is not None:
                    self.arrestar(j, arresto)
                    arresto = None
                elif self.objetivo_medico(j) is None:
                    v = self.vehiculo_cercano(j)
                    if v is not None:
                        self._tercera_previa = self.tercera
                        self.subir(j, v, v.libre("cap"))
                        self._yaw_veh_prev = v.yaw
                        return
            elif k == pygame.K_b:
                if j.vendas > 0 and (j.sangrado > 0 or j.vida < 100):
                    self.iniciar_accion(j, "vendar", 1.6)
                elif j.vendas <= 0:
                    self.anunciar("SIN VENDAS", 1.2)
            elif k == pygame.K_x:
                self._llamar_mortero(j)
            elif k == pygame.K_v:
                self.tercera = not self.tercera
            elif k == pygame.K_q:
                self.orden = "seguir" if self.orden == "avanzar" else "avanzar"
                self.decir(j, "¡Escuadra, síganme!" if self.orden == "seguir" else "¡Avancen, limpien la zona!",
                           forzar=True)
        if e.rueda:
            if j.cambiar_arma((j.idx_arma - e.rueda) % len(j.armas)):
                self.audio.reproducir("equipar", None, 0.6)

        # medico: mantener E para reanimar o curar
        med = self.objetivo_medico(j)
        if j.accion is not None and j.accion["tipo"] in ("revivir", "curar") and not t[pygame.K_e]:
            j.accion = None
        if med is not None and arresto is None and j.accion is None and t[pygame.K_e]:
            self.iniciar_accion(j, med[0], med[2], med[1])
        if arresto is not None:
            self.prompt = f"[E] Arrestar a {arresto.nombre}"
        elif j.accion is not None:
            self.prompt = ""
        elif med is not None:
            verbo = "Reanimar" if med[0] == "revivir" else "Curar"
            self.prompt = f"[Mantén E] {verbo} a {med[1].nombre}"
        elif j.sangrado > 0.3 and j.vendas > 0:
            self.prompt = "[B] Vendarte: estás sangrando"
        else:
            v = self.vehiculo_cercano(j)
            self.prompt = f"[E] Subir a {v.nombre}" if v is not None else ""
        self._gatillo(e, j, correr)

    def _gatillo(self, e, j, correr):

        arma = j.arma
        if j.t_cambio <= 0 and not correr and j.accion is None:
            if arma.tipo.herramienta:
                if e.clic_izq:
                    self._usar_herramienta(j)
                return
            gatillo = e.izq if arma.tipo.auto else e.clic_izq
            if gatillo and arma.listo():
                tipo = arma.tipo
                mov = min(math.hypot(j.vx, j.vz) / 3.4, 1.5)
                f = (1 + 1.6 * mov) * (0.6 if j.agachado else 1.0) * (1 - 0.6 * self.ads)
                apoyado = tipo.bipode and j.agachado and mov < 0.2
                if apoyado:
                    f *= 0.55
                k_cad = 1.0 - (1.0 - tipo.cadera) * (1.0 - self.ads)       # laser: mejor sin apuntar
                extra = (tipo.dispersion * f + j.retroceso) * k_cad - tipo.dispersion
                self.disparar(j, self.direccion_apuntado(), extra)
                kick = tipo.retroceso * random.uniform(0.75, 1.0) * (0.6 if j.agachado else 1.0) * (1 - 0.35 * self.ads)
                if apoyado:
                    kick *= 0.45
                j.pitch = min(1.45, j.pitch + kick)
                j.yaw += random.gauss(0, kick * 0.35)
                j.retroceso = min(0.06, j.retroceso + tipo.retroceso * 0.18)
                self.vm_kick = 1.0
                self.temblor = max(self.temblor, 0.1 + tipo.retroceso * 3)
            elif e.clic_izq and arma.cargador == 0 and not arma.recargando:
                self.audio.reproducir("vacio", None, 0.6)
                if arma.recargar():
                    self.audio.reproducir("recarga", None, 0.7)

    def _usar_herramienta(self, j):
        h = j.arma.tipo.herramienta
        if h == "botiquin":
            if j.arma.cargador <= 0:
                self.anunciar("BOTIQUÍN VACÍO", 1.2)
            elif j.vida >= 100 and j.sangrado <= 0:
                self.anunciar("NO ESTÁS HERIDO", 1.2)
            else:
                self.iniciar_accion(j, "autocurar", 2.5)
        elif h == "radio":
            self._llamar_mortero(j)

    def _llamar_mortero(self, j):
        if j.clase != "comandante":
            return
        if not self.mortero_listo(j.equipo):
            self.anunciar(f"MORTERO RECARGANDO · {int(self.t_mortero[j.equipo])} s", 1.5)
            return
        p = self.punto_apuntado()
        if p is None:
            self.anunciar("SIN COORDENADAS · apunta al suelo", 1.5)
            return
        self.pedir_mortero(j, p[0], p[2])

    # =============================================================== bucle
    def actualizar(self, dt, entrada=None):
        self.tiempo += dt
        if self.preview:
            self._efectos(dt)
            return
        if self.terror:
            terror.actualizar(self, dt)
        if self.estado in ("jugando", "caido", "despliegue"):
            self.t_partida += dt
        self.presupuesto_rutas = 2
        self.ruidos = [r for r in self.ruidos if self.tiempo - r[4] < 0.35]
        j = self.jugador
        if self.estado == "jugando" and j.vivo and entrada is not None:
            self.controlar(entrada, dt)
        elif self.estado == "despliegue" and entrada is not None:
            self._controlar_despliegue(entrada, dt)
        else:
            self.prompt = ""
        if self.estado == "caido":
            self.t_estado += dt
            self.estatica = max(self.estatica, float(np.clip((self.t_estado - 1.0) / 1.2, 0, 1)))
            if self.t_estado > 2.3:
                self._transferir()
        for s in list(self.soldados):
            s.actualizar(dt)
            if s.vivo and not s.es_jugador and not s.derribado:
                ia.actualizar(s, self, dt)
        self._actualizar_guerra(dt)
        self._acciones(dt)
        self._heridas(dt)
        self._separar()
        self._granadas(dt)
        self._proyectiles(dt)
        self._morteros(dt)
        self._barriles(dt)
        self._gas(dt)
        self._efectos(dt)

        for lista in (self.subs, self.feed):
            for x in lista:
                x[-1] -= dt
        self.subs = [x for x in self.subs if x[-1] > 0]
        self.feed = [x for x in self.feed if x[-1] > 0]
        for g in self.lente:
            g[4] -= dt
        self.lente = [g for g in self.lente if g[4] > 0]
        self.t_mensaje = max(0.0, self.t_mensaje - dt)
        self.t_impacto = max(0.0, self.t_impacto - dt)
        self.t_grito = max(0.0, self.t_grito - dt)
        piso = 0.55 if (self.jugador.vivo and self.jugador.derribado) else 0.0
        self.dano_pantalla = max(piso, self.dano_pantalla - dt * 0.7)
        self.flash = max(0.0, self.flash - dt * 2.5)
        self.temblor = max(0.0, self.temblor - dt * 4)
        if self.estado != "caido":
            self.estatica = max(0.0, self.estatica - dt * 1.4)
        self.vm_kick = max(0.0, self.vm_kick - dt * 10)
        self.vm_golpe = max(0.0, self.vm_golpe - dt * 3.2)
        self.sway *= math.exp(-dt * 8)
        arma = self.jugador.arma.tipo
        objetivo_fov = FOV_BASE + (5 if self.jugador.corriendo else 0)
        objetivo_fov += (arma.zoom - objetivo_fov) * self.ads
        self.fov += (objetivo_fov - self.fov) * min(1.0, dt * 14)

        ojo, frente, arriba = self.camara()
        self.cam_dir = frente
        self.audio.oyente(ojo, normalizar(np.cross(frente, arriba)))
        if self.conq.activo and self.estado in ("jugando", "caido", "despliegue"):
            if self.conq.tickets[NARCOS] <= 0:
                self.estado = "victoria"
                self.t_estado = 0.0
                self.audio.reproducir("radio", None, 0.8)
                self.anunciar("VICTORIA · LOS NARCOS SE QUEDARON SIN REFUERZOS", 6.0)
            elif self.conq.tickets[MILITARES] <= 0:
                self.estado = "derrota"
                self.t_estado = 0.0
                self.anunciar("DERROTA · SIN REFUERZOS", 6.0)
        elif self.sin_fin:
            self._fin_zombies(dt)
        elif self.estado == "jugando" and not any(n.activo for n in self.narcos):
            self.estado = "victoria"
            self.t_estado = 0.0
            self.audio.reproducir("radio", None, 0.8)
            self.anunciar("ZONA ASEGURADA", 6.0)
        elif self.estado == "jugando" and not any(m.activo for m in self.militares):
            self.estado = "derrota"
            self.t_estado = 0.0
            self.anunciar("MISIÓN FALLIDA · SIN UNIDADES EN PIE", 6.0)
        elif self.estado in ("victoria", "derrota"):
            self.t_estado += dt
            if self.t_estado > 3.5:
                self.terminada = True

    def _separar(self):
        vivos = sorted((s for s in self.soldados if s.vivo and not s.estatico and not s.derribado
                        and s.vehiculo is None),
                       key=lambda s: s.x)
        n = len(vivos)
        for i in range(n):
            a = vivos[i]
            for k in range(i + 1, n):
                b = vivos[k]
                dx = a.x - b.x
                if dx < -0.65:
                    break
                dz = a.z - b.z
                d2 = dx * dx + dz * dz
                if 0 < d2 < 0.42 and abs(a.y - b.y) < 1.5:
                    d = math.sqrt(d2)
                    p = (0.65 - d) / 2
                    a.x += dx / d * p
                    a.z += dz / d * p
                    b.x -= dx / d * p
                    b.z -= dz / d * p

    def _granadas(self, dt):
        for g in list(self.granadas):
            if g.actualizar(dt, self.fis):
                self.audio.reproducir("rebote", g.p, vol=0.7, alcance=12)
            if g.t >= g.mecha:
                self.granadas.remove(g)
                if g.tipo == "frag":
                    self._explotar(g)
                else:
                    self.nubes.append(NubeGas(g.p))
                    self.audio.reproducir("siseo", g.p, vol=0.9, alcance=20)
                    self.ruidos.append((g.p[0], g.p[2], 25.0, g.lanzador.equipo, self.tiempo, g.lanzador))

    def _gas(self, dt):
        for nb in self.nubes:
            nb.actualizar(dt)
            if nb.t < nb.duracion - 4:
                nb.acum += dt * 30
                while nb.acum >= 1:
                    nb.acum -= 1
                    a = random.uniform(0, 6.283)
                    r = math.sqrt(random.random()) * nb.radio * 0.65
                    self.part.emitir((nb.p[0] + math.cos(a) * r, nb.p[1] + 0.6, nb.p[2] + math.sin(a) * r), 1,
                                     vel=(0, 0.25, 0), disp=0.35, tam=(1.2, 2.4), color=(0.8, 0.82, 0.78),
                                     alfa=0.32, vida=(3.0, 5.0), modo=TRANSPARENTE, crece=0.18, var=0.05)
        self.nubes = [nb for nb in self.nubes if nb.activa]
        self.gas_vista = 0.0
        for s in self.soldados:
            if not s.vivo:
                continue
            ojo = s.ojo()
            for nb in self.nubes:
                if not nb.contiene(ojo):
                    continue
                if s.equipo == NARCOS:
                    s.en_gas = min(1.0, s.en_gas + dt * 1.5 * nb.fuerza)
                    s.t_tos -= dt
                    if s.t_tos <= 0:
                        s.t_tos = random.uniform(1.2, 2.5)
                        self.audio.reproducir("tos", ojo, vol=0.9, alcance=15)
                        if random.random() < 0.25:
                            self.decir(s, random.choice(ia.FRASES["gas"]))
                if s.es_jugador:
                    self.gas_vista = max(self.gas_vista, 0.3 * nb.fuerza)

    def _efectos(self, dt):
        caidas = self.part.actualizar(dt)
        if caidas is not None:
            for p in caidas[:10]:
                s = random.uniform(0.05, 0.14)
                self.calc.agregar((p[0], p[1] + random.uniform(0, 0.003), p[2]), (s, 0.006, s), SANGRE_COL)
        self.calc.actualizar(dt)
        self.traz.actualizar(dt)
        self.trozos.actualizar(dt, self.fis, self.part, self.calc)
        for f in self.fuegos_temp:
            f[2] -= dt
        self.fuegos_temp = [f for f in self.fuegos_temp if f[2] > 0]
        fuegos = list(self.nivel.fuegos) + [(f[0], f[1] * min(1.0, f[2] / 3)) for f in self.fuegos_temp]
        for pos, esc in fuegos:
            k = np.random.poisson(32 * esc * dt)
            if k:
                self.part.emitir(pos, k, vel=(0, 2.2 * esc, 0), disp=0.6 * esc, tam=(0.2 * esc, 0.45 * esc),
                                 color=(1, 0.5, 0.12), vida=(0.35, 0.8), emis=1.0, crece=-0.8, radio=0.4 * esc)
            k = np.random.poisson(7 * esc * dt)
            if k:
                self.part.emitir((pos[0], pos[1] + 1.2 * esc, pos[2]), k, vel=(0.4, 1.6, 0.2), disp=0.4,
                                 tam=(0.6 * esc, 1.2 * esc), color=(0.12, 0.11, 0.1), alfa=0.6, vida=(3, 6),
                                 modo=TRANSPARENTE, crece=0.35, radio=0.3)
        for luz in self.luces_temp:
            luz[3] -= dt
        self.luces_temp = [l for l in self.luces_temp if l[3] > 0]

    # =============================================================== camara y escena
    def camara(self):
        s = (self.camara_muerto if (self.estado in ("caido", "despliegue") and self.camara_muerto is not None)
             else self.jugador)
        arriba = np.array((0.0, 1.0, 0.0))
        if s.vivo and s.vehiculo is not None and (s.asiento != s.vehiculo.idx_artillero or self.tercera):
            return self.camara_vehiculo(s)
        if s.vivo and s.derribado:
            ojo = s.ojo() + np.array((0.0, 0.12, 0.0))
            d = direccion(s.yaw, s.pitch)
            der = np.array((-math.cos(s.yaw), 0.0, math.sin(s.yaw)))
            roll = 0.35 * s.caida_dir + math.sin(self.tiempo * 0.7) * 0.03
            return ojo, d, arriba * math.cos(roll) + der * math.sin(roll)
        if self.tercera and s.vivo:
            piv = np.array((s.x, s.y + 1.72 - 0.45 * s.postura(), s.z))
            d = s.direccion()
            rx, rz = s.derecha()
            deseado = piv - d * 2.6 + np.array((rx * 0.8, 0.2, rz * 0.8))
            v = deseado - piv
            largo = float(np.linalg.norm(v))
            t, _, _ = self.fis.rayo(piv, v / largo, largo, "vista")
            return piv + v / largo * max(0.25, t - 0.25), d, arriba
        if s.vivo:
            amp = min(math.hypot(s.vx, s.vz) / 3.4, 1.6) * (1 - 0.7 * self.ads)
            rx, rz = s.derecha()
            bx = math.sin(s.fase) * 0.03 * amp
            ojo = s.ojo() + np.array((rx * bx, math.sin(s.fase * 2) * 0.035 * amp, rz * bx))
            tb = self.temblor * 0.01
            d = direccion(s.yaw + random.gauss(0, tb), s.pitch + random.gauss(0, tb))
            roll = math.sin(s.fase) * 0.012 * amp + random.gauss(0, tb)
            der = np.array((rx, 0.0, rz))
            return ojo, d, arriba * math.cos(roll) + der * math.sin(roll)
        M = s.base().astype("f8")
        cabeza = (M @ np.array((0, 1.6, 0.08, 1.0)))[:3]
        p = s.pitch_vis
        R = M[:3, :3]
        return cabeza, R @ np.array((0, math.sin(p), math.cos(p))), R @ np.array((0, math.cos(p), -math.sin(p)))

    def viewmodel(self, view):
        j = self.jugador
        (Mb, Cb), boca, mira = j.brazos_juntos(primera=True)
        inv = np.linalg.inv(view.astype("f8")).astype("f4")
        ads = self.ads
        amp = min(math.hypot(j.vx, j.vz) / 3.4, 1.6) * (1 - 0.75 * ads)
        bx = math.sin(j.fase) * 0.014 * amp
        by = -abs(math.sin(j.fase)) * 0.012 * amp
        arma = j.arma
        rec = math.sin(math.pi * (1 - arma.t_recarga / arma.tipo.recarga)) if arma.recargando else 0.0
        if j.accion is not None:
            rec = max(rec, 0.8 + 0.2 * math.sin(self.tiempo * 9))
        camb = j.t_cambio / 0.45
        corre = 1.0 if j.corriendo else 0.0
        base_y, base_z = -0.075, 0.06
        herr = 1.0 if arma.tipo.herramienta else 0.0
        G = (inv @ Ry(math.pi)
             @ T(-0.09 * herr, -0.06 * herr, 0.1 * herr)
             @ T(bx - self.sway[0], base_y + by - 0.25 * camb - 0.05 * rec + self.sway[1] - 0.04 * corre, base_z)
             @ T(-mira[0] * ads, (-(base_y + mira[1]) - 0.018) * ads, 0.05 * ads)
             @ T(0, 0, -0.07 * self.vm_kick)
             @ Rx(-0.09 * self.vm_kick * (1 - 0.5 * ads) + 0.7 * rec + 0.5 * corre)
             @ Rz(0.3 * rec + 0.35 * corre) @ Ry(-0.4 * corre)
             @ Rz(-1.2 * math.sin(math.pi * self.vm_golpe)) @ Rx(0.9 * math.sin(math.pi * self.vm_golpe))
             @ Ry(0.5 * math.sin(math.pi * self.vm_golpe)))
        self.boca_vm = (G @ np.array((*boca, 1.0), dtype="f4"))[:3].astype("f8")
        return G @ Mb, Cb

    def _luces(self, ojo):
        cand = list(self.nivel.luces)
        fuegos = list(self.nivel.fuegos) + [(f[0], f[1] * min(1.0, f[2] / 3)) for f in self.fuegos_temp]
        for pos, esc in fuegos:
            f = 0.8 + 0.12 * math.sin(self.tiempo * 17 + pos[0]) + 0.08 * math.sin(self.tiempo * 31 + pos[2])
            cand.append(((pos[0], pos[1] + 0.8, pos[2]), 9 * esc * f, (1.6 * f, 0.75 * f, 0.3 * f)))
        for p, radio, col, vida, vmax in self.luces_temp:
            k = vida / vmax
            cand.append((tuple(p), radio, tuple(c * k for c in col)))
        cand.sort(key=lambda c: math.dist(c[0], ojo) - c[1])
        pos = np.zeros((8, 4), "f4")
        col = np.zeros((8, 3), "f4")
        for i, (p, r, c) in enumerate(cand[:8]):
            pos[i] = (*p, r)
            col[i] = c
        return pos, col, min(len(cand), 8)

    def escena(self, ancho, alto, orbita=False):
        n = self.nivel
        if orbita:
            a = self.tiempo * 0.06
            radio, h = n.orbita
            cx, cz = n.centro
            base = self.fis.altura(cx, cz)
            ojo = np.array((cx + math.sin(a) * radio, base + h, cz + math.cos(a) * radio))
            frente = normalizar(np.array((cx, base + 1.5, cz)) - ojo)
            arriba = np.array((0.0, 1.0, 0.0))
            fov = 70.0
        else:
            ojo, frente, arriba = self.camara()
            fov = self.fov
        proj = perspectiva(fov, ancho / alto, 0.05, 450.0)
        view = mirar(ojo, frente, arriba)
        Ms, Cs = [], []
        fp = not orbita and not self.tercera
        duenio = self.camara_muerto if self.estado in ("caido", "despliegue") else self.jugador
        lejos2 = 170.0 ** 2
        for s in self.soldados:
            if fp and s is duenio and not (s.vehiculo is not None and s.asiento != s.vehiculo.idx_artillero):
                continue
            if s.oculto:
                continue
            dx, dy, dz = s.x - ojo[0], s.y - ojo[1], s.z - ojo[2]
            d2 = dx * dx + dz * dz
            if d2 > lejos2:
                continue
            if d2 > 9 and dx * frente[0] + (dy + 1) * frente[1] + dz * frente[2] < -2.5:
                continue
            M, C = s.matrices()
            if M is None:
                continue
            Ms.append(M)
            Cs.append(C)
        for v in self.vehiculos:
            dx, dz = v.x - ojo[0], v.z - ojo[2]
            if dx * dx + dz * dz > lejos2 * 1.5:
                continue
            M, C = v.matrices()
            Ms.append(M)
            Cs.append(C)
        for b in self.barriles:
            if b.activo:
                Ms.append(b.M)
                Cs.append(b.C)
        tm, tcol = self.trozos.matrices()
        if tm is not None:
            Ms.append(tm)
            Cs.append(tcol)
        pm, pc = secretos.mallas(self)
        Ms += pm
        Cs += pc
        for g in list(self.granadas) + list(self.proyectiles):
            m, c = g.matriz()
            Ms.append(np.asarray(m, "f4")[None])
            Cs.append(np.array([c], "f4"))
        tm, tc = self.traz.matrices()
        if tm:
            Ms.append(np.stack(tm))
            Cs.append(np.array(tc, "f4"))
        pl = self._punto_laser(orbita, ojo, frente)
        if pl is not None:
            Ms.append(pl[0])
            Cs.append(pl[1])
        cajas = None
        if Ms:
            M = np.concatenate(Ms).astype("f4")
            cajas = np.concatenate([a_columnas(M), np.concatenate(Cs).astype("f4")], axis=1)
        opacas = [d for d in (self.calc.datos(), self.part.datos(False)) if d is not None]
        vm = vp_vm = None
        visor = self.jugador.arma.tipo.visor and self.ads > 0.85
        if (fp and self.estado == "jugando" and self.jugador.vivo and not self.jugador.derribado and not visor
                and self.jugador.vehiculo is None):
            Mv, Cv = self.viewmodel(view)
            vm = np.concatenate([a_columnas(Mv.astype("f4")), Cv], axis=1)
            vp_vm = perspectiva(FOV_VM + (self.fov - FOV_BASE) * 0.3, ancho / alto, 0.02, 10.0) @ view
        luz_pos, luz_col, nl = self._luces(ojo)
        if orbita and self.vitrina is not None:
            vm, vp_vm, luz_pos, luz_col, nl = self._vitrina(view, ancho, alto)
        self.vp_ultimo = proj @ view
        return self._escena_terror(orbita, dict(
            vp=proj @ view, vp_vm=vp_vm, cam_pos=ojo, cam_dir=frente, cielo=n.cielo, niebla_color=n.cielo,
            niebla_dens=n.niebla_dens, sol_dir=n.sol_dir, sol_color=n.sol_color, ambiente=n.ambiente,
            linterna=self.jugador.arma.tipo.linterna if (self.linterna and not orbita and self.jugador.vivo) else 0.0,
            luz_pos=luz_pos, luz_color=luz_col, nluces=nl, cajas=cajas,
            opacas=np.concatenate(opacas) if opacas else None, transparentes=self.part.datos(True), brillo=self.part.datos_brillo(), vm=vm))

    def _vitrina(self, view, ancho, alto):
        """Arma de la armeria flotando frente a la camara del menu, girando, con dos luces de estudio."""
        from .modelos import empaquetar, piezas_arma
        modelo, cz, cy, largo = self.vitrina
        M, C = empaquetar(piezas_arma(modelo))
        inv = np.linalg.inv(view.astype("f8")).astype("f4")
        fov, asp = 16.0, ancho / alto
        tg = math.tan(math.radians(fov / 2))
        d = max(largo, 0.62) / (1.0 * tg * asp)          # ~la mitad del ancho (las cortas se ven cortas)
        x, y = 0.275 * d * tg * asp, 0.31 * d * tg
        # perfil izquierdo (donde van laser y linterna), boca a la izquierda, balanceandose
        ang = -math.pi / 2 + 0.55 * math.sin(self.tiempo * 0.45)
        G = inv @ T(x, y, -d) @ Rx(0.1 + 0.06 * math.sin(self.tiempo * 0.31)) @ Ry(ang) @ T(0, -cy, -cz)
        Mv = G @ M
        vm = np.concatenate([a_columnas(Mv.astype("f4")), C], axis=1)
        vp_vm = perspectiva(fov, asp, 0.1, 60.0) @ view
        pos = np.zeros((8, 4), "f4")
        col = np.zeros((8, 3), "f4")
        # luces de estudio detras de la camara (no se ven en pantalla)
        for i, (off, c) in enumerate((((-0.5 * d, 0.7 * d, d * 1.15), (2.6, 2.5, 2.35)),
                                     ((0.8 * d, -0.2 * d, d * 1.1), (0.8, 0.85, 1.05)))):
            p = inv @ np.array((x + off[0], y + off[1], -d + off[2], 1.0), "f4")
            pos[i] = (*p[:3], 4.0 * d)
            col[i] = c
        return vm, vp_vm, pos, col, 2

    def _punto_laser(self, orbita, ojo, frente):
        """Punto rojo del laser del arma del jugador donde apunta (mundo o soldados)."""
        j = self.jugador
        if (orbita or not j.arma.tipo.laser or not j.vivo or j.derribado or self.estado != "jugando"
                or j.vehiculo is not None or (j.arma.tipo.visor and self.ads > 0.85)):
            return None
        t, normal, _ = self.fis.rayo(ojo, frente, 120.0)
        for e in self.soldados:
            if e is j or e.oculto:
                continue
            te = e.rayo(ojo, frente, t)
            if te is not None and te < t:
                t, normal = te, -frente
        if normal is None or t >= 119.0:
            return None
        p = ojo + frente * (t - 0.02)
        k = 0.03 + t * 0.0045
        M = np.array(((k, 0, 0, p[0]), (0, k, 0, p[1]), (0, 0, k, p[2]), (0, 0, 0, 1)), "f4")[None]
        return M, np.array([(1.0, 0.0, 0.0, 0.45)], "f4")

    def _mallas_estaticas(self):
        """Malla horneada del nivel + grupos instanciados (utileria detallada y vegetacion menuda)."""
        n = self.nivel
        estaticas = [c for c in n.cajas if not c.dinamica and c.grupo is None]
        inst = _render.INSTANCING
        partes = [malla_cajas(estaticas, con_mallas=not inst)]
        if n.terreno is not None:
            partes.append(malla_terreno(n.terreno, n.color_terreno))
        self.malla = np.concatenate(partes)
        self.instancias = []
        if inst:
            from .vegetacion import sembrar
            self.instancias = instancias_cajas(estaticas) + sembrar(n)

    def _reconstruir_mundo(self):
        """Rehace fisica, navegacion y malla despues de quitar cajas del nivel."""
        n = self.nivel
        self.fis = Fisica(n.cajas, n.terreno, n.limites, n.suelo_color)
        self.nav = Navegacion(self.fis, n.limites, n.celda_nav)
        self._mallas_estaticas()
        self.barriles = [Barril(c) for c in n.cajas if c.dinamica and c.idx_fis >= 0]
        self.barril_idx = {b.caja.idx_fis: b for b in self.barriles}

    def _escena_terror(self, orbita, e):
        return terror.escena(self, e, orbita) if self.terror else e

    def distorsion(self):
        return 0.18 if self.tercera else 0.32

    def proyectar(self, p, ancho, alto):
        """Posicion en pantalla de un punto del mundo, con la distorsion de lente aplicada."""
        if self.vp_ultimo is None:
            return None
        v = self.vp_ultimo @ np.array((p[0], p[1], p[2], 1.0))
        if v[3] <= 0.1:
            return None
        s = v[:2] / v[3]
        k = self.distorsion()
        cz = s.copy()
        for _ in range(5):
            cz = s / (1 + k * float(cz @ cz))
        c = cz * (1 + 0.7 * k)
        if abs(c[0]) > 1.0 or abs(c[1]) > 1.0:
            return None
        return (c[0] * 0.5 + 0.5) * ancho, (0.5 - c[1] * 0.5) * alto

    def post_params(self, menu=False):
        return dict(tiempo=self.tiempo, gas=0.0 if menu else self.gas_vista,
                    dano=0.0 if menu else self.dano_pantalla, flash=0.0 if menu else self.flash,
                    estatica=0.0 if menu else self.estatica,
                    distorsion=self.distorsion(), grano=self.nivel.grano,
                    terror=1.0 if self.terror else 0.0,
                    interferencia=0.0 if (menu or not self.terror) else self.interferencia)
