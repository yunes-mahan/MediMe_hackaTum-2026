## Why

The interview app this was copied from is still in the code, hidden: routes,
pages, admin tabs, graph labels, company-scoped permissions. It makes every
change slower and riskier, and none of it is used by patients, tutors or admins.

## What Changes

- Remove the interview API: catalog, session (interview), feedback on answers,
  contribute, research, question images, history, peer feedback on interviews,
  progress, knowledge admin, and their services, repositories, schemas, tests.
- Remove the interview web pages and components: practice, interview, history,
  progress, contribute, add, shared, admin overview, questions, companies,
  interviewers, good to know, graph; the redirects for their old paths.
- Keep what the patient features use, moved out of the interview files:
  ending a call (`POST /patient-sessions/{id}/end`), notifications, the
  transcription token, the call view, retention cleanup of patient calls.
- Permissions are global only (no per-company grants); tip videos and the
  activity log have no company.
- Setup removes interview nodes and constraints from an existing database.

## Out of scope

- New features or a new design (next change: patient-design).

## Impact

API and web, large deletion. Patient, tutor and admin flows stay the same.
