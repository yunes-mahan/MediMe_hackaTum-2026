## REMOVED Requirements

### Requirement: Local run of both apps with one command
**Reason**: Depended on the developer's Azure sign-in; replaced by "Local run of all containers with one command".
**Migration**: `podman compose up --build`, see docs/containers.md.

## ADDED Requirements

### Requirement: Local run of all containers with one command
A single compose file SHALL start Neo4j, the API and the web app locally with
Podman (`podman compose up`). The API SHALL be reachable on host port 8001 and
the web app on 3000. No cloud sign-in SHALL be needed.

#### Scenario: Full local test
- **WHEN** the developer runs the containers and opens the web app on localhost
- **THEN** the catalog, Practice, History, Progress and admin pages load as the development user

## MODIFIED Requirements

### Requirement: One image per app
The API and the web app SHALL each be built as their own container image from
a file in the repository. The API image SHALL serve on port 8000 inside the
container and the web image on port 3000.

#### Scenario: Both images build
- **WHEN** the developer builds both images from a clean checkout
- **THEN** both builds succeed using only the lock files' dependency versions

### Requirement: No secrets in images
Images MUST NOT contain `.env` files, secret values or local dependency
folders. Secrets SHALL be passed at runtime from `api/.env`.

#### Scenario: Inspecting an image
- **WHEN** the developer lists the files and settings of a built image
- **THEN** there is no `.env` and no secret value

### Requirement: Web settings fixed per environment
The web image SHALL contain the API address and the development-user flag
given when it is built. Building with other values SHALL NOT require code
changes.

#### Scenario: Local build
- **WHEN** the web image is built with the local settings
- **THEN** the app in the browser calls `http://localhost:8001`
