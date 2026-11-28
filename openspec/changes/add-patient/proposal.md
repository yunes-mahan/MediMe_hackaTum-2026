## Why

Eight seed cases are not enough for a semester. Tutors and students know
good cases (from teaching, from published case reports) and should be able to
turn them into practice patients quickly, without writing JSON, while an
admin keeps control over what students see.

## What Changes

- Add a patient from text (typed or dictated), a file (PDF, Word,
  PowerPoint, text) or a web search for published teaching cases.
- The model writes a complete case in the seed format (persona, languages,
  chart, facts with disclosure rules, solution, checklist additions,
  simulation, scenarios); real identifying details are replaced. The API
  validates it and stores it as an unverified draft with its source links.
- Admins see source and "not checked yet", edit the whole case as JSON
  (validated, field errors shown), publish or delete it.
- Edits of seed cases raise their seed version so a restart keeps them.
- Fix: list order of chart items, facts, checklist and scenarios was not kept
  (ORDER BY inside COLLECT); languages keep their authored order.

## Out of scope

- Images from files (labs or ECG as pictures).
- A form-based case editor (JSON for now).

## Impact

API: `services/case_extract.py`, `routers/case_drafts.py`, admin case
endpoints (meta, seed get/put, delete), case repository (drafts, seed export,
delete, ordering). Web: `/cases/add`, admin case page.
