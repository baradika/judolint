"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    database_url: str = "sqlite:///./data/judolint.db"

    # Directory roots for generated artifacts.
    evidence_dir: str = "./evidence"
    output_dir: str = "./output"

    # Optional bearer token protecting mutating endpoints. Empty disables auth.
    api_auth_token: str = ""

    # Comma separated list of allowed CORS origins. "*" allows all.
    cors_origins: str = "*"

    # Discovery providers.
    tavily_api_key: str = ""
    tavily_search_depth: str = "basic"
    tavily_max_results: int = 10
    searxng_base_url: str = ""
    discovery_default_max_results: int = 10

    # Token Harbor / DeepSeek.
    tokenharbor_base_url: str = "https://tokenharbor.ai/v1"
    tokenharbor_api_key: str = ""
    tokenharbor_model: str = ""
    allowance_refresh_seconds: int = 60
    ai_concurrency: int = 1
    ai_max_output_tokens: int = 450
    ai_content_char_limit: int = 6000
    ai_min_rule_score: float = 3.0
    ai_request_timeout: int = 60
    ai_max_retries: int = 3

    # Obscura browser rendering.
    obscura_binary: str = "obscura"
    obscura_cdp_url: str = "ws://127.0.0.1:9222"
    obscura_cdp_token: str = ""
    render_enabled: bool = True
    render_timeout: int = 25

    # Scraper limits.
    max_pages_per_domain: int = 5
    max_crawl_depth: int = 1
    crawl_concurrency: int = 2
    request_timeout: int = 15
    request_delay: float = 2.0
    max_response_bytes: int = 2_000_000
    max_redirects: int = 5

    # SSRF protection. Keep false in every deployment that faces a network.
    allow_private_network: bool = False

    # Background worker.
    worker_enabled: bool = True
    worker_poll_seconds: float = 1.0
    recover_interrupted_jobs: bool = True
    discovery_concurrency: int = 2

    log_level: str = "INFO"

    @property
    def cors_origin_list(self) -> list[str]:
        raw = self.cors_origins.strip()
        if not raw or raw == "*":
            return ["*"]
        return [origin.strip() for origin in raw.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reload_settings() -> Settings:
    get_settings.cache_clear()
    return get_settings()
