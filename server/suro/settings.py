import os
from pathlib import Path

# The database of compose.yaml. The password is not a secret: the port is open to this computer only.
LOCAL_DATABASE_URL = "postgresql+asyncpg://suro:suro@127.0.0.1:54329/suro"


def database_url() -> str:
    return os.environ.get("SURO_DATABASE_URL", LOCAL_DATABASE_URL)


def web_origin() -> str:
    return os.environ.get("SURO_WEB_ORIGIN", "http://localhost:5173")


def allowed_hosts() -> list[str]:
    """The names by which the server can be reached. A deployment adds its own."""
    hosts = os.environ.get("SURO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    return [host.strip() for host in hosts if host.strip()]


def material_folder() -> Path:
    """Where Suro keeps its own copy of each material. Git ignores the default folder."""
    default = Path(__file__).parent.parent / "materials"
    return Path(os.environ.get("SURO_MATERIAL_FOLDER", default))


def _switch(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def tutor_advisor() -> bool:
    """A new tutor conversation uses the advisor tool. A conversation keeps its setting."""
    return _switch("SURO_TUTOR_ADVISOR")


def tutor_two_calls() -> bool:
    """A new tutor conversation answers a practice answer with two calls: rate, then write."""
    return _switch("SURO_TUTOR_TWO_CALLS")
