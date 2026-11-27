#!/usr/bin/env python3
"""Música genérica del título PS5 (snd0): ambiente espacial tranquilo, sintetizada desde cero (sin muestras de nadie).

Acordes de "pad" (senos levemente desafinados, ataque y salida lentos), un bajo suave y notas de campana de una escala
pentatónica con eco. 64 s a 48 kHz estéreo, 16 bits; el final se funde con el comienzo para repetirse sin corte.

  python3 generar_musica.py [carpeta_salida]      → musica_48k.wav

La PS5 exige ATRAC9 (snd0.at9): este WAV se convierte una vez con un codificador ATRAC9 (no libre, no incluido).
Requiere numpy. Determinista (semilla fija).
"""
import os
import sys
import wave

import numpy as np

SR = 48000
BPM = 60.0
DUR = 64.0
SEMILLA = 7


def nota(n):   # número MIDI → Hz
    return 440.0 * 2 ** ((n - 69) / 12)


def envolvente(n, ataque, salida):
    t = np.arange(n) / SR
    a = np.clip(t / ataque, 0, 1)
    r = np.clip((n / SR - t) / salida, 0, 1)
    return np.minimum(a, r) ** 1.5


def pad(freqs, n, rng):
    t = np.arange(n) / SR
    s = np.zeros((n, 2))
    for f in freqs:
        for det, pan in ((-0.004, 0.25), (0.0, 0.5), (0.004, 0.75)):
            ff = f * (1 + det)
            fase = rng.random() * 2 * np.pi
            v = np.sin(2 * np.pi * ff * t + fase) + 0.25 * np.sin(4 * np.pi * ff * t + fase)
            v *= 1 + 0.15 * np.sin(2 * np.pi * 0.11 * t + fase)   # vaivén lento
            s[:, 0] += v * (1 - pan)
            s[:, 1] += v * pan
    return s / (len(freqs) * 3)


def campana(f, n):
    t = np.arange(n) / SR
    v = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 3)
    return v * np.exp(-t * 1.3)


def main():
    sal = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    rng = np.random.default_rng(SEMILLA)
    N = int(DUR * SR)
    mezcla = np.zeros((N, 2))
    # acordes (raíz, notas): La m9, Fa maj7, Do maj7, Sol 6 ; 8 s cada uno, dos vueltas
    acordes = [(45, [57, 60, 64, 67, 71]), (41, [53, 57, 60, 64, 69]), (48, [55, 60, 64, 67, 71]), (43, [55, 59, 62, 64, 69])]
    largo = int(8 * SR)
    for k in range(8):
        raiz, notas = acordes[k % 4]
        ini = k * largo
        n = largo + int(3 * SR)   # se solapan: transición suave
        p = pad([nota(x) for x in notas], n, rng) * envolvente(n, 2.5, 3.0)[:, None] * 0.55
        b = np.sin(2 * np.pi * nota(raiz) * np.arange(n) / SR) * envolvente(n, 1.5, 3.0) * 0.30
        fin = min(N, ini + n)
        mezcla[ini:fin] += p[:fin - ini]
        mezcla[ini:fin] += b[:fin - ini, None]
        # al final, el solapamiento va al comienzo (bucle sin corte)
        if ini + n > N:
            resto = ini + n - N
            mezcla[:resto] += p[n - resto:] + b[n - resto:, None]
    # campanas: escala pentatónica de La menor, cada medio compás con probabilidad, eco a la derecha
    penta = [69, 72, 74, 76, 79, 81, 84]
    paso = int(SR * 60 / BPM / 2)
    for i in range(N // paso):
        if rng.random() < 0.38:
            f = nota(penta[rng.integers(len(penta))])
            n = int(4 * SR)
            c = campana(f, n) * 0.12
            for retardo, ganancia, pan in ((0, 1.0, 0.45), (int(0.375 * SR), 0.45, 0.8), (int(0.75 * SR), 0.22, 0.2)):
                ini = (i * paso + retardo) % N
                fin = min(N, ini + n)
                mezcla[ini:fin, 0] += c[:fin - ini] * ganancia * (1 - pan)
                mezcla[ini:fin, 1] += c[:fin - ini] * ganancia * pan
                if ini + n > N:   # vuelta al comienzo
                    resto = ini + n - N
                    mezcla[:resto, 0] += c[n - resto:] * ganancia * (1 - pan)
                    mezcla[:resto, 1] += c[n - resto:] * ganancia * pan
    # nivel
    mezcla /= np.abs(mezcla).max() / 0.355   # pico a -9 dBFS: ~-16 LUFS, fondo tranquilo
    datos = (np.clip(mezcla, -1, 1) * 32767).astype("<i2")
    os.makedirs(sal, exist_ok=True)
    ruta = os.path.join(sal, "musica_48k.wav")
    with wave.open(ruta, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(datos.tobytes())
    print("música generada:", ruta, f"({DUR:.0f} s)")


if __name__ == "__main__":
    main()
