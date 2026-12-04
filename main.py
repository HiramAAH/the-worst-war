"""THE WORST WAR - shooter de supervivencia por oleadas hecho con pygame.

Controles:
  WASD / flechas   mover
  Raton            apuntar
  Clic izquierdo   disparar (mantener = fuego automatico)
  R                recargar
  P / ESC          pausa
"""
import math
import random
from pathlib import Path

import pygame

ANCHO, ALTO = 1280, 720
FPS = 60
TITULO = "The Worst War"
RUTA_RECORD = Path(__file__).with_name("record.txt")

Vec = pygame.Vector2

# Paleta
TIERRA = (78, 70, 52)
CAQUI = (110, 132, 78)
CAQUI_OSCURO = (58, 74, 42)
BLANCO = (235, 235, 225)
GRIS = (150, 150, 140)
AMARILLO = (250, 210, 90)
NARANJA = (240, 140, 50)
ROJO = (200, 50, 45)
VERDE = (90, 190, 90)
NEGRO = (15, 15, 15)

TIPOS_ENEMIGO = {
    # vida, velocidad, radio, color, dano por contacto, puntos
    "soldado": dict(vida=30, velocidad=105, radio=14, color=(150, 45, 40), dano=15, puntos=10),
    "corredor": dict(vida=14, velocidad=190, radio=11, color=(205, 120, 45), dano=10, puntos=15),
    "tirador": dict(vida=40, velocidad=75, radio=15, color=(115, 45, 125), dano=15, puntos=25,
                    cadencia=1.8, distancia=280, dano_bala=10, vel_bala=380),
    "tanque": dict(vida=250, velocidad=45, radio=28, color=(72, 72, 82), dano=35, puntos=80,
                   cadencia=2.6, dano_bala=15, vel_bala=300),
}


# ---------------------------------------------------------------- utilidades
_FUENTES = {}


def fuente(tam, negrita=False):
    clave = (tam, negrita)
    if clave not in _FUENTES:
        _FUENTES[clave] = pygame.font.SysFont("consolas,couriernew", tam, bold=negrita)
    return _FUENTES[clave]


def dibujar_texto(sup, contenido, tam, pos, color=BLANCO, ancla="center", negrita=False):
    f = fuente(tam, negrita)
    sombra = f.render(contenido, True, NEGRO)
    sup.blit(sombra, sombra.get_rect(**{ancla: (pos[0] + 2, pos[1] + 2)}))
    img = f.render(contenido, True, color)
    sup.blit(img, img.get_rect(**{ancla: pos}))


def rect_rotado(centro, ancho, alto, angulo):
    c, s = math.cos(angulo), math.sin(angulo)
    return [(centro.x + dx * c - dy * s, centro.y + dx * s + dy * c)
            for dx, dy in ((-ancho / 2, -alto / 2), (ancho / 2, -alto / 2),
                           (ancho / 2, alto / 2), (-ancho / 2, alto / 2))]


def direccion(angulo):
    return Vec(math.cos(angulo), math.sin(angulo))


def cargar_record():
    try:
        return int(RUTA_RECORD.read_text().strip())
    except (OSError, ValueError):
        return 0


def guardar_record(valor):
    try:
        RUTA_RECORD.write_text(str(valor))
    except OSError:
        pass


