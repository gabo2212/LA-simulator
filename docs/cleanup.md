# Cleanup Checklist

Use this after the demo and screenshots are complete.

## AWS

- Delete or disable unused Amazon Lex bot aliases.
- Delete the Lex bot if it is no longer needed.
- Delete the Lambda function if it is no longer needed.
- Delete the S3 bucket/object containing `downtown_npc_dialogue.csv` if it is no longer needed.
- Review CloudWatch Logs and delete log groups if required by your course/account policy.
- Confirm the AWS budget or cost alert is still visible for the screenshot.
- Check Billing / Facturation for unexpected costs.

## Twilio

- Remove temporary webhook URLs.
- Disable sandbox settings that point to local tunnels.
- Release paid numbers if you do not need them.
- Keep screenshots only, not secret tokens.

## Local

- Stop `local_phase2/local_npc_server.py`.
- Stop ngrok or any tunnel tool.
- Remove local `.env` files that contain secrets if you no longer need them.
- Do not commit or submit AWS keys, Twilio auth tokens, or phone numbers.

## Report Note

In the final report, write whether each resource was deleted or intentionally kept for the demonstration.
