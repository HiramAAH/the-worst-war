"""HUD estilo camara corporal y menus, dibujados con pygame sobre una superficie transparente."""
import math

import pygame

from .config import COLOR_EQUIPO, MILITARES, NARCOS

BLANCO = (235, 235, 228)
GRIS = (190, 190, 182)
ROJO = (225, 60, 50)
AMARILLO = (240, 205, 90)

INFO_NIVELES = [
    ("Asalto a casa de seguridad", "Noche · barrio residencial · combate cuarto por cuarto"),
    ("Asalto en la sierra", "Atardecer · campamento y laboratorio en el monte"),
    ("Emboscada en la ciudad", "Anochecer · convoy atrapado en plena avenida"),
]

CONTROLES = [
    ("WASD", "mover"), ("Ratón", "apuntar / clic disparar"), ("Clic der.", "apuntar con mira"),
    ("Shift", "correr"), ("C / Ctrl", "agacharse"), ("1-5 / rueda", "armas"), ("R", "recargar"),
    ("G", "granada de fragmentación"), ("T", "granada de gas"), ("F", "gritar / pedir médico"),
    ("E", "arrestar · mantén: reanimar"), ("B", "vendarte (hemorragia)"), ("X", "mortero (comandante)"),
    ("Q", "orden: avanzar / seguirme"), ("L", "linterna"), ("V", "1ª / 3ª persona"),
    ("E (cerca)", "subir / bajar de vehículo"), ("F (en vehículo)", "cambiar asiento"),
    ("Tab", "marcador y mapa"), ("Esc", "pausa"),
]
CONTROLES_BR = [
    ("WASD", "mover / planear"), ("Espacio / E", "saltar del avión"), ("Espacio", "abrir paracaídas"),
    ("Ratón", "apuntar / clic disparar"), ("Clic der.", "apuntar con mira"), ("Shift", "correr"),
    ("C / Ctrl", "agacharse"), ("1-3 / rueda", "armas"), ("R", "recargar"), ("E", "tomar del suelo"),
    ("H", "botiquín"), ("B", "vendarte"), ("G", "granada"), ("E (cerca)", "subir / bajar de vehículo"),
    ("V", "1ª / 3ª persona"), ("L", "linterna"), ("Tab", "jugadores y mapa"), ("Esc", "pausa"),
]

CONTROLES_AP = [
    ("WASD", "mover"), ("Shift", "correr"), ("C / Ctrl", "agacharse (sigilo)"), ("Clic izq.", "golpear / disparar"),
    ("Clic der.", "empujar / apuntar"), ("1-6 / rueda", "cambiar de arma"), ("R", "recargar"),
    ("Mantén E", "registrar muebles, usar"), ("E", "coche, dormir, tomar"), ("I", "mochila"),
    ("H", "comer"), ("J", "beber"), ("K", "medicina"), ("B", "vendarse"), ("L", "linterna"),
    ("V", "1ª / 3ª persona"), ("Esc", "pausa"),
]

FILAS_MENU = ["Escenario", "Modo", "Militares", "Narcos", "Tickets", "Vehículos militares", "Vehículos narcos",
              "Arsenal", "Tu arma", "Dificultad", "Tu rol"]
MODOS = [("conquista", "Conquista"), ("escaramuza", "Escaramuza"), ("zombies", "Zombis"), ("campana", "Campaña"),
         ("apocalipsis", "Apocalipsis"), ("royale", "Battle royale")]

# contorno simplificado de Mexico (longitud, latitud) para el mapa de la campana
MEXICO = [(-117.1, 32.5), (-114.7, 32.7), (-111.0, 31.3), (-108.2, 31.3), (-108.2, 31.8), (-106.5, 31.8),
          (-104.9, 30.6), (-104.4, 29.6), (-103.2, 29.0), (-102.4, 29.8), (-101.4, 29.8), (-100.5, 28.3),
          (-99.5, 27.5), (-99.1, 26.4), (-97.5, 25.9), (-97.2, 25.0), (-97.7, 22.3), (-97.2, 20.6), (-96.1, 19.2),
          (-94.4, 18.1), (-92.6, 18.6), (-91.4, 18.9), (-90.4, 19.9), (-90.3, 21.0), (-89.6, 21.3), (-87.5, 21.5),
          (-86.8, 21.2), (-87.4, 20.2), (-87.6, 19.0), (-88.3, 18.5), (-89.1, 17.8), (-91.0, 17.8), (-91.0, 17.25),
          (-91.4, 17.25), (-90.4, 16.1), (-91.7, 16.07), (-92.2, 15.0), (-92.2, 14.5), (-93.8, 16.0), (-94.8, 16.2),
          (-96.5, 15.7), (-98.5, 16.3), (-99.9, 16.8), (-101.6, 17.6), (-103.5, 18.3), (-104.3, 19.1), (-105.5, 20.5),
          (-105.3, 21.5), (-105.7, 22.5), (-106.4, 23.2), (-107.4, 24.6), (-108.9, 25.6), (-109.4, 26.7), (-110.9, 27.9),
          (-112.2, 29.4), (-112.8, 30.6), (-114.6, 31.7), (-114.5, 30.0), (-113.2, 28.8), (-112.3, 27.2),
          (-111.3, 25.8), (-110.3, 24.2), (-109.4, 23.0), (-110.0, 22.9), (-110.9, 24.5), (-112.1, 24.8),
          (-112.3, 26.0), (-114.2, 27.7), (-114.1, 28.6), (-115.7, 29.9), (-116.6, 31.6)]
COLOR_ACTO = [(230, 200, 120), (120, 200, 110), (240, 150, 70), (220, 90, 80), (150, 160, 240)]


def envolver(txt, f, ancho):
    lineas = []
    for parrafo in txt.split("\n"):
        actual = ""
        for palabra in parrafo.split(" "):
            prueba = (actual + " " + palabra).strip()
            if f.size(prueba)[0] > ancho and actual:
                lineas.append(actual)
                actual = palabra
            else:
                actual = prueba
        lineas.append(actual)
    return lineas
TICKETS = [0, 100, 150, 200, 300, 400, 600, 800, 1000]
DIFICULTADES = ["Fácil", "Normal", "Difícil"]
ROLES_MENU = ["fusilero", "medico", "granadero", "comandante"]
NOMBRES_ROL = {"fusilero": "Fusilero", "medico": "Médico", "granadero": "Granadero", "comandante": "Comandante"}
DESC_ROL = {
    "fusilero": "Arma principal según el arsenal + 3 de apoyo y pistola. 2 frag, 1 gas.",
    "medico": "Reanima derribados y cura heridos (mantén E). Botiquín: clic para curarte.",
    "granadero": "Lanzagranadas 40 mm (arma 2), 4 granadas de fragmentación.",
    "comandante": "Radio: clic o X pide 5 morteros donde apuntas. Mejora la puntería cercana.",
}

_FUENTES = {}


def fuente(tam, negrita=False):
    clave = (tam, negrita)
    if clave not in _FUENTES:
        _FUENTES[clave] = pygame.font.SysFont("consolas,couriernew", tam, bold=negrita)
    return _FUENTES[clave]


