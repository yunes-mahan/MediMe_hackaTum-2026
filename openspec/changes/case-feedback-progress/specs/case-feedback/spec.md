## ADDED Requirements

### Requirement: Feedback against checklist and key facts
After a saved conversation the student SHALL get feedback: every checklist
item rated met, partly or missed with a quoted piece of evidence, every key
fact marked elicited or not, strengths, improvements with a concrete
alternative, a summary and a score from 0 to 100. The score SHALL be computed
from the ratings (75 % weighted checklist, 25 % key facts). Feedback MUST be
stored once per conversation.

#### Scenario: Asking twice
- **WHEN** the student asks for feedback on the same conversation again
- **THEN** the stored feedback is returned and the model is not called again

#### Scenario: Too short
- **WHEN** the student said less than two things
- **THEN** the API answers 422 "The conversation was too short to grade."

### Requirement: Done at 70 or more
A score of 70 or more SHALL mark the case as done for the student with their
best score. Lower scores SHALL count as attempts.

#### Scenario: Second try passes
- **WHEN** a student scored 55 and then 82 on the same case
- **THEN** the case is done with best score 82 and 2 attempts

### Requirement: Personal dashboard
The student SHALL see which published cases are done and which are open, and
their recent conversations with scores.

#### Scenario: Only open patients
- **WHEN** the student filters for patients not done yet
- **THEN** cases with a score of 70 or more are hidden
