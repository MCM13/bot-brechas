"""Borra del chat de Telegram los mensajes que ya no hacen falta.

Cada guion de state.json lleva en «chat» sus mensajes: id, tipo y fecha de envío (en segundos). Tipos:
aviso, guion, texto (tu locución), paso (confirmaciones y errores) y video.
"""

import logging
import time

import telegram_api

# Horas que se conservan los mensajes de una brecha resuelta. Telegram no deja borrarlos pasadas 48,
# y GitHub puede tardar varias horas entre ejecuciones: conviene no acercarse a ese límite.
HORAS_LIMPIEZA = 40
SIN_RESOLVER = ("pendiente", "aprobado")  # sus brechas no se tocan nunca en la limpieza automática

log = logging.getLogger("bot-brechas")


def track(record, message_id, kind, date=None):
    """Apunta un mensaje para poder borrarlo después. Sin fecha, se toma la hora actual."""
    if all(message["id"] != message_id for message in record["chat"]):
        record["chat"].append({"id": message_id, "tipo": kind, "fecha": date or int(time.time())})


def add_missing(record):
    """Los guiones guardados antes de la limpieza solo tienen los ID: la fecha no se conoce."""
    if "chat" not in record:
        # Orden en «mensajes»: el guion y, por cada texto tuyo, el texto y su confirmación.
        kinds = ["guion"] + ["texto", "paso"] * len(record["mensajes"])
        record["chat"] = [{"id": i, "tipo": kind, "fecha": None} for i, kind in zip(record["mensajes"], kinds)]


def learn_from_button(state, record, message):
    """Completa con los datos de una pulsación lo que falte: la fecha del guion y el ID del aviso."""
    for known in record["chat"]:
        if known["id"] == message["message_id"] and not known["fecha"]:
            known["fecha"] = message.get("date") or None  # Telegram manda 0 si el mensaje es antiguo

    # El primer guion de una brecha responde al aviso; las demás versiones, al guion anterior.
    original = message.get("reply_to_message")
    if original and message["message_id"] == record["mensajes"][0]:
        tracked = {known["id"] for other in state["guiones"] for known in other["chat"]}
        if original["message_id"] not in tracked:
            track(record, original["message_id"], "aviso", original.get("date"))


def delete(token, chat_id, records, should_delete):
    """Borra los mensajes elegidos. Los que Telegram no deja borrar se registran, se olvidan y se devuelven."""
    rejected = []
    for record in records:
        remaining = []
        for message in record["chat"]:
            if not should_delete(message):
                remaining.append(message)
                continue
            try:
                telegram_api.call(token, "deleteMessage", {"chat_id": chat_id, "message_id": message["id"]})
            except telegram_api.RejectedError as error:
                log.warning("No se puede borrar el mensaje %s (%s): %s", message["id"], message["tipo"], error)
                rejected.append(message)
            except RuntimeError as error:
                # Fallo pasajero: se conserva para intentarlo en la limpieza automática.
                log.warning("Mensaje %s sin borrar por ahora: %s", message["id"], error)
                remaining.append(message)
        record["chat"] = remaining
    return rejected


def remove_buttons(token, chat_id, message_id):
    """Quita los botones de un guion descartado que no se ha podido borrar, para que se note."""
    try:
        telegram_api.call(token, "editMessageReplyMarkup", {"chat_id": chat_id, "message_id": message_id})
    except RuntimeError as error:
        log.info("No se pudieron quitar los botones del mensaje %s: %s", message_id, error)


def after_clip(token, chat_id, record, versions):
    """Con el clip enviado, deja solo el aviso, el guion final y el vídeo."""
    last_text = max((message["id"] for message in record["chat"] if message["tipo"] == "texto"), default=None)
    delete(
        token, chat_id, [record],
        lambda message: message["tipo"] == "paso" or (message["tipo"] == "texto" and message["id"] != last_text),
    )
    replaced = [v for v in versions if v is not record and v["estado"] in ("sustituido", "descartado")]
    delete(token, chat_id, replaced, lambda message: message["tipo"] not in ("aviso", "video"))


def clean_resolved(token, chat_id, state):
    """Borra los mensajes con más de HORAS_LIMPIEZA horas de las brechas que ya están resueltas."""
    active = {record["enlace"] for record in state["guiones"] if record["estado"] in SIN_RESOLVER}
    resolved = [record for record in state["guiones"] if record["enlace"] not in active]
    limit = time.time() - HORAS_LIMPIEZA * 3600
    before = sum(len(record["chat"]) for record in resolved)
    # Sin fecha no se sabe si toca borrarlo: solo pasa con guiones anteriores a la limpieza.
    delete(token, chat_id, resolved, lambda message: message["fecha"] and message["fecha"] <= limit)
    if removed := before - sum(len(record["chat"]) for record in resolved):
        log.info("Limpieza automática: %d mensajes de brechas resueltas", removed)
