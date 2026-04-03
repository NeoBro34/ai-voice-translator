import os
import json
import base64
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, Optional

import httpx
from openai import OpenAI


@dataclass(frozen=True)
class TranslationDirection:
    key: str
    source_lang_code: str
    target_lang_code: str
    source_label: str
    target_label: str


@dataclass(frozen=True)
class VoiceTranslationResult:
    transcript: str
    text: str
    direction: TranslationDirection


SUPPORTED_DIRECTIONS = {
    "uz-ko": TranslationDirection(
        key="uz-ko",
        source_lang_code="uz",
        target_lang_code="ko",
        source_label="Uzbek",
        target_label="Korean",
    ),
    "ko-uz": TranslationDirection(
        key="ko-uz",
        source_lang_code="ko",
        target_lang_code="uz",
        source_label="Korean",
        target_label="Uzbek",
    ),
}


def get_client() -> OpenAI:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY topilmadi. Uni .env faylga yozing.")
    return OpenAI(api_key=api_key)


def get_openrouter_api_key() -> Optional[str]:
    return os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")


def should_use_openrouter() -> bool:
    api_key = get_openrouter_api_key()
    return bool(api_key and api_key.startswith("sk-or-v1"))


def detect_audio_format(filename: str, content_type: Optional[str]) -> str:
    if content_type:
        subtype = content_type.split("/")[-1].lower()
        if subtype in {"mpeg", "mp3"}:
            return "mp3"
        if subtype in {"x-m4a", "m4a"}:
            return "m4a"
        if subtype in {"wav", "wave", "x-wav"}:
            return "wav"
        if subtype in {"ogg", "vorbis"}:
            return "ogg"
        if subtype == "webm":
            return "webm"

    extension = Path(filename).suffix.lower().lstrip(".")
    if extension == "mpga":
        return "mp3"
    return extension or "wav"


def extract_json_object(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        parts = cleaned.split("```")
        if len(parts) >= 3:
            cleaned = parts[1]
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
        cleaned = cleaned.strip()

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("Model JSON formatda javob qaytarmadi.")

    return json.loads(cleaned[start : end + 1])


def transcribe_audio_file(
    *,
    client: OpenAI,
    filename: str,
    file_stream: BinaryIO,
    content_type: Optional[str],
    direction: TranslationDirection,
) -> str:
    file_stream.seek(0)
    result = client.audio.transcriptions.create(
        model=os.getenv("OPENAI_AUDIO_MODEL", "whisper-1"),
        file=(filename, file_stream, content_type or "application/octet-stream"),
        language=direction.source_lang_code,
    )
    return result.text.strip()


def translate_text(
    *,
    client: OpenAI,
    text: str,
    direction: TranslationDirection,
) -> str:
    completion = client.chat.completions.create(
        model=os.getenv("OPENAI_TEXT_MODEL", "gpt-4.1-mini"),
        temperature=0.2,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a precise translation assistant. "
                    "Translate naturally while preserving meaning, tone, and intent. "
                    "Return only the translated text."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Translate this text from {direction.source_label} to "
                    f"{direction.target_label}:\n\n{text}"
                ),
            },
        ],
    )
    content = completion.choices[0].message.content or ""
    return content.strip()


def translate_audio_file(
    *,
    filename: str,
    file_stream: BinaryIO,
    content_type: Optional[str],
    direction_key: str,
) -> VoiceTranslationResult:
    direction = SUPPORTED_DIRECTIONS.get(direction_key)
    if not direction:
        raise ValueError("Qo'llab-quvvatlanmaydigan tarjima yo'nalishi.")

    if should_use_openrouter():
        return translate_audio_file_with_openrouter(
            filename=filename,
            file_stream=file_stream,
            content_type=content_type,
            direction=direction,
        )

    client = get_client()
    transcript = transcribe_audio_file(
        client=client,
        filename=Path(filename).name,
        file_stream=file_stream,
        content_type=content_type,
        direction=direction,
    )

    if not transcript:
        raise ValueError("Audio ichidan matn aniqlanmadi.")

    translation = translate_text(
        client=client,
        text=transcript,
        direction=direction,
    )

    if not translation:
        raise ValueError("Tarjima natijasi bo'sh qaytdi.")

    return VoiceTranslationResult(
        transcript=transcript,
        text=translation,
        direction=direction,
    )


def translate_audio_file_with_openrouter(
    *,
    filename: str,
    file_stream: BinaryIO,
    content_type: Optional[str],
    direction: TranslationDirection,
) -> VoiceTranslationResult:
    api_key = get_openrouter_api_key()
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY topilmadi. Uni .env faylga yozing.")

    file_stream.seek(0)
    audio_bytes = file_stream.read()
    if not audio_bytes:
        raise ValueError("Audio fayl bo'sh.")

    audio_format = detect_audio_format(filename, content_type)
    audio_b64 = base64.b64encode(audio_bytes).decode("utf-8")
    model = os.getenv("OPENROUTER_AUDIO_MODEL", "openai/gpt-audio-mini")

    payload = {
        "model": model,
        "temperature": 0.1,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a speech transcription and translation assistant. "
                    "Return valid JSON only with exactly these keys: "
                    "transcript, translation."
                ),
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            f"First transcribe this audio in {direction.source_label}. "
                            f"Then translate it into {direction.target_label}. "
                            "Return only JSON in this format: "
                            '{"transcript":"...","translation":"..."}'
                        ),
                    },
                    {
                        "type": "input_audio",
                        "input_audio": {
                            "data": audio_b64,
                            "format": audio_format,
                        },
                    },
                ],
            },
        ],
        "response_format": {"type": "json_object"},
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": os.getenv("OPENROUTER_HTTP_REFERER", "http://localhost:5050"),
        "X-Title": os.getenv("OPENROUTER_APP_NAME", "AI Voice Translator"),
    }

    with httpx.Client(timeout=120.0) as client:
        response = client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
        )

    if response.status_code >= 400:
        try:
            error_payload = response.json()
        except ValueError:
            error_payload = response.text
        raise ValueError(f"OpenRouter xatoligi ({response.status_code}): {error_payload}")

    data = response.json()
    message = data["choices"][0]["message"]["content"]
    parsed = extract_json_object(message)
    transcript = str(parsed.get("transcript", "")).strip()
    translation = str(parsed.get("translation", "")).strip()

    if not transcript:
        raise ValueError("OpenRouter transcript qaytarmadi.")
    if not translation:
        raise ValueError("OpenRouter translation qaytarmadi.")

    return VoiceTranslationResult(
        transcript=transcript,
        text=translation,
        direction=direction,
    )
