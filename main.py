"""THE WORST WAR - shooter tactico estilo camara corporal, low poly, militares contra narcos.

Ejecutar:  python main.py
"""
import sys

import pygame

from juego import armeria, efectos, mallas, perfiles
from juego import render as render_mod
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
from juego.battle_royale import MAPAS_ROYALE, RIVALES, PartidaRoyale
from juego.render import Renderizador
from juego.hud import FILAS_MENU, MODOS, ROLES_MENU, TICKETS
from juego.roles import ARMAS_JUGADOR, CLAVES_ARSENAL

ESTADOS_MENU = ("menu", "briefing", "perfiles", "nuevo_perfil", "estadisticas", "confirmar", "graficos", "armeria")

# Interruptores de graficos: (clave cfg, atajo, nombre, descripcion, (aviso si, aviso no), recargar escena)
OPCIONES_GRAFICAS = [
    ("graficos", "F5", "Modelos detallados", "Armas, personajes, autos y escenario modelados por código",
     ("GRÁFICOS: DETALLADO", "GRÁFICOS: CLÁSICO (cajas)"), True),
    ("pbr", "F6", "Materiales PBR", "Metal, rugosidad y brillos físicos en cada superficie",
     ("ILUMINACIÓN: PBR (materiales)", "ILUMINACIÓN: SIMPLE"), False),
    ("relieve", "F7", "Normal maps", "Relieve fino en paredes, suelo, ropa y metal",
     ("RELIEVE: NORMAL MAPS", "RELIEVE: PLANO"), False),
    ("instancing", "F8", "Instancing", "Escenario y vegetación dibujados por instancias (con viento)",
     ("INSTANCING: SÍ (escenario + vegetación)", "INSTANCING: NO (malla horneada)"), True),
    ("nubes_vol", "F9", "Nubes volumétricas", "Nubes 3D con volumen, luz del sol y sombra propia",
     ("NUBES: VOLUMÉTRICAS", "NUBES: PLANAS"), False),
    ("csm", "F10", "Sombras en cascada", "Shadow maps en 4 cascadas con penumbra suave (PCSS)",
     ("SOMBRAS: CASCADAS (CSM + PCSS)", "SOMBRAS: CLÁSICAS"), False),
    ("gi", "F11", "Iluminación global", "Luz rebotada entre superficies y oclusión del cielo",
     ("ILUMINACIÓN GLOBAL: SÍ (rebote + cielo)", "ILUMINACIÓN GLOBAL: NO (ambiente fijo)"), False),
    ("ssr", "F12", "Reflejos (SSR)", "Reflejos en pantalla sobre metal, vidrio y charcos",
     ("REFLEJOS EN PANTALLA (SSR): SÍ", "REFLEJOS: SOLO CIELO"), False),
    ("particulas", "", "Partículas HD", "Humo iluminado, fuego con brillo, chispas, lluvia, polvo y luciérnagas",
     ("PARTÍCULAS: HD", "PARTÍCULAS: CUBOS"), False),
    ("bloom", "", "Bloom físico", "Resplandor HDR en 6 niveles (sol, fuego, faros) con suciedad de lente",
     ("BLOOM: FÍSICO", "BLOOM: CLÁSICO"), False),
]
ATAJOS_GRAFICOS = {getattr(pygame, "K_" + o[1]): o[0] for o in OPCIONES_GRAFICAS if o[1]}


def grafico_activo(cfg, clave):
    if clave == "graficos":
        return cfg.get("graficos", "detallado") == "detallado"
    return bool(cfg.get(clave, True))


def aplicar_grafico(clave, v):
    """Pone el interruptor en los modulos de render."""
    if clave == "graficos":
        mallas.ACTIVO = v
    elif clave == "particulas":
        efectos.HD = render_mod.PARTICULAS = v
    else:
        setattr(render_mod, {"pbr": "PBR", "relieve": "RELIEVE", "instancing": "INSTANCING", "nubes_vol": "NUBES_VOL",
                             "csm": "CSM", "gi": "GI", "ssr": "SSR", "bloom": "BLOOM"}[clave], v)
