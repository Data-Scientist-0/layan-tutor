import streamlit as st
import google.genai as genai
from gtts import gTTS
import os
import tempfile
import time
import base64
import speech_recognition as sr
from pydub import AudioSegment
from dotenv import load_dotenv

# ── 1. ENVIRONMENT SETUP ─────────────────────────────────────────────────────

load_dotenv()

# Works locally (.env) AND on Streamlit Cloud (st.secrets)
try:
    API_KEY = st.secrets["API_KEY"]
except Exception:
    API_KEY = os.getenv("API_KEY")

if not API_KEY:
    st.error("API_KEY not found. Add it to your .env file or Streamlit secrets.")
    st.stop()

client = genai.Client(api_key=API_KEY)
MODEL_ID = "gemini-2.5-flash"

# ── 2. CONSTANTS ─────────────────────────────────────────────────────────────

LANGUAGE_OPTIONS = {"English": "en", "Arabic": "ar"}

# ── 3. FUNCTIONS (all defined before use) ────────────────────────────────────

def get_teacher_prompt(language: str) -> str:
    """Return the system prompt, optionally in Arabic."""
    base = (
        "Role: You are Layan's personal, expert tutor.\n"
        "Goal: Efficient, baby-step learning with no wasted time.\n"
        "Rules:\n"
        "- Explain 1 Concept (1 sentence) + 1 Analogy + 1 Example.\n"
        "- ALWAYS end with a Task for Layan.\n"
        "- If Layan sends audio, listen carefully to her tone and understanding."
    )
    if language == "Arabic":
        return base + "\nRespond in Arabic."
    return base


def get_base64_image(image_path: str):
    """Safely encode an image to base64. Returns None if file does not exist."""
    if not os.path.exists(image_path):
        return None
    with open(image_path, "rb") as f:
        encoded = base64.b64encode(f.read()).decode()
    return f"data:image/jpeg;base64,{encoded}"


def transcribe_audio(audio_file, language_code: str = "en-US") -> str:
    """Convert an audio file to text using Google Speech Recognition."""
    tmp_path = None
    try:
        suffix = ".wav"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(audio_file.getbuffer())
            tmp_path = tmp.name

        # Convert mp3 to wav if needed
        if hasattr(audio_file, "name") and str(audio_file.name).endswith(".mp3"):
            converted_path = tmp_path.replace(".wav", "_converted.wav")
            AudioSegment.from_mp3(tmp_path).export(converted_path, format="wav")
            os.unlink(tmp_path)
            tmp_path = converted_path

        recognizer = sr.Recognizer()
        with sr.AudioFile(tmp_path) as source:
            audio_data = recognizer.record(source)
        return recognizer.recognize_google(audio_data, language=language_code)

    except Exception as e:
        for attempt in range(3):
            try:
                recognizer = sr.Recognizer()
                with sr.AudioFile(tmp_path) as source:
                    recognizer.adjust_for_ambient_noise(source)
                    audio_data = recognizer.record(source)
                return recognizer.recognize_google(audio_data, language=language_code)
            except Exception:
                if attempt == 2:
                    st.error(f"Transcription failed after 3 attempts: {str(e)}")
                    return ""
                time.sleep(0.5)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


def cleanup_old_audio(keep_path: str):
    """Delete old response mp3 files, keeping only the current one."""
    for filename in os.listdir("."):
        if filename.startswith("response_") and filename.endswith(".mp3"):
            if filename != os.path.basename(keep_path):
                try:
                    os.unlink(filename)
                except OSError:
                    pass


