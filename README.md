# IntelliSpeak+ (v2)

[![Architecture diagram](https://gitdiagram.com/diagram-badge.svg)](https://gitdiagram.com/bilalakhtar0008-cloud/intellispeak-plus?utm_source=readme&utm_medium=badge)

A desktop AI voice assistant for Windows featuring a 3D HUD interface, multi-tool reasoning, persistent memory, safety confirmations, and configurable neural text-to-speech.

## Key Features

- **3D Desktop HUD & System Tray:** Built with Flask and PyWebview for a responsive desktop interface with system tray controls and Windows startup support.
- **Brain v2 & Tool Calling:** Powered by Google Gemini with live time awareness, local document search (`docs/`), website inspection, and persistent long-term memory (`config/memory.json`).
- **Security & Confirmation Layer:** Sensitive actions are logged (`config/firewall_logs.json`) and gated behind user confirmation prompts.
- **Workflow Automation:** Hybrid `n8n` webhook integration (`N8N_WEBHOOK_URL`) to trigger external automations directly from voice or text commands.
- **Voice I/O Pipeline:** Microphone speech-to-text paired with configurable `edge-tts` (`TTS_VOICE`, `TTS_RATE`, `TTS_PITCH`) and `pygame` audio playback.

## System Architecture

[![Architecture diagram of bilalakhtar0008-cloud/intellispeak-plus](https://gitdiagram.com/bilalakhtar0008-cloud/intellispeak-plus/diagram.png)](https://gitdiagram.com/bilalakhtar0008-cloud/intellispeak-plus?utm_source=readme&utm_medium=picture)

## Project Structure

```text
Intellispeak_NEW/
├── assets/icons/           # App icons and branding assets
├── config/                 # Contacts, chat history, memory, firewall logs, and system prompt
├── docs/                   # Local knowledge base documents for assistant search
├── src/
│   ├── backend/
│   │   ├── audio_io.py     # Microphone STT and configurable edge-tts playback
│   │   ├── core_engine.py  # Gemini LLM orchestration and memory handling
│   │   └── tools.py        # Local search, web inspector, n8n triggers, and system tools
│   └── frontend/
│       ├── static/         # HUD styles and client-side logic (script.js)
│       └── templates/      # Main UI layout (index.html)
├── main.py                 # Flask server, PyWebview window, and tray lifecycle
└── requirements.txt        # Python dependencies
```

## Setup & Installation

1. **Clone the repository**
   ```bash
   git clone [https://github.com/bilalakhtar0008-cloud/IntelliSpeak-Plus.git](https://github.com/bilalakhtar0008-cloud/IntelliSpeak-Plus.git)
   cd IntelliSpeak-Plus
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables**
   Create a `.env` file in the root directory:
   ```env
   GEMINI_API_KEY=your_gemini_api_key
   TTS_VOICE=en-IN-PrabhatNeural
   TTS_RATE=+0%
   TTS_PITCH=-2Hz
   N8N_WEBHOOK_URL=your_optional_n8n_webhook_url
   ```

4. **Run the application**
   ```bash
   python main.py
   ```