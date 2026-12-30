"""Revisión de guiones desde Telegram: aprobar, rehacer, descartar o sustituir el texto."""

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import guion
import limpieza
import montaje
import noticia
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
    for record in state["guiones"]:
        limpieza.add_missing(record)
    return state


def load_approved():
    # Si está dañado se lanza el error: es preferible a sobrescribir los aprobados.
    if not APPROVED_FILE.exists():
        return []
    return json.loads(APPROVED_FILE.read_text(encoding="utf-8"))


def send_script(token, chat_id, state, link, title, script, reply_to=None, alert_id=None, alert_date=None):
    """Envía un guion con botones y lo apunta en state.json.

    `alert_id` es el mensaje del que sale el guion: el aviso de la brecha o tu comando /noticia.
    """
    source = "el artículo" if noticia.is_news(script) else "la ficha"
    message = f"{guion.format_script(script, title)}\n\n⚠️ Contrástalo con {source} antes de grabar: {link}"
    message_id = telegram_api.send_message(token, chat_id, message, reply_to, BUTTONS)
    record = {
        "mensajes": [message_id],  # los que sirven para encontrar el guion al pulsar o responder
        "chat": [],  # todos los que se podrán borrar (ver limpieza.py)
        "enlace": link,
        "titulo": title,
        "guion": script,
        "estado": "pendiente",  # después: aprobado, sustituido, descartado o clip_enviado
    }
    if alert_id:
        limpieza.track(record, alert_id, "aviso", alert_date)
    limpieza.track(record, message_id, "guion")
    state["guiones"] = (state["guiones"] + [record])[-MAX_RECORDS:]
    save_json(STATE_FILE, state)


def find_record(state, message_id):
    return next((r for r in state["guiones"] if message_id in r["mensajes"]), None)


def find_versions(state, record):
    """Todos los guiones de la misma brecha, del más antiguo al más reciente."""
    return [r for r in state["guiones"] if r["enlace"] == record["enlace"]]


def add_step(script_id, message_id):
    """Apunta un mensaje intermedio del guion, para borrarlo cuando se envíe el clip."""
    state = load_state()
    if record := find_record(state, script_id):
        limpieza.track(record, message_id, "paso")
        save_json(STATE_FILE, state)


def finish_clip(token, chat_id, script_id, video_id):
    """Marca el guion como enviado y borra del chat los mensajes intermedios."""
    state = load_state()
    record = find_record(state, script_id)
    if record is None:
        return
    record["estado"] = "clip_enviado"
    limpieza.track(record, video_id, "video")
    save_json(STATE_FILE, state)
    limpieza.after_clip(token, chat_id, record, find_versions(state, record))
    save_json(STATE_FILE, state)


def approved_item(record):
    """Entrada de approved.json con esta misma versión del guion, o None."""
    return next(
        (a for a in load_approved() if a["enlace"] == record["enlace"] and a.get("guion") == record["guion"]), None
    )


def approve(state, record):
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
    for other in find_versions(state, record):
        if other["estado"] in limpieza.SIN_RESOLVER:
            other["estado"] = "sustituido"
    record["estado"] = "aprobado"


def discard(record):
    # Solo sale de la cola si lo aprobado es justo esta versión. Los guiones antiguos no tienen «guion».
    if "guion" in record and approved_item(record):
        save_json(APPROVED_FILE, [a for a in load_approved() if a["enlace"] != record["enlace"]])
    record["estado"] = "descartado"


def discard_and_delete(token, chat_id, state, record):
    """Descarta el guion y sus versiones anteriores, y borra sus mensajes.

    Si queda otra versión pendiente, en cola o con el clip enviado, esa y el aviso se conservan.
    """
    versions = find_versions(state, record)
    position = next(i for i, version in enumerate(versions) if version is record)
    discarded = [v for v in versions[:position] if v["estado"] in ("pendiente", "sustituido", "descartado")] + [record]
    for version in discarded:
        discard(version)
    # Al aprobar este guion se apartaron los más recientes: vuelven a estar pendientes.
    for version in versions[position + 1:]:
        if version["estado"] == "sustituido" and version["chat"]:
            version["estado"] = "pendiente"

    everything = all(version["estado"] in ("descartado", "sustituido") for version in versions)
    rejected = limpieza.delete(
        token, chat_id, versions if everything else discarded,
        lambda message: message["tipo"] != "video" and (everything or message["tipo"] != "aviso"),
    )
    for message in rejected:
        if message["tipo"] == "guion":
            limpieza.remove_buttons(token, chat_id, message["id"])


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
        sent_id = telegram_api.send_message(token, chat_id, text, reply_to=message_id)
        if record:
            limpieza.track(record, sent_id, "paso")

    if record:
        limpieza.learn_from_button(state, record, query["message"])
    if record is None or action not in ("ok", "otro", "no"):
        answer_callback(token, query, "No encuentro ese guion")
        reply("No encuentro ese guion, así que no puedo procesar el botón.")
    elif action == "no":
        # Sin mensaje de confirmación: basta el aviso emergente y que desaparezcan los mensajes.
        answer_callback(token, query, "Descartado")
        discard_and_delete(token, chat_id, state, record)
        log.info("Guion descartado: %s", record["titulo"])
    elif "guion" not in record and action == "ok":
        answer_callback(token, query, "Guion antiguo")
        reply("Este guion es anterior a los clips automáticos. Pulsa 🔄 para generar uno nuevo.")
    elif action == "ok" and (item := approved_item(record)) and item["estado"] != "fallido":
        already = "El clip de este guion ya está enviado" if item["estado"] == "clip_enviado" else "Ya estaba en cola"
        answer_callback(token, query, already)
        reply(already)
    elif action == "ok":
        approve(state, record)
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
            if noticia.is_news(record.get("guion")):
                script = noticia.create_script(noticia.fetch_article(record["enlace"]), previous)
            else:
                script = guion.create_script(record["enlace"], previous)
            send_script(token, chat_id, state, record["enlace"], record["titulo"], script, message_id)
            log.info("Guion nuevo enviado: %s", record["titulo"])
        except noticia.ArticleError as error:
            log.error("Artículo no disponible (%s): %s", record["enlace"], error)
            reply(f"⚠️ {error}. Vuelve a pulsar el botón más tarde.")
        except Exception as error:
            log.error("No se pudo generar otro guion de '%s': %s", record["titulo"], error)
            reply("⚠️ No he podido generar otro guion. Vuelve a pulsar el botón más tarde.")
    return budget


