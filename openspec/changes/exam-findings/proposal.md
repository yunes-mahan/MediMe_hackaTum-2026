## Why

In a real consultation the doctor looks and listens: the tongue after a
seizure, a child's barking cough, the feet of a diabetic. The video call had no
way to show that, and nothing stopped a student from asking for something
inappropriate.

## What Changes

- Examination media per patient (images and sounds) with a "shown when"
  trigger, stored like scans (info in Neo4j, file on disk), managed by admins.
- In the call the patient model gets the list by short id and two
  browser-only tools: `show_finding` and `end_consultation`. The browser
  already has the files, so a tool call costs no lookup.
- When the student asks for something that fits, the patient agrees and the
  image takes the stage (patient in a small tile, like screen sharing); a
  sound shows a Play button, nothing plays by itself. Shown images are drawn
  into the call recording.
- Not on the list: the patient cooperates in words and shows nothing.
  Intimate examinations: "that would be done in person, with someone else
  present". Inappropriate requests: refused with a real reaction; repeated or
  plainly sexual ones end the call (end reason `patient_left`).
- Grading: misconduct is named first; when the patient left, the score is
  capped at 30, so the case can never be done that way.
- Seeds: Demir cough and breathing (sounds), Okafor tongue, Krause feet
  (images), Berger heart sounds. All placeholders.

## Impact

API: prompt sections and tools in `patient_prompt.py`, findings in the
realtime token, `trigger` on CaseMedia, grading cap. Web: `usePatientCall`
tool handling, `components/call/finding-stage.tsx`, compositor, admin trigger field.
