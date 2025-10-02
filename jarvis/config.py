"""Configuration management for JARVIS system."""

from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, SecretStr


class Settings(BaseSettings):
    """JARVIS system configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # API Keys
    google_api_key: Optional[SecretStr] = Field(None, description="Gemini API key")
    anthropic_api_key: Optional[SecretStr] = Field(None, description="Claude API key")
    github_token: Optional[SecretStr] = Field(None, description="GitHub personal access token")
    openai_api_key: Optional[SecretStr] = Field(None, description="OpenAI API key (optional)")

    # Model Configuration
    gemini_model: str = Field("gemini-2.0-flash-exp", description="Gemini model to use")
    claude_model: str = Field("claude-3-5-sonnet-20241022", description="Claude model to use")
    ollama_model: str = Field("deepseek-coder-v2:16b", description="Ollama model for backup")

    # Service URLs
    ollama_host: str = Field("http://localhost:11434", description="Ollama server URL")
    redis_url: str = Field("redis://localhost:6379/0", description="Redis URL for task queue")

    # GitHub Configuration
    github_repo: str = Field("jackoatmonlinq/JARVIS", description="GitHub repository")

    # Email Configuration
    smtp_server: str = Field("smtp.gmail.com", description="SMTP server")
    smtp_port: int = Field(587, description="SMTP port")
    email_address: Optional[str] = Field(None, description="Email address for notifications")
    email_password: Optional[SecretStr] = Field(None, description="Email password")

    # ChromaDB Configuration
    chroma_persist_directory: str = Field("./data/chroma", description="ChromaDB storage path")
    chroma_collection_name: str = Field("jarvis_codebase", description="Collection name")

    # System Configuration
    log_level: str = Field("INFO", description="Logging level")
    max_concurrent_tasks: int = Field(5, description="Maximum concurrent tasks")
    embedding_update_interval: int = Field(3600, description="Embedding update interval (seconds)")
    memory_retention_days: int = Field(90, description="Days to retain memory")

    # Feature Flags
    enable_auto_pr_review: bool = Field(True, description="Enable automatic PR reviews")
    enable_web_scraping: bool = Field(True, description="Enable web scraping")
    enable_browser_automation: bool = Field(True, description="Enable browser automation")
    enable_email_notifications: bool = Field(True, description="Enable email notifications")
    enable_voice_input: bool = Field(False, description="Enable voice input")

    # Rate Limiting
    gemini_requests_per_minute: int = Field(1500, description="Gemini API rate limit")
    claude_requests_per_minute: int = Field(50, description="Claude API rate limit")

    def get_secret_value(self, field: Optional[SecretStr]) -> Optional[str]:
        """Safely get secret value."""
        return field.get_secret_value() if field else None


# Global settings instance
settings = Settings()
