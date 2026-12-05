import time
from google import genai
from google.genai import types
from google.genai.errors import ServerError, ClientError
from pydantic import BaseModel
from typing import Literal, Optional

class SingleAction(BaseModel):
    device: Literal["ac", "fan", "light", "none"]
    action: Literal["ON", "OFF", "SET", "NONE"]
    value: Optional[int] = None

class MultiDeviceResponse(BaseModel):
    heard_text: str
    scene: Literal["movie", "sleep", "leave", "none"] = "none"
    actions: list[SingleAction]
    eco_optimized: bool = False
    eco_note: Optional[str] = None
    reply: str
    language: Literal["en", "hi"]

BASE_PROMPT = (
    "You are AuraSwitch, an Indian smart home AI assistant fluent in English, Hindi, and Hinglish.\n"
    "First, accurately transcribe what the user said into 'heard_text'.\n\n"
    "1. SMART SCENES (Check first):\n"
    "- 'movie mode' / 'film dekhni hai' -> scene='movie'\n"
    "- 'sleep mode' / 'sone ja raha hoon' / 'good night' -> scene='sleep'\n"
    "- 'leave room' / 'bahar ja raha hoon' / 'sab band kar do' -> scene='leave'\n"
    "- Otherwise set scene='none'.\n\n"
    "2. INDIVIDUAL DEVICE ACTIONS (if scene='none'):\n"
    "- 'pankha' / 'fan' -> 'fan' (speed 1-5)\n"
    "- 'batti' / 'light' / 'roshni' -> 'light'\n"
    "- 'ac' / 'air conditioner' / 'cooling' -> 'ac' (temp 16-30)\n"
    "- 'chala do' / 'on karo' / 'khol do' -> 'ON' or 'SET'\n"
    "- 'band karo' / 'bujha do' / 'off karo' -> 'OFF'\n"
    "- 'tez karo' / 'badha do' -> increase value; 'kam karo' / 'dheema karo' -> decrease value.\n\n"
    "3. CRITICAL VOICE & LANGUAGE RULES:\n"
    "- If the user speaks or writes in Hindi or Hinglish, set language='hi' and write 'reply' ONLY in Hindi Devanagari script (NEVER use Urdu/Arabic script or English letters like 'AC', 'ON', 'OFF'). Always write 'ऐसी' instead of 'AC', 'पंखा' instead of 'fan', and 'लाइट' instead of 'light'.\n"
    "- If the user speaks purely in English, set language='en' and write 'reply' in natural English."
)

ECO_GUARDIAN_RULE = (
    "\n\n4. ECO-GUARDIAN MODE IS ACTIVE (SMART NEGOTIATOR):\n"
    "- Check the user's current AC temperature provided in context.\n"
    "- RELATIVE CHANGES: If user says 'thanda badhao' / 'kam karo' / 'lower temp', reduce current AC temp by 2°C (but not below 23°C unless forced). If user says 'temp badhao' / 'increase temp', increase by 1-2°C (up to 28°C).\n"
    "- FIRST-TIME EXTREME REQUEST (< 23°C, e.g. 16-22°C): Unless the user explicitly says 'force' / 'override' / 'nahi wahi chahiye' / 'zaroori hai', optimize the AC to 23°C or 24°C AND turn ON 'fan' at speed 2-3 to boost cooling efficiency.\n"
    "- EXPLICIT OVERRIDE: If the user insists (e.g., 'nahi 18 hi karo' / 'override' / 'force 19'), obey their exact requested temperature without overriding, set eco_optimized=False, and note high power draw politely.\n"
    "- When you optimize a command, set eco_optimized=True and write a short savings note in 'eco_note' (e.g., 'Optimized 18°C -> 23°C + Fan Speed 3 (Saves ~₹3.00/hr)')."
)


FALLBACK_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-2.5-flash-lite",
]

def process_command(
    api_key: str,
    user_text: Optional[str] = None,
    audio_bytes: Optional[bytes] = None,
    eco_mode: bool = True,
    current_devices: Optional[dict] = None,
) -> MultiDeviceResponse:
    client = genai.Client(api_key=api_key)

    prompt = BASE_PROMPT + (ECO_GUARDIAN_RULE if eco_mode else "")
    if current_devices:
        prompt += f"\n\nCURRENT ROOM STATE: {current_devices}"
    contents = [prompt]


    if audio_bytes:
        contents.append(
            types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav")
        )
        contents.append(
            "The user is speaking in Hindi, Hinglish, or Indian English. Transcribe accurately in 'heard_text' and extract the scene or smart home actions."
        )
    elif user_text:
        contents.append(f"User command: {user_text}")

    last_error = None
    for model_name in FALLBACK_MODELS:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=MultiDeviceResponse,
                    temperature=0.1,
                ),
            )
            return MultiDeviceResponse.model_validate_json(response.text)
        except ServerError as e:
            last_error = e
            time.sleep(0.5)
            continue
        except ClientError as e:
            if e.code == 404:
                last_error = e
                continue
            raise

    raise RuntimeError(f"All Gemini models are currently busy. Please retry in a few seconds. ({last_error})")
