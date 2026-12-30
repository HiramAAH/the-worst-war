"""Sonido sintetizado con numpy (sin archivos externos) y reproduccion posicional estereo."""
import math
import os
import sys
import random
import re

import numpy as np
import pygame

SR = 44100
_rng = np.random.default_rng(1234)


def _t(dur):
    return np.arange(int(SR * dur)) / SR


def _ruido(n):
    return _rng.uniform(-1.0, 1.0, n)


def _conv(x, k):
    n = len(x) + len(k) - 1
    nf = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, nf) * np.fft.rfft(k, nf), nf)[:len(x)]


def _paso_bajo(x, corte):
    a = math.exp(-2 * math.pi * corte / SR)
    largo = min(int(6 / (1 - a)) + 1, 8000)
    return _conv(x, (1 - a) * a ** np.arange(largo))


def _paso_alto(x, corte):
    return x - _paso_bajo(x, corte)


def _banda(x, lo, hi):
    return _paso_bajo(_paso_alto(x, lo), hi)


def _norm(x, pico=0.95):
    m = np.abs(x).max()
    return x / m * pico if m > 0 else x


def _reverb(x, dur=0.8, mezcla=0.3, brillo=2500):
    ir = _paso_bajo(_ruido(int(SR * dur)), brillo) * np.exp(-_t(dur) / (dur * 0.25))
    ir /= np.sqrt((ir ** 2).sum())
    y = np.concatenate([x, np.zeros(len(ir))])
    return _norm(y) * (1 - mezcla) + _norm(_conv(y, ir)) * mezcla


def _silencio(dur):
    return np.zeros(int(SR * dur))


def _a_sonido(x, vol=1.0):
    x = np.clip(_norm(x) * vol, -1, 1)
    a = (x * 32000).astype(np.int16)
    return pygame.sndarray.make_sound(np.ascontiguousarray(np.column_stack([a, a])))


# ----------------------------------------------------------------- generadores
def _disparo(cuerpo, chasquido, cola, grave, corte, dur):
    t = _t(dur)
    r = _ruido(len(t))
    crack = _paso_alto(r, 1500) * np.exp(-t / 0.006) * chasquido
    golpe = _paso_bajo(r, corte) * np.exp(-t / (cola * 0.25))
    thump = np.sin(2 * np.pi * cuerpo * t * (1 - 0.4 * t)) * np.exp(-t / 0.05) * grave
    x = np.tanh(_norm(crack * 2 + golpe + thump) * 2.2)
    return _reverb(x, dur=0.9 + cola, mezcla=0.35, brillo=1800)


def _explosion():
    t = _t(3.0)
    r = _ruido(len(t))
    grave = _paso_bajo(r, 180) * np.minimum(t / 0.004, 1) * np.exp(-t / 0.6)
    medio = _paso_bajo(r, 1200) * np.exp(-t / 0.12)
    sub = np.sin(2 * np.pi * 45 * t * (1 - 0.2 * t)) * np.exp(-t / 0.35)
    x = np.tanh(_norm(_norm(grave) * 3 + _norm(medio) + sub * 1.5) * 2.5)
    return _reverb(x, dur=1.6, mezcla=0.4, brillo=900)


FORMANTES = {
    "a": ((800, 1.0, 110), (1250, 0.55, 120), (2700, 0.22, 200)),
    "e": ((480, 1.0, 90), (1900, 0.5, 140), (2600, 0.3, 200)),
    "o": ((520, 1.0, 90), (880, 0.6, 110), (2600, 0.15, 200)),
    "u": ((330, 1.0, 80), (750, 0.35, 100), (2500, 0.08, 200)),
}