AUTOGUARDADO = 180.0     # segundos reales entre autoguardados del apocalipsis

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
                        mision=0, dif_campana=1, densidad=1, dif_ap=1, rivales=39)
        self.estado = "menu"
        self.tab = False
        self.partida = None
        self.entrada = Entrada()
        self.t_autoguardado = 0.0
        self.aviso, self.t_aviso = "", 0.0
        # perfiles
        self.sel_perfil = 0
        self.lista_perfiles = []
        self.texto_nombre = ""
        self.error_nombre = ""
        self.confirmacion = None       # dict(texto, si=callable, volver=estado)
        self.perfil_stats = None
        self.volver_stats = "menu"
        perfiles.migrar()
        p = perfiles.cargar(perfiles.leer_activo()) if perfiles.leer_activo() else None
        self._aplicar_perfil(p, preparar=False)
        if p is None:
            self.abrir_perfiles()
        self._preparar_menu()

    # ------------------------------------------------------------- perfiles
    def _aplicar_perfil(self, p, preparar=True):
        """Activa el perfil p (o ninguno) y carga su progreso y sus ajustes del menu."""
        perfiles.usar(p)
        c = self.cfg
        aj = dict(p.get("ajustes", {})) if p else {}
        claves_modo = [m[0] for m in MODOS]
        if aj.get("modo") in claves_modo:
            c["modo"] = aj["modo"]
        for k, lo, hi in (("militares", 1, MAX_MILITARES), ("narcos", 1, MAX_NARCOS), ("dificultad", 0, 2),
                          ("veh_mil", 0, MAX_VEHICULOS), ("veh_nar", 0, MAX_VEHICULOS),
                          ("densidad", 0, len(DENSIDADES) - 1), ("dif_ap", 0, len(DIFICULTADES_AP) - 1),
                          ("nivel", 0, 99)):
            if isinstance(aj.get(k), int):
                c[k] = max(lo, min(hi, aj[k]))
        if aj.get("rivales") in RIVALES:
            c["rivales"] = aj["rivales"]
        if aj.get("tickets") in TICKETS:
            c["tickets"] = aj["tickets"]
        if aj.get("rol") in ROLES_MENU:
            c["rol"] = aj["rol"]
        if aj.get("arsenal") in CLAVES_ARSENAL:
            c["arsenal"] = aj["arsenal"]
        if aj.get("arma") in ARMAS_JUGADOR:
            c["arma"] = aj["arma"]
        c["cabezones"] = bool(aj.get("cabezones", False))
        c["terror"] = bool(aj.get("terror", False))
        c["graficos"] = "clasico" if aj.get("graficos") == "clasico" else "detallado"
        for o in OPCIONES_GRAFICAS:
            if o[0] != "graficos":
                c[o[0]] = bool(aj.get(o[0], True))
            aplicar_grafico(o[0], grafico_activo(c, o[0]))
        # armeria: solo las ranuras cambiadas de cada arma (lo invalido se descarta)
        c["armeria"] = {}
        arm = aj.get("armeria")
        if isinstance(arm, dict):
            for k, v in arm.items():
                if k in armeria.COMPATIBLES and isinstance(v, dict):
                    d, fab = armeria.normalizar(k, v), armeria.defecto(k)
                    dif = {r: a for r, a in d.items() if a != fab[r]}
                    if dif:
                        c["armeria"][k] = dif
        armeria.ARMERIA = c["armeria"]
        c["progreso"] = cargar_progreso()
        c["dif_campana"] = c["progreso"].get("dificultad", 1)
        c["mision"] = min(c["progreso"]["desbloqueada"], len(MISIONES) - 1)
        c["perfil_nombre"] = p["nombre"] if p else ""
        self._resumen_guardado()
        if preparar:
            self._preparar_menu()

    def _preparar_menu(self):
        if self.cfg["modo"] == "campana":
            self.preparar(self.cfg["mision"])
        else:
            self.preparar(min(self.cfg.get("nivel", 0), len(self.niveles()) - 1))

    def _resumen_guardado(self):
        """Texto corto de la partida guardada de apocalipsis del perfil (para el menu)."""
        g = perfiles.apocalipsis_guardado()
        if not g:
            self.cfg["ap_guardado"] = None
            return
        r = int(g.get("reloj", 0)) % 86400
        self.cfg["ap_guardado"] = dict(dia=g.get("dia", 1), hora=f"{r // 3600:02d}:{(r % 3600) // 60:02d}",
                                       matados=g.get("matados", 0), fecha=g.get("fecha", ""),
                                       densidad=g.get("config", {}).get("densidad", 1),
                                       dif_ap=g.get("config", {}).get("dif_ap", 1))

    def abrir_perfiles(self):
        self.lista_perfiles = perfiles.listar()
        act = perfiles.ACTUAL["slug"] if perfiles.ACTUAL else ""
        self.sel_perfil = next((i for i, q in enumerate(self.lista_perfiles) if q["slug"] == act), 0)
        if not self.lista_perfiles:
            self.sel_perfil = 0
        self.estado = "perfiles"

    def abrir_estadisticas(self, perfil, volver):
        self.perfil_stats = perfil
        self.volver_stats = volver
        self.estado = "estadisticas"

    def pedir_confirmacion(self, texto, si, volver):
        self.confirmacion = dict(texto=texto, si=si, volver=volver)
        self.estado = "confirmar"

    def avisar(self, texto, t=2.5):
        self.aviso, self.t_aviso = texto, t

    def alternar_grafico(self, clave):
        o = next(o for o in OPCIONES_GRAFICAS if o[0] == clave)
        v = not grafico_activo(self.cfg, clave)
        self.cfg[clave] = ("detallado" if v else "clasico") if clave == "graficos" else v
        aplicar_grafico(clave, v)
        perfiles.guardar_ajustes(self.cfg)
        if self.estado != "graficos":      # en la pantalla de graficos el interruptor ya lo muestra
            self.avisar(o[4][0] if v else o[4][1])
        if o[5]:
            self._preparar_menu()

    # ------------------------------------------------------------- armeria
    def abrir_armeria(self):
        orden = armeria.ORDEN_ARMERIA
        self.arm_sel = orden.index(self.cfg["arma"]) if self.cfg.get("arma") in orden else 0
        self.arm_fila = 0
        self.estado = "armeria"
        self._vitrina()

    def _vitrina(self):
        """Pone en la escena del menu el arma elegida con sus accesorios (y su caja para encuadrarla)."""
        clave = armeria.ORDEN_ARMERIA[self.arm_sel]
        modelo = armeria.clave_modelo(clave, self.cfg["armeria"].get(clave))
        cache = getattr(self, "_cajas_vitrina", {})
        self._cajas_vitrina = cache
        if modelo not in cache:
            from juego.mallas_armas_mod import CONSTRUCTORES
            v = CONSTRUCTORES[clave](armeria.leer_modelo(modelo)[1]).resultado()
            z0, z1, y0, y1 = v[:, 2].min(), v[:, 2].max(), v[:, 1].min(), v[:, 1].max()
            cache[modelo] = (modelo, float(z0 + z1) / 2, float(y0 + y1) / 2, float(z1 - z0))
        self.partida.vitrina = cache[modelo]

    def _cambiar_accesorio(self, ranura, paso):
        clave = armeria.ORDEN_ARMERIA[self.arm_sel]
        lista = armeria.COMPATIBLES[clave][ranura]
        d = armeria.normalizar(clave, self.cfg["armeria"].get(clave))
        nuevo = lista[(lista.index(d[ranura]) + paso) % len(lista)]
        d[ranura] = nuevo
        fab = armeria.defecto(clave)
        dif = {r: a for r, a in d.items() if a != fab[r]}
        if dif:
            self.cfg["armeria"][clave] = dif
        else:
            self.cfg["armeria"].pop(clave, None)
        armeria.ARMERIA = self.cfg["armeria"]
        perfiles.guardar_ajustes(self.cfg)
        self.audio.reproducir("equipar", None, 0.5)
        self._vitrina()

    def _evento_armeria(self, ev):
        k = ev.key
        orden = armeria.ORDEN_ARMERIA
        clave = orden[self.arm_sel]
        ranuras = [r for r in armeria.RANURAS if r in armeria.COMPATIBLES[clave]]
        if k in (pygame.K_ESCAPE, pygame.K_TAB, pygame.K_BACKSPACE):
            self.estado = "menu"
            self.partida.vitrina = None
        elif k in (pygame.K_UP, pygame.K_w):
            self.arm_fila = (self.arm_fila - 1) % (len(ranuras) + 1)
        elif k in (pygame.K_DOWN, pygame.K_s):
            self.arm_fila = (self.arm_fila + 1) % (len(ranuras) + 1)
        elif k in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
            paso = -1 if k in (pygame.K_LEFT, pygame.K_a) else 1
            if self.arm_fila == 0:
                self.arm_sel = (self.arm_sel + paso) % len(orden)
                self.audio.reproducir("equipar", None, 0.4)
                self._vitrina()
            else:
                self._cambiar_accesorio(ranuras[self.arm_fila - 1], paso)
        elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            if clave in ARMAS_JUGADOR:
                self.cfg["arma"] = clave
                perfiles.guardar_ajustes(self.cfg)
                self.avisar("ARMA PRINCIPAL: " + armeria.ARMAS[clave].nombre.upper())
            else:
                self.avisar("La pistola va siempre como arma corta (también con sus accesorios)")
        elif k == pygame.K_r:
            if self.cfg["armeria"].pop(clave, None) is not None:
                armeria.ARMERIA = self.cfg["armeria"]
                perfiles.guardar_ajustes(self.cfg)
                self.avisar("CONFIGURACIÓN DE FÁBRICA")
                self._vitrina()
        return True

    def _evento_graficos(self, ev):
        k = ev.key
        n = len(OPCIONES_GRAFICAS)
        if k in (pygame.K_ESCAPE, pygame.K_F1, pygame.K_BACKSPACE):
            self.estado = "menu"
        elif k in (pygame.K_UP, pygame.K_w):
            self.sel_grafico = (self.sel_grafico - 1) % n
        elif k in (pygame.K_DOWN, pygame.K_s):
            self.sel_grafico = (self.sel_grafico + 1) % n
        elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_LEFT, pygame.K_RIGHT,
                   pygame.K_a, pygame.K_d):
            self.alternar_grafico(OPCIONES_GRAFICAS[self.sel_grafico][0])
        elif k in ATAJOS_GRAFICOS:
            self.alternar_grafico(ATAJOS_GRAFICOS[k])
            self.sel_grafico = next(i for i, o in enumerate(OPCIONES_GRAFICAS) if o[0] == ATAJOS_GRAFICOS[k])
        return True

    def guardar_apocalipsis(self, nota=True):
        pt = self.partida
        if pt is None or getattr(pt, "modo", "") != "apocalipsis" or not pt.puede_guardar() or not perfiles.ACTUAL:
            return False
        ok = perfiles.guardar_apocalipsis(pt.exportar())
        perfiles.registrar(pt, final=False)
        self.t_autoguardado = 0.0
        if ok and nota:
            pt.nota("Partida guardada.", 2.5)
        self._resumen_guardado()
        return ok

    def cerrar_partida(self):
        """Antes de descartar la partida en curso: guarda estadisticas (y el mundo, si es apocalipsis)."""
        pt = self.partida
        if pt is None or pt.preview or getattr(pt, "_registrada", False):
            return
        if getattr(pt, "modo", "") == "apocalipsis":
            vivo = pt.jugador.vivo and pt.estado not in ("derrota", "victoria") and pt.rescate_estado != "hecho"
            if vivo:
                pt.dormir = None
                if perfiles.ACTUAL:
                    perfiles.guardar_apocalipsis(pt.exportar())
                perfiles.registrar(pt, final=False)
                pt._registrada = True
            else:
                perfiles.registrar(pt, final=True)
                perfiles.guardar_apocalipsis(None)
            self._resumen_guardado()
            return
        perfiles.registrar(pt, final=True)

    def config_partida(self):
        d = self._config_base()
        d["cabezones"] = bool(self.cfg.get("cabezones", False))
        d["terror"] = bool(self.cfg.get("terror", False))
        return d

    def _config_base(self):
        c = self.cfg
        if c["modo"] == "apocalipsis":
            return dict(militares=1, narcos=0, dificultad=1, rol="fusilero", modo="apocalipsis", tickets=0,
                        veh_mil=0, veh_nar=0, arsenal="estandar", arma="", densidad=c["densidad"],
                        dif_ap=c["dif_ap"])
        if c["modo"] == "royale":
            return dict(militares=1, narcos=c["rivales"], dificultad=c["dificultad"], rol="fusilero", modo="royale",
                        tickets=0, veh_mil=0, veh_nar=0, arsenal="estandar", arma="", rivales=c["rivales"])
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
        if self.cfg["modo"] == "royale":
            return MAPAS_ROYALE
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
        if c["modo"] == "royale" and nombre not in ("Modo", "Escenario"):
            if nombre == "Narcos":
                i = RIVALES.index(c["rivales"]) if c["rivales"] in RIVALES else 0
                c["rivales"] = RIVALES[(i + (1 if paso > 0 else -1)) % len(RIVALES)]
            elif nombre == "Dificultad":
                c["dificultad"] = (c["dificultad"] + (1 if paso > 0 else -1)) % 3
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
            especiales = ("zombies", "campana", "apocalipsis", "royale")
            cambia_lista = antes in especiales or c["modo"] in especiales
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
        self.cerrar_partida()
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
            self.render.cargar_malla(self.partida.malla, getattr(self.partida, "instancias", None))
            self.audio.ambiente(self.partida.nivel.sonido, 0.25)
            return
        lista = self.niveles()
        clase = PartidaZombies if self.cfg["modo"] == "zombies" else Partida
        if self.cfg["modo"] == "apocalipsis":
            clase = PartidaApocalipsis
            i = 0
            self.sel = 0
        if self.cfg["modo"] == "royale":
            clase = PartidaRoyale
            i = i % len(lista)
            self.sel = i
            self.cfg["nivel"] = i
        if reiniciar_cuentas and self.cfg["modo"] == "zombies":
            self.cfg["militares"] = 1
        elif reiniciar_cuentas and self.cfg["modo"] not in ("apocalipsis", "royale"):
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
        self.render.cargar_malla(self.partida.malla, getattr(self.partida, "instancias", None))
        self.audio.ambiente(self.partida.nivel.sonido, 0.25)

    def capturar_raton(self, si):
        pygame.event.set_grab(si)
        pygame.mouse.set_visible(not si)
        pygame.mouse.get_rel()

    def iniciar(self, briefing=True, continuar=False):
        perfiles.guardar_ajustes(self.cfg)
        guardado = perfiles.apocalipsis_guardado() if (continuar and self.cfg["modo"] == "apocalipsis") else None
        if guardado:
            self.cfg["densidad"] = int(guardado.get("config", {}).get("densidad", self.cfg["densidad"]))
            self.cfg["dif_ap"] = int(guardado.get("config", {}).get("dif_ap", self.cfg["dif_ap"]))
        if not self.partida.preview or self.partida.config != self.config_partida():
            self.preparar(self.sel)
        if self.cfg["modo"] == "campana" and briefing:
            self.estado = "briefing"
            self.t_brief = 0.0
            return
        self.partida.comenzar()
        if guardado:
            self.pantalla_carga("Cargando partida guardada...")
            self.partida.importar(guardado)
            perfiles.marcar_base(self.partida)
        self.t_autoguardado = 0.0
        self.estado = "jugando"
        self.capturar_raton(True)

    def ir_menu(self):
        self.cerrar_partida()
        self.cfg["progreso"] = cargar_progreso()
        self.audio.detener()
        self.capturar_raton(False)
        self.estado = "menu"
        self.preparar(self.sel)

    # ------------------------------------------------------------- eventos
    def evento(self, ev):
        e = self.entrada
        if ev.type == pygame.TEXTINPUT and self.estado == "nuevo_perfil":
            for ch in ev.text:
                if (ch.isalnum() or ch in " -_.") and len(self.texto_nombre) < perfiles.MAX_NOMBRE:
                    self.texto_nombre += ch
            self.error_nombre = ""
            return True
        if ev.type == pygame.KEYDOWN and self.estado in ("perfiles", "nuevo_perfil", "estadisticas", "confirmar"):
            return self._evento_perfiles(ev)
        if ev.type == pygame.KEYDOWN and self.estado == "armeria":
            return self._evento_armeria(ev)
        if ev.type == pygame.KEYDOWN and self.estado == "graficos":
            return self._evento_graficos(ev)
        if ev.type == pygame.KEYDOWN:
            k = ev.key
            if self.estado == "menu":
                if k == pygame.K_F2:
                    self.abrir_perfiles()
                    return True
                if k == pygame.K_F4:
                    self.cfg["terror"] = not self.cfg.get("terror", False)
                    perfiles.guardar_ajustes(self.cfg)
                    self.audio.reproducir("terror_metal" if self.cfg["terror"] else "vacio", None, 0.8)
                    self.avisar("MODO TERROR ACTIVADO" if self.cfg["terror"] else "Modo terror desactivado")
                    self._preparar_menu()
                    return True
                if k == pygame.K_TAB:
                    self.abrir_armeria()
                    return True
                if k == pygame.K_F1:
                    self.sel_grafico = getattr(self, "sel_grafico", 0)
                    self.estado = "graficos"
                    return True
                if k in ATAJOS_GRAFICOS:
                    self.alternar_grafico(ATAJOS_GRAFICOS[k])
                    return True
                if k == pygame.K_F3 and perfiles.ACTUAL:
                    self.abrir_estadisticas(perfiles.ACTUAL, "menu")
                    return True
                if k == pygame.K_DELETE and self.cfg["modo"] == "apocalipsis" and self.cfg.get("ap_guardado"):
                    def nueva():
                        perfiles.guardar_apocalipsis(None)
                        self._resumen_guardado()
                        self.estado = "menu"
                        self.iniciar()
                    self.pedir_confirmacion("¿Abandonar tu partida guardada y empezar una nueva?", nueva, "menu")
                    return True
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
                    elif self.cfg["modo"] in ("apocalipsis", "royale"):
                        while self.fila not in (0, 1, 3, 9):
                            self.fila = (self.fila + d) % len(FILAS_MENU)
                elif k in (pygame.K_LEFT, pygame.K_a):
                    self.cambiar(-paso)
                elif k in (pygame.K_RIGHT, pygame.K_d):
                    self.cambiar(paso)
                elif self.cfg["modo"] != "campana" and pygame.K_1 <= k <= pygame.K_9 and k - pygame.K_1 < len(self.niveles()):
                    self.preparar(k - pygame.K_1, reiniciar_cuentas=True)
                elif k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                    self.iniciar(continuar=bool(self.cfg["modo"] == "apocalipsis" and self.cfg.get("ap_guardado")))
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
                apoc = self.cfg["modo"] == "apocalipsis"
                if k == pygame.K_ESCAPE:
                    self.estado = "jugando"
                    self.capturar_raton(True)
                elif apoc and k == pygame.K_g:
                    if not perfiles.ACTUAL:
                        self.avisar("Sin perfil: crea uno en el menú (F2) para poder guardar.", 3.0)
                    elif self.guardar_apocalipsis(nota=False):
                        self.avisar("Partida guardada.")
                    else:
                        self.avisar("No se puede guardar ahora.")
                elif apoc and k == pygame.K_r:
                    pass        # en el apocalipsis no se reinicia desde la pausa (se perderia la partida)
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

    def _evento_perfiles(self, ev):
        k = ev.key
        est = self.estado
        if est == "confirmar":
            c = self.confirmacion
            if k == pygame.K_s:
                self.estado = c["volver"]
                c["si"]()
            elif k in (pygame.K_n, pygame.K_ESCAPE):
                self.estado = c["volver"]
            return True
        if est == "estadisticas":
            if k in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_F3, pygame.K_t, pygame.K_SPACE):
                self.estado = self.volver_stats
            return True
        if est == "nuevo_perfil":
            if k == pygame.K_ESCAPE:
                self.estado = "perfiles"
            elif k == pygame.K_BACKSPACE:
                self.texto_nombre = self.texto_nombre[:-1]
                self.error_nombre = ""
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER):
                err = perfiles.nombre_valido(self.texto_nombre)
                if err:
                    self.error_nombre = err
                    self.audio.reproducir("vacio", None, 0.5)
                else:
                    p = perfiles.crear(self.texto_nombre)
                    self._aplicar_perfil(p)
                    self.estado = "menu"
                    self.avisar(f"Perfil «{p['nombre']}» creado.")
            return True
        # lista de perfiles (la ultima fila es "nuevo perfil")
        n = len(self.lista_perfiles) + 1
        sel = self.lista_perfiles[self.sel_perfil] if self.sel_perfil < len(self.lista_perfiles) else None
        if k in (pygame.K_UP, pygame.K_w):
            self.sel_perfil = (self.sel_perfil - 1) % n
        elif k in (pygame.K_DOWN, pygame.K_s):
            self.sel_perfil = (self.sel_perfil + 1) % n
        elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            if sel is None:
                self.texto_nombre, self.error_nombre = "", ""
                self.estado = "nuevo_perfil"
            else:
                if not perfiles.ACTUAL or perfiles.ACTUAL["slug"] != sel["slug"]:
                    self._aplicar_perfil(perfiles.cargar(sel["slug"]) or sel)
                    self.avisar(f"Jugando como «{sel['nombre']}».")
                self.estado = "menu"
        elif k in (pygame.K_t, pygame.K_F3) and sel is not None:
            self.abrir_estadisticas(sel, "perfiles")
        elif k in (pygame.K_DELETE, pygame.K_BACKSPACE) and sel is not None:
            def borrar(slug=sel["slug"]):
                era_activo = perfiles.ACTUAL is not None and perfiles.ACTUAL["slug"] == slug
                perfiles.borrar(slug)
                if era_activo:
                    self._aplicar_perfil(None)
                self.abrir_perfiles()
            self.pedir_confirmacion(f"¿Borrar el perfil «{sel['nombre']}» con todo su progreso y estadísticas?",
                                    borrar, "perfiles")
        elif k == pygame.K_ESCAPE:
            if perfiles.ACTUAL:
                self.estado = "menu"
            else:
                return False
        return True

    def al_salir(self):
        """Se llama al cerrar el juego: no se pierde nada de la partida en curso."""
        self.cerrar_partida()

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
            if getattr(pt, "modo", "") == "apocalipsis":
                self.t_autoguardado += dt
                if (self.t_autoguardado >= AUTOGUARDADO or getattr(pt, "pedir_guardado", False)) \
                        and pt.puede_guardar() and perfiles.ACTUAL:
                    pt.pedir_guardado = False
                    self.guardar_apocalipsis()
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
                perfiles.registrar(pt, final=True)
                if getattr(pt, "modo", "") == "apocalipsis":
                    perfiles.guardar_apocalipsis(None)
                    self._resumen_guardado()
        elif self.estado in ESTADOS_MENU:
            pt.actualizar(dt)
            self.t_brief = getattr(self, "t_brief", 0.0) + dt
        elif self.estado == "fin":
            pt.actualizar(dt)
        self.t_aviso = max(0.0, self.t_aviso - dt)
        e.pulsadas.clear()
        e.clic_izq = False
        e.rueda = 0

    def dibujar(self):
        pt = self.partida
        menu = self.estado in ESTADOS_MENU
        self.render.dibujar(pt.escena(ANCHO, ALTO, orbita=menu))
        self.render.post(self.render.ctx.screen, pt.post_params(menu))
        if self.estado in ("perfiles", "nuevo_perfil", "estadisticas", "confirmar"):
            self.hud.limpiar()
            if self.estado == "perfiles" or (self.estado == "confirmar" and self.confirmacion["volver"] == "perfiles"):
                self.hud.perfiles(self.lista_perfiles, self.sel_perfil, perfiles.ACTUAL, pt.tiempo)
            elif self.estado == "nuevo_perfil":
                self.hud.nuevo_perfil(self.texto_nombre, self.error_nombre, pt.tiempo)
            elif self.estado == "estadisticas":
                self.hud.estadisticas(self.perfil_stats)
            else:
                self.hud.menu(self.cfg, self.fila, pt.tiempo)
            if self.estado == "confirmar":
                self.hud.confirmar(self.confirmacion["texto"])
        elif self.estado == "briefing":
            self.hud.briefing(pt.m, pt.idx, self.cfg["dif_campana"], pt.tiempo)
        elif self.estado == "armeria":
            self.hud.limpiar()
            orden = armeria.ORDEN_ARMERIA
            lista = [(k, armeria.ARMAS[k].nombre, armeria.CATEGORIA[k], k in armeria.NUEVAS) for k in orden]
            clave = orden[self.arm_sel]
            self.hud.armeria(lista, self.arm_sel, self.arm_fila,
                             armeria.datos_pantalla(clave, self.cfg["armeria"].get(clave)), self.cfg.get("arma"),
                             pt.tiempo)
        elif menu:
            self.hud.menu(self.cfg, self.fila, pt.tiempo)
            if self.estado == "graficos":
                self.hud.graficos([(o[1], o[2], o[3], grafico_activo(self.cfg, o[0])) for o in OPCIONES_GRAFICAS],
                                  self.sel_grafico)
        else:
            self.hud.partida(pt, self.tab and self.estado == "jugando")
            if self.estado == "pausa":
                self.hud.pausa(self.cfg["modo"], bool(perfiles.ACTUAL))
            elif self.estado == "fin":
                self.hud.fin(pt)
        if self.t_aviso > 0:
            self.hud.aviso(self.aviso)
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
                app.al_salir()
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
