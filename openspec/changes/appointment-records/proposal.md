## Why

A real doctor does not get an exam task. They get the appointment slip from
reception and, for a returning patient, the file with earlier records and
scans. The case page should feel like that.

## What Changes

- Each case has a visit: new or returning patient, what the patient told
  reception, and how the appointment was booked. Shown as the appointment slip.
- The full OSCE task stays for grading and tutors; students see a one-line
  hint they can hide (remembered in the browser).
- Returning patients have earlier records (when, kind, title, text) shown as
  a timeline; a record can have a scan that opens full size.
- Case media: scans now, examination images and sounds in the next change.
  Info in Neo4j (`CaseMedia`), files on disk (file store area `case-media`),
  type detected from the content. Seed media is copied in by setup and
  replaced with the seed; media added by an admin survives seed reloads.
- Admin: per patient, add, replace, rename and delete images, scans and sounds.
- Seeds: Hoffmann, Krause, Lang and Okafor are returning patients with
  records; 6 placeholder scans (3 rendered letters, 3 generated images).

## Impact

API: case schema (visit, hint, records), `CaseRecord` and `CaseMedia` nodes,
`services/case_media.py`, `routers/cases_media.py`, setup mounts the files
volume. Web: `components/cases/patient-file.tsx`, `components/admin/case-media.tsx`.
