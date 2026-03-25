# 🎓 Layan's Personal Expert Tutor

An AI-powered voice tutor built with **Google Gemini 2.5 Flash**, supporting English and Arabic.

## Features
- 💬 Text chat with AI tutor
- 🎤 Voice input (upload or record)
- 🔊 Text-to-speech audio responses
- 🌐 Bilingual support (English & Arabic)
- 📚 Structured teaching: Concept + Analogy + Example + Task

## Tech Stack
`Google Gemini 2.5 Flash` · `Streamlit` · `gTTS` · `SpeechRecognition` · `Python 3.12`

## How to Run Locally

1. Clone the repo
   ```bash
   git clone https://github.com/YOUR_USERNAME/layan-tutor.git
   cd layan-tutor
   ```

2. Install dependencies
   ```bash
   pip install -r requirements.txt
   ```

3. Add your API key — create a `.env` file:
   ```
   API_KEY=your_gemini_api_key_here
   ```
   Get a free key at https://aistudio.google.com

4. Run the app
   ```bash
   streamlit run app.py
   ```

## Deploy on Streamlit Cloud

1. Push to GitHub
2. Go to https://share.streamlit.io and connect your repo
3. In **Settings → Secrets**, add:
   ```
   API_KEY = "your_gemini_api_key_here"
   ```
