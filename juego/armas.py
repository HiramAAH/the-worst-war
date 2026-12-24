"""Armas: estadisticas y estado (cargador, recarga, cadencia)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class TipoArma:
    clave: str
    nombre: str
    dano: float
    cadencia: float      # segundos entre disparos
    auto: bool
    cargador: int
    reserva: int
    dispersion: float    # radianes
    retroceso: float     # radianes de subida por disparo
    recarga: float       # segundos
    perdigones: int = 1
    alcance: float = 250.0
    zoom: float = 58.0   # FOV al apuntar
    sonido: str = "rifle"
    ruido: float = 60.0  # metros a los que los bots lo escuchan
    proyectil: str = ""          # "" | "granada40" | "cohete"
    vel_proyectil: float = 0.0
    grav_proyectil: float = 9.8
    herramienta: str = ""        # "" | "botiquin" | "radio"


ARMAS = {
    "rifle": TipoArma("rifle", "Rifle de asalto", 34, 0.085, True, 30, 150, 0.010, 0.020, 2.3,
                      sonido="rifle"),
    "subfusil": TipoArma("subfusil", "Subfusil", 24, 0.062, True, 32, 160, 0.017, 0.013, 1.9,
                         alcance=150, zoom=62, sonido="subfusil", ruido=45),
    "escopeta": TipoArma("escopeta", "Escopeta", 16, 0.8, False, 7, 35, 0.055, 0.075, 3.0,
                         perdigones=9, alcance=60, zoom=66, sonido="escopeta", ruido=55),
    "tirador": TipoArma("tirador", "Rifle de tirador", 82, 0.33, False, 10, 50, 0.002, 0.05, 2.8,
                        alcance=400, zoom=24, sonido="tirador", ruido=90),
    "pistola": TipoArma("pistola", "Pistola", 30, 0.14, False, 15, 60, 0.014, 0.03, 1.5,
                        alcance=120, zoom=66, sonido="pistola", ruido=40),
    "cuerno": TipoArma("cuerno", "Cuerno de chivo", 36, 0.1, True, 30, 150, 0.016, 0.026, 2.5,
                       sonido="cuerno"),
    "ametralladora": TipoArma("ametralladora", "Ametralladora ligera", 33, 0.075, True, 100, 300, 0.02, 0.016, 5.5,
                              sonido="ametralladora", ruido=75),
    "carabina": TipoArma("carabina", "Carabina con mira", 31, 0.08, True, 30, 150, 0.009, 0.016, 2.1,
                         zoom=48, sonido="carabina", ruido=55),
    "revolver": TipoArma("revolver", "Revólver .357", 58, 0.38, False, 6, 36, 0.012, 0.07, 2.6,
                         alcance=120, zoom=64, sonido="revolver", ruido=50),
    "antimaterial": TipoArma("antimaterial", "Rifle antimaterial .50", 260, 1.1, False, 5, 20, 0.001, 0.12, 4.0,
                             alcance=700, zoom=16, sonido="antimaterial", ruido=140),
    "mg": TipoArma("mg", "Ametralladora montada", 40, 0.07, True, 200, 99999, 0.016, 0.008, 4.0,
                   alcance=400, zoom=50, sonido="mg", ruido=95),
    "lanzagranadas": TipoArma("lanzagranadas", "Lanzagranadas 40mm", 0, 0.6, False, 1, 10, 0.012, 0.07, 1.7,
                              alcance=200, zoom=60, sonido="lanzador", ruido=50, proyectil="granada40",
                              vel_proyectil=38.0, grav_proyectil=9.8),
    "lanzacohetes": TipoArma("lanzacohetes", "Lanzacohetes", 0, 1.0, False, 1, 4, 0.014, 0.09, 3.2,
                             alcance=250, zoom=55, sonido="cohete", ruido=75, proyectil="cohete",
                             vel_proyectil=45.0, grav_proyectil=1.5),
    "cuchillo": TipoArma("cuchillo", "Cuchillo", 150, 0.55, False, 1, 0, 0, 0, 0, herramienta="cuchillo"),
    "garras": TipoArma("garras", "Garras", 0, 1.0, False, 1, 0, 0, 0, 0, herramienta="garras"),
    "desintegrador": TipoArma("desintegrador", "Desintegrador X-13", 0, 0.32, False, 20, 160, 0.004, 0.03, 3.0,
                              alcance=300, zoom=55, sonido="lanzador", ruido=60, proyectil="plasma",
                              vel_proyectil=60.0, grav_proyectil=0.0),
    "manos": TipoArma("manos", "Manos", 0, 1.0, False, 1, 0, 0, 0, 0, herramienta="manos"),
    # cuerpo a cuerpo (modo apocalipsis): dano, cadencia = tiempo entre golpes, alcance en metros,
    # cargador = durabilidad (golpes antes de romperse)
    "cuchillo_cocina": TipoArma("cuchillo_cocina", "Cuchillo de cocina", 55, 0.45, False, 45, 0, 0, 0, 0,
                                alcance=1.6, herramienta="melee"),
    "bate": TipoArma("bate", "Bate de béisbol", 70, 0.85, False, 80, 0, 0, 0, 0, alcance=2.1, herramienta="melee"),
    "machete": TipoArma("machete", "Machete", 95, 0.7, False, 90, 0, 0, 0, 0, alcance=2.0, herramienta="melee"),
    "hacha": TipoArma("hacha", "Hacha de bombero", 140, 1.05, False, 110, 0, 0, 0, 0, alcance=2.1,
                      herramienta="melee"),
    "tubo": TipoArma("tubo", "Tubo de plomero", 60, 0.75, False, 140, 0, 0, 0, 0, alcance=2.0, herramienta="melee"),
    "sarten": TipoArma("sarten", "Sartén", 45, 0.7, False, 120, 0, 0, 0, 0, alcance=1.7, herramienta="melee"),
    "martillo": TipoArma("martillo", "Martillo", 55, 0.6, False, 100, 0, 0, 0, 0, alcance=1.7, herramienta="melee"),
    "machete_oro": TipoArma("machete_oro", "Machete de la Catrina", 260, 0.55, False, 9999, 0, 0, 0, 0, alcance=2.3,
                            herramienta="melee"),
    "botiquin": TipoArma("botiquin", "Botiquín", 0, 1.0, False, 12, 0, 0, 0, 0, herramienta="botiquin"),
    "radio": TipoArma("radio", "Radio de mortero", 0, 1.0, False, 1, 0, 0, 0, 0, herramienta="radio"),
}


class Arma:
    def __init__(self, tipo, mult_reserva=1):
        self.tipo = tipo
        self.cargador = tipo.cargador
        self.reserva = tipo.reserva * mult_reserva
        self.t_disparo = 0.0
        self.t_recarga = 0.0
        self.mult_recarga = 1.0      # ventajas del modo zombies
        self.mult_cadencia = 1.0

    @property
    def recargando(self):
        return self.t_recarga > 0

    def actualizar(self, dt):
        self.t_disparo = max(0.0, self.t_disparo - dt)
        if self.t_recarga > 0:
            self.t_recarga -= dt
            if self.t_recarga <= 0:
                self.t_recarga = 0.0
                carga = min(self.tipo.cargador - self.cargador, self.reserva)
                self.cargador += carga
                self.reserva -= carga

    def recargar(self):
        if self.t_recarga <= 0 and self.cargador < self.tipo.cargador and self.reserva > 0:
            self.t_recarga = self.tipo.recarga * self.mult_recarga
            return True
        return False

    def cancelar_recarga(self):
        self.t_recarga = 0.0

    def listo(self):
        return self.t_disparo <= 0 and self.t_recarga <= 0 and self.cargador > 0

    def disparar(self):
        self.cargador -= 1
        self.t_disparo = self.tipo.cadencia * self.mult_cadencia
