"""Soldado: lo comparten el jugador y los bots de ambos bandos."""
import math
import random

import numpy as np

from . import armeria, mallas, mallas_cuerpo
from .armas import ARMAS, Arma
from .config import MILITARES
from .mat import Rx, Ry, S, T, direccion
from .modelos import (apariencia_militar, apariencia_narco, apariencia_zombie, empaquetar, partes_brazos,
                      partes_pierna, partes_superiores, pieza)
from .roles import equipo_rol

APELLIDOS = ["Ramírez", "Hernández", "García", "López", "Martínez", "González", "Pérez", "Sánchez",
             "Torres", "Flores", "Rivera", "Gómez", "Díaz", "Cruz", "Morales", "Reyes", "Ortiz",
             "Castillo", "Vargas", "Mendoza", "Aguilar", "Rojas", "Navarro", "Salazar", "Romero",
             "Jiménez", "Ruiz", "Medina", "Guerrero", "Herrera", "Ríos", "Vega", "Campos", "Luna",
             "Ochoa", "Peña", "Ibarra", "Valdez", "Soto", "Cervantes"]
ALIAS = ["El Güero", "El Flaco", "El Gordo", "El Toro", "El Tigre", "El Zurdo", "El Chato", "El Pelón",
         "El Mudo", "El Compa", "El Kiko", "El Tano", "El Cholo", "El Bigotes", "El Chuy", "El Lalo",
         "El Primo", "El Gallo", "El Venado", "El Tejón", "El Coyote", "El Huesos", "El Ratón",
         "El Cuervo", "El Chivo", "El Pato", "El Gato", "El Negro", "El Pollo", "El Diablo", "El Chapo",
         "El Mono", "El Lobo", "El Charro", "El Tuerto", "El Mocho", "El Chino", "El Rana", "El Burro",
         "El Pájaro", "El Oso", "El Muerto"]

SOMBRA = (np.array([S(0.7, 0.01, 0.7)], dtype="f4"), np.array([(0.02, 0.02, 0.02, 0.0)], dtype="f4"))
SOMBRA_HD = (np.array([S(0.62, 0.01, 0.62)], dtype="f4"),
             np.array([mallas.color((0.03, 0.03, 0.03), 0.0, mallas_cuerpo.TIPOS["disco"])], dtype="f4"))
CARNE = (0.45, 0.05, 0.04)
HUESO = (0.85, 0.8, 0.72)

# munones (en el marco de cada grupo)
CABEZONES = [False]     # easter egg: cabezas gigantes (pinatas, alebrijes o codigo en el menu)
COAGULO = (0.22, 0.01, 0.01)
VISCERA = (0.55, 0.16, 0.18)
MUNON = {
    # cuello: carne desgarrada, columna asomando, jirones colgando
    "cabeza": empaquetar([pieza((0, 1.535, 0), (0.14, 0.05, 0.14), CARNE),
                          pieza((0, 1.515, 0), (0.17, 0.03, 0.16), COAGULO),
                          pieza((0, 1.6, -0.02), (0.045, 0.11, 0.045), HUESO),
                          pieza((0.03, 1.57, 0.04), (0.03, 0.05, 0.03), (0.6, 0.1, 0.1)),
                          pieza((-0.05, 1.5, 0.07), (0.04, 0.07, 0.02), CARNE),
                          pieza((0.06, 1.49, -0.06), (0.035, 0.08, 0.02), COAGULO)]),
    "brazo_d": empaquetar([pieza((-0.21, 0, 0), (0.13, 0.13, 0.13), CARNE),
                           pieza((-0.24, -0.06, 0.02), (0.04, 0.12, 0.04), HUESO),
                           pieza((-0.2, -0.09, -0.03), (0.06, 0.08, 0.03), COAGULO)]),
    "brazo_i": empaquetar([pieza((0.21, 0, 0), (0.13, 0.13, 0.13), CARNE),
                           pieza((0.24, -0.06, 0.02), (0.04, 0.12, 0.04), HUESO),
                           pieza((0.2, -0.09, -0.03), (0.06, 0.08, 0.03), COAGULO)]),
    "pierna": empaquetar([pieza((0, -0.03, 0), (0.18, 0.08, 0.2), CARNE),
                          pieza((0, -0.12, 0.01), (0.05, 0.14, 0.05), HUESO),
                          pieza((0.05, -0.1, -0.05), (0.07, 0.1, 0.03), COAGULO),
                          pieza((-0.06, -0.09, 0.05), (0.05, 0.09, 0.03), (0.6, 0.1, 0.1))]),
}
# entranas colgando de un torso abierto (marco "sup")
EVISCERADO = empaquetar([
    pieza((0, 1.0, 0.13), (0.24, 0.2, 0.05), COAGULO),
    pieza((0.03, 0.97, 0.17), (0.09, 0.07, 0.07), VISCERA),
    pieza((-0.05, 0.92, 0.19), (0.1, 0.06, 0.06), (0.62, 0.2, 0.22)),
    pieza((0.06, 0.86, 0.2), (0.06, 0.12, 0.06), VISCERA),
    pieza((-0.02, 0.78, 0.22), (0.05, 0.12, 0.05), (0.5, 0.12, 0.14)),
    pieza((0.04, 0.7, 0.21), (0.05, 0.1, 0.05), VISCERA),
    pieza((-0.07, 1.04, 0.15), (0.03, 0.05, 0.08), HUESO),
    pieza((0.08, 1.06, 0.15), (0.03, 0.05, 0.08), HUESO),
])
# puntos de los chorros de sangre: (marco, punto local)
PUNTO_CHORRO = {"cabeza": ("sup", (0, 1.56, 0)), "brazo_d": ("brazos", (-0.22, 0, 0)),
                "brazo_i": ("brazos", (0.22, 0, 0)), "pierna_d": ("base", (-0.1, 0.9, 0)),
                "pierna_i": ("base", (0.1, 0.9, 0))}


