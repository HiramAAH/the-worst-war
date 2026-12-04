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
    ("Tab", "marcador"), ("Esc", "pausa"),
]

FILAS_MENU = ["Escenario", "Militares", "Narcos", "Dificultad", "Tu rol"]
DIFICULTADES = ["Fácil", "Normal", "Difícil"]
ROLES_MENU = ["fusilero", "medico", "granadero", "comandante"]
NOMBRES_ROL = {"fusilero": "Fusilero", "medico": "Médico", "granadero": "Granadero", "comandante": "Comandante"}
DESC_ROL = {
    "fusilero": "Rifle, tirador, escopeta, subfusil y pistola. 2 frag, 1 gas.",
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
        sello = f"2026-12-04  {total // 3600 % 24:02d}:{total // 60 % 60:02d}:{total % 60:02d}"
        if int(pt.tiempo * 1.5) % 2 == 0:
            pygame.draw.circle(self.sup, (220, 30, 30), (W - 262, 31), 7)
        self.texto("REC", 20, (W - 250, 20), negrita=True)
        idx = pt.militares.index(j) + 1 if j in pt.militares else 0
        self.texto(f"FT-07  CAM {idx:02d}", 18, (W - 20, 20), ancla="topright")
        self.texto(sello, 18, (W - 20, 44), ancla="topright")
        self.texto(n.gps, 14, (W - 20, 68), GRIS, "topright")

        self.texto(j.nombre.upper(), 20, (20, 18), negrita=True)
        self.texto(f"{pt.nombre_rol(j).upper()} · FUERZA DE TAREA CONJUNTA", 14, (20, 43), GRIS)
        mil = sum(m.activo for m in pt.militares)
        der = sum(m.vivo and m.derribado for m in pt.militares)
        nar = sum(x.activo for x in pt.narcos)
        rend = sum(x.vivo and (x.rendido or x.derribado) for x in pt.narcos)
        extra_m = f"  ·  derribados {der}" if der else ""
        self.texto(f"MILITARES {mil}/{len(pt.militares)}{extra_m}", 16, (20, 68), COLOR_EQUIPO[MILITARES])
        extra = f"  ·  fuera de combate {rend}" if rend else ""
        self.texto(f"NARCOS {nar}/{len(pt.narcos)}{extra}", 16, (20, 88), COLOR_EQUIPO[NARCOS])

        # registro de bajas
        y = 92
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

        if j.vivo and pt.estado == "jugando":
            if j.derribado:
                self._derribado(pt, j)
            else:
                self._estado_jugador(pt, j)

        # subtitulos
        for i, (nombre, txt, eq, _t) in enumerate(pt.subs[-3:]):
            col = COLOR_EQUIPO[eq]
            self.texto(f"{nombre}: {txt}", 18, (W / 2, H - 150 + i * 24), col, "center")
        if pt.prompt:
            self.texto(pt.prompt, 20, (W / 2, H / 2 + 70), AMARILLO, "center", True)
        if pt.t_mensaje > 0:
            self.texto(pt.mensaje, 30, (W / 2, H * 0.24), BLANCO, "center", True)
        if pt.estado == "caido":
            if pt.t_estado > 1.0:
                self.texto("SEÑAL PERDIDA", 44, (W / 2, H / 2 - 20), ROJO, "center", True)
                self.texto("buscando la siguiente cámara de la unidad...", 18, (W / 2, H / 2 + 25), GRIS, "center")
        if tab:
            self.marcador(pt)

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
        clave = j.arma.tipo.clave
        if clave == "tirador" and pt.ads > 0.85:
            r = int(H * 0.43)
            mascara = pygame.Surface((W, H), pygame.SRCALPHA)
            mascara.fill((0, 0, 0, 255))
            pygame.draw.circle(mascara, (0, 0, 0, 0), (W // 2, H // 2), r)
            self.sup.blit(mascara, (0, 0))
            pygame.draw.circle(self.sup, (10, 10, 10, 255), (W // 2, H // 2), r, 4)
            pygame.draw.line(self.sup, (10, 10, 10, 230), (W // 2 - r, H // 2), (W // 2 + r, H // 2), 2)
            pygame.draw.line(self.sup, (10, 10, 10, 230), (W // 2, H // 2 - r), (W // 2, H // 2 + r), 2)
            for k in range(1, 5):
                pygame.draw.line(self.sup, (10, 10, 10, 230), (W // 2 - 8, H // 2 + k * 22), (W // 2 + 8, H // 2 + k * 22), 2)
        elif clave in ("rifle", "subfusil") and pt.ads > 0.85:
            pygame.draw.circle(self.sup, (255, 40, 30, 120), (W // 2, H // 2), 5)
            pygame.draw.circle(self.sup, (255, 70, 50, 255), (W // 2, H // 2), 2)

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
        a = j.arma
        self.texto(a.tipo.nombre.upper(), 18, (W - 20, H - 80), BLANCO, "bottomright", True)
        if a.tipo.herramienta == "botiquin":
            self.texto(f"{a.cargador} usos", 28, (W - 20, H - 46), BLANCO, "bottomright", True)
        elif a.tipo.herramienta == "radio":
            t = pt.t_mortero[j.equipo]
            self.texto("LISTO" if t <= 0 else f"{int(t)} s", 28, (W - 20, H - 46),
                       (130, 210, 110) if t <= 0 else GRIS, "bottomright", True)
        elif a.recargando:
            self.texto("RECARGANDO", 26, (W - 20, H - 48), AMARILLO, "bottomright", True)
        else:
            col = ROJO if a.cargador <= a.tipo.cargador * 0.2 else BLANCO
            self.texto(f"{a.cargador} / {a.reserva}", 28, (W - 20, H - 46), col, "bottomright", True)
        self.texto(f"FRAG {j.frag} [G]   GAS {j.gas} [T]", 15, (W - 20, H - 22), GRIS, "bottomright")
        x = W - 20
        for i in range(len(j.armas) - 1, -1, -1):
            sel = i == j.idx_arma
            r = self.texto(str(i + 1), 15, (x, H - 104), AMARILLO if sel else (130, 130, 125), "bottomright", sel)
            x = r.left - 10

    def marcador(self, pt):
        W, H = self.w, self.h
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
        self.limpiar()
        W, H = self.w, self.h
        self.panel((0, 0, 600, H), 150)
        self.texto("THE WORST WAR", 54, (40, 40), (230, 70, 55), negrita=True)
        self.texto("Guerra contra el narco · escaramuza táctica", 17, (42, 105), GRIS)
        self.texto("Una vida por soldado. Si caes, tomas la cámara del siguiente.", 14, (42, 130), GRIS)
        nombre, desc = INFO_NIVELES[cfg["nivel"]]
        valores = [
            f"{cfg['nivel'] + 1}. {nombre}",
            str(cfg["militares"]),
            str(cfg["narcos"]),
            DIFICULTADES[cfg["dificultad"]],
            NOMBRES_ROL[cfg["rol"]],
        ]
        for i, (etq, val) in enumerate(zip(FILAS_MENU, valores)):
            y = 172 + i * 46
            activo = i == fila
            if activo:
                self.panel((30, y - 8, 540, 40), 130)
                pygame.draw.rect(self.sup, (230, 70, 55), (30, y - 8, 4, 40))
            self.texto(etq, 18, (48, y), BLANCO if activo else GRIS, negrita=activo)
            self.texto(f"◄  {val}  ►" if activo else val, 20, (555, y), AMARILLO if activo else BLANCO,
                       "topright", activo)
        self.texto(desc, 14, (48, 410), GRIS)
        self.texto(DESC_ROL[cfg["rol"]], 14, (48, 430), (175, 175, 168))
        if int(tiempo * 2) % 2 == 0:
            self.texto("ENTER para desplegar", 22, (48, 462), AMARILLO, negrita=True)
        self.texto("↑↓ elegir fila · ←→ cambiar (Shift: de 5 en 5) · Esc salir", 14, (48, 494), GRIS)
        for i, (k, d) in enumerate(CONTROLES):
            col = 40 if i < 9 else 315
            f = i % 9
            self.texto(f"{k:<12}{d}", 13, (col, 532 + f * 19), (175, 175, 168))
        if int(tiempo * 1.5) % 2 == 0:
            pygame.draw.circle(self.sup, (220, 30, 30), (W - 70, 31), 7)
        self.texto("REC", 20, (W - 58, 20), negrita=True)

    def pausa(self):
        W, H = self.w, self.h
        self.panel((0, 0, W, H), 150)
        self.texto("PAUSA", 52, (W / 2, H / 2 - 120), BLANCO, "center", True)
        self.texto("Esc  continuar   ·   R  reiniciar   ·   M  menú principal", 18, (W / 2, H / 2 - 60), GRIS, "center")
        for i, (k, d) in enumerate(CONTROLES):
            col = W / 2 - 330 if i < 9 else W / 2 + 20
            self.texto(f"{k:<12}{d}", 15, (col, H / 2 - 20 + (i % 9) * 24), (200, 200, 192))

    def fin(self, pt):
        W, H = self.w, self.h
        self.panel((0, 0, W, H), 170)
        gano = pt.estado == "victoria"
        self.texto("ZONA ASEGURADA" if gano else "MISIÓN FALLIDA", 56, (W / 2, 150), (130, 210, 110) if gano else ROJO,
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
            ("Bajas propias", f"{st['bajas_propias']} de {len(pt.militares)}"),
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

    def cargando(self, texto):
        self.limpiar()
        self.panel((0, 0, self.w, self.h), 255)
        self.texto(texto, 26, (self.w / 2, self.h / 2), BLANCO, "center", True)
