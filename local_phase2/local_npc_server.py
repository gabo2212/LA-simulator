import json
import os
import urllib.parse
import urllib.request
from base64 import b64encode
from pathlib import Path
from xml.sax.saxutils import escape

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

try:
    from dotenv import load_dotenv

    load_dotenv("local_phase2/.env")
except ImportError:
    pass

try:
    from . import grok_client, safety, supertonic_tts
    from .call_state import CallState
    from aws import lambda_function
except ImportError:
    import grok_client
    import safety
    import supertonic_tts
    from aws import lambda_function
    from call_state import CallState


PORT = int(os.environ.get("PORT", "8000"))
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
ENABLE_OUTBOUND = os.environ.get("ENABLE_OUTBOUND", "false").lower() == "true"
MAX_OUTBOUND_PER_RUN = int(os.environ.get("MAX_OUTBOUND_PER_RUN", "1"))
ENABLE_HANGUP_FOLLOWUP = os.environ.get("ENABLE_HANGUP_FOLLOWUP", "true").lower() == "true"
HANGUP_THRESHOLD_SECONDS = int(os.environ.get("HANGUP_THRESHOLD_SECONDS", "8"))
MAX_FOLLOWUP_SMS_PER_CALL = int(os.environ.get("MAX_FOLLOWUP_SMS_PER_CALL", "1"))
FOLLOWUP_COOLDOWN_SECONDS = int(os.environ.get("FOLLOWUP_COOLDOWN_SECONDS", "300"))

TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER = os.environ.get("TWILIO_FROM_NUMBER", "")
TEST_PHONE_NUMBER = os.environ.get("TEST_PHONE_NUMBER", "")

AUDIO_OUTPUT_PATH = os.environ.get("AUDIO_OUTPUT_PATH", "static/audio/latest_npc_line.wav")
FALLBACK_SAY = "The pigeon council is unavailable. Please try again after emotional rent inspection."

app = FastAPI(title="Downtown NPC Phase 2 Server")
app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/docs", StaticFiles(directory="docs"), name="docs")
STATE = CallState()


@app.get("/")
def ui_home():
    return FileResponse("static/index.html")


@app.get("/favicon.ico")
def favicon():
    return Response(status_code=204)


@app.get("/health")
def health():
    return {
        "ok": True,
        "service": "AI-Generated Outbound NPC Mode",
        "outbound_enabled": ENABLE_OUTBOUND,
        "hangup_followup_enabled": ENABLE_HANGUP_FOLLOWUP,
        "twilio_configured": twilio_is_configured(),
        "supertonic_available": supertonic_tts.has_supertonic_available(),
        "csv_key": os.environ.get("CSV_KEY", "downtown_npc_dialogue.csv"),
        "public_base_url_configured": bool(PUBLIC_BASE_URL),
    }


@app.get("/api/csv")
def csv_info():
    rows = lambda_function.load_rows()
    return {
        "ok": True,
        "row_count": len(rows),
        "columns": list(rows[0].keys()) if rows else [],
        "sample_rows": rows[:8],
    }


@app.post("/api/phase1/chat")
async def phase1_chat(request: Request):
    payload = await request.json()
    user_text = str(payload.get("message", ""))
    event = {
        "inputTranscript": user_text,
        "sessionState": {
            "intent": {
                "name": "DialogueTopicIntent",
                "slots": {
                    "motCle": {
                        "value": {
                            "interpretedValue": user_text,
                            "originalValue": user_text,
                        }
                    }
                },
            }
        },
    }
    response = lambda_function.lambda_handler(event, None)
    message = response["messages"][0]["content"]
    return {
        "ok": True,
        "input": user_text,
        "response": message,
        "source": "aws/lambda_function.py + downtown_npc_dialogue.csv",
        "lex_response": response,
    }


@app.post("/api/phase2/sms-line")
async def phase2_sms_line(request: Request):
    payload = await request.json()
    user_text = str(payload.get("message", "start crashout"))
    message = grok_client.generate_sms_line(user_text)
    return {
        "ok": True,
        "input": user_text,
        "message": message,
        "source": "Grok API" if grok_client.XAI_API_KEY else "safe fallback pool",
    }


@app.post("/api/phase2/call-line")
async def phase2_call_line(request: Request):
    payload = await request.json()
    user_text = str(payload.get("message", "make an outbound crashout call"))
    message = grok_client.generate_call_line(user_text)
    tts_result = supertonic_tts.synthesize_to_wav(message, AUDIO_OUTPUT_PATH)
    audio_url = "/static/audio/latest_npc_line.wav" if Path(AUDIO_OUTPUT_PATH).exists() else ""
    return {
        "ok": True,
        "input": user_text,
        "message": message,
        "tts": tts_result,
        "audio_url": audio_url,
    }


@app.post("/sms")
async def sms(request: Request):
    form = await parse_twilio_form(request)
    user_text = form.get("Body", "start crashout")
    message = grok_client.generate_sms_line(user_text)
    return xml_response(twiml_message(message))


@app.post("/call")
async def call(request: Request):
    form = await parse_twilio_form(request)
    user_text = form.get("SpeechResult") or form.get("Body") or "incoming call"
    message = grok_client.generate_call_line(user_text)
    tts_result = supertonic_tts.synthesize_to_wav(message, AUDIO_OUTPUT_PATH)
    return xml_response(twiml_play_or_say(tts_result, message))


