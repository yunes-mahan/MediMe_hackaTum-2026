## ADDED Requirements

### Requirement: Appointment slip and records
The case page SHALL show the appointment slip for every patient and, for a
returning patient, the earlier records with their scans.

#### Scenario: Returning patient
- **WHEN** a student opens David Okafor
- **THEN** they see "Returning patient", the reason given at booking and three earlier records, two with a scan

### Requirement: Admin manages case media
An admin with Edit patients SHALL add, replace, rename and delete a case's images, scans and sounds.

#### Scenario: Wrong file type
- **WHEN** an admin uploads an HTML file named tongue.png
- **THEN** the upload is refused with "This is not a supported image"
