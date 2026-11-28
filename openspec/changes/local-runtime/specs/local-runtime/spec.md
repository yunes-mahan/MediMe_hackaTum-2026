## ADDED Requirements

### Requirement: Whole app runs locally with one command
`podman compose up --build` SHALL start Neo4j, the API and the web app on the
developer's machine, set up the database schema, and need no cloud account
other than an OpenAI API key for AI features.

#### Scenario: First start
- **WHEN** the developer copies `api/.env.example` to `api/.env`, sets a Neo4j password and runs `podman compose up --build`
- **THEN** Neo4j, the API (http://localhost:8001) and the web app (http://localhost:3000) start and the API reports ready

#### Scenario: Data survives a restart
- **WHEN** the containers are stopped and started again
- **THEN** the database content and uploaded files are still there

### Requirement: AI through the OpenAI API with configurable models
All AI calls SHALL use the OpenAI API with `OPENAI_API_KEY`. Every model the
app uses SHALL be a setting. The key MUST NOT be logged or sent to the browser.

#### Scenario: Live call token
- **WHEN** a signed-in user starts a live call
- **THEN** the browser receives a short-lived client secret and the WebRTC address, never the API key

#### Scenario: Placeholder key
- **WHEN** `OPENAI_API_KEY` is the placeholder
- **THEN** the API starts and AI features answer with an error message, while catalog, history and admin pages work

### Requirement: Files stored locally behind signed links
Uploaded images, recordings and videos SHALL be stored on a local volume.
The browser SHALL upload and play them only through links signed by the API
that are limited to one file, one direction (read or write) and a short time.

#### Scenario: Expired or altered link
- **WHEN** a link is used after it expired, or its name or signature is changed
- **THEN** the API answers 403 and serves or stores nothing

#### Scenario: Seeking in a video
- **WHEN** the browser asks for a byte range of a video
- **THEN** the API answers 206 with that range

### Requirement: Temporary development user
With `APP_ENV=development` and `DEV_USER=true` the API SHALL treat every
request as the development admin account, and the web app SHALL open without
a sign-in. With any other `APP_ENV`, the API MUST refuse to start while
`DEV_USER` is on.

#### Scenario: Development
- **WHEN** the app runs with the development user and the developer opens the web app
- **THEN** they see the app as an admin without signing in

#### Scenario: Not development
- **WHEN** `APP_ENV=production` and `DEV_USER=true`
- **THEN** the API does not start and the error says the development user is only allowed in development
