import os

# The database of compose.yaml. The password is not a secret: the port is open to this computer only.
LOCAL_DATABASE_URL = "postgresql+asyncpg://suro:suro@127.0.0.1:54329/suro"


def database_url() -> str:
    return os.environ.get("SURO_DATABASE_URL", LOCAL_DATABASE_URL)


def web_origin() -> str:
    return os.environ.get("SURO_WEB_ORIGIN", "http://localhost:5173")