def _voz(dur, f0a, f0b, vocal="a", vib=6.0, prof=0.03, aspero=0.25, curva=1.0,
         ataque=0.03, caida=0.15, saturar=2.0):
    t = _t(dur)
    n = len(t)
    f0 = f0a + (f0b - f0a) * (t / dur) ** curva
    jitter = _paso_bajo(_ruido(n), 12)
    jitter /= np.abs(jitter).max() + 1e-9
    f0 = f0 * (1 + prof * np.sin(2 * np.pi * vib * t) + 0.025 * jitter)
    fase = 2 * np.pi * np.cumsum(f0) / SR
    sig = np.zeros(n)
    for k in range(1, int(4500 / min(f0a, f0b)) + 1):
        fk = k * f0
        amp = 0.04 / k
        for F, g, B in FORMANTES[vocal]:
            amp = amp + g * np.exp(-((fk - F) / (B * 1.6)) ** 2)
        sig += amp * np.sin(k * fase)
    aire = _banda(_ruido(n), 600, 3500) * aspero
    env = np.minimum(t / ataque, 1) * np.clip((dur - t) / caida, 0, 1)
    return np.tanh((_norm(sig) + aire) * env * saturar)


def _click(dur=0.012, corte=2000):
    t = _t(dur * 4)
    return _paso_alto(_ruido(len(t)), corte) * np.exp(-t / dur)


def _tono(freqs, dur, caida):
    t = _t(dur)
    return sum(np.sin(2 * np.pi * f * t) for f in freqs) * np.exp(-t / caida)


def _tos():
    partes = []
    for _ in range(random.randint(2, 3)):
        t = _t(0.13)
        burst = _banda(_ruido(len(t)), 250, 2200) * np.exp(-t / 0.045) * np.minimum(t / 0.005, 1)
        burst += _voz(0.13, 150, 120, "a", aspero=1.2, ataque=0.005, caida=0.05) * 0.4
        partes += [burst, _silencio(random.uniform(0.07, 0.16))]
    return np.concatenate(partes)


def _orden(f0):
    return np.concatenate([_voz(0.17, f0, f0 * 1.1, "e", aspero=0.35, saturar=3.0),
                           _silencio(0.04),
                           _voz(0.32, f0 * 1.15, f0 * 0.85, "a", aspero=0.4, saturar=3.0)])


def _grillos(dur=4.0):
    t = _t(dur)
    x = np.zeros(len(t))
    for _ in range(14):
        inicio = random.uniform(0, dur - 0.2)
        for p in range(3):
            a = int((inicio + p * 0.045) * SR)
            b = a + int(0.022 * SR)
            if b < len(t):
                tt = t[a:b] - t[a]
                x[a:b] += np.sin(2 * np.pi * 4300 * tt) * np.sin(np.pi * tt / 0.022) * random.uniform(0.3, 1)
    return x * 0.5 + _paso_bajo(_ruido(len(t)), 200) * 0.6


def _viento(dur=6.0):
    t = _t(dur)
    return _paso_bajo(_ruido(len(t)), 220) * (0.6 + 0.4 * np.sin(2 * np.pi * t / dur))


