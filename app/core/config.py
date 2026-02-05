from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql://postgres:postgres@localhost:5432/hrms"
    jwt_secret: str = "replace_me"
    jwt_algorithm: str = "HS256"
    s3_endpoint_url: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_bucket: str | None = None
    enable_ai: bool = False

    # MongoDB settings
    mongo_uri: str | None = None
    mongo_db_name: str = "hrms_db"

    # OpenAI settings
    openai_api_key: str | None = None
    openai_model: str = "gpt-4"

    class Config:
        env_file = ".env"


settings = Settings()
