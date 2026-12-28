from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Server settings. Override with GAME_* environment variables, e.g. GAME_PORT=9000."""

    model_config = SettingsConfigDict(env_prefix="GAME_")

    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True
    DATABASE: str = "data/game.db"  # the file with everyone's accounts and characters

    # Files that make the connection secret (wss instead of ws). Without them, passwords can be read on the way,
    # which is fine only at home.
    CERTIFICATE: str | None = None
    CERTIFICATE_KEY: str | None = None


settings = Settings()
