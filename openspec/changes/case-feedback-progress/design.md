## Decisions

- **Evidence or no credit.** Each "met" or "partly" needs a verbatim quote of
  the student; this keeps grading grounded in the transcript (OSCE style).
- **Score in code, not by the model.** The model only rates; weights and the
  formula live in `case_feedback.score`, so the pass mark is stable and
  testable. Items the model leaves out count as missed.
- **Strict JSON schema** with the checklist ids and key fact indexes as enums.
- **Done = COMPLETED relation**, created only at 70 or more, `best_score`
  keeps the maximum. Attempts and best scores below 70 come from the scored
  sessions, so "tried" needs no extra relation.
- **First feedback wins** (lock on the session node), like the interview grader.
- **Too short to grade**: fewer than two student turns answer 422.
- Feedback language = consultation language; checklist texts exist in both.
