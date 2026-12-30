ANCHO, ALTO = 1280, 720
FPS_MAX = 144

FOV_BASE = 84.0      # bodycam: lente angular
FOV_VM = 64.0        # campo de vision del arma en primera persona
SENSIBILIDAD = 0.0021

MILITARES, NARCOS = 0, 1
NOMBRE_EQUIPO = {MILITARES: "MILITARES", NARCOS: "NARCOS"}
class _ColoresEquipo(dict):
    """Battle royale: cada soldado es su propio equipo; los que no son militares ni narcos van en dorado."""
    def __missing__(self, k):
        return (236, 200, 120)


COLOR_EQUIPO = _ColoresEquipo({MILITARES: (150, 210, 120), NARCOS: (240, 120, 90)})

GRAVEDAD = 9.8
