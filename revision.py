"""Revisión de guiones desde Telegram: aprobar, rehacer, descartar o sustituir el texto."""

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import guion
import montaje
import telegram_api

BASE_DIR = Path(__file__).resolve().parent
STATE_FILE = BASE_DIR / "state.json"  # offset de getUpdates y guiones enviados
APPROVED_FILE = BASE_DIR / "approved.json"  # cola de guiones para montar el clip
MAX_RECORDS = 200  # guiones que se recuerdan en state.json
MAX_HOOK_WORDS = 14  # con más, el gancho se avisa como muy largo para la pantalla
BUTTONS = {
    "inline_keyboard": [
        [{"text": "✅ Hacer clip", "callback_data": "ok"}],
        [
            {"text": "🔄 Otro guion", "callback_data": "otro"},
            {"text": "❌ Descartar", "callback_data": "no"},
        ],
    ]
}

log = logging.getLogger("bot-brechas")


def save_json(path, data):
    # Se escribe en un temporal y se renombra para no dejar el archivo a medias.
    tmp_file = path.with_suffix(".tmp")
    tmp_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_file.replace(path)


def load_state():
    state = {"offset": 0, "ultima_actividad": 0, "guiones": []}
    try:
        state.update(json.loads(STATE_FILE.read_text(encoding="utf-8")))
    except FileNotFoundError:
        pass
    except (ValueError, TypeError):
        log.error("state.json está dañado: se empieza de cero")
    return state


def load_approved():
    # Si está dañado se lanza el error: es preferible a sobrescribir los aprobados.
    if not APPROVED_FILE.exists():
        return []
    return json.loads(APPROVED_FILE.read_text(encoding="utf-8"))


def send_script(token, chat_id, state, link, title, reply_to=None, previous=None):
    """Genera un guion, lo envía con botones y lo apunta en state.json."""
    script = guion.create_script(link, previous)
    message = f"{guion.format_script(script, title)}\n\n⚠️ Contrástalo con la ficha antes de grabar: {link}"
    message_id = telegram_api.send_message(token, chat_id, message, reply_to, BUTTONS)
    record = {"mensajes": [message_id], "enlace": link, "titulo": title, "guion": script, "estado": "pendiente"}
    state["guiones"] = (state["guiones"] + [record])[-MAX_RECORDS:]
    save_json(STATE_FILE, state)


def find_record(state, message_id):
    return next((r for r in state["guiones"] if message_id in r["mensajes"]), None)


def set_record_status(message_id, status):
    state = load_state()
    record = find_record(state, message_id)
    if record:
        record["estado"] = status
        save_json(STATE_FILE, state)


def approved_item(record):
    """Entrada de approved.json con esta misma versión del guion, o None."""
    return next(
        (a for a in load_approved() if a["enlace"] == record["enlace"] and a.get("guion") == record["guion"]), None
    )


def approve(record):
    # Un solo guion aprobado por brecha: el último que se aprueba.
    approved = [a for a in load_approved() if a["enlace"] != record["enlace"]]
    approved.append({
        "enlace": record["enlace"],
        "titulo": record["titulo"],
        "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mensaje": record["mensajes"][0],
        "estado": "en_cola",  # después: clip_enviado o fallido
        "intentos": 0,
        "guion": record["guion"],
    })
    save_json(APPROVED_FILE, approved)
    record["estado"] = "aprobado"


def discard(record):
    # Solo sale de la cola si lo aprobado es justo esta versión. Los guiones antiguos no tienen «guion».
    if "guion" in record and approved_item(record):
        save_json(APPROVED_FILE, [a for a in load_approved() if a["enlace"] != record["enlace"]])
    record["estado"] = "descartado"


def answer_callback(token, query, text):
    """Quita el «cargando» del botón. Telegram lo rechaza si la pulsación es antigua."""
    try:
        telegram_api.call(token, "answerCallbackQuery", {"callback_query_id": query["id"], "text": text})
    except RuntimeError as error:
        log.info("No se pudo responder a la pulsación (normal si han pasado minutos): %s", error)


def handle_button(token, chat_id, state, query, budget):
    """Atiende un botón y devuelve cuántos guiones se pueden generar todavía."""
    action = query.get("data")
    message_id = query["message"]["message_id"]
    record = find_record(state, message_id)
    log.info("Botón «%s» en el mensaje %s: %s", action, message_id, record["titulo"] if record else "guion no encontrado")

    def reply(text):
        telegram_api.send_message(token, chat_id, text, reply_to=message_id)

    if record is None or action not in ("ok", "otro", "no"):
        answer_callback(token, query, "No encuentro ese guion")
        reply("No encuentro ese guion, así que no puedo procesar el botón.")
    elif action == "no":
        discard(record)
        answer_callback(token, query, "Descartado")
        reply("Descartado")
        log.info("Guion descartado: %s", record["titulo"])
    elif "guion" not in record and action == "ok":
        answer_callback(token, query, "Guion antiguo")
        reply("Este guion es anterior a los clips automáticos. Pulsa 🔄 para generar uno nuevo.")
    elif action == "ok" and (item := approved_item(record)) and item["estado"] != "fallido":
        already = "El clip de este guion ya está enviado" if item["estado"] == "clip_enviado" else "Ya estaba en cola"
        answer_callback(token, query, already)
        reply(already)
    elif action == "ok":
        approve(record)
        answer_callback(token, query, "Aprobado")
        reply("Aprobado, en cola para montar el clip")
        log.info("Guion aprobado: %s", record["titulo"])
    elif budget <= 0 or not guion.has_api_key():
        answer_callback(token, query, "Ahora no puedo generar otro")
        reply("Ahora no puedo generar otro guion (sin clave o límite alcanzado). Vuelve a pulsar más tarde.")
    else:
        budget -= 1
        answer_callback(token, query, "Generando otro guion…")
        previous = record["guion"]["texto_locucion"] if "guion" in record else None
        try:
            send_script(token, chat_id, state, record["enlace"], record["titulo"], message_id, previous)
            log.info("Guion nuevo enviado: %s", record["titulo"])
        except Exception as error:
            log.error("No se pudo generar otro guion de '%s': %s", record["titulo"], error)
            reply("⚠️ No he podido generar otro guion. Vuelve a pulsar el botón más tarde.")
    return budget


