"""Acorta los silencios de la voz y ajusta los tiempos de cada palabra."""

import array
import math
import wave

PAUSA_MAXIMA = 0.25  # segundos que se dejan entre frases
MARGEN_INICIAL = 0.02  # segundos que se dejan antes de la primera palabra
VENTANA = 0.01  # segundos de cada tramo que se mide
UMBRAL = 0.02  # es silencio lo que no llega a este volumen (sobre el tramo más fuerte)


def find_cuts(samples, rate):
    """Devuelve los trozos de silencio que sobran, como pares (inicio, fin) en muestras."""
    size = int(rate * VENTANA)
    levels = []
    for start in range(0, len(samples), size):
        chunk = samples[start:start + size]
        levels.append(math.sqrt(sum(sample * sample for sample in chunk) / len(chunk)))
    limit = max(levels, default=0) * UMBRAL

    cuts, run_start = [], None
    margin = int(PAUSA_MAXIMA / VENTANA / 2)  # tramos que se conservan a cada lado
    for i, level in enumerate(levels + [math.inf]):
        if level < limit:
            run_start = i if run_start is None else run_start
        elif run_start is not None:
            if run_start == 0:
                # El vídeo empieza hablando: el silencio inicial se quita entero.
                end = (i - round(MARGEN_INICIAL / VENTANA)) * size
                if end > 0:
                    cuts.append((0, min(end, len(samples))))
            elif i - run_start > margin * 2:
                cuts.append(((run_start + margin) * size, min((i - margin) * size, len(samples))))
            run_start = None
    return cuts


def shorten_pauses(source, target, words):
    """Escribe en `target` el WAV sin pausas largas y devuelve las palabras con sus nuevos tiempos."""
    with wave.open(str(source), "rb") as file:
        rate = file.getframerate()
        samples = array.array("h", file.readframes(file.getnframes()))

    cuts = find_cuts(samples, rate)
    kept, position = array.array("h"), 0
    for start, end in cuts:
        kept += samples[position:start]
        position = end
    kept += samples[position:]

    with wave.open(str(target), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(kept.tobytes())

    def move(second):
        moment = second * rate
        removed = sum(min(moment, end) - start for start, end in cuts if start < moment)
        return round((moment - removed) / rate, 3)

    return [{**word, "inicio": move(word["inicio"]), "fin": move(word["fin"])} for word in words]