def crear_fondo():
    sup = pygame.Surface((ANCHO, ALTO))
    sup.fill(TIERRA)
    rng = random.Random(7)
    for _ in range(3000):  # grano del terreno
        c = rng.randint(-14, 14)
        color = (TIERRA[0] + c, TIERRA[1] + c, TIERRA[2] + c)
        pygame.draw.rect(sup, color, (rng.randrange(ANCHO), rng.randrange(ALTO), 2, 2))
    for _ in range(22):  # crateres
        x, y, r = rng.randrange(ANCHO), rng.randrange(ALTO), rng.randint(18, 55)
        pygame.draw.circle(sup, (92, 83, 62), (x, y), r + 4)
        pygame.draw.circle(sup, (60, 54, 40), (x, y), r)
        pygame.draw.circle(sup, (50, 45, 34), (x, y), int(r * 0.6))
    for _ in range(6):  # alambradas
        x, y = rng.randrange(ANCHO), rng.randrange(ALTO)
        largo = rng.randint(80, 180)
        pygame.draw.line(sup, (55, 50, 45), (x, y), (x + largo, y), 1)
        for px in range(x, x + largo, 12):
            pygame.draw.line(sup, (55, 50, 45), (px - 3, y - 3), (px + 3, y + 3), 1)
            pygame.draw.line(sup, (55, 50, 45), (px - 3, y + 3), (px + 3, y - 3), 1)
    return sup


# ---------------------------------------------------------------- entidades
class Particula:
    __slots__ = ("pos", "vel", "vida", "vida_max", "color", "tam", "friccion")

    def __init__(self, pos, vel, vida, color, tam, friccion=0.9):
        self.pos, self.vel = Vec(pos), Vec(vel)
        self.vida = self.vida_max = vida
        self.color, self.tam, self.friccion = color, tam, friccion

    def actualizar(self, dt):
        self.pos += self.vel * dt
        self.vel *= self.friccion ** (dt * 60)
        self.vida -= dt

    def dibujar(self, sup):
        k = max(self.vida / self.vida_max, 0)
        pygame.draw.circle(sup, self.color, self.pos, max(1, int(self.tam * k)))


class Bala:
    def __init__(self, pos, angulo, velocidad, dano, amiga):
        self.pos = Vec(pos)
        self.dir = direccion(angulo)
        self.vel = self.dir * velocidad
        self.dano = dano
        self.amiga = amiga
        self.vida = 1.6
        self.radio = 3 if amiga else 5

    @property
    def viva(self):
        return self.vida > 0 and -20 < self.pos.x < ANCHO + 20 and -20 < self.pos.y < ALTO + 20

    def actualizar(self, dt):
        self.pos += self.vel * dt
        self.vida -= dt

    def dibujar(self, sup):
        if self.amiga:
            pygame.draw.line(sup, AMARILLO, self.pos - self.dir * 10, self.pos, 3)
        else:
            pygame.draw.circle(sup, NARANJA, self.pos, 5)
            pygame.draw.circle(sup, (255, 225, 160), self.pos, 2)


