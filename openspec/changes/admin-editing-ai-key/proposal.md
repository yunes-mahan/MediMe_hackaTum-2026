## Why

Admins could only change most of a patient through the raw JSON editor, and
the OpenAI key could only be set in `api/.env` with a container restart.

## What Changes

- Structured editors on the admin patient page, each with Edit, Save and
  Cancel: basics and appointment (title, difficulty, specialty, conversation
  types, summary, hint, grading task, visit, languages), today's documents,
  earlier records with scans (add, replace, remove per record), story facts,
  solution, the patient's checklist items, practice moments. Lists add,
  delete and reorder. All save through the existing checked seed endpoint.
- Deleting a record deletes its scans and their files. Setup no longer
  re-adds seed media to a case an admin has edited.
- The media manager shows examination images and sounds only; scans live
  with their record.
- Manage → AI key (Maintenance permission): add, test, replace or remove the
  OpenAI key. Tested with OpenAI before saving; stored encrypted (AES-GCM, key
  from AUTH_SECRET) in `.secrets/` of the files volume, never served, logged,
  stored in Neo4j or sent to the browser; only the first and last characters
  are shown. It wins over `OPENAI_API_KEY` and applies at once.

## Impact

API: `services/ai_key.py`, `routers/ai_key_admin.py`, key lookups in the
OpenAI client, realtime tokens and feedback routes, `drop_orphan_scans`,
seed loader. Web: `components/admin/case-editor.tsx`, `app/admin/ai-key`,
admin tab, media manager.
