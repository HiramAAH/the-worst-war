"""Mezcla para Partida: modo conquista (tickets, oleadas, despliegue del jugador) y vehiculos."""
import math
import random

import numpy as np
import pygame

from . import armeria, ia
from .config import COLOR_EQUIPO, MILITARES, NARCOS, SENSIBILIDAD
from .conquista import OLEADA, Conquista
from .efectos import SANGRE, TRANSPARENTE
from .gore import SANGRE_COL
from .mat import direccion, normalizar
from .personaje import ALIAS, APELLIDOS, Soldado
from .roles import ROLES, rol_aleatorio
from .vehiculos import Vehiculo

MAX_CADAVERES = 45
REAPARICION_VEHICULO = 45.0


class ModoGuerra:
    # =============================================================== inicio
    def _iniciar_guerra(self):
        cfg = self.config
        self.modo = cfg.get("modo", "conquista")
        nm, nn = len(self.militares), len(self.narcos)
        self.tam = {MILITARES: nm, NARCOS: nn}
        tickets = cfg.get("tickets") or max(100, int(40 + 6 * (nm + nn)))
        self.conq = Conquista(self, tickets, activo=self.modo == "conquista")
        if self.modo == "conquista" and armeria.BOTS and not self.preview:
            armeria.precargar(cfg.get("arsenal", "estandar"))
        self.despliegue_sel = 0
        self.t_despliegue = 0.0
        self.vehiculos = []
        self._crear_vehiculos()
        if self.vehiculos and not self.preview_ligero():
            for p in self.conq.puntos:
                self.conq.campo_veh(p)
        self.conq.armar_escuadras(MILITARES, self.militares)
        if self.conq.activo:
            self.conq.armar_escuadras(NARCOS, self.narcos)
        self.conq.evaluar(1.0)
        self._abordar_inicial()

    def preview_ligero(self):
        return False

    def _crear_vehiculos(self):
        cfg = self.config
        for equipo, clave in ((MILITARES, "veh_mil"), (NARCOS, "veh_nar")):
            spots = [v for v in self.nivel.vehiculos if v[4] == equipo]
            n = cfg.get(clave)
            if n is None:
                n = min(len(spots), 2 if equipo == MILITARES else 3)
            for k in range(n):
                if not spots:
                    break
                tipo, x, z, yaw, _ = spots[k % len(spots)]
                vuelta = k // len(spots)
                if vuelta:
                    # mas vehiculos que lugares: se forman a un lado
                    x += math.cos(yaw) * 4.0 * vuelta
                    z -= math.sin(yaw) * 4.0 * vuelta
                    if not self.nav.es_libre(*self.nav.a_celda(x, z)):
                        continue
                self.vehiculos.append(Vehiculo(tipo, x, z, yaw, equipo, self.fis))

    def _abordar_inicial(self):
        for v in self.vehiculos:
            lista = self.militares if v.origen == MILITARES else self.narcos
            cerca = sorted((s for s in lista if s.activo and not s.es_jugador and s.vehiculo is None and not s.estatico
                            and (s.x - v.x) ** 2 + (s.z - v.z) ** 2 < 45 ** 2),
                           key=lambda s: (s.x - v.x) ** 2 + (s.z - v.z) ** 2)
            cupo = 3 if self.conq.activo else 2
            for s in cerca[:cupo]:
                k = v.libre("cap")
                if k is None:
                    break
                self.subir(s, v, k)

    # =============================================================== asientos
    def subir(self, s, v, k):
        if v.asientos[k] is not None or v.destruido:
            return False
        v.asientos[k] = s
        s.vehiculo, s.asiento = v, k
        s.agachado = False
        s.accion = None
        s.corriendo = False
        if k == v.idx_artillero and v.mg is not None:
            s._idx_prev = s.idx_arma
            s.armas.append(v.mg)
            s.idx_arma = len(s.armas) - 1
            s.t_cambio = 0.3
        else:
            s.yaw = v.yaw
        if s.ia is not None:
            s.ia.ruta = []
            s.ia.destino = None
        self._sincronizar(v)
        if s.es_jugador:
            self.audio.reproducir("equipar", None, 0.6)
            self.ads = 0.0
        return True

    def bajar(self, s, forzado=False):
        v = s.vehiculo
        if v is None:
            return False
        k = s.asiento
        if k == v.idx_artillero and v.mg in s.armas:
            s.armas.remove(v.mg)
            s.idx_arma = min(getattr(s, "_idx_prev", 0), len(s.armas) - 1)
        v.asientos[k] = None
        s.vehiculo, s.asiento = None, -1
        # salir por el costado del asiento
        ax, _, az = v.t["asientos"][k][:3]
        lado = 1 if ax >= 0 else -1
        mejor = None
        for lx, lz in ((lado * (v.t["ancho"] / 2 + 0.8), az), (-lado * (v.t["ancho"] / 2 + 0.8), az),
                       (0, -v.t["largo"] / 2 - 1.0), (0, v.t["largo"] / 2 + 1.0)):
            p = v.local_a_mundo((lx, 0, lz))
            if self.nav.es_libre(*self.nav.a_celda(p[0], p[2])):
                mejor = p
                break
        if mejor is None:
            mejor = v.local_a_mundo((lado * (v.t["ancho"] / 2 + 0.8), 0, az))
        s.x, s.z = self.fis.mover(float(mejor[0]), float(mejor[2]), self.fis.altura(mejor[0], mejor[2]), 0.32, 0, 0)
        s.y = self.fis.altura(s.x, s.z)
        s.vx = s.vz = 0.0
        if s.ia is not None:
            s.ia.ruta = []
            s.ia.destino = None
            s.ia.pos_ant = (s.x, s.z)
        if s.es_jugador:
            self.tercera = getattr(self, "_tercera_previa", self.tercera)
        return True

    def cambiar_asiento(self, s):
        v = s.vehiculo
        n = len(v.asientos)
        for paso in range(1, n):
            k = (s.asiento + paso) % n
            if v.asientos[k] is None:
                self.bajar(s)
                self.subir(s, v, k)
                return True
        return False

    def _sincronizar(self, v):
        for k, s in enumerate(v.asientos):
            if s is None:
                continue
            p = v.punto_asiento(k)
            s.x, s.y, s.z = float(p[0]), float(p[1]), float(p[2])
            s.vx = s.vz = 0.0
            if k == v.idx_artillero:
                v.yaw_torreta = ia._ang(s.yaw - v.yaw)
                v.pitch_torreta = max(-0.35, min(0.7, s.pitch))
            elif not s.es_jugador:
                s.yaw = v.yaw
                s.pitch = 0.0

    def vehiculo_cercano(self, s, radio=2.2):
        mejor, md = None, 1e9
        for v in self.vehiculos:
            if v.destruido or v.libre("cap") is None:
                continue
            eq = v.equipo
            if eq is not None and eq != s.equipo:
                continue
            d = (v.x - s.x) ** 2 + (v.z - s.z) ** 2
            if d < md and v.contiene(np.array((s.x, s.y + 1.0, s.z)), margen=radio):
                mejor, md = v, d
        return mejor

    def vehiculo_libre_cerca(self, s, radio):
        mejor, md = None, radio * radio
        for v in self.vehiculos:
            if v.destruido or v.conductor is not None:
                continue
            eq = v.equipo
            if eq is not None and eq != s.equipo:
                continue
            d = (v.x - s.x) ** 2 + (v.z - s.z) ** 2
            if d < md:
                mejor, md = v, d
        return mejor

    # =============================================================== dano
    def danar_vehiculo(self, v, dano, atacante, punto=None):
        if v.destruido:
            return
        v.vida -= dano
        if atacante is not None:
            v.ult_atacante = atacante
        if punto is not None:
            self.part.emitir(punto, 5, vel=(0, 1.5, 0), disp=2.5, tam=(0.02, 0.04), color=(1, 0.85, 0.45),
                             vida=(0.08, 0.25), emis=1.0, grav=6)
        if v.vida <= 0:
            self.destruir_vehiculo(v, atacante)

    def destruir_vehiculo(self, v, atacante):
        v.destruido = True
        v.t_destruido = 0.0
        v.vida = 0.0
        centro = v.local_a_mundo((0, 1.0, 0))
        for s in v.ocupantes():
            self.bajar(s, forzado=True)
            if s.vivo:
                self.herir(s, 400, atacante, "explosion", s.pecho(), normalizar(s.pecho() - centro + (0, 0.5, 0)),
                           origen=(centro, 6.0))
        v.mg = None
        v._construir(v.color, quemado=True)
        self.explosion(centro, 6.5, 160, atacante, 1.6)
        self.fuegos_temp.append([np.array((v.x, v.y + 1.2, v.z)), 1.2, 30.0])
        self.audio.reproducir("explosion", centro, vol=1.0, alcance=90)
        if atacante is not None and atacante.es_jugador:
            self.anunciar(f"VEHÍCULO DESTRUIDO · {v.nombre.upper()}", 2.5)
        ca = COLOR_EQUIPO[atacante.equipo] if atacante is not None else (220, 220, 220)
        self.feed.append([atacante.nombre if atacante else "", v.nombre, ca, COLOR_EQUIPO[v.origen], "destruido", 6.0])
        self.feed = self.feed[-6:]

    def _explosion_vehiculos(self, p, radio, dano, atacante):
        for v in self.vehiculos:
            if v.destruido:
                continue
            c = v.local_a_mundo((0, 1.0, 0))
            d = max(0.0, float(np.linalg.norm(c - p)) - v.t["ancho"] * 0.5)
            if d < radio:
                self.danar_vehiculo(v, dano * (1 - d / radio) * 0.9, atacante)

    def evento_punto(self, p, nuevo, perdedor):
        """Aviso de captura o perdida de un punto de control."""
        if self.preview:
            return
        nombre = f"{p.letra} · {p.nombre.upper()}"
        if nuevo == MILITARES:
            self.anunciar(f"PUNTO {nombre} CAPTURADO", 2.5)
            self.audio.reproducir("radio", None, 0.7)
        elif nuevo == NARCOS:
            self.anunciar(f"LOS NARCOS TOMARON {nombre}", 2.5)
            self.audio.reproducir("radio", None, 0.7)
        elif perdedor == MILITARES:
            self.anunciar(f"PERDIENDO {nombre}", 2.0)
        for e in self.conq.escuadras.get(MILITARES, []) + self.conq.escuadras.get(NARCOS, []):
            if e.objetivo == p.i:
                e.t_eval = min(e.t_eval, 1.0)

    # =============================================================== actualizacion
    def _actualizar_guerra(self, dt):
        self._vehiculos(dt)
        self.conq.actualizar(dt)
        self.conq.evaluar(dt)
        self._refuerzos(dt)
        self._limpiar_cadaveres()

    def _vehiculos(self, dt):
        lim = self.nivel.limites
        motores = []
        for v in list(self.vehiculos):
            if v.destruido:
                v.t_destruido += dt
                if v.t_destruido > REAPARICION_VEHICULO and self.conq.activo:
                    x, z, yaw = v.spawn
                    libre = all((o is v) or (o.x - x) ** 2 + (o.z - z) ** 2 > 25 for o in self.vehiculos)
                    if libre:
                        self.vehiculos.remove(v)
                        self.vehiculos.append(Vehiculo(v.clave, x, z, yaw, v.origen, self.fis))
                        continue
                if v.t_destruido < 40 and random.random() < dt * 6:
                    self.part.emitir(v.local_a_mundo((0, 1.6, 0.8)), 1, vel=(0.3, 2.2, 0.1), disp=0.4,
                                     tam=(0.8, 1.4), color=(0.1, 0.1, 0.1), alfa=0.6, vida=(3, 6),
                                     modo=TRANSPARENTE, crece=0.4)
            choque = v.actualizar(dt, self.fis, lim)
            if choque > 3 and v.t_choque <= 0:
                v.t_choque = 0.6
                self.audio.reproducir("choque", (v.x, v.y + 1, v.z), vol=min(1.0, choque / 12), alcance=30)
                if choque > 11:
                    self.danar_vehiculo(v, (choque - 11) * 30, None)
                    for s in v.ocupantes():
                        if s.es_jugador:
                            self.temblor = max(self.temblor, 1.0)
            if v.vida < v.vida_max * 0.35 and not v.destruido and random.random() < dt * 8:
                self.part.emitir(v.local_a_mundo((0, 1.2, v.t["largo"] * 0.35)), 1, vel=(0, 1.6, 0), disp=0.3,
                                 tam=(0.4, 0.8), color=(0.2, 0.2, 0.2), alfa=0.5, vida=(1.5, 3),
                                 modo=TRANSPARENTE, crece=0.5)
            self._sincronizar(v)
            if not v.destruido:
                self._atropellos(v)
                if v.conductor is not None:
                    motores.append(((v.x, v.y + 1, v.z), 0.35 + 0.5 * min(1.0, abs(v.vel) / 12)))
        # empuje entre vehiculos
        vs = [v for v in self.vehiculos]
        for i in range(len(vs)):
            a = vs[i]
            for b in vs[i + 1:]:
                dx, dz = a.x - b.x, a.z - b.z
                r = (a.t["largo"] + b.t["largo"]) * 0.32
                d2 = dx * dx + dz * dz
                if 1e-6 < d2 < r * r:
                    d = math.sqrt(d2)
                    pen = (r - d) / 2
                    a.x += dx / d * pen
                    a.z += dz / d * pen
                    b.x -= dx / d * pen
                    b.z -= dz / d * pen
                    rel = abs(a.vel - b.vel)
                    a.vel *= 0.6
                    b.vel *= 0.6
                    if rel > 6 and a.t_choque <= 0:
                        a.t_choque = b.t_choque = 0.8
                        self.audio.reproducir("choque", (a.x, a.y + 1, a.z), vol=1.0, alcance=35)
                        self.danar_vehiculo(a, rel * 12, b.conductor)
                        self.danar_vehiculo(b, rel * 12, a.conductor)
        cam = self.audio.pos
        motores.sort(key=lambda m: (m[0][0] - cam[0]) ** 2 + (m[0][2] - cam[2]) ** 2)
        self.audio.motores(motores[:3])

    def _atropellos(self, v):
        rapidez = abs(v.vel)
        r = v.t["largo"] * 0.6 + 0.5
        cond = v.conductor
        fx, fz = v.adelante()
        for s in self.soldados:
            if s.vehiculo is not None or not s.vivo or s.estatico:
                continue
            dx, dz = s.x - v.x, s.z - v.z
            if dx * dx + dz * dz > r * r:
                continue
            p = np.array((s.x, s.y + 0.9, s.z))
            if not v.contiene(p, margen=0.35):
                continue
            enemigo = ((cond is not None and cond.equipo != s.equipo)
                       or (getattr(v, "autonomo", False) and s.clase == "zombie"))
            if rapidez > 6.5 and (enemigo or rapidez > 13) and not s.tendido:
                d = np.array((fx, 0.25, fz)) * math.copysign(1, v.vel)
                self.matar(s, cond, "atropellado", d)
                if rapidez > 12 and random.random() < 0.6:
                    parte = random.choice(["brazo_d", "brazo_i", "pierna_d", "pierna_i"])
                    if parte not in s.perdidos:
                        self.desprender(s, parte, d * rapidez * 0.6 + (0, 3, 0))
                self.part.emitir(p, 30, vel=d * rapidez * 0.4 + (0, 2, 0), disp=2.5, tam=(0.03, 0.08),
                                 color=SANGRE_COL, vida=(0.4, 1.2), grav=9.8, modo=SANGRE,
                                 suelo=s.y + 0.012)
                self.audio.reproducir("carne", p, vol=1.0, alcance=20)
                self.audio.reproducir("choque", p, vol=0.5, alcance=20)
                v.vel *= 0.85
                continue
            if rapidez > 3.5 and enemigo and not s.tendido:
                self.herir(s, rapidez * 9, cond, "piernas", p, np.array((fx, 0.2, fz)))
            # empujar fuera de la caja
            q = v.a_local(p)
            mn, mx = v.caja_local()
            lado = 1 if q[0] >= 0 else -1
            objetivo_x = (mx[0] + 0.4) if lado > 0 else (mn[0] - 0.4)
            c, sn = math.cos(v.yaw), math.sin(v.yaw)
            empuje = objetivo_x - q[0]
            # local +x -> mundo (cos, -sin)
            s.x, s.z = self.fis.mover(s.x, s.z, s.y, 0.32, c * empuje, -sn * empuje)

    # =============================================================== refuerzos
    def _refuerzos(self, dt):
        if not self.conq.activo or self.estado not in ("jugando", "caido", "despliegue"):
            return
        conq = self.conq
        for eq, lista in ((MILITARES, self.militares), (NARCOS, self.narcos)):
            conq.t_oleada[eq] -= dt
            if conq.t_oleada[eq] > 0:
                continue
            conq.t_oleada[eq] = OLEADA
            if conq.tickets[eq] <= 0:
                continue
            vivos = sum(1 for s in lista if s.vivo)
            reserva = 1 if (eq == MILITARES and self.estado in ("caido", "despliegue")) else 0
            faltan = min(8, self.tam[eq] - vivos - reserva)
            if faltan <= 0:
                continue
            puntos = conq.puntos_para_aparecer(eq)
            if not puntos:
                continue
            conteo = {r: 0 for r in ROLES}
            for s in lista:
                if s.vivo:
                    conteo[s.clase] = conteo.get(s.clase, 0) + 1
            for _ in range(faltan):
                frente = [p for p in puntos if not p.base]
                p = random.choice(frente) if (frente and random.random() < 0.55) else conq.base(eq)
                clase = rol_aleatorio(self.tam[eq], conteo)
                conteo[clase] += 1
                s = self.aparecer(eq, p, clase)
                if s is not None:
                    self._abordar(s, p)
            conq.armar_escuadras(eq, lista)

    def posicion_en(self, p, radio=None):
        radio = radio if radio is not None else p.radio * 0.75
        for intento in range(30):
            a = random.uniform(0, 2 * math.pi)
            r = math.sqrt(random.random()) * radio
            x, z = p.x + math.cos(a) * r, p.z + math.sin(a) * r
            if self.nav.es_libre(*self.nav.a_celda(x, z)):
                if all((v.x - x) ** 2 + (v.z - z) ** 2 > 9 for v in self.vehiculos):
                    return x, z
        c = self.nav.libre_cercana(*self.nav.a_celda(p.x, p.z), 20)
        return self.nav.centro(*c) if c else (p.x, p.z)

    def aparecer(self, eq, p, clase, jugador=False):
        x, z = self.posicion_en(p)
        otro = self.conq.base(NARCOS if eq == MILITARES else MILITARES)
        yaw = math.atan2(otro.x - x, otro.z - z) + random.uniform(-0.4, 0.4)
        cfg = self.config
        if eq == MILITARES:
            rango = "Tte." if clase == "comandante" else random.choice(["Sdo.", "Sdo.", "Cabo"])
            nombre = f"{rango} {random.choice(APELLIDOS)}"
        else:
            nombre = random.choice(ALIAS)
        s = Soldado(eq, x, z, yaw, nombre, clase, "asalto", mult_reserva=1 if jugador else (2 if eq == MILITARES else 3),
                    arsenal=cfg.get("arsenal", "estandar"), primaria=cfg.get("arma", "") if jugador else "")
        if jugador and armeria.BOTS:
            armeria.equipar_jugador(s)
        s.y = self.fis.altura(s.x, s.z)
        s.ia = ia.EstadoIA("asalto", s.x, s.z, s.yaw)
        (self.militares if eq == MILITARES else self.narcos).append(s)
        self.soldados.append(s)
        return s

    def _abordar(self, s, p):
        """Un refuerzo que aparece junto a un vehiculo libre de su base se sube."""
        if s.es_jugador:
            return
        for v in self.vehiculos:
            if v.destruido or v.origen != s.equipo or (v.equipo not in (None, s.equipo)):
                continue
            if (v.x - p.x) ** 2 + (v.z - p.z) ** 2 > 45 ** 2:
                continue
            if v.conductor is not None and v.libre("ap") is None:
                continue
            if abs(v.vel) > 1:
                continue
            k = v.libre("cap")
            if k is not None:
                self.subir(s, v, k)
                return

    def _limpiar_cadaveres(self):
        muertos = [s for s in self.soldados if not s.vivo and s is not self.camara_muerto and not s.es_jugador]
        if len(muertos) <= MAX_CADAVERES:
            return
        muertos.sort(key=lambda s: -s.t_muerte)
        quitar = set(id(s) for s in muertos[:len(muertos) - MAX_CADAVERES])
        self.soldados = [s for s in self.soldados if id(s) not in quitar]
        self.militares = [s for s in self.militares if id(s) not in quitar]
        self.narcos = [s for s in self.narcos if id(s) not in quitar]

    # =============================================================== despliegue del jugador
    def opciones_despliegue(self):
        return self.conq.puntos_para_aparecer(MILITARES)

    def _controlar_despliegue(self, e, dt):
        self.t_despliegue += dt
        ops = self.opciones_despliegue()
        if not ops:
            return
        self.despliegue_sel %= len(ops)
        roles = ["fusilero", "medico", "granadero", "comandante"]
        for k in e.pulsadas:
            if k in (pygame.K_a, pygame.K_LEFT):
                self.despliegue_sel = (self.despliegue_sel - 1) % len(ops)
            elif k in (pygame.K_d, pygame.K_RIGHT):
                self.despliegue_sel = (self.despliegue_sel + 1) % len(ops)
            elif k in (pygame.K_w, pygame.K_UP, pygame.K_s, pygame.K_DOWN):
                i = roles.index(self.config["rol"]) if self.config["rol"] in roles else 0
                i = (i + (1 if k in (pygame.K_s, pygame.K_DOWN) else -1)) % len(roles)
                self.config["rol"] = roles[i]
            elif pygame.K_1 <= k <= pygame.K_9 and k - pygame.K_1 < len(ops):
                self.despliegue_sel = k - pygame.K_1
            elif k in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                self.desplegar(ops[self.despliegue_sel])
                return
        if e.clic_izq:
            self.desplegar(ops[self.despliegue_sel])

    def desplegar(self, p):
        if self.t_despliegue < 1.5 or self.conq.tickets[MILITARES] <= 0:
            return
        s = self.aparecer(MILITARES, p, self.config["rol"], jugador=True)
        self.jugador.es_jugador = False
        s.es_jugador = True
        self.jugador = s
        self.camara_muerto = None
        self.estado = "jugando"
        self.estatica = 1.0
        self.ads = 0.0
        self.lente = []
        self.dano_pantalla = 0.0
        self.conq.armar_escuadras(MILITARES, self.militares)
        self.audio.reproducir("radio", None, 0.8)
        self.anunciar(f"DESPLEGADO EN {p.nombre.upper()} · {self.nombre_rol(s).upper()}", 3.0)

    # =============================================================== jugador en vehiculo
    def _controlar_vehiculo(self, e, dt):
        """Devuelve True si el jugador va de artillero (puede disparar)."""
        j = self.jugador
        v = j.vehiculo
        t = e.teclas
        artillero = j.asiento == v.idx_artillero
        fovf = self.fov / 84.0
        j.yaw -= e.dx * SENSIBILIDAD * fovf
        lim = (-0.35, 0.7) if artillero else (-0.6, 0.8)
        j.pitch = max(lim[0], min(lim[1], j.pitch - e.dy * SENSIBILIDAD * fovf))
        if j.asiento == v.idx_conductor:
            adel = int(t[pygame.K_w]) - int(t[pygame.K_s])
            v.acel = float(adel)
            v.giro = float(int(t[pygame.K_a]) - int(t[pygame.K_d]))
            v.freno = bool(t[pygame.K_SPACE]) or (adel < 0 and v.vel > 1.0) or (adel > 0 and v.vel < -1.0)
            if v.freno and adel < 0 and v.vel > 1.0:
                v.acel = 0.0
            if v.freno and adel > 0 and v.vel < -1.0:
                v.acel = 0.0
            # la camara gira con el vehiculo
            dy = ia._ang(v.yaw - getattr(self, "_yaw_veh_prev", v.yaw))
            j.yaw += dy
        self._yaw_veh_prev = v.yaw
        self.prompt = "[E] Bajar   ·   [F] Cambiar asiento" + ("   ·   [Espacio] Freno" if j.asiento == 0 else "")
        for k in e.pulsadas:
            if k == pygame.K_e and abs(v.vel) < 6:
                self.bajar(j)
                return False
            elif k == pygame.K_f:
                self.cambiar_asiento(j)
                return False
            elif k == pygame.K_v:
                self.tercera = not self.tercera
            elif k == pygame.K_r and artillero:
                if j.arma.recargar():
                    self.audio.reproducir("recarga", None, 0.7)
        return artillero

    def camara_vehiculo(self, s):
        v = s.vehiculo
        piv = np.array((v.x, v.y + 2.4, v.z))
        d = direccion(s.yaw, s.pitch - 0.18)
        deseado = piv - d * 8.5 + np.array((0, 1.2, 0))
        w = deseado - piv
        largo = float(np.linalg.norm(w))
        t, _, _ = self.fis.rayo(piv, w / largo, largo, "vista")
        ojo = piv + w / largo * max(0.5, t - 0.3)
        suelo = self.fis.altura(ojo[0], ojo[2]) + 0.4
        ojo[1] = max(ojo[1], suelo)
        return ojo, normalizar(piv + d * 20 - ojo), np.array((0.0, 1.0, 0.0))
