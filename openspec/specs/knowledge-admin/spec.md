# knowledge-admin Specification

## Purpose

Lets admins see the question bank as a whole, find what is wrong in it and correct or remove it, so the knowledge colleagues contribute stays accurate.

## Requirements

### Requirement: Only admins can use the knowledge dashboard
Every knowledge dashboard view and action SHALL be available to admins only; other signed-in users MUST get no data and no changes.

#### Scenario: Normal user
- **WHEN** a user with role "user" opens the knowledge dashboard or calls one of its endpoints
- **THEN** they see "admins only" and the API answers 403

### Requirement: Overview with totals
The dashboard SHALL show totals of industries, companies, roles, interviewers and questions, and questions broken down by source (real interview, contributed, web) and by type.

#### Scenario: Opening the overview
- **WHEN** an admin opens the dashboard
- **THEN** the totals match the question bank, e.g. 40 questions of which 11 from real interviews

### Requirement: Questions can be filtered and searched
The question list SHALL support filters by industry, company, role, type, source, "has image", "has code" and a case-insensitive text search over question text and follow-ups, in any combination, showing 50 questions per page with the total count.

#### Scenario: Combining filters
- **WHEN** an admin filters company "Airbus", type "technical" and "has image"
- **THEN** only Airbus technical questions with an image are listed, with the number found

#### Scenario: Text search
- **WHEN** an admin searches "global maximum"
- **THEN** questions whose text or follow-ups contain it are listed, regardless of upper or lower case

### Requirement: Lists of companies, roles and interviewers with counts
The dashboard SHALL list companies (with industry and number of roles and questions), roles (with company, number of questions and interviewers) and interviewers (with company and number of questions they asked).

#### Scenario: Finding an empty role
- **WHEN** an admin looks at the roles list
- **THEN** a role without questions shows 0 questions

### Requirement: Admins can correct entries
An admin SHALL be able to edit a question (text, type, difficulty, follow-ups, borrow scope), a company (name, industry, website, headquarters), a role (title, seniority, description) and an interviewer (name, title). The same validation rules as when contributing apply. A changed question text MUST update its duplicate fingerprint. A company name MUST stay unique.

#### Scenario: Fixing a misread question
- **WHEN** an admin corrects the text and type of a question
- **THEN** the question shows the new text everywhere, and duplicate detection compares against the new text

#### Scenario: Company name taken
- **WHEN** an admin renames a company to the name of another existing company
- **THEN** the change is refused with a message and nothing changes

### Requirement: Admins can delete entries safely
An admin SHALL be able to delete a question (with its reports) and an interviewer (questions stay, only the link to that person is removed), after confirming. Companies and roles SHALL only be deletable when they have no roles or questions left; otherwise the deletion MUST be refused with the reason.

#### Scenario: Deleting a wrong interviewer
- **WHEN** an admin deletes an interviewer who was really the candidate
- **THEN** the interviewer is gone, and the questions they were linked to remain without that link

#### Scenario: Deleting a role that still has questions
- **WHEN** an admin tries to delete a role with 12 questions
- **THEN** it is refused with "This role still has 12 questions"

### Requirement: Changes record who made them
Every edit SHALL record the admin's account and the time on the changed entry, and every deletion SHALL be written to the server log with the admin's account and what was deleted.

#### Scenario: Edited question
- **WHEN** an admin edits a question
- **THEN** the question records that admin and the time of the change

### Requirement: Graph picture of an industry or company
The dashboard SHALL show an interactive network picture of one chosen industry or company: its companies, roles, questions and interviewers and their connections, coloured by kind. The picture MUST show at most 300 nodes and say when it is cut off. Clicking a node SHALL show its details with a link to edit it.

#### Scenario: Exploring a company
- **WHEN** an admin chooses "Airbus" in the graph view
- **THEN** Airbus, its roles, their questions and the interviewers who asked them appear connected, and clicking a question shows its text and type

#### Scenario: Too much to show
- **WHEN** the chosen industry has more than 300 entries
- **THEN** the picture shows the first 300 and says it is limited, suggesting a single company instead
