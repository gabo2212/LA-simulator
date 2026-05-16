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


def generate_voice_opening_line(user_text="start conversational voice call"):
    return _generate(
        system_prompt=safety.VOICE_OPENING_PROMPT,
        user_text=safety.rewrite_trigger_for_safety(user_text),
        fallback_pool=safety.FALLBACK_VOICE_LINES,
        allow_voice_tags=True,
    )


def generate_voice_turn_line(speech_result, history=None):
    safe_speech = safety.rewrite_trigger_for_safety(speech_result)
    if not XAI_API_KEY:
        return random.choice(safety.FALLBACK_VOICE_TURN_LINES)

    messages = [{"role": "system", "content": safety.VOICE_TURN_PROMPT}]
    for item in (history or [])[-10:]:
        role = item.get("role")
        content = safety.clean_dialogue(
            item.get("content", ""),
            allow_voice_tags=(role == "assistant"),
            max_words=40,
        )
        if role in {"assistant", "user"} and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": safe_speech or "I said nothing."})

    return _generate_messages(
        messages=messages,
        fallback_pool=safety.FALLBACK_VOICE_TURN_LINES,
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

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_text or "start crashout"},
    ]
    return _generate_messages(messages, fallback_pool, allow_voice_tags)


def _generate_messages(messages, fallback_pool, allow_voice_tags):
    payload = {
        "model": GROK_MODEL,
        "messages": messages,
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
