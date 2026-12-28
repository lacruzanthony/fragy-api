from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "Perfume Recognition API"
    API_V1_STR: str = "/api/v1"
    
    SUPABASE_URL: str = ""
    SUPABASE_KEY: str = ""
    
    AI_PROVIDER: str = "openrouter" 
    AI_API_KEY: str = ""
    OPENROUTER_API_KEY: str = ""
    # Con AI_PROVIDER=reconocedor: dónde escucha el reconocedor propio.
    RECONOCEDOR_URL: str = "http://127.0.0.1:8001"

    model_config = SettingsConfigDict(
        env_file=".env", case_sensitive=True
    )

settings = Settings()