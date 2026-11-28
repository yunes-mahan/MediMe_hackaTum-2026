## ADDED Requirements

### Requirement: Opt-in call recording
A call SHALL be recorded only when the student chooses it before joining, and
stored on the server only when the student clicks Save after the call.

#### Scenario: Save and share
- **WHEN** a student saves the recording and shares the conversation with a tutor
- **THEN** the tutor can play the recording on the review page

#### Scenario: Upload before the call ended
- **WHEN** an upload link is requested for a call that has not ended
- **THEN** the API answers 404

### Requirement: Recording deleted with the conversation
A saved recording SHALL be deleted when its conversation expires or the account is removed.

#### Scenario: Keep time over
- **WHEN** the cleanup deletes an expired conversation
- **THEN** its recording file is deleted first
