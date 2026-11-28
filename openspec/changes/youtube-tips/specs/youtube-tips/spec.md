## ADDED Requirements

### Requirement: YouTube tip videos
An admin with Add videos SHALL add a tip video by YouTube link; it SHALL play
in the privacy-enhanced embed only after Play.

#### Scenario: Not a YouTube link
- **WHEN** an admin adds https://vimeo.com/1
- **THEN** the API answers "This is not a YouTube video link."

### Requirement: Start here video
The home page SHALL show the video an admin chose, or the newest one.

#### Scenario: Featuring another video
- **WHEN** an admin shows another video on the home page
- **THEN** it replaces the previous one, and students who closed the old one see the new one
