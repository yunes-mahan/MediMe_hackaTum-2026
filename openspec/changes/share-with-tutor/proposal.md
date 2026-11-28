## Why

AI feedback is fast but not the last word. Students want a tutor's view on a
conversation, and professors want to use a conversation as an exam whose
grade counts.

## What Changes

- A student shares a finished conversation with up to 3 tutors or admins,
  for feedback or as an exam (one exam per conversation); open requests can
  be withdrawn.
- Tutors get a notification and a Reviews page: transcript, case solution,
  key facts, expected steps and the AI feedback; they answer with 1-5 stars
  and a comment (feedback) or a score 0-100 and a comment (exam), or decline.
- An exam score of 70 or more marks the case as done (`COMPLETED`, best score).
- The student sees each tutor's answer on the conversation page; the bell
  links to the right page for patient conversations.

## Out of scope

- Courses, groups or assigning cases to students.

## Impact

API: `graph/repositories/patient_share.py`, `routers/patient_share.py`,
notification query. Web: share panel after the call, `/reviews`,
`/reviews/[id]`, nav link for tutors, notification texts.