class Jugador:
    RADIO = 16

    def __init__(self):
        self.pos = Vec(ANCHO / 2, ALTO / 2)
        self.vida_max = 100
        self.vida = self.vida_max
        self.velocidad = 260
        self.capacidad = 30
        self.cargador = self.capacidad
        self.duracion_recarga = 1.2
        self.t_recarga = 0.0
        self.cadencia = 0.11
        self.t_disparo = 0.0
        self.t_rafaga = 0.0
        self.t_invulnerable = 0.0
        self.angulo = 0.0

    @property
    def recargando(self):
        return self.t_recarga > 0

    def actualizar(self, dt, teclas, objetivo):
        dx = (teclas[pygame.K_d] or teclas[pygame.K_RIGHT]) - (teclas[pygame.K_a] or teclas[pygame.K_LEFT])
        dy = (teclas[pygame.K_s] or teclas[pygame.K_DOWN]) - (teclas[pygame.K_w] or teclas[pygame.K_UP])
        mov = Vec(dx, dy)
        if mov.length_squared() > 0:
            mov.scale_to_length(self.velocidad)
        self.pos += mov * dt
        self.pos.x = max(self.RADIO, min(ANCHO - self.RADIO, self.pos.x))
        self.pos.y = max(self.RADIO, min(ALTO - self.RADIO, self.pos.y))
        self.angulo = math.atan2(objetivo.y - self.pos.y, objetivo.x - self.pos.x)

        self.t_disparo = max(0.0, self.t_disparo - dt)
        self.t_rafaga = max(0.0, self.t_rafaga - dt)
        self.t_invulnerable = max(0.0, self.t_invulnerable - dt)
        if self.t_recarga > 0:
            self.t_recarga -= dt
            if self.t_recarga <= 0:
                self.t_recarga = 0.0
                self.cargador = self.capacidad

    def recargar(self):
        if not self.recargando and self.cargador < self.capacidad:
            self.t_recarga = self.duracion_recarga

    def boca_canon(self):
        return self.pos + direccion(self.angulo) * (self.RADIO + 12)

    def disparar(self):
        if self.t_disparo > 0 or self.recargando:
            return []
        if self.cargador <= 0:
            self.recargar()
            return []
        self.t_disparo = self.cadencia
        self.cargador -= 1
        angulos = [self.angulo]
        if self.t_rafaga > 0:
            angulos += [self.angulo - 0.18, self.angulo + 0.18]
        return [Bala(self.boca_canon(), a + random.uniform(-0.04, 0.04), 900, 10, amiga=True)
                for a in angulos]

    def recibir_dano(self, cantidad):
        if self.t_invulnerable > 0:
            return False
        self.vida -= cantidad
        self.t_invulnerable = 0.5
        return True

    def dibujar(self, sup):
        if self.t_invulnerable > 0 and int(self.t_invulnerable * 20) % 2 == 0:
            return  # parpadeo tras recibir un golpe
        pygame.draw.circle(sup, (45, 40, 30), self.pos + Vec(3, 4), self.RADIO)
        pygame.draw.line(sup, (35, 35, 35), self.pos, self.boca_canon(), 7)
        pygame.draw.circle(sup, CAQUI_OSCURO, self.pos, self.RADIO)
        pygame.draw.circle(sup, CAQUI, self.pos, self.RADIO - 3)
        pygame.draw.circle(sup, CAQUI_OSCURO, self.pos + direccion(self.angulo) * 2, 9)


class Enemigo:
    def __init__(self, tipo, pos, mult_vida):
        datos = TIPOS_ENEMIGO[tipo]
        self.tipo = tipo
        self.pos = Vec(pos)
        self.vida_max = datos["vida"] * mult_vida
        self.vida = self.vida_max
        self.velocidad = datos["velocidad"] * random.uniform(0.9, 1.1)
        self.radio = datos["radio"]
        self.color = datos["color"]
        self.dano = datos["dano"]
        self.puntos = datos["puntos"]
        self.cadencia = datos.get("cadencia")
        self.distancia = datos.get("distancia", 0)
        self.dano_bala = datos.get("dano_bala", 0)
        self.vel_bala = datos.get("vel_bala", 0)
        self.t_disparo = random.uniform(1.0, 2.5)
        self.t_golpe = 0.0
        self.angulo = 0.0
        self.empuje = Vec()
        self.entro = False  # ya esta dentro de la pantalla

    def actualizar(self, dt, jugador):
        hacia = jugador.pos - self.pos
        dist = hacia.length()
        self.angulo = math.atan2(hacia.y, hacia.x)
        if dist > 0:
            mov = hacia / dist
            if self.distancia and dist < self.distancia * 0.75:
                mov = -mov  # se aleja
            elif self.distancia and dist < self.distancia:
                mov = Vec(-mov.y, mov.x)  # rodea al jugador
            self.pos += mov * self.velocidad * dt
        self.pos += self.empuje * dt
        self.empuje *= 0.85 ** (dt * 60)
        self.t_golpe = max(0.0, self.t_golpe - dt)

        if 0 < self.pos.x < ANCHO and 0 < self.pos.y < ALTO:
            self.entro = True
        if self.entro:
            self.pos.x = max(self.radio, min(ANCHO - self.radio, self.pos.x))
            self.pos.y = max(self.radio, min(ALTO - self.radio, self.pos.y))

        balas = []
        if self.cadencia and self.entro:
            self.t_disparo -= dt
            if self.t_disparo <= 0:
                self.t_disparo = self.cadencia * random.uniform(0.8, 1.2)
                boca = self.pos + direccion(self.angulo) * (self.radio + 10)
                desvios = (-0.25, 0, 0.25) if self.tipo == "tanque" else (random.uniform(-0.06, 0.06),)
                for d in desvios:
                    balas.append(Bala(boca, self.angulo + d, self.vel_bala, self.dano_bala, amiga=False))
        return balas

    def dibujar(self, sup):
        color = BLANCO if self.t_golpe > 0 else self.color
        oscuro = tuple(max(0, c - 40) for c in self.color)
        pygame.draw.circle(sup, (45, 40, 30), self.pos + Vec(3, 4), self.radio)
        if self.tipo == "tanque":
            pygame.draw.polygon(sup, oscuro, rect_rotado(self.pos, 62, 46, self.angulo))
            pygame.draw.polygon(sup, color, rect_rotado(self.pos, 54, 34, self.angulo))
            pygame.draw.line(sup, (40, 40, 45), self.pos, self.pos + direccion(self.angulo) * 40, 9)
            pygame.draw.circle(sup, oscuro, self.pos, 14)
        else:
            if self.cadencia:
                pygame.draw.line(sup, (35, 35, 35), self.pos,
                                 self.pos + direccion(self.angulo) * (self.radio + 10), 5)
            pygame.draw.circle(sup, oscuro, self.pos, self.radio)
            pygame.draw.circle(sup, color, self.pos, self.radio - 3)
        if self.vida < self.vida_max:
            ancho = self.radio * 2
            x, y = self.pos.x - self.radio, self.pos.y - self.radio - 10
            pygame.draw.rect(sup, NEGRO, (x, y, ancho, 4))
            pygame.draw.rect(sup, ROJO, (x, y, ancho * max(self.vida, 0) / self.vida_max, 4))


