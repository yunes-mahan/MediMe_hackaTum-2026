## ADDED Requirements

### Requirement: Patient knows their past
The patient prompt SHALL contain the patient's earlier visits in plain words, and SHALL NOT contain results of this visit.

#### Scenario: Earlier visit
- **WHEN** a student asks Mehmet Yilmaz about earlier hospital visits
- **THEN** he can tell about the kidney stone in 2023 in his own words, following his disclosure rules

#### Scenario: Results stay hidden
- **WHEN** a call with Thomas Brandt is running
- **THEN** neither the patient prompt nor the student's file contain the CT or lab results of this visit

### Requirement: Results after the call
The student SHALL see the results of this visit in the patient file only after the call has ended.

#### Scenario: After the call
- **WHEN** a call with Thomas Brandt has ended
- **THEN** the after-call view shows "Results of this visit" with 18 documents

### Requirement: Memory is not shown to students
What the patient remembers SHALL only be used for the patient prompt and the admin editor.

#### Scenario: Student file
- **WHEN** a student opens Brandt's file
- **THEN** no record contains the patient's memory text

### Requirement: MediMe brand
The app SHALL be named MediMe with the logo from the brand image and the brand image on the home page.

#### Scenario: Header and home
- **WHEN** a student opens the home page
- **THEN** the header shows the MediMe mark and name, and the brand image is the banner
