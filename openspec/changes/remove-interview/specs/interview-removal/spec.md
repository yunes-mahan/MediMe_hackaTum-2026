## ADDED Requirements

### Requirement: No interview features
The app SHALL NOT offer interview practice, live interviews, interview
history, contributing questions or the interview knowledge admin.

#### Scenario: Old interview endpoint
- **WHEN** a signed-in person calls `/session/start` or `/catalog/companies`
- **THEN** the API answers 404

### Requirement: Ending a patient call
The API SHALL store the transcript of a patient call through
`POST /patient-sessions/{id}/end`, once, for the call's owner only.

#### Scenario: End twice
- **WHEN** the browser sends the end request twice
- **THEN** the first transcript stays and the second answer says it was already ended

### Requirement: Global permissions
Admin permissions SHALL apply to the whole app; there are no per-company grants.

#### Scenario: Tutor with video permission
- **WHEN** an admin grants a tutor `videos.add`
- **THEN** the tutor can add tip videos
