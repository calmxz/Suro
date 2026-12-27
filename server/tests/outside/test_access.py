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


def unsigned() -> str:
    """A token with every valid claim, and with no signature."""
    claims = jwt.decode(token(), options={"verify_signature": False})
    return jwt.encode(claims, "", algorithm="none", headers={"kid": "1"})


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
        {HEADER: unsigned()},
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
async def test_a_request_with_no_valid_token_is_refused(
    guarded: httpx.AsyncClient, headers: dict[str, str]
) -> None:
    for path in ("/api/materials", "/openapi.json", "/docs", "/nothing"):
        response = await guarded.get(path, headers=headers)

        assert response.status_code == 403, path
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


CLOCK_CLAIMS = pytest.mark.parametrize(
    ("claim", "direction"),
    [("iat", 1), ("nbf", 1), ("exp", -1)],
    ids=["signed in the future", "valid in the future", "expired"],
)


async def statuses(guarded: httpx.AsyncClient, **changed: Any) -> tuple[int, int]:
    """The answers to a learner and to the scheduled job, whose tokens have these claims."""
    learner = await guarded.get("/api/materials", headers={HEADER: token(**changed)})
    bearer = {"Authorization": f"Bearer {job_token(**changed)}"}
    job = await guarded.post("/jobs/awake", headers=bearer)
    return learner.status_code, job.status_code


@CLOCK_CLAIMS
async def test_a_token_passes_when_the_clocks_differ_by_less_than_30_seconds(
    guarded: httpx.AsyncClient, claim: str, direction: int
) -> None:
    changed = {claim: int(time.time()) + direction * 20}

    assert await statuses(guarded, **changed) == (200, 204)


@CLOCK_CLAIMS
async def test_a_token_is_refused_when_the_clocks_differ_by_more_than_30_seconds(
    guarded: httpx.AsyncClient, claim: str, direction: int
) -> None:
    changed = {claim: int(time.time()) + direction * 40}

    assert await statuses(guarded, **changed) == (403, 403)


async def test_when_cloudflare_gives_no_keys_the_learner_app_can_ask_again(
    guarded: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_: object) -> None:
        raise jwt.PyJWKClientConnectionError("No answer.")

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", fail)

    response = await guarded.get("/api/materials", headers={HEADER: token()})

    # The app shows the detail of a refusal and stops. It asks again after an answer with none.
    assert (response.status_code, response.text) == (503, "")


async def test_the_scheduled_job_reads_the_database(
    guarded: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    transactions: list[object] = []
    transaction = Database.transaction

    def counted(database: Database) -> object:
        transactions.append(database)
        return transaction(database)

    monkeypatch.setattr(Database, "transaction", counted)
    await guarded.post("/jobs/awake", headers={"Authorization": f"Bearer {job_token()}"})

    assert len(transactions) == 1
