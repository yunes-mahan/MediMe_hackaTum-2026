## Why

Students need to talk to a patient who behaves like one: tells their story in
their own words, holds back what a real patient would hold back, speaks the
language at the level the case says, and never hands out the diagnosis.
Without a controlled patient prompt, the voice model tells everything at once
and the exercise teaches nothing.

## What Changes

- Patient prompt built once at call start from the graph: persona, language
  proficiency (native, fluent, basic, poor; other languages the patient
  speaks), the story with a disclosure marker per fact (may tell, when asked,
  after trust), strictness, opening line, time notice, extra admin
  instructions. Relatives (e.g. a mother) speak for the patient. The
  solution is never part of it.
- Patient calls: `POST /patient-sessions` (case, consultation language),
  `GET /patient-sessions/{id}`, `POST /patient-sessions/{id}/realtime-token`.
  Calls are `Session` nodes of kind `patient` linked to their case, so ending
  a call, retention and cleanup work as before. No tools during the call.
- Admin per case (`knowledge.edit`): voice, speed, disclosure strictness,
  opening line, time limit, extra prompt; publish or set to draft; preview of
  the exact prompt; read facts, solution and checklist.
- Web: start a call from the chart (language choice with a hint when the
  patient speaks it poorly), call page reusing the call view, random patient
  (from `patient-case-graph`), admin Patients tab.

## Out of scope

- Feedback and progress (`case-feedback-progress`).
- Text practice scenarios (`practice-scenarios`).

## Impact

API: `services/patient_prompt.py`, `graph/repositories/patient_session.py`,
`routers/patient_session.py`, `routers/cases_admin.py`, case repository and
schema (`speaks_for`). Web: call view props, realtime hook token function,
`/cases/session/[id]`, `/admin/cases`.
