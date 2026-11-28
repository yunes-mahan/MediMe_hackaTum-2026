## ADDED Requirements

### Requirement: 3D avatar in the call
A case with an avatar SHALL be shown as a talking 3D person in the call, with the portrait as fallback.

#### Scenario: Brandt talks
- **WHEN** a student joins a call with Thomas Brandt
- **THEN** his 3D avatar is shown and its mouth moves with his voice

#### Scenario: No WebGL
- **WHEN** the avatar cannot be shown
- **THEN** the call shows his portrait and works as before

### Requirement: Body language from what is said
The avatar's mood, gesture and facial reaction SHALL be chosen per answer from the patient's words, without
delaying the answer.

#### Scenario: Lecture
- **WHEN** the student lectures Brandt about smoking
- **THEN** he looks irritated (for example angry mood, frown, hand up) while answering
