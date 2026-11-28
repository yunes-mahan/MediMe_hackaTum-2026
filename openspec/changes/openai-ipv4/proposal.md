## Why

Voice calls worked, but call feedback, practice feedback and adding patients
failed with "Request timed out". In the podman VM the IPv6 (AAAA) lookup for
api.openai.com hangs about 10 seconds; a normal lookup asks for both and took
15 seconds, longer than the OpenAI SDK's 5-second connect timeout. The voice
token call used its own client with 30 seconds, so it survived.

## What Changes

- Every connection from the API to OpenAI resolves and connects over IPv4
  (`local_address="0.0.0.0"`), with a 20-second connect timeout and 5 minutes
  for long answers.

## Impact

`services/openai_client.py`, `services/realtime_tokens.py`, `services/ai_key.py`.
