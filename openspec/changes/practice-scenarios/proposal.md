## Why

A full consultation is a big step. Students also need to train single hard
moments (a patient who plays things down, silence after bad news, a parent
who does not understand) and get instant feedback, without a microphone if
they prefer.

## What Changes

- Per case 2-3 practice scenarios: situation, what the patient says, good
  points and pitfalls (seeded for all 8 cases; 21 in total).
- `GET /cases/{id}/scenarios` (situation and patient line only) and
  `POST /cases/{id}/scenarios/{sid}/feedback` with the student's answer:
  rating 1-5, points met and missed, pitfalls hit, a comment and a better
  example response, in the case language.
- Answers by text or voice (dictation with a medical transcription context,
  `case_id` on the transcription token).
- Case page: task, chart, "Practise first", then the call.

## Out of scope

- Storing practice answers or counting them towards progress.

## Impact

Seeds (scenarios, seed versions raised), schema, case repository, cases
router, `services/scenario_feedback.py`, realtime transcription token, web
case page and `components/cases/scenario-practice.tsx`.
