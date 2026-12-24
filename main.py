"""THE WORST WAR - shooter tactico estilo camara corporal, low poly, militares contra narcos.

Ejecutar:  python main.py
"""
import sys

import pygame

from juego.audio import Audio
from juego.config import ALTO, ANCHO, FPS_MAX
from juego.hud import Hud
from juego.niveles import NIVELES
from juego.mapas_zombies import MAPAS_ZOMBIES
from juego.partida import Entrada, Partida
from juego.zombies import PartidaZombies
from juego.campana import PartidaCampana, cargar_progreso, guardar_progreso
from juego.campana_datos import MISIONES
from juego.apocalipsis import PartidaApocalipsis, DENSIDADES, DIFICULTADES_AP
from juego.render import Renderizador
from juego.hud import FILAS_MENU, MODOS, ROLES_MENU, TICKETS
from juego.roles import ARMAS_JUGADOR, CLAVES_ARSENAL

MAX_MILITARES = 48
MAX_NARCOS = 64
MAX_VEHICULOS = 8


class App:
    def __init__(self, render, audio):
        self.render = render
        self.audio = audio
        self.hud = Hud(ANCHO, ALTO)
        self.sel = 0
        self.fila = 0
        self.cfg = dict(nivel=0, militares=16, narcos=20, dificultad=1, rol="fusilero", modo="conquista", tickets=0,
                        veh_mil=2, veh_nar=3, arsenal="estandar", arma="", nombre_nivel="", desc_nivel="",
                        mision=0, dif_campana=1, densidad=1, dif_ap=1)
        self.cfg["progreso"] = cargar_progreso()
        self.cfg["dif_campana"] = self.cfg["progreso"].get("dificultad", 1)
        self.cfg["mision"] = min(self.cfg["progreso"]["desbloqueada"], len(MISIONES) - 1)
        self.estado = "menu"
        self.tab = False
        self.partida = None
        self.entrada = Entrada()
        self.preparar(0)

    def config_partida(self):
        d = self._config_base()
        d["cabezones"] = bool(self.cfg.get("cabezones", False))
        return d

    def _config_base(self):
        c = self.cfg
        if c["modo"] == "apocalipsis":
            return dict(militares=1, narcos=0, dificultad=1, rol="fusilero", modo="apocalipsis", tickets=0,
                        veh_mil=0, veh_nar=0, arsenal="estandar", arma="", densidad=c["densidad"],
                        dif_ap=c["dif_ap"])
        if c["modo"] == "campana":
            return dict(militares=None, narcos=None, dificultad=1, rol="fusilero", modo="campana", tickets=0,
                        veh_mil=None, veh_nar=None, arsenal="estandar", arma="", mision=c["mision"],
                        dif_campana=c["dif_campana"])
        return dict(militares=c["militares"], narcos=c["narcos"], dificultad=c["dificultad"], rol=c["rol"],
                    modo=c["modo"], tickets=c["tickets"], veh_mil=c["veh_mil"], veh_nar=c["veh_nar"],
                    arsenal=c["arsenal"], arma=c["arma"])

    def niveles(self):
        if self.cfg["modo"] == "apocalipsis":
            from juego.apocalipsis import fabrica_apocalipsis
            return [fabrica_apocalipsis]
        return MAPAS_ZOMBIES if self.cfg["modo"] == "zombies" else NIVELES

    def cambiar(self, paso):
        """Cambia el valor de la fila seleccionada del menu."""
        c = self.cfg
        nombre = FILAS_MENU[self.fila]
        zomb = c["modo"] == "zombies"
        if c["modo"] == "apocalipsis" and nombre not in ("Modo",):
            if nombre == "Narcos":
                c["densidad"] = (c["densidad"] + (1 if paso > 0 else -1)) % len(DENSIDADES)
            elif nombre == "Dificultad":
                c["dif_ap"] = (c["dif_ap"] + (1 if paso > 0 else -1)) % len(DIFICULTADES_AP)
            self.audio.reproducir("vacio", None, 0.4)
            return
        if c["modo"] == "campana" and nombre not in ("Modo",):
            if nombre == "Escenario":
                desb = c["progreso"]["desbloqueada"]
                c["mision"] = (c["mision"] + (1 if paso > 0 else -1)) % (desb + 1)
                self.preparar(c["mision"])
            elif nombre == "Dificultad":
                c["dif_campana"] = (c["dif_campana"] + (1 if paso > 0 else -1)) % 5
                c["progreso"]["dificultad"] = c["dif_campana"]
                guardar_progreso(c["progreso"])
            self.audio.reproducir("vacio", None, 0.4)
            return
        if nombre == "Escenario":
            self.preparar((self.sel + (1 if paso > 0 else -1)) % len(self.niveles()), reiniciar_cuentas=True)
        elif nombre == "Militares":
            c["militares"] = max(1, min(4 if zomb else MAX_MILITARES, c["militares"] + (1 if paso > 0 else -1)
                                        if zomb else c["militares"] + paso))
        elif zomb and nombre not in ("Modo", "Dificultad"):
            pass
        elif nombre == "Narcos":
            c["narcos"] = max(1, min(MAX_NARCOS, c["narcos"] + paso))
        elif nombre == "Modo":
            claves = [m[0] for m in MODOS]
            antes = c["modo"]
            c["modo"] = claves[(claves.index(c["modo"]) + 1) % len(claves)]
            cambia_lista = (antes in ("zombies", "campana", "apocalipsis")) or \
                (c["modo"] in ("zombies", "campana", "apocalipsis"))
            if c["modo"] == "campana":
                self.preparar(c["mision"])
            else:
                self.preparar(0 if cambia_lista else self.sel, reiniciar_cuentas=True)
        elif nombre == "Tickets":
            i = TICKETS.index(c["tickets"]) if c["tickets"] in TICKETS else 0
            c["tickets"] = TICKETS[(i + (1 if paso > 0 else -1)) % len(TICKETS)]
        elif nombre == "Vehículos militares":
            c["veh_mil"] = max(0, min(MAX_VEHICULOS, c["veh_mil"] + (1 if paso > 0 else -1)))
        elif nombre == "Vehículos narcos":
            c["veh_nar"] = max(0, min(MAX_VEHICULOS, c["veh_nar"] + (1 if paso > 0 else -1)))
        elif nombre == "Arsenal":
            i = CLAVES_ARSENAL.index(c["arsenal"])
            c["arsenal"] = CLAVES_ARSENAL[(i + (1 if paso > 0 else -1)) % len(CLAVES_ARSENAL)]
        elif nombre == "Tu arma":
            i = ARMAS_JUGADOR.index(c["arma"])
            c["arma"] = ARMAS_JUGADOR[(i + (1 if paso > 0 else -1)) % len(ARMAS_JUGADOR)]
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
        if self.cfg["modo"] == "campana":
            self.sel = i
            self.cfg["mision"] = i
            self.pantalla_carga(f"Cargando misión {i + 1}: {MISIONES[i]['titulo']}...")
            self.partida = PartidaCampana(None, self.audio, preview=True, config=self.config_partida())
            self.cfg["nombre_nivel"] = MISIONES[i]["titulo"]
            self.cfg["desc_nivel"] = MISIONES[i]["lugar"]
            self.render.cargar_malla(self.partida.malla)
            self.audio.ambiente(self.partida.nivel.sonido, 0.25)
            return
        lista = self.niveles()
        clase = PartidaZombies if self.cfg["modo"] == "zombies" else Partida
        if self.cfg["modo"] == "apocalipsis":
            clase = PartidaApocalipsis
            i = 0
            self.sel = 0
        if reiniciar_cuentas and self.cfg["modo"] == "zombies":
            self.cfg["militares"] = 1
        elif reiniciar_cuentas and self.cfg["modo"] != "apocalipsis":
            nivel = lista[i]()
            if self.cfg["modo"] == "conquista":
                self.cfg["militares"], self.cfg["narcos"] = 16, 20
            else:
                self.cfg["militares"] = len(nivel.militares)
                self.cfg["narcos"] = len(nivel.narcos)
            self.cfg["veh_mil"] = min(2, sum(1 for v in nivel.vehiculos if v[4] == 0))
            self.cfg["veh_nar"] = min(3, sum(1 for v in nivel.vehiculos if v[4] == 1))
        self.partida = clase(lista[i], self.audio, preview=True, config=self.config_partida())
        self.cfg["nombre_nivel"] = self.partida.nivel.nombre
        self.cfg["desc_nivel"] = self.partida.nivel.descripcion
        self.render.cargar_malla(self.partida.malla)
        self.audio.ambiente(self.partida.nivel.sonido, 0.25)

    def capturar_raton(self, si):
        pygame.event.set_grab(si)
        pygame.mouse.set_visible(not si)
        pygame.mouse.get_rel()

    def iniciar(self, briefing=True):
        if not self.partida.preview or self.partida.config != self.config_partida():
            self.preparar(self.sel)
        if self.cfg["modo"] == "campana" and briefing:
            self.estado = "briefing"
            self.t_brief = 0.0
            return
        self.partida.comenzar()
        self.estado = "jugando"
        self.capturar_raton(True)

    def ir_menu(self):
        self.cfg["progreso"]["alebrijes"] = cargar_progreso().get("alebrijes", [])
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
                if ev.unicode and ev.unicode.isalpha():
                    self.codigo = (getattr(self, "codigo", "") + ev.unicode.lower())[-12:]
                    if self.codigo.endswith("chapulin"):
                        self.cfg["cabezones"] = not self.cfg.get("cabezones", False)
                        self.codigo = ""
                        self.audio.reproducir("cancion" if self.cfg["cabezones"] else "vacio", None, 0.8)
                        self.preparar(self.sel)
                if k == pygame.K_ESCAPE:
                    return False
                paso = 5 if (ev.mod & pygame.KMOD_SHIFT) else 1
                if k in (pygame.K_UP, pygame.K_w, pygame.K_DOWN, pygame.K_s):
                    d = -1 if k in (pygame.K_UP, pygame.K_w) else 1
                    self.fila = (self.fila + d) % len(FILAS_MENU)
                    if self.cfg["modo"] == "campana":
                        while self.fila not in (0, 1, 9):
                            self.fila = (self.fila + d) % len(FILAS_MENU)
                    elif self.cfg["modo"] == "apocalipsis":
                        while self.fila not in (0, 1, 3, 9):
                            self.fila = (self.fila + d) % len(FILAS_MENU)
                elif k in (pygame.K_LEFT, pygame.K_a):
                    self.cambiar(-paso)
                elif k in (pygame.K_RIGHT, pygame.K_d):
                    self.cambiar(paso)
                elif self.cfg["modo"] != "campana" and pygame.K_1 <= k <= pygame.K_9 and k - pygame.K_1 < len(self.niveles()):
                    self.preparar(k - pygame.K_1, reiniciar_cuentas=True)
                elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                    self.iniciar()
            elif self.estado == "jugando":
                if k == pygame.K_ESCAPE:
                    self.estado = "pausa"
                    self.capturar_raton(False)
                elif k == pygame.K_TAB:
                    self.tab = True
                elif k == pygame.K_l:
                    # linterna: funciona siempre (a pie, en vehiculo, derribado, en paracaidas)
                    self.partida.linterna = not self.partida.linterna
                    self.audio.reproducir("vacio", None, 0.6)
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
            elif self.estado == "briefing":
                if k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER) and self.t_brief > 0.4:
                    self.iniciar(briefing=False)
                elif k == pygame.K_ESCAPE:
                    self.estado = "menu"
            elif self.estado == "fin":
                pt = self.partida
                campana = self.cfg["modo"] == "campana"
                if campana and k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                    if pt.completada and not pt.fallo:
                        if pt.idx >= len(MISIONES) - 1:
                            self.ir_menu()
                        else:
                            self.preparar(pt.idx + 1)
                            self.iniciar()
                    else:
                        self.preparar(self.sel)
                        self.iniciar(briefing=False)
                elif campana and k == pygame.K_r:
                    self.preparar(self.sel)
                    self.iniciar(briefing=False)
                elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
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
                if getattr(pt, "modo", "") == "campana" and pt.completada and not pt.fallo:
                    prog = self.cfg["progreso"]
                    prog["alebrijes"] = cargar_progreso().get("alebrijes", [])
                    prog["desbloqueada"] = max(prog["desbloqueada"], min(pt.idx + 1, len(MISIONES) - 1))
                    prog["completadas"][str(pt.idx)] = max(prog["completadas"].get(str(pt.idx), -1),
                                                           self.cfg["dif_campana"])
                    guardar_progreso(prog)
        elif self.estado in ("menu", "briefing"):
            pt.actualizar(dt)
            self.t_brief = getattr(self, "t_brief", 0.0) + dt
        elif self.estado == "fin":
            pt.actualizar(dt)
        e.pulsadas.clear()
        e.clic_izq = False
        e.rueda = 0

    def dibujar(self):
        pt = self.partida
        menu = self.estado in ("menu", "briefing")
        self.render.dibujar(pt.escena(ANCHO, ALTO, orbita=menu))
        self.render.post(self.render.ctx.screen, pt.post_params(menu))
        if self.estado == "briefing":
            self.hud.briefing(pt.m, pt.idx, self.cfg["dif_campana"], pt.tiempo)
        elif menu:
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
