"""Modo conquista (tipo Ravenfield): puntos de control, tickets, oleadas de refuerzos y escuadras con objetivos."""
import math
import random

from .config import MILITARES, NARCOS

LETRAS = "ABCDEFGHIJKL"
VEL_CAPTURA = 0.07          # fraccion por segundo con un solo soldado
OLEADA = 7.0                # segundos entre oleadas de refuerzos
SANGRIA = 6.0               # segundos por ticket perdido cuando el rival domina el mapa


class Punto:
    def __init__(self, i, d):
        self.i = i
        self.nombre = d["nombre"]
        self.x, self.z = float(d["x"]), float(d["z"])
        self.radio = float(d.get("radio", 12.0))
        self.base = bool(d.get("base", False))
        self.dueno = d.get("dueno")
        self.progreso = {MILITARES: 1.0, NARCOS: -1.0}.get(self.dueno, 0.0)
        self.letra = ""
        self.presentes = {MILITARES: 0, NARCOS: 0}
        self.campo = None
        self.campo_veh = None

    @property
    def disputado(self):
        return self.presentes[MILITARES] > 0 and self.presentes[NARCOS] > 0


class Escuadra:
    def __init__(self, equipo, n):
        self.equipo = equipo
        self.n = n
        self.miembros = []
        self.objetivo = None         # indice de punto
        self.t_eval = 0.0
        self.defensa = False


