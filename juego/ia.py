"""Inteligencia artificial de los bots (militares y narcos)."""
import math
import random

from .config import MILITARES, NARCOS
from .mat import direccion

FRASES = {
    "ve_narco": ["¡Ahí vienen los guachos!", "¡Son los militares!", "¡Échenles bala!", "¡Contra, contra!",
                 "¡Ya llegaron, plebes!"],
    "ve_mil": ["¡Contacto al frente!", "¡Enemigo a la vista!", "¡Objetivo armado!", "¡Contacto!"],
    "recarga": ["¡Recargando!", "¡Cúbranme, recargo!"],
    "granada": ["¡Granada!", "¡Granada, al suelo!"],
    "herido_narco": ["¡Me dieron!", "¡Ay, cabrón!", "¡Estoy herido!"],
    "herido_mil": ["¡Estoy herido!", "¡Me dieron!", "¡Impacto, sigo operando!"],
    "rinde": ["¡No dispare! ¡Me rindo!", "¡Ya estuvo, ya estuvo!", "¡No me mate, jefe!", "¡Me rindo!"],
    "niega": ["¡Nunca, guacho!", "¡Aquí no se rinde nadie!", "¡Vénganse pues!"],
    "traicion": ["¡Ahí les va, guachos!", "¡Sorpresa!"],
    "gas": ["¡No veo nada!", "¡Me arde!"],
    "caido": ["¡Hombre caído!", "¡Perdimos a uno!"],
    "abatido": ["¡Objetivo abatido!", "¡Uno menos!"],
    "medico": ["¡Médico! ¡Necesito un médico!", "¡Me dieron, me desangro!", "¡Ayúdenme, estoy herido!",
               "¡Doc! ¡Por aquí!"],
    "voy": ["¡Voy, aguanta!", "¡Te cubro, ya voy!", "¡Médico en camino!", "¡Resiste, compa!"],
    "reanima": ["¡Te tengo, levántate!", "¡Ya estás, a pelear!", "Respira... ¡arriba!", "¡Listo, de pie!"],
    "comandante": ["¡Cayó el comandante!", "¡Perdimos al teniente!"],
    "mortero": ["¡Fuego de mortero en mi marca!", "¡Base, solicito mortero, ya!", "¡Mortero, cinco disparos!"],
    "lanzador": ["¡Lanzador!", "¡Cuarenta milímetros, fuera!", "¡Bazucazo!", "¡Ahí va el cohete!"],
}


class EstadoIA:
    def __init__(self, rol, x, z, yaw):
        self.rol = rol                # guardian | rondador | militar
        self.objetivo = None
        self.ult_pos = None
        self.t_sin_ver = 99.0
        self.t_reaccion = 0.0
        self.t_percibir = random.uniform(0, 0.3)
        self.ruta = []
        self.t_ruta = 0.0
        self.destino = None
        self.t_rafaga = 0.0
        self.balas_rafaga = 0
        self.guardia = (x, z)
        self.yaw_guardia = yaw
        self.t_mirar = random.uniform(0, 3)
        self.yaw_obj = yaw
        self.t_huir = 0.0
        self.huir_de = (x, z)
        self.t_granada = random.uniform(8, 18)
        self.t_atasco = 0.0
        self.pos_ant = (x, z)
        self.t_lateral = 0.0
        self.lateral = 0
        self.alerta = 0.0
        self.t_rendicion = 0.0
        self.t_arresto = 0.0
        self.agacharse = random.random() < 0.6
        self.t_paseo = random.uniform(2, 6)
        self.aura = False
        self.usar_lanzador = False
        self.t_lanzador = random.uniform(3, 8)
        self.t_volver = 0.0
        self.t_aviso = 0.0
        self.t_mortero = random.uniform(5, 15)