class Objeto:
    """Objeto que suelta un enemigo al morir: botiquin o disparo triple."""
    RADIO = 14

    def __init__(self, tipo, pos):
        self.tipo, self.pos = tipo, Vec(pos)
        self.vida = 10.0
        self.t = 0.0

    def actualizar(self, dt):
        self.vida -= dt
        self.t += dt

    def dibujar(self, sup):
        if self.vida < 3 and int(self.vida * 8) % 2 == 0:
            return
        caja = pygame.Rect(0, 0, 24, 24)
        caja.center = (self.pos.x, self.pos.y + math.sin(self.t * 4) * 3)
        if self.tipo == "botiquin":
            pygame.draw.rect(sup, BLANCO, caja, border_radius=4)
            pygame.draw.rect(sup, ROJO, caja.inflate(-16, -6))
            pygame.draw.rect(sup, ROJO, caja.inflate(-6, -16))
        else:
            pygame.draw.rect(sup, (60, 60, 50), caja, border_radius=4)
            for dx in (-6, 0, 6):
                pygame.draw.line(sup, AMARILLO, (caja.centerx + dx, caja.top + 5),
                                 (caja.centerx + dx, caja.bottom - 5), 3)
        pygame.draw.rect(sup, NEGRO, caja, 2, border_radius=4)


