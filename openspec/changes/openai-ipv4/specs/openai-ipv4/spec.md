## ADDED Requirements

### Requirement: OpenAI reachable from the container
Calls from the API to OpenAI SHALL not depend on IPv6 name resolution.

#### Scenario: Feedback in the container
- **WHEN** a student asks for feedback on a call
- **THEN** the OpenAI request connects within seconds and the feedback is returned
