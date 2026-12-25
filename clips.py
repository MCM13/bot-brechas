"""Monta y envía por Telegram los clips de los guiones aprobados (approved.json)."""

import argparse
import json
import logging
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

import montaje
import pausas
import revision
import telegram_api
import voz

BASE_DIR = Path(__file__).resolve().parent
VIDEO_DIR = BASE_DIR / "video"
VOICE_DIR = VIDEO_DIR / "public" / "voz"
OUTPUT_DIR = VIDEO_DIR / "out"
MAX_CLIPS = 2  # por ejecución
MAX_ATTEMPTS = 3
MAX_VIDEO_BYTES = 50_000_000  # límite de Telegram para bots
RENDER_TIMEOUT = 15 * 60  # segundos
CAPTION = "🎬 Clip listo. Recuerda marcarlo como contenido IA al subirlo."
SECRETS = ("TELEGRAM_TOKEN", "TELEGRAM_CHAT_ID", "ANTHROPIC_API_KEY", "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID")

log = logging.getLogger("bot-brechas")


def redact(text):
    """Tacha cualquier clave antes de registrar o enviar un error."""
    for name in SECRETS:
        value = os.getenv(name, "").strip()
        if value:
            text = text.replace(value, "***")
    return re.sub(r"\d{8,}:[\w-]{30,}|\bsk[-_][\w-]{16,}", "***", text)


def run_remotion(*args):
    npx = shutil.which("npx")
    if not npx or not (VIDEO_DIR / "node_modules").exists():
        raise RuntimeError("falta Node o las dependencias del vídeo (npm ci en la carpeta video)")
    # Remotion no necesita las claves, así que no se le pasan.
    env = {name: value for name, value in os.environ.items() if name not in SECRETS}
    try:
        result = subprocess.run(
            [npx, "remotion", *args], cwd=VIDEO_DIR, env=env, timeout=RENDER_TIMEOUT,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Remotion ha tardado más de {RENDER_TIMEOUT // 60} minutos") from None
    if result.returncode != 0:
        output = (result.stderr.strip() or result.stdout.strip())[-1500:]
        raise RuntimeError(f"Remotion ha fallado: {output}")


def compress(path, duration):
    """Vuelve a codificar el vídeo para que ocupe unos 45 MB. Usa el ffmpeg que trae Remotion."""
    kilobits = int(45_000_000 * 8 / duration / 1000) - 128  # se resta el audio
    smaller = path.with_name(f"{path.stem}-comprimido.mp4")
    run_remotion(
        "ffmpeg", "-y", "-i", str(path), "-c:v", "libx264", "-b:v", f"{kilobits}k",
        "-maxrate", f"{kilobits}k", "-bufsize", f"{kilobits * 2}k", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(smaller),
    )
    return smaller


def build_clip(script):
    """Genera la voz y el vídeo. Devuelve (ruta del MP4, duración en segundos)."""
    audio, words = voz.generate_voice(script["texto_locucion"], VOICE_DIR)
    name = Path(audio).stem
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    original, voice = OUTPUT_DIR / f"{name}-original.wav", VOICE_DIR / f"{name}.wav"
    run_remotion("ffmpeg", "-y", "-i", str(VOICE_DIR / audio), "-ac", "1", "-c:a", "pcm_s16le", str(original))
    words = pausas.shorten_pauses(original, voice, words)
    props = montaje.build_props(script, words, f"voz/{voice.name}")

    props_file, video = OUTPUT_DIR / f"{name}.json", OUTPUT_DIR / f"{name}.mp4"
    props_file.write_text(json.dumps(props, ensure_ascii=False, indent=1), encoding="utf-8")
    run_remotion(
        "render", "src/index.tsx", "Clip", str(video), f"--props={props_file}",
        "--codec=h264", "--color-space=bt709", "--jpeg-quality=95", "--log=error",
    )
    if video.stat().st_size > MAX_VIDEO_BYTES:
        log.info("El vídeo pasa de 50 MB: se comprime")
        video = compress(video, props["duracion"])
    return video, props["duracion"]


def pending(approved):
    return [item for item in approved if item.get("estado") == "en_cola"]


def process_item(token, chat_id, approved, item):
    """Monta y envía un clip. Devuelve False si falla."""
    # El intento se apunta antes de empezar, para que cuente aunque se corte la ejecución.
    item["intentos"] += 1
    revision.save_json(revision.APPROVED_FILE, approved)
    try:
        video, duration = build_clip(item["guion"])
        video_id = telegram_api.send_video(token, chat_id, video, CAPTION, duration, reply_to=item["mensaje"])
    except Exception as error:
        reason = redact(str(error) or type(error).__name__)
        log.error("No se pudo montar el clip de '%s': %s", item["titulo"], reason)
        if item["intentos"] >= MAX_ATTEMPTS:
            item["estado"] = "fallido"
            next_step = "No habrá más intentos. Pulsa ✅ en el guion para volver a ponerlo en cola."
        else:
            next_step = "Sigue en cola: lo reintento en la próxima ejecución."
        revision.save_json(revision.APPROVED_FILE, approved)
        notice = (
            f"⚠️ No he podido montar el clip (intento {item['intentos']} de {MAX_ATTEMPTS}).\n\n"
            f"{reason[:1000]}\n\n{next_step}"
        )
        try:
            notice_id = telegram_api.send_message(token, chat_id, notice, reply_to=item["mensaje"])
            revision.add_step(item["mensaje"], notice_id)
        except RuntimeError as notice_error:
            log.error("Tampoco se pudo avisar por Telegram: %s", notice_error)
        return False

    item["estado"] = "clip_enviado"
    revision.save_json(revision.APPROVED_FILE, approved)
    revision.finish_clip(token, chat_id, item["mensaje"], video_id)
    log.info("Clip enviado: %s", item["titulo"])
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pendientes", action="store_true", help="solo muestra cuántos clips hay en cola")
    args = parser.parse_args()

    approved = revision.load_approved()
    queue = pending(approved)
    if args.pendientes:
        print(len(queue))
        return

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        stream=sys.stdout,
    )
    # urllib3 puede escribir en sus avisos la URL completa, que incluye el token.
    logging.getLogger("urllib3").setLevel(logging.CRITICAL)

    load_dotenv(BASE_DIR / ".env")
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        sys.exit("Faltan TELEGRAM_TOKEN o TELEGRAM_CHAT_ID (en .env o en los GitHub Secrets)")

    log.info("Clips en cola: %d", len(queue))
    results = [process_item(token, chat_id, approved, item) for item in queue[:MAX_CLIPS]]
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