# ---------------------------------------------------------------- juego
class Juego:
    def __init__(self, pantalla):
        self.pantalla = pantalla
        self.mundo = pygame.Surface((ANCHO, ALTO))
        self.fondo = crear_fondo()
        self.velo = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        self.velo.fill((0, 0, 0, 170))
        self.velo_rojo = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        self.record = cargar_record()
        self.estado = "menu"
        self.tiempo = 0.0
        self.reiniciar()

    def reiniciar(self):
        self.suelo = self.fondo.copy()  # aqui quedan las marcas de batalla
        self.jugador = Jugador()
        self.balas, self.enemigos, self.particulas = [], [], []
        self.objetos, self.textos = [], []
        self.puntos = 0
        self.bajas = 0
        self.oleada = 0
        self.pendientes = []
        self.t_aparicion = 0.0
        self.intervalo = 1.0
        self.t_descanso = 1.5
        self.t_banner = 0.0
        self.temblor = 0.0
        self.nuevo_record = False

    # --- eventos -------------------------------------------------------
    def manejar_evento(self, ev):
        """Devuelve False si hay que cerrar el juego."""
        tecla = ev.key if ev.type == pygame.KEYDOWN else None
        clic = ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1
        if self.estado == "menu":
            if tecla == pygame.K_ESCAPE:
                return False
            if tecla in (pygame.K_SPACE, pygame.K_RETURN) or clic:
                self.reiniciar()
                self.estado = "jugando"
        elif self.estado == "jugando":
            if tecla == pygame.K_r:
                self.jugador.recargar()
            elif tecla in (pygame.K_p, pygame.K_ESCAPE):
                self.estado = "pausa"
        elif self.estado == "pausa":
            if tecla in (pygame.K_p, pygame.K_ESCAPE):
                self.estado = "jugando"
            elif tecla == pygame.K_q:
                self.estado = "menu"
        elif self.estado == "fin":
            if tecla in (pygame.K_SPACE, pygame.K_RETURN):
                self.reiniciar()
                self.estado = "jugando"
            elif tecla == pygame.K_ESCAPE:
                self.estado = "menu"
        return True

    # --- efectos -------------------------------------------------------
    def chispas(self, pos, n, colores, vel=(60, 260), vida=(0.2, 0.6), tam=(2, 5)):
        for _ in range(n):
            v = direccion(random.uniform(0, math.tau)) * random.uniform(*vel)
            self.particulas.append(Particula(pos, v, random.uniform(*vida),
                                             random.choice(colores), random.uniform(*tam)))

    def texto_flotante(self, pos, contenido, color=AMARILLO):
        self.textos.append([Vec(pos), contenido, 0.9, color])

    # --- logica --------------------------------------------------------
    def actualizar(self, dt):
        self.tiempo += dt
        if self.estado != "jugando":
            return
        j = self.jugador
        j.actualizar(dt, pygame.key.get_pressed(), Vec(pygame.mouse.get_pos()))
        if pygame.mouse.get_pressed()[0]:
            nuevas = j.disparar()
            if nuevas:
                self.balas += nuevas
                self.chispas(j.boca_canon(), 3, [AMARILLO, NARANJA], vel=(40, 120), vida=(0.05, 0.1))
                self.temblor = max(self.temblor, 1.5)

        self.actualizar_oleadas(dt)
        for e in self.enemigos:
            self.balas += e.actualizar(dt, j)
        self.separar_enemigos()
        for b in self.balas:
            b.actualizar(dt)
        self.colisiones()

        for o in self.objetos:
            o.actualizar(dt)
            if o.pos.distance_to(j.pos) < Objeto.RADIO + j.RADIO:
                o.vida = 0
                if o.tipo == "botiquin":
                    j.vida = min(j.vida_max, j.vida + 35)
                    self.texto_flotante(o.pos, "+35 VIDA", VERDE)
                else:
                    j.t_rafaga = 8.0
                    self.texto_flotante(o.pos, "DISPARO TRIPLE", AMARILLO)
        self.objetos = [o for o in self.objetos if o.vida > 0]

        for p in self.particulas:
            p.actualizar(dt)
        self.particulas = [p for p in self.particulas if p.vida > 0]
        for t in self.textos:
            t[0].y -= 40 * dt
            t[2] -= dt
        self.textos = [t for t in self.textos if t[2] > 0]
        self.temblor = max(0.0, self.temblor - 30 * dt)
        self.t_banner = max(0.0, self.t_banner - dt)

        if j.vida <= 0:
            j.vida = 0
            self.chispas(j.pos, 40, [ROJO, (120, 20, 20), CAQUI], vel=(80, 320), vida=(0.4, 1.0))
            self.temblor = 18
            self.estado = "fin"
            if self.puntos > self.record:
                self.record = self.puntos
                self.nuevo_record = True
                guardar_record(self.record)

    def actualizar_oleadas(self, dt):
        if self.pendientes:
            self.t_aparicion -= dt
            if self.t_aparicion <= 0:
                self.t_aparicion = self.intervalo
                tipo = self.pendientes.pop()
                self.enemigos.append(Enemigo(tipo, self.punto_borde(), 1 + 0.1 * (self.oleada - 1)))
        elif not self.enemigos:
            self.t_descanso -= dt
            if self.t_descanso <= 0:
                self.iniciar_oleada()
                self.t_descanso = 3.0

    def iniciar_oleada(self):
        self.oleada += 1
        cantidad = 4 + self.oleada * 3
        reserva = ["soldado"] * 6
        if self.oleada >= 2:
            reserva += ["corredor"] * 3
        if self.oleada >= 3:
            reserva += ["tirador"] * 2
        if self.oleada >= 6:
            reserva += ["tanque"]
        self.pendientes = [random.choice(reserva) for _ in range(cantidad)]
        if self.oleada % 4 == 0:
            self.pendientes.insert(0, "tanque")  # el tanque llega al final de la oleada
        self.intervalo = max(0.25, 1.0 - self.oleada * 0.06)
        self.t_aparicion = 0.5
        self.t_banner = 2.5

    @staticmethod
    def punto_borde():
        m = 40
        lado = random.randrange(4)
        if lado == 0:
            return (random.uniform(0, ANCHO), -m)
        if lado == 1:
            return (random.uniform(0, ANCHO), ALTO + m)
        if lado == 2:
            return (-m, random.uniform(0, ALTO))
        return (ANCHO + m, random.uniform(0, ALTO))

    def separar_enemigos(self):
        es = self.enemigos
        for i in range(len(es)):
            a = es[i]
            for k in range(i + 1, len(es)):
                b = es[k]
                delta = a.pos - b.pos
                minimo = a.radio + b.radio
                d2 = delta.length_squared()
                if 0 < d2 < minimo * minimo:
                    d = math.sqrt(d2)
                    empuje = delta / d * (minimo - d) / 2
                    a.pos += empuje
                    b.pos -= empuje

    def colisiones(self):
        j = self.jugador
        for b in self.balas:
            if b.amiga:
                for e in self.enemigos:
                    if e.vida > 0 and b.pos.distance_squared_to(e.pos) < (e.radio + b.radio) ** 2:
                        e.vida -= b.dano
                        e.t_golpe = 0.06
                        e.empuje += b.dir * (20 if e.tipo == "tanque" else 140)
                        b.vida = 0
                        colores = [GRIS, AMARILLO] if e.tipo == "tanque" else [ROJO, (120, 20, 20)]
                        self.chispas(b.pos, 5, colores, vel=(40, 180), vida=(0.15, 0.35), tam=(2, 4))
                        break
            elif b.pos.distance_squared_to(j.pos) < (j.RADIO + b.radio) ** 2:
                b.vida = 0
                if j.recibir_dano(b.dano):
                    self.temblor = max(self.temblor, 7)
                    self.chispas(j.pos, 10, [ROJO, NARANJA], vel=(60, 200))

        for e in self.enemigos:
            if e.vida <= 0:
                self.matar(e)
            elif e.pos.distance_squared_to(j.pos) < (e.radio + j.RADIO) ** 2:
                if j.recibir_dano(e.dano):
                    self.temblor = max(self.temblor, 8)
                    self.chispas(j.pos, 10, [ROJO, NARANJA], vel=(60, 200))
                    retroceso = j.pos - e.pos
                    if retroceso.length_squared() > 0:
                        j.pos += retroceso.normalize() * 25
        self.enemigos = [e for e in self.enemigos if e.vida > 0]
        self.balas = [b for b in self.balas if b.viva]

    def matar(self, e):
        self.puntos += e.puntos
        self.bajas += 1
        self.texto_flotante(e.pos, f"+{e.puntos}")
        if e.tipo == "tanque":
            self.temblor = max(self.temblor, 14)
            self.chispas(e.pos, 50, [NARANJA, AMARILLO, GRIS, (60, 60, 60)], vel=(80, 380),
                         vida=(0.4, 1.1), tam=(3, 9))
            pygame.draw.circle(self.suelo, (40, 36, 30), e.pos, 34)
            pygame.draw.circle(self.suelo, (28, 26, 22), e.pos, 22)
        else:
            self.chispas(e.pos, 18, [ROJO, (120, 20, 20), e.color], vel=(60, 240))
            for _ in range(4):
                desvio = Vec(random.uniform(-10, 10), random.uniform(-10, 10))
                pygame.draw.circle(self.suelo, (85, 30, 25), e.pos + desvio, random.randint(3, 8))
        prob = random.random()
        if e.tipo == "tanque" or prob < 0.07:
            self.objetos.append(Objeto("botiquin" if prob < 0.6 else "rafaga", e.pos))
        elif prob < 0.12:
            self.objetos.append(Objeto("rafaga", e.pos))

    # --- dibujo --------------------------------------------------------
    def dibujar(self):
        p = self.pantalla
        if self.estado == "menu":
            self.dibujar_menu()
            self.dibujar_mira()
            return

        m = self.mundo
        m.blit(self.suelo, (0, 0))
        for o in self.objetos:
            o.dibujar(m)
        for e in self.enemigos:
            e.dibujar(m)
        if self.estado != "fin":
            self.jugador.dibujar(m)
        for b in self.balas:
            b.dibujar(m)
        for part in self.particulas:
            part.dibujar(m)
        for pos, contenido, vida, color in self.textos:
            dibujar_texto(m, contenido, 18, pos, color, negrita=True)

        desvio = (random.uniform(-1, 1) * self.temblor, random.uniform(-1, 1) * self.temblor)
        p.fill(NEGRO)
        p.blit(m, desvio)

        j = self.jugador
        if 0 < j.vida < 30:  # aviso de vida baja
            alfa = int(40 + 30 * math.sin(self.tiempo * 6))
            self.velo_rojo.fill((160, 0, 0, alfa))
            p.blit(self.velo_rojo, (0, 0))

        self.dibujar_hud()
        if self.t_banner > 0:
            dibujar_texto(p, f"OLEADA {self.oleada}", 64, (ANCHO / 2, ALTO / 2 - 120), AMARILLO, negrita=True)
        if self.estado == "pausa":
            p.blit(self.velo, (0, 0))
            dibujar_texto(p, "PAUSA", 72, (ANCHO / 2, ALTO / 2 - 40), negrita=True)
            dibujar_texto(p, "P / ESC continuar   ·   Q volver al menu", 22, (ANCHO / 2, ALTO / 2 + 30), GRIS)
        elif self.estado == "fin":
            self.dibujar_fin()
        self.dibujar_mira()

    def dibujar_hud(self):
        p, j = self.pantalla, self.jugador
        # vida
        pygame.draw.rect(p, NEGRO, (18, 18, 264, 26), border_radius=4)
        pygame.draw.rect(p, (90, 25, 25), (20, 20, 260, 22), border_radius=3)
        color = VERDE if j.vida > 30 else ROJO
        pygame.draw.rect(p, color, (20, 20, 260 * j.vida / j.vida_max, 22), border_radius=3)
        dibujar_texto(p, f"VIDA {int(j.vida)}", 16, (150, 31), negrita=True)
        if j.t_rafaga > 0:
            dibujar_texto(p, f"DISPARO TRIPLE {j.t_rafaga:.1f}s", 18, (20, 58), AMARILLO, "topleft", True)
        # oleada y puntos
        restantes = len(self.enemigos) + len(self.pendientes)
        dibujar_texto(p, f"OLEADA {self.oleada}   ENEMIGOS {restantes}", 22, (ANCHO / 2, 30), negrita=True)
        dibujar_texto(p, f"PUNTOS {self.puntos}", 24, (ANCHO - 20, 20), AMARILLO, "topright", True)
        dibujar_texto(p, f"RECORD {max(self.record, self.puntos)}", 16, (ANCHO - 20, 50), GRIS, "topright")
        # municion
        if j.recargando:
            progreso = 1 - j.t_recarga / j.duracion_recarga
            dibujar_texto(p, "RECARGANDO", 22, (ANCHO - 20, ALTO - 50), NARANJA, "bottomright", True)
            pygame.draw.rect(p, NEGRO, (ANCHO - 180, ALTO - 40, 160, 10))
            pygame.draw.rect(p, NARANJA, (ANCHO - 180, ALTO - 40, 160 * progreso, 10))
        else:
            color = ROJO if j.cargador <= 5 else BLANCO
            dibujar_texto(p, f"{j.cargador} / {j.capacidad}", 34, (ANCHO - 20, ALTO - 20),
                          color, "bottomright", True)

    def dibujar_menu(self):
        p = self.pantalla
        p.blit(self.fondo, (0, 0))
        p.blit(self.velo, (0, 0))
        sube = math.sin(self.tiempo * 2) * 4
        dibujar_texto(p, "THE WORST WAR", 96, (ANCHO / 2, 190 + sube), ROJO, negrita=True)
        dibujar_texto(p, "sobrevive tanto como puedas", 26, (ANCHO / 2, 270), GRIS)
        controles = [
            "WASD / flechas  -  mover",
            "Raton           -  apuntar",
            "Clic izquierdo  -  disparar",
            "R               -  recargar",
            "P / ESC         -  pausa",
        ]
        for i, linea in enumerate(controles):
            dibujar_texto(p, linea, 22, (ANCHO / 2, 350 + i * 32), BLANCO)
        if int(self.tiempo * 2) % 2 == 0:
            dibujar_texto(p, "Pulsa ESPACIO o haz clic para empezar", 28, (ANCHO / 2, 560), AMARILLO, negrita=True)
        dibujar_texto(p, f"RECORD: {self.record}", 22, (ANCHO / 2, 620), GRIS)

    def dibujar_fin(self):
        p = self.pantalla
        p.blit(self.velo, (0, 0))
        dibujar_texto(p, "HAS CAIDO", 88, (ANCHO / 2, ALTO / 2 - 130), ROJO, negrita=True)
        dibujar_texto(p, f"Puntos: {self.puntos}", 32, (ANCHO / 2, ALTO / 2 - 40))
        dibujar_texto(p, f"Oleada alcanzada: {self.oleada}   ·   Bajas: {self.bajas}", 24,
                      (ANCHO / 2, ALTO / 2 + 5), GRIS)
        if self.nuevo_record:
            dibujar_texto(p, "¡NUEVO RECORD!", 30, (ANCHO / 2, ALTO / 2 + 55), AMARILLO, negrita=True)
        else:
            dibujar_texto(p, f"Record: {self.record}", 24, (ANCHO / 2, ALTO / 2 + 55), GRIS)
        dibujar_texto(p, "ESPACIO reintentar   ·   ESC menu", 24, (ANCHO / 2, ALTO / 2 + 130), BLANCO)

    def dibujar_mira(self):
        x, y = pygame.mouse.get_pos()
        color = NARANJA if self.jugador.recargando else BLANCO
        pygame.draw.circle(self.pantalla, color, (x, y), 10, 2)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            pygame.draw.line(self.pantalla, color, (x + dx * 6, y + dy * 6), (x + dx * 15, y + dy * 15), 2)


def main():
    pygame.init()
    pantalla = pygame.display.set_mode((ANCHO, ALTO))
    pygame.display.set_caption(TITULO)
    pygame.mouse.set_visible(False)
    reloj = pygame.time.Clock()
    juego = Juego(pantalla)
    while True:
        dt = min(reloj.tick(FPS) / 1000, 1 / 30)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or juego.manejar_evento(ev) is False:
                return
        juego.actualizar(dt)
        juego.dibujar()
        pygame.display.flip()


if __name__ == "__main__":
    main()
    pygame.quit()
