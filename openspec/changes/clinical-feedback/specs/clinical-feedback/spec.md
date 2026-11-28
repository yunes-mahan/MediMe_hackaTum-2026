## ADDED Requirements

### Requirement: Balanced score
The score SHALL weigh the clinical history (key facts) and communication equally.

#### Scenario: Thorough clinical consultation
- **WHEN** a student takes a complete, structured history of Thomas Brandt with brief empathy
- **THEN** the score is at the pass mark or above and the first improvements are clinical

#### Scenario: Rushed consultation
- **WHEN** a student asks two questions and prescribes
- **THEN** the score is far below the pass mark

### Requirement: Points that never came up
A checklist point whose situation never arose SHALL NOT count against the student.

#### Scenario: No emotion shown
- **WHEN** the patient showed no emotion
- **THEN** "Responds to emotions with empathy" is shown as not applicable and is left out of the score
