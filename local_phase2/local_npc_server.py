import json
import os
import re
import time
import urllib.parse
import urllib.request
from base64 import b64encode
from pathlib import Path
from xml.sax.saxutils import escape

from fastapi import BackgroundTasks, FastAPI, Request
from fastapi.responses import FileResponse, Response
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
FOLLOWUP_SMS_PER_CALL = 1

TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER = os.environ.get("TWILIO_FROM_NUMBER", "")
TEST_PHONE_NUMBER = os.environ.get("TEST_PHONE_NUMBER", "")
RUNTIME_TEST_PHONE_NUMBER = TEST_PHONE_NUMBER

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
        "test_phone_configured": bool(get_test_phone()),
        "test_phone_display": display_phone(get_test_phone()),
        "followup_sms_per_call": FOLLOWUP_SMS_PER_CALL,
        "supertonic_available": supertonic_tts.has_supertonic_available(),
        "csv_key": os.environ.get("CSV_KEY", "downtown_npc_dialogue.csv"),
        "public_base_url_configured": bool(PUBLIC_BASE_URL),
    }


@app.get("/api/config")
def get_config():
    return {
        "ok": True,
        "outbound_enabled": ENABLE_OUTBOUND,
        "twilio_configured": twilio_is_configured(),
        "test_phone_number": get_test_phone(),
        "test_phone_display": display_phone(get_test_phone()),
        "public_base_url_configured": bool(PUBLIC_BASE_URL),
        "followup_sms_per_call": FOLLOWUP_SMS_PER_CALL,
    }


