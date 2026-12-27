"""The checks of Cloudflare Access and of the scheduled job, on real signatures, with the keys of Cloudflare replaced."""

import json
import time
from collections.abc import AsyncIterator
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

from suro.database import Database
from suro.outside import OutsideServices
from suro.outside.access import JOB_AUDIENCE, CloudflareAccess, ScheduledJob
from suro.outside.storage import LocalStorage
from suro.settings import access, job_account, material_bucket
from tests.support import FixedClock, ScriptedAi, open_client

TEAM = "suro.cloudflareaccess.test"
AUDIENCE = "the-learner-app"
OURS = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER = rsa.generate_private_key(public_exponent=65537, key_size=2048)
HEADER = "Cf-Access-Jwt-Assertion"
ACCOUNT = "job@suro.iam.gserviceaccount.test"


def token(key: rsa.RSAPrivateKey = OURS, *, leaves_out: str = "", **changed: Any) -> str:
    claims = {
        "iss": f"https://{TEAM}",
        "aud": [AUDIENCE],
        "exp": int(time.time()) + 3600,
        "email": "owner@example.com",
    }
    claims = {name: value for name, value in (claims | changed).items() if name != leaves_out}
    return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "1"})


@pytest.fixture
def keys(monkeypatch: pytest.MonkeyPatch) -> None:
    public = json.loads(RSAAlgorithm.to_jwk(OURS.public_key()))
    key_set = {"keys": [public | {"kid": "1", "use": "sig", "alg": "RS256"}]}
    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", lambda _: key_set)


@pytest.fixture
async def guarded(
    empty_database: Database, clock: FixedClock, storage: LocalStorage, keys: None
) -> AsyncIterator[httpx.AsyncClient]:
    cloudflare, job = CloudflareAccess(TEAM, AUDIENCE), ScheduledJob(ACCOUNT)
    outside = OutsideServices(ScriptedAi(), clock, storage, cloudflare, job)
    async with open_client(empty_database, outside) as client:
        yield client


async def test_a_request_with_a_valid_token_passes(guarded: httpx.AsyncClient) -> None:
    response = await guarded.get("/api/materials", headers={HEADER: token()})

    assert (response.status_code, response.json()) == (200, [])


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {HEADER: ""},
        {HEADER: "not a token"},
        {HEADER: token(OTHER)},
        {HEADER: token(exp=int(time.time()) - 60)},
        {HEADER: token(aud=["another-app"])},
        {HEADER: token(iss="https://evil.cloudflareaccess.test")},
        {HEADER: token(leaves_out="exp")},
        {HEADER: jwt.encode({"aud": AUDIENCE}, "", algorithm="none", headers={"kid": "1"})},
        {"Cookie": f"CF_Authorization={token()}"},
    ],
    ids=[
        "no token",
        "an empty token",
        "no JWT",
        "another key",
        "expired",
        "another app",
        "another team",
        "no end",
        "no signature",
        "a cookie only",
    ],
)
@pytest.mark.parametrize("path", ["/api/materials", "/openapi.json", "/docs", "/nothing"])
async def test_a_request_with_no_valid_token_is_refused(
    guarded: httpx.AsyncClient, headers: dict[str, str], path: str
) -> None:
    response = await guarded.get(path, headers=headers)

    assert response.status_code == 403
    assert "sign in again" in response.json()["detail"]


async def test_a_material_with_no_valid_token_makes_no_paid_call(
    empty_database: Database, clock: FixedClock, storage: LocalStorage, keys: None
) -> None:
    ai = ScriptedAi()
    outside = OutsideServices(ai, clock, storage, CloudflareAccess(TEAM, AUDIENCE))
    async with open_client(empty_database, outside) as client:
        response = await client.post("/api/materials/text", json={"text": "Cells."})

    assert response.status_code == 403
    assert (ai.uploads, ai.requests) == ([], [])


def job_token(**changed: Any) -> str:
    claims: dict[str, Any] = {
        "iss": "https://accounts.google.com",
        "aud": JOB_AUDIENCE,
        "email": ACCOUNT,
        "email_verified": True,
    }
    return token(**(claims | changed))


async def test_the_scheduled_job_reaches_its_path_and_no_other(guarded: httpx.AsyncClient) -> None:
    headers = {"Authorization": f"Bearer {job_token()}", HEADER: job_token()}

    awake = await guarded.post("/jobs/awake", headers=headers)
    sessions = await guarded.get("/api/materials", headers=headers)

    assert (awake.status_code, sessions.status_code) == (204, 403)


@pytest.mark.parametrize(
    "wrong",
    [
        None,
        token(),
        job_token(email="job@another.iam.gserviceaccount.test"),
        job_token(email_verified=False),
        job_token(aud="another-app"),
    ],
    ids=["no token", "a token of Cloudflare", "another account", "not verified", "another app"],
)
async def test_the_path_of_the_job_refuses_everybody_else(
    guarded: httpx.AsyncClient, wrong: str | None
) -> None:
    headers = {HEADER: token()} | ({"Authorization": f"Bearer {wrong}"} if wrong else {})

    response = await guarded.post("/jobs/awake", headers=headers)

    assert response.status_code == 403


async def test_a_token_is_refused_when_cloudflare_gives_no_keys(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(_: object) -> None:
        raise jwt.PyJWKClientConnectionError("No answer.")

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", fail)

    assert not await CloudflareAccess(TEAM, AUDIENCE).allows(token())


NEEDED = ["SURO_MATERIAL_BUCKET", "SURO_ACCESS_TEAM", "SURO_ACCESS_AUD", "SURO_JOB_ACCOUNT"]


@pytest.mark.parametrize("missing", NEEDED)
def test_a_start_on_cloud_run_without_a_needed_setting_fails(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    monkeypatch.setenv("K_SERVICE", "suro")
    for name in NEEDED:
        monkeypatch.setenv(name, "x")
    monkeypatch.setenv(missing, " ")

    with pytest.raises(RuntimeError, match=missing):
        _ = (material_bucket(), access(), job_account())


def test_this_computer_needs_neither_a_bucket_nor_access(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in [*NEEDED, "K_SERVICE"]:
        monkeypatch.delenv(name, raising=False)

    assert (material_bucket(), access(), job_account()) == ("", None, "")


def test_half_of_the_access_settings_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("K_SERVICE", raising=False)
    monkeypatch.delenv("SURO_ACCESS_AUD", raising=False)
    monkeypatch.setenv("SURO_ACCESS_TEAM", TEAM)

    with pytest.raises(RuntimeError, match="both"):
        access()
