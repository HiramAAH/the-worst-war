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
    "lanzagranadas": TipoArma("lanzagranadas", "Lanzagranadas 40mm", 0, 0.6, False, 1, 10, 0.012, 0.07, 1.7,
                              alcance=200, zoom=60, sonido="lanzador", ruido=50, proyectil="granada40",
                              vel_proyectil=38.0, grav_proyectil=9.8),
    "lanzacohetes": TipoArma("lanzacohetes", "Lanzacohetes", 0, 1.0, False, 1, 4, 0.014, 0.09, 3.2,
                             alcance=250, zoom=55, sonido="cohete", ruido=75, proyectil="cohete",
                             vel_proyectil=45.0, grav_proyectil=1.5),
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
            self.t_recarga = self.tipo.recarga
            return True
        return False

    def cancelar_recarga(self):
        self.t_recarga = 0.0

    def listo(self):
        return self.t_disparo <= 0 and self.t_recarga <= 0 and self.cargador > 0

    def disparar(self):
        self.cargador -= 1
        self.t_disparo = self.tipo.cadencia
