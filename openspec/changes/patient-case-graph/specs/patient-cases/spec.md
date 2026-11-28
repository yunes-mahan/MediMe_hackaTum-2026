## ADDED Requirements

### Requirement: Patient cases in the graph
The graph SHALL hold specialties, communication tasks with a weighted
checklist template, and patient cases with personality, spoken languages with
proficiency, a chart, facts with a disclosure rule, a solution and
case-specific checklist items. All seed cases MUST be fictional.

#### Scenario: Setup on an empty database
- **WHEN** the setup script runs on an empty database
- **THEN** 8 specialties, 7 communication tasks and the seed cases exist

#### Scenario: Edits survive a restart
- **WHEN** an admin changed a seed case and the setup script runs again with the same seed version
- **THEN** the change is kept

### Requirement: Students see the chart, never the solution
The case endpoints for students SHALL return the summary, task, patient
details, languages and chart, and MUST NOT return facts, the solution or the
checklist.

#### Scenario: Opening a case
- **WHEN** a student opens a case
- **THEN** the response contains the chart and no diagnosis, facts or checklist

### Requirement: Browse and pick cases
Students SHALL list published cases filtered by specialty and communication
task, and get a random published case for a filter.

#### Scenario: Random case
- **WHEN** a student asks for a random case in Notfall
- **THEN** the API returns the id of a published Notfall case, or 404 if there is none
