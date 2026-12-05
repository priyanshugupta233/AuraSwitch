import os
import re
import json
from datetime import datetime
import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv
from brain import process_command

load_dotenv()

st.set_page_config(page_title="AuraSwitch AI Hub", page_icon="⚡", layout="wide")

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; max-width: 1050px; }
    .device-card {
        border-radius: 18px;
        padding: 18px 20px;
        margin-bottom: 10px;
        border: 1px solid rgba(255, 255, 255, 0.12);
        background: rgba(255, 255, 255, 0.03);
        transition: all 0.25s ease;
    }
    .card-ac-on {
        border-color: rgba(56, 189, 248, 0.65);
        background: linear-gradient(135deg, rgba(14, 165, 233, 0.18), rgba(2, 132, 199, 0.05));
        box-shadow: 0 0 24px rgba(56, 189, 248, 0.22);
    }
    .card-fan-on {
        border-color: rgba(52, 211, 153, 0.65);
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.18), rgba(5, 150, 105, 0.05));
        box-shadow: 0 0 24px rgba(52, 211, 153, 0.22);
    }
    .card-light-on {
        border-color: rgba(251, 191, 36, 0.75);
        background: linear-gradient(135deg, rgba(245, 158, 11, 0.22), rgba(217, 119, 6, 0.05));
        box-shadow: 0 0 28px rgba(251, 191, 36, 0.28);
    }
    .card-title { font-size: 1.15rem; font-weight: 700; margin-bottom: 4px; }
    .card-sub { font-size: 0.9rem; opacity: 0.85; }
    .badge-on {
        display: inline-block; padding: 2px 10px; border-radius: 999px;
        font-size: 0.75rem; font-weight: 700; background: rgba(34, 197, 94, 0.25); color: #4ade80;
    }
    .badge-off {
        display: inline-block; padding: 2px 10px; border-radius: 999px;
        font-size: 0.75rem; font-weight: 700; background: rgba(239, 68, 68, 0.2); color: #f87171;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "devices" not in st.session_state:
    st.session_state.devices = {
        "ac": {"status": "OFF", "value": 24},
        "fan": {"status": "OFF", "value": 3},
        "light": {"status": "OFF", "value": None},
    }
if "last_result" not in st.session_state:
    st.session_state.last_result = None
if "speak_now" not in st.session_state:
    st.session_state.speak_now = False
if "speech_nonce" not in st.session_state:
    st.session_state.speech_nonce = 0
if "mic_nonce" not in st.session_state:
    st.session_state.mic_nonce = 0

    st.session_state.speech_nonce = 0
if "history" not in st.session_state:
    st.session_state.history = []

st.session_state["ui_ac_toggle"] = st.session_state.devices["ac"]["status"] == "ON"
st.session_state["ui_ac_slider"] = int(st.session_state.devices["ac"]["value"])
st.session_state["ui_fan_toggle"] = st.session_state.devices["fan"]["status"] == "ON"
st.session_state["ui_fan_slider"] = int(st.session_state.devices["fan"]["value"])
st.session_state["ui_light_toggle"] = st.session_state.devices["light"]["status"] == "ON"

SCENES = {
    "movie": {
        "ac": {"status": "ON", "value": 22},
        "fan": {"status": "OFF", "value": 3},
        "light": {"status": "OFF", "value": None},
    },
    "sleep": {
        "ac": {"status": "ON", "value": 25},
        "fan": {"status": "ON", "value": 2},
        "light": {"status": "OFF", "value": None},
    },
    "leave": {
        "ac": {"status": "OFF", "value": 24},
        "fan": {"status": "OFF", "value": 3},
        "light": {"status": "OFF", "value": None},
    },
}

def log_event(source: str, command: str, outcome: str):
    st.session_state.history.insert(0, {
        "Time": datetime.now().strftime("%I:%M:%S %p"),
        "Source": source,
        "Command": command,
        "Action / Reply": outcome,
    })

def on_ac_change():
    new_on = st.session_state["ui_ac_toggle"]
    new_temp = st.session_state["ui_ac_slider"]
    st.session_state.devices["ac"]["status"] = "ON" if new_on else "OFF"
    st.session_state.devices["ac"]["value"] = new_temp
    log_event("Touch UI", "AC Control", f"AC {'ON' if new_on else 'OFF'} at {new_temp}°C")

def on_fan_change():
    new_on = st.session_state["ui_fan_toggle"]
    new_speed = st.session_state["ui_fan_slider"]
    st.session_state.devices["fan"]["status"] = "ON" if new_on else "OFF"
    st.session_state.devices["fan"]["value"] = new_speed
    log_event("Touch UI", "Fan Control", f"Fan {'ON' if new_on else 'OFF'} at Speed {new_speed}")

def on_light_change():
    new_on = st.session_state["ui_light_toggle"]
    st.session_state.devices["light"]["status"] = "ON" if new_on else "OFF"
    log_event("Touch UI", "Light Switch", f"Light turned {'ON' if new_on else 'OFF'}")

def activate_scene(scene_name: str):
    if scene_name in SCENES:
        st.session_state.devices = {k: v.copy() for k, v in SCENES[scene_name].items()}

def apply_actions(result):
    if getattr(result, "scene", "none") in SCENES:
        activate_scene(result.scene)
        return
    for item in result.actions:
        if item.device in st.session_state.devices:
            if item.action in ["ON", "OFF"]:
                st.session_state.devices[item.device]["status"] = item.action
            if item.value is not None:
                st.session_state.devices[item.device]["status"] = "ON"
                st.session_state.devices[item.device]["value"] = item.value

def clean_hindi_tts(text: str, lang: str) -> str:
    if lang == "hi":
        text = re.sub(r"\bAC\b", "ऐसी", text, flags=re.IGNORECASE)
        text = text.replace("एसी", "ऐसी")
        text = re.sub(r"\bfan\b", "पंखा", text, flags=re.IGNORECASE)
        text = re.sub(r"\blight\b", "लाइट", text, flags=re.IGNORECASE)
    return text

def calculate_power():
    watts = 0
    if st.session_state.devices["ac"]["status"] == "ON":
        watts += 1500
    if st.session_state.devices["fan"]["status"] == "ON":
        watts += 25 + (st.session_state.devices["fan"]["value"] * 12)
    if st.session_state.devices["light"]["status"] == "ON":
        watts += 18
    cost_per_hr = (watts / 1000) * 7.5
    return watts, cost_per_hr
def render_live_room():
    ac = st.session_state.devices["ac"]
    fan = st.session_state.devices["fan"]
    light = st.session_state.devices["light"]

    ac_on = ac["status"] == "ON"
    fan_on = fan["status"] == "ON"
    light_on = light["status"] == "ON"

    # Dynamic animation speed for fan blades (faster speed = shorter spin duration)
    spin_duration = max(0.25, 1.6 - (fan["value"] * 0.25)) if fan_on else 0
    fan_anim = f"animation: spin {spin_duration:.2f}s linear infinite;" if fan_on else ""

    room_bg = (
        "radial-gradient(circle at 80% 25%, rgba(251, 191, 36, 0.28), rgba(15, 23, 42, 0.95) 70%)"
        if light_on
        else "linear-gradient(180deg, #090d16 0%, #111827 100%)"
    )
    bulb_fill = "#fbbf24" if light_on else "#334155"
    bulb_glow = "filter: drop-shadow(0 0 18px #f59e0b);" if light_on else ""
    ac_led = f"{ac['value']}°C" if ac_on else "OFF"
    ac_led_color = "#38bdf8" if ac_on else "#64748b"
    waves_display = "block" if ac_on else "none"

    st.markdown(
        f"""
        <style>
        #MainMenu, footer, header {{ visibility: hidden; }}
        @keyframes spin {{ 100% {{ transform: rotate(360deg); }} }}
        @keyframes wave {{
            0%, 100% {{ opacity: 0.2; transform: translateY(0px); }}
            50% {{ opacity: 0.95; transform: translateY(6px); }}
        }}
        .room-stage {{
            width: 100%;
            height: 210px;
            border-radius: 20px;
            border: 1px solid rgba(255, 255, 255, 0.14);
            background: {room_bg};
            position: relative;
            overflow: hidden;
            margin-bottom: 16px;
            box-shadow: inset 0 0 40px rgba(0,0,0,0.45);
            transition: background 0.4s ease;
        }}
        .ac-unit {{
            position: absolute; top: 24px; left: 28px;
            width: 155px; height: 46px;
            background: #1e293b; border: 1px solid #475569; border-radius: 10px;
            display: flex; align-items: center; justify-content: space-between;
            padding: 0 14px; color: #e2e8f0; font-weight: 700; font-size: 0.85rem;
        }}
        .ac-waves {{
            position: absolute; top: 76px; left: 48px;
            display: {waves_display}; color: #38bdf8; font-size: 1.1rem;
            letter-spacing: 6px; animation: wave 1.6s ease-in-out infinite;
        }}
        .fan-hub {{
            position: absolute; top: 18px; left: 50%; transform: translateX(-50%);
            text-align: center;
        }}
        .fan-blades {{
            width: 96px; height: 96px; transform-origin: 48px 48px; {fan_anim}
        }}
        .lamp-unit {{
            position: absolute; top: 0; right: 48px; text-align: center;
        }}
        .floor-line {{
            position: absolute; bottom: 0; width: 100%; height: 26px;
            background: rgba(255,255,255,0.03); border-top: 1px solid rgba(255,255,255,0.08);
            display: flex; align-items: center; justify-content: center;
            font-size: 0.75rem; color: #94a3b8; letter-spacing: 1px;
        }}
        </style>

        <div class="room-stage">
            <div class="ac-unit">
                <span>❄️ SPLIT AC</span>
                <span style="color:{ac_led_color}; font-family:monospace;">{ac_led}</span>
            </div>
            <div class="ac-waves">〰️ 〰️ 〰️</div>

            <div class="fan-hub">
                <svg class="fan-blades" viewBox="0 0 96 96">
                    <circle cx="48" cy="48" r="9" fill="#94a3b8"/>
                    <rect x="44" y="6" width="8" height="32" rx="4" fill="#cbd5e1"/>
                    <rect x="44" y="58" width="8" height="32" rx="4" fill="#cbd5e1"/>
                    <rect x="6" y="44" width="32" height="8" rx="4" fill="#cbd5e1"/>
                    <rect x="58" y="44" width="32" height="8" rx="4" fill="#cbd5e1"/>
                </svg>
                <div style="font-size:0.75rem; color:#94a3b8; margin-top:2px;">
                    FAN • {"SPEED " + str(fan["value"]) if fan_on else "OFF"}
                </div>
            </div>

            <div class="lamp-unit">
                <div style="width:2px; height:36px; background:#64748b; margin:0 auto;"></div>
                <div style="width:34px; height:18px; background:#334155; border-radius:18px 18px 0 0;"></div>
                <div style="width:18px; height:18px; background:{bulb_fill}; border-radius:50%; margin:-4px auto 0; {bulb_glow}"></div>
            </div>

            <div class="floor-line">LIVE DIGITAL TWIN • LIVING ROOM</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


with st.sidebar:
    st.header("⚙️ Hub Settings")
    saved_key = os.getenv("GEMINI_API_KEY", "")
    api_key = st.text_input("Gemini API Key", value=saved_key, type="password")
    voice_reply = st.toggle("🔊 Speak Replies Out Loud", value=True)
    eco_mode = st.toggle("🌿 Eco-Guardian Mode (BEE 24°C Optimizer)", value=True)
    if st.button("🗑️ Clear Activity Log", use_container_width=True):
        st.session_state.history = []
        st.rerun()
    st.caption("Auto-loaded from .env" if saved_key else "Paste your key above.")


watts, cost_hr = calculate_power()
h1, h2 = st.columns([3, 1])
with h1:
    st.title("⚡ AuraSwitch V5 — Smart Hub")
    st.caption("Voice, Touch & Scene Automation • English • हिन्दी • Hinglish")
with h2:
    st.metric("⚡ Live Load", f"{watts} W", f"~₹{cost_hr:.2f}/hr")

st.divider()
def render_live_room():
    ac = st.session_state.devices["ac"]
    fan = st.session_state.devices["fan"]
    light = st.session_state.devices["light"]

    ac_on = ac["status"] == "ON"
    fan_on = fan["status"] == "ON"
    light_on = light["status"] == "ON"

    spin_duration = max(0.25, 1.6 - (fan["value"] * 0.25)) if fan_on else 0
    fan_anim = f"animation: spin {spin_duration:.2f}s linear infinite;" if fan_on else ""

    room_bg = (
        "radial-gradient(circle at 80% 25%, rgba(251, 191, 36, 0.28), rgba(15, 23, 42, 0.95) 70%)"
        if light_on
        else "linear-gradient(180deg, #090d16 0%, #111827 100%)"
    )
    bulb_fill = "#fbbf24" if light_on else "#334155"
    bulb_glow = "filter: drop-shadow(0 0 18px #f59e0b);" if light_on else ""
    ac_led = f"{ac['value']}°C" if ac_on else "OFF"
    ac_led_color = "#38bdf8" if ac_on else "#64748b"
    waves_display = "block" if ac_on else "none"
    fan_label = f"SPEED {fan['value']}" if fan_on else "OFF"

    html_block = f"""
<style>
#MainMenu, footer, header {{ visibility: hidden; }}
@keyframes spin {{ 100% {{ transform: rotate(360deg); }} }}
@keyframes wave {{
    0%, 100% {{ opacity: 0.2; transform: translateY(0px); }}
    50% {{ opacity: 0.95; transform: translateY(6px); }}
}}
.room-stage {{
    width: 100%;
    height: 210px;
    border-radius: 20px;
    border: 1px solid rgba(255, 255, 255, 0.14);
    background: {room_bg};
    position: relative;
    overflow: hidden;
    margin-bottom: 16px;
    box-shadow: inset 0 0 40px rgba(0,0,0,0.45);
    transition: background 0.4s ease;
}}
.ac-unit {{
    position: absolute; top: 24px; left: 28px;
    width: 155px; height: 46px;
    background: #1e293b; border: 1px solid #475569; border-radius: 10px;
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 14px; color: #e2e8f0; font-weight: 700; font-size: 0.85rem;
}}
.ac-waves {{
    position: absolute; top: 76px; left: 48px;
    display: {waves_display}; color: #38bdf8; font-size: 1.1rem;
    letter-spacing: 6px; animation: wave 1.6s ease-in-out infinite;
}}
.fan-hub {{
    position: absolute; top: 18px; left: 50%; transform: translateX(-50%);
    text-align: center;
}}
.fan-blades {{
    width: 96px; height: 96px; transform-origin: 48px 48px; {fan_anim}
}}
.lamp-unit {{
    position: absolute; top: 0; right: 48px; text-align: center;
}}
.floor-line {{
    position: absolute; bottom: 0; width: 100%; height: 26px;
    background: rgba(255,255,255,0.03); border-top: 1px solid rgba(255,255,255,0.08);
    display: flex; align-items: center; justify-content: center;
    font-size: 0.75rem; color: #94a3b8; letter-spacing: 1px;
}}
</style>
<div class="room-stage">
<div class="ac-unit">
<span>❄️ SPLIT AC</span>
<span style="color:{ac_led_color}; font-family:monospace;">{ac_led}</span>
</div>
<div class="ac-waves">〰️ 〰️ 〰️</div>
<div class="fan-hub">
<svg class="fan-blades" viewBox="0 0 96 96">
<circle cx="48" cy="48" r="9" fill="#94a3b8"/>
<rect x="44" y="6" width="8" height="32" rx="4" fill="#cbd5e1"/>
<rect x="44" y="58" width="8" height="32" rx="4" fill="#cbd5e1"/>
<rect x="6" y="44" width="32" height="8" rx="4" fill="#cbd5e1"/>
<rect x="58" y="44" width="32" height="8" rx="4" fill="#cbd5e1"/>
</svg>
<div style="font-size:0.75rem; color:#94a3b8; margin-top:2px;">FAN • {fan_label}</div>
</div>
<div class="lamp-unit">
<div style="width:2px; height:36px; background:#64748b; margin:0 auto;"></div>
<div style="width:34px; height:18px; background:#334155; border-radius:18px 18px 0 0;"></div>
<div style="width:18px; height:18px; background:{bulb_fill}; border-radius:50%; margin:-4px auto 0; {bulb_glow}"></div>
</div>
<div class="floor-line">LIVE DIGITAL TWIN • LIVING ROOM</div>
</div>
"""
    st.markdown(html_block, unsafe_allow_html=True)
st.divider()
render_live_room()
col1, col2, col3 = st.columns(3)




with col1:
    ac = st.session_state.devices["ac"]
    ac_on = ac["status"] == "ON"
    card_cls = "device-card card-ac-on" if ac_on else "device-card"
    badge = '<span class="badge-on">● COOLING</span>' if ac_on else '<span class="badge-off">○ STANDBY</span>'
    st.markdown(
        f'<div class="{card_cls}"><div class="card-title">❄️ Air Conditioner {badge}</div>'
        f'<div class="card-sub">Target: <b>{ac["value"]}°C</b> • 1500W</div></div>',
        unsafe_allow_html=True,
    )
    st.toggle("AC Power", key="ui_ac_toggle", on_change=on_ac_change)
    st.slider("Temperature (°C)", 16, 30, key="ui_ac_slider", on_change=on_ac_change)

with col2:
    fan = st.session_state.devices["fan"]
    fan_on = fan["status"] == "ON"
    card_cls = "device-card card-fan-on" if fan_on else "device-card"
    badge = '<span class="badge-on">● RUNNING</span>' if fan_on else '<span class="badge-off">○ OFF</span>'
    st.markdown(
        f'<div class="{card_cls}"><div class="card-title">🌀 Ceiling Fan {badge}</div>'
        f'<div class="card-sub">Speed Level: <b>{fan["value"]} / 5</b></div></div>',
        unsafe_allow_html=True,
    )
    st.toggle("Fan Power", key="ui_fan_toggle", on_change=on_fan_change)
    st.slider("Fan Speed", 1, 5, key="ui_fan_slider", on_change=on_fan_change)

with col3:
    light = st.session_state.devices["light"]
    light_on = light["status"] == "ON"
    card_cls = "device-card card-light-on" if light_on else "device-card"
    badge = '<span class="badge-on">● ILLUMINATED</span>' if light_on else '<span class="badge-off">○ DARK</span>'
    st.markdown(
        f'<div class="{card_cls}"><div class="card-title">💡 Room Light {badge}</div>'
        f'<div class="card-sub">Warm Ambient LED • 18W</div></div>',
        unsafe_allow_html=True,
    )
    st.toggle("Main Light", key="ui_light_toggle", on_change=on_light_change)

st.divider()

st.caption("🎭 Smart Automation Scenes (Click or Speak):")
s1, s2, s3 = st.columns(3)
if s1.button("🎬 Movie Mode", use_container_width=True):
    activate_scene("movie")
    log_event("Scene", "Movie Mode", "AC 22°C ON, Fan OFF, Light OFF")
    st.rerun()
if s2.button("😴 Sleep Mode", use_container_width=True):
    activate_scene("sleep")
    log_event("Scene", "Sleep Mode", "AC 25°C ON, Fan Speed 2, Light OFF")
    st.rerun()
if s3.button("🚪 Leave Room (All OFF)", use_container_width=True):
    activate_scene("leave")
    log_event("Scene", "Leave Room", "All devices turned OFF")
    st.rerun()

st.divider()

v_col, t_col = st.columns([1, 2])
with v_col:
    audio_value = st.audio_input(
        "🎙️ Voice Command (Hindi / English):",
        key=f"mic_{st.session_state.mic_nonce}",
    )


with t_col:
    quick_pill = st.pills(
        "⚡ Quick Demo Prompts:",
        [
            "Yaar bahut garmi hai, AC 21 pe chala do",
            "Movie mode laga do",
            "Pankha 4 pe chala do aur light band karo",
            "Main bahar ja raha hoon, sab band kar do",
        ],
    )
    user_input = st.text_input(
        "Or type any command:",
        value=quick_pill if quick_pill else "",
        placeholder="Ask naturally in Hindi, Hinglish, or English...",
    )

if st.button("🚀 Execute Command", type="primary", use_container_width=True):
    if not api_key:
        st.warning("Please paste your Gemini API key in the left sidebar first!")
    elif not audio_value and not user_input.strip():
        st.warning("Record your voice, pick a quick pill, or type a command first.")
    else:
        with st.spinner("AuraSwitch AI is processing..."):
            audio_bytes = audio_value.getvalue() if audio_value else None
            result = process_command(
                api_key=api_key,
                user_text=user_input if not audio_bytes else None,
                audio_bytes=audio_bytes,
                eco_mode=eco_mode,
                current_devices=st.session_state.devices,
            )


            apply_actions(result)
            st.session_state.last_result = result
            st.session_state.speak_now = True
            st.session_state.speech_nonce += 1
            st.session_state.mic_nonce += 1


            src = "🎙️ Voice" if audio_bytes else "⌨️ Text"
            heard_cmd = getattr(result, "heard_text", user_input)
            log_event(src, heard_cmd, result.reply)
            st.rerun()

if st.session_state.last_result:
    heard = getattr(st.session_state.last_result, "heard_text", None)
    if heard:
        st.info(f"🗣️ Heard: {heard}")

    lang = getattr(st.session_state.last_result, "language", "en")
    reply_text = clean_hindi_tts(st.session_state.last_result.reply, lang)
    if getattr(st.session_state.last_result, "eco_optimized", False) and st.session_state.last_result.eco_note:
      st.warning(f"🌿 **Eco-Guardian Intervention:** {st.session_state.last_result.eco_note}")

    st.success(f"AuraSwitch: {reply_text}")

    if voice_reply and st.session_state.speak_now:
        safe_text = json.dumps(reply_text)
        lang_code = "hi-IN" if lang == "hi" else "en-IN"
        components.html(
            f"""
            <script>
                let spoken = false;
                function speakOnce() {{
                    if (spoken) return;
                    spoken = true;
                    window.speechSynthesis.cancel();
                    const msg = new SpeechSynthesisUtterance({safe_text});
                    msg.lang = "{lang_code}";
                    const voices = window.speechSynthesis.getVoices();
                    const preferred = voices.find(v => v.lang.includes("{lang_code}")) ||
                                      voices.find(v => v.lang.startsWith("hi"));
                    if (preferred) msg.voice = preferred;
                    msg.rate = 1.0;
                    window.speechSynthesis.speak(msg);
                }}

                if (window.speechSynthesis.getVoices().length > 0) {{
                    speakOnce();
                }} else {{
                    window.speechSynthesis.onvoiceschanged = speakOnce;
                    setTimeout(speakOnce, 250);
                }}
            </script>
            """,
            height=0,
        )
        st.session_state.speak_now = False


    with st.expander("🔍 Inspect Structured AI JSON Output"):
        st.json(st.session_state.last_result.model_dump())

if st.session_state.history:
    st.divider()
st.subheader("📜 Live Hub Activity Log")
for entry in st.session_state.history:
    st.markdown(
        f"{entry['Time']} • {entry['Source']} — {entry['Command']} → {entry['Action / Reply']}"
    )
