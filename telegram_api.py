"""Llamadas a la API de Telegram, sin que el token pueda acabar en un log."""

import json

import requests

REQUEST_TIMEOUT = 30  # segundos
UPLOAD_TIMEOUT = 300  # segundos


class RejectedError(RuntimeError):
    """Telegram no admite la petición (error 400): repetirla no sirve de nada."""


def call(token, method, payload, files=None):
    # Con archivos, Telegram espera un formulario en lugar de JSON.
    body = {"data": payload, "files": files, "timeout": UPLOAD_TIMEOUT} if files else {
        "json": payload, "timeout": REQUEST_TIMEOUT,
    }
    try:
        response = requests.post(f"https://api.telegram.org/bot{token}/{method}", **body)
        data = response.json()
    except Exception as error:
        # El texto del error puede incluir la URL, y la URL incluye el token:
        # solo se registra el tipo de error.
        raise RuntimeError(f"fallo al conectar con Telegram ({type(error).__name__})") from None

    if not data.get("ok"):
        error_type = RejectedError if response.status_code == 400 else RuntimeError
        raise error_type(f"Telegram respondió {response.status_code}: {data.get('description')}")
    return data.get("result")


def reply_to_message(message_id):
    return {"message_id": message_id, "allow_sending_without_reply": True}


def send_message(token, chat_id, text, reply_to=None, buttons=None):
    """Envía un mensaje y devuelve su ID."""
    payload = {"chat_id": chat_id, "text": text[:4096]}  # máximo de Telegram
    if reply_to:
        payload["reply_parameters"] = reply_to_message(reply_to)
    if buttons:
        payload["reply_markup"] = buttons
    return call(token, "sendMessage", payload)["message_id"]


def send_video(token, chat_id, path, caption, duration, reply_to=None):
    payload = {
        "chat_id": chat_id,
        "caption": caption,
        "width": 1080,
        "height": 1920,
        "duration": round(duration),
        "supports_streaming": "true",
    }
    if reply_to:
        payload["reply_parameters"] = json.dumps(reply_to_message(reply_to))
    with open(path, "rb") as video:
        return call(token, "sendVideo", payload, files={"video": (path.name, video, "video/mp4")})["message_id"]
