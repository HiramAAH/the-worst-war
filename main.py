"""THE WORST WAR - shooter tactico estilo camara corporal, low poly, militares contra narcos.

Ejecutar:  python main.py
"""
import sys

import pygame

from juego.audio import Audio
from juego.config import ALTO, ANCHO, FPS_MAX
from juego.hud import Hud
from juego.niveles import NIVELES
from juego.partida import Entrada, Partida
from juego.render import Renderizador
from juego.hud import FILAS_MENU, ROLES_MENU

MAX_MILITARES = 32
MAX_NARCOS = 64


class App:
    def __init__(self, render, audio):
        self.render = render
        self.audio = audio
        self.hud = Hud(ANCHO, ALTO)
        self.sel = 0
        self.fila = 0
        self.cfg = dict(nivel=0, militares=6, narcos=9, dificultad=1, rol="fusilero")
        self.estado = "menu"
        self.tab = False
        self.partida = None
        self.entrada = Entrada()
        self.preparar(0)

    def config_partida(self):
        c = self.cfg
        return dict(militares=c["militares"], narcos=c["narcos"], dificultad=c["dificultad"], rol=c["rol"])

    def cambiar(self, paso):
        """Cambia el valor de la fila seleccionada del menu."""
        c = self.cfg
        nombre = FILAS_MENU[self.fila]
        if nombre == "Escenario":
            self.preparar((self.sel + (1 if paso > 0 else -1)) % len(NIVELES), reiniciar_cuentas=True)
        elif nombre == "Militares":
            c["militares"] = max(1, min(MAX_MILITARES, c["militares"] + paso))
        elif nombre == "Narcos":
            c["narcos"] = max(1, min(MAX_NARCOS, c["narcos"] + paso))
        elif nombre == "Dificultad":
            c["dificultad"] = (c["dificultad"] + (1 if paso > 0 else -1)) % 3
        elif nombre == "Tu rol":
            i = ROLES_MENU.index(c["rol"])
            c["rol"] = ROLES_MENU[(i + (1 if paso > 0 else -1)) % len(ROLES_MENU)]
        self.audio.reproducir("vacio", None, 0.4)

    # ------------------------------------------------------------- transiciones
    def pantalla_carga(self, texto):
        self.hud.cargando(texto)
        self.render.ctx.screen.use()
        self.render.ctx.clear(0, 0, 0)
        self.render.hud(self.hud.sup)
        pygame.display.flip()

    def preparar(self, i, reiniciar_cuentas=False):
        self.sel = i
        self.cfg["nivel"] = i
        self.pantalla_carga("Cargando escenario...")
        if reiniciar_cuentas:
            nivel = NIVELES[i]()
            self.cfg["militares"] = len(nivel.militares)
            self.cfg["narcos"] = len(nivel.narcos)
        self.partida = Partida(NIVELES[i], self.audio, preview=True, config=self.config_partida())
        self.render.cargar_malla(self.partida.malla)
        self.audio.ambiente(self.partida.nivel.sonido, 0.25)

    def capturar_raton(self, si):
        pygame.event.set_grab(si)
        pygame.mouse.set_visible(not si)
        pygame.mouse.get_rel()

    def iniciar(self):
        if not self.partida.preview or self.partida.config != self.config_partida():
            self.preparar(self.sel)
        self.partida.comenzar()
        self.estado = "jugando"
        self.capturar_raton(True)

    def ir_menu(self):
        self.audio.detener()
        self.capturar_raton(False)
        self.estado = "menu"
        self.preparar(self.sel)

    # ------------------------------------------------------------- eventos
    def evento(self, ev):
        e = self.entrada
        if ev.type == pygame.KEYDOWN:
            k = ev.key
            if self.estado == "menu":
                if k == pygame.K_ESCAPE:
                    return False
                paso = 5 if (ev.mod & pygame.KMOD_SHIFT) else 1
                if k in (pygame.K_UP, pygame.K_w):
                    self.fila = (self.fila - 1) % len(FILAS_MENU)
                elif k in (pygame.K_DOWN, pygame.K_s):
                    self.fila = (self.fila + 1) % len(FILAS_MENU)
                elif k in (pygame.K_LEFT, pygame.K_a):
                    self.cambiar(-paso)
                elif k in (pygame.K_RIGHT, pygame.K_d):
                    self.cambiar(paso)
                elif k in (pygame.K_1, pygame.K_2, pygame.K_3):
                    self.preparar(k - pygame.K_1, reiniciar_cuentas=True)
                elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                    self.iniciar()
            elif self.estado == "jugando":
                if k == pygame.K_ESCAPE:
                    self.estado = "pausa"
                    self.capturar_raton(False)
                elif k == pygame.K_TAB:
                    self.tab = True
                else:
                    e.pulsadas.add(k)
            elif self.estado == "pausa":
                if k == pygame.K_ESCAPE:
                    self.estado = "jugando"
                    self.capturar_raton(True)
                elif k == pygame.K_r:
                    self.preparar(self.sel)
                    self.iniciar()
                elif k in (pygame.K_m, pygame.K_q):
                    self.ir_menu()
            elif self.estado == "fin":
                if k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                    self.preparar(self.sel)
                    self.iniciar()
                elif k == pygame.K_ESCAPE:
                    self.ir_menu()
        elif ev.type == pygame.KEYUP and ev.key == pygame.K_TAB:
            self.tab = False
        elif ev.type == pygame.MOUSEBUTTONDOWN and self.estado == "jugando" and ev.button == 1:
            e.clic_izq = True
        elif ev.type == pygame.MOUSEWHEEL and self.estado == "jugando":
            e.rueda += ev.y
        elif ev.type == pygame.WINDOWFOCUSLOST and self.estado == "jugando":
            self.estado = "pausa"
            self.capturar_raton(False)
        return True

    # ------------------------------------------------------------- bucle
    def actualizar(self, dt):
        e = self.entrada
        pt = self.partida
        if self.estado == "jugando":
            e.dx, e.dy = pygame.mouse.get_rel()
            e.teclas = pygame.key.get_pressed()
            botones = pygame.mouse.get_pressed()
            e.izq, e.der = botones[0], botones[2]
            pt.actualizar(dt, e)
            if pt.terminada:
                self.estado = "fin"
                pt.t_mensaje = 0.0
                self.capturar_raton(False)
        elif self.estado == "menu":
            pt.actualizar(dt)
        elif self.estado == "fin":
            pt.actualizar(dt)
        e.pulsadas.clear()
        e.clic_izq = False
        e.rueda = 0

    def dibujar(self):
        pt = self.partida
        menu = self.estado == "menu"
        self.render.dibujar(pt.escena(ANCHO, ALTO, orbita=menu))
        self.render.post(self.render.ctx.screen, pt.post_params(menu))
        if menu:
            self.hud.menu(self.cfg, self.fila, pt.tiempo)
        else:
            self.hud.partida(pt, self.tab and self.estado == "jugando")
            if self.estado == "pausa":
                self.hud.pausa()
            elif self.estado == "fin":
                self.hud.fin(pt)
        self.render.hud(self.hud.sup)


def main():
    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.init()
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
    pygame.display.set_mode((ANCHO, ALTO), pygame.OPENGL | pygame.DOUBLEBUF, vsync=1)
    pygame.display.set_caption("The Worst War")
    render = Renderizador(ANCHO, ALTO)
    hud = Hud(ANCHO, ALTO)
    hud.cargando("Generando sonidos...")
    render.ctx.clear(0, 0, 0)
    render.hud(hud.sup)
    pygame.display.flip()
    audio = Audio()
    app = App(render, audio)
    reloj = pygame.time.Clock()
    while True:
        dt = min(reloj.tick(FPS_MAX) / 1000.0, 0.05)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or app.evento(ev) is False:
                return
        app.actualizar(dt)
        app.dibujar()
        pygame.display.flip()


if __name__ == "__main__":
    try:
        main()
    finally:
        pygame.quit()
    sys.exit(0)
