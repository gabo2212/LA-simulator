# Downtown NPC Dialogue Simulator

This is the complete school lab package plus an optional AI-generated voice/SMS extension.

## Required Lab Architecture

```text
Twilio SMS
-> Amazon Lex V2
-> AWS Lambda
-> CSV file in S3
-> Twilio SMS response
```

This path is the grading-critical part. It proves that a user message goes through Twilio, Lex, Lambda, a CSV file, and returns a CSV-backed response.

## Optional Extension Architecture

```text
Twilio SMS/call
-> local FastAPI server
-> Grok API
-> Supertonic local TTS
-> Twilio SMS/call response
-> optional one-time hang-up follow-up SMS
-> optional turn-based conversational voice loop
```

This phase is only for the improvements/bonus section. It must not replace the CSV/Lex/Lambda lab.

## File Structure

```text
aws/
  lambda_function.py
  downtown_npc_dialogue.csv

local_phase2/
  local_npc_server.py
  grok_client.py
  supertonic_tts.py
  safety.py
  call_state.py
  .env.example
  requirements.txt

static/audio/
  latest_npc_line.wav  # generated locally, ignored by git

docs/
  chatgpt_prompt.txt
  lex_setup.md
  twilio_setup.md
  phase2_grok_supertonic_setup.md
  test_plan.md
  cleanup.md
  rapport_final.md
  screenshot_checklist.md

screenshots/
  Put proof screenshots here.
```

## Phase 1 Setup

1. Configure an AWS budget or cost alert and screenshot it.
2. Upload `aws/downtown_npc_dialogue.csv` to S3.
3. Create Lambda from `aws/lambda_function.py`.
4. Add Lambda environment variables:

```text
CSV_BUCKET=your-s3-bucket-name
CSV_KEY=downtown_npc_dialogue.csv
DEFAULT_KEYWORD=default
```

5. Give Lambda `s3:GetObject` permission for the CSV object.
6. Create Lex bot `DowntownNPCBot`.
7. Configure intents, phrases, and slot from `docs/lex_setup.md`.
8. Connect Lex to Lambda fulfillment.
9. Connect Twilio as the external SMS channel.
10. Test at least 5 direct Lex messages and at least 3 Twilio SMS messages.

## Phase 2 Setup

Install local dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r local_phase2/requirements.txt
```

Copy the example env file and fill only your local secrets:

```bash
cp local_phase2/.env.example local_phase2/.env
```

Run the server:

```bash
uvicorn local_phase2.local_npc_server:app --host 0.0.0.0 --port 8000
```

Or use the repo helper:

```bash
scripts/stack.sh start
scripts/stack.sh status
scripts/stack.sh stop
```

Open the connected retro UI:

```text
http://127.0.0.1:8000/
```

The UI includes:

```text
Phase 1 CSV chatbot tester
Outbound phone number control panel
Grok SMS generator
Supertonic voice tester
FULL CRASHOUT DEMON MODE
Conversational Voice NPC Mode
Hang-up follow-up simulator
```

Expose it for Twilio during a demo:

```bash
ngrok http 8000
```

Set `PUBLIC_BASE_URL` to the ngrok/Cloudflare Tunnel URL. Keep `ENABLE_OUTBOUND=false` until you are ready to send one controlled test to your verified phone.

## Safety

- Do not commit `.env`, API keys, Twilio tokens, AWS credentials, or real phone numbers.
- Do not ask for real money.
- Do not include payment links.
- Do not call or text anyone except your own verified test phone.
- Do not create loops or scheduled spam.
- Keep Phase 2 under “Améliorations possibles” in the report.
