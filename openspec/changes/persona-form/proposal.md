## Why

Admins could set how a patient is played (voice, speed, strictness) but who
the patient is and how they sound (mood, accent, grammar, filler words,
talkativeness) was only editable as raw JSON, and accent and talkativeness
were not settings at all.

## What Changes

- New persona settings: accent (e.g. Turkish) and its strength, grammar
  mistakes (from the language level, none, some, many), filler words (few,
  some, many), talkativeness (brief, normal, talkative), how the mood changes.
- The patient prompt gets a "How you sound" section from them; a strong
  accent also mispronounces some difficult words.
- Admin form "Personality and voice" for these and the existing fields (mood,
  speech style, health knowledge, job, relative, life situation); changes are
  logged in the activity log.
- Seeds: fitting settings for all 8 patients (e.g. Demir strong Turkish accent,
  Weber brief with many fillers).

## Impact

API: `PatientPersona` fields, `PUT /admin/cases/{id}/persona`, prompt. Web:
`components/admin/persona-form.tsx`.
