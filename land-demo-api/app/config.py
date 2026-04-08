from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    coordination_url: str = "http://127.0.0.1:8090"
    # Prefer 127.0.0.1 over localhost on macOS so probes hit IPv4 (Docker publishes :8100/:8104 on IPv4).
    registry_url: str = "http://127.0.0.1:8104"
    idgen_url: str = "http://127.0.0.1:8100"

    coordination_tenant: str = "coordination"
    landdemo_tenant: str = "landdemo"
    auth_token: str = "dev-local"
    client_id: str = "land-demo-api"

    demo_db_path: str = "./data/land_demo.db"
