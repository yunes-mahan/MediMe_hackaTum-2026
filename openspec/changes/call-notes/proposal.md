## Why

Students want to prepare points they must not forget ("ask about smoking")
and tick them off during the call.

## What Changes

- Notes per call: a checklist and free text, saved automatically before,
  during and after the call, kept with the conversation.
- Waiting room: notes card. Call: Notes button with a sticky note (open at
  the start when there are notes). After the call: the notes again.
- A new call starts with the unticked points of the last call with the same patient.

## Impact

`GET/PUT /patient-sessions/{id}/notes`, `useCallNotes`, `notes-pad.tsx`.
