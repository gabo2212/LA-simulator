# Downtown NPC Dialogue Simulator

This repository contains the complete school lab package plus an optional comedy extension.

Required lab path:

```text
Twilio SMS -> Amazon Lex V2 -> AWS Lambda -> CSV in S3 -> Twilio SMS response
```

Optional extension:

```text
Twilio SMS/call -> local FastAPI server -> Grok API -> Supertonic local TTS -> Twilio SMS/call
```

Start with [docs/README.md](docs/README.md). Keep secrets out of git: do not commit API keys, Twilio tokens, phone numbers, or AWS credentials.

## Local Stack Controls

```bash
scripts/stack.sh start
scripts/stack.sh status
scripts/stack.sh logs
scripts/stack.sh stop
```

The UI runs at:

```text
http://127.0.0.1:8000/
```
