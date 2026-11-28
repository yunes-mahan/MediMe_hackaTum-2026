## ADDED Requirements

### Requirement: Patient portraits
Every seed patient SHALL show an illustrated portrait on the patient list, the
case page, the call screen and the home page; a patient without a portrait
SHALL show initials.

#### Scenario: New draft without a portrait
- **WHEN** an admin publishes a patient added from text
- **THEN** its card shows the patient's initials on a coloured circle

### Requirement: Readable theme
The app SHALL use a sans-serif font and the clinical colour theme on every page.

#### Scenario: Container without internet
- **WHEN** the web image is built and run offline
- **THEN** pages render in the system sans-serif font
