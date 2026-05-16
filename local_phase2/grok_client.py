import json
import os
import random
import urllib.error
import urllib.request

try:
    from dotenv import load_dotenv

    load_dotenv("local_phase2/.env")
except ImportError:
    pass

try:
    from . import safety
except ImportError:
    import safety


XAI_API_KEY = os.environ.get("XAI_API_KEY", "")
XAI_BASE_URL = os.environ.get("XAI_BASE_URL", "https://api.x.ai/v1")
GROK_MODEL = os.environ.get("GROK_MODEL", "grok-4.3")
GROK_TEMPERATURE = float(os.environ.get("GROK_TEMPERATURE", "1.15"))
GROK_TOP_P = float(os.environ.get("GROK_TOP_P", "0.95"))
GROK_MAX_OUTPUT_TOKENS = int(os.environ.get("GROK_MAX_OUTPUT_TOKENS", "80"))


class GrokError(RuntimeError):
    pass


def list_models():
    return _request_json("GET", "/models")


def generate_sms_line(user_text):
    return _generate(
        system_prompt=safety.SMS_PROMPT,
        user_text=safety.rewrite_trigger_for_safety(user_text),
        fallback_pool=safety.FALLBACK_SMS_LINES,
        allow_voice_tags=False,
    )


def generate_call_line(user_text="call crashout"):
    return _generate(
        system_prompt=safety.VOICE_PROMPT,
        user_text=safety.rewrite_trigger_for_safety(user_text),
        fallback_pool=safety.FALLBACK_VOICE_LINES,
        allow_voice_tags=True,
    )


def generate_demon_call_line(user_text="full crashout demon mode"):
    return _generate(
        system_prompt=safety.DEMON_CALL_PROMPT,
        user_text=safety.rewrite_trigger_for_safety(user_text),
        fallback_pool=safety.FALLBACK_DEMON_CALL_LINES,
        allow_voice_tags=True,
    )


def generate_followup_line(call_context="user hung up early"):
    return _generate(
        system_prompt=safety.FOLLOWUP_PROMPT,
        user_text=call_context,
        fallback_pool=safety.FALLBACK_FOLLOWUP_LINES,
        allow_voice_tags=False,
    )


def _generate(system_prompt, user_text, fallback_pool, allow_voice_tags):
    if not XAI_API_KEY:
        return random.choice(fallback_pool)

    payload = {
        "model": GROK_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_text or "start crashout"},
        ],
        "temperature": GROK_TEMPERATURE,
        "top_p": GROK_TOP_P,
        "max_tokens": GROK_MAX_OUTPUT_TOKENS,
    }

    try:
        data = _request_json("POST", "/chat/completions", payload)
        text = data["choices"][0]["message"]["content"]
        cleaned = safety.clean_dialogue(
            text,
            allow_voice_tags=allow_voice_tags,
            max_words=25,
        )
        return cleaned or random.choice(fallback_pool)
    except (KeyError, IndexError, GrokError, urllib.error.URLError):
        return random.choice(fallback_pool)


def _request_json(method, path, payload=None):
    if not XAI_API_KEY:
        raise GrokError("XAI_API_KEY is not configured.")

    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        f"{XAI_BASE_URL.rstrip('/')}{path}",
        data=body,
        headers={
            "Authorization": f"Bearer {XAI_API_KEY}",
            "Content-Type": "application/json",
        },
        method=method,
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise GrokError(f"xAI API error {error.code}: {detail}") from error
