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
| `/api/config/phone` | POST | Sets the verified test phone number for the current server run |
| `/api/full-crashout-demon/start` | POST | Starts the capped FULL CRASHOUT DEMON MODE call flow |
| `/call-status` | POST | Receives Twilio status callback and may send a capped follow-up SMS burst |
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

Twilio sends `/call-status` after the outbound call completes. The standard mode sends one follow-up SMS, while FULL CRASHOUT DEMON MODE can send a capped burst. Follow-up only happens when all conditions are true:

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
DEMON_FOLLOWUP_SMS_COUNT=3
```

`DEMON_FOLLOWUP_SMS_COUNT` is capped at 3 by the server. It is not an infinite loop.

## Phone Number Box

The retro UI at `http://127.0.0.1:8000/` includes an **Outbound Phone Number Control Panel**. Enter your own verified Twilio test phone in E.164 format, for example:

```text
+15551234567
```

Use the real format with one leading plus sign, for example `+1` followed by the phone number digits. The phone number is stored only in memory for the current server run. It is not written into git.

## FULL CRASHOUT DEMON MODE

The UI includes a section named **FULL CRASHOUT DEMON MODE**. When outbound is enabled and Twilio is configured, this route:

1. Saves the verified test phone number for the current run.
2. Generates one fake-comedy call line with Grok.
3. Generates a local WAV through Supertonic or the fallback WAV writer.
4. Places one Twilio call to the verified test phone.
5. Marks the call as `demon` mode.
6. If `/call-status` reports a completed call shorter than the threshold, schedules a capped fake-comedy SMS burst.

Safety rules:

```text
ENABLE_OUTBOUND must be true.
Only the configured verified test phone is used.
The SMS burst is capped at 3.
Each call can trigger follow-up only once.
The server never loops or schedules repeated calls.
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

Start demon mode from the API:

```bash
curl -X POST http://127.0.0.1:8000/api/full-crashout-demon/start \
  -H "Content-Type: application/json" \
  -d '{"phone_number":"+15551234567","prompt":"ask for fake spare change and say nonsense"}'
```
