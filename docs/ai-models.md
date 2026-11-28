# AI models: which one runs when

All models are Azure OpenAI deployments in Sweden Central (`infra/envs/dev/main.tf`),
EU-only processing (DataZoneStandard), signed in with managed identity.

## The models

| Model | What it does | Setting |
|---|---|---|
| `gpt-realtime-2.1` | The interviewer's voice and conversation | `AZURE_OPENAI_REALTIME_DEPLOYMENT` |
| `gpt-4o-transcribe` | Turns your speech into text | `AZURE_OPENAI_TRANSCRIPTION_MODEL` |
| `gpt-4o-mini` | Small, fast helper for short jobs | `AZURE_OPENAI_FEEDBACK_DEPLOYMENT` (also used when `AZURE_OPENAI_EXTRACTION_DEPLOYMENT` is empty) |
| `gpt-6-luna` | Reasoning model for whole-interview grading (effort "medium") and for reading contributed notes and files (effort "low") | `AZURE_OPENAI_INTERVIEW_FEEDBACK_DEPLOYMENT` (also used when `AZURE_OPENAI_RESEARCH_DEPLOYMENT` is empty), `AZURE_OPENAI_NOTES_EXTRACTION_DEPLOYMENT` |
| `text-embedding-3-large` | Meaning fingerprints, to find texts with a similar meaning | `AZURE_OPENAI_EMBEDDING_DEPLOYMENT` |

## When each one is used

| Scenario | What happens | Model(s) | Code |
|---|---|---|---|
| 1. Interview questions, no project description | Questions come from the database, ranked by how often they were asked | None | `graph/repositories/session.py` |
| 2. Interview questions, with a project description | (1) Fingerprint of the project text vs. the role's questions gives a shortlist. (2) gpt-4o-mini picks a balanced set, only from the shortlist. Any failure falls back to scenario 1 | embedding, then gpt-4o-mini | `services/question_selection.py` |
| 3. Role has too few questions | Borrows questions from the same job family at other companies, only those labelled as shareable (scenario 7) | None | `services/question_classify.py`, `services/role_family.py` |
| 4. Search the web for questions | Only on request ("Find on web" when contributing, or the research button). Runs in the background; stores question text and links only, marked unverified, ranked lowest | gpt-6-luna + `web_search` tool | `services/web_research.py` |
| 5. Live interview | The interviewer talks, listens, asks the chosen questions, can show an image or code and end the call. Good to know entries of the company and role are background for how it behaves (never read out). A second model writes down what you say (captions, transcript) | gpt-realtime-2.1 + gpt-4o-transcribe | `routers/realtime.py`, `services/system_prompt.py` |
| 6. Is this question (or Good to know entry) already there? | (1) Fingerprint of the new item vs. the role's (or company's) items finds similar ones, also across languages. (2) gpt-4o-mini judges each pair "same" or "only similar". (3) Questions in the contribute form: the user confirms; Good to know entries and web research: applied directly ("reported again") | embedding, then gpt-4o-mini | `services/resolver.py`, `services/embeddings.py` |
| 7. Labelling new content | Each new question: general / industry / company only (decides borrowing) and the language it is written in, in the same call. Each new role: a job family | gpt-4o-mini | `services/question_classify.py`, `services/role_family.py` |
| 8. Contributing notes, PDF or slides | Notes and files become a draft the user edits before saving: questions (original wording and language, answer tips), the roles they belong to, the interview language and Good to know entries (what they value, how it runs, how to prepare; no names, nothing about other companies). Project documents become project details. Images get a text description so the interviewer and grader understand them | gpt-6-luna (notes and files), gpt-4o-mini (projects, images) | `services/contribution_extract.py`, `services/project_extract.py`, `services/question_images.py` |
| 9. Practice: answering by voice | Spoken answer becomes text in the answer box | gpt-4o-transcribe | `web/lib/useDictation.ts` |
| 10. Practice: feedback on one answer | One short grading call; colleagues' answer tips for the question are an extra criterion | gpt-4o-mini | `services/feedback.py` |
| 11. Feedback on the whole interview | Delivery metrics (pace, pauses) by plain code, then one call grades all answers, also against what the company values (Good to know) and the answer tips; also feeds Progress | gpt-6-luna | `services/interview_feedback.py` |
| 12. Progress, history, cleanup, invitations | Plain code and database queries | None | |

## Rules behind it

- The AI never invents interview questions. Every question comes from the database: real, contributed, or found on the web and marked as such.
- Small model for small jobs; the reasoning model only for grading, research and reading contributed notes (telling questions from advice needs it). Keeps cost and wait time down.
- Questions are stored once, in the language they were asked in; no translations are stored. For a live interview in another language they are translated once, for that interview only (gpt-4o-mini), so the voice reads them instead of translating while speaking.
- Interview tip videos are never sent to any AI.
- Fingerprints find candidates; a chat model decides. Fingerprints alone can't tell "same" from "similar".
- No autonomous agent: the code decides the flow, each model call has one job. Tools are limited to the interviewer's (show/hide material, end interview) and the built-in web search.
- One exception to EU-only: the web search in scenario 4 likely runs outside the Azure compliance boundary. Only company and role name are sent, never user data.
