"""Application configuration, read from environment variables and api/.env."""
from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Shown in .env.example; the API starts with it, AI calls fail until a real key is set.
OPENAI_KEY_PLACEHOLDER = "sk-PLACEHOLDER"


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

    # App
    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")

    # CORS
    cors_origins_raw: str = Field(default="", alias="CORS_ORIGINS")

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]

    # Sign-in: signs the session cookie (secret, 32+ characters).
    auth_secret: str = Field(..., min_length=32)
    # True when the app is served over HTTPS (cookie only sent over HTTPS then).
    cookie_secure: bool = Field(default=False)
    # False = only admins add accounts.
    registration_open: bool = Field(default=True)

    # OpenAI (secret: OPENAI_API_KEY; a key set under Manage → AI key wins, see services/ai_key.py).
    # Every model is a setting.
    openai_api_key: str = Field(default="")
    # Empty = https://api.openai.com/v1 (set only for a proxy).
    openai_base_url: str = Field(default="")
    # Short feedback (Practice answers) and the fallback for the models below.
    openai_model_feedback: str = Field(default="gpt-4o-mini")
    # Whole-call grading; empty = openai_model_feedback.
    openai_model_session_feedback: str = Field(default="")
    # Set ("low" | "medium" | "high") when that model is a reasoning model; empty = classic chat model.
    openai_session_feedback_reasoning_effort: Literal["", "low", "medium", "high"] = Field(default="")
    # Live voice call (the patient's voice and speed are set per case).
    openai_model_realtime: str = Field(default="gpt-realtime")
    # Body language of 3D avatars (mood, gesture, face per answer); empty = openai_model_feedback. Fast, small.
    openai_model_body_language: str = Field(default="")
    # Speech-to-text in the live call and in Practice dictation.
    openai_model_transcription: str = Field(default="gpt-4o-transcribe")
    # Web search for published cases (Responses API with web_search); empty = session feedback model.
    openai_model_research: str = Field(default="")
    # Turning notes, files and web material into a draft patient; empty = openai_model_feedback.
    openai_model_notes_extraction: str = Field(default="")
    openai_notes_extraction_reasoning_effort: Literal["", "low", "medium", "high"] = Field(default="")

    # Local files (tip videos and their preview images), served through signed links.
    files_dir: str = Field(default="data/files")
    # Signs the file links (secret). Any long random string.
    file_link_secret: str = Field(..., min_length=32)
    # Where the browser reaches this API (file links point here).
    api_public_url: str = Field(default="http://localhost:8001")

    app_base_url: str = Field(default="http://localhost:3000")


@lru_cache
def get_settings() -> Settings:
    """Return the Settings singleton (cached: .env is read once)."""
    return Settings()
