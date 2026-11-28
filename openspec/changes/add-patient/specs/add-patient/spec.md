## ADDED Requirements

### Requirement: Add a patient from text, voice, file or web
A signed-in user SHALL submit material as text (typed or dictated), a file or
a web search topic. The API SHALL build a complete case from it, validate it
and store it as an unverified draft with any source links. Drafts MUST NOT be
visible to students.

#### Scenario: Text becomes a draft
- **WHEN** a tutor submits a description of a patient
- **THEN** a draft case exists that students do not see, and admins can open it

#### Scenario: Web search
- **WHEN** a user searches for a published case on a topic
- **THEN** the draft lists the links the search returned

### Requirement: Admin review
Admins SHALL see the source and check status of a case, edit the whole case
as JSON with validation, publish it and delete it.

#### Scenario: Invalid JSON edit
- **WHEN** an admin saves a case with an unknown disclosure rule
- **THEN** the API answers 422 and names the field
