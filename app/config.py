from pydantic_settings import BaseSettings, SettingsConfigDict


class EnvLoader(BaseSettings):
    """Load environment variables from .env file."""
    
    DATABASE_URL: str
    
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )
    

get_env = EnvLoader()

