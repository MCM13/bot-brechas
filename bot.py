"""Vigila el feed RSS de brechas.es y avisa por Telegram de las brechas nuevas."""

import argparse
import html
import json
import logging
import os
import re
import sys
import time
from pathlib import Path

import feedparser
import requests
from dotenv import load_dotenv

import guion
import revision
import telegram_api
from guion import USER_AGENT

FEED_URL = "https://brechas.es/rss.xml"
CHECK_INTERVAL = 15 * 60  # segundos
REQUEST_TIMEOUT = 30  # segundos
HIGH_RISK = {"riesgo alto", "riesgo muy alto"}  # categorías del feed que llevan guion
MAX_SCRIPTS = 5  # guiones por revisión, para limitar el gasto
BASE_DIR = Path(__file__).resolve().parent
SEEN_FILE = BASE_DIR / "seen.json"

log = logging.getLogger("bot-brechas")


def load_seen():
    """Devuelve los IDs ya vistos, o None si todavía no hay un seen.json válido."""
    try:
        return set(json.loads(SEEN_FILE.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return None
    except (ValueError, TypeError):
        log.error("seen.json está dañado: se vuelve a crear sin enviar avisos")
        return None


def save_seen(seen):
    revision.save_json(SEEN_FILE, sorted(seen))


def entry_id(entry):
    return entry.get("id") or entry.get("link")


def fetch_entries():
    # Se descarga con requests porque feedparser no permite fijar un timeout.
    response = requests.get(FEED_URL, timeout=REQUEST_TIMEOUT, headers={"User-Agent": USER_AGENT})
    if response.status_code == 403:
        # CF-Ray identifica la petición bloqueada; sirve para reclamar al dueño de la web.
        raise RuntimeError(
            "403 Forbidden: brechas.es está BLOQUEANDO las peticiones del bot desde este servidor "
            f"(User-Agent: {USER_AGENT}; CF-Ray: {response.headers.get('CF-Ray', 'no disponible')})"
        )
    response.raise_for_status()
    entries = feedparser.parse(response.content).entries
    if not entries:
        raise RuntimeError("El feed no contiene entradas (¿respuesta no válida?)")
    return entries


def format_message(entry):
    lines = [f"🚨 {entry.get('title', 'Brecha sin título')}"]

    date = entry.get("published_parsed") or entry.get("updated_parsed")
    if date:
        lines.append(f"📅 {time.strftime('%d/%m/%Y', date)}")

    summary = html.unescape(re.sub(r"<[^>]+>", "", entry.get("summary", ""))).strip()
    if summary:
        lines.append(f"\n{summary[:1000]}")

    lines.append(f"\n🔗 {entry.get('link', '')}")
    return "\n".join(lines)


def is_high_risk(entry):
    return any(tag.get("term", "").strip().lower() in HIGH_RISK for tag in entry.get("tags", []))


def send_scripts(token, chat_id, alerts):
    """Envía el guion de cada aviso (entrada, ID del mensaje). Un fallo aquí solo se registra.

    Devuelve cuántos guiones ha intentado generar.
    """
    if not alerts:
        return 0
    if not guion.has_api_key():
        log.warning("Falta ANTHROPIC_API_KEY: no se generan guiones")
        return 0

    if len(alerts) > MAX_SCRIPTS:
        log.warning("Límite de %d guiones: %d brechas se quedan sin él", MAX_SCRIPTS, len(alerts) - MAX_SCRIPTS)

    for entry, message_id in alerts[:MAX_SCRIPTS]:
        title = entry.get("title", "Brecha sin título")
        try:
            state = revision.load_state()
            script = guion.create_script(entry.get("link"))
            revision.send_script(token, chat_id, state, entry.get("link"), title, script, message_id, alert_id=message_id)
        except Exception as error:
            log.error("No se pudo generar o enviar el guion de '%s': %s", title, error)
        else:
            log.info("Guion enviado: %s", title)
    return len(alerts[:MAX_SCRIPTS])


def check_feed(token, chat_id):
    """Revisa el feed y avisa de lo nuevo.

    Devuelve (todos los avisos enviados, guiones intentados).
    """
    entries = fetch_entries()
    seen = load_seen()

    if seen is None:
        save_seen({entry_id(entry) for entry in entries})
        log.info("Primera ejecución: %d entradas marcadas como vistas sin enviar", len(entries))
        return True, 0

    new_entries = [entry for entry in entries if entry_id(entry) not in seen]
    log.info("Feed revisado: %d entradas, %d nuevas", len(entries), len(new_entries))

    # El feed va de más reciente a más antigua; se envían en orden cronológico.
    all_sent = True
    high_risk_alerts = []
    for entry in reversed(new_entries):
        try:
            message_id = telegram_api.send_message(token, chat_id, format_message(entry))
        except RuntimeError as error:
            # No se marca como vista, así se reintenta en la siguiente revisión.
            log.error("No se pudo enviar '%s': %s", entry.get("title"), error)
            all_sent = False
        else:
            seen.add(entry_id(entry))
            save_seen(seen)
            log.info("Enviada: %s", entry.get("title"))
            if is_high_risk(entry):
                high_risk_alerts.append((entry, message_id))
        time.sleep(1)  # para no superar el límite de mensajes de Telegram

    # Los guiones van al final: ningún aviso espera a Claude.
    used = send_scripts(token, chat_id, high_risk_alerts)
    return all_sent, used


def run_check(token, chat_id):
    """Hace una revisión sin dejar que un error tumbe el bot. Devuelve True si todo fue bien."""
    ok, used = False, 0
    try:
        ok, used = check_feed(token, chat_id)
    except (requests.RequestException, RuntimeError) as error:
        log.error("No se pudo revisar el feed: %s", error)
    except Exception:
        log.exception("Error inesperado")

    # Las pulsaciones se atienden aunque falle el feed.
    try:
        ok = revision.process_updates(token, chat_id, MAX_SCRIPTS - used) and ok
    except RuntimeError as error:
        log.error("No se pudieron leer las pulsaciones: %s", error)
        ok = False
    except Exception:
        log.exception("Error inesperado al leer las pulsaciones")
        ok = False
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="hace una sola revisión y termina")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )
    # urllib3 puede escribir en sus avisos la URL completa, que incluye el token.
    logging.getLogger("urllib3").setLevel(logging.CRITICAL)
    # Sin el detalle de las peticiones a Claude.
    for name in ("anthropic", "httpx2", "httpcore2"):
        logging.getLogger(name).setLevel(logging.WARNING)

    load_dotenv(BASE_DIR / ".env")
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        sys.exit("Faltan TELEGRAM_TOKEN o TELEGRAM_CHAT_ID (en .env o en los GitHub Secrets)")

    if args.once:
        # Código de salida 1 si algo falla, para que GitHub marque la ejecución en rojo.
        sys.exit(0 if run_check(token, chat_id) else 1)

    log.info("Bot en marcha: se revisa el feed cada %d minutos", CHECK_INTERVAL // 60)
    while True:
        run_check(token, chat_id)
        time.sleep(CHECK_INTERVAL)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log.info("Bot detenido")
