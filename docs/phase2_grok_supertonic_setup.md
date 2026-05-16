# Phase 2 - Grok API + Supertonic Voice + Hang-Up Follow-Up

This optional phase is named **AI-Generated Outbound NPC Mode** in school-facing docs. It is separate from the required Lex/Lambda/CSV chatbot.

## Routes

| Route | Method | Purpose |
| --- | ---: | --- |
| `/health` | GET | Confirms local server status |
| `/sms` | POST | Receives Twilio SMS webhook and returns Grok-generated SMS TwiML |
| `/call` | POST | Returns TwiML for an incoming/active call |
| `/send-crashout` | POST | Sends one outbound SMS to the verified test phone |
| `/call-crashout` | POST | Starts one outbound call to the verified test phone |
| `/call-status` | POST | Receives Twilio status callback and may send one follow-up SMS |
| `/static/audio/latest_npc_line.wav` | GET | Serves generated Supertonic WAV audio |

## Environment

Copy:

```bash
cp local_phase2/.env.example local_phase2/.env
```

Required for Grok:

```text
XAI_API_KEY=your_xai_api_key_here
GROK_MODEL=grok-4.3
```

Required for Twilio outbound tests:

```text
TWILIO_ACCOUNT_SID=your_twilio_sid_here
TWILIO_AUTH_TOKEN=your_twilio_auth_token_here
TWILIO_FROM_NUMBER=+1234567890
TEST_PHONE_NUMBER=+1234567890
PUBLIC_BASE_URL=https://your-ngrok-or-cloudflare-url
ENABLE_OUTBOUND=true
```

Keep this default until demo time:

```text
ENABLE_OUTBOUND=false
```

## Supertonic

`local_phase2/supertonic_tts.py` is wired for local Supertonic, but it will write a short placeholder WAV if Supertonic is not installed yet. For real voice output, install Supertonic according to its repository instructions and set `SUPERTONIC_COMMAND` if your install exposes a CLI.

Command template example:

```text
SUPERTONIC_COMMAND=supertonic --text "{text}" --voice "{voice}" --lang "{lang}" --output "{output}"
```

The generated audio path is:

```text
static/audio/latest_npc_line.wav
```

## Hang-Up Follow-Up

Twilio sends `/call-status` after the outbound call completes. The server sends one follow-up SMS only when all conditions are true:

```text
CallStatus == completed
CallDuration < HANGUP_THRESHOLD_SECONDS
ENABLE_HANGUP_FOLLOWUP == true
No follow-up was already sent for this call
Cooldown has passed
```

Defaults:

```text
ENABLE_HANGUP_FOLLOWUP=true
HANGUP_THRESHOLD_SECONDS=8
MAX_FOLLOWUP_SMS_PER_CALL=1
FOLLOWUP_COOLDOWN_SECONDS=300
```

## Test Commands

Health:

```bash
curl http://127.0.0.1:8000/health
```

SMS TwiML:

```bash
curl -X POST http://127.0.0.1:8000/sms -d "Body=start crashout"
```

Call TwiML:

```bash
curl -X POST http://127.0.0.1:8000/call
```

Outbound SMS:

```bash
curl -X POST http://127.0.0.1:8000/send-crashout
```

Outbound call:

```bash
curl -X POST http://127.0.0.1:8000/call-crashout
```

Manual status callback simulation:

```bash
curl -X POST http://127.0.0.1:8000/call-status \
  -d "CallSid=CA_TEST" \
  -d "CallStatus=completed" \
  -d "CallDuration=3"
```
