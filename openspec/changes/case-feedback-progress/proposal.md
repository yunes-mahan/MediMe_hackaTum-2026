## Why

A conversation without feedback teaches little. Students need to know what
they did well, what they missed (checklist items, key facts) and what to say
next time, and they want to see which patients they have mastered.

## What Changes

- Grading after a call: the model rates every checklist item (met, partly,
  missed) and every key fact (elicited or not) with a quote from the
  transcript as evidence; strengths, up to three improvements with a concrete
  "instead" example, a short summary, in the consultation language.
- The score is computed in code: 75 % weighted checklist + 25 % key facts.
  70 or more marks the case as done: `(:User)-[:COMPLETED {best_score}]->(:PatientCase)`.
- Feedback stored once per call; asking again returns it. The solution is
  revealed after the feedback.
- Progress: per published case best score, attempts, done; the student's
  recent conversations with their score.
- Web: feedback view after the call (and when reopening a past call),
  progress badges and an "only open patients" filter on the patients page,
  home page as personal dashboard (done and open patients, random patient).

## Out of scope

- Tutor review and exams (`share-with-tutor`).
- Old interview grading and the interview progress page (kept until `patient-copy`).

## Impact

API: `services/case_feedback.py`, patient session repository (save feedback,
progress, list) and router. Web: `components/cases/case-feedback.tsx`,
`/cases`, `/`.
