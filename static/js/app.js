const startButton = document.getElementById("startRecording");
const stopButton = document.getElementById("stopRecording");
const sendButton = document.getElementById("sendRecording");
const directionField = document.getElementById("direction");
const audioPreview = document.getElementById("audioPreview");
const statusBox = document.getElementById("recordingStatus");
const errorBox = document.getElementById("errorBox");
const resultsSection = document.getElementById("resultsSection");
const transcriptText = document.getElementById("transcriptText");
const translationText = document.getElementById("translationText");
const historyList = document.getElementById("historyList");
const liveTranscript = document.getElementById("liveTranscript");

let mediaRecorder = null;
let mediaStream = null;
let speechRecognizer = null;
let recordedChunks = [];
let recordedBlob = null;
let isSending = false;
let sessionHistory = [];
let liveTranscriptValue = "";
let liveInterimTranscript = "";

const STORAGE_KEY = "ai_voice_translator_history";
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const recognitionLanguageByDirection = {
    "uz-ko": "uz-UZ",
    "ko-uz": "ko-KR",
};

function setStatus(message, mode) {
    statusBox.textContent = message;
    statusBox.className = mode ? `status ${mode}` : "status";
}

function showError(message) {
    errorBox.textContent = message;
    errorBox.classList.remove("hidden");
}

function clearError() {
    errorBox.textContent = "";
    errorBox.classList.add("hidden");
}

function updateLiveTranscript() {
    const combinedText = [liveTranscriptValue, liveInterimTranscript].filter(Boolean).join(" ").trim();
    liveTranscript.textContent = combinedText || "SpeechRecognition tayyor bo'lsa, gapirayotganingizda bu yerda matn ko'rinadi.";
}

function showResults(transcript, translation) {
    transcriptText.textContent = transcript || "Transcript hali yo'q.";
    translationText.textContent = translation || "Tarjima hali yo'q.";
    resultsSection.classList.remove("hidden");
}

function saveHistory() {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(sessionHistory));
}

function loadHistory() {
    try {
        const raw = window.localStorage.getItem(STORAGE_KEY);
        if (!raw) {
            return;
        }

        const parsed = JSON.parse(raw);
        if (Array.isArray(parsed)) {
            sessionHistory = parsed.slice(0, 6);
        }
    } catch (error) {
        console.error("History load failed", error);
    }
}

function renderHistory() {
    if (!sessionHistory.length) {
        historyList.innerHTML = `
            <div class="history-item">
                <div class="history-meta">Hozircha tarix bo'sh</div>
                <p>Birinchi tarjima qilingandan keyin bu yerda natijalar ko'rinadi.</p>
            </div>
        `;
        return;
    }

    historyList.innerHTML = sessionHistory.map((entry) => `
        <article class="history-item">
            <div class="history-meta">${entry.time} • ${entry.direction}</div>
            <p><strong>Source:</strong> ${entry.transcript}</p>
            <p><strong>Translation:</strong> ${entry.translation}</p>
        </article>
    `).join("");
}

function addHistoryEntry(payload) {
    const now = new Date();
    sessionHistory.unshift({
        time: now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        direction: `${payload.source_label} -> ${payload.target_label}`,
        transcript: payload.transcript || "Transcript yo'q",
        translation: payload.translation || "Tarjima yo'q",
    });
    sessionHistory = sessionHistory.slice(0, 6);
    saveHistory();
    renderHistory();
}

function resetLiveTranscript() {
    liveTranscriptValue = "";
    liveInterimTranscript = "";
    updateLiveTranscript();
}

function stopSpeechRecognition() {
    if (!speechRecognizer) {
        return;
    }

    try {
        speechRecognizer.onresult = null;
        speechRecognizer.onerror = null;
        speechRecognizer.onend = null;
        speechRecognizer.stop();
    } catch (error) {
        console.error("Speech recognition stop failed", error);
    } finally {
        speechRecognizer = null;
    }
}

