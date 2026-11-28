# secret-management Specification

## Purpose

Keeps the API's secrets in Azure Key Vault, loaded with an Entra ID identity at startup, and out of code, images, Terraform state, logs and local files.

## Requirements

### Requirement: Secrets come from Key Vault when configured
When `KEY_VAULT_URL` is set, the API SHALL read the database password and the Graph client secret from that Key Vault at startup, signed in with the environment's Entra ID identity (the developer's Azure CLI sign-in locally, a managed identity in Azure). Values from Key Vault SHALL take precedence over environment variables and `.env`. When `KEY_VAULT_URL` is not set, the API SHALL read them from environment variables and `.env` as before.

#### Scenario: Local start with Key Vault
- **WHEN** `KEY_VAULT_URL` is set, the developer is signed in with `az login` and `api/.env` contains no database password
- **THEN** the API starts and connects to the database

#### Scenario: Tests offline
- **WHEN** the tests run without `KEY_VAULT_URL`
- **THEN** no call to Key Vault is made

### Requirement: Clear failure instead of a half-working API
If Key Vault is configured but cannot be reached, access is denied, or the required database password secret is missing, the API MUST refuse to start with an error that names the vault and the secret or the reason, and MUST NOT include any secret value. A missing optional Graph secret SHALL NOT stop the start.

#### Scenario: Not signed in
- **WHEN** `KEY_VAULT_URL` is set and no Azure sign-in is available
- **THEN** the API does not start and the error says it could not sign in to the vault

#### Scenario: Missing secret
- **WHEN** the vault has no `neo4j-password` secret
- **THEN** the API does not start and the error names `neo4j-password`

### Requirement: Least-privilege access by role
The vault MUST use role-based access. Only the developer SHALL be able to set secrets; the API's runtime identity SHALL only be able to read them. Access keys or access policies MUST NOT be used.

#### Scenario: Reading without a role
- **WHEN** an identity without a Key Vault role asks for a secret
- **THEN** Key Vault denies it and the API does not start

### Requirement: Secret values stay out of code, state and logs
Secret values MUST NOT appear in git, Terraform files or Terraform state, container images, or application logs. They SHALL be set directly in Key Vault by the developer. Deleted secrets SHALL be recoverable for a retention period.

#### Scenario: Terraform apply
- **WHEN** the infrastructure is applied
- **THEN** the vault and roles exist, and the Terraform state contains no secret value
