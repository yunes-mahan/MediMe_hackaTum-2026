## Why

The tool is called MediMe, with its own logo and brand image. The user provided
two full patient packages (Thomas Brandt, Mehmet Yilmaz) with earlier records,
results of the visit, clinical photos and a hidden solution. Patients should
know their own past so the conversation feels real.

## What Changes

- Name MediMe everywhere; logo mark cut from the brand image (header, browser
  icon); the brand image is the home page banner.
- Two new seed patients imported from the packages: persona, opening line,
  facts with when they are told, earlier records with scans in folders,
  results of this visit (shown only after the call), examination photos with
  triggers and credits, task, solution, checklist, practice moments, portraits.
- Brandt: a lung sound with mild COPD signs (prolonged out-breath, faint
  wheeze, a few crackles), not exaggerated.
- Records: `after_call` (results of this visit) and `patient_memory` (what the
  patient remembers, in plain words). The patient prompt gets a "Your medical
  past" section built once from these at call start; no lookups, no embeddings.
  `patient_memory` is never sent to the student.
- Admin can edit both fields per record; image credits shown under images.
- The user's own case "Thomas Müller" is to be replaced by Brandt (delete in
  Manage; its past calls keep their feedback).

## Impact

Schema `CaseRecord`, case repository, patient prompt, session info, realtime
findings (credit), web file explorer, after-call view, case editor, branding.
