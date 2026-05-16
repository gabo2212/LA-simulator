# Twilio Setup

## Required Lab Channel

Use Twilio as the external SMS channel for the required lab.

Expected architecture:

```text
User SMS
   -> Twilio
   -> Amazon Lex V2
   -> AWS Lambda
   -> downtown_npc_dialogue.csv in S3
   -> response back to Twilio
   -> user receives SMS
```

## Steps

1. Create or open a Twilio account.
2. Configure a Twilio test phone number or SMS sandbox.
3. In AWS Lex V2, create or configure the Twilio messaging channel integration.
4. Connect the Twilio credentials/channel values required by AWS.
5. Send at least three SMS messages.
6. Screenshot both the sent messages and the received responses.
7. Screenshot the CSV rows that prove the answers came from the CSV.

## Required SMS Tests

```text
User: hello
Bot: YOU AGAIN. I warned the pigeons about you.

User: rent
Bot: Rent is so high even my cardboard box needs a co-signer.

User: pigeon
Bot: That pigeon owes me twenty dollars and he knows what he did.
```

Optional fourth test:

```text
User: bus
Bot: The bus is not late. It is hiding from me personally.
```

## Optional Phase 2 Twilio Webhooks

Only use this after the required Lex/Lambda/Twilio chatbot works.

Local server routes:

```text
POST /sms
POST /call
POST /send-crashout
POST /call-crashout
POST /call-status
```

For Twilio to reach the local server, expose it with a temporary tunnel such as:

```bash
ngrok http 8000
```

Set the Twilio webhook URL to:

```text
https://your-ngrok-url/sms
```

For voice status callbacks, use:

```text
https://your-ngrok-url/call-status
```

Use outbound test routes only once or twice and only to your own phone.