@app.post("/api/config/phone")
async def set_phone_number(request: Request):
    global RUNTIME_TEST_PHONE_NUMBER

    payload = await request.json()
    phone_number = normalize_phone(str(payload.get("phone_number", "")))
    if not is_valid_e164(phone_number):
        return {
            "ok": False,
            "error": "Phone number must use E.164 format, for example +15551234567.",
        }

    RUNTIME_TEST_PHONE_NUMBER = phone_number
    return {
        "ok": True,
        "test_phone_number": RUNTIME_TEST_PHONE_NUMBER,
        "test_phone_display": display_phone(RUNTIME_TEST_PHONE_NUMBER),
        "note": "Stored in memory for this server run only. It is not written to git.",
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
        return {
            "ok": False,
            "error": "ENABLE_OUTBOUND is false. Turn it on only during a controlled demo.",
        }
    if not STATE.can_send_outbound(MAX_OUTBOUND_PER_RUN):
        return {"ok": False, "error": "Outbound limit reached for this server run."}

    message = grok_client.generate_sms_line("send one crashout SMS")
    twilio_api_request(
        "Messages.json",
        {
            "From": TWILIO_FROM_NUMBER,
            "To": get_test_phone(),
            "Body": message,
        },
    )
    STATE.mark_outbound_sent()
    return {"ok": True, "message": message}


@app.post("/call-crashout")
def call_crashout():
    if not ENABLE_OUTBOUND:
        return {
            "ok": False,
            "error": "ENABLE_OUTBOUND is false. Turn it on only during a controlled demo.",
        }
    if not PUBLIC_BASE_URL:
        return {"ok": False, "error": "PUBLIC_BASE_URL is required for Twilio voice webhooks."}
    if not STATE.can_send_outbound(MAX_OUTBOUND_PER_RUN):
        return {"ok": False, "error": "Outbound limit reached for this server run."}

    callback_url = f"{PUBLIC_BASE_URL}/call-status"
    response = twilio_api_request(
        "Calls.json",
        {
            "From": TWILIO_FROM_NUMBER,
            "To": get_test_phone(),
            "Url": f"{PUBLIC_BASE_URL}/voice/start",
            "Method": "POST",
            "StatusCallback": callback_url,
            "StatusCallbackEvent": "completed",
            "StatusCallbackMethod": "POST",
        },
    )
    data = json.loads(response)
    call_sid = data.get("sid", "")
    STATE.remember_call(call_sid, mode="voice")
    STATE.mark_outbound_sent()
    return {
        "ok": True,
        "call_sid": call_sid,
        "mode": "Conversational Voice NPC Mode",
        "voice_start_url": f"{PUBLIC_BASE_URL}/voice/start",
    }


@app.post("/api/full-crashout-demon/start")
async def full_crashout_demon_start(request: Request):
    global RUNTIME_TEST_PHONE_NUMBER

    payload = await request.json()
    phone_number = normalize_phone(str(payload.get("phone_number", "")))
    prompt = str(payload.get("prompt", "ask for fake spare change and say nonsense"))

    if phone_number:
        if not is_valid_e164(phone_number):
            return {
                "ok": False,
                "error": "Phone number must use E.164 format, for example +15551234567.",
            }
        RUNTIME_TEST_PHONE_NUMBER = phone_number

    if not ENABLE_OUTBOUND:
        return {
            "ok": False,
            "error": "ENABLE_OUTBOUND is false. Demon mode is armed only when outbound is explicitly enabled.",
            "would_call": display_phone(get_test_phone()),
        }
    if not PUBLIC_BASE_URL:
        return {"ok": False, "error": "PUBLIC_BASE_URL is required for Twilio call audio and callbacks."}
    if not twilio_is_configured():
        return {"ok": False, "error": "Twilio credentials, from number, and test phone number are required."}
    if not STATE.can_send_outbound(MAX_OUTBOUND_PER_RUN):
        return {"ok": False, "error": "Outbound limit reached for this server run."}

    callback_url = f"{PUBLIC_BASE_URL}/call-status"
    voice_start_url = f"{PUBLIC_BASE_URL}/voice/start?mode=demon&prompt={urllib.parse.quote(prompt)}"
    response = twilio_api_request(
        "Calls.json",
        {
            "From": TWILIO_FROM_NUMBER,
            "To": get_test_phone(),
            "Url": voice_start_url,
            "Method": "POST",
            "StatusCallback": callback_url,
            "StatusCallbackEvent": "completed",
            "StatusCallbackMethod": "POST",
        },
    )
    data = json.loads(response)
    call_sid = data.get("sid", "")
    STATE.remember_call(call_sid, mode="demon")
    STATE.mark_outbound_sent()
    return {
        "ok": True,
        "mode": "FULL CRASHOUT DEMON MODE",
        "call_sid": call_sid,
        "to": display_phone(get_test_phone()),
        "voice_start_url": voice_start_url,
        "hangup_followup": {
            "enabled": ENABLE_HANGUP_FOLLOWUP,
            "threshold_seconds": HANGUP_THRESHOLD_SECONDS,
            "max_sms_if_short_call": FOLLOWUP_SMS_PER_CALL,
        },
    }


@app.api_route("/voice/start", methods=["GET", "POST"])
async def voice_start(request: Request):
    params = await parse_twilio_params(request)
    call_sid = params.get("CallSid") or "CA_LOCAL_PREVIEW"
    requested_mode = params.get("mode") or STATE.call_mode(call_sid)
    prompt = params.get("prompt", "open the conversational voice call")

    STATE.remember_call(call_sid, mode="demon" if requested_mode == "demon" else "voice")
    if requested_mode == "demon":
        opening_line = grok_client.generate_demon_call_line(prompt)
    else:
        opening_line = grok_client.generate_voice_opening_line(prompt)

    STATE.add_history(call_sid, "assistant", opening_line)
    audio_path = voice_audio_path(call_sid, "opening")
    tts_result = supertonic_tts.synthesize_to_wav(opening_line, audio_path)
    return xml_response(
        twiml_play_then_gather(
            request=request,
            audio_path=audio_path,
            fallback_text=opening_line,
            prompt_text="Say something after the beep.",
            tts_result=tts_result,
        )
    )


@app.api_route("/voice/turn", methods=["GET", "POST"])
async def voice_turn(request: Request):
    params = await parse_twilio_params(request)
    call_sid = params.get("CallSid") or "CA_LOCAL_PREVIEW"
    speech_result = params.get("SpeechResult", "").strip()
    confidence = params.get("Confidence", "")

    if not speech_result:
        return await voice_timeout(request)

    STATE.remember_call(call_sid, mode=STATE.call_mode(call_sid) if STATE.call_mode(call_sid) != "standard" else "voice")
    STATE.add_history(call_sid, "user", speech_result)
    history = STATE.get_history(call_sid)
    reply = grok_client.generate_voice_turn_line(speech_result, history)
    STATE.add_history(call_sid, "assistant", reply)

    turn_number = max(len(STATE.get_history(call_sid)), 1)
    audio_path = voice_audio_path(call_sid, f"turn_{turn_number}")
    tts_result = supertonic_tts.synthesize_to_wav(reply, audio_path)
    return xml_response(
        twiml_play_then_gather(
            request=request,
            audio_path=audio_path,
            fallback_text=reply,
            prompt_text="Go on.",
            tts_result=tts_result,
            extra_comment=f"confidence={confidence}",
        )
    )


@app.api_route("/voice/timeout", methods=["GET", "POST"])
async def voice_timeout(request: Request):
    params = await parse_twilio_params(request)
    call_sid = params.get("CallSid") or "CA_LOCAL_PREVIEW"
    timeout_count = STATE.mark_timeout(call_sid)

    if timeout_count > 1:
        return await voice_end(request)

    line = grok_client.generate_voice_turn_line(
        "The caller was silent. Sound confused and ask them to speak.",
        STATE.get_history(call_sid),
    )
    STATE.add_history(call_sid, "assistant", line)
    audio_path = voice_audio_path(call_sid, "timeout")
    tts_result = supertonic_tts.synthesize_to_wav(line, audio_path)
    return xml_response(
        twiml_play_then_gather(
            request=request,
            audio_path=audio_path,
            fallback_text=line,
            prompt_text="Say literally anything.",
            tts_result=tts_result,
        )
    )


@app.api_route("/voice/end", methods=["GET", "POST"])
async def voice_end(request: Request):
    params = await parse_twilio_params(request)
    call_sid = params.get("CallSid") or "CA_LOCAL_PREVIEW"
    line = grok_client.generate_voice_turn_line(
        "End the call politely but still chaotic.",
        STATE.get_history(call_sid),
    )
    STATE.add_history(call_sid, "assistant", line)
    spoken = safety.clean_dialogue(line, allow_voice_tags=False) or "The pigeon council has adjourned. Goodbye."
    return xml_response(
        f'<?xml version="1.0" encoding="UTF-8"?><Response><Say>{escape(spoken)}</Say><Hangup /></Response>'
    )


@app.post("/call-status")
async def call_status(request: Request, background_tasks: BackgroundTasks):
    form = await parse_twilio_form(request)
    call_sid = form.get("CallSid", "")
    call_status_value = form.get("CallStatus", "")
    duration = safe_int(form.get("CallDuration", "0"))

    call_mode = STATE.call_mode(call_sid)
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
            "mode": call_mode,
        }

    STATE.mark_followed_up(call_sid)
    followup_count = FOLLOWUP_SMS_PER_CALL
    background_tasks.add_task(send_followup_burst, call_sid, duration, followup_count)
    return {
        "ok": True,
        "followup_sent": True,
        "call_sid": call_sid,
        "duration": duration,
        "mode": call_mode,
        "scheduled_sms_count": followup_count,
    }