@app.post("/send-crashout")
def send_crashout():
    if not ENABLE_OUTBOUND:
        return JSONResponse(
            {
                "ok": False,
                "error": "ENABLE_OUTBOUND is false. Turn it on only during a controlled demo.",
            },
            status_code=403,
        )
    if not STATE.can_send_outbound(MAX_OUTBOUND_PER_RUN):
        return JSONResponse(
            {"ok": False, "error": "Outbound limit reached for this server run."},
            status_code=429,
        )

    message = grok_client.generate_sms_line("send one crashout SMS")
    twilio_api_request(
        "Messages.json",
        {
            "From": TWILIO_FROM_NUMBER,
            "To": TEST_PHONE_NUMBER,
            "Body": message,
        },
    )
    STATE.mark_outbound_sent()
    return {"ok": True, "message": message}


@app.post("/call-crashout")
def call_crashout():
    if not ENABLE_OUTBOUND:
        return JSONResponse(
            {
                "ok": False,
                "error": "ENABLE_OUTBOUND is false. Turn it on only during a controlled demo.",
            },
            status_code=403,
        )
    if not PUBLIC_BASE_URL:
        return JSONResponse(
            {"ok": False, "error": "PUBLIC_BASE_URL is required for Twilio call audio."},
            status_code=400,
        )
    if not STATE.can_send_outbound(MAX_OUTBOUND_PER_RUN):
        return JSONResponse(
            {"ok": False, "error": "Outbound limit reached for this server run."},
            status_code=429,
        )

    message = grok_client.generate_call_line("make an outbound crashout call")
    tts_result = supertonic_tts.synthesize_to_wav(message, AUDIO_OUTPUT_PATH)
    twiml = twiml_play_or_say(tts_result, message)
    callback_url = f"{PUBLIC_BASE_URL}/call-status"
    response = twilio_api_request(
        "Calls.json",
        {
            "From": TWILIO_FROM_NUMBER,
            "To": TEST_PHONE_NUMBER,
            "Twiml": twiml,
            "StatusCallback": callback_url,
            "StatusCallbackEvent": "completed",
            "StatusCallbackMethod": "POST",
        },
    )
    data = json.loads(response)
    call_sid = data.get("sid", "")
    STATE.remember_call(call_sid)
    STATE.mark_outbound_sent()
    return {
        "ok": True,
        "call_sid": call_sid,
        "message": message,
        "tts": tts_result,
    }


@app.post("/call-status")
async def call_status(request: Request):
    form = await parse_twilio_form(request)
    call_sid = form.get("CallSid", "")
    call_status_value = form.get("CallStatus", "")
    duration = safe_int(form.get("CallDuration", "0"))

    should_follow_up = (
        ENABLE_HANGUP_FOLLOWUP
        and ENABLE_OUTBOUND
        and twilio_is_configured()
        and MAX_FOLLOWUP_SMS_PER_CALL > 0
        and call_status_value == "completed"
        and duration < HANGUP_THRESHOLD_SECONDS
        and STATE.can_follow_up(call_sid, FOLLOWUP_COOLDOWN_SECONDS)
    )

    if not should_follow_up:
        return {
            "ok": True,
            "followup_sent": False,
            "call_sid": call_sid,
            "call_status": call_status_value,
            "duration": duration,
        }

    message = grok_client.generate_followup_line(
        f"Call {call_sid} ended after {duration} seconds."
    )
    twilio_api_request(
        "Messages.json",
        {
            "From": TWILIO_FROM_NUMBER,
            "To": TEST_PHONE_NUMBER,
            "Body": message,
        },
    )
    STATE.mark_followed_up(call_sid)
    return {
        "ok": True,
        "followup_sent": True,
        "call_sid": call_sid,
        "duration": duration,
        "message": message,
    }


async def parse_twilio_form(request: Request):
    raw_body = (await request.body()).decode("utf-8")
    parsed = urllib.parse.parse_qs(raw_body)
    return {key: values[0] for key, values in parsed.items() if values}


def twilio_api_request(path, values):
    if not twilio_is_configured():
        raise RuntimeError("Missing Twilio environment variables.")

    url = f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}/{path}"
    data = urllib.parse.urlencode(values).encode("utf-8")
    auth = b64encode(f"{TWILIO_ACCOUNT_SID}:{TWILIO_AUTH_TOKEN}".encode("utf-8")).decode("ascii")
    request = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Basic {auth}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def twiml_message(message):
    return f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{escape(message)}</Message></Response>'


def twiml_play_or_say(tts_result, fallback_text):
    if tts_result.get("ok") and PUBLIC_BASE_URL:
        audio_url = f"{PUBLIC_BASE_URL}/static/audio/latest_npc_line.wav"
        return f'<?xml version="1.0" encoding="UTF-8"?><Response><Play>{escape(audio_url)}</Play></Response>'

    spoken = safety.clean_dialogue(fallback_text, allow_voice_tags=False) or FALLBACK_SAY
    return f'<?xml version="1.0" encoding="UTF-8"?><Response><Say>{escape(spoken)}</Say></Response>'


def twilio_is_configured():
    required = [TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER, TEST_PHONE_NUMBER]
    return all(required)


def xml_response(content):
    return Response(content=content, media_type="application/xml")


def safe_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("local_phase2.local_npc_server:app", host="0.0.0.0", port=PORT, reload=False)