class Audio:
    def __init__(self):
        self.ok = pygame.mixer.get_init() is not None
        self.s = {}
        self.cargados = []
        self.pos = np.zeros(3)
        self.der = np.array((1.0, 0.0, 0.0))
        if not self.ok:
            return
        pygame.mixer.set_num_channels(48)
        pygame.mixer.set_reserved(5)
        self.c_amb = pygame.mixer.Channel(0)
        self.c_zum = pygame.mixer.Channel(1)
        self.c_motor = [pygame.mixer.Channel(k) for k in (2, 3, 4)]
        self._generar()
        self._cargar_archivos()

    def _cargar_archivos(self):
        """Sonidos del usuario en la carpeta sonidos/: grito1.wav, dolor_2.ogg, muerte.mp3...
        El nombre (sin numeros finales) indica el evento; reemplazan al sonido sintetizado."""
        carpeta = os.path.join((os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "sonidos")
        if not os.path.isdir(carpeta):
            return
        nuevos = {}
        for archivo in sorted(os.listdir(carpeta)):
            base, ext = os.path.splitext(archivo)
            if ext.lower() not in (".wav", ".ogg", ".mp3", ".flac"):
                continue
            clave = re.sub(r"[\s_\-]*\d+$", "", base.lower()).strip()
            try:
                snd = pygame.mixer.Sound(os.path.join(carpeta, archivo))
            except pygame.error:
                continue
            nuevos.setdefault(clave, []).append(snd)
        self.s.update(nuevos)
        self.cargados = sorted(nuevos)

    def motores(self, lista):
        """lista: [(pos, vol)] de los vehiculos mas cercanos; usa canales reservados en bucle."""
        if not self.ok or "motor" not in self.s:
            return
        for k, ch in enumerate(self.c_motor):
            if k < len(lista):
                pos, vol = lista[k]
                d = np.asarray(pos, dtype="f8") - self.pos
                dist = float(np.linalg.norm(d))
                g = vol / (1 + (dist / 30.0) ** 2)
                pan = float(d @ self.der) / dist if dist > 0.5 else 0.0
                if not ch.get_busy():
                    ch.play(self.s["motor"][0], loops=-1)
                ch.set_volume(min(1.0, g * (1 - 0.7 * max(pan, 0.0))), min(1.0, g * (1 + 0.7 * min(pan, 0.0))))
            elif ch.get_busy():
                ch.stop()

    def _agregar(self, nombre, x, vol=1.0):
        self.s.setdefault(nombre, []).append(_a_sonido(x, vol))

    def _generar(self):
        armas = {
            "rifle": (120, 0.8, 0.35, 1.0, 3000, 0.5),
            "subfusil": (150, 0.6, 0.22, 0.8, 3500, 0.35),
            "escopeta": (70, 0.5, 0.5, 1.6, 1800, 0.7),
            "tirador": (80, 1.0, 0.6, 1.4, 2200, 0.8),
            "pistola": (180, 0.7, 0.2, 0.8, 3200, 0.3),
            "cuerno": (100, 0.9, 0.4, 1.2, 2600, 0.55),
            "ametralladora": (95, 0.9, 0.45, 1.3, 2400, 0.6),
            "carabina": (130, 0.75, 0.3, 0.9, 3200, 0.45),
            "revolver": (110, 0.9, 0.35, 1.2, 2600, 0.5),
            "antimaterial": (55, 1.2, 0.8, 2.0, 1600, 1.1),
            "mg": (85, 1.0, 0.5, 1.5, 2200, 0.65),
            "batalla": (75, 1.05, 0.5, 1.5, 2300, 0.7),
            "pdw": (175, 0.55, 0.18, 0.7, 3800, 0.3),
        }
        for nombre, p in armas.items():
            for _ in range(2):
                self._agregar(nombre, _disparo(*p))
        # silenciados: golpe sordo y el chasquido del mecanismo, casi sin cola
        for nombre, p, vol in (("sup_fusil", (150, 0.12, 0.06, 0.6, 900, 0.22), 0.42),
                               ("sup_pistola", (190, 0.1, 0.05, 0.5, 1100, 0.18), 0.36)):
            for _ in range(2):
                x = _disparo(*p)
                c = _click(0.01, 2500)
                x[:len(c)] += c * 0.5 * np.max(np.abs(x))
                self._agregar(nombre, x, vol)
        self._agregar("explosion", _explosion())
        for _ in range(3):
            t = _t(0.12)
            self._agregar("paso", _banda(_ruido(len(t)), 80, 600) * np.exp(-t / 0.025), 0.35)
        cas = np.concatenate([_tono((2900, 4700, 6100), 0.1, 0.03), _tono((3100, 5200), 0.15, 0.03) * 0.4])
        self._agregar("casquillo", cas, 0.25)
        self._agregar("recarga", np.concatenate([_click(), _silencio(0.3), _click(0.015, 1200),
                                                 _silencio(0.45), _click(0.02, 900)]), 0.6)
        self._agregar("vacio", _click(0.006, 3000), 0.4)
        self._agregar("equipar", np.concatenate([_click(0.01, 1500), _silencio(0.12), _click(0.01, 2500)]), 0.5)
        for _ in range(2):
            t = _t(0.12)
            carne = _banda(_ruido(len(t)), 100, 900) * np.exp(-t / 0.03) + np.sin(2 * np.pi * 90 * t) * np.exp(-t / 0.04)
            self._agregar("carne", carne, 0.7)
            t = _t(0.25)
            pared = _paso_alto(_ruido(len(t)), 1200) * np.exp(-t / 0.012) + _banda(_ruido(len(t)), 300, 2000) * np.exp(-t / 0.06) * 0.5
            self._agregar("impacto", pared, 0.5)
            t = _t(0.25)
            silbido = _banda(_ruido(len(t)), 1500, 5000) * np.sin(np.pi * t / 0.25) ** 2
            self._agregar("silbido", silbido, 0.5)
        self._agregar("rebote", _tono((2400, 3700), 0.2, 0.05), 0.4)
        self._agregar("pin", np.concatenate([_click(0.01, 2500), _tono((1800,), 0.25, 0.08) * 0.5]), 0.5)
        t = _t(2.5)
        self._agregar("siseo", _banda(_ruido(len(t)), 2000, 8000) * np.minimum(t / 0.1, 1) * np.exp(-t / 1.5), 0.6)
        t = _t(3.5)
        self._agregar("zumbido", np.sin(2 * np.pi * 3700 * t) * np.exp(-t / 1.2), 0.35)
        t = _t(0.3)
        radio = np.concatenate([_tono((1400,), 0.07, 0.5) * 0.5, _banda(_ruido(len(t)), 800, 3000) * 0.3])
        self._agregar("radio", radio, 0.35)
        self._agregar("grillos", _grillos(), 0.5)
        self._agregar("viento", _viento(), 0.5)
        # lanzagranadas: "bloop" grave y hueco
        t = _t(0.5)
        bloop = (np.sin(2 * np.pi * 95 * t * (1 - 0.5 * t)) * np.exp(-t / 0.07)
                 + _paso_bajo(_ruido(len(t)), 700) * np.exp(-t / 0.04) * 0.6)
        self._agregar("lanzador", _reverb(bloop, 0.5, 0.25, 1200), 0.8)
        # cohete: estallido de salida y siseo del motor
        t = _t(1.4)
        motor = _banda(_ruido(len(t)), 300, 4000) * np.minimum(t / 0.02, 1) * np.exp(-t / 0.6)
        salida = _paso_bajo(_ruido(len(t)), 900) * np.exp(-t / 0.05) * 2
        self._agregar("cohete", _reverb(np.tanh(salida + motor), 0.9, 0.35, 1500), 0.9)
        # silbido de mortero que baja de tono
        t = _t(1.6)
        f = 2300 - 1300 * t / 1.6
        sil = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(t / 0.3, 1) * 0.6
        sil += _banda(_ruido(len(t)), 1200, 3500) * 0.15 * t / 1.6
        self._agregar("mortero", sil, 0.5)
        # latido (lub-dub)
        t = _t(0.16)
        golpe = np.sin(2 * np.pi * 55 * t) * np.exp(-t / 0.04)
        self._agregar("latido", np.concatenate([golpe, _silencio(0.12), golpe * 0.7, _silencio(0.3)]), 0.7)
        # desmembramiento: crujido humedo
        for _ in range(3):
            t = _t(0.35)
            hueso = _paso_alto(_ruido(len(t)), 900) * np.exp(-t / 0.02) * (np.random.rand(len(t)) < 0.25)
            humedo = _banda(_ruido(len(t)), 120, 1100) * np.exp(-t / 0.09)
            self._agregar("gore", humedo + hueso * 0.8 + np.sin(2 * np.pi * 70 * t) * np.exp(-t / 0.05), 0.8)
        # vendaje / botiquin: tela rasgada
        t = _t(0.6)
        # motor de vehiculo (bucle) y choque metalico
        t = _t(2.0)
        f = 38 + 3 * np.sin(2 * np.pi * 0.5 * t)
        fase = 2 * np.pi * np.cumsum(f) / SR
        motor = (np.sign(np.sin(fase)) * 0.35 + np.sin(fase * 2) * 0.4 + np.sin(fase * 3.01) * 0.2
                 + _paso_bajo(_ruido(len(t)), 400) * 0.6)
        self._agregar("motor", _paso_bajo(motor, 900), 0.45)
        t = _t(0.5)
        golpe = _banda(_ruido(len(t)), 200, 3000) * np.exp(-t / 0.08) + _tono((420, 910, 1730), 0.5, 0.12) * 0.4
        self._agregar("choque", golpe, 0.8)
        # ---- modo zombies
        t = _t(4.0)
        campana = sum(np.sin(2 * np.pi * f * t) * np.exp(-t / d) * a for f, d, a in
                      ((220, 1.8, 1.0), (440 * 1.01, 1.2, 0.5), (552, 0.9, 0.35), (660 * 1.003, 0.7, 0.3),
                       (110, 2.5, 0.4)))
        self._agregar("campana", _reverb(campana, 1.6, 0.4, 1800), 0.6)
        self._agregar("compra", np.concatenate([_tono((1318, 2637), 0.12, 0.05), _tono((1760, 3520), 0.35, 0.12)]), 0.4)
        t = _t(4.0)
        caja = np.zeros(len(t))
        notas = [523, 659, 784, 1046, 784, 659] * 6
        paso = len(t) // len(notas)
        for k, f in enumerate(notas):
            tt = _t(paso / SR)
            caja[k * paso:k * paso + len(tt)] += np.sin(2 * np.pi * f * tt) * np.exp(-tt / 0.06)
        self._agregar("caja", _reverb(caja, 0.6, 0.3), 0.35)
        t = _t(1.2)
        f = 300 + 900 * t
        self._agregar("potenciador", _reverb(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.5)
                                              + _tono((1200, 1800), 1.2, 0.4) * 0.3, 0.8, 0.4), 0.4)
        # cancion secreta: melodia en menor sobre bajo, en bucle
        tempo = 0.25
        mel = [57, 60, 64, 62, 60, 59, 57, 0, 57, 60, 64, 67, 65, 64, 62, 0,
               62, 65, 69, 67, 65, 64, 62, 0, 64, 62, 60, 59, 57, 56, 57, 0]
        bajo = [45, 45, 43, 43, 41, 41, 40, 40]
        partes = []
        for k, n in enumerate(mel * 2):
            tt = _t(tempo)
            x = np.zeros(len(tt))
            if n:
                fr = 440 * 2 ** ((n - 69) / 12)
                x += (np.sign(np.sin(2 * np.pi * fr * tt)) * 0.25 + np.sin(2 * np.pi * fr * tt) * 0.5) * np.exp(-tt / 0.18)
            b = bajo[(k // 8) % len(bajo)]
            fb = 440 * 2 ** ((b - 69) / 12)
            x += np.sin(2 * np.pi * fb * tt) * 0.45 * np.exp(-tt / 0.3)
            if k % 2 == 0:
                x += _paso_bajo(_ruido(len(tt)), 200) * np.exp(-tt / 0.04) * 0.6
            partes.append(x)
        self._agregar("cancion", _reverb(np.concatenate(partes), 0.8, 0.25), 0.5)
        # ---- modo terror
        t = _t(8.0)
        dron = (np.sin(2 * np.pi * 41.2 * t) * 0.6 + np.sin(2 * np.pi * 41.9 * t) * 0.5
                + np.sin(2 * np.pi * 61.7 * t + np.sin(2 * np.pi * 0.13 * t) * 2.0) * 0.25)
        dron *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.125 * t)
        aire = _banda(_ruido(len(t)), 150, 900) * (0.35 + 0.25 * np.sin(2 * np.pi * 0.25 * t + 1.0))
        cuerda = np.sin(2 * np.pi * 233.1 * t + 3.0 * np.sin(2 * np.pi * 0.5 * t)) * 0.06 * \
            np.clip(np.sin(2 * np.pi * 0.0625 * t), 0, 1) ** 3
        self._agregar("terror_amb", _reverb(dron + aire + cuerda, 2.0, 0.45, 900)[:len(t)], 0.55)
        t = _t(2.5)
        metal = sum(np.sin(2 * np.pi * f * t) * np.exp(-t / d) * a for f, d, a in
                    ((187, 1.6, 1.0), (391, 1.1, 0.6), (613, 0.7, 0.45), (1033, 0.4, 0.3), (1577, 0.25, 0.2)))
        metal += _banda(_ruido(len(t)), 300, 3000) * np.exp(-t / 0.03) * 0.8
        self._agregar("terror_metal", _reverb(metal, 2.2, 0.55, 1500), 0.6)
        t = _t(1.6)
        golpe = _paso_bajo(_ruido(len(t)), 180) * np.exp(-t / 0.09) * 3.0 + np.sin(2 * np.pi * 52 * t) * np.exp(-t / 0.25)
        self._agregar("terror_golpe", _reverb(np.concatenate([golpe, _silencio(0.35), golpe * 0.7]), 2.0, 0.5, 700),
                      0.7)
        t = _t(2.4)
        arr = _banda(_ruido(len(t)), 250, 2200) * (0.5 + 0.5 * np.sin(2 * np.pi * 3.1 * t) ** 2) * \
            np.clip(np.sin(np.pi * t / 2.4), 0, 1)
        self._agregar("terror_arrastre", _reverb(arr, 1.5, 0.5, 1200), 0.45)
        t = _t(2.2)
        sus = _banda(_ruido(len(t)), 1800, 6500) * np.clip(np.sin(2 * np.pi * 1.7 * t), 0, 1) ** 2 * \
            np.clip(np.sin(np.pi * t / 2.2), 0, 1)
        self._agregar("terror_susurro", _reverb(sus, 1.8, 0.6, 3000), 0.28)
        self._agregar("venda", _banda(_ruido(len(t)), 1500, 6000) * (0.5 + 0.5 * np.sin(2 * np.pi * 9 * t)) ** 2
                      * np.exp(-t / 0.4), 0.35)
        # battle royale: avion (bucle), paracaidas y aviso de zona
        t = _t(4.0)
        fase = 2 * np.pi * np.cumsum(58 + 1.5 * np.sin(2 * np.pi * 0.25 * t)) / SR
        avion = (np.sin(fase) * 0.45 + np.sin(fase * 2.01) * 0.3 + np.sin(fase * 4.03) * 0.12
                 + _banda(_ruido(len(t)), 120, 1100) * 0.5)
        self._agregar("avion", _paso_bajo(avion, 1400) * 0.9, 0.6)
        t = _t(0.7)
        self._agregar("paracaidas", _banda(_ruido(len(t)), 250, 2600) * np.exp(-t / 0.12)
                      * np.minimum(t / 0.01, 1) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * t)), 0.8)
        self._agregar("zona", _reverb(np.concatenate([_tono((660, 990), 0.35, 0.15), _tono((523, 784), 0.6, 0.25)]),
                                      0.8, 0.3), 0.45)

    # ----------------------------------------------------------------- uso
    def oyente(self, pos, derecha):
        self.pos = np.asarray(pos, dtype="f8")
        self.der = np.asarray(derecha, dtype="f8")

    def reproducir(self, nombre, pos=None, vol=1.0, alcance=25.0):
        if not self.ok or nombre not in self.s:
            return
        snd = random.choice(self.s[nombre])
        if pos is None:
            izq = der = vol
        else:
            d = np.asarray(pos, dtype="f8") - self.pos
            dist = float(np.linalg.norm(d))
            g = vol / (1 + (dist / alcance) ** 2)
            if g < 0.015:
                return
            pan = float(d @ self.der) / dist if dist > 0.5 else 0.0
            izq = g * (1 - 0.7 * max(pan, 0.0))
            der = g * (1 + 0.7 * min(pan, 0.0))
        ch = pygame.mixer.find_channel(True)
        if ch is not None:
            ch.play(snd)
            ch.set_volume(min(izq, 1.0), min(der, 1.0))

    def ambiente(self, nombre, vol=0.35):
        if not self.ok:
            return
        self.c_amb.stop()
        if nombre in self.s:
            self.c_amb.play(self.s[nombre][0], loops=-1)
            self.c_amb.set_volume(vol)

    def zumbido(self, vol):
        if self.ok and vol > 0.05:
            self.c_zum.play(self.s["zumbido"][0])
            self.c_zum.set_volume(min(vol, 1.0))

    def detener(self):
        if self.ok:
            pygame.mixer.stop()
