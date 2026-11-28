## ADDED Requirements

### Requirement: Share a conversation with a tutor
The owner of a saved patient conversation SHALL share it with tutors or
admins (at most 3), for feedback or as an exam (at most one exam). Students
MUST NOT be selectable as reviewers.

#### Scenario: Sharing with a student
- **WHEN** a student tries to share with another student
- **THEN** the API answers 409 "Only tutors can be asked."

### Requirement: Tutor review
The asked tutor SHALL see the transcript, the case with solution and the AI
feedback, and answer with stars and a comment, or for an exam with a score
from 0 to 100 and a comment. Others MUST NOT see the conversation.

#### Scenario: Exam passed
- **WHEN** a tutor grades an exam with 81
- **THEN** the student's case is done with best score 81 and the student is notified
