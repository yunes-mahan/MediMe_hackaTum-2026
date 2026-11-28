## Decisions

- **Reuse FeedbackRequest and Notification** from peer feedback with a new
  `purpose` property; the bell and unread count work unchanged.
- **Only tutors and admins can be asked** (checked in the same transaction as
  the request, which also locks the session against double clicks).
- **Access only through an open or answered request**, and only while the
  conversation exists (retention); a declined or withdrawn request ends it.
- **Tutors see the solution**: they grade against it, unlike students before
  the call.
- **Exam result counts**: written to `COMPLETED` like a passing AI score.
