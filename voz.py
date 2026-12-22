"""Genera la voz del clip con ElevenLabs y calcula el tiempo de cada palabra."""

import base64
import hashlib
import json
import os

import requests

DEFAULT_MODEL = "eleven_multilingual_v2"
STABILITY = 0.65  # por encima del 0.5 habitual: suena más uniforme
SPEED = 1.1  # de 0.7 a 1.2; los modelos v3 no lo tienen en cuenta
API_TIMEOUT = 180  # segundos


def split_words(alignment):
    """Junta los tiempos de cada carácter en palabras: texto, inicio y fin en segundos."""
    words, current = [], None
    for char, start, end in zip(
        alignment["characters"],
        alignment["character_start_times_seconds"],
        alignment["character_end_times_seconds"],
    ):
        if char.isspace():
            current = None
        elif current is None:
            current = {"texto": char, "inicio": start, "fin": end}
            words.append(current)
        else:
            current["texto"] += char
            current["fin"] = end
    return words


def request_voice(text, api_key, voice_id, model):
    # Los modelos v3 solo admiten 0, 0.5 o 1.
    stability = 0.5 if model.startswith("eleven_v3") else STABILITY
    try:
        response = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps",
            params={"output_format": "mp3_44100_128"},
            headers={"xi-api-key": api_key},
            json={
                "text": text,
                "model_id": model,
                "voice_settings": {"stability": stability, "similarity_boost": 0.75, "style": 0, "speed": SPEED},
            },
            timeout=API_TIMEOUT,
        )
        data = response.json()
    except Exception as error:
        # Solo el tipo: el texto del error puede incluir datos de la petición.
        raise RuntimeError(f"fallo al conectar con ElevenLabs ({type(error).__name__})") from None

    if response.status_code != 200:
        detail = data.get("detail")
        message = detail.get("message") if isinstance(detail, dict) else detail
        raise RuntimeError(f"ElevenLabs respondió {response.status_code}: {message}")
    return data


def generate_voice(text, folder):
    """Devuelve (nombre del MP3, palabras con sus tiempos).

    Se guarda en la carpeta: repetir el mismo texto con la misma voz no gasta créditos.
    """
    api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    voice_id = os.getenv("ELEVENLABS_VOICE_ID", "").strip()
    model = os.getenv("ELEVENLABS_MODEL", "").strip() or DEFAULT_MODEL
    if not api_key or not voice_id:
        raise RuntimeError("faltan ELEVENLABS_API_KEY o ELEVENLABS_VOICE_ID")

    name = hashlib.sha256(f"{voice_id}|{model}|{STABILITY}|{SPEED}|{text}".encode()).hexdigest()[:16]
    audio_file, words_file = folder / f"{name}.mp3", folder / f"{name}.json"
    if not words_file.exists():
        data = request_voice(text, api_key, voice_id, model)
        if not data.get("alignment"):
            raise RuntimeError("ElevenLabs no ha devuelto los tiempos de la voz")
        folder.mkdir(parents=True, exist_ok=True)
        audio_file.write_bytes(base64.b64decode(data["audio_base64"]))
        words = split_words(data["alignment"])
        words_file.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    return audio_file.name, json.loads(words_file.read_text(encoding="utf-8"))