def handle_reply(token, chat_id, state, message):
    """Si respondes con texto a un guion, ese texto pasa a ser la locución."""
    original = message.get("reply_to_message")
    text = message.get("text", "").strip()
    if not original or not text or text.startswith("/"):
        log.info("Mensaje sin procesar: no es una respuesta con texto a un guion")
        return

    def reply(text, buttons=None):
        return telegram_api.send_message(token, chat_id, text, message["message_id"], buttons)

    record = find_record(state, original["message_id"])
    if record is None:
        reply("Para cambiar un guion, responde directamente al mensaje del guion.")
        return
    if "guion" not in record:
        reply("Este guion es anterior a los clips automáticos. Pulsa 🔄 para generar uno nuevo.")
        return
    try:
        montaje.split_scenes(guion.with_closing(text))
    except RuntimeError as error:
        reply(f"No he cambiado el guion: {error}.")
        return

    item = approved_item(record)
    hook = montaje.first_sentence(text)
    record["guion"] = {**record["guion"], "gancho": hook, "texto_locucion": guion.with_closing(text)}
    record["mensajes"].append(message["message_id"])
    if item and item["estado"] == "en_cola":
        approve(record)
        confirmation = "✏️ Guardado como locución final. Ya estaba aprobado: he actualizado la cola."
    else:
        record["estado"] = "pendiente"
        confirmation = "✏️ Guardado como locución final. Pulsa ✅ para ponerlo en cola."
    confirmation += f"\n\n🖥️ Gancho en pantalla: «{hook}»"
    count = len(hook.split())
    if count > MAX_HOOK_WORDS:
        confirmation += (
            f"\n\n⚠️ Tiene {count} palabras: es muy largo para la pantalla (mejor {MAX_HOOK_WORDS} como "
            "máximo). Lo uso igualmente, con la letra más pequeña."
        )
    if short_hook := record["guion"].get("gancho_corto"):
        confirmation += f"\n\n📲 Antes sale el móvil con «{short_hook.upper()}» y la notificación del guion, sin cambios."
    confirmation += "\n\nLos datos y los consejos que se ven en pantalla siguen siendo los del guion original."
    record["mensajes"].append(reply(confirmation, BUTTONS))
    log.info("Locución sustituida por tu texto: %s", record["titulo"])


def align_hooks(state):
    """Pone el gancho de la voz en los guiones con texto tuyo que se guardaron antes de este cambio."""
    for record in state["guiones"]:
        # Solo hay más de un mensaje si has respondido con tu propia locución.
        if "guion" not in record or len(record["mensajes"]) < 2 or record["estado"] not in ("pendiente", "aprobado"):
            continue
        hook = montaje.first_sentence(record["guion"]["texto_locucion"])
        if record["guion"]["gancho"] == hook:
            continue
        updated = {**record["guion"], "gancho": hook}
        approved = load_approved()
        for item in approved:
            if item["enlace"] == record["enlace"] and item.get("guion") == record["guion"]:
                item["guion"] = updated
                save_json(APPROVED_FILE, approved)
        record["guion"] = updated
        save_json(STATE_FILE, state)
        log.info("Gancho en pantalla igualado a tu locución: %s", record["titulo"])


def is_mine(update, chat_id):
    """True solo si la pulsación o el mensaje son tuyos y en tu chat."""
    if "callback_query" in update:
        source = update["callback_query"]
        chat = source.get("message", {}).get("chat", {})
    else:
        source = update.get("message", {})
        chat = source.get("chat", {})
    return str(source.get("from", {}).get("id")) == chat_id and str(chat.get("id")) == chat_id


def process_updates(token, chat_id, budget):
    """Procesa las pulsaciones y respuestas pendientes. Devuelve False si alguna falla."""
    state = load_state()
    align_hooks(state)
    # Tras una semana sin actividad, Telegram puede reiniciar la numeración.
    offset = state["offset"] if time.time() - state["ultima_actividad"] < 6 * 24 * 3600 else 0
    updates = telegram_api.call(
        token, "getUpdates",
        {"offset": offset, "timeout": 0, "allowed_updates": ["message", "callback_query"]},
    )
    log.info("Pulsaciones y mensajes recibidos: %d", len(updates))

    all_ok = True
    for update in updates:
        try:
            if not is_mine(update, chat_id):
                log.info("Ignorado un mensaje de otro usuario")
            elif "callback_query" in update:
                budget = handle_button(token, chat_id, state, update["callback_query"], budget)
            elif "message" in update:
                handle_reply(token, chat_id, state, update["message"])
        except Exception as error:
            all_ok = False
            log.error("No se pudo procesar una pulsación o respuesta: %s: %s", type(error).__name__, error)
        # Se avanza aunque falle, para que un error no se repita en cada ejecución.
        state["offset"] = update["update_id"] + 1
        state["ultima_actividad"] = int(time.time())
        save_json(STATE_FILE, state)
    return all_ok