class Conquista:
    def __init__(self, pt, tickets, activo=True):
        self.pt = pt
        self.activo = activo        # False en escaramuza: solo navegacion y objetivos de las escuadras
        n = pt.nivel
        datos = n.puntos or [dict(nombre="Centro", x=n.centro[0], z=n.centro[1], radio=14, dueno=None)]
        self.puntos = [Punto(i, d) for i, d in enumerate(datos)]
        k = 0
        for p in self.puntos:
            if not p.base:
                p.letra = LETRAS[k % len(LETRAS)]
                k += 1
        self.tickets = {MILITARES: tickets, NARCOS: tickets}
        self.tickets_ini = tickets
        self.t_oleada = {MILITARES: 2.0, NARCOS: 2.0}
        self.t_sangria = 0.0
        self.t_escuadras = 0.0
        self.escuadras = {MILITARES: [], NARCOS: []}
        nav = pt.nav
        for p in self.puntos:
            p.campo = nav.campo(p.x, p.z)

    # --------------------------------------------------------------- consultas
    def base(self, equipo):
        for p in self.puntos:
            if p.base and p.dueno == equipo:
                return p
        propios = [p for p in self.puntos if p.dueno == equipo]
        return propios[0] if propios else self.puntos[0]

    def propios(self, equipo):
        return [p for p in self.puntos if p.dueno == equipo]

    def campo_veh(self, p):
        if p.campo_veh is None:
            p.campo_veh = self.pt.nav.campo(p.x, p.z, self.pt.nav.libre_vehiculos())
        return p.campo_veh

    def punto_cercano(self, x, z, filtro=None):
        cand = [p for p in self.puntos if filtro is None or filtro(p)]
        if not cand:
            return None
        return min(cand, key=lambda p: (p.x - x) ** 2 + (p.z - z) ** 2)

    def siguiente(self, p, x, z, vehiculo=False, pasos=8):
        campo = self.campo_veh(p) if vehiculo else p.campo
        return self.pt.nav.siguiente(campo, x, z, pasos)

    def puntos_para_aparecer(self, equipo):
        """Puntos propios no disputados (la base siempre)."""
        return [p for p in self.puntos if p.dueno == equipo and (p.base or not p.disputado)]

    # --------------------------------------------------------------- captura
    def actualizar(self, dt):
        pt = self.pt
        for p in self.puntos:
            p.presentes = {MILITARES: 0, NARCOS: 0}
        r2max = max(p.radio for p in self.puntos) ** 2
        for s in pt.soldados:
            if not s.activo:
                continue
            for p in self.puntos:
                dx, dz = s.x - p.x, s.z - p.z
                d2 = dx * dx + dz * dz
                if d2 < r2max and d2 < p.radio * p.radio:
                    p.presentes[s.equipo] += 1
        if not self.activo:
            return
        for p in self.puntos:
            if p.base:
                continue
            m, n = p.presentes[MILITARES], p.presentes[NARCOS]
            if m == n:
                continue
            equipo = MILITARES if m > n else NARCOS
            signo = 1.0 if equipo == MILITARES else -1.0
            ventaja = abs(m - n)
            vel = VEL_CAPTURA * (1 + 0.35 * min(ventaja - 1, 5))
            antes = p.progreso
            p.progreso = max(-1.0, min(1.0, p.progreso + signo * vel * dt))
            if p.dueno is not None and p.dueno != equipo and p.progreso * signo >= 0 > antes * signo:
                perdedor = p.dueno
                p.dueno = None
                pt.evento_punto(p, None, perdedor)
            if p.dueno is None and abs(p.progreso) >= 1.0:
                p.dueno = equipo
                pt.evento_punto(p, equipo, None)
        # sangria de tickets: quien domina la mayoria de puntos desangra al otro
        neutros = [p for p in self.puntos if not p.base]
        if neutros:
            dm = sum(1 for p in neutros if p.dueno == MILITARES)
            dn = sum(1 for p in neutros if p.dueno == NARCOS)
            dominante = None
            if dm > len(neutros) / 2 and dn < dm:
                dominante = MILITARES
            elif dn > len(neutros) / 2 and dm < dn:
                dominante = NARCOS
            if dominante is not None:
                self.t_sangria += dt * (2.0 if (dm if dominante == MILITARES else dn) == len(neutros) else 1.0)
                if self.t_sangria >= SANGRIA:
                    self.t_sangria = 0.0
                    otro = NARCOS if dominante == MILITARES else MILITARES
                    self.tickets[otro] = max(0, self.tickets[otro] - 1)
            else:
                self.t_sangria = 0.0

    # --------------------------------------------------------------- escuadras
    def armar_escuadras(self, equipo, soldados, tam=5):
        """Agrupa a los soldados vivos en escuadras; los nuevos entran a la que tenga menos."""
        lista = self.escuadras[equipo]
        for e in lista:
            e.miembros = [s for s in e.miembros if s.vivo]
        sin = [s for s in soldados if s.vivo and s.escuadra is None]
        for s in sin:
            abiertas = [e for e in lista if len(e.miembros) < tam]
            if not abiertas:
                e = Escuadra(equipo, len(lista) + 1)
                lista.append(e)
            else:
                e = min(abiertas, key=lambda e: len(e.miembros))
            e.miembros.append(s)
            s.escuadra = e
        self.escuadras[equipo] = [e for e in lista if e.miembros]

    def evaluar(self, dt):
        self.t_escuadras -= dt
        if self.t_escuadras > 0:
            return
        self.t_escuadras = 1.0
        for equipo in (MILITARES, NARCOS):
            for k, e in enumerate(self.escuadras[equipo]):
                e.t_eval -= 1.0
                obj = self.puntos[e.objetivo] if e.objetivo is not None else None
                cumplido = obj is not None and obj.dueno == equipo and not obj.disputado and not e.defensa
                if e.t_eval <= 0 or obj is None or cumplido:
                    self._elegir(e, k)

    def _elegir(self, e, k):
        equipo = e.equipo
        vivos = [s for s in e.miembros if s.vivo]
        if not vivos:
            return
        cx = sum(s.x for s in vivos) / len(vivos)
        cz = sum(s.z for s in vivos) / len(vivos)
        otro = NARCOS if equipo == MILITARES else MILITARES
        e.t_eval = random.uniform(18, 30)
        if not self.activo:
            # escaramuza: los militares van al punto mas cercano a narcos vivos; los narcos defienden
            if equipo == MILITARES:
                objetivos = [s for s in self.pt.soldados if s.equipo == otro and s.activo]
                if objetivos:
                    t = min(objetivos, key=lambda s: (s.x - cx) ** 2 + (s.z - cz) ** 2)
                    p = self.punto_cercano(t.x, t.z)
                    e.objetivo, e.defensa = p.i, False
                    e.t_eval = 10.0
            return
        # defensa de un punto propio atacado
        atacados = [p for p in self.puntos if p.dueno == equipo and not p.base and p.presentes[otro] > 0]
        if atacados and (k % 3 == 2 or random.random() < 0.35):
            p = min(atacados, key=lambda p: (p.x - cx) ** 2 + (p.z - cz) ** 2)
            e.objetivo, e.defensa = p.i, True
            e.t_eval = 15.0
            return
        ajenos = [p for p in self.puntos if p.dueno != equipo and not p.base]
        if not ajenos:
            # todo capturado: defender puntos propios cercanos al enemigo
            propios = [p for p in self.puntos if p.dueno == equipo and not p.base]
            if propios:
                b = self.base(otro)
                p = sorted(propios, key=lambda p: (p.x - b.x) ** 2 + (p.z - b.z) ** 2)[k % len(propios)]
                e.objetivo, e.defensa = p.i, True
            return
        orden = sorted(ajenos, key=lambda p: (p.x - cx) ** 2 + (p.z - cz) ** 2)
        # repartir: la mayoria al mas cercano, algunas al segundo o tercero (flanqueo de objetivos)
        r = random.random()
        idx = 0 if r < 0.55 else (1 if r < 0.85 else 2)
        p = orden[min(idx, len(orden) - 1)]
        e.objetivo, e.defensa = p.i, False