async def parse_twilio_form(request: Request):
    raw_body = (await request.body()).decode("utf-8")
    parsed = urllib.parse.parse_qs(raw_body)
    return {key: values[0] for key, values in parsed.items() if values}


async def parse_twilio_params(request: Request):
    values = dict(request.query_params)
    if request.method == "POST":
        values.update(await parse_twilio_form(request))
    return values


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


def twiml_play_then_gather(
    *,
    request,
    audio_path,
    fallback_text,
    prompt_text,
    tts_result,
    extra_comment="",
):
    action_url = absolute_url(request, "/voice/turn")
    timeout_url = absolute_url(request, "/voice/timeout")
    play_or_say = ""
    if Path(audio_path).exists():
        play_or_say = f"<Play>{escape(static_audio_url(request, audio_path))}</Play>"
    else:
        spoken = safety.clean_dialogue(fallback_text, allow_voice_tags=False) or FALLBACK_SAY
        play_or_say = f"<Say>{escape(spoken)}</Say>"

    comment = f"<!-- {escape(extra_comment)} -->" if extra_comment else ""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f"{comment}"
        f"{play_or_say}"
        f'<Gather input="speech" action="{escape(action_url)}" method="POST" speechTimeout="auto" timeout="5">'
        f"<Say>{escape(prompt_text)}</Say>"
        "</Gather>"
        f"<Redirect>{escape(timeout_url)}</Redirect>"
        "</Response>"
    )


def twilio_is_configured():
    required = [TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER, get_test_phone()]
    return all(required)


def send_followup_burst(call_sid, duration, count):
    sent_messages = []
    for index in range(count):
        context = (
            f"Call {call_sid} ended after {duration} seconds. "
            f"Follow-up {index + 1} of {count}. Use fake spare change nonsense."
        )
        message = grok_client.generate_followup_line(context)
        try:
            twilio_api_request(
                "Messages.json",
                {
                    "From": TWILIO_FROM_NUMBER,
                    "To": get_test_phone(),
                    "Body": message,
                },
            )
            sent_messages.append(message)
        except Exception as error:
            print(f"Follow-up SMS failed for {call_sid}: {error}")
            break
        if index < count - 1:
            time.sleep(1)
    return sent_messages


def voice_audio_path(call_sid, label):
    safe_sid = safe_filename(call_sid)
    safe_label = safe_filename(label)
    if safe_label == "opening":
        return "static/audio/opening_line.wav"
    return f"static/audio/{safe_sid}_{safe_label}.wav"


def safe_filename(value):
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(value or "call"))[:80]


def absolute_url(request, path):
    if PUBLIC_BASE_URL:
        return f"{PUBLIC_BASE_URL}{path}"
    return f"{str(request.base_url).rstrip('/')}{path}"


def static_audio_url(request, audio_path):
    path = Path(audio_path).as_posix()
    if not path.startswith("/"):
        path = f"/{path}"
    return absolute_url(request, path)


def get_test_phone():
    return RUNTIME_TEST_PHONE_NUMBER


def normalize_phone(phone_number):
    return "".join(str(phone_number).strip().split())


def is_valid_e164(phone_number):
    return bool(re.fullmatch(r"\+[1-9]\d{7,14}", phone_number or ""))


def display_phone(phone_number):
    if not phone_number:
        return "not set"
    if len(phone_number) <= 5:
        return phone_number
    return f"{phone_number[:2]}***{phone_number[-4:]}"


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
