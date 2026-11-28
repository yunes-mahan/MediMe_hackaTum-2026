## ADDED Requirements

### Requirement: Structured patient editing
An admin with Edit patients SHALL add, change, delete and reorder a patient's
documents, records, facts, checklist items and practice moments, and add,
replace or remove a record's scan, without editing JSON.

#### Scenario: Deleting a record with a scan
- **WHEN** an admin deletes a record that has a scan and saves
- **THEN** the record, its scan entry and its file are gone

### Requirement: OpenAI key in Manage
An admin with Maintenance SHALL set the OpenAI key in the app; it SHALL be
tested before saving and never returned in full.

#### Scenario: Wrong key
- **WHEN** an admin saves a key OpenAI does not accept
- **THEN** the answer is "OpenAI did not accept this key." and nothing is stored
