from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "sqlite:///./transitfind.db"
    CHROMA_DB_PATH: str = "./chroma_data"
    UPLOAD_DIR: str = "./uploads"
    FRONTEND_DIR: str = "../transitfind-frontend"
    JWT_SECRET_KEY: str = "transitfind_super_secret_jwt_key_change_in_prod_2026"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"


settings = Settings()
