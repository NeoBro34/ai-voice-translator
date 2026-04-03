# AI Voice Translator

Speech-to-Text + Translator web app built with Flask and compatible AI providers such as OpenAI and OpenRouter.

## Features

- Audio upload translation flow
- Browser microphone recording
- Auto-send after recording stops
- Live speech preview with browser `SpeechRecognition`
- Uzbek `uz` to Korean `ko` translation
- Korean `ko` to Uzbek `uz` translation
- Recent translation history with `localStorage`

## Tech Stack

- Python
- Flask
- OpenAI API
- OpenRouter API
- Browser `MediaRecorder`
- Browser `SpeechRecognition`

## Project Structure

```text
ai-voice-translator/
├── app.py
├── services/
│   ├── __init__.py
│   └── voice_pipeline.py
├── templates/
│   └── index.html
├── requirements.txt
├── .env.example
└── README.md
```

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Create `.env` from `.env.example`.
4. Put your real `OPENAI_API_KEY` or `OPENROUTER_API_KEY` into `.env`.
5. Start the app:

```bash
python app.py
```

6. Open:

```text
http://127.0.0.1:5000
```

## Environment Variables

- `OPENAI_API_KEY`: OpenAI API key
- `OPENROUTER_API_KEY`: OpenRouter API key
- `OPENAI_AUDIO_MODEL`: speech-to-text model
- `OPENAI_TEXT_MODEL`: translation model
- `OPENROUTER_AUDIO_MODEL`: OpenRouter audio-capable model
- `OPENROUTER_HTTP_REFERER`: optional OpenRouter app URL header
- `OPENROUTER_APP_NAME`: optional OpenRouter app name header
- `PORT`: Flask port
- `FLASK_DEBUG`: debug mode

## How It Works

1. User uploads audio or records with microphone.
2. Audio is sent to the Flask backend.
3. OpenAI or OpenRouter processes the source speech.
4. The transcript is translated into the target language.
5. Transcript and translation are shown in the UI.

## Provider Notes

- If your key starts with `sk-or-v1`, the app will automatically use OpenRouter.
- In OpenRouter mode, the app sends audio to an audio-capable chat model and asks for JSON with both `transcript` and `translation`.
- In OpenAI mode, the app uses transcription first and text translation second.

## Browser Notes

- Microphone recording requires browser permission.
- Live preview depends on browser `SpeechRecognition` support.
- If `SpeechRecognition` is unavailable, recording and server-side translation still work.

## Next Improvements

- Save history to backend database
- Add authentication
- Add streaming or real-time translation
- Add downloadable transcript files
- Add unit and integration tests
