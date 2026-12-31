"""Reads and prepares the saved data of a paid run, on the copy suro_dev. See docs/agents/paid-run.md.

Run it in server/: uv run python -m tests.paid_run_copy <action> ...
  files                       lists each file at Anthropic that the copy names, also those of the
                              sessions that came with the copy, which the main database still uses,
                              and those of a deleted session that are not deleted yet
  questions <material id>     lists the questions of the quizzes, of the final assessment, and of
                              each new check, with their IDs, also those that Suro did not ask yet
  pause <material id> <hours> moves the session back in time, as if the learner had been away
  refuse <concept id>         puts the concept in the state after a refusal: then run the action
                              "again" of paid_run.py. It stops where "again" cannot work, such as
                              during the teaching or a quiz. A concept with an answer needs exactly
                              one quiz question, no new try, and no final assessment yet. No
                              concept may have a refusal already, or wait for later. With no
                              answer, an explanation that Suro gave stays in the conversation

Run pause and refuse while Suro reads and writes nothing for the session. They change the copy.
"""

import asyncio
import sys
from datetime import timedelta

from sqlalchemy import DateTime, delete, literal, make_url, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment.assessment_models import AssessmentAnswer, AssessmentQuestion
from suro.database import Database
from suro.gap.gap_models import TryQuestion
from suro.gap.gap_rules import (
    AGAIN_STATES,
    can_open_again,
    conversation_with,
    gap_concept,
    objective_over,
)
from suro.judge.judging import make_unavailable
from suro.models import (
    Concept,
    DoubtCheck,
    DoubtedStatement,
    FileToDelete,
    MasteryRecord,
    Material,
    Objective,
    QuestionVerdict,
    QuizAnswer,
    QuizQuestion,
    TutorConversation,
    TutorTurn,
)
from suro.outside import SystemClock
from suro.settings import COPY_DATABASE, LOCAL_DATABASE_URL
from suro.tutor.tutor_queries import conversation_of

CANNOT_REFUSE = (
    "REFUSED: the script cannot prepare this concept now. Take a concept with no answer, or with "
    "exactly one quiz question, a verdict, no new try, and no final assessment yet. The teaching of "
    "its objective is over, and no question is open. The concept has no refusal, and does not wait "
    "for later."
)
# A year. A much larger number leaves the range of a date.
MOST_HOURS = 24 * 365


async def only_the_copy(db: AsyncSession) -> None:
    """Stops a write to any other database, whatever address the caller used."""
    name = await db.scalar(text("select current_database()"))
    if name != COPY_DATABASE:
        sys.exit(f"REFUSED: this action changes only {COPY_DATABASE}, and not {name}.")


async def files(database: Database) -> None:
    async with database.transaction() as db:
        of_materials = await db.execute(
            select(Material.id, Material.file_id)
            .where(Material.file_id.is_not(None))
            .order_by(Material.id)
        )
        of_conversations = await db.execute(
            select(TutorConversation.material_id, TutorConversation.file_id)
            .distinct()
            .order_by(TutorConversation.material_id)
        )
        for material_id, file_id in of_materials:
            print("material", material_id, file_id)
        for material_id, file_id in of_conversations:
            print("conversation of material", material_id, file_id)
        for name in await db.scalars(
            select(FileToDelete.name)
            .where(FileToDelete.service == "anthropic")
            .order_by(FileToDelete.id)
        ):
            print("of a deleted session", name)


async def must_exist(db: AsyncSession, material_id: int) -> None:
    if await db.get(Material, material_id) is None:
        sys.exit(f"There is no material {material_id}.")


async def questions(database: Database, material_id: int) -> None:
    async with database.transaction() as db:
        await must_exist(db, material_id)
        for model, number in (
            (QuizQuestion, literal(0)),
            (AssessmentQuestion, AssessmentQuestion.check_number),
        ):
            found = await db.execute(
                select(number, model.id, Concept.objective_id, model.question)
                .join(Concept, Concept.id == model.concept_id)
                .join(Objective, Objective.id == Concept.objective_id)
                .where(Objective.material_id == material_id)
                .order_by(model.id)
            )
            for check, id_, objective_id, question in found:
                # Each check after the final assessment has the next number.
                part = {0: "quiz", 1: "assessment"}.get(check, "new check")
                # A model wrote the question. `repr` escapes its control characters.
                print(part, id_, "| objective", objective_id, "|", repr(question))


