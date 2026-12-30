from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from the repo-local `.env` file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="MAKTABKHOONE_",
        extra="ignore",
    )

    email: str = ""
    password: str = ""

    out_dir: Path = Path("downloads")
    state_dir: Path = Path(".maktabkhoone")
    frontend_dist: Path = Path("frontend/dist")

    database_url: str = "postgresql+asyncpg://maktabkhoone:maktabkhoone@127.0.0.1:5434/maktabkhoone"

    host: str = "127.0.0.1"
    port: int = 8000

    request_timeout: float = 30.0
    max_connections: int = 32

    @property
    def session_file(self) -> Path:
        return self.state_dir / "session.json"

    @property
    def parts_dir(self) -> Path:
        return self.state_dir / "parts"