def handle_news(token, chat_id, state, message, argument, budget):
    """Atiende «/noticia <url>» y devuelve cuántos guiones se pueden generar todavía."""
    message_id = message["message_id"]

    def reply(text):
        telegram_api.send_message(token, chat_id, text, reply_to=message_id)

    url = noticia.clean_url(argument)
    if url is None:
        reply("Escribe el comando con el enlace del artículo:\n/noticia https://ejemplo.com/articulo")
        return budget
    if budget <= 0 or not guion.has_api_key():
        reply("Ahora no puedo generar el guion (sin clave o límite alcanzado). Vuelve a enviar el comando más tarde.")
        return budget

    try:
        article = noticia.fetch_article(url)
    except noticia.ArticleError as error:
        log.error("Artículo no disponible (%s): %s", url, error)
        reply(f"⚠️ {error}.")
        return budget

    budget -= 1
    try:
        script = noticia.create_script(article)
        send_script(
            token, chat_id, state, url, article["titulo"], script, message_id,
            alert_id=message_id, alert_date=message.get("date"),
        )
        log.info("Guion de noticia enviado: %s", article["titulo"])
    except Exception as error:
        log.error("No se pudo generar el guion de la noticia '%s': %s", article["titulo"], error)
        reply("⚠️ He leído el artículo, pero no he podido generar el guion. Vuelve a enviar el comando más tarde.")
    return budget


def handle_reply(token, chat_id, state, message):
    """Si respondes con texto a un guion, ese texto pasa a ser la locución."""
    original = message.get("reply_to_message")
    text = message.get("text", "").strip()
    if not original or not text or text.startswith("/"):
        log.info("Mensaje sin procesar: no es una respuesta con texto a un guion")
        return

    record = find_record(state, original["message_id"])

    def reply(text, buttons=None, kind="paso"):
        """Responde y apunta tu mensaje (`kind`) y la respuesta, para borrarlos después."""
        sent_id = telegram_api.send_message(token, chat_id, text, message["message_id"], buttons)
        if record:
            limpieza.track(record, message["message_id"], kind, message.get("date"))
            limpieza.track(record, sent_id, "paso")
        return sent_id

    if record is None:
        reply("Para cambiar un guion, responde directamente al mensaje del guion.")
        return
    if "guion" not in record:
        reply("Este guion es anterior a los clips automáticos. Pulsa 🔄 para generar uno nuevo.")
        return
    narration = guion.with_closing(text, noticia.CIERRE if noticia.is_news(record["guion"]) else guion.CIERRE)
    try:
        montaje.split_scenes(narration)
    except RuntimeError as error:
        reply(f"No he cambiado el guion: {error}.")
        return

    item = approved_item(record)
    hook = montaje.first_sentence(text)
    record["guion"] = {**record["guion"], "gancho": hook, "texto_locucion": narration}
    record["mensajes"].append(message["message_id"])
    if item and item["estado"] == "en_cola":
        approve(state, record)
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
    record["mensajes"].append(reply(confirmation, BUTTONS, kind="texto"))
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
            elif (argument := noticia.parse_command(update["message"].get("text", ""))) is not None:
                budget = handle_news(token, chat_id, state, update["message"], argument, budget)
            else:
                handle_reply(token, chat_id, state, update["message"])
        except Exception as error:
            all_ok = False
            log.error("No se pudo procesar una pulsación o respuesta: %s: %s", type(error).__name__, error)
        # Se avanza aunque falle, para que un error no se repita en cada ejecución.
        state["offset"] = update["update_id"] + 1
        state["ultima_actividad"] = int(time.time())
        save_json(STATE_FILE, state)

    # Después de las pulsaciones, por si alguna reabre una brecha que ya estaba resuelta.
    limpieza.clean_resolved(token, chat_id, state)
    save_json(STATE_FILE, state)
    return all_ok
