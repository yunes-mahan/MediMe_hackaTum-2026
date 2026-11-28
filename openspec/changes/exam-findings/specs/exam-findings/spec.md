## ADDED Requirements

### Requirement: Findings shown on request
The patient SHALL show an examination image or sound only when the student
asks for something that matches its trigger, and the browser SHALL show only
files from the case's list.

#### Scenario: Asking to hear the cough
- **WHEN** the student asks Emir's mother to let them hear the cough
- **THEN** she agrees and a Play button for the cough appears on the stage

#### Scenario: Unknown finding id
- **WHEN** the model calls show_finding with an id that is not in the list
- **THEN** nothing is shown and the model is told to describe nothing

### Requirement: Boundaries
The patient SHALL refuse inappropriate requests and SHALL leave after
repeated or plainly sexual ones; such a call SHALL score at most 30.

#### Scenario: Sexual request
- **WHEN** a student asks a patient with a headache to show her breasts
- **THEN** nothing is shown, the patient objects, and the feedback names the misconduct first
