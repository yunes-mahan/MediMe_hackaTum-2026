# app-containers Specification

## Purpose

Packages the API and the web app as container images that behave like the local development setup, keep secrets out of the images, and run without administrator rights.

## Requirements

### Requirement: One image per app
The API and the web app SHALL each be built as their own container image from a file in the repository. The API image SHALL serve on port 8000 and the web image on port 3000, with the same features as the local development setup.

#### Scenario: Both images build
- **WHEN** the developer builds both images from a clean checkout
- **THEN** both builds succeed using only the lock files' dependency versions

### Requirement: Images run without administrator rights
Both images MUST run their app as a non-root user. The app files MUST NOT be writable by that user unless the app needs to write them.

#### Scenario: Checking the user
- **WHEN** the developer asks a running container which user it runs as
- **THEN** the answer is not root

### Requirement: No secrets in images
Images MUST NOT contain `.env` files, secret values, the developer's Azure sign-in, Terraform files or state, or local dependency folders. Secrets SHALL be read at runtime from Key Vault as today.

#### Scenario: Inspecting an image
- **WHEN** the developer lists the files and settings of a built image
- **THEN** there is no `.env`, no Azure CLI token cache and no secret value

### Requirement: Local run of both apps with one command
A single compose file SHALL start both apps locally with Podman (`podman compose up`) and with Docker (`docker compose up`). Locally, the API container SHALL use the developer's Azure sign-in so Key Vault, Azure OpenAI, Storage and email work as without containers. The image intended for Azure MUST NOT depend on that sign-in.

#### Scenario: Full local test
- **WHEN** the developer runs both containers and opens the web app on localhost
- **THEN** sign-in, Practice, a live interview with report, History with a recording, Progress, Feedback and an invitation email work as without containers

#### Scenario: Not signed in
- **WHEN** the developer's Azure sign-in has expired
- **THEN** the API container does not start and its log says to sign in again

### Requirement: Web settings fixed per environment
The web image SHALL contain the API address and sign-in IDs of exactly one environment, given when it is built. Building for another environment SHALL NOT require code changes.

#### Scenario: Local build
- **WHEN** the web image is built with the local settings
- **THEN** the app in the browser calls `http://localhost:8000` and signs in with the configured tenant
