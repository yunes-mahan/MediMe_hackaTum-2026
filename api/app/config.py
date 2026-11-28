"""Application configuration loaded from environment variables, with secrets from Azure Key Vault."""
from functools import lru_cache
from typing import Literal

from azure.core.exceptions import ClientAuthenticationError, HttpResponseError, ResourceNotFoundError
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Key Vault secret name -> (settings field, required). Key Vault names allow
# only letters, digits and dashes. Values are never logged or put in errors.
KEY_VAULT_SECRETS: dict[str, tuple[str, bool]] = {
    "neo4j-password": ("neo4j_password", True),
}


class Settings(BaseSettings):
    """Typed settings read from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Neo4j
    neo4j_uri: str = Field(default="neo4j://127.0.0.1:7687")
    neo4j_user: str = Field(default="neo4j")
    neo4j_password: str
    neo4j_database: str = Field(default="neo4j")

    # Set = secrets are read from this Key Vault (see docs/secrets.md); empty = from env / .env.
    key_vault_url: str = Field(default="")

    # App
    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")

    # CORS
    cors_origins_raw: str = Field(default="", alias="CORS_ORIGINS")

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]

    # Azure OpenAI
    azure_openai_endpoint: str
    azure_openai_api_version: str = Field(default="2024-10-21")
    azure_openai_feedback_deployment: str
    # Whole-interview grading; empty = use azure_openai_feedback_deployment.
    azure_openai_interview_feedback_deployment: str = Field(default="")
    # Set ("low" | "medium" | "high") when the grading deployment is a reasoning
    # model; empty = classic chat model (uses temperature instead).
    azure_openai_interview_feedback_reasoning_effort: Literal["", "low", "medium", "high"] = Field(
        default=""
    )
    azure_openai_realtime_deployment: str
    # How fast the interviewer talks (1.0 = model default). Interviews in IT tend to be brisk.
    azure_openai_realtime_speed: float = Field(default=1.1, ge=0.25, le=1.5)
    # Speech-to-text model used inside the realtime session to transcribe the candidate
    azure_openai_transcription_model: str = Field(default="gpt-4o-transcribe")
    # Web research for questions (Responses API + built-in web_search tool);
    # empty = use the interview feedback deployment (a reasoning model).
    azure_openai_research_deployment: str = Field(default="")
    azure_openai_research_reasoning_effort: Literal["low", "medium", "high"] = Field(default="medium")
    # Duplicate detection (text-embedding-3-large).
    azure_openai_embedding_deployment: str = Field(default="text-embedding-3-large")
    # Small helper tasks (duplicate judge, labels, image descriptions); empty = use azure_openai_feedback_deployment.
    azure_openai_extraction_deployment: str = Field(default="")
    # Contributions: questions, roles and Good to know from notes and files. Memory
    # notes need a reasoning model to separate questions from advice; empty = use
    # azure_openai_extraction_deployment / the feedback deployment.
    azure_openai_notes_extraction_deployment: str = Field(default="")
    # Set ("low" | "medium" | "high") when that deployment is a reasoning model.
    azure_openai_notes_extraction_reasoning_effort: Literal["", "low", "medium", "high"] = Field(default="")
    # Question images (private Azure Blob Storage, Entra ID auth).
    assets_blob_endpoint: str = Field(default="")
    assets_container: str = Field(default="question-images")
    # Interview recordings (opt-in per interview), same storage account.
    recordings_container: str = Field(default="interview-recordings")
    # Interview tip videos (general and per company), uploaded by admins.
    guide_videos_container: str = Field(default="guide-videos")
    azure_openai_api_key: str = Field(default="")

    # Sign-in: Entra External ID tenant (see docs/auth-setup.md). None of these are secrets.
    auth_tenant_id: str = Field(default="")
    auth_tenant_subdomain: str = Field(default="", description="<name> of <name>.ciamlogin.com")
    auth_api_client_id: str = Field(default="", description="Tokens must be issued for this API")
    auth_web_client_id: str = Field(default="", description="Invitation links open sign-in for this app")
    # Where sign-in returns to; also the address in invitation emails.
    app_base_url: str = Field(default="http://localhost:3000")
    # Account management through Microsoft Graph, as the API's app registration.
    # Signs in with this Key Vault certificate; its key never leaves the vault
    # (docs/secrets.md). Old GRAPH_AUTH / GRAPH_CLIENT_SECRET entries are ignored.
    graph_cert_name: str = Field(default="graph-api-cert")
    # Client ID of the user-assigned managed identity in Azure (also read by DefaultAzureCredential).
    azure_client_id: str = Field(default="")
    # Invitation emails (Azure Communication Services; Terraform outputs).
    acs_endpoint: str = Field(default="")
    email_sender: str = Field(default="")

    def missing_auth_settings(self) -> list[str]:
        """Sign-in settings the API cannot run without (every request needs a sign-in)."""
        required = {
            "AUTH_TENANT_ID": self.auth_tenant_id,
            "AUTH_TENANT_SUBDOMAIN": self.auth_tenant_subdomain,
            "AUTH_API_CLIENT_ID": self.auth_api_client_id,
        }
        return [name for name, value in required.items() if not value]


class _VaultLocation(BaseSettings):
    """What the Key Vault loader needs, read before the full settings (which need the secrets)."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    key_vault_url: str = ""


def secrets_from_key_vault(vault_url: str) -> dict[str, str]:
    """Read the known secrets with the environment's Entra ID identity
    (az login locally, managed identity in Azure). Raises RuntimeError with the
    vault and secret name, never a value, so the API refuses to start."""
    credential = DefaultAzureCredential()
    client = SecretClient(vault_url, credential)
    values: dict[str, str] = {}
    name = ""
    try:
        for name, (field, required) in KEY_VAULT_SECRETS.items():
            try:
                values[field] = client.get_secret(name).value or ""
            except ResourceNotFoundError:
                if required:
                    raise RuntimeError(f"Key Vault {vault_url} has no secret '{name}' (see docs/secrets.md)") from None
    except ClientAuthenticationError as err:
        raise RuntimeError(
            f"Could not sign in to Key Vault {vault_url}: run `az login` locally, "
            "or check the app's managed identity in Azure"
        ) from err
    except HttpResponseError as err:
        raise RuntimeError(
            f"Key Vault {vault_url} refused secret '{name}' (HTTP {err.status_code}): "
            "check the 'Key Vault Secrets User' role (role changes can take a few minutes)"
        ) from err
    finally:
        client.close()
        credential.close()
    return values


@lru_cache
def get_settings() -> Settings:
    """Return the Settings singleton (cached: .env and Key Vault are read once).
    Key Vault values take precedence over env / .env."""
    location = _VaultLocation()
    return Settings(**(secrets_from_key_vault(location.key_vault_url) if location.key_vault_url else {}))
