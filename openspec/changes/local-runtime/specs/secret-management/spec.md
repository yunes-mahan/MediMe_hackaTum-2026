## REMOVED Requirements

### Requirement: Secrets come from Key Vault when configured
**Reason**: The app runs only locally; there is no Key Vault.
**Migration**: Put `NEO4J_PASSWORD`, `OPENAI_API_KEY` and `FILE_LINK_SECRET` in `api/.env`.

### Requirement: Clear failure instead of a half-working API
**Reason**: Its scenarios are about Key Vault sign-in; replaced by "Clear failure on a missing secret".
**Migration**: None.

### Requirement: Least-privilege access by role
**Reason**: No Key Vault, no vault roles.
**Migration**: None.

### Requirement: Secret values stay out of code, state and logs
**Reason**: Its scenario is about Terraform; replaced by "Secrets only in the local env file".
**Migration**: None.

## ADDED Requirements

### Requirement: Clear failure on a missing secret
If a required secret (`NEO4J_PASSWORD`, `FILE_LINK_SECRET`) is missing, the
API MUST refuse to start with an error that names the setting and MUST NOT
include any secret value.

#### Scenario: Missing secret
- **WHEN** `api/.env` has no `NEO4J_PASSWORD`
- **THEN** the API does not start and the error names `NEO4J_PASSWORD`

### Requirement: Secrets only in the local env file
Secret values MUST NOT appear in git, container images or application logs.
They SHALL live only in `api/.env`, which git ignores; `api/.env.example`
holds placeholders only.

#### Scenario: Checking the repository
- **WHEN** the developer searches the committed files for the API key
- **THEN** only the placeholder `sk-PLACEHOLDER` is found
