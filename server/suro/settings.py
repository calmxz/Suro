import os
from dataclasses import dataclass
from pathlib import Path

# The database of compose.yaml. The password is not a secret: the port is open to this computer only.
LOCAL_DATABASE_URL = "postgresql+asyncpg://suro:suro@127.0.0.1:54329/suro"
# The copy on which a migration is made and tried: see ADR 0023.
COPY_DATABASE = "suro_dev"


def _needed_online(name: str, here: str = "") -> str:
    """The setting, or its value for this computer. On Cloud Run, a start without it fails."""
    value = os.environ.get(name, "").strip()
    # Cloud Run sets K_SERVICE.
    if not value and "K_SERVICE" in os.environ:
        raise RuntimeError(f"{name} is not set, and Suro does not run online without it.")
    return value or here


def database_url() -> str:
    return _needed_online("SURO_DATABASE_URL", LOCAL_DATABASE_URL)


def web_origin() -> str:
    return _needed_online("SURO_WEB_ORIGIN", "http://localhost:5173")


def allowed_hosts() -> list[str]:
    """The names by which the server can be reached. A deployment adds its own."""
    hosts = _needed_online("SURO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    return [host.strip() for host in hosts if host.strip()]


def material_folder() -> Path:
    """Where Suro keeps its own copy of each material. Git ignores the default folder."""
    default = Path(__file__).parent.parent / "materials"
    return Path(os.environ.get("SURO_MATERIAL_FOLDER", default))


def material_bucket() -> str:
    """The bucket for Suro's own copies. Empty means the folder. A server online loses a folder."""
    return _needed_online("SURO_MATERIAL_BUCKET")


@dataclass(frozen=True)
class AccessSettings:
    """Cloudflare Access: the domain of the owner's team, and the AUD tag of the application."""

    team: str
    audience: str


def access() -> AccessSettings | None:
    """None on this computer, where nothing stands in front of Suro.

    Without the check, anybody with the address reads the sessions and spends the owner's budget.
    """
    team, audience = _needed_online("SURO_ACCESS_TEAM"), _needed_online("SURO_ACCESS_AUD")
    if bool(team) != bool(audience):
        raise RuntimeError("Set both SURO_ACCESS_TEAM and SURO_ACCESS_AUD, or neither.")
    if "/" in team:
        raise RuntimeError("SURO_ACCESS_TEAM is a domain, such as suro.cloudflareaccess.com.")
    return AccessSettings(team, audience) if team else None


@dataclass(frozen=True)
class KeylessSettings:
    """How a server signs in at Anthropic with its account at Google, and with no key."""

    rule: str
    organization: str
    account: str | None


def keyless() -> KeylessSettings | None:
    """None on this computer, which has a key."""
    rule = _needed_online("ANTHROPIC_FEDERATION_RULE_ID")
    organization = _needed_online("ANTHROPIC_ORGANIZATION_ID")
    if bool(rule) != bool(organization):
        raise RuntimeError(
            "Set both ANTHROPIC_FEDERATION_RULE_ID and ANTHROPIC_ORGANIZATION_ID, or neither."
        )
    if not rule:
        return None
    account = os.environ.get("ANTHROPIC_SERVICE_ACCOUNT_ID") or None
    return KeylessSettings(rule, organization, account)


def ocr_url() -> str:
    """The address of the OCR service: see ocr/service.py."""
    return _needed_online("SURO_OCR_URL", "http://127.0.0.1:8050")


def job_account() -> str:
    """The service account of the scheduled job. Empty on this computer, which has no such job."""
    return _needed_online("SURO_JOB_ACCOUNT")


def _switch(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def tutor_advisor() -> bool:
    """A new tutor conversation uses the advisor tool. A conversation keeps its setting."""
    return _switch("SURO_TUTOR_ADVISOR")
