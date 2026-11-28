## ADDED Requirements

### Requirement: Independent copy of the interview app
The patient training project SHALL live in its own folder with its own git
repository and SHALL NOT change or depend on the interview-prep folder.

#### Scenario: Original untouched
- **WHEN** the copy is made
- **THEN** `git status` in interview-prep shows no new changes

#### Scenario: No secrets copied
- **WHEN** the new folder is searched for `.env` files and `node_modules`
- **THEN** only `.env.example` templates are found and no dependencies
