## ADDED Requirements

### Requirement: Only patient training in the interface
The menu and admin area SHALL offer only the patient training features
(patients, tips, reviews, patient admin, videos, accounts, activity,
maintenance). Paths of the interview app MUST redirect to the patients page
or the patient admin.

#### Scenario: Old interview link
- **WHEN** someone opens /interview
- **THEN** they land on /cases

### Requirement: Keep time on the account page
Users SHALL set how long their conversations are kept (30 days, 90 days or
until deleted) on their account page.

#### Scenario: Changing the keep time
- **WHEN** a student chooses 90 days
- **THEN** their conversations are kept 90 days from each conversation's date
