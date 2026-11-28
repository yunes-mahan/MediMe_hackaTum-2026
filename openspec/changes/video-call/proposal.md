## Why

The interview app had a real video-call flow: a camera and microphone check
before joining and an optional recording of the call. The cleanup removed
both. Students want to watch themselves back, and tutors want to see the call,
not only read the transcript.

## What Changes

- Waiting room before the call: camera preview (self-view only, never sent to
  the patient), microphone level meter, microphone and camera choice, the
  patient's portrait and the call details.
- Recording choice: none, video (the patient's portrait and your camera side by
  side with both voices) or audio only. Recorded only in the browser; REC mark
  in the call.
- After the call: play, download, or "Save with this conversation". Saving
  uploads through a short-lived link for exactly this file; the API checks
  size and type before attaching it.
- The student plays a saved recording on the conversation page; a tutor the
  call was shared with plays it on the review page.
- A recording is deleted with its conversation (keep time, account removal);
  uploads never confirmed are removed after 24 hours.

## Impact

API: `services/recordings.py`, file store area `recordings`,
`/patient-sessions/{id}/recording` (upload-url, complete, GET), review detail
with `recording_url`, cleanup. Web: `components/call/waiting-room.tsx`,
`recording-view.tsx`, `lib/callRecorder.ts`, `lib/callCompositor.ts`,
`usePatientCall`.