def _ang(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def orientar(b, yaw_obj, pitch_obj, dt, vel=4.0):
    paso = vel * dt
    dif = _ang(yaw_obj - b.yaw)
    b.yaw += max(-paso, min(paso, dif))
    if pitch_obj is not None:
        dp = pitch_obj - b.pitch
        b.pitch += max(-paso, min(paso, dp))
    return abs(_ang(yaw_obj - b.yaw))


def actualizar(b, pt, dt):
    ia = b.ia
    if b.rendido or b.arrestado:
        _rendido(b, pt, dt)
        return
    ia.t_sin_ver += dt
    ia.t_reaccion -= dt
    ia.t_granada -= dt
    ia.t_rafaga -= dt
    ia.t_percibir -= dt
    ia.t_lanzador -= dt
    ia.t_aviso -= dt
    ia.t_mortero -= dt
    if ia.t_percibir <= 0:
        k = 1.0 if len(pt.soldados) < 40 else 1.6
        ia.t_percibir = random.uniform(0.18, 0.3) * k
        _percibir(b, pt)
        _oir(b, pt)
        ia.aura = pt.comandante_cerca(b)

    # accion en curso (reanimar, curar, vendarse): quieto hasta terminar
    if b.accion is not None:
        a = b.accion
        if a["tipo"] in ("vendar", "autocurar") and ia.objetivo is not None and ia.t_sin_ver < 0.4:
            b.accion = None
        else:
            obj = a["obj"]
            if obj is not None:
                orientar(b, math.atan2(obj.x - b.x, obj.z - b.z), -0.5, dt, 5)
            b.mover(pt.fis, 0, 0, dt, 0)
            return

    if ia.t_volver > 0:
        ia.t_volver -= dt
        if ia.t_volver <= 0:
            i = b.arma_con_municion()
            if i is not None:
                b.cambiar_arma(i)

    if not b.estatico:
        for px, pz, radio in pt.peligros():
            dx, dz = b.x - px, b.z - pz
            if dx * dx + dz * dz < radio * radio:
                if ia.t_huir <= 0 and random.random() < 0.6:
                    pt.decir(b, random.choice(FRASES["granada"]))
                ia.t_huir = 1.8
                ia.huir_de = (px, pz)
        if b.equipo == NARCOS and b.en_gas > 0.35:
            nube = pt.nube_cercana(b)
            if nube is not None:
                ia.t_huir = max(ia.t_huir, 0.8)
                ia.huir_de = (nube.p[0], nube.p[2])

    if ia.t_huir > 0 and not b.estatico:
        ia.t_huir -= dt
        dx, dz = b.x - ia.huir_de[0], b.z - ia.huir_de[1]
        d = math.hypot(dx, dz) or 1.0
        b.agachado = False
        orientar(b, math.atan2(dx, dz), 0.0, dt, 8)
        pt.paso(b, b.mover(pt.fis, dx / d, dz / d, dt, 4.6))
        ia.ruta = []
        return

    obj = ia.objetivo
    if obj is not None and not obj.activo:
        ia.objetivo = obj = None
    en_combate = obj is not None and ia.t_sin_ver < 0.8
    cerca = en_combate and (obj.x - b.x) ** 2 + (obj.z - b.z) ** 2 < 100
    if b.clase == "medico" and not b.estatico and not cerca and _medico(b, pt, dt, en_combate):
        _atasco(b, dt)
        return
    if not en_combate and _cuidarse(b, pt):
        b.mover(pt.fis, 0, 0, dt, 0)
        return
    if en_combate:
        _combatir(b, pt, dt, obj)
    elif ia.ult_pos is not None and ia.t_sin_ver < 20:
        _buscar(b, pt, dt)
    else:
        ia.ult_pos = None
        _ocioso(b, pt, dt)
    _atasco(b, dt)


# ------------------------------------------------------------------ percepcion
def _percibir(b, pt):
    ia = b.ia
    ojo = b.ojo()
    rango = pt.nivel.vista * (1.3 if b.estatico else 1.0)
    fx, fz = b.adelante()
    cand = []
    for e in pt.soldados:
        if e.equipo == b.equipo or not e.activo:
            continue
        dx, dz = e.x - b.x, e.z - b.z
        d = math.hypot(dx, dz)
        r = rango * (1.6 if (e.es_jugador and pt.linterna) else 1.0)
        if d > r:
            continue
        if d > 4:
            umbral = 0.3 if ia.alerta > 0 else 0.5
            if (dx * fx + dz * fz) / d < umbral:
                continue
        cand.append((d, id(e), e))
    cand.sort()
    mejor = None
    # solo se prueban rayos de vision contra los 3 mas cercanos (rendimiento con muchos bots)
    for d, _, e in cand[:3]:
        if pt.linea_vista(ojo, e.pecho()) or pt.linea_vista(ojo, e.ojo()):
            mejor = e
            break
    if mejor is not None:
        if ia.objetivo is not mejor or ia.t_sin_ver > 2:
            if b.equipo == MILITARES:
                ia.t_reaccion = random.uniform(0.25, 0.5)
            else:
                ia.t_reaccion = random.uniform(0.4, 0.9) * pt.dificultad * (2 - pt.moral[NARCOS])
            if ia.alerta <= 0 and random.random() < 0.6:
                pt.decir(b, random.choice(FRASES["ve_mil" if b.equipo == MILITARES else "ve_narco"]))
        ia.objetivo = mejor
        ia.t_sin_ver = 0.0
        ia.ult_pos = (mejor.x, mejor.z)
        ia.alerta = 1.0
        pt.alertar_aliados(b, mejor)


def _oir(b, pt):
    ia = b.ia
    if ia.objetivo is not None and ia.t_sin_ver < 2:
        return
    for x, z, radio, equipo, _t, _s in pt.ruidos:
        if equipo == b.equipo:
            continue
        if (x - b.x) ** 2 + (z - b.z) ** 2 < radio * radio:
            ia.ult_pos = (x + random.uniform(-3, 3), z + random.uniform(-3, 3))
            ia.t_sin_ver = min(ia.t_sin_ver, 1.0)
            ia.alerta = 1.0
            return


# ------------------------------------------------------------------ conductas
def _pitch_balistico(v, g, x, y):
    """Angulo bajo para alcanzar (x horizontal, y vertical) con velocidad v y gravedad g."""
    if g < 1e-3:
        return math.atan2(y, x)
    disc = v ** 4 - g * (g * x * x + 2 * y * v * v)
    if disc < 0:
        return math.pi / 4
    return math.atan2(v * v - math.sqrt(disc), g * x)


def _lanzador(b, pt, dt, obj, dist):
    """Granadero: decide usar el lanzagranadas / lanzacohetes. Devuelve True si se ocupa del turno."""
    ia = b.ia
    clave = "lanzagranadas" if b.equipo == MILITARES else "lanzacohetes"
    idx = b.idx_de(clave)
    if idx is None:
        return False
    lanz = b.armas[idx]
    if not ia.usar_lanzador:
        if ia.t_lanzador > 0 or (lanz.cargador == 0 and lanz.reserva == 0) or not (12 < dist < 140):
            return False
        if pt.amigos_cerca(b, obj.x, obj.z, 7.5):
            return False
        # linea de tiro despejada y sin companeros delante
        ojo, blanco = b.ojo(), obj.pecho()
        v = blanco - ojo
        largo = float(math.sqrt(v @ v)) or 1.0
        if not pt.fis.visible(ojo, blanco) or pt.amigo_en_linea(b, ojo, v / largo, largo):
            return False
        ia.usar_lanzador = True
    if b.idx_arma != idx:
        b.cambiar_arma(idx)
        return True
    if lanz.cargador == 0:
        if not lanz.recargar() and not lanz.recargando:
            ia.usar_lanzador = False
            ia.t_volver = 0.1
        return True
    ojo = b.ojo()
    dx, dz = obj.x - b.x, obj.z - b.z
    h = math.hypot(dx, dz) or 0.01
    dy = (obj.y + 0.6) - ojo[1]
    t = lanz.tipo
    pitch = _pitch_balistico(t.vel_proyectil, t.grav_proyectil, h, dy)
    desv = orientar(b, math.atan2(dx, dz), pitch, dt, 4.0)
    if desv < 0.06 and abs(b.pitch - pitch) < 0.05 and lanz.listo() and b.t_cambio <= 0 and ia.t_reaccion <= 0:
        err = 0.012 * (pt.dificultad if b.equipo == NARCOS else 1.0)
        pt.disparar(b, direccion(b.yaw + random.gauss(0, err), b.pitch + random.gauss(0, err)))
        if random.random() < 0.6:
            pt.decir(b, random.choice(FRASES["lanzador"]))
        ia.usar_lanzador = False
        ia.t_lanzador = random.uniform(7, 14)
        ia.t_volver = 0.7
    b.mover(pt.fis, 0, 0, dt, 0)
    return True


def _pedir_mortero(b, pt):
    ia = b.ia
    if b.clase != "comandante" or b.equipo != MILITARES or ia.ult_pos is None or ia.t_mortero > 0:
        return
    ia.t_mortero = random.uniform(4, 9)
    if not pt.mortero_listo(b.equipo):
        return
    x, z = ia.ult_pos
    dist = math.hypot(x - b.x, z - b.z)
    if 22 < dist < 160 and not pt.amigos_cerca(b, x, z, 15):
        pt.pedir_mortero(b, x, z)


def _combatir(b, pt, dt, obj):
    ia = b.ia
    ojo = b.ojo()
    blanco = obj.pecho()
    d = blanco - ojo
    dist = float(math.sqrt(d @ d)) or 0.01
    _pedir_mortero(b, pt)
    if b.clase == "granadero" and _lanzador(b, pt, dt, obj, dist):
        return
    if b.arma.tipo.herramienta or b.arma.tipo.proyectil:
        i = b.arma_con_municion()
        if i is not None:
            b.cambiar_arma(i)
    yaw_o = math.atan2(d[0], d[2])
    pitch_o = math.asin(max(-1.0, min(1.0, d[1] / dist)))
    desv = orientar(b, yaw_o, pitch_o, dt, 6.0 if b.equipo == MILITARES else 4.5)
    arma = b.arma
    if arma.cargador == 0 and not arma.recargando:
        if arma.recargar():
            if b.equipo == MILITARES and random.random() < 0.4:
                pt.decir(b, random.choice(FRASES["recarga"]))
        else:
            otra = b.arma_con_municion()
            if otra is not None:
                b.cambiar_arma(otra)
    if ia.t_reaccion <= 0 and desv < 0.15 and arma.listo() and ia.t_rafaga <= 0 and b.t_cambio <= 0:
        if not pt.amigo_en_linea(b, ojo, d / dist, dist):
            pericia = 0.02 if b.equipo == MILITARES else 0.034
            mov = math.hypot(b.vx, b.vz)
            err = (pericia * (1 + dist / 35) * (1 + 3 * b.en_gas) * (1 + 0.8 * b.supresion)
                   * (0.75 if b.agachado else 1.0) * (1.3 if mov > 1 else 1.0)
                   * (0.85 if ia.aura else 1.0) * (2 - pt.moral[b.equipo]))
            if b.equipo == NARCOS:
                err *= pt.dificultad
            pt.disparar(b, direccion(b.yaw + random.gauss(0, err), b.pitch + random.gauss(0, err * 0.6)))
            ia.balas_rafaga -= 1
            if ia.balas_rafaga <= 0:
                if arma.tipo.auto:
                    ia.balas_rafaga = random.randint(3, 6)
                    ia.t_rafaga = random.uniform(0.3, 0.8)
                else:
                    ia.balas_rafaga = 1
                    ia.t_rafaga = random.uniform(0.25, 0.7)
        else:
            ia.t_rafaga = 0.3
            ia.lateral = random.choice((-1, 1))
            ia.t_lateral = 1.0
    if b.estatico or ia.rol == "guardian":
        b.agachado = dist > 5 and ia.agacharse
        b.mover(pt.fis, 0, 0, dt, 0)
        return
    ia.t_lateral -= dt
    if ia.t_lateral <= 0:
        ia.t_lateral = random.uniform(0.7, 1.8)
        ia.lateral = random.choice((-1, 0, 0, 1))
        b.agachado = dist > 10 and random.random() < 0.35
    h = math.hypot(d[0], d[2]) or 1.0
    fx, fz = d[0] / h, d[2] / h
    rx, rz = -fz, fx
    lejos = 22 if b.equipo == MILITARES else 30
    avance = 1.0 if dist > lejos else (-0.8 if dist < 4 else 0.0)
    mx, mz = rx * ia.lateral + fx * avance, rz * ia.lateral + fz * avance
    n = math.hypot(mx, mz)
    if n > 0:
        pt.paso(b, b.mover(pt.fis, mx / n, mz / n, dt, 1.3 if b.agachado else 2.3))
    else:
        b.mover(pt.fis, 0, 0, dt, 0)


def _buscar(b, pt, dt):
    ia = b.ia
    ux, uz = ia.ult_pos
    if b.estatico or ia.rol == "guardian":
        orientar(b, math.atan2(ux - b.x, uz - b.z), 0.0, dt, 3.0)
        b.agachado = ia.agacharse
        b.mover(pt.fis, 0, 0, dt, 0)
        return
    d = math.hypot(ux - b.x, uz - b.z)
    _pedir_mortero(b, pt)
    if b.arma.tipo.herramienta or b.arma.tipo.proyectil:
        i = b.arma_con_municion()
        if i is not None:
            b.cambiar_arma(i)
    if ia.t_granada <= 0 and 9 < d < 26 and random.random() < dt * 0.6:
        tipo = "frag" if b.frag > 0 else None
        if b.equipo == MILITARES and b.gas > 0 and random.random() < 0.5:
            tipo = "gas"
        if tipo is not None:
            pt.lanzar_granada(b, tipo, (ux, pt.fis.altura(ux, uz), uz))
            ia.t_granada = random.uniform(18, 35)
    b.agachado = False
    if _ir_a(b, pt, (ux, uz), dt, 3.2):
        ia.ult_pos = None


def _medico(b, pt, dt, en_combate):
    """Medico / curandero: corre hacia derribados para reanimarlos; cura heridos si esta tranquilo."""
    ia = b.ia
    bot = b.arma_de("botiquin")
    if bot is None or bot.cargador <= 0:
        return False
    pac = pt.aliado_derribado(b, 45)
    tipo, dur = "revivir", 3.5
    if pac is None:
        if en_combate:
            return False
        pac = pt.aliado_herido(b, 22, umbral=60)
        tipo, dur = "curar", 2.0
    if pac is None:
        return False
    d = math.hypot(pac.x - b.x, pac.z - b.z)
    if d < 1.5:
        orientar(b, math.atan2(pac.x - b.x, pac.z - b.z), -0.5, dt, 5)
        b.mover(pt.fis, 0, 0, dt, 0)
        pt.iniciar_accion(b, tipo, dur, pac)
        return True
    if ia.t_aviso <= 0 and tipo == "revivir":
        ia.t_aviso = 9.0
        pt.decir(b, random.choice(FRASES["voy"]))
    b.agachado = False
    _ir_a(b, pt, (pac.x, pac.z), dt, 4.6 if tipo == "revivir" else 3.2, umbral=1.2)
    return True


def _cuidarse(b, pt):
    """Fuera de combate: vendarse si sangra, el medico se cura a si mismo."""
    if b.sangrado > 0.4 and b.vendas > 0:
        return pt.iniciar_accion(b, "vendar", 1.6)
    if b.clase == "medico" and b.vida < 55:
        bot = b.arma_de("botiquin")
        if bot is not None and bot.cargador > 0:
            return pt.iniciar_accion(b, "autocurar", 2.5)
    return False


def _ocioso(b, pt, dt):
    ia = b.ia
    if b.equipo == MILITARES:
        r = pt.rendido_cercano(b, 18)
        if r is not None:
            dist = math.hypot(r.x - b.x, r.z - b.z)
            if dist < 1.7:
                orientar(b, math.atan2(r.x - b.x, r.z - b.z), -0.4, dt, 4)
                b.mover(pt.fis, 0, 0, dt, 0)
                ia.t_arresto += dt
                if ia.t_arresto > 1.5:
                    ia.t_arresto = 0
                    pt.arrestar(b, r)
            else:
                _ir_a(b, pt, (r.x, r.z), dt, 3.0, umbral=1.4)
            return
        j = pt.jugador
        if pt.orden == "seguir" and j.vivo and j is not b:
            idx = pt.militares.index(b)
            ang = j.yaw + math.pi + (idx % 4 - 1.5) * 0.5
            dist_f = 2.5 + (idx // 4) * 1.5
            dest = (j.x + math.sin(ang) * dist_f, j.z + math.cos(ang) * dist_f)
            if math.hypot(dest[0] - b.x, dest[1] - b.z) > 1.5:
                b.agachado = j.agachado
                _ir_a(b, pt, dest, dt, 4.2 if math.hypot(j.x - b.x, j.z - b.z) > 8 else 2.6, umbral=1.0)
            else:
                orientar(b, j.yaw, 0.0, dt, 2)
                b.agachado = j.agachado
                b.mover(pt.fis, 0, 0, dt, 0)
            return
        t = pt.narco_mas_cercano(b)
        if t is not None:
            b.agachado = False
            _ir_a(b, pt, (t.x, t.z), dt, 2.8, umbral=4.0)
        else:
            b.mover(pt.fis, 0, 0, dt, 0)
        return

    # narcos sin objetivo
    if ia.rol == "rondador" and not b.estatico:
        ia.t_paseo -= dt
        if ia.destino is None or ia.t_paseo <= 0:
            ia.t_paseo = random.uniform(5, 11)
            gx, gz = ia.guardia
            ia.destino = None
            for _ in range(6):
                x, z = gx + random.uniform(-8, 8), gz + random.uniform(-8, 8)
                i, j = pt.nav.a_celda(x, z)
                if pt.nav.es_libre(i, j):
                    ia.destino = (x, z)
                    break
        if ia.destino is not None and not _ir_a(b, pt, ia.destino, dt, 1.4 if ia.alerta <= 0 else 2.6):
            return
        b.mover(pt.fis, 0, 0, dt, 0)
        return
    ia.t_mirar -= dt
    if ia.t_mirar <= 0:
        ia.t_mirar = random.uniform(2, 5)
        ia.yaw_obj = ia.yaw_guardia + random.uniform(-1.1, 1.1)
    orientar(b, ia.yaw_obj, 0.0, dt, 1.5)
    b.agachado = ia.alerta > 0 and ia.agacharse
    b.mover(pt.fis, 0, 0, dt, 0)


def _ir_a(b, pt, destino, dt, vel, umbral=1.0):
    ia = b.ia
    dx, dz = destino[0] - b.x, destino[1] - b.z
    if math.hypot(dx, dz) < umbral:
        b.mover(pt.fis, 0, 0, dt, 0)
        return True
    ia.t_ruta -= dt
    nueva = (ia.destino is None or math.hypot(destino[0] - ia.destino[0], destino[1] - ia.destino[1]) > 2.5
             or (ia.t_ruta <= 0 and not ia.ruta) or ia.t_ruta < -4)
    if nueva and pt.presupuesto_rutas > 0:
        pt.presupuesto_rutas -= 1
        ia.ruta = pt.nav.ruta(b.x, b.z, destino[0], destino[1]) or []
        ia.destino = destino
        ia.t_ruta = 3.0
    if ia.ruta:
        wx, wz = ia.ruta[0]
        if math.hypot(wx - b.x, wz - b.z) < 0.5:
            ia.ruta.pop(0)
            if ia.ruta:
                wx, wz = ia.ruta[0]
        mx, mz = wx - b.x, wz - b.z
    else:
        mx, mz = dx, dz
    n = math.hypot(mx, mz) or 1.0
    mx, mz = mx / n, mz / n
    orientar(b, math.atan2(mx, mz), 0.0, dt, 5.0)
    pt.paso(b, b.mover(pt.fis, mx, mz, dt, vel))
    return False


def _rendido(b, pt, dt):
    b.mover(pt.fis, 0, 0, dt, 0)
    if b.arrestado or not b.vivo:
        return
    ia = b.ia
    ia.t_rendicion -= dt
    if ia.t_rendicion <= 0:
        ia.t_rendicion = random.uniform(6, 14)
        cerca = any(m.vivo and math.hypot(m.x - b.x, m.z - b.z) < 7 for m in pt.militares)
        if not cerca and random.random() < 0.3:
            pt.traicion(b)


def _atasco(b, dt):
    ia = b.ia
    ia.t_atasco += dt
    if ia.t_atasco < 1.0:
        return
    movido = math.hypot(b.x - ia.pos_ant[0], b.z - ia.pos_ant[1])
    if b.vel_obj > 1.0 and movido < 0.3 and not b.estatico:
        ia.ruta = []
        ia.t_ruta = 0.0
        ia.destino = None
        ia.t_huir = 0.5
        ia.huir_de = (b.x + random.uniform(-1, 1), b.z + random.uniform(-1, 1))
    ia.t_atasco = 0.0
    ia.pos_ant = (b.x, b.z)