class Hud:
    def __init__(self, ancho, alto):
        self.w, self.h = ancho, alto
        self.sup = pygame.Surface((ancho, alto), pygame.SRCALPHA)

    def limpiar(self):
        self.sup.fill((0, 0, 0, 0))

    def texto(self, txt, tam, pos, color=BLANCO, ancla="topleft", negrita=False):
        f = fuente(tam, negrita)
        img = f.render(txt, True, color)
        r = img.get_rect(**{ancla: (int(pos[0]), int(pos[1]))})
        sombra = f.render(txt, True, (0, 0, 0))
        self.sup.blit(sombra, r.move(2, 2))
        self.sup.blit(img, r)
        return r

    def panel(self, rect, alfa=160):
        s = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
        s.fill((0, 0, 0, alfa))
        self.sup.blit(s, (rect[0], rect[1]))

    # ------------------------------------------------------------- partida
    def partida(self, pt, tab=False):
        self.limpiar()
        W, H = self.w, self.h
        j = pt.jugador
        n = pt.nivel
        self._lente(pt)
        if j.vivo and pt.estado == "jugando" and not pt.tercera and not j.derribado:
            self._mira_optica(pt, j)
        if pt.estado == "jugando" and j.vivo:
            self._marcadores(pt, j)
        # overlay de la camara
        total = n.hora[0] * 3600 + n.hora[1] * 60 + n.hora[2] + int(pt.t_partida)
        if pt.modo == "apocalipsis":
            total = int(pt.reloj)
        sello = f"{getattr(pt, 'fecha_iso', '2026-12-04')}  {total // 3600 % 24:02d}:{total // 60 % 60:02d}:{total % 60:02d}"
        if int(pt.tiempo * 1.5) % 2 == 0:
            pygame.draw.circle(self.sup, (220, 30, 30), (W - 262, 31), 7)
        self.texto("REC", 20, (W - 250, 20), negrita=True)
        idx = pt.militares.index(j) + 1 if j in pt.militares else 0
        self.texto(f"FT-07  CAM {idx:02d}", 18, (W - 20, 20), ancla="topright")
        self.texto(sello, 18, (W - 20, 44), ancla="topright")
        self.texto(n.gps, 14, (W - 20, 68), GRIS, "topright")

        if pt.modo == "royale":
            self.texto("ÚLTIMO EN PIE", 20, (20, 18), negrita=True)
            self.texto(n.nombre.upper(), 14, (20, 43), GRIS)
        elif pt.modo == "apocalipsis":
            self.texto("SOBREVIVIENTE", 20, (20, 18), negrita=True)
            self.texto(n.nombre.upper(), 14, (20, 43), GRIS)
        elif pt.modo == "campana":
            from .campana import RANGOS
            unidad = "MURCIÉLAGOS · FUERZAS ESPECIALES" if pt.tier >= 4 else "EJÉRCITO MEXICANO · INFANTERÍA"
            self.texto(f"{RANGOS[pt.tier]} Mateo Santiago".upper(), 20, (20, 18), negrita=True)
            self.texto(unidad, 14, (20, 43), GRIS)
        else:
            self.texto(j.nombre.upper(), 20, (20, 18), negrita=True)
            self.texto(f"{pt.nombre_rol(j).upper()} · FUERZA DE TAREA CONJUNTA", 14, (20, 43), GRIS)
        mil = sum(m.activo for m in pt.militares)
        der = sum(m.vivo and m.derribado for m in pt.militares)
        nar = sum(x.activo for x in pt.narcos)
        rend = sum(x.vivo and (x.rendido or x.derribado) for x in pt.narcos)
        extra_m = f"  ·  derribados {der}" if der else ""
        tm = pt.tam[MILITARES] if pt.conq.activo else len(pt.militares)
        tn = pt.tam[NARCOS] if pt.conq.activo else len(pt.narcos)
        if pt.modo == "zombies":
            self._zombies(pt, j)
        elif pt.modo == "apocalipsis":
            self._apocalipsis(pt, j)
        elif pt.modo == "royale":
            self._royale(pt, j)
        elif pt.modo == "campana":
            self._campana(pt, j)
        else:
            self.texto(f"MILITARES {mil}/{tm}{extra_m}", 16, (20, 68), COLOR_EQUIPO[MILITARES])
            extra = f"  ·  fuera de combate {rend}" if rend else ""
            self.texto(f"NARCOS {nar}/{tn}{extra}", 16, (20, 88), COLOR_EQUIPO[NARCOS])
        if pt.conq.activo:
            self._barra_conquista(pt, j)
        if pt.estado != "despliegue" and getattr(j, "br", "") != "avion":
            self.mapa(pt, (W - 190, 92, 170, 170), jugador=j)

        # registro de bajas
        y = 272
        for atac, vict, ca, cv, det, _t in pt.feed:
            f = fuente(15)
            partes = [(atac, ca), ("  »  " if atac else "", GRIS), (vict, cv), (f"  [{det}]" if det else "", GRIS)]
            ancho = sum(f.size(p)[0] for p, _ in partes)
            x = W - 20 - ancho
            for p, col in partes:
                if p:
                    r = self.texto(p, 15, (x, y), col)
                    x = r.right
            y += 20

        if j.vivo and pt.estado == "jugando" and getattr(j, "br", "") != "avion":
            if j.derribado:
                self._derribado(pt, j)
            else:
                self._estado_jugador(pt, j)
                if j.vehiculo is not None:
                    self._vehiculo(pt, j)

        # subtitulos
        for i, (nombre, txt, eq, _t) in enumerate(pt.subs[-3:]):
            col = eq if isinstance(eq, tuple) else COLOR_EQUIPO[eq]
            self.texto(f"{nombre}: {txt}", 18, (W / 2, H - 150 + i * 24), col, "center")
        if pt.prompt:
            self.texto(pt.prompt, 20, (W / 2, H / 2 + 70), AMARILLO, "center", True)
        if pt.t_mensaje > 0:
            self.texto(pt.mensaje, 30, (W / 2, H * (0.33 if pt.modo == "campana" else 0.24)), BLANCO, "center", True)
        if pt.estado == "caido":
            if pt.t_estado > 1.0:
                self.texto("SEÑAL PERDIDA", 44, (W / 2, H / 2 - 20), ROJO, "center", True)
                sub = "esperando despliegue..." if pt.conq.activo else "buscando la siguiente cámara de la unidad..."
                if pt.modo == "royale":
                    sub = f"puesto #{pt.puesto or '?'} de {pt.total_br}"
                self.texto(sub, 18, (W / 2, H / 2 + 25), GRIS, "center")
        if pt.estado == "despliegue":
            self._despliegue(pt)
        if tab:
            self.marcador(pt)

    # ------------------------------------------------------------- battle royale
    def _royale(self, pt, j):
        W, H = self.w, self.h
        vivos = pt.vivos()
        self.texto(f"VIVOS {vivos}", 22, (20, 66), BLANCO, negrita=True)
        self.texto(f"BAJAS {getattr(j, 'br_bajas', 0)}", 16, (150, 70), AMARILLO)
        z = pt.zona
        t = max(0, int(z["t"]))
        if z["estado"] == "espera":
            txt, col = f"FASE {z['fase'] + 1} · LA ZONA SE CIERRA EN {t // 60}:{t % 60:02d}", GRIS
        elif z["estado"] == "cierre":
            txt, col = f"FASE {z['fase'] + 1} · ZONA CERRÁNDOSE {t // 60}:{t % 60:02d}", (120, 170, 255)
        else:
            txt, col = "ZONA FINAL", (120, 170, 255)
        self.texto(txt, 15, (20, 96), col)
        if pt.fuera_zona > 0 and j.vivo:
            # vineta azul y aviso
            borde = getattr(self, "_vineta_zona", None)
            if borde is None or borde.get_size() != (W, H):
                borde = pygame.Surface((W, H), pygame.SRCALPHA)
                for i in range(40):
                    alfa = int(120 * (1 - i / 40) ** 2)
                    pygame.draw.rect(borde, (40, 90, 255, alfa), (i * 4, i * 4, W - i * 8, H - i * 8), 4)
                self._vineta_zona = borde
            self.sup.blit(borde, (0, 0))
            if int(pt.tiempo * 3) % 2 == 0:
                d = math.hypot(j.x - z["cx"], j.z - z["cz"]) - z["r"]
                self.texto(f"FUERA DE LA ZONA · −{z['dps']:.0f}/s · {int(d)} m", 24, (W / 2, 120),
                           (120, 170, 255), "center", True)
        if getattr(j, "br", "") == "avion" and pt.estado == "jugando":
            self.mapa(pt, (20, 130, 420, 420), jugador=j)
            self.texto("Elige dónde caer: la línea amarilla es la ruta del avión", 15, (230, 560), BLANCO, "midtop")
            quedan = sum(1 for s in pt.pasajeros if not s.es_jugador)
            self.texto(f"{quedan} rivales siguen a bordo", 14, (230, 582), GRIS, "midtop")
        elif getattr(j, "br", "") == "caida":
            alt = j.y - pt.fis.altura(j.x, j.z)
            self.texto(f"ALTURA {int(alt)} m", 22, (W / 2, H - 200), BLANCO, "center", True)
        nb = getattr(pt, "notas_br", None)
        if nb:
            self.texto(nb[0], 17, (W / 2, H / 2 + 100), (150, 220, 130), "center", True)

    # ------------------------------------------------------------- apocalipsis
    def _barra_ap(self, x, y, w, val, col, etq):
        self.panel((x, y, w, 10), 150)
        pygame.draw.rect(self.sup, col, (x + 1, y + 1, int((w - 2) * max(0.0, min(1.0, val / 100))), 8))
        self.texto(etq, 12, (x + w + 6, y - 3), GRIS)

    def _apocalipsis(self, pt, j):
        from .apocalipsis import CALIBRE, NOMBRE_ITEM, reloj_texto
        W, H = self.w, self.h
        noche = pt.es_noche()
        self.texto(f"DÍA {pt.dia}  ·  {reloj_texto(pt)}" + ("  ·  NOCHE" if noche else ""), 17, (20, 66),
                   (150, 170, 230) if noche else AMARILLO, negrita=True)
        aqui = None
        for lg in pt.lugares:
            if lg.get("tipo") != "casa" and math.hypot(lg["x"] - j.x, lg["z"] - j.z) < lg.get("radio", 10):
                aqui = lg.get("nombre")
                break
        self.texto(aqui or "", 14, (20, 88), (200, 200, 190))
        self.texto(f"Zombis abatidos: {pt.matados}", 14, (20, 106), GRIS)
        if pt.calaveritas:
            self.texto(f"Calaveritas: {pt.calaveritas}/5", 14, (20, 124), (240, 140, 220))
        # necesidades
        x, y = 20, H - 170
        cols = [(pt.hambre, (220, 160, 60), "Hambre [H comer]"), (pt.sed, (90, 160, 240), "Sed [J beber]"),
                (pt.energia, (180, 140, 220), "Energía"), (pt.resistencia, (120, 210, 120), "Resistencia")]
        for i, (v, col, etq) in enumerate(cols):
            c2 = col if v > 25 or int(pt.tiempo * 3) % 2 else ROJO
            self._barra_ap(x, y + i * 16, 150, v, c2, etq)
        estados = []
        if pt.infeccion is not None and pt.infeccion.get("sintomas"):
            estados.append(("FIEBRE", ROJO))
        if j.sangrado > 0:
            estados.append(("SANGRANDO [B]", ROJO))
        if pt.energia < 15:
            estados.append(("EXHAUSTO", (180, 140, 220)))
        if pt.hambre < 15:
            estados.append(("HAMBRIENTO", (220, 160, 60)))
        if pt.sed < 15:
            estados.append(("DESHIDRATADO", (90, 160, 240)))
        for i, (t, col) in enumerate(estados):
            self.texto(t, 14, (20 + i * 130, H - 192), col, negrita=True)
        if pt.rescate_estado == "llamado":
            hrs = pt.t_rescate * 60 / 3600
            self.texto(f"RESCATE EN {int(hrs):02d}:{int((hrs % 1) * 60):02d} h", 16, (W / 2, 40), (150, 220, 150),
                       "center", True)
        elif pt.rescate_estado in ("llegando", "aterrizado"):
            self.texto(f"¡SUBE AL HELICÓPTERO! {int(max(0, pt.t_rescate))} s", 20, (W / 2, 40), (150, 220, 150),
                       "center", True)
        for pos, etq in pt.marcas:
            p = pt.proyectar(pos, W, H)
            if p is None:
                continue
            xx, yy = int(min(max(p[0], 30), W - 30)), int(min(max(p[1], 40), H - 60))
            pygame.draw.polygon(self.sup, (150, 220, 150), [(xx, yy - 8), (xx + 8, yy), (xx, yy + 8), (xx - 8, yy)], 2)
            self.texto(f"{etq} {int(math.hypot(pos[0] - j.x, pos[2] - j.z))} m", 13, (xx, yy + 12), (150, 220, 150),
                       "midtop")
        # notas de saqueo
        for i, (txt, t) in enumerate(pt.notas[-5:]):
            a = min(1.0, t)
            col = tuple(int(c * (0.4 + 0.6 * a)) for c in (235, 230, 210))
            self.texto(txt, 15, (20, 150 + i * 20), col)
        if pt.dormir is not None:
            self.texto("Durmiendo...", 30, (W / 2, H / 2), (200, 200, 220), "center", True)
        if pt.inventario_abierto:
            self.panel((W / 2 - 300, 120, 600, 400), 200)
            self.texto("MOCHILA", 22, (W / 2, 132), AMARILLO, "midtop", True)
            yy = 172
            for k, v in pt.inv.items():
                self.texto(f"{NOMBRE_ITEM.get(k, k)}", 16, (W / 2 - 280, yy), BLANCO)
                self.texto(str(v), 16, (W / 2 - 40, yy), AMARILLO, "topright")
                yy += 22
            self.texto("Vendas", 16, (W / 2 - 280, yy), BLANCO)
            self.texto(str(j.vendas), 16, (W / 2 - 40, yy), AMARILLO, "topright")
            yy = 172
            self.texto("MUNICIÓN", 15, (W / 2 + 10, yy), GRIS, negrita=True)
            yy += 22
            for cal, n in sorted(pt.mun.items()):
                self.texto(f"{cal}: {n}", 15, (W / 2 + 10, yy), BLANCO)
                yy += 20
            yy += 10
            self.texto("ARMAS", 15, (W / 2 + 10, yy), GRIS, negrita=True)
            yy += 22
            for i, a in enumerate(j.armas):
                extra = ""
                if a.tipo.herramienta == "melee":
                    extra = f"  {int(100 * a.cargador / max(1, a.tipo.cargador))}%" if a.tipo.cargador < 9000 else ""
                elif CALIBRE.get(a.tipo.clave):
                    extra = f"  ({CALIBRE[a.tipo.clave]})"
                self.texto(f"{i + 1}. {a.tipo.nombre}{extra}", 15, (W / 2 + 10, yy), AMARILLO if a is j.arma else BLANCO)
                yy += 20
            self.texto("H comer · J beber · K medicina · B vendar · clic der. empujar · I cerrar", 14,
                       (W / 2, 500), GRIS, "midtop")

    def _menu_apocalipsis(self, cfg, fila, tiempo):
        from .apocalipsis import DENSIDADES, DIFICULTADES_AP
        W, H = self.w, self.h
        self.panel((0, 0, 600, H), 160)
        self.texto("THE WORST WAR", 50, (40, 26), (230, 70, 55), negrita=True)
        self.texto("Apocalipsis: mundo abierto. Saquea, sobrevive, y si puedes, escapa.", 14, (42, 86), GRIS)
        filas = [(0, "Mapa", cfg.get("nombre_nivel", "San Judas del Valle")), (1, "Modo", "Apocalipsis"),
                 (3, "Zombis", DENSIDADES[cfg.get("densidad", 1)][0]),
                 (9, "Dificultad", DIFICULTADES_AP[cfg.get("dif_ap", 1)][0])]
        for k, (fi, etq, val) in enumerate(filas):
            y = 120 + k * 36
            act = fi == fila
            if act:
                self.panel((30, y - 6, 540, 33), 130)
                pygame.draw.rect(self.sup, (230, 70, 55), (30, y - 6, 4, 33))
            self.texto(etq, 17, (48, y), BLANCO if act else GRIS, negrita=act)
            self.texto(f"◄  {val}  ►" if act else val, 18, (555, y), AMARILLO if act else BLANCO, "topright", act)
        y = 290
        txt = [
            "Una ciudad muerta: casas por registrar y muertos que no descansan.",
            "Come, bebe y duerme. Una mordida infecta: el suero la cura.",
            "El ruido los atrae. De noche ven menos... salvo con la linterna.",
            "Hospital, comisaría, armería, base militar, radio... y secretos.",
            "Dicen que desde la radio todavía se puede pedir rescate.",
        ]
        f14 = fuente(14)
        lineas = [l for t in txt for l in envolver(t, f14, 525)]
        for i, t in enumerate(lineas):
            self.texto(t, 14, (48, y + i * 19), (190, 190, 180))
        ctr = [("WASD/Shift", "mover / correr"), ("Clic izq.", "golpear / disparar"),
               ("Clic der.", "empujar / apuntar"), ("Mantén E", "registrar, usar"),
               ("E", "coche, dormir, tomar"), ("I", "mochila"), ("H / J / K", "comer/beber/medicina"),
               ("B", "vendarse"), ("L", "linterna"), ("1-6 / rueda", "cambiar de arma")]
        y2 = y + len(lineas) * 19 + 14
        for i, (k, d) in enumerate(ctr):
            # dos columnas para que quepa el aviso de partida guardada
            self.texto(f"{k:<13}{d[:22]}", 13, (48 + (i // 5) * 268, y2 + (i % 5) * 17), (175, 175, 168))
        g = cfg.get("ap_guardado")
        if g:
            self.panel((30, H - 132, 540, 50), 150)
            pygame.draw.rect(self.sup, (130, 210, 110), (30, H - 132, 4, 50))
            self.texto(f"PARTIDA GUARDADA · Día {g['dia']} · {g['hora']} · {g['matados']} zombis abatidos", 15,
                       (46, H - 126), (150, 220, 130), negrita=True)
            self.texto(f"{DENSIDADES[g['densidad'] % len(DENSIDADES)][0]} · "
                       f"{DIFICULTADES_AP[g['dif_ap'] % len(DIFICULTADES_AP)][0]} · guardada {g['fecha']}  ·  "
                       "Supr: empezar de nuevo", 13, (46, H - 104), GRIS)
        if int(tiempo * 2) % 2 == 0:
            self.texto("ENTER para continuar" if g else "ENTER para comenzar", 22, (48, H - 70), AMARILLO,
                       negrita=True)
        self.texto("↑↓ elegir fila · ←→ cambiar · Esc salir", 14, (48, H - 48), GRIS)

    # ------------------------------------------------------------- campana
    def _campana(self, pt, j):
        from .campana_datos import ACTOS
        W, H = self.w, self.h
        acto = ACTOS[min(4, pt.idx // 10)]
        self.texto(f"{acto['titulo']}  ·  MISIÓN {pt.idx + 1}/50", 14, (20, 66), COLOR_ACTO[min(4, pt.idx // 10)])
        self.texto(pt.m["titulo"].upper(), 18, (20, 84), BLANCO, negrita=True)
        if pt.objetivo_txt and pt.estado in ("jugando", "caido"):
            f = fuente(17, True)
            lineas = envolver("» " + pt.objetivo_txt, f, 520)
            self.panel((14, 110, 540, 12 + 22 * len(lineas) + (22 if pt.progreso_txt else 0)), 120)
            for i, l in enumerate(lineas):
                self.texto(l, 17, (24, 116 + i * 22), AMARILLO, negrita=True)
            if pt.progreso_txt:
                self.texto(pt.progreso_txt, 15, (24, 118 + len(lineas) * 22), GRIS)
        # marcadores de objetivo en pantalla
        for pos, etiqueta in pt.marcas:
            p = pt.proyectar(pos, W, H)
            dist = math.hypot(pos[0] - j.x, pos[2] - j.z)
            if p is None:
                continue
            x, y = int(min(max(p[0], 30), W - 30)), int(min(max(p[1], 40), H - 60))
            pygame.draw.polygon(self.sup, (0, 0, 0, 160), [(x, y - 11), (x + 11, y), (x, y + 11), (x - 11, y)])
            pygame.draw.polygon(self.sup, AMARILLO, [(x, y - 8), (x + 8, y), (x, y + 8), (x - 8, y)], 2)
            self.texto(f"{etiqueta}  {int(dist)} m", 13, (x, y + 13), AMARILLO, "midtop")

    def briefing(self, m, idx, dif, t):
        from .campana import DIFICULTADES_CAMPANA, RANGOS
        from .campana_datos import ACTOS
        W, H = self.w, self.h
        self.limpiar()
        self.panel((0, 0, W, H), 175)
        acto = ACTOS[idx // 10]
        col = COLOR_ACTO[idx // 10]
        self.texto(acto["titulo"], 22, (70, 50), col, negrita=True)
        self.texto(f"MISIÓN {idx + 1} DE 50", 16, (70, 80), GRIS)
        self.texto(m["titulo"].upper(), 46, (70, 104), BLANCO, negrita=True)
        self.texto(f"{m['lugar']}  ·  {m['fecha']}", 18, (72, 162), GRIS)
        self.texto(f"{RANGOS[idx // 10]} Mateo Santiago  ·  Experiencia: {acto['exp']}  ·  Dificultad: "
                   f"{DIFICULTADES_CAMPANA[dif]}", 16, (72, 188), col)
        f = fuente(19)
        y = 236
        self.texto("SITUACIÓN", 16, (72, y - 4), AMARILLO, negrita=True)
        y += 22
        for l in envolver(m["briefing"], f, 760):
            self.texto(l, 19, (72, y), BLANCO)
            y += 26
        y += 14
        self.texto("OBJETIVOS", 16, (72, y), AMARILLO, negrita=True)
        y += 24
        for i, fa in enumerate(m["fases"]):
            if fa.get("texto") and fa["tipo"] != "dialogo":
                self.texto(f"{i + 1}. {fa['texto']}", 17, (86, y), (215, 215, 205))
                y += 23
        al = m.get("aliados", {})
        nombres = ", ".join(n for n in al.get("nombres", []))
        if al:
            extra = al.get("n", 0)
            from .campana_datos import PERSONAJES
            eq = ", ".join(PERSONAJES[n][0] for n in al.get("nombres", []))
            self.texto(f"Equipo: {eq}{(' + ' + str(extra) + ' soldados') if extra else ''}" if (eq or extra)
                       else "Equipo: solo", 16, (72, y + 14), GRIS)
        if int(t * 2) % 2 == 0:
            self.texto("ENTER  comenzar la misión   ·   Esc  volver", 22, (W / 2, H - 60), AMARILLO, "center", True)

    def mapa_mexico(self, rect, misiones, sel, desbloqueada, completadas, t):
        x0, y0, w, h = rect
        lon0, lon1, lat0, lat1 = -118.0, -86.0, 14.0, 33.0
        k = min(w / (lon1 - lon0), h / (lat1 - lat0))
        ox = x0 + (w - (lon1 - lon0) * k) / 2
        oy = y0 + (h - (lat1 - lat0) * k) / 2

        def a(lon, lat):
            return int(ox + (lon - lon0) * k), int(oy + (lat1 - lat) * k)
        self.panel(rect, 150)
        pts = [a(*p) for p in MEXICO]
        pygame.draw.polygon(self.sup, (60, 70, 52, 200), pts)
        pygame.draw.polygon(self.sup, (150, 165, 130), pts, 2)
        usados = {}
        for i, m in enumerate(misiones):
            if i > desbloqueada:
                continue
            p = a(*m["geo"])
            n = usados.get(p, 0)
            usados[p] = n + 1
            q = (p[0] + (n % 5) * 5 - 10, p[1] + (n // 5) * 5)
            col = COLOR_ACTO[i // 10]
            r = 4 if str(i) in completadas else 3
            pygame.draw.circle(self.sup, col, q, r)
        m = misiones[sel]
        p = a(*m["geo"])
        rad = 9 + int(3 * math.sin(t * 5))
        pygame.draw.circle(self.sup, AMARILLO, p, rad, 2)
        pygame.draw.line(self.sup, AMARILLO, (p[0] - 16, p[1]), (p[0] + 16, p[1]), 1)
        pygame.draw.line(self.sup, AMARILLO, (p[0], p[1] - 16), (p[0], p[1] + 16), 1)
        self.texto("MÉXICO", 14, (x0 + 12, y0 + 8), GRIS)

    # ------------------------------------------------------------- zombis
    def _zombies(self, pt, j):
        from .zombies import POTENCIADORES, VENTAJAS
        W, H = self.w, self.h
        # ronda: numero grande en rojo sangre abajo a la izquierda
        if pt.ronda > 0:
            parp = pt.t_entre > 0 and int(pt.tiempo * 3) % 2 == 0
            col = (240, 235, 225) if parp else (170, 18, 14)
            if pt.ronda <= 5:
                x = 30
                for k in range(pt.ronda):
                    pygame.draw.line(self.sup, col, (x + k * 16, H - 215), (x + k * 16 + 6, H - 285), 8)
                if pt.ronda == 5:
                    pygame.draw.line(self.sup, col, (x - 6, H - 235), (x + 74, H - 265), 7)
            else:
                self.texto(str(pt.ronda), 80, (24, H - 205), col, "bottomleft", True)
        quedan = pt.por_generar + pt._vivos_z(True)
        self.texto(f"ZOMBIS RESTANTES {quedan}" if pt.t_entre <= 0 else "SIGUIENTE RONDA...", 14,
                   (24, H - 140), GRIS)
        # puntos de cada jugador (abajo a la derecha, encima de las armas)
        y = H - 300
        for s in sorted(pt.militares, key=lambda s: not s.es_jugador):
            if not hasattr(s, "puntos"):
                continue
            col = AMARILLO if s.es_jugador else (BLANCO if s.vivo else (120, 120, 115))
            est = "" if s.activo else (" (derribado)" if s.vivo else " (caído)")
            self.texto(f"{s.puntos:>6}", 26 if s.es_jugador else 18, (W - 24, y), col, "topright", True)
            self.texto(s.nombre[:16] + est, 13, (W - 140 if s.es_jugador else W - 110, y + 6), GRIS, "topright")
            y += 32 if s.es_jugador else 24
        # ventajas del jugador
        x = 24
        for t in sorted(getattr(j, "ventajas", ())):
            info = VENTAJAS[t]
            c = tuple(int(v * 255) for v in info["color"])
            pygame.draw.rect(self.sup, (0, 0, 0, 170), (x - 2, H - 190, 40, 40))
            pygame.draw.rect(self.sup, c, (x, H - 188, 36, 36))
            self.texto(info["nombre"][:2].upper(), 16, (x + 18, H - 170), (20, 20, 20), "center", True)
            x += 46
        # potenciadores activos
        y = H * 0.34
        for t, rest in sorted(pt.efectos_z.items()):
            nombre, c = POTENCIADORES[t]
            col = tuple(int(v * 255) for v in c)
            self.texto(f"{nombre}  {int(rest)}", 18, (W / 2, y), col, "center", True)
            y += 24
        # mision / easter egg
        me, m = pt.mision_estado, pt.mision
        tipo = m.get("tipo")
        lineas = []
        if me["completada"]:
            lineas.append("Misión: COMPLETADA")
        elif tipo == "cine":
            n = len(m.get("rollos", []))
            if me["fase"] == 1:
                lineas.append(f"Función especial: {int(me['t'])} s")
            else:
                lineas.append(f"Rollos de película {me['items']}/{n}" + (" · ve al proyector" if me["items"] >= n else ""))
        elif tipo == "ruta":
            n = len(m.get("piezas", []))
            if me["fase"] == 1:
                lineas.append(f"Transmisión: {int(me['t'])} s")
            elif not me["construida"]:
                lineas.append(f"Piezas de antena {me['items']}/{n}")
            else:
                lineas.append(f"Relés {len(me['reles'])}/{len(m.get('reles', []))}")
        elif tipo == "hacienda":
            if me["jefe"] is not None and me["jefe"].vivo:
                jf = me["jefe"]
                lineas.append("EL CHARRO NEGRO")
                pygame.draw.rect(self.sup, (0, 0, 0, 170), (W // 2 - 202, 58, 404, 14))
                k = max(0.0, jf.vida) / max(1.0, getattr(jf, "vida_ini", jf.vida))
                pygame.draw.rect(self.sup, ROJO, (W // 2 - 200, 60, int(400 * min(1.0, k)), 10))
            else:
                llenos = sum(1 for v in me["almas"].values() if v is not True and v >= 12)
                lineas.append(f"Altares {llenos}/{len(m.get('altares', []))}")
        if not pt.energia and pt.interruptor is not None:
            lineas.append("Energía: APAGADA")
        radios = [s for s in pt.secretos if s["tipo"] == "radio"]
        if radios and any(s["hecho"] for s in radios):
            lineas.append(f"Radios {sum(s['hecho'] for s in radios)}/{len(radios)}")
        for i, l in enumerate(lineas):
            self.texto(l, 15, (20, 70 + i * 20), (200, 190, 170))
        zona = pt.zona_de(j) if hasattr(pt, "zona_de") else ""
        if zona:
            self.texto(zona.upper(), 14, (20, 70 + len(lineas) * 20 + 4), GRIS)

    # ------------------------------------------------------------- conquista
    @staticmethod
    def color_dueno(d):
        return COLOR_EQUIPO[d] if d is not None else (200, 200, 195)

    def _barra_conquista(self, pt, j):
        W = self.w
        conq = pt.conq
        pts = [p for p in conq.puntos if not p.base]
        ancho = len(pts) * 34
        x0 = W / 2 - ancho / 2
        self.panel((int(x0 - 90), 12, int(ancho + 180), 40), 120)
        self.texto(str(conq.tickets[MILITARES]), 24, (x0 - 14, 32), COLOR_EQUIPO[MILITARES], "midright", True)
        self.texto(str(conq.tickets[NARCOS]), 24, (x0 + ancho + 14, 32), COLOR_EQUIPO[NARCOS], "midleft", True)
        for i, p in enumerate(pts):
            cx = int(x0 + 17 + i * 34)
            col = self.color_dueno(p.dueno)
            pygame.draw.rect(self.sup, (0, 0, 0, 170), (cx - 13, 19, 26, 26))
            # relleno segun el progreso de captura
            f = abs(p.progreso)
            if f > 0.01:
                cp = COLOR_EQUIPO[MILITARES if p.progreso > 0 else NARCOS]
                h = int(24 * f)
                pygame.draw.rect(self.sup, (*cp, 200), (cx - 12, 20 + 24 - h, 24, h))
            pygame.draw.rect(self.sup, col, (cx - 13, 19, 26, 26), 2)
            self.texto(p.letra, 16, (cx, 32), BLANCO, "center", True)
            if p.disputado and int(pt.tiempo * 4) % 2 == 0:
                pygame.draw.rect(self.sup, AMARILLO, (cx - 15, 17, 30, 30), 1)
        # punto en el que esta el jugador
        if j.vivo:
            for p in pts:
                if (p.x - j.x) ** 2 + (p.z - j.z) ** 2 < p.radio ** 2:
                    m, n = p.presentes[MILITARES], p.presentes[NARCOS]
                    if p.dueno == MILITARES and not n:
                        txt = f"{p.letra} · {p.nombre.upper()} · ASEGURADO"
                    elif m and n:
                        txt = f"{p.letra} · {p.nombre.upper()} · DISPUTADO {m} vs {n}"
                    else:
                        txt = f"{p.letra} · {p.nombre.upper()} · CAPTURANDO {int(abs(p.progreso) * 100)}%"
                    self.texto(txt, 16, (W / 2, 62), AMARILLO, "midtop", True)
                    break

    def mapa(self, pt, rect, jugador=None, sel=None, ops=()):
        x, y, w, h = rect
        xmin, xmax, zmin, zmax = pt.nivel.limites
        k = min(w / (xmax - xmin), h / (zmax - zmin))
        mw, mh = (xmax - xmin) * k, (zmax - zmin) * k
        ox, oy = x + (w - mw) / 2, y + (h - mh) / 2
        self.panel((int(ox), int(oy), int(mw), int(mh)), 140)
        pygame.draw.rect(self.sup, (120, 120, 115), (int(ox), int(oy), int(mw), int(mh)), 1)

        def a_pant(px, pz):
            return int(ox + mw - (px - xmin) * k), int(oy + mh - (pz - zmin) * k)

        grande = w > 300
        zona = getattr(pt, "zona", None)
        if zona is not None and pt.modo == "royale":
            self.sup.set_clip(pygame.Rect(int(ox), int(oy), int(mw), int(mh)))
            sig = (zona["cx1"], zona["cz1"], zona["r1"])
            if zona["estado"] != "final" and sig[2] > 0:
                pygame.draw.circle(self.sup, (235, 235, 228), a_pant(sig[0], sig[1]), max(2, int(sig[2] * k)), 1)
            r = max(2, int(zona["r"] * k))
            if r < 4000:
                pygame.draw.circle(self.sup, (80, 150, 255), a_pant(zona["cx"], zona["cz"]), r, 2)
            av = pt.avion
            if av is not None:
                p0 = a_pant(av["x0"], av["z0"])
                p1 = a_pant(av["x0"] + av["dx"] * av["largo"], av["z0"] + av["dz"] * av["largo"])
                pygame.draw.line(self.sup, (240, 205, 90), p0, p1, 1)
                c = a_pant(av["x"], av["z"])
                pygame.draw.circle(self.sup, (240, 205, 90), c, 5)
            self.sup.set_clip(None)
        for p in pt.conq.puntos:
            c = a_pant(p.x, p.z)
            r = max(4, int(p.radio * k))
            col = self.color_dueno(p.dueno)
            pygame.draw.circle(self.sup, (*col, 70), c, r)
            pygame.draw.circle(self.sup, col, c, r, 2)
            if p in ops:
                i = ops.index(p)
                if i == sel:
                    pygame.draw.circle(self.sup, AMARILLO, c, r + 6, 3)
                if grande:
                    self.texto(f"{i + 1}", 14, (c[0] + r + 4, c[1] - r - 4), AMARILLO, "bottomleft", True)
            if p.base:
                pygame.draw.rect(self.sup, col, (c[0] - 5, c[1] - 5, 10, 10))
            else:
                self.texto(p.letra, 13 if not grande else 16, c, BLANCO, "center", True)
            if grande:
                self.texto(p.nombre, 13, (c[0], c[1] + r + 4), GRIS, "midtop")
        for v in pt.vehiculos:
            if v.destruido:
                continue
            eq = v.equipo
            if eq == NARCOS or (eq is None and v.origen == NARCOS):
                continue
            c = a_pant(v.x, v.z)
            pygame.draw.rect(self.sup, (150, 200, 230), (c[0] - 3, c[1] - 3, 7, 7))
        for s in pt.militares:
            if s.activo and s is not jugador and s.vehiculo is None:
                pygame.draw.circle(self.sup, COLOR_EQUIPO[MILITARES], a_pant(s.x, s.z), 2)
            elif s.vivo and s.derribado:
                pygame.draw.circle(self.sup, ROJO, a_pant(s.x, s.z), 3)
        if jugador is not None and jugador.vivo:
            c = a_pant(jugador.x, jugador.z)
            fx, fz = math.sin(jugador.yaw), math.cos(jugador.yaw)
            dx, dy = -fx, -fz
            px, py = -dy, dx
            pts_ = [(c[0] + dx * 8, c[1] + dy * 8), (c[0] - dx * 4 + px * 4, c[1] - dy * 4 + py * 4),
                    (c[0] - dx * 4 - px * 4, c[1] - dy * 4 - py * 4)]
            pygame.draw.polygon(self.sup, AMARILLO, pts_)

    def _despliegue(self, pt):
        W, H = self.w, self.h
        self.panel((0, 0, W, H), 170)
        self.texto("DESPLIEGUE", 36, (W / 2, 62), BLANCO, "midtop", True)
        ops = pt.opciones_despliegue()
        sel = pt.despliegue_sel % len(ops) if ops else 0
        self.mapa(pt, (W / 2 - 330, 130, 660, 430), sel=sel, ops=ops)
        conq = pt.conq
        self.texto(f"Tickets  {conq.tickets[MILITARES]}  vs  {conq.tickets[NARCOS]}", 18, (W / 2, 126), GRIS, "midbottom")
        if ops:
            p = ops[sel]
            self.texto(f"Punto: {p.nombre}", 20, (W / 2, H - 132), AMARILLO, "center", True)
        self.texto(f"Rol: {NOMBRES_ROL.get(pt.config['rol'], pt.config['rol'])}  ·  {DESC_ROL.get(pt.config['rol'], '')}",
                   15, (W / 2, H - 104), BLANCO, "center")
        listo = pt.t_despliegue >= 1.5
        self.texto("A/D o 1-9 punto  ·  W/S rol  ·  " + ("ESPACIO / clic para desplegar" if listo else "preparando..."),
                   17, (W / 2, H - 74), AMARILLO if listo else GRIS, "center", True)

    def _vehiculo(self, pt, j):
        W, H = self.w, self.h
        v = j.vehiculo
        x, y = W / 2 - 150, H - 70
        self.panel((int(x), int(y), 300, 52), 140)
        asiento = {"c": "Conductor", "a": "Artillero", "p": "Pasajero"}[v.t["asientos"][j.asiento][3]]
        self.texto(f"{v.nombre.upper()} · {asiento}", 15, (x + 10, y + 6), BLANCO, negrita=True)
        f = max(0.0, v.vida / v.vida_max)
        pygame.draw.rect(self.sup, (0, 0, 0, 180), (int(x + 10), int(y + 30), 180, 12))
        pygame.draw.rect(self.sup, (120, 200, 100) if f > 0.35 else ROJO, (int(x + 11), int(y + 31), int(178 * f), 10))
        self.texto(f"{abs(v.vel) * 3.6:.0f} km/h", 16, (x + 290, y + 26), BLANCO, "topright", True)

    def _lente(self, pt):
        """Gotas de sangre pegadas al lente de la camara corporal."""
        W, H = self.w, self.h
        for x, y, r, a, t, manchas, escurre in pt.lente:
            alfa = int(200 * a * min(1.0, t / 2.5))
            cx, cy = x * W, y * H
            # escurrido: hilo fino que baja con el tiempo y termina en gota
            if escurre > 0:
                largo = escurre * H * min(1.0, (9 - t) / 4 + 0.2)
                ancho = max(1, int(r * H * 0.18))
                pygame.draw.line(self.sup, (85, 5, 5, int(alfa * 0.75)), (cx, cy), (cx, cy + largo), ancho)
                pygame.draw.circle(self.sup, (85, 5, 5, int(alfa * 0.75)), (int(cx), int(cy + largo)), ancho + 1)
            for ox, oy, rr in manchas:
                pygame.draw.circle(self.sup, (92, 6, 6, alfa), (int(cx + ox * H), int(cy + oy * H)), max(1, int(rr * H)))
            # brillo humedo
            rr = manchas[0][2]
            pygame.draw.circle(self.sup, (150, 30, 25, int(alfa * 0.6)),
                               (int(cx + manchas[0][0] * H - rr * H * 0.3), int(cy + manchas[0][1] * H - rr * H * 0.3)),
                               max(1, int(rr * H * 0.3)))

    def _marcadores(self, pt, j):
        """Iconos sobre aliados derribados (y heridos si eres medico)."""
        W, H = self.w, self.h
        medico = j.clase == "medico"
        for a in pt.soldados:
            if a is j or a.equipo != j.equipo or not a.vivo:
                continue
            dist = math.hypot(a.x - j.x, a.z - j.z)
            if a.derribado:
                col = (235, 60, 50)
                txt = f"{int(dist)} m · {int(a.t_desangre)} s"
            elif medico and (a.vida < 60 or a.sangrado > 0.5) and dist < 60:
                col = (240, 205, 90)
                txt = f"{int(dist)} m · {int(a.vida)}"
            elif j.derribado and a.clase == "medico" and a.activo:
                col = (120, 200, 255)
                txt = f"MÉDICO {int(dist)} m"
            else:
                continue
            p = pt.proyectar((a.x, a.y + (0.9 if a.derribado else 2.1), a.z), W, H)
            if p is None:
                continue
            x, y = int(p[0]), int(p[1])
            pygame.draw.rect(self.sup, (0, 0, 0, 150), (x - 9, y - 9, 18, 18))
            pygame.draw.rect(self.sup, col, (x - 2, y - 7, 4, 14))
            pygame.draw.rect(self.sup, col, (x - 7, y - 2, 14, 4))
            self.texto(txt, 13, (x, y + 12), col, "midtop")

    def _derribado(self, pt, j):
        W, H = self.w, self.h
        k = max(0.0, j.t_desangre) / 35.0
        y0 = 150
        self.texto("DERRIBADO", 40, (W / 2, y0), ROJO, "center", True)
        self.texto(f"Te desangras: {int(max(0, j.t_desangre))} s", 20, (W / 2, y0 + 40), BLANCO, "center")
        pygame.draw.rect(self.sup, (0, 0, 0, 170), (W // 2 - 152, y0 + 58, 304, 14))
        pygame.draw.rect(self.sup, ROJO, (W // 2 - 150, y0 + 60, int(300 * k), 10))
        medicos = [m for m in pt.militares if m.activo and m.clase == "medico"]
        if medicos:
            m = min(medicos, key=lambda m: (m.x - j.x) ** 2 + (m.z - j.z) ** 2)
            d = math.hypot(m.x - j.x, m.z - j.z)
            self.texto(f"Médico más cercano: {m.nombre} a {int(d)} m", 16, (W / 2, y0 + 90), GRIS, "center")
        else:
            self.texto("No quedan médicos en pie", 16, (W / 2, y0 + 90), ROJO, "center")
        if j.accion is None:
            for s in pt.militares:
                if s.accion is not None and s.accion["obj"] is j:
                    self._barra(s.accion, "TE ESTÁN REANIMANDO")

    def _barra(self, accion, titulo=None):
        W, H = self.w, self.h
        nombres = {"revivir": "REANIMANDO", "curar": "CURANDO", "autocurar": "CURÁNDOTE", "vendar": "VENDÁNDOTE"}
        k = min(1.0, accion["t"] / accion["total"])
        y = H // 2 + 95
        self.texto(titulo or nombres.get(accion["tipo"], ""), 16, (W / 2, y - 22), BLANCO, "center", True)
        pygame.draw.rect(self.sup, (0, 0, 0, 170), (W // 2 - 122, y - 6, 244, 14))
        pygame.draw.rect(self.sup, (120, 200, 100), (W // 2 - 120, y - 4, int(240 * k), 10))

    def _mira_optica(self, pt, j):
        W, H = self.w, self.h
        tipo = j.arma.tipo
        if pt.ads <= 0.85 or tipo.herramienta:
            return
        cx, cy = W // 2, H // 2
        ret = tipo.reticula
        if tipo.visor:
            r = int(H * {"prisma": 0.47, "combate": 0.45}.get(ret, 0.43))
            mascara = pygame.Surface((W, H), pygame.SRCALPHA)
            mascara.fill((0, 0, 0, 255))
            pygame.draw.circle(mascara, (0, 0, 0, 0), (cx, cy), r)
            # vineta interior del ocular
            for k in range(6):
                pygame.draw.circle(mascara, (0, 0, 0, 120 - k * 20), (cx, cy), r, 10 + k * 6)
            self.sup.blit(mascara, (0, 0))
            pygame.draw.circle(self.sup, (10, 10, 10, 255), (cx, cy), r, 4)
            negro = (10, 10, 10, 230)
            if ret == "prisma":
                # chevron grabado con anillo
                pygame.draw.lines(self.sup, negro, False, [(cx - 14, cy + 12), (cx, cy), (cx + 14, cy + 12)], 3)
                pygame.draw.circle(self.sup, negro, (cx, cy + 4), 52, 2)
                for k in (1, 2, 3):
                    pygame.draw.line(self.sup, negro, (cx - 5, cy + 12 + k * 22), (cx + 5, cy + 12 + k * 22), 2)
                pygame.draw.circle(self.sup, (255, 60, 40, 200), (cx, cy), 2)
            elif ret == "combate":
                pygame.draw.line(self.sup, negro, (cx - r, cy), (cx - 30, cy), 2)
                pygame.draw.line(self.sup, negro, (cx + 30, cy), (cx + r, cy), 2)
                pygame.draw.line(self.sup, negro, (cx, cy + 6), (cx, cy + r), 3)
                for k in range(1, 6):
                    w = 14 - k * 2
                    pygame.draw.line(self.sup, negro, (cx - w, cy + k * 26), (cx + w, cy + k * 26), 2)
                pygame.draw.polygon(self.sup, (255, 70, 40, 230), [(cx, cy), (cx - 6, cy + 9), (cx + 6, cy + 9)])
            else:
                pygame.draw.line(self.sup, negro, (cx - r, cy), (cx + r, cy), 2)
                pygame.draw.line(self.sup, negro, (cx, cy - r), (cx, cy + r), 2)
                pygame.draw.line(self.sup, negro, (cx - r, cy), (cx - r // 3, cy), 5)
                pygame.draw.line(self.sup, negro, (cx + r // 3, cy), (cx + r, cy), 5)
                pygame.draw.line(self.sup, negro, (cx, cy + r // 3), (cx, cy + r), 5)
                for k in range(1, 5):
                    pygame.draw.circle(self.sup, negro, (cx + k * 22, cy), 2)
                    pygame.draw.circle(self.sup, negro, (cx - k * 22, cy), 2)
                    pygame.draw.circle(self.sup, negro, (cx, cy + k * 22), 2)
        elif ret == "holo":
            pygame.draw.circle(self.sup, (255, 50, 40, 150), (cx, cy), 30, 2)
            pygame.draw.circle(self.sup, (255, 70, 50, 255), (cx, cy), 2)
            for a in (0, 1, 2, 3):
                dx, dy = [(0, -1), (1, 0), (0, 1), (-1, 0)][a]
                pygame.draw.line(self.sup, (255, 50, 40, 160), (cx + dx * 30, cy + dy * 30),
                                 (cx + dx * 36, cy + dy * 36), 2)
        elif ret == "punto" or tipo.clave == "mg":
            pygame.draw.circle(self.sup, (255, 40, 30, 120), (cx, cy), 5)
            pygame.draw.circle(self.sup, (255, 70, 50, 255), (cx, cy), 2)

    def _estado_jugador(self, pt, j):
        W, H = self.w, self.h
        if pt.ads < 0.5:
            alfa = int(200 * (1 - pt.ads * 1.5))
            pygame.draw.circle(self.sup, (235, 235, 235, alfa), (W // 2, H // 2), 2)
        if pt.t_impacto > 0:
            c = (255, 255, 255, 230)
            for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                pygame.draw.line(self.sup, c, (W // 2 + sx * 6, H // 2 + sy * 6), (W // 2 + sx * 13, H // 2 + sy * 13), 2)

        if j.accion is not None:
            self._barra(j.accion)
        # vida y orden
        pygame.draw.rect(self.sup, (0, 0, 0, 160), (18, H - 62, 208, 18))
        col = (120, 200, 100) if j.vida > 40 else ROJO
        pygame.draw.rect(self.sup, col, (20, H - 60, int(204 * max(j.vida, 0) / 100), 14))
        self.texto(f"VIDA {int(max(j.vida, 0))}", 14, (122, H - 53), BLANCO, "center", True)
        if j.sangrado > 0.05:
            if int(pt.tiempo * 3) % 2 == 0:
                self.texto("HEMORRAGIA [B]", 14, (236, H - 60), ROJO, negrita=True)
        self.texto(f"VENDAS {j.vendas}", 14, (236, H - 40), GRIS)
        orden = "AVANZAR" if pt.orden == "avanzar" else "SEGUIRME"
        if pt.modo == "royale":
            eq = [x for x, si in (("CHALECO", j.chaleco), ("CASCO", j.casco)) if si]
            eq.append(f"BOTIQUINES {j.botiquines} [H]")
            self.texto("  ·  ".join(eq), 15, (20, H - 38), GRIS)
        elif pt.modo != "apocalipsis":
            self.texto(f"ESCUADRA: {orden} [Q]", 15, (20, H - 38), GRIS)
        if j.clase == "comandante":
            t = pt.t_mortero[j.equipo]
            if t <= 0:
                self.texto("MORTERO LISTO [X]", 15, (20, H - 110), (130, 210, 110), negrita=True)
            else:
                self.texto(f"MORTERO {int(t)} s", 15, (20, H - 110), GRIS)
        modos = []
        if j.agachado:
            modos.append("AGACHADO")
        if pt.linterna:
            modos.append("LINTERNA")
        if pt.tercera:
            modos.append("3ª PERSONA")
        if modos:
            self.texto("  ·  ".join(modos), 14, (20, H - 86), GRIS)

        # arma
        if j.vehiculo is not None and j.asiento != j.vehiculo.idx_artillero:
            return
        a = j.arma
        self.texto(a.tipo.nombre.upper(), 18, (W - 20, H - 80), BLANCO, "bottomright", True)
        if a.tipo.herramienta == "botiquin":
            self.texto(f"{a.cargador} usos", 28, (W - 20, H - 46), BLANCO, "bottomright", True)
        elif a.tipo.herramienta == "manos":
            pass
        elif a.tipo.herramienta == "melee":
            if a.tipo.cargador < 9000:
                pct = int(100 * a.cargador / max(1, a.tipo.cargador))
                self.texto(f"{pct}%", 28, (W - 20, H - 46), ROJO if pct < 20 else BLANCO, "bottomright", True)
        elif a.tipo.herramienta == "radio":
            t = pt.t_mortero[j.equipo]
            self.texto("LISTO" if t <= 0 else f"{int(t)} s", 28, (W - 20, H - 46),
                       (130, 210, 110) if t <= 0 else GRIS, "bottomright", True)
        elif a.recargando:
            self.texto("RECARGANDO", 26, (W - 20, H - 48), AMARILLO, "bottomright", True)
        else:
            col = ROJO if a.cargador <= a.tipo.cargador * 0.2 else BLANCO
            self.texto(f"{a.cargador} / {a.reserva}", 28, (W - 20, H - 46), col, "bottomright", True)
        if pt.modo == "royale":
            from .battle_royale import detalle_arma
            det = detalle_arma(a.tipo)
            if det:
                self.texto(det, 13, (W - 20, H - 128), (175, 175, 168), "bottomright")
            self.texto(f"FRAG {j.frag} [G]", 15, (W - 20, H - 22), GRIS, "bottomright")
        elif pt.modo != "apocalipsis":
            self.texto(f"FRAG {j.frag} [G]   GAS {j.gas} [T]", 15, (W - 20, H - 22), GRIS, "bottomright")
        x = W - 20
        for i in range(len(j.armas) - 1, -1, -1):
            sel = i == j.idx_arma
            r = self.texto(str(i + 1), 15, (x, H - 104), AMARILLO if sel else (130, 130, 125), "bottomright", sel)
            x = r.left - 10

    def _marcador_royale(self, pt):
        W, H = self.w, self.h
        self.panel((W // 2 - 420, 70, 840, 580), 190)
        self.texto(f"ÚLTIMO EN PIE · {pt.vivos()} DE {pt.total_br} SIGUEN VIVOS", 24, (W / 2, 84), BLANCO,
                   "midtop", True)
        self.mapa(pt, (W / 2 - 410, 130, 400, 400), jugador=pt.jugador)
        todos = list(pt.militares) + list(pt.narcos)
        orden = sorted(todos, key=lambda s: (not s.vivo, -getattr(s, "br_bajas", 0), not s.es_jugador))
        x = W / 2 + 20
        self.texto(f"{'JUGADOR':<18}{'BAJAS':>6}   ESTADO", 14, (x, 130), GRIS)
        for i, s in enumerate(orden[:20]):
            est = ("en el avión" if getattr(s, "br", "") == "avion" else "vivo") if s.vivo \
                else f"#{getattr(s, 'br_puesto', '?')}"
            col = AMARILLO if s.es_jugador else (BLANCO if s.vivo else (130, 130, 125))
            self.texto(f"{s.nombre[:17]:<18}{getattr(s, 'br_bajas', 0):>6}   {est}", 14, (x, 154 + i * 22), col)
        st = pt.stats
        prec = 100 * st["impactos"] / st["disparos"] if st["disparos"] else 0
        self.texto(f"Tus bajas {getattr(pt.jugador, 'br_bajas', 0)}  ·  precisión {prec:.0f}%  ·  "
                   f"objetos en el suelo {len(pt.botin)}", 15, (W / 2, 620), GRIS, "center")

    def marcador(self, pt):
        W, H = self.w, self.h
        if pt.modo == "zombies":
            self.panel((W // 2 - 360, 120, 720, 300), 185)
            self.texto(f"RONDA {pt.ronda}", 26, (W / 2, 134), (200, 30, 25), "midtop", True)
            self.texto(f"{'JUGADOR':<20}{'PUNTOS':>8}{'BAJAS':>8}   ESTADO", 15, (W / 2 - 330, 180), GRIS)
            for i, s in enumerate(pt.militares):
                est = "en pie" if s.activo else ("derribado" if s.vivo else "caído")
                self.texto(f"{s.nombre[:19]:<20}{getattr(s, 'puntos', 0):>8}{getattr(s, 'bajas_z', 0):>8}   {est}",
                           16, (W / 2 - 330, 208 + i * 26), AMARILLO if s.es_jugador else BLANCO)
            self.texto(f"Zombis eliminados {pt.kills_total}", 15, (W / 2, 400), GRIS, "center")
            return
        if pt.modo == "royale":
            self._marcador_royale(pt)
            return
        self.panel((W // 2 - 400, 90, 800, 520), 185)
        self.texto("MARCADOR", 26, (W / 2, 104), BLANCO, "midtop", True)
        max_filas = 17
        for col, equipo, lista in ((W / 2 - 385, MILITARES, pt.militares), (W / 2 + 10, NARCOS, pt.narcos)):
            self.texto("MILITARES" if equipo == MILITARES else "NARCOS", 18, (col, 145), COLOR_EQUIPO[equipo], negrita=True)
            # primero el jugador y los activos
            orden = sorted(lista, key=lambda s: (not s.es_jugador, not s.activo, not s.vivo))
            for i, s in enumerate(orden[:max_filas]):
                if s.arrestado:
                    est, c = "arrestado", AMARILLO
                elif s.vivo and s.derribado:
                    est, c = "derribado", ROJO
                elif s.rendido and s.vivo:
                    est, c = "rendido", AMARILLO
                elif s.vivo:
                    est, c = "activo", BLANCO
                else:
                    est, c = "caído", (130, 130, 125)
                marca = " ◄" if s.es_jugador else ""
                rol = pt.nombre_rol(s)[:13]
                self.texto(f"{s.nombre[:15]:<15} {rol:<13} {est}{marca}", 14, (col, 172 + i * 22), c)
            if len(lista) > max_filas:
                resto = orden[max_filas:]
                act = sum(s.activo for s in resto)
                self.texto(f"+{len(resto)} más ({act} activos)", 14, (col, 172 + max_filas * 22), GRIS)
        st = pt.stats
        self.texto(f"Abatidos {st['abatidos']}  ·  Arrestados {st['arrestados']}  ·  Reanimados {st['reanimados']}"
                   f"  ·  Bajas propias {st['bajas_propias']}", 15, (W / 2, 590), GRIS, "center")

    # ------------------------------------------------------------- menus
    def menu(self, cfg, fila, tiempo):
        self._menu(cfg, fila, tiempo)
        W, H = self.w, self.h
        if cfg.get("terror"):
            a = 0.75 + 0.25 * math.sin(tiempo * 2.2)
            self.texto("MODO TERROR", 22, (W - 24, 56), (int(200 * a), 30, 25), "topright", True)
        nombre = cfg.get("perfil_nombre") or ""
        graf = "Tab armería · F1 gráficos"
        self.panel((0, H - 30, W, 30), 200)
        if nombre:
            self.texto("PERFIL", 13, (40, H - 23), (150, 150, 145))
            self.texto(nombre, 16, (100, H - 25), AMARILLO, negrita=True)
            self.texto(graf + " · F2 perfiles · F3 estadísticas · F4 modo terror", 13, (W - 16, H - 23), GRIS, "topright")
        else:
            self.texto("SIN PERFIL · " + graf + " · F2 perfil · F4 modo terror", 13, (40, H - 23), ROJO)

    def armeria(self, lista, sel, fila, datos, principal, tiempo):
        """Armeria: lista de armas (izq.), vista 3D (arriba der., la dibuja el render), ranuras y estadisticas.

        lista = [(clave, nombre, categoria, nueva)]; fila 0 = elegir arma, 1.. = ranuras."""
        W, H = self.w, self.h
        ROJO_UI = (230, 70, 55)
        VERDE = (110, 210, 120)
        # columna izquierda: armas
        self.panel((0, 0, 340, H), 205)
        self.texto("ARMERÍA", 34, (28, 20), ROJO_UI, negrita=True)
        self.texto("Modifica tus armas: se guardan en tu perfil", 13, (30, 62), GRIS)
        vis, y0, alto = 14, 92, 41
        ini = max(0, min(sel - vis // 2, len(lista) - vis))
        for i in range(ini, min(len(lista), ini + vis)):
            clave, nombre, cat, nueva = lista[i]
            y = y0 + (i - ini) * alto
            act = i == sel
            if act:
                self.panel((14, y - 3, 312, alto - 3), 150)
                pygame.draw.rect(self.sup, ROJO_UI, (14, y - 3, 4, alto - 3))
            self.texto(nombre, 16, (30, y), AMARILLO if act else BLANCO, negrita=act)
            self.texto(cat, 12, (30, y + 19), (150, 150, 144))
            etiqueta = "PRINCIPAL" if clave == principal else ("NUEVA" if nueva else "")
            if etiqueta:
                col = AMARILLO if etiqueta == "PRINCIPAL" else (120, 190, 235)
                self.texto(etiqueta, 11, (318, y + 21), col, "topright", True)
        if ini > 0:
            self.texto("↑", 14, (170, y0 - 16), GRIS, "midtop")
        if ini + vis < len(lista):
            self.texto("↓", 14, (170, y0 + vis * alto - 4), GRIS, "midtop")
        # cabecera del arma (sobre la vista 3D)
        x0 = 372
        self.texto(datos["nombre"], 30, (x0, 22), BLANCO, negrita=True)
        self.texto(datos["categoria"], 15, (x0 + 2, 60), GRIS)
        xe = x0
        for e in datos["etiquetas"]:
            sup = fuente(12, True).render(e, True, (20, 20, 20))
            r = pygame.Rect(xe, 84, sup.get_width() + 14, 20)
            pygame.draw.rect(self.sup, (215, 200, 150) if e != "SILENCIADA" else (150, 210, 160), r, border_radius=4)
            self.sup.blit(sup, (xe + 7, 87))
            xe += r.w + 6
        # ranuras
        yr = 352
        self.panel((x0 - 12, yr - 12, 450, H - yr - 34), 200)
        filas = [dict(ranura="Arma", nombre=datos["nombre"], i=sel, n=len(lista), cambiado=False,
                      desc="Elige el arma a modificar. ENTER: llevarla como arma principal.")] + datos["ranuras"]
        for i, f in enumerate(filas):
            y = yr + i * 33
            act = i == fila
            if act:
                self.panel((x0 - 6, y - 4, 438, 31), 160)
                pygame.draw.rect(self.sup, ROJO_UI, (x0 - 6, y - 4, 3, 31))
            self.texto(f["ranura"], 14, (x0 + 6, y + 3), (165, 165, 158))
            col = AMARILLO if act else (BLANCO if not f["cambiado"] else (240, 215, 120))
            self.texto("◄", 14, (x0 + 160, y + 3), col if act else (110, 110, 105))
            self.texto(f["nombre"], 15, (x0 + 290, y + 2), col, "midtop", act)
            self.texto("►", 14, (x0 + 410, y + 3), col if act else (110, 110, 105), "topright")
            if f["cambiado"]:
                pygame.draw.circle(self.sup, (240, 200, 80), (x0 + 145, y + 11), 3)
        desc = filas[min(fila, len(filas) - 1)]["desc"]
        self.texto(desc, 13, (x0 + 6, yr + len(filas) * 33 + 6), (190, 190, 182))
        # estadisticas
        xs, ys = 836, 352
        self.panel((xs - 14, ys - 12, W - xs + 2, H - ys - 34), 200)
        self.texto("ESTADÍSTICAS", 14, (xs, ys - 4), GRIS, negrita=True)
        self.texto("vs. de fábrica", 12, (W - 24, ys - 2), (140, 140, 134), "topright")
        for i, st in enumerate(datos["stats"]):
            y = ys + 22 + i * 29
            self.texto(st["etiqueta"], 13, (xs, y), (200, 200, 192))
            bx, bw = xs + 92, 200
            pygame.draw.rect(self.sup, (45, 45, 45), (bx, y + 4, bw, 9))
            f, f0 = st["frac"], st["frac0"]
            pygame.draw.rect(self.sup, (175, 175, 168), (bx, y + 4, int(bw * min(f, f0)), 9))
            if abs(f - f0) > 1e-4:
                col = VERDE if st["mejor"] else ROJO_UI
                a_, b_ = sorted((f, f0))
                pygame.draw.rect(self.sup, col, (bx + int(bw * a_), y + 4, max(1, int(bw * (b_ - a_))), 9))
            self.texto(st["valor"], 13, (bx + bw + 10, y), BLANCO)
            if st["dif"]:
                self.texto(st["dif"], 13, (W - 24, y), VERDE if st["mejor"] else ROJO_UI, "topright", True)
        ayuda = "↑↓ elegir  ·  ←→ cambiar  ·  ENTER arma principal  ·  R de fábrica  ·  Esc volver"
        self.panel((340, H - 30, W - 340, 30), 200)
        self.texto(ayuda, 14, ((W + 340) // 2, H - 24), GRIS, "midtop")

    def graficos(self, opciones, sel):
        """Pantalla de interruptores graficos: opciones = [(atajo, nombre, descripcion, activo)]."""
        W, H = self.w, self.h
        self.panel((0, 0, W, H), 110)
        alto = 128 + len(opciones) * 50 + 60
        x0, y0 = W / 2 - 380, max(20, H / 2 - alto / 2)
        self.panel((x0, y0, 760, alto), 215)
        self.texto("GRÁFICOS", 30, (W / 2, y0 + 20), BLANCO, "midtop", True)
        n_on = sum(1 for o in opciones if o[3])
        self.texto(f"{n_on}/{len(opciones)} capas activas · se guardan en tu perfil", 14, (W / 2, y0 + 62), GRIS,
                   "midtop")
        for i, (atajo, nombre, desc, on) in enumerate(opciones):
            y = y0 + 100 + i * 50
            act = i == sel
            if act:
                self.panel((x0 + 16, y - 4, 728, 46), 150)
                pygame.draw.rect(self.sup, (230, 70, 55), (x0 + 16, y - 4, 4, 46))
            self.texto(atajo, 13, (x0 + 34, y + 4), (140, 140, 135))
            self.texto(nombre, 19, (x0 + 80, y), AMARILLO if act else BLANCO, negrita=act)
            self.texto(desc, 13, (x0 + 80, y + 23), (170, 170, 163))
            col = (95, 200, 110) if on else (150, 150, 145)
            r = pygame.Rect(0, 0, 70, 26)
            r.midright = (x0 + 730, y + 19)
            pygame.draw.rect(self.sup, (30, 34, 30) if on else (40, 40, 40), r, border_radius=13)
            pygame.draw.rect(self.sup, col, r, 2, border_radius=13)
            self.texto("SÍ" if on else "NO", 15, r.center, col, "center", True)
        self.texto("↑↓ elegir  ·  ENTER / ←→ cambiar  ·  Esc volver", 15, (W / 2, y0 + alto - 38), GRIS, "midtop")

    def _menu(self, cfg, fila, tiempo):
        self.limpiar()
        W, H = self.w, self.h
        if cfg.get("cabezones"):
            self.texto("MODO CABEZÓN", 16, (W - 20, H - 24), (240, 170, 220), "bottomright", True)
        self.panel((0, 0, 600, H), 150)
        self.texto("THE WORST WAR", 50, (40, 26), (230, 70, 55), negrita=True)
        conquista = cfg["modo"] == "conquista"
        zomb = cfg["modo"] == "zombies"
        if cfg["modo"] == "campana":
            self._menu_campana(cfg, fila, tiempo)
            return
        if cfg["modo"] == "apocalipsis":
            self._menu_apocalipsis(cfg, fila, tiempo)
            return
        if conquista:
            sub = "Conquista: captura puntos, refuerzos por tickets, vehículos."
        elif zomb:
            sub = "Zombis: rondas infinitas, puntos, puertas, caja misteriosa, ventajas y easter eggs."
        elif cfg["modo"] == "royale":
            sub = "Battle royale: todos contra todos, salto desde el avión, botín y una zona que se cierra."
        else:
            sub = "Escaramuza: una vida por soldado; si caes, tomas la cámara del siguiente."
        self.texto(sub, 14, (42, 86), GRIS)
        from .armas import ARMAS
        from .roles import ARSENALES
        arsenal = next((a for a in ARSENALES if a[0] == cfg["arsenal"]), ARSENALES[0])
        tickets = cfg["tickets"] or max(100, int(40 + 6 * (cfg["militares"] + cfg["narcos"])))
        valores = [
            f"{cfg['nivel'] + 1}. {cfg.get('nombre_nivel', '')}",
            dict(MODOS)[cfg["modo"]],
            str(cfg["militares"]) if not zomb else f"{cfg['militares']} (tú + {cfg['militares'] - 1} bots)",
            str(cfg["narcos"]) if not zomb else "—",
            (f"Auto ({tickets})" if not cfg["tickets"] else str(cfg["tickets"])) if conquista else "—",
            str(cfg["veh_mil"]) if not zomb else "—",
            str(cfg["veh_nar"]) if not zomb else "—",
            arsenal[1] if not zomb else "Pistola + cuchillo",
            (ARMAS[cfg["arma"]].nombre if cfg["arma"] else "Según rol") if not zomb else "—",
            DIFICULTADES[cfg["dificultad"]],
            NOMBRES_ROL[cfg["rol"]] if not zomb else "—",
        ]
        royale = cfg["modo"] == "royale"
        if royale:
            valores = [valores[0], valores[1], "Tú", f"{cfg.get('rivales', 39)} bots", "—", "En el mapa", "6 fases",
                       "Botín del suelo", "Pistola al aterrizar", DIFICULTADES[cfg["dificultad"]], "—"]
        etiquetas = list(FILAS_MENU)
        if royale:
            etiquetas[2] = "Jugadores"
            etiquetas[3] = "Rivales"
            etiquetas[5] = "Vehículos"
            etiquetas[6] = "Zona"
        if zomb:
            etiquetas[2] = "Jugadores"
            etiquetas[3] = "Zombis"
        for i, (etq, val) in enumerate(zip(etiquetas, valores)):
            y = 120 + i * 33
            activo = i == fila
            if activo:
                self.panel((30, y - 6, 540, 31), 130)
                pygame.draw.rect(self.sup, (230, 70, 55), (30, y - 6, 4, 31))
            self.texto(etq, 17, (48, y), BLANCO if activo else GRIS, negrita=activo)
            self.texto(f"◄  {val}  ►" if activo else val, 18, (555, y), AMARILLO if activo else BLANCO,
                       "topright", activo)
        y = 120 + len(FILAS_MENU) * 33 + 8
        self.texto(cfg.get("desc_nivel", ""), 14, (48, y), GRIS)
        if zomb:
            self.texto("Compra armas en las paredes, abre puertas, enciende la energía y busca los secretos.", 14,
                       (48, y + 20), (175, 175, 168))
            self.texto("E: comprar / usar · mantén E: reparar ventanas · Q: cuchillazo", 14, (48, y + 40),
                       (175, 175, 168))
        elif royale:
            self.texto("Salta del avión, saquea armas con accesorios y equipo, y quédate dentro de la zona.", 14,
                       (48, y + 20), (175, 175, 168))
            self.texto("E: tomar del suelo · H: botiquín · Tab: jugadores y mapa", 14, (48, y + 40), (175, 175, 168))
        else:
            self.texto(f"Arsenal: {arsenal[2]}", 14, (48, y + 20), (175, 175, 168))
            self.texto(DESC_ROL[cfg["rol"]], 14, (48, y + 40), (175, 175, 168))
        if int(tiempo * 2) % 2 == 0:
            self.texto("ENTER para sobrevivir" if zomb else ("ENTER para abordar el avión" if royale
                                                            else "ENTER para desplegar"), 22, (48, y + 70), AMARILLO,
                       negrita=True)
        self.texto("↑↓ elegir fila · ←→ cambiar (Shift: de 5 en 5) · Esc salir", 14, (48, y + 102), GRIS)
        # controles a la derecha
        lista = CONTROLES_BR if royale else CONTROLES
        n = len(lista)
        self.panel((W - 400, H - 30 - n * 17 - 14, 380, n * 17 + 24), 140)
        for i, (k, d) in enumerate(lista):
            self.texto(f"{k:<16}{d}", 13, (W - 388, H - 30 - n * 17 + i * 17), (190, 190, 182))
        if int(tiempo * 1.5) % 2 == 0:
            pygame.draw.circle(self.sup, (220, 30, 30), (W - 70, 31), 7)
        self.texto("REC", 20, (W - 58, 20), negrita=True)

    def _menu_campana(self, cfg, fila, tiempo):
        from .campana import DESC_DIFICULTAD, DIFICULTADES_CAMPANA
        from .campana_datos import ACTOS, MISIONES
        W, H = self.w, self.h
        self.panel((0, 0, 600, H), 160)
        self.texto("THE WORST WAR", 50, (40, 26), (230, 70, 55), negrita=True)
        self.texto("Campaña: «Hijo del Cerro». De pelón a Murciélago, en 50 misiones.", 14, (42, 86), GRIS)
        idx = cfg["mision"]
        m = MISIONES[idx]
        prog = cfg.get("progreso", {})
        desb = prog.get("desbloqueada", 0)
        filas = [("Misión", f"{idx + 1}. {m['titulo']}"), ("Modo", "Campaña"),
                 ("Dificultad", DIFICULTADES_CAMPANA[cfg["dif_campana"]])]
        mapa_fila = {0: 0, 1: 1, 9: 2}
        activa = mapa_fila.get(fila, -1)
        for i, (etq, val) in enumerate(filas):
            y = 120 + i * 36
            act = i == activa
            if act:
                self.panel((30, y - 6, 540, 33), 130)
                pygame.draw.rect(self.sup, (230, 70, 55), (30, y - 6, 4, 33))
            self.texto(etq, 17, (48, y), BLANCO if act else GRIS, negrita=act)
            self.texto(f"◄  {val}  ►" if act else val, 18, (555, y), AMARILLO if act else BLANCO, "topright", act)
        a = idx // 10
        y = 240
        self.texto(ACTOS[a]["titulo"], 20, (48, y), COLOR_ACTO[a], negrita=True)
        self.texto(f"Rango: {ACTOS[a]['rango']}  ·  Experiencia: {ACTOS[a]['exp']}", 15, (48, y + 28), GRIS)
        f = fuente(15)
        y += 54
        for l in envolver(ACTOS[a]["desc"], f, 520):
            self.texto(l, 15, (48, y), (200, 198, 190))
            y += 20
        y += 12
        self.texto(f"{m['lugar']}", 15, (48, y), BLANCO)
        self.texto(f"{m['fecha']}", 15, (48, y + 20), GRIS)
        y += 52
        self.texto(DESC_DIFICULTAD[cfg["dif_campana"]], 14, (48, y), (175, 175, 168))
        self.texto("La dificultad también sube sola a lo largo de la campaña.", 14, (48, y + 20), (175, 175, 168))
        self.texto(f"Progreso: {desb + 1}/50 misiones disponibles  ·  {len(prog.get('completadas', {}))} completadas",
                   14, (48, y + 44), (175, 175, 168))
        nal = len(prog.get("alebrijes", []))
        if nal:
            self.texto(f"Alebrijes encontrados: {nal}/10" + ("  ·  escribe CHAPULIN en el menú..." if nal >= 10 else ""),
                       14, (48, y + 64), (240, 170, 220))
        if int(tiempo * 2) % 2 == 0:
            self.texto("ENTER para ver la misión", 22, (48, H - 110), AMARILLO, negrita=True)
        self.texto("↑↓ elegir fila · ←→ cambiar · Esc salir", 14, (48, H - 74), GRIS)
        self.mapa_mexico((W - 640, 40, 610, 420), MISIONES, idx, desb, prog.get("completadas", {}), tiempo)
        # lista de misiones del acto
        x0, y0 = W - 640, 474
        self.panel((x0, y0, 610, H - y0 - 20), 140)
        for k in range(10):
            i = a * 10 + k
            mm = MISIONES[i]
            hecha = str(i) in prog.get("completadas", {})
            bloq = i > desb
            col = AMARILLO if i == idx else ((130, 130, 125) if bloq else (BLANCO if not hecha else (150, 210, 130)))
            marca = "✓" if hecha else ("·" if not bloq else "×")
            self.texto(f"{marca} {i + 1:>2}. {mm['titulo'][:30]}", 14, (x0 + 14 + (k // 5) * 300, y0 + 10 + (k % 5) * 22),
                       col)

    def pausa(self, modo="", con_perfil=True):
        W, H = self.w, self.h
        self.panel((0, 0, W, H), 150)
        self.texto("PAUSA", 52, (W / 2, H / 2 - 120), BLANCO, "center", True)
        if modo == "apocalipsis":
            self.texto("Esc  continuar   ·   G  guardar   ·   M  guardar y salir al menú", 18, (W / 2, H / 2 - 60),
                       GRIS, "center")
            if not con_perfil:
                self.texto("Sin perfil: la partida NO se guardará", 15, (W / 2, H / 2 - 34), ROJO, "center")
        else:
            self.texto("Esc  continuar   ·   R  reiniciar   ·   M  menú principal", 18, (W / 2, H / 2 - 60), GRIS,
                       "center")
        lista = CONTROLES_AP if modo == "apocalipsis" else (CONTROLES_BR if modo == "royale" else CONTROLES)
        for i, (k, d) in enumerate(lista):
            col = W / 2 - 360 if i < 10 else W / 2 + 20
            self.texto(f"{k:<16}{d}", 15, (col, H / 2 - 20 + (i % 10) * 24), (200, 200, 192))

    def fin(self, pt):
        W, H = self.w, self.h
        self.panel((0, 0, W, H), 170)
        if pt.modo == "campana":
            self._fin_campana(pt)
            return
        if pt.modo == "apocalipsis":
            from .apocalipsis import reloj_texto
            gano = pt.rescate_estado == "hecho"
            if gano:
                self.texto("RESCATADO", 60, (W / 2, 150), (130, 210, 110), "center", True)
                self.texto("El helicóptero se eleva sobre San Judas. Abajo, la ciudad sigue gimiendo.", 20,
                           (W / 2, 215), BLANCO, "center")
            else:
                self.texto("ASÍ TERMINÓ TU HISTORIA", 54, (W / 2, 150), (190, 25, 20), "center", True)
                self.texto(pt.causa or "Moriste.", 22, (W / 2, 215), BLANCO, "center")
            horas = int((pt.reloj - pt.nivel.hora[0] * 3600) // 3600)
            filas = [("Sobreviviste", f"{max(0, horas) // 24} días y {max(0, horas) % 24} horas"),
                     ("Último día", f"Día {pt.dia} · {reloj_texto(pt)}"), ("Zombis abatidos", str(pt.matados)),
                     ("Muebles registrados", str(len(pt.registrados))), ("Calaveritas", f"{pt.calaveritas}/5")]
            for i, (a, b) in enumerate(filas):
                self.texto(a, 20, (W / 2 - 220, 280 + i * 34), GRIS)
                self.texto(b, 20, (W / 2 + 220, 280 + i * 34), BLANCO, "topright", True)
            self.texto("ENTER  nueva partida   ·   Esc  menú", 20, (W / 2, H - 70), AMARILLO, "center")
            return
        if pt.modo == "royale":
            gano = pt.estado == "victoria"
            if gano:
                self.texto("¡ÚLTIMO EN PIE!", 60, (W / 2, 150), (240, 205, 90), "center", True)
                self.texto("Nadie más quedó de pie. La zona es tuya.", 22, (W / 2, 215), BLANCO, "center")
            else:
                self.texto("ELIMINADO", 60, (W / 2, 150), ROJO, "center", True)
                quien = f" · te eliminó {pt.asesino}" if pt.asesino else ""
                self.texto(f"Puesto #{pt.puesto or '?'} de {pt.total_br}{quien}", 22, (W / 2, 215), BLANCO, "center")
            st = pt.stats
            m, s = divmod(int(pt.t_partida), 60)
            prec = 100 * st["impactos"] / st["disparos"] if st["disparos"] else 0
            filas = [("Puesto", f"#{pt.puesto or '?'} de {pt.total_br}"), ("Duración", f"{m:02d}:{s:02d}"),
                     ("Tus bajas", str(getattr(pt.jugador, "br_bajas", 0))), ("Precisión", f"{prec:.0f}%"),
                     ("Fase de la zona alcanzada", str(pt.zona["fase"] + 1)),
                     ("Arma final", pt.jugador.arma.tipo.nombre if pt.jugador.vivo else "—")]
            top = sorted(list(pt.militares) + list(pt.narcos), key=lambda x: -getattr(x, "br_bajas", 0))[:1]
            if top and getattr(top[0], "br_bajas", 0):
                filas.append(("Más bajas", f"{top[0].nombre} ({top[0].br_bajas})"))
            for i, (k, v) in enumerate(filas):
                self.texto(k, 20, (W / 2 - 240, 280 + i * 34), GRIS)
                self.texto(v, 20, (W / 2 + 240, 280 + i * 34), BLANCO, "topright", True)
            self.texto("ENTER  jugar de nuevo   ·   Esc  menú principal", 20, (W / 2, H - 80), AMARILLO, "center")
            return
        if pt.modo == "zombies":
            rondas = max(0, pt.ronda - 1)
            self.texto("FIN DEL JUEGO", 60, (W / 2, 150), (190, 25, 20), "center", True)
            self.texto(f"Sobreviviste {rondas} ronda{'s' if rondas != 1 else ''}", 28, (W / 2, 215), BLANCO, "center")
            self.texto(pt.nivel.nombre, 18, (W / 2, 252), GRIS, "center")
            m, s = divmod(int(pt.t_partida), 60)
            filas = [("Duración", f"{m:02d}:{s:02d}"), ("Zombis eliminados", str(pt.kills_total))]
            for x in pt.militares:
                filas.append((x.nombre, f"{getattr(x, 'bajas_z', 0)} bajas · {getattr(x, 'puntos', 0)} pts"))
            me = pt.mision_estado
            filas.append(("Easter egg", "COMPLETADO" if me["completada"] else "no completado"))
            filas.append(("Canción secreta", "encontrada" if pt.cancion else "no encontrada"))
            for i, (k, v) in enumerate(filas):
                y = 300 + i * 32
                self.texto(k, 20, (W / 2 - 260, y), GRIS)
                self.texto(v, 20, (W / 2 + 260, y), BLANCO, "topright", True)
            self.texto("ENTER  jugar de nuevo   ·   Esc  menú principal", 20, (W / 2, H - 90), AMARILLO, "center")
            return
        gano = pt.estado == "victoria"
        if pt.conq.activo:
            titulo = "VICTORIA" if gano else "DERROTA"
        else:
            titulo = "ZONA ASEGURADA" if gano else "MISIÓN FALLIDA"
        self.texto(titulo, 56, (W / 2, 150), (130, 210, 110) if gano else ROJO,
                   "center", True)
        self.texto(pt.nivel.nombre, 20, (W / 2, 205), GRIS, "center")
        st = pt.stats
        m, s = divmod(int(pt.t_partida), 60)
        precision = 100 * st["impactos"] / st["disparos"] if st["disparos"] else 0
        filas = [
            ("Duración", f"{m:02d}:{s:02d}"),
            ("Narcos abatidos", str(st["abatidos"])),
            ("Narcos rendidos", str(st["rendidos"])),
            ("Narcos arrestados", str(st["arrestados"])),
            ("Compañeros reanimados", str(st["reanimados"])),
            ("Cuerpos desmembrados", str(st["desmembrados"])),
            ("Bajas propias", f"{st['bajas_propias']}" + ("" if pt.conq.activo else f" de {len(pt.militares)}")),
            ("Tickets finales", f"{pt.conq.tickets[MILITARES]} vs {pt.conq.tickets[NARCOS]}") if pt.conq.activo
            else ("Vehículos", str(len(pt.vehiculos))),
            ("Tus bajas confirmadas", str(st["bajas_jugador"])),
            ("Precisión de tus disparos", f"{precision:.0f}%"),
            ("Uso de fuerza injustificado", str(st["injustificados"])),
        ]
        for i, (k, v) in enumerate(filas):
            y = 265 + i * 34
            self.texto(k, 20, (W / 2 - 260, y), GRIS)
            col = ROJO if (k.startswith("Uso") and st["injustificados"]) else BLANCO
            self.texto(v, 20, (W / 2 + 260, y), col, "topright", True)
        self.texto("ENTER  jugar de nuevo   ·   Esc  menú principal", 20, (W / 2, H - 90), AMARILLO, "center")

    def _fin_campana(self, pt):
        W, H = self.w, self.h
        gano = pt.completada and not pt.fallo
        m = pt.m
        if gano:
            self.texto("MISIÓN CUMPLIDA", 50, (W / 2, 80), (130, 210, 110), "center", True)
        else:
            self.texto("MISIÓN FALLIDA", 50, (W / 2, 80), ROJO, "center", True)
        self.texto(f"{pt.idx + 1}. {m['titulo']}  ·  {m['lugar']}", 18, (W / 2, 124), GRIS, "center")
        st = pt.stats
        mm, ss = divmod(int(pt.t_partida), 60)
        prec = 100 * st["impactos"] / st["disparos"] if st["disparos"] else 0
        self.texto(f"Duración {mm:02d}:{ss:02d}   ·   Bajas {st['bajas_jugador']}   ·   Precisión {prec:.0f}%   ·   "
                   f"Detenidos {st['arrestados']}   ·   Reanimados {st['reanimados']}", 16, (W / 2, 154), BLANCO, "center")
        if gano:
            d = m.get("despues")
            if pt.idx >= 49:
                from .campana import cargar_progreso
                if len(cargar_progreso().get("alebrijes", [])) >= 10:
                    d = dict(titulo="El último alebrije", texto=(
                        d["texto"] + "\n\nEn el altar, junto a la foto de Ramírez y la del Chapulín, Itzel acomoda "
                        "diez alebrijes de colores. «Los fue dejando el abuelo para que no te perdieras, papá», "
                        "dice muy seria. Mateo no pregunta cómo. Esa noche, por primera vez en años, duerme sin soñar "
                        "con la guerra."))
            if d:
                self.panel((W // 2 - 460, 196, 920, 380), 150)
                self.texto(d["titulo"].upper(), 22, (W / 2, 212), AMARILLO, "midtop", True)
                f = fuente(19)
                y = 252
                for l in envolver(d["texto"], f, 860):
                    self.texto(l, 19, (W // 2 - 430, y), (230, 228, 218))
                    y += 25
            fin = pt.idx >= 49
            self.texto("ENTER  " + ("volver al menú" if fin else "siguiente misión") + "   ·   R  repetir   ·   "
                       "Esc  menú", 20, (W / 2, H - 70), AMARILLO, "center")
        else:
            self.texto(pt.fallo or "La misión fracasó.", 24, (W / 2, H / 2 - 40), BLANCO, "center")
            self.texto("ENTER  reintentar   ·   Esc  menú", 20, (W / 2, H - 70), AMARILLO, "center")

    def cargando(self, texto):
        self.limpiar()
        self.panel((0, 0, self.w, self.h), 255)
        self.texto(texto, 26, (self.w / 2, self.h / 2), BLANCO, "center", True)

    # ------------------------------------------------------------- perfiles y estadisticas
    def aviso(self, texto):
        W = self.w
        f = fuente(18, True)
        ancho = f.size(texto)[0] + 40
        self.panel((W / 2 - ancho / 2, 16, ancho, 38), 190)
        self.texto(texto, 18, (W / 2, 35), AMARILLO, "center", True)

    def confirmar(self, texto):
        W, H = self.w, self.h
        self.panel((0, 0, W, H), 120)
        self.panel((W / 2 - 420, H / 2 - 80, 840, 160), 230)
        pygame.draw.rect(self.sup, (230, 70, 55), (W / 2 - 420, H / 2 - 80, 840, 4))
        f = fuente(20)
        y = H / 2 - 52
        for l in envolver(texto, f, 780):
            self.texto(l, 20, (W / 2, y), BLANCO, "midtop")
            y += 28
        self.texto("S  sí        N / Esc  no", 20, (W / 2, H / 2 + 44), AMARILLO, "center", True)

    def perfiles(self, lista, sel, actual, tiempo):
        from .perfiles import formato_tiempo
        W, H = self.w, self.h
        self.panel((0, 0, W, H), 120)
        self.panel((W / 2 - 400, 40, 800, H - 80), 200)
        self.texto("THE WORST WAR", 44, (W / 2, 62), (230, 70, 55), "midtop", True)
        self.texto("PERFILES", 22, (W / 2, 116), BLANCO, "midtop", True)
        self.texto("Cada perfil guarda su campaña, sus estadísticas, sus ajustes y su partida de apocalipsis.", 14,
                   (W / 2, 146), GRIS, "midtop")
        filas = list(lista) + [None]
        y0 = 180
        vis = 9
        ini = max(0, min(sel - vis + 1, len(filas) - vis)) if len(filas) > vis else 0
        for i in range(ini, min(len(filas), ini + vis)):
            p = filas[i]
            y = y0 + (i - ini) * 46
            act = i == sel
            if act:
                self.panel((W / 2 - 370, y - 4, 740, 42), 140)
                pygame.draw.rect(self.sup, (230, 70, 55), (W / 2 - 370, y - 4, 4, 42))
            if p is None:
                self.texto("+  Nuevo perfil", 20, (W / 2 - 350, y + 6), AMARILLO if act else GRIS, negrita=act)
                continue
            es_actual = actual is not None and actual.get("slug") == p["slug"]
            self.texto(p["nombre"] + ("   (en uso)" if es_actual else ""), 20, (W / 2 - 350, y),
                       AMARILLO if act else BLANCO, negrita=act)
            s = p["stats"]
            c = p["campana"]
            info = (f"Campaña {len(c.get('completadas', {}))}/50  ·  {s['partidas']} partidas  ·  "
                    f"{s['abatidos']} bajas  ·  {formato_tiempo(s['tiempo'])} jugados")
            if p.get("apocalipsis"):
                info += f"  ·  apocalipsis día {p['apocalipsis'].get('dia', 1)}"
            self.texto(info, 13, (W / 2 - 350, y + 23), (175, 175, 168))
            self.texto(p.get("ultimo", ""), 13, (W / 2 + 350, y + 4), (140, 140, 135), "topright")
        if len(filas) > vis:
            self.texto(f"{sel + 1}/{len(filas)}", 13, (W / 2 + 360, y0 + vis * 46), GRIS, "topright")
        ayuda = "↑↓ elegir  ·  ENTER usar  ·  T estadísticas  ·  Supr borrar  ·  Esc " + \
            ("volver" if actual else "salir")
        self.texto(ayuda, 15, (W / 2, H - 76), GRIS, "midtop")
        if not lista and int(tiempo * 2) % 2 == 0:
            self.texto("Crea tu primer perfil para guardar tu progreso", 18, (W / 2, H - 108), AMARILLO, "midtop",
                       True)

    def nuevo_perfil(self, texto, error, tiempo):
        W, H = self.w, self.h
        self.panel((0, 0, W, H), 130)
        self.panel((W / 2 - 360, H / 2 - 120, 720, 240), 220)
        self.texto("NUEVO PERFIL", 30, (W / 2, H / 2 - 100), BLANCO, "midtop", True)
        self.texto("Escribe tu nombre:", 16, (W / 2, H / 2 - 52), GRIS, "midtop")
        self.panel((W / 2 - 240, H / 2 - 20, 480, 48), 200)
        pygame.draw.rect(self.sup, (230, 70, 55), (W / 2 - 240, H / 2 + 26, 480, 2))
        cursor = "_" if int(tiempo * 2.5) % 2 == 0 else " "
        self.texto(texto + cursor, 26, (W / 2, H / 2 + 4), AMARILLO, "center", True)
        if error:
            self.texto(error, 15, (W / 2, H / 2 + 44), ROJO, "midtop")
        self.texto("ENTER crear  ·  Esc cancelar", 15, (W / 2, H / 2 + 80), GRIS, "midtop")

    def estadisticas(self, p):
        from .perfiles import NOMBRES_MODO, formato_tiempo
        W, H = self.w, self.h
        self.panel((0, 0, W, H), 215)
        if not p:
            return
        s = p["stats"]
        c = p["campana"]
        self.texto("ESTADÍSTICAS", 36, (60, 30), (230, 70, 55), negrita=True)
        self.texto(p["nombre"], 28, (W - 60, 34), AMARILLO, "topright", True)
        self.texto(f"Perfil creado {p.get('creado', '')}  ·  última vez {p.get('ultimo', '')}", 13, (W - 60, 70),
                   GRIS, "topright")

        def bloque(x, y, titulo, filas, ancho=330):
            self.texto(titulo, 17, (x, y), AMARILLO, negrita=True)
            pygame.draw.line(self.sup, (120, 120, 115), (x, y + 24), (x + ancho, y + 24))
            for i, (a, b) in enumerate(filas):
                yy = y + 32 + i * 22
                self.texto(a, 15, (x, yy), GRIS)
                self.texto(str(b), 15, (x + ancho, yy), BLANCO, "topright", True)
            return y + 32 + len(filas) * 22 + 14

        prec = 100 * s["impactos"] / s["disparos"] if s["disparos"] else 0
        kd = s["abatidos"] / s["muertes"] if s["muertes"] else float(s["abatidos"])
        bloque(60, 100, "GENERAL", [
            ("Tiempo jugado", formato_tiempo(s["tiempo"])), ("Partidas", s["partidas"]),
            ("Victorias", s["victorias"]), ("Derrotas", s["derrotas"]), ("Abandonadas / guardadas", s["abandonos"]),
            ("Bajas", s["abatidos"]), ("Muertes", s["muertes"]), ("Bajas por muerte", f"{kd:.2f}"),
            ("Precisión", f"{prec:.0f}%  ({s['impactos']}/{s['disparos']})"),
            ("Cuerpos desmembrados", s["desmembrados"]), ("Compañeros reanimados", s["reanimados"]),
            ("Narcos arrestados", s["arrestados"] + s.get("rendidos", 0)),
        ])
        x = 470
        self.texto("POR MODO", 17, (x, 100), AMARILLO, negrita=True)
        pygame.draw.line(self.sup, (120, 120, 115), (x, 124), (x + 340, 124))
        self.texto("modo", 13, (x, 130), (150, 150, 145))
        cols = [(x + 180, "partidas"), (x + 250, "victorias"), (x + 292, "bajas"), (x + 340, "tiempo")]
        for cx, etq in cols:
            self.texto(etq, 13, (cx, 130), (150, 150, 145), "topright")
        for i, (clave, nombre) in enumerate(NOMBRES_MODO.items()):
            m = s["modos"].get(clave, {})
            yy = 152 + i * 22
            self.texto(nombre, 15, (x, yy), GRIS)
            tm = int(m.get("tiempo", 0))
            vals = [m.get("partidas", 0), m.get("victorias", 0), m.get("abatidos", 0),
                    f"{tm / 3600:.1f}h" if tm >= 3600 else f"{tm // 60}m"]
            for (cx, _), v in zip(cols, vals):
                self.texto(str(v), 14, (cx, yy), BLANCO, "topright")
        y = bloque(x, 290, "CAMPAÑA · HIJO DEL CERRO", [
            ("Misiones completadas", f"{len(c.get('completadas', {}))}/50"),
            ("Misión más avanzada", f"{min(50, c.get('desbloqueada', 0) + 1)}"),
            ("Misiones jugadas / ganadas", f"{s['campana']['misiones_jugadas']} / {s['campana']['misiones_ganadas']}"),
            ("Alebrijes", f"{len(c.get('alebrijes', []))}/10"),
        ], 340)
        z = s["zombies"]
        bloque(x, y, "ZOMBIS", [
            ("Mejor ronda", f"{z['mejor_ronda']}" + (f"  ({z['mejor_mapa'][:16]})" if z["mejor_mapa"] else "")),
            ("Zombis eliminados (equipo)", z["eliminados"]), ("Easter eggs completados", z["eggs"]),
        ], 340)
        a = s["apocalipsis"]
        h = int(a["mejor_horas"])
        g = p.get("apocalipsis")
        bloque(880, 100, "APOCALIPSIS", [
            ("Partidas terminadas", a["partidas"]), ("Mejor supervivencia", f"{h // 24} días {h % 24} h"),
            ("Rescates", a["rescates"]), ("Muertes", a["muertes"]), ("Zombis abatidos", a["zombis"]),
            ("Muebles registrados", a["registrados"]), ("Más calaveritas", f"{a['calaveritas_max']}/5"),
            ("Partida guardada", f"día {g.get('dia', 1)}" if g else "ninguna"),
        ], 340)
        y = 400
        self.texto("ÚLTIMAS PARTIDAS", 17, (880, y), AMARILLO, negrita=True)
        pygame.draw.line(self.sup, (120, 120, 115), (880, y + 24), (1220, y + 24))
        hist = s.get("historial", [])
        if not hist:
            self.texto("Todavía no hay partidas.", 14, (880, y + 34), GRIS)
        for i, fila in enumerate(hist[:9]):
            fecha, modo, mapa, res, bajas, seg = (list(fila) + [""] * 6)[:6]
            yy = y + 32 + i * 30
            col = (150, 220, 130) if ("victoria" in str(res) or "rescat" in str(res)) else \
                (ROJO if ("derrota" in str(res) or "muerto" in str(res)) else BLANCO)
            self.texto(f"{NOMBRES_MODO.get(modo, modo)} · {str(mapa)[:26]}", 13, (880, yy), BLANCO)
            self.texto(f"{str(fecha)[5:]}  ·  {res}  ·  {bajas} bajas", 12, (880, yy + 14), col)
        self.texto("Esc / Enter  volver", 15, (60, H - 40), GRIS)