function startSpeechRecognition() {
    resetLiveTranscript();

    if (!SpeechRecognition) {
        setStatus("SpeechRecognition bu brauzerda yo'q. Audio recording ishlaydi, live preview esa ishlamaydi.");
        return;
    }

    speechRecognizer = new SpeechRecognition();
    speechRecognizer.lang = recognitionLanguageByDirection[directionField.value] || "uz-UZ";
    speechRecognizer.interimResults = true;
    speechRecognizer.continuous = true;

    speechRecognizer.onresult = (event) => {
        let finalText = "";
        let interimText = "";

        for (let i = event.resultIndex; i < event.results.length; i += 1) {
            const chunk = event.results[i][0].transcript;
            if (event.results[i].isFinal) {
                finalText += `${chunk} `;
            } else {
                interimText += chunk;
            }
        }

        if (finalText.trim()) {
            liveTranscriptValue = `${liveTranscriptValue} ${finalText}`.trim();
        }

        liveInterimTranscript = interimText.trim();
        updateLiveTranscript();
    };

    speechRecognizer.onerror = (event) => {
        setStatus(`SpeechRecognition xatosi: ${event.error}. Audio recording davom etishi mumkin.`);
    };

    speechRecognizer.onend = () => {
        speechRecognizer = null;
    };

    try {
        speechRecognizer.start();
        setStatus("Yozuv ketmoqda... Gapiring va live preview kuzating.", "live");
    } catch (error) {
        setStatus(`SpeechRecognition ishga tushmadi: ${error.message}`);
    }
}

async function startRecording() {
    clearError();

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        showError("Bu brauzer microphone recording'ni qo'llab-quvvatlamaydi.");
        return;
    }

    try {
        mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        recordedChunks = [];
        recordedBlob = null;

        mediaRecorder = new MediaRecorder(mediaStream);
        mediaRecorder.addEventListener("dataavailable", (event) => {
            if (event.data && event.data.size > 0) {
                recordedChunks.push(event.data);
            }
        });

        mediaRecorder.addEventListener("stop", () => {
            recordedBlob = new Blob(recordedChunks, { type: mediaRecorder.mimeType || "audio/webm" });
            const previewUrl = URL.createObjectURL(recordedBlob);
            audioPreview.src = previewUrl;
            audioPreview.classList.remove("hidden");
            sendButton.disabled = recordedBlob.size === 0;
            setStatus("Yozuv tayyor. Avtomatik yuborilyapti...", "busy");

            if (recordedBlob.size > 0) {
                sendRecording();
            } else {
                setStatus("Yozuv bo'sh chiqdi. Qayta urinib ko'ring.");
            }
        });

        mediaRecorder.start();
        startSpeechRecognition();
        startButton.disabled = true;
        stopButton.disabled = false;
        sendButton.disabled = true;
        audioPreview.classList.add("hidden");
        setStatus("Yozuv ketmoqda... Gapiring va tugagach stop bosing.", "busy");
    } catch (error) {
        showError(`Microphone ochilmadi: ${error.message}`);
    }
}

function stopRecording() {
    if (!mediaRecorder) {
        return;
    }

    mediaRecorder.stop();
    stopSpeechRecognition();
    startButton.disabled = false;
    stopButton.disabled = true;

    if (mediaStream) {
        mediaStream.getTracks().forEach((track) => track.stop());
    }
}

async function sendRecording() {
    if (!recordedBlob) {
        showError("Avval audio yozib oling.");
        return;
    }

    if (isSending) {
        return;
    }

    clearError();
    setStatus("Audio serverga yuborilmoqda va tarjima qilinmoqda...", "busy");
    sendButton.disabled = true;
    isSending = true;

    const extension = recordedBlob.type.includes("ogg") ? "ogg" : "webm";
    const formData = new FormData();
    formData.append("direction", directionField.value);
    formData.append("audio", recordedBlob, `recording.${extension}`);

    try {
        const response = await fetch("/api/translate-audio", {
            method: "POST",
            body: formData,
        });

        const payload = await response.json();

        if (!response.ok || !payload.ok) {
            throw new Error(payload.error || "Server xatolik qaytardi.");
        }

        showResults(payload.transcript, payload.translation);
        addHistoryEntry(payload);
        setStatus("Tarjima tayyor. Yangi yozuv qilish uchun recording'ni qayta boshlang.");
        liveTranscript.textContent = payload.transcript || liveTranscript.textContent;
    } catch (error) {
        showError(`Yuborishda xatolik: ${error.message}`);
        setStatus("Xatolik yuz berdi. Qayta urinib ko'ring.");
    } finally {
        sendButton.disabled = false;
        isSending = false;
    }
}

loadHistory();
renderHistory();
updateLiveTranscript();
startButton.addEventListener("click", startRecording);
stopButton.addEventListener("click", stopRecording);
sendButton.addEventListener("click", sendRecording);
