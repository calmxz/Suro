import os
from pathlib import Path

# The database of compose.yaml. The password is not a secret: the port is open to this computer only.
LOCAL_DATABASE_URL = "postgresql+asyncpg://suro:suro@127.0.0.1:54329/suro"
# The copy on which a migration is made and tried: see ADR 0023.
COPY_DATABASE = "suro_dev"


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


def _needed_online(name: str) -> str:
    """The setting, or an empty text on this computer. On Cloud Run, a start without it fails."""
    value = os.environ.get(name, "").strip()
    # Cloud Run sets K_SERVICE.
    if not value and "K_SERVICE" in os.environ:
        raise RuntimeError(f"{name} is not set, and Suro does not run online without it.")
    return value


def material_bucket() -> str:
    """The bucket for Suro's own copies. Empty means the folder. A server online loses a folder."""
    return _needed_online("SURO_MATERIAL_BUCKET")


def access() -> tuple[str, str] | None:
    """The team domain and the AUD tag of Cloudflare Access, or None on this computer.

    Without the check, anybody with the address reads the sessions and spends the owner's budget.
    """
    team, audience = _needed_online("SURO_ACCESS_TEAM"), _needed_online("SURO_ACCESS_AUD")
    if bool(team) != bool(audience):
        raise RuntimeError("Set both SURO_ACCESS_TEAM and SURO_ACCESS_AUD, or neither.")
    return (team, audience) if team else None


def job_account() -> str:
    """The service account of the scheduled job. Empty on this computer, which has no such job."""
    return _needed_online("SURO_JOB_ACCOUNT")


def _switch(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def tutor_advisor() -> bool:
    """A new tutor conversation uses the advisor tool. A conversation keeps its setting."""
    return _switch("SURO_TUTOR_ADVISOR")
