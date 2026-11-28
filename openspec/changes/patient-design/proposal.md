## Why

The student pages are plain lists in the browser's default serif font (the
theme referred to a font variable that was never set). Patients are text only,
so cases look alike and nothing on screen feels like a clinic.

## What Changes

- Theme: calm clinical teal as the main colour, warm paper background, coral
  for the patient side; a real sans-serif font stack (system fonts, no
  download), consistent card, chip and badge styles.
- Patient portraits: one illustrated, fictional portrait per seed case,
  generated locally (ComfyUI, Flux2 Klein 4B), stored in `web/public/patients/`.
  Cases without a portrait (new drafts) show coloured initials.
- Home: welcome with an illustration, progress ring, next patients with
  portraits, recent conversations.
- Patients list: portrait cards with specialty icon, conversation type,
  difficulty dots, languages, done or tried badge; filters as chip rows.
- Case page: patient header (portrait, age, job, languages), task callout,
  chart as a clinical record with an icon per document type, practice and the
  call panel side by side on wide screens.
- Call: the patient's portrait in the call tile, before the call a waiting
  room with the portrait; after the call a score ring in the feedback.
- Sign-in and registration with an illustration.

## Out of scope

- Admin pages keep their layout (they get the new colours and font).
- German interface text.

## Impact

Web only: `globals.css`, layout, home, cases, case page, call page, feedback,
auth pages, new `components/cases/patient-avatar.tsx`, `web/public/patients/`,
`web/public/illustrations/`.
