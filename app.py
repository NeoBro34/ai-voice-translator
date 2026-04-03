import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from werkzeug.utils import secure_filename

from services.voice_pipeline import SUPPORTED_DIRECTIONS, translate_audio_file


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"


def load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue

        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file(ENV_PATH)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024
app.config["ALLOWED_EXTENSIONS"] = {
    "mp3",
    "mp4",
    "mpeg",
    "mpga",
    "m4a",
    "wav",
    "webm",
    "ogg",
}


def is_allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False
    extension = filename.rsplit(".", 1)[1].lower()
    return extension in app.config["ALLOWED_EXTENSIONS"]


def process_audio_request(audio_file, direction_key: str):
    if not audio_file or not audio_file.filename:
        raise ValueError("Iltimos, audio fayl tanlang.")
    if direction_key not in SUPPORTED_DIRECTIONS:
        raise ValueError("Tarjima yo'nalishi noto'g'ri tanlandi.")
    if not is_allowed_file(audio_file.filename):
        raise ValueError("Qo'llab-quvvatlanadigan audio format yuklang.")

    return translate_audio_file(
        filename=secure_filename(audio_file.filename),
        file_stream=audio_file.stream,
        content_type=audio_file.mimetype,
        direction_key=direction_key,
    )


@app.route("/", methods=["GET", "POST"])
def index():
    transcript = ""
    translation = ""
    error = ""
    selected_direction = request.form.get("direction", "uz-ko")

    if request.method == "POST":
        audio_file = request.files.get("audio")

        try:
            result = process_audio_request(audio_file, selected_direction)
            transcript = result.transcript
            translation = result.text
        except Exception as exc:
            error = f"Tarjima jarayonida xatolik yuz berdi: {exc}"

    return render_template(
        "index.html",
        transcript=transcript,
        translation=translation,
        error=error,
        selected_direction=selected_direction,
        directions=SUPPORTED_DIRECTIONS,
    )


@app.route("/api/translate-audio", methods=["POST"])
def translate_audio_api():
    audio_file = request.files.get("audio")
    direction_key = request.form.get("direction", "uz-ko")

    try:
        result = process_audio_request(audio_file, direction_key)
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    return jsonify(
        {
            "ok": True,
            "direction": result.direction.key,
            "source_label": result.direction.source_label,
            "target_label": result.direction.target_label,
            "transcript": result.transcript,
            "translation": result.text,
        }
    )


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "true").lower() == "true",
    )
