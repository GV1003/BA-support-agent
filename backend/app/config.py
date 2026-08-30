from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    groq_api_key: str = "grok_api_key"
    grok_model: str = "openai/gpt-oss-120b"

    database_path: str = "backend/data/ba_support.db"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    rag_top_k: int = 5
    rag_min_score: float = 0.40

    github_token: str = "github_token"
    github_owner: str = "Sakthiyeager"
    github_repo: str = "Project"

    l2_agent_min_score: float = 0.34
    l2_capability_min_score: float = 0.30
    l2_max_agents_per_cycle: int = 3
    l2_max_cycles: int = 2
    l2_memory_min_score: float = 0.70
    l2_min_evidence: int = 1

    ba_app_health_url: str = "http://localhost:8000/health"
    ba_api_health_url: str = "http://localhost:8000/health"
    ba_log_path: str = "backend/data/sample_app.log"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()