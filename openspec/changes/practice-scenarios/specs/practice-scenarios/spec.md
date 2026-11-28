## ADDED Requirements

### Requirement: Practice scenarios per case
Each published case SHALL offer practice scenarios with a situation and what
the patient says. Students MUST NOT receive the expected points or pitfalls
before answering.

#### Scenario: Listing scenarios
- **WHEN** a student opens a case
- **THEN** they see its scenarios with situation and patient line only

### Requirement: Feedback on a practice answer
A student SHALL answer a scenario in writing or by voice and get a rating from
1 to 5, the good points met and missed, pitfalls hit, a comment and an example
of a better response, in the case language.

#### Scenario: Unknown scenario
- **WHEN** a student answers a scenario that does not exist
- **THEN** the API answers 404
