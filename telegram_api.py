"""Llamadas a la API de Telegram, sin que el token pueda acabar en un log."""

import requests

REQUEST_TIMEOUT = 30  # segundos


def call(token, method, payload):
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{token}/{method}", json=payload, timeout=REQUEST_TIMEOUT
        )
        data = response.json()
    except Exception as error:
        # El texto del error puede incluir la URL, y la URL incluye el token:
        # solo se registra el tipo de error.
        raise RuntimeError(f"fallo al conectar con Telegram ({type(error).__name__})") from None

    if not data.get("ok"):
        raise RuntimeError(f"Telegram respondió {response.status_code}: {data.get('description')}")
    return data.get("result")


def send_message(token, chat_id, text, reply_to=None, buttons=None):
    """Envía un mensaje y devuelve su ID."""
    payload = {"chat_id": chat_id, "text": text[:4096]}  # máximo de Telegram
    if reply_to:
        payload["reply_parameters"] = {"message_id": reply_to, "allow_sending_without_reply": True}
    if buttons:
        payload["reply_markup"] = buttons
    return call(token, "sendMessage", payload)["message_id"]
