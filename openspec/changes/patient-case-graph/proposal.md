## Why

Students practise with patients, not job roles. The graph needs patient cases
that a voice model can play realistically and a grader can judge fairly:
who the patient is and how they talk, which languages they speak and how
well, what the student sees before the call (the chart), which facts the
patient tells and when, the solution and a weighted checklist. Without this
there is nothing to practise with.

## What Changes

- New graph schema: `Specialty` -> `PatientCase` -> `CommunicationTask`;
  per case `CaseFact` (disclosure rule), `ChartItem`, `CaseSolution`,
  `ChecklistItem` (case-specific), `SPEAKS {proficiency}` -> `Language`;
  per task a weighted checklist template (Calgary-Cambridge, SPIKES, informed
  consent, shared decision making, medication counselling, emotions, MI).
  Simulation settings as properties of the case.
- 8 specialties, 7 communication tasks and 8 fictional seed cases (6 German, 2
  English; patients with poor German among them), validated by a schema and
  loaded by the setup script (new cases only; edits in the database are kept;
  `--reset-cases` reloads them).
- Read API: specialties, tasks, cases (filter by specialty and task), one
  case's chart for the student (never facts or solution), a random case.
- Cases page in the web app: browse by specialty, filter by task, open a
  chart. The call itself comes with `patient-simulation`.

## Out of scope

- Patient prompt, live call, admin settings per case (`patient-simulation`).
- Grading and progress (`case-feedback-progress`).
- Removing the old Company/Role graph (with `patient-copy`).

## Impact

API: `schemas/patient_case.py`, `graph/repositories/patient_case.py`,
`routers/cases.py`, `graph/seed/` (specialties, tasks, cases),
`scripts/setup_schema.py`. Web: `/cases` pages, API client types, nav link.
