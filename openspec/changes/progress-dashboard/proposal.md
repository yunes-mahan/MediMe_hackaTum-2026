## Why

Students should see how they do over time and what to work on, not only
single scores. Studies (Charité, UCSF) show students struggle to interpret
raw numbers, so the dashboard names what to work on.

## What Changes

- Progress page: graded conversations, average, key facts found, patients
  done; score over time (with table view); six skill areas from the checklist
  items (recent calls count more); three weakest areas with advice and a
  patient to practise, strengths; practice ratings.
- Home: a summary card with the area to work on next.
- Computed from stored feedback: no extra AI calls.

## Impact

`services/skills_progress.py`, `GET /patient-sessions/insights`, `app/progress`.