async def pause(database: Database, material_id: int, hours: float) -> None:
    """Moves every time of the session by the same interval, because Suro compares them.

    With only some of them moved, a finished final assessment looks like an open new check. The
    lines of the ledger and of the OCR stay, because the limits of the month count them.
    """
    # This is false for "nan" too.
    if not 0 < hours <= MOST_HOURS:
        sys.exit(f"Give a number of hours above 0, and at most {MOST_HOURS}.")
    concepts = (
        select(Concept.id)
        .join(Objective, Objective.id == Concept.objective_id)
        .where(Objective.material_id == material_id)
    )
    conversations = select(TutorConversation.id).where(TutorConversation.material_id == material_id)
    asked = select(AssessmentQuestion.id).where(AssessmentQuestion.concept_id.in_(concepts))
    objectives = select(Objective.id).where(Objective.material_id == material_id)
    of_session = {
        Material: Material.id == material_id,
        DoubtCheck: DoubtCheck.objective_id.in_(objectives),
        DoubtedStatement: DoubtedStatement.material_id == material_id,
        TutorConversation: TutorConversation.material_id == material_id,
        TutorTurn: TutorTurn.conversation_id.in_(conversations),
        QuizAnswer: QuizAnswer.conversation_id.in_(conversations),
        TryQuestion: TryQuestion.conversation_id.in_(conversations),
        AssessmentQuestion: AssessmentQuestion.concept_id.in_(concepts),
        AssessmentAnswer: AssessmentAnswer.question_id.in_(asked),
        MasteryRecord: MasteryRecord.concept_id.in_(concepts),
    }
    async with database.transaction() as db:
        await only_the_copy(db)
        await must_exist(db, material_id)
        for model, of in of_session.items():
            times = [c for c in model.__table__.columns if isinstance(c.type, DateTime)]
            moved = {time.name: time - timedelta(hours=hours) for time in times}
            await db.execute(update(model).where(of).values(moved))
    print(f"The session {material_id} is {hours:g} hours older.")


async def refuse(database: Database, concept_id: int) -> None:
    async with database.transaction() as db:
        await only_the_copy(db)
        concept = await db.get(Concept, concept_id)
        if concept is None:
            sys.exit(f"There is no concept {concept_id}.")
        objective = await db.get_one(Objective, concept.objective_id)
        current = await conversation_of(db, objective.material_id)
        own = await conversation_with(db, objective.material_id, concept_id, AGAIN_STATES)
        # Before the change, because a quiz with no other question would look over after it.
        # A concept that waits for later has no quiz after its explanation.
        if (
            concept.unavailable
            or concept.for_later
            or current is None
            or own is None
            or not can_open_again(
                current, over=await objective_over(db, current, SystemClock().now())
            )
        ):
            sys.exit(CANNOT_REFUSE)
        verdict = await refused_answer(db, concept)
        if not verdict:
            await make_unavailable(db, concept_id, None)
        await db.flush()
        if (await gap_concept(db, own, concept_id)).again() is None:
            sys.exit(CANNOT_REFUSE)
    what = "a refused verdict" if verdict else "a refused explanation"
    print(f"The concept {concept_id} is as after {what}. Now run the action again.")


async def refused_answer(db: AsyncSession, concept: Concept) -> bool:
    """Leaves the answer on the concept as after a refused judge call. False: it has no answer."""
    of_concept = select(QuizQuestion.id).where(QuizQuestion.concept_id == concept.id)
    answers = (
        await db.scalars(select(QuizAnswer).where(QuizAnswer.quiz_question_id.in_(of_concept)))
    ).all()
    record = await db.get(MasteryRecord, concept.id)
    if not answers and record is None:
        return False
    questions = (await db.scalars(of_concept)).all()
    # The answer of a new try names the quiz question too. After it, the first verdict would stay,
    # and nothing holds it any more.
    if len(questions) != 1 or len(answers) != 1 or record is None or record.assessed_at is not None:
        sys.exit(CANNOT_REFUSE)
    [answer] = answers
    await db.execute(delete(QuestionVerdict).where(QuestionVerdict.answer_id == answer.id))
    await db.delete(record)
    # As save_result leaves an answer whose judge call was refused.
    answer.verdict = answer.reason = answer.hint = answer.judged_at = None
    answer.failure = "refused"
    return True


async def run(database: Database, arguments: list[str]) -> None:
    match arguments:
        case ["files"]:
            await files(database)
        case ["questions", material_id]:
            await questions(database, int(material_id))
        case ["pause", material_id, hours]:
            await pause(database, int(material_id), float(hours))
        case ["refuse", concept_id]:
            await refuse(database, int(concept_id))
        case _:
            sys.exit(__doc__)


async def main() -> None:
    url = make_url(LOCAL_DATABASE_URL).set(database=COPY_DATABASE)
    database = Database(url.render_as_string(hide_password=False))
    try:
        await run(database, sys.argv[1:])
    finally:
        await database.close()


if __name__ == "__main__":
    asyncio.run(main())
