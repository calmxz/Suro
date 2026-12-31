"""Reads and prepares the saved data of a paid run, on the copy suro_dev. See docs/agents/paid-run.md.

Run it in server/: uv run python -m tests.paid_run_copy <action> ...
  files                       lists the files that the runs left at Anthropic
  questions <material id>     lists the questions of the quizzes and of the final assessment, with
                              their IDs, also those that Suro did not ask yet
  pause <material id> <hours> moves the session back in time, as if the learner had been away
  refuse <concept id>         puts the concept in the state after a refusal: then run the action
                              "again" of paid_run.py. A concept with an answer needs exactly one
                              quiz question, with a verdict, and no final assessment yet

Run pause and refuse while Suro reads and writes nothing for the session. They change the copy.
"""

import asyncio
import sys
from datetime import timedelta

from sqlalchemy import DateTime, delete, make_url, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment.assessment_models import AssessmentAnswer, AssessmentQuestion
from suro.database import Database
from suro.gap.gap_models import TryQuestion
from suro.models import (
    Concept,
    MasteryRecord,
    Material,
    Objective,
    QuestionVerdict,
    QuizAnswer,
    QuizQuestion,
    TutorConversation,
    TutorTurn,
)
from suro.settings import COPY_DATABASE, LOCAL_DATABASE_URL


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


async def questions(database: Database, material_id: int) -> None:
    async with database.transaction() as db:
        for part, model in (("quiz", QuizQuestion), ("assessment", AssessmentQuestion)):
            found = await db.execute(
                select(model.id, Concept.objective_id, model.question)
                .join(Concept, Concept.id == model.concept_id)
                .join(Objective, Objective.id == Concept.objective_id)
                .where(Objective.material_id == material_id)
                .order_by(model.id)
            )
            for id_, objective_id, question in found:
                # A model wrote the question. `repr` escapes its control characters.
                print(part, id_, "| objective", objective_id, "|", repr(question))


async def pause(database: Database, material_id: int, hours: float) -> None:
    """Moves every time of the session by the same interval, because Suro compares them.

    With only some of them moved, a finished final assessment looks like an open new check. The
    ledger stays, because the budget of the month counts its lines.
    """
    if hours <= 0:
        sys.exit("Give a number of hours above 0.")
    concepts = (
        select(Concept.id)
        .join(Objective, Objective.id == Concept.objective_id)
        .where(Objective.material_id == material_id)
    )
    conversations = select(TutorConversation.id).where(TutorConversation.material_id == material_id)
    asked = select(AssessmentQuestion.id).where(AssessmentQuestion.concept_id.in_(concepts))
    of_session = {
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
        if await db.get(Material, material_id) is None:
            sys.exit(f"There is no material {material_id}.")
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
        of_concept = select(QuizQuestion.id).where(QuizQuestion.concept_id == concept_id)
        answered = await db.scalar(
            select(QuizAnswer.id).where(QuizAnswer.quiz_question_id.in_(of_concept)).limit(1)
        )
        record = await db.get(MasteryRecord, concept_id)
        if answered is None and record is None:
            concept.unavailable = True
            print("Suro could not explain the concept.")
            return
        verdicts = (
            await db.scalars(
                select(QuestionVerdict).where(QuestionVerdict.quiz_question_id.in_(of_concept))
            )
        ).all()
        count = len((await db.scalars(of_concept)).all())
        if count != 1 or not verdicts or record is None or record.assessed_at is not None:
            sys.exit(
                "REFUSED: take a concept with exactly one quiz question, with a verdict, and no "
                "final assessment yet."
            )
        answer = await db.get_one(QuizAnswer, verdicts[0].answer_id)
        await db.execute(
            delete(QuestionVerdict).where(QuestionVerdict.quiz_question_id.in_(of_concept))
        )
        await db.delete(record)
        # As save_result leaves an answer whose judge call was refused.
        answer.verdict = answer.reason = answer.hint = answer.judged_at = None
        answer.failure = "refused"
    print("The judge refused the answer on the concept.")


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
