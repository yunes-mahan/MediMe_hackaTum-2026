## Decisions

- Ending a patient call moves to `POST /patient-sessions/{id}/end` (same body
  as before: end reason, duration, transcript); the transcript is stored once.
- `peer_feedback` repository becomes `notifications` (list, unread count,
  mark read, delete old, drop for a session, remove reviewer).
- Retention cleanup deletes expired patient calls with their shares and
  notifications; there are no call recordings any more.
- Deleting an account deletes the person's calls and COMPLETED marks.
- Permissions: `videos.add`, `videos.remove`, `knowledge.edit`,
  `knowledge.delete`, `accounts.manage`, `maintenance`, global only.
  Existing per-company grants are ignored.
- `scripts/setup_schema.py` drops interview constraints and deletes nodes
  with interview labels (Company, Role, Question, Interviewer, ...), and
  sessions without kind 'patient'.