class Soldado:
    def __init__(self, equipo, x, z, yaw, nombre, clase, rol, y_fija=None, mult_reserva=1,
                 arsenal="estandar", primaria=""):
        self.equipo = equipo
        self.nombre = nombre
        self.clase = clase            # fusilero | medico | granadero | comandante
        self.rol = rol                # comportamiento de IA: militar | guardian | rondador
        self.x, self.z = float(x), float(z)
        self.y = 0.0 if y_fija is None else float(y_fija)
        self.estatico = y_fija is not None
        self.yaw = float(yaw)
        self.pitch = 0.0
        self.pitch_vis = 0.0
        if clase == "zombie":
            self.ap = apariencia_zombie()
        else:
            self.ap = apariencia_militar(clase) if equipo == MILITARES else apariencia_narco(clase)
        sup = partes_superiores(self.ap)
        self.m_torso = empaquetar(sup["torso"])
        self.m_cabeza = empaquetar(sup["cabeza"])
        self.m_pierna = empaquetar(partes_pierna(self.ap))
        self._brazos = {}
        eq = equipo_rol(equipo, clase, self.estatico, arsenal, primaria)
        self.armas = [Arma(ARMAS[k], mult_reserva) for k in eq["armas"]]
        if armeria.BOTS:
            armeria.variar_bot(self)
        self.idx_arma = eq["primaria"]
        self.frag = eq["frag"]
        self.gas = eq["gas"]
        self.vendas = eq["vendas"]
        self.chaleco = self.ap.chaleco is not None
        self.casco = self.ap.casco is not None
        self.vida = 100.0
        self.vivo = True
        self.t_muerte = 0.0
        self.caida_dir = 1
        self.rendido = False
        self.arrestado = False
        # heridas
        self.derribado = False
        self.t_desangre = 0.0
        self.t_levantar = 0.0
        self.sangrado = 0.0
        self.t_goteo = 0.0
        self.t_quejido = random.uniform(2, 5)
        self.ult_atacante = None
        # gore
        self.perdidos = set()
        self.heridas = []          # (punto local en el marco "sup", tamano): manchas en el cuerpo
        self.eviscerado = False
        self.desintegrado = False
        self.chorros = []             # [parte, tiempo restante]
        self._cache = None
        # acciones con duracion: dict(tipo, t, total, obj)
        self.accion = None
        self.agachado = False
        self.agachado_vis = 0.0
        self.corriendo = False
        self.vx = self.vz = 0.0
        self.vel_obj = 0.0
        self.fase = random.uniform(0, 6.28)
        self.ang_pierna = 0.0
        self.en_gas = 0.0
        self.supresion = 0.0
        self.t_voz = 0.0
        self.t_dolor = 0.0
        self.t_tos = random.uniform(1, 2)
        self.t_cambio = 0.0
        self.retroceso = 0.0
        self.es_jugador = False
        self.ia = None
        self.mult_vel = 1.0
        self.vehiculo = None          # vehiculo en el que va montado
        self.asiento = -1
        self.escuadra = None
        self.t_muerto = 0.0

    # --------------------------------------------------------------- estado
    @property
    def arma(self):
        return self.armas[self.idx_arma]

    @property
    def activo(self):
        """Puede combatir: vivo, en pie y no rendido."""
        return self.vivo and not self.derribado and not self.rendido and not self.arrestado

    @property
    def oculto(self):
        """Dentro de un vehiculo sin asomarse (conductor o pasajero): no recibe balas directas."""
        v = self.vehiculo
        return v is not None and self.asiento != v.idx_artillero

    @property
    def tendido(self):
        return (not self.vivo) or self.derribado

    def idx_de(self, clave):
        for i, a in enumerate(self.armas):
            if a.tipo.clave == clave:
                return i
        return None

    def arma_de(self, clave):
        i = self.idx_de(clave)
        return None if i is None else self.armas[i]

    def cambiar_arma(self, idx):
        if 0 <= idx < len(self.armas) and idx != self.idx_arma:
            self.arma.cancelar_recarga()
            self.idx_arma = idx
            self.t_cambio = 0.45
            return True
        return False

    def arma_con_municion(self):
        for i, a in enumerate(self.armas):
            if a.tipo.herramienta or a.tipo.proyectil:
                continue
            if a.cargador > 0 or a.reserva > 0:
                return i
        return None

    def postura(self):
        return 1.0 if (self.rendido or self.arrestado) else self.agachado_vis

    def altura_cuerpo(self):
        return 1.85 - 0.48 * self.postura()

    def _punto_tendido(self, local):
        return (self.base() @ np.array((*local, 1.0)))[:3].astype("f8")

    def ojo(self):
        if self.tendido:
            return self._punto_tendido((0, 1.6, 0.08))
        return np.array((self.x, self.y + 1.6 - 0.48 * self.postura(), self.z))

    def pecho(self):
        if self.tendido:
            return self._punto_tendido((0, 1.2, 0))
        return np.array((self.x, self.y + 1.22 - 0.42 * self.postura(), self.z))

    def adelante(self):
        return math.sin(self.yaw), math.cos(self.yaw)

    def derecha(self):
        return -math.cos(self.yaw), math.sin(self.yaw)

    def direccion(self):
        return direccion(self.yaw, self.pitch)

    # --------------------------------------------------------------- fisica
    def mover(self, fis, dx, dz, dt, velocidad):
        if self.vehiculo is not None:
            self.vx = self.vz = 0.0
            self.vel_obj = 0.0
            return False
        if self.accion is not None or self.tendido:
            dx = dz = 0.0
            velocidad = 0.0
        velocidad *= self.mult_vel
        tx, tz = dx * velocidad, dz * velocidad
        a = min(1.0, dt * 10)
        self.vx += (tx - self.vx) * a
        self.vz += (tz - self.vz) * a
        self.vel_obj = velocidad
        if self.estatico:
            self.vx = self.vz = 0.0
        elif abs(self.vx) + abs(self.vz) > 1e-3:
            self.x, self.z = fis.mover(self.x, self.z, self.y, 0.32, self.vx * dt, self.vz * dt)
            self.y = fis.altura(self.x, self.z)
        else:
            self.vx = self.vz = 0.0
        vel = math.hypot(self.vx, self.vz)
        paso_ant = math.floor(self.fase / math.pi)
        self.fase += vel * dt * 2.7
        self.ang_pierna = math.sin(self.fase) * min(vel / 3.0, 1.2) * 0.6
        return math.floor(self.fase / math.pi) != paso_ant and vel > 0.8

    def actualizar(self, dt):
        self.arma.actualizar(dt)
        obj = 1.0 if (self.agachado or self.accion is not None) else 0.0
        self.agachado_vis += (obj - self.agachado_vis) * min(1.0, dt * 8)
        self.pitch_vis += (self.pitch - self.pitch_vis) * min(1.0, dt * 15)
        self.en_gas = max(0.0, self.en_gas - dt * 0.35)
        self.supresion = max(0.0, self.supresion - dt * 0.4)
        self.t_voz = max(0.0, self.t_voz - dt)
        self.t_dolor = max(0.0, self.t_dolor - dt)
        self.t_cambio = max(0.0, self.t_cambio - dt)
        self.t_levantar = max(0.0, self.t_levantar - dt)
        self.retroceso *= math.exp(-dt * 5)
        if self.vivo and not self.derribado and self.sangrado > 0:
            self.vida -= self.sangrado * dt
        if self.derribado and not self.arrestado:
            self.t_desangre -= dt
        if self.tendido:
            self.t_muerte += dt
        for c in self.chorros:
            c[1] -= dt
        if self.chorros:
            self.chorros = [c for c in self.chorros if c[1] > 0]

    # --------------------------------------------------------------- impacto
    def lejos_de_rayo(self, o, d, maxd):
        """Descarte barato antes de la interseccion exacta."""
        vx, vy, vz = self.x - o[0], self.y + 0.9 - o[1], self.z - o[2]
        t = vx * d[0] + vy * d[1] + vz * d[2]
        if t < -2.0 or t > maxd + 2.0:
            return True
        return vx * vx + vy * vy + vz * vz - t * t > 5.5

    def rayo(self, o, d, maxd=1e9):
        """Interseccion rayo-cuerpo. De pie: caja vertical; derribado: caja tendida en el suelo."""
        if not self.vivo or self.lejos_de_rayo(o, d, maxd):
            return None
        if self.derribado:
            c, s = math.cos(self.yaw), math.sin(self.yaw)
            ox, oy, oz = o[0] - self.x, o[1] - self.y, o[2] - self.z
            lo = (c * ox - s * oz, oy, s * ox + c * oz)
            ld = (c * d[0] - s * d[2], d[1], s * d[0] + c * d[2])
            z0, z1 = (0.0, 1.8) if self.caida_dir > 0 else (-1.8, 0.0)
            mins, maxs = (-0.32, 0.0, z0), (0.32, 0.45, z1)
            o, d = lo, ld
        else:
            r = 0.28
            mins = (self.x - r, self.y, self.z - r)
            maxs = (self.x + r, self.y + self.altura_cuerpo(), self.z + r)
        tmin, tmax = 0.0, 1e9
        for k in range(3):
            if abs(d[k]) < 1e-9:
                if o[k] < mins[k] or o[k] > maxs[k]:
                    return None
            else:
                t1 = (mins[k] - o[k]) / d[k]
                t2 = (maxs[k] - o[k]) / d[k]
                if t1 > t2:
                    t1, t2 = t2, t1
                tmin = max(tmin, t1)
                tmax = min(tmax, t2)
                if tmin > tmax:
                    return None
        return tmin

    def zona_impacto(self, punto):
        if self.derribado:
            c, s = math.cos(self.yaw), math.sin(self.yaw)
            lz = (s * (punto[0] - self.x) + c * (punto[2] - self.z)) * self.caida_dir
            return "cabeza" if lz > 1.45 else ("torso" if lz > 0.85 else "piernas")
        rel = (punto[1] - self.y) / self.altura_cuerpo()
        return "cabeza" if rel > 0.84 else ("torso" if rel > 0.47 else "piernas")

    # --------------------------------------------------------------- modelo
    def clave_brazos(self):
        if self.arrestado:
            return "arrestado"
        if self.tendido:
            return "tendido"
        pose = getattr(self, "pose", None)
        if pose:
            return pose
        if self.rendido:
            return "rendido"
        return self.arma.tipo.modelo or self.arma.tipo.clave

    def brazos(self, primera=False):
        """Devuelve ({grupo: (M, C) | None}, boca, mira)."""
        llave = (self.clave_brazos(), primera)
        if llave not in self._brazos:
            grupos, boca, mira = partes_brazos(self.ap, llave[0], primera)
            emp = {k: (empaquetar(v) if v else None) for k, v in grupos.items()}
            self._brazos[llave] = (emp, boca, mira)
        return self._brazos[llave]

    def brazos_juntos(self, primera=False):
        g, boca, mira = self.brazos(primera)
        partes = [v for v in g.values() if v is not None]
        return (np.concatenate([p[0] for p in partes]), np.concatenate([p[1] for p in partes])), boca, mira

    def base(self):
        m = T(self.x, self.y, self.z) @ Ry(self.yaw)
        if self.tendido:
            k = min(1.0, self.t_muerte / 0.6)
            a = k * k
            m = m @ T(0, 0.13 * a, 0) @ Rx(self.caida_dir * a * 1.52)
        elif self.t_levantar > 0:
            a = (self.t_levantar / 0.6) ** 2
            m = m @ T(0, 0.13 * a, 0) @ Rx(self.caida_dir * a * 1.52)
        return m

    def matriz_sup(self, base=None):
        b = self.base() if base is None else base
        return b @ T(0, -0.42 * self.postura(), 0)

    def matriz_brazos(self, base=None):
        b = self.base() if base is None else base
        pitch = 0.0 if (self.rendido or self.arrestado or self.tendido) else self.pitch_vis
        return b @ T(0, -0.42 * self.postura(), 0) @ T(0, 1.42, 0) @ Rx(-pitch)

    def matriz_pierna(self, lado, base=None):
        """lado=+1 es la pierna izquierda (+X), lado=-1 la derecha (-X)."""
        b = self.base() if base is None else base
        ag = self.postura()
        k = 1.0 - 0.5 * ag
        ang = self.ang_pierna if (self.vivo and not self.tendido) else 0.0
        a = ang if lado > 0 else -ang
        return b @ T(0.1 * lado, 0.92 - 0.42 * ag, 0) @ Rx(a) @ S(1, k, 1)

    def marco(self, nombre, base=None):
        b = self.base() if base is None else base
        if nombre == "sup":
            return self.matriz_sup(b)
        if nombre == "brazos":
            return self.matriz_brazos(b)
        if nombre == "pierna_d":
            return self.matriz_pierna(-1, b)
        if nombre == "pierna_i":
            return self.matriz_pierna(1, b)
        return b

    def boca(self):
        _, boca, _ = self.brazos()
        return (self.matriz_brazos() @ np.array((*boca, 1.0), dtype="f4"))[:3].astype("f8")

    def matrices(self):
        if self.desintegrado:
            return None, None
        # los cadaveres ya caidos no cambian: se guarda el resultado
        quieto = not self.vivo and self.t_muerte > 0.7
        if quieto and self._cache is not None and self._cache[0] == len(self.perdidos) \
                and self._cache[2:] == (len(self.heridas), self.eviscerado):
            return self._cache[1]
        res = self._matrices()
        self._cache = (len(self.perdidos), res) if quieto else None
        if quieto:
            self._cache = (len(self.perdidos), res, len(self.heridas), self.eviscerado)
        return res

    def _matrices(self):
        b = self.base()
        sup = self.matriz_sup(b)
        Ms = [sup @ self.m_torso[0]]
        Cs = [self.m_torso[1]]
        if "cabeza" in self.perdidos:
            Ms.append(sup @ MUNON["cabeza"][0])
            Cs.append(MUNON["cabeza"][1])
        elif CABEZONES[0]:
            Ms.append(sup @ T(0, 1.5, 0) @ S(2.3, 2.3, 2.3) @ T(0, -1.5, 0) @ self.m_cabeza[0])
            Cs.append(self.m_cabeza[1])
        else:
            Ms.append(sup @ self.m_cabeza[0])
            Cs.append(self.m_cabeza[1])
        for lado, nombre in ((1, "pierna_i"), (-1, "pierna_d")):
            L = self.matriz_pierna(lado, b)
            m = MUNON["pierna"] if nombre in self.perdidos else self.m_pierna
            Ms.append(L @ m[0])
            Cs.append(m[1])
        grupos, _, _ = self.brazos()
        MB = self.matriz_brazos(b)
        sin_arma = "brazo_d" in self.perdidos or "brazo_i" in self.perdidos
        for nombre in ("brazo_d", "brazo_i", "arma"):
            if nombre in self.perdidos:
                m = MUNON.get(nombre)
            elif nombre == "arma" and sin_arma:
                m = None
            else:
                m = grupos.get(nombre)
            if m is not None:
                Ms.append(MB @ m[0])
                Cs.append(m[1])
        if self.eviscerado and not self.desintegrado:
            Ms.append(sup @ EVISCERADO[0])
            Cs.append(EVISCERADO[1])
        if self.heridas:
            Ms.append(np.stack([sup @ T(*p) @ S(t, t, t * 0.6) for p, t in self.heridas]).astype("f4"))
            Cs.append(np.array([(0.25 + 0.15 * (k % 3) * 0.3, 0.01, 0.01, 0.0)
                                for k in range(len(self.heridas))], dtype="f4"))
        if self.vivo and not self.tendido:
            som = SOMBRA_HD if mallas.ACTIVO else SOMBRA
            Ms.append(T(self.x, self.y + 0.015, self.z) @ som[0])
            Cs.append(som[1])
        return np.concatenate(Ms), np.concatenate(Cs)

    def grupo_local(self, nombre):
        """(M, C) y marco del grupo, para convertirlo en un trozo suelto."""
        if nombre == "cabeza":
            return self.m_cabeza, "sup", np.array((0, 1.65, 0.0))
        if nombre == "torso":
            return self.m_torso, "sup", np.array((0, 1.15, 0.0))
        if nombre in ("pierna_d", "pierna_i"):
            return self.m_pierna, nombre, np.array((0, -0.45, 0.0))
        grupos, _, _ = self.brazos()
        g = grupos.get(nombre)
        if g is None:
            return None, None, None
        centro = np.array((-0.25, -0.2, 0.15)) if nombre == "brazo_d" else (
            np.array((0.25, -0.2, 0.15)) if nombre == "brazo_i" else np.array((-0.1, -0.08, 0.35)))
        return g, "brazos", centro