def tutor_chat(audio_input, text_input: str, history: list, language: str):
    """
    Send a message to Gemini and return (updated_history, audio_file_path).
    Handles both text and audio input. Cleans up temp files on completion.
    """
    tmp_input_path = None
    try:
        prompt = get_teacher_prompt(language)

        # Build conversation contents for Gemini API
        contents = [{"role": "model", "parts": [{"text": prompt}]}]
        for msg in history:
            # Skip voice placeholders - they cannot be replayed to the API
            if msg["content"] == "🎤 [Voice Message]":
                continue
            role = "model" if msg["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": msg["content"]}]})

        # Handle audio or text input
        if audio_input:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp.write(audio_input.getbuffer())
                tmp_input_path = tmp.name
            uploaded = client.files.upload(path=tmp_input_path)
            contents.append({"role": "user", "parts": [uploaded]})
            user_display = "🎤 [Voice Message]"
        else:
            contents.append({"role": "user", "parts": [{"text": text_input}]})
            user_display = text_input

        # Call Gemini API
        with st.spinner("Thinking..."):
            response = client.models.generate_content(
                model=MODEL_ID,
                contents=contents
            )

        reply_text = response.text

        # Generate TTS audio response
        lang_code = LANGUAGE_OPTIONS.get(language, "en")
        tts = gTTS(text=reply_text, lang=lang_code)
        audio_out_path = f"response_{int(time.time())}.mp3"
        tts.save(audio_out_path)

        # Update history
        history.append({"role": "user", "content": user_display})
        history.append({"role": "assistant", "content": reply_text})

        return history, audio_out_path

    except Exception as e:
        st.error(f"An error occurred: {str(e)}")
        return history, None

    finally:
        # Always clean up temp input file
        if tmp_input_path and os.path.exists(tmp_input_path):
            os.unlink(tmp_input_path)


# ── 4. SESSION STATE ─────────────────────────────────────────────────────────

if "history" not in st.session_state:
    st.session_state.history = []

if "language" not in st.session_state:
    st.session_state.language = "English"

if "last_audio" not in st.session_state:
    st.session_state.last_audio = None

# ── 5. PAGE TITLE & BACKGROUND ───────────────────────────────────────────────

st.title("🎓 Layan's Personal Expert Tutor")

bg_image = get_base64_image("image.jpg")
if bg_image:
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-image: url('{bg_image}');
            background-size: cover;
            background-repeat: no-repeat;
            background-attachment: fixed;
            background-position: center;
        }}
        .stApp * {{
            color: black !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

# ── 6. SIDEBAR ───────────────────────────────────────────────────────────────

with st.sidebar:
    # Language selector
    lang_keys = list(LANGUAGE_OPTIONS.keys())
    selected_language = st.selectbox(
        "Select Language",
        lang_keys,
        index=lang_keys.index(st.session_state.language),
    )
    st.session_state.language = selected_language

    st.divider()
    st.header("Audio Features")

    audio_in = st.file_uploader("Upload Audio", type=["wav", "mp3", "m4a"])
    recorded_audio = st.audio_input("Record Voice Message")

    # Transcribe button
    if st.button("Transcribe Audio"):
        source = audio_in or recorded_audio
        if source:
            with st.spinner("Transcribing..."):
                lang_code = LANGUAGE_OPTIONS.get(st.session_state.language, "en").replace("ar", "ar-SA").replace("en", "en-US")
                transcribed = transcribe_audio(source, lang_code)
            if transcribed:
                st.text_area("Transcribed Text", transcribed, height=100)
            else:
                st.warning("Could not transcribe audio. Please try again.")
        else:
            st.warning("Please upload or record an audio file first.")

    # Send audio to tutor button
    if st.button("Send Audio to Tutor"):
        source = audio_in or recorded_audio
        if source:
            st.session_state.history, audio_out = tutor_chat(
                source, "", st.session_state.history, st.session_state.language
            )
            if audio_out:
                cleanup_old_audio(audio_out)
                st.session_state.last_audio = audio_out
            st.rerun()
        else:
            st.warning("Please upload or record an audio file first.")

    # Clear chat button
    if st.button("Clear Chat"):
        st.session_state.history = []
        st.session_state.last_audio = None
        st.rerun()

# ── 7. CHAT HISTORY DISPLAY ──────────────────────────────────────────────────

for msg in st.session_state.history:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

# ── 8. TEXT INPUT ────────────────────────────────────────────────────────────

text_input = st.chat_input("Type your message here...")
if text_input:
    st.session_state.history, audio_out = tutor_chat(
        None, text_input, st.session_state.history, st.session_state.language
    )
    if audio_out:
        cleanup_old_audio(audio_out)
        st.session_state.last_audio = audio_out
    st.rerun()

# ── 9. AUDIO PLAYBACK ────────────────────────────────────────────────────────

if st.session_state.last_audio and os.path.exists(st.session_state.last_audio):
    st.audio(st.session_state.last_audio, format="audio/mp3")
