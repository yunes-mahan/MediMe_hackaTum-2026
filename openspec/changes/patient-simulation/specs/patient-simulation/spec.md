## ADDED Requirements

### Requirement: Patient prompt from the graph
At the start of a call the API SHALL build the patient prompt from the case:
persona, language proficiency, facts with their disclosure rule, strictness,
opening line and admin instructions. The prompt MUST NOT contain the
diagnosis, differentials or management. Nothing SHALL be looked up during
the call.

#### Scenario: Solution stays out
- **WHEN** a call with any seed case starts
- **THEN** the instructions sent to the voice model contain no part of the case's solution

#### Scenario: Patient with basic German
- **WHEN** a call with a patient whose German is basic is held in German
- **THEN** the prompt tells the patient to speak simple, broken German and to ask when they do not understand

### Requirement: Calls with a patient
A signed-in student SHALL start a call with a published case in German or
English, get a short-lived Realtime token for it, and end it; the transcript
is saved with the call. Only the owner MAY read or continue a call.

#### Scenario: Someone else's call
- **WHEN** a student asks for another student's call
- **THEN** the API answers 404

#### Scenario: Ended call
- **WHEN** a token is requested for a call that has ended
- **THEN** the API answers 409

### Requirement: Simulation settings per case
Admins with `knowledge.edit` SHALL set per case: voice, speed, disclosure
strictness, opening line, time limit and extra instructions, publish or
unpublish the case, and preview the exact patient prompt.

#### Scenario: Changing the opening line
- **WHEN** an admin saves a new opening line
- **THEN** the next call's prompt starts with it
