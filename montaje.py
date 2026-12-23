"""Convierte un guion y los tiempos de su voz en los datos que necesita el vídeo."""

import re
import unicodedata

from guion import paragraphs

COLA_FINAL = 0.8  # segundos que se mantiene el cierre cuando acaba la voz
ANTICIPO = 0.15  # la escena cambia un poco antes de la primera palabra
VACIAS = {"datos", "sobre", "desde", "hasta", "como", "para", "cada", "todos", "todas", "tiene", "cuando"}


def split_sentences(text):
    return [part for part in re.split(r"(?<=[.!?…])\s+", text.strip()) if part]


def first_sentence(text):
    """Primera frase de la locución. El punto de «1.200» no la corta, porque no lleva un espacio detrás."""
    return " ".join(split_sentences(paragraphs(text)[0])[0].split())


def split_scenes(text):
    """Divide la locución en los textos de las 4 escenas: gancho, qué ha pasado, qué hacer y cierre."""
    parts = paragraphs(text)
    if len(parts) >= 4:
        return [parts[0], "\n\n".join(parts[1:-2]), parts[-2], parts[-1]]

    # Texto escrito a mano sin párrafos: primera frase, dos bloques y cierre.
    # El cierre automático va en su propio párrafo; si no lo hay, es la última frase.
    closing = parts.pop() if len(parts) > 1 and "brechazo" in parts[-1].lower() else None
    sentences = split_sentences(" ".join(parts))
    if closing is None and sentences:
        closing = sentences.pop()
    if len(sentences) < 3:
        raise RuntimeError("el texto es demasiado corto: necesita al menos 3 frases además del cierre")

    # Los consejos suelen empezar algo después de la mitad.
    counts = [len(sentence.split()) for sentence in sentences]
    target = counts[0] + sum(counts[1:]) * 0.55
    cut = min(range(2, len(sentences)), key=lambda i: abs(sum(counts[:i]) - target))
    return [sentences[0], " ".join(sentences[1:cut]), " ".join(sentences[cut:]), closing]


def stems(text):
    """Raíces de las palabras con contenido, para comparar «cuentas» con «cuenta»."""
    plain = unicodedata.normalize("NFD", text.lower())
    plain = "".join(char for char in plain if not unicodedata.combining(char))
    return {word[:5] for word in re.findall(r"\w+", plain) if len(word) >= 3 and word not in VACIAS} - {
        "los", "las", "del", "que", "una", "con", "por", "sus", "tus",
    }


def time_tips(tips, sentences, start, end):
    """Segundo en que la voz llega a cada consejo, para resaltarlo.

    `sentences` son pares (segundo, raíces). Si ninguna frase se parece al consejo, se reparte el tiempo.
    """
    timed, previous = [], start
    for i, text in enumerate(tips):
        wanted = stems(text)
        moment, spoken = max(sentences, key=lambda sentence: len(wanted & sentence[1]))
        if not wanted & spoken:
            moment = start + (end - start) * i / len(tips)
        previous = max(moment, previous + 0.4) if i else start
        timed.append({"texto": text, "segundo": round(previous, 3)})
    return timed


def group_sentence(words):
    """Parte una frase en bloques de 2 o 3 palabras, con preferencia por cortar en las comas."""
    best = {0: (0, [])}  # palabras ya colocadas -> (coste, bloques)
    for end in range(1, len(words) + 1):
        options = []
        for size in range(1, 4):
            if end - size not in best:
                continue
            block = words[end - size:end]
            text = " ".join(word["texto"] for word in block)
            cost = {1: 10, 2: 0.5, 3: 0}[size]
            cost += max(0, len(text) - 20)
            cost += 3 * sum(word["texto"][-1] in ",;:" for word in block[:-1])
            options.append((best[end - size][0] + cost, best[end - size][1] + [block]))
        best[end] = min(options, key=lambda option: option[0])
    return best[len(words)][1]


def group_subtitles(words):
    blocks, sentence = [], []
    for word in words:
        sentence.append(word)
        if word["texto"][-1] in ".!?…":
            blocks += group_sentence(sentence)
            sentence = []
    return blocks + (group_sentence(sentence) if sentence else [])


def build_props(script, words, audio):
    """Datos para el componente Clip de video/src (ver tipos.ts)."""
    scenes = split_scenes(script["texto_locucion"])
    counts = [len(scene.split()) for scene in scenes]
    if sum(counts) != len(words):
        raise RuntimeError(f"los tiempos de la voz no cuadran con el texto ({len(words)} y {sum(counts)} palabras)")

    limits = [sum(counts[:i]) for i in range(5)]
    starts = [0] + [max(0, words[i]["inicio"] - ANTICIPO) for i in limits[1:4]]
    advice = words[limits[2]:limits[3]]

    sentences, position = [], 0
    for sentence in split_sentences(scenes[2]):
        sentences.append((advice[position]["inicio"], stems(sentence)))
        position += len(sentence.split())

    return {
        "audio": audio,
        "duracion": round(words[-1]["fin"] + COLA_FINAL, 3),
        "escenas": dict(zip(("gancho", "paso", "hacer", "cierre"), starts)),
        "gancho": script["gancho"],
        "empresa": script["empresa"],
        "como_entraron": script["como_entraron"],
        "sin_confirmar": script["estado"] == "sin confirmar",
        "datos": script["datos"],
        "consejos": time_tips(script["consejos"], sentences, starts[2], starts[3]),
        "subtitulos": group_subtitles(words),
    }
