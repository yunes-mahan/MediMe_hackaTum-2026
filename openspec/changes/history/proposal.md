## Why

Recordings were only kept when the student clicked Save, practice answers and
their feedback were not kept at all, and there was no place to see past work.

## What Changes

- A call's recording is saved by itself when the call ends (local storage on
  the server, as before); "Try again" if the upload fails; Download stays.
- Practice answers are stored with their feedback (PracticeAttempt), for the
  student's keep time.
- History page (menu): Conversations (patient, date, length, recording,
  shared, score, patient left) and Practice answers (situation, what the
  patient said, the answer, rating, comment, details). Each can be deleted;
  deleting a conversation deletes its recording; a patient marked done stays done.
- A past conversation shows its date, recording, feedback, sharing and the
  saved transcript.
- Keep time (Account) applies to both; the cleanup deletes expired answers;
  removing an account deletes them.

## Impact

API: `repositories/practice_attempt.py`, `routers/practice_history.py`,
richer `GET /patient-sessions`, transcript in the call info,
`DELETE /patient-sessions/{id}`, cleanup, account removal, setup constraint.
Web: `app/history`, auto-save in `recording-view.tsx`, call page, menu.
