# ⚡ AuraSwitch — Multimodal Smart Home AI Assistant

AuraSwitch is a voice- and text-controlled smart home assistant built with **Python**, **Streamlit**, and **Google Gemini (`google-genai`)**. It understands natural **English, Hindi, and Hinglish** commands—including multi-device instructions and contextual smart scenes—and responds with structured JSON actions and spoken `hi-IN` / `en-IN` audio feedback.

## ✨ Features
- **Multimodal Voice & Text Input:** Speak or type commands naturally in English, Hindi, or Hinglish.
- **Structured JSON Intent Engine:** Uses Pydantic schemas (`MultiDeviceResponse`) to extract device states (`ac`, `fan`, `light`), numeric values, and smart scenes (`movie`, `sleep`, `leave`) reliably.
- **Resilient Model Fallback:** Automatically fails over across Gemini Flash models during high-demand `503` spikes.
- **Bilingual Voice Synthesis:** Speaks responses back out loud using browser Web Speech API (`hi-IN` and `en-IN`) with automatic Devanagari normalization.
- **Live Activity Log:** Tracks every voice, text, and scene trigger with timestamps.

## 🚀 Quick Start
1. Clone the repository and create a virtual environment:
   ```bash
   python -m venv venv
   venv\Scripts\activate
   python -m pip install -r requirements.txt
