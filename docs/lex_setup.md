# Amazon Lex V2 Setup

## Bot

```text
Bot name: DowntownNPCBot
Language: English (US)
Voice: any default voice
Session timeout: default
IAM permissions: create a basic Lex service role
```

Build the bot after every important change.

## Slot

```text
Slot name: motCle
Slot type: AMAZON.AlphaNumeric
Prompt: What downtown topic should I answer?
```

## Intent 1: GreetingIntent

Purpose: handle greetings and route them to Lambda/CSV.

Training phrases:

```text
hello
hi
hey
yo
what's up
```

Fulfillment: use Lambda function.

## Intent 2: DialogueTopicIntent

Purpose: handle user keywords like bus, rent, pigeon, wifi, or food.

Training phrases:

```text
{motCle}
tell me about {motCle}
what about {motCle}
say something about {motCle}
talk about {motCle}
```

Slot:

```text
motCle
```

Fulfillment: use Lambda function.

## Intent 3: HelpIntent

Purpose: explain what the user can text and still prove Lambda/CSV is working.

Training phrases:

```text
help
what can you do
how does this work
commands
what should I type
```

Fulfillment: use Lambda function. This intent is backed by the `help` row in `downtown_npc_dialogue.csv`.

## Lambda Connection

1. Create the Lambda function from `aws/lambda_function.py`.
2. Add the S3 environment variables:

```text
CSV_BUCKET=your-s3-bucket-name
CSV_KEY=downtown_npc_dialogue.csv
DEFAULT_KEYWORD=default
```

3. Give Lambda permission to read the S3 object.
4. In Lex, open the bot alias and connect the Lambda function.
5. In each intent, enable Lambda fulfillment.
6. Build the bot.
7. Test directly in Lex before connecting Twilio.

## Direct Lex Test Messages

```text
hello
rent
pigeon
bus
what about wifi
astronomy
```

Expected results are listed in `test_plan.md`.
