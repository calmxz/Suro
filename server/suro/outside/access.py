"""The signed tokens that a request to Suro online needs: of Cloudflare Access, or of its own job."""

import asyncio
import logging
from abc import ABC, abstractmethod
from datetime import timedelta
from typing import Any

import jwt

from suro.outside import NoKeysNow

log = logging.getLogger(__name__)

# What the scheduled job names as the receiver of its token.
JOB_AUDIENCE = "suro-jobs"
# How far the clock of the signer can be from the clock of the server. An expired token also works
# this much longer.
CLOCK_DIFFERENCE = timedelta(seconds=30)


class SignedTokens(ABC):
    """Checks a token with the public keys of the service that signed it."""

    def __init__(self, issuer: str, keys: str, audience: str) -> None:
        self._issuer = issuer
        self._audience = audience
        # It keeps the keys for 5 minutes, and reads them again when a token names a new one.
        self._keys = jwt.PyJWKClient(keys, timeout=10)

    async def allows(self, token: str) -> bool:
        return await asyncio.to_thread(self._check, token)

    def _check(self, token: str) -> bool:
        try:
            claims = jwt.decode(
                token,
                self._keys.get_signing_key_from_jwt(token),
                algorithms=["RS256"],
                audience=self._audience,
                issuer=self._issuer,
                leeway=CLOCK_DIFFERENCE,
                options={"require": ["exp", "iss", "aud"]},
            )
        except jwt.PyJWKClientConnectionError as error:
            log.warning("The keys for the tokens did not arrive.")
            raise NoKeysNow from error
        except jwt.PyJWTError as error:
            # The kind only: the message can hold a part of the token, which anybody can send.
            log.warning("A token was refused: %s", type(error).__name__)
            return False
        return self.is_ours(claims)

    @abstractmethod
    def is_ours(self, claims: dict[str, Any]) -> bool:
        """Whether the claims of a token with a valid signature name somebody that Suro knows."""


class CloudflareAccess(SignedTokens):
    """The people whom the policy of Cloudflare Access let in."""

    def __init__(self, team: str, audience: str) -> None:
        """The team is a domain, such as suro.cloudflareaccess.com. The audience is the AUD tag."""
        issuer = f"https://{team}"
        super().__init__(issuer, f"{issuer}/cdn-cgi/access/certs", audience)

    def is_ours(self, claims: dict[str, Any]) -> bool:
        # The team signs only for the people of its policy, and the audience names the application.
        return True


class ScheduledJob(SignedTokens):
    """The job of Google Cloud Scheduler that has this service account."""

    def __init__(self, account: str) -> None:
        issuer = "https://accounts.google.com"
        super().__init__(issuer, "https://www.googleapis.com/oauth2/v3/certs", JOB_AUDIENCE)
        self._account = account

    def is_ours(self, claims: dict[str, Any]) -> bool:
        # Google signs a token with any audience for every customer, so the account decides.
        return claims.get("email") == self._account and claims.get("email_verified") is True
