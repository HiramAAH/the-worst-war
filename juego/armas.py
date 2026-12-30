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
    # armeria (ver armeria.py): los accesorios cambian estos valores
    ergonomia: float = 50.0      # 0..100: rapidez al apuntar
    peso: float = 3.5            # kg: mas peso, mas lento al moverse
    modelo: str = ""             # malla con accesorios ("" = la de fabrica)
    silenciado: bool = False
    visor: bool = False          # mira de aumento: al apuntar se ve por el visor (sin el arma)
    reticula: str = ""           # "" (hierro) | punto | holo | prisma | combate | telescopio
    cadera: float = 1.0          # dispersion sin apuntar (laser < 1)
    linterna: float = 1.0        # potencia de la linterna
    bipode: bool = False
    laser: bool = False


ARMAS = {
    "rifle": TipoArma("rifle", "Rifle de asalto", 34, 0.085, True, 30, 150, 0.010, 0.020, 2.3,
                      sonido="rifle", ergonomia=55, peso=3.4),
    "subfusil": TipoArma("subfusil", "Subfusil", 24, 0.062, True, 32, 160, 0.017, 0.013, 1.9,
                         alcance=150, zoom=62, sonido="subfusil", ruido=45, ergonomia=72, peso=2.6),
    "escopeta": TipoArma("escopeta", "Escopeta", 16, 0.8, False, 7, 35, 0.055, 0.075, 3.0,
                         perdigones=9, alcance=60, zoom=66, sonido="escopeta", ruido=55, ergonomia=48, peso=3.6),
    "tirador": TipoArma("tirador", "Rifle de tirador", 82, 0.33, False, 10, 50, 0.002, 0.05, 2.8,
                        alcance=400, zoom=24, sonido="tirador", ruido=90, ergonomia=35, peso=5.0,
                        visor=True, reticula="telescopio", bipode=True),
    "pistola": TipoArma("pistola", "Pistola", 30, 0.14, False, 15, 60, 0.014, 0.03, 1.5,
                        alcance=120, zoom=66, sonido="pistola", ruido=40, ergonomia=90, peso=0.8),
    "cuerno": TipoArma("cuerno", "Cuerno de chivo", 36, 0.1, True, 30, 150, 0.016, 0.026, 2.5,
                       sonido="cuerno", ergonomia=45, peso=3.9),
    "ametralladora": TipoArma("ametralladora", "Ametralladora ligera", 33, 0.075, True, 100, 300, 0.02, 0.016, 5.5,
                              sonido="ametralladora", ruido=75, ergonomia=25, peso=7.5, bipode=True),
    "carabina": TipoArma("carabina", "Carabina con mira", 31, 0.08, True, 30, 150, 0.009, 0.016, 2.1,
                         zoom=48, sonido="carabina", ruido=55, ergonomia=62, peso=3.0, reticula="punto"),
    "revolver": TipoArma("revolver", "Revólver .357", 58, 0.38, False, 6, 36, 0.012, 0.07, 2.6,
                         alcance=120, zoom=64, sonido="revolver", ruido=50, ergonomia=80, peso=1.2),
    "antimaterial": TipoArma("antimaterial", "Rifle antimaterial .50", 260, 1.1, False, 5, 20, 0.001, 0.12, 4.0,
                             alcance=700, zoom=16, sonido="antimaterial", ruido=140, ergonomia=15, peso=13.0,
                             visor=True, reticula="telescopio", bipode=True),
    # --- armas nuevas (armeria)
    "batalla": TipoArma("batalla", "Rifle de batalla R-7", 47, 0.11, True, 20, 120, 0.009, 0.034, 2.6,
                        alcance=320, sonido="batalla", ruido=75, ergonomia=40, peso=4.4),
    "bullpup": TipoArma("bullpup", "Fusil bullpup Toro", 32, 0.072, True, 30, 150, 0.009, 0.018, 2.6,
                        sonido="carabina", ruido=58, ergonomia=58, peso=3.3),
    "pdw": TipoArma("pdw", "PDW Avispa", 21, 0.052, True, 50, 200, 0.015, 0.009, 2.2, alcance=160, zoom=50,
                    sonido="pdw", ruido=45, ergonomia=75, peso=2.4, reticula="holo"),
    "dmr": TipoArma("dmr", "Rifle de precisión DM-10", 60, 0.2, False, 15, 75, 0.004, 0.045, 2.6, alcance=450,
                    zoom=30, sonido="tirador", ruido=85, ergonomia=38, peso=4.6, visor=True, reticula="combate",
                    bipode=True),
    "escopeta_auto": TipoArma("escopeta_auto", "Escopeta Trueno", 14, 0.24, False, 8, 40, 0.05,
                              0.06, 2.6, perdigones=8, alcance=60, zoom=48, sonido="escopeta", ruido=55,
                              ergonomia=45, peso=3.8, reticula="punto"),
    "pistola_auto": TipoArma("pistola_auto", "Pistola automática Ráfaga", 22, 0.05, True, 20, 100, 0.02, 0.02,
                             1.7, alcance=100, zoom=66, sonido="pistola", ruido=42, ergonomia=85, peso=1.1),
    "cuerno_corto": TipoArma("cuerno_corto", "Cuerno corto", 34, 0.088, True, 30, 150, 0.019, 0.027, 2.4,
                             alcance=200, sonido="cuerno", ruido=62, ergonomia=55, peso=3.2),
    "pistola_pesada": TipoArma("pistola_pesada", "Pistola .50 Matador", 62, 0.32, False, 7, 42, 0.013, 0.085,
                               1.9, alcance=130, zoom=64, sonido="revolver", ruido=60, ergonomia=70, peso=2.0),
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
