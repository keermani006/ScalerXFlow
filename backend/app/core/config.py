"""
app/core/config.py — Application configuration via pydantic-settings.
Reads from environment variables and optional .env file.
"""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# Always resolve .env relative to this file's parent directory (backend/)
_ENV_FILE = Path(__file__).parent.parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---- LLM ----------------------------------------------------------------
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"

    # ---- Search -------------------------------------------------------------
    tavily_api_key: str = ""

    # ---- Supabase (optional) ------------------------------------------------
    supabase_url: str = ""
    supabase_key: str = ""
    supabase_jwt_secret: str = ""

    # ---- Demo Mode (server-side only; never expose to frontend) --------------
    demo_mode_enabled: bool = True
    demo_user_email: str = ""
    demo_user_password: str = ""
    demo_rate_limit_per_minute: int = 20
    demo_seed_enabled: bool = True

    # ---- Application --------------------------------------------------------
    log_level: str = "INFO"
    environment: str = "development"
    cors_origins: str = ""

    # HTTP fetcher settings
    http_connect_timeout: float = 8.0
    http_read_timeout: float = 20.0

    # Tavily
    tavily_max_results: int = 5
    tavily_search_depth: str = "basic"
    tavily_timeout: int = 30

    # LLM generation
    llm_max_tokens_text: int = 1800
    llm_max_tokens_answer: int = 1800
    llm_max_tokens_json: int = 1000
    llm_json_retries: int = 2
    llm_rate_limit_retries: int = 2

    # Token-budget management (Groq 8,000 TPM ceiling)
    groq_tpm_limit: int = 8000
    groq_prompt_budget_understand: int = 1600
    groq_prompt_budget_answer: int = 3800
    groq_prompt_budget_batch: int = 2400
    max_selected_sources: int = 4
    max_source_chars: int = 1800

    # Conversation
    max_history_turns: int = 12  # messages kept in context (not pairs)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
