"""Every AI call goes through ask(), so that each one writes its ledger line."""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.models import Learner, LedgerLine
from suro.outside import AiReply, AiRequest, Attempt, OutsideServices

log = logging.getLogger(__name__)

# Dollars for a million tokens: input, cache write (5 minutes), cache read, output.
# From Anthropic's price list of 2026-12-16.
PRICES = {
    "claude-sonnet-5-5": (Decimal(2), Decimal("2.50"), Decimal("0.10"), Decimal(10)),
    "claude-sonnet-5": (Decimal(2), Decimal("2.50"), Decimal("0.20"), Decimal(10)),
    "claude-opus-5-5": (Decimal(4), Decimal(5), Decimal("0.20"), Decimal(20)),
}
HIGHEST_PRICES = tuple(max(column) for column in zip(*PRICES.values(), strict=True))

OWNER_BUDGET = Decimal(20)
RESET_DAY = 11

# A hard limit on one AI call. The expiry of a step must be longer: see STEP_EXPIRY.
CALL_TIME_LIMIT = timedelta(minutes=20)

# Our own stop reason for a call that raised. The API has no stop reason with a colon.
NO_REPLY = "suro:no_reply"


def cost(attempt: Attempt) -> Decimal:
    prices = PRICES.get(attempt.model)
    if prices is None:
        log.warning("No price for the model %s, so the highest prices count.", attempt.model)
        prices = HIGHEST_PRICES
    tokens = (
        attempt.input_tokens,
        attempt.cache_write_tokens,
        attempt.cache_read_tokens,
        attempt.output_tokens,
    )
    return sum((n * price for n, price in zip(tokens, prices, strict=True)), Decimal(0)) / 1_000_000


async def ask(
    database: Database,
    outside: OutsideServices,
    request: AiRequest,
    *,
    learner_id: int,
    material_id: int | None,
) -> AiReply:
    reply = None
    try:
        async with asyncio.timeout(CALL_TIME_LIMIT.total_seconds()):
            reply = await outside.ai.send(request)
        return reply
    finally:
        attempts = reply.attempts if reply else []
        async with database.transaction() as db:
            db.add(
                LedgerLine(
                    learner_id=learner_id,
                    material_id=material_id,
                    job=request.job,
                    model_asked=request.model,
                    model_served=reply.model if reply else None,
                    effort=request.effort,
                    input_tokens=sum(a.input_tokens for a in attempts),
                    output_tokens=sum(a.output_tokens for a in attempts),
                    cache_write_tokens=sum(a.cache_write_tokens for a in attempts),
                    cache_read_tokens=sum(a.cache_read_tokens for a in attempts),
                    cost=sum((cost(a) for a in attempts), Decimal(0)),
                    stop_reason=reply.stop_reason if reply else NO_REPLY,
                    refusal_category=reply.refusal_category if reply else None,
                    request_id=reply.request_id if reply else None,
                    created_at=outside.clock.now(),
                )
            )


def _reset(now: datetime, months_later: int) -> datetime:
    now = now.astimezone(UTC)
    months = now.year * 12 + now.month - 1 - (now.day < RESET_DAY) + months_later
    return datetime(months // 12, months % 12 + 1, RESET_DAY, tzinfo=UTC)


def last_reset(now: datetime) -> datetime:
    return _reset(now, 0)


def next_reset(now: datetime) -> datetime:
    return _reset(now, 1)


async def owner_spending(db: AsyncSession, now: datetime) -> Decimal:
    """The spending of the owner's budget since the last reset."""
    spent = await db.scalar(
        select(func.sum(LedgerLine.cost))
        .join(Learner, Learner.id == LedgerLine.learner_id)
        .where(Learner.spends_owner_budget, LedgerLine.created_at >= last_reset(now))
    )
    return spent or Decimal(0)
