# AI models: which one runs when

All models are called through the OpenAI API with `OPENAI_API_KEY` from
`api/.env`. Every model name is a setting (see `api/.env.example`).

## The models

| Default model | What it does | Setting |
|---|---|---|
| `gpt-realtime` | The patient's voice and conversation in a live call | `OPENAI_MODEL_REALTIME` |
| `gpt-4o-transcribe` | Turns speech into text (call transcript, dictation) | `OPENAI_MODEL_TRANSCRIPTION` |
| `gpt-4o-mini` | Short feedback on practice answers; fallback for the models below | `OPENAI_MODEL_FEEDBACK` |
| (empty = feedback model) | Grading a whole call; a reasoning model works best, then set the effort | `OPENAI_MODEL_SESSION_FEEDBACK`, `OPENAI_SESSION_FEEDBACK_REASONING_EFFORT` |
| (empty = grading model) | Searching the web for published cases (`web_search` tool) | `OPENAI_MODEL_RESEARCH` |
| (empty = feedback model) | Turning notes, files and web material into a draft patient | `OPENAI_MODEL_NOTES_EXTRACTION`, `OPENAI_NOTES_EXTRACTION_REASONING_EFFORT` |

Check the key: `podman compose exec api python -m scripts.ping_openai`.

## When each one is used

| Scenario | What happens | Model(s) | Code |
|---|---|---|---|
| 1. Live call | The case is read from the graph once, before the call, and turned into the patient prompt (facts with disclosure rules, language level, personality; never the solution). The patient speaks; a second model writes down both sides | gpt-realtime + gpt-4o-transcribe | `services/patient_prompt.py`, `routers/patient_session.py` |
| 2. Feedback on a call | One call rates every checklist item and key fact with a quote as evidence; the score is computed in code (70 or more = done) | session feedback model | `services/case_feedback.py` |
| 3. Practice: answering by voice | Spoken answer becomes text in the answer box | gpt-4o-transcribe | `web/lib/useDictation.ts` |
| 4. Practice: feedback on one answer | One short grading call against the scenario's good points and pitfalls | gpt-4o-mini | `services/scenario_feedback.py` |
| 5. Add a patient from text, voice or a file | The material becomes a draft case in the seed format; an admin checks it before students see it | notes extraction model | `services/case_extract.py` |
| 6. Add a patient from the web | Search for a published teaching case, summarise it, then as 5 | research model, then as 5 | `services/case_extract.py` |
| 7. Progress, reviews, cleanup, accounts | Plain code and database queries | None | |

## Rules behind it

- All cases are fictional. Material from files or the web is rewritten with invented names and details.
- The voice model never sees the solution; only the grader does.
- No tools in the call and no lookups during it: the graph does its work before the call starts.
- Tip videos are never sent to any AI.
- Web search sends only the search text, never user data.
