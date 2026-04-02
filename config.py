"""DBRE Inference Configuration (Production Ready)"""

from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    # API
    openai_api_key: str = Field(..., env="OPENAI_API_KEY")
    model_name: str = Field(default="llama-3.3-70b-versatile", env="MODEL_NAME")
    api_base_url: str = Field(default="https://api.groq.com/openai/v1", env="API_BASE_URL")

    # Environment Server
    env_server_url: str = Field(default="http://localhost:8000", env="ENV_SERVER_URL")

    # Inference Controls
    max_steps: int = Field(default=10, ge=1, le=50)
    temperature: float = Field(default=0.0, ge=0.0, le=1.0)
    timeout: int = 30
    max_retries: int = 3

# CRITICAL: Anti-loop + decision constraints
    easy_max_diagnostics: int = 1
    max_diagnostic_steps: int = 2
    repeat_action_penalty: float = -0.3

    # Task Mapping
    task_registry: dict[str, str] = {
        "1": "EASY",
        "2": "MEDIUM",
        "3": "HARD",
    }

    # Output
    results_dir: Path = Field(default_factory=lambda: Path("results"))

    class Config:
        env_file = ".env"
        case_sensitive = False

    @property
    def results_path(self) -> Path:
        self.results_dir.mkdir(exist_ok=True)
        return self.results_dir / "inference_results.json"