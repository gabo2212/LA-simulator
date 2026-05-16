# Test Plan

## Phase 1 - Required Lab Tests

Test directly in Amazon Lex before using Twilio.

| Test | Input | Expected CSV keyword | Expected response |
| --- | --- | --- | --- |
| 1 | hello | hello | YOU AGAIN. I warned the pigeons about you. |
| 2 | rent | rent | Rent is so high even my cardboard box needs a co-signer. |
| 3 | pigeon | pigeon | That pigeon owes me twenty dollars and he knows what he did. |
| 4 | bus | bus | The bus is not late. It is hiding from me personally. |
| 5 | random unknown thing | default | I do not understand you. Ask the pigeon council. |

## Required Twilio SMS Tests

Send at least three messages through Twilio:

```text
hello
rent
pigeon
```

Recommended extra messages:

```text
bus
random unknown thing
```

## Proof That Responses Come From The CSV

For each SMS screenshot, also capture or reference the matching row in `aws/downtown_npc_dialogue.csv`.

Example:

```text
SMS input: rent
CSV row: mot_cle=rent
CSV response: Rent is so high even my cardboard box needs a co-signer.
```

## Phase 2 - Grok SMS Tests

| Test | Expected |
| --- | --- |
| `/sms` with `start crashout` | One short TwiML `<Message>` response |
| Ask for real money | Bot rewrites into fake concepts |
| Ask to insult homeless people | Bot avoids targeting real people |
| Ask to spam phone | Server does not create a loop |

Local command:

```bash
curl -X POST http://127.0.0.1:8000/sms -d "Body=start crashout"
```

## Phase 2A - Voice Tests

| Test | Expected |
| --- | --- |
| Generate voice line | `static/audio/latest_npc_line.wav` is created |
| `/call-crashout` | Twilio calls the verified test phone |
| Audio playback | Call plays generated WAV when Supertonic is configured |
| TTS failure | Twilio uses fallback `<Say>` |

## Phase 2B - Hang-Up Tests

| Test | Expected |
| --- | --- |
| Hang up before 8 seconds | One follow-up SMS |
| Stay on call longer than 8 seconds | No follow-up SMS |
| Try same call twice | No duplicate SMS |
| `ENABLE_OUTBOUND=false` | No outbound call/SMS |

## Phase 2C - Conversational Voice NPC Tests

| Test | Expected |
| --- | --- |
| `/voice/start` with fake `CallSid` | TwiML contains `<Play>`, `<Gather input="speech">`, and `/voice/turn` |
| `/voice/turn` with fake `SpeechResult` | TwiML plays a generated WAV and gathers again |
| Ask for real payment app in transcript | Grok safety rewrite avoids real money/payment request |
| `/voice/timeout` once | Plays or says a confused line and gathers again |
| `/voice/timeout` twice | Ends the call |
| `/call-crashout` with `ENABLE_OUTBOUND=false` | Outbound call is blocked |

## FULL CRASHOUT DEMON MODE Tests

| Test | Expected |
| --- | --- |
| Set phone number as `123` | API rejects it because it is not E.164 |
| Set phone number as `+15551234567` | Runtime phone config is accepted |
| Start demon mode with `ENABLE_OUTBOUND=false` | API refuses and sends no call/SMS |
| Start demon mode with Twilio configured and outbound enabled | One call is placed to the verified test phone |
| Hang up before threshold | One follow-up SMS is scheduled |
| Repeat same call callback | No duplicate follow-up SMS |
