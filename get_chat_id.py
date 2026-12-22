"""Muestra el chat ID de quienes han escrito al bot."""

import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv


def main():
    load_dotenv(Path(__file__).resolve().parent / ".env")
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    if not token:
        sys.exit("Falta TELEGRAM_TOKEN en el archivo .env")

    try:
        response = requests.get(f"https://api.telegram.org/bot{token}/getUpdates", timeout=30)
        data = response.json()
    except Exception as error:
        # Solo el tipo: el texto del error puede incluir la URL con el token.
        sys.exit(f"No se pudo consultar Telegram ({type(error).__name__})")

    if not data.get("ok"):
        sys.exit(f"Telegram respondió {response.status_code}: {data.get('description')}")

    chats = {}
    for update in data["result"]:
        message = update.get("message") or update.get("channel_post")
        if message:
            chat = message["chat"]
            chats[chat["id"]] = chat.get("username") or chat.get("title") or chat.get("first_name", "")

    if not chats:
        sys.exit("No hay mensajes recientes. Escribe algo al bot y vuelve a ejecutar el script.")

    for chat_id, name in chats.items():
        print(f"TELEGRAM_CHAT_ID={chat_id}  ({name})")


if __name__ == "__main__":
    main()
