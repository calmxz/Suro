"""Every AI call of the server goes through ask(), so that each one writes its ledger line.

The test sets of the judge and the tutor have ledgers of their own: see ADRs 0027 and 0036.
"""

import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from suro.database import Database
from suro.models import AfterRefusal, Concept, Learner, LedgerLine, Material, Objective
from suro.outside import (
    NO_REPLY,
    AiReply,
    AiRequest,
    Attempt,
    CancelledWithReply,
    OutsideServices,
)
from suro.saving import save

log = logging.getLogger(__name__)

# Dollars for a million tokens: input, cache write (5 minutes), cache read, output.
# From Anthropic's price list of 2026-12-16. Sonnet 5.6 and Haiku 5.5 are from 2026-12-24.
PRICES = {
    "claude-sonnet-5-6": (Decimal(2), Decimal("2.50"), Decimal("0.10"), Decimal(10)),
    "claude-sonnet-5-5": (Decimal(2), Decimal("2.50"), Decimal("0.10"), Decimal(10)),
    "claude-sonnet-5": (Decimal(2), Decimal("2.50"), Decimal("0.20"), Decimal(10)),
    "claude-opus-5-5": (Decimal(4), Decimal(5), Decimal("0.20"), Decimal(20)),
    # For a prompt of up to LONG_PROMPT tokens.
    "claude-haiku-5-5": (Decimal("0.10"), Decimal("0.125"), Decimal("0.01"), Decimal("0.50")),
    # Models that a default fallback can reach.
    "claude-opus-5": (Decimal(5), Decimal("6.25"), Decimal("0.50"), Decimal(25)),
    "claude-opus-4-8": (Decimal(5), Decimal("6.25"), Decimal("0.50"), Decimal(25)),
    "claude-opus-4-7": (Decimal(5), Decimal("6.25"), Decimal("0.50"), Decimal(25)),
    "claude-opus-4-6": (Decimal(5), Decimal("6.25"), Decimal("0.50"), Decimal(25)),
    "claude-fable-5-2": (Decimal(8), Decimal(10), Decimal("0.20"), Decimal(40)),
    "claude-fable-5-1": (Decimal(10), Decimal("12.50"), Decimal("0.25"), Decimal(50)),
    "claude-fable-5": (Decimal(10), Decimal("12.50"), Decimal(1), Decimal(50)),
    "claude-sonnet-4-6": (Decimal(3), Decimal("3.75"), Decimal("0.30"), Decimal(15)),
}
# A longer prompt multiplies each price of these models.
LONG_PROMPT = 100_000
LONG_PROMPT_FACTORS = {"claude-haiku-5-5": 5}
HIGHEST_PRICES = tuple(max(column) for column in zip(*PRICES.values(), strict=True))

OWNER_BUDGET = Decimal(20)
RESET_DAY = 11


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
    total = sum((n * price for n, price in zip(tokens, prices, strict=True)), Decimal(0))
    if sum(tokens[:3]) > LONG_PROMPT:
        total *= LONG_PROMPT_FACTORS.get(attempt.model, 1)
    return total / 1_000_000


def usage(attempts: list[Attempt]) -> dict[str, Any]:
    """The tokens of all attempts of a call, and what they cost."""
    return {
        "input_tokens": sum(a.input_tokens for a in attempts),
        "output_tokens": sum(a.output_tokens for a in attempts),
        "cache_write_tokens": sum(a.cache_write_tokens for a in attempts),
        "cache_read_tokens": sum(a.cache_read_tokens for a in attempts),
        "cost": sum((cost(a) for a in attempts), Decimal(0)),
    }


async def ask(
    database: Database,
    outside: OutsideServices,
    request: AiRequest,
    *,
    learner_id: int,
    material_id: int | None,
    after_refusal: AfterRefusal,
    concept_id: int | None = None,
    objective_id: int | None = None,
    on_text: Callable[[str], None] | None = None,
) -> AiReply:
    """Calls the AI. With on_text, the reply streams: each piece of its text goes to on_text.

    What Suro does after a refusal, and the concept, are for the log of the refusals: see ADR 0026. The
    objective is for a call whose failure a report must match to its objective.
    """
    reply = AiReply([], NO_REPLY, None, None, None, [])
    try:
        reply = await outside.ai.send(request, on_text)
        return reply
    except CancelledWithReply as cancelled:
        reply = cancelled.reply
        raise
    finally:
        step = None
        if reply.refused_by:
            step = after_refusal if reply.stop_reason == "refusal" else "served_by_fallback"
        await _write_line(
            database,
            {
                "learner_id": learner_id,
                "material_id": material_id,
                "objective_id": objective_id,
                "concept_id": concept_id,
                "job": request.job,
                "model_asked": request.model,
                "model_served": reply.model,
                "effort": request.effort,
                **usage(reply.attempts),
                "thinking_tokens": reply.thinking_tokens,
                "output_estimated": reply.output_estimated,
                "stop_reason": reply.stop_reason,
                "refusal_category": reply.refusal_category,
                "refused_by": list(reply.refused_by),
                "refused_in_part": reply.refused_in_part if reply.refused_by else None,
                "after_refusal": step,
                "request_id": reply.request_id,
                "created_at": outside.clock.now(),
            },
        )


async def _write_line(database: Database, line: dict[str, Any]) -> None:
    """Writes a ledger line, and tries again when the database fails. It never raises."""
    # A commit can succeed and still report a failure. The key keeps the retry from a second line.
    line = {**line, "call_key": uuid.uuid4().hex}
    # During the call, a change can replace the objective and its concepts, and the learner can
    # delete the session.
    # The line must not fail for that.
    objective = select(Objective.id).where(Objective.id == line["objective_id"]).scalar_subquery()
    material = select(Material.id).where(Material.id == line["material_id"]).scalar_subquery()
    concept = select(Concept.id).where(Concept.id == line["concept_id"]).scalar_subquery()
    insert_once = (
        insert(LedgerLine)
        .values({**line, "objective_id": objective, "material_id": material, "concept_id": concept})
        .on_conflict_do_nothing(index_elements=["call_key"])
    )

    async def write() -> None:
        async with database.transaction() as db:
            await db.execute(insert_once)

    await save(
        write,
        log,
        retry="The ledger could not write a line. It tries again in %d s.",
        lost="The ledger lost the line of a paid call: %s",
        lost_args=(line,),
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
