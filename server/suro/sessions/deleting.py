"""The deletion of a session: its records, then its files. The only code that deletes one.

The records go in one transaction, which also lists the files of the session. Suro then deletes
each listed file, and a file whose deletion fails stays in the list for a later try: see ADR 0024.
"""

import logging
from collections.abc import Iterable

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from suro.assessment.assessment_models import AssessmentAnswer, AssessmentQuestion
from suro.database import Database
from suro.gap.gap_models import TryQuestion
from suro.material.reading_questions import ReadingQuestion
from suro.models import (
    BuildsOn,
    Concept,
    DoubtCheck,
    DoubtedStatement,
    FileService,
    FileToDelete,
    LedgerLine,
    MasteryRecord,
    Material,
    Objective,
    Page,
    QuestionVerdict,
    QuizAnswer,
    QuizQuestion,
    TutorConversation,
    TutorTurn,
)
from suro.outside import OutsideServices

log = logging.getLogger(__name__)


def list_files(db: AsyncSession, service: FileService, names: Iterable[str | None]) -> None:
    """Lists files that no record names any more, for delete_files after the transaction."""
    db.add_all(FileToDelete(service=service, name=name) for name in names if name is not None)


async def clear_session(db: AsyncSession, material: Material) -> None:
    """Deletes what Suro made of the material, and lists its files. The row of the material stays.

    A ticket that adds a table of a session adds it here. The caller has locked the learner, and no
    step of the learner runs.
    """
    # A judge call and a check for doubted statements run beside the steps. These locks let one
    # that saves now finish first, in the order of the locks. A later one finds no row.
    await db.refresh(material, with_for_update=True)
    conversations = (
        await db.execute(
            select(TutorConversation.id, TutorConversation.file_id)
            .where(TutorConversation.material_id == material.id)
            .order_by(TutorConversation.id)
            .with_for_update()
        )
    ).all()
    of_material = [conversation.id for conversation in conversations]
    answers = select(QuizAnswer.id).where(QuizAnswer.conversation_id.in_(of_material))
    await db.execute(answers.order_by(QuizAnswer.id).with_for_update())

    list_files(db, "anthropic", [material.file_id, *(c.file_id for c in conversations)])
    list_files(db, "storage", [material.copy_path])
    material.file_id = material.copy_path = None

    objectives = select(Objective.id).where(Objective.material_id == material.id)
    concepts = select(Concept.id).where(Concept.objective_id.in_(objectives))
    assessed = select(AssessmentQuestion.id).where(AssessmentQuestion.concept_id.in_(concepts))
    questions = select(QuizQuestion.id).where(QuizQuestion.concept_id.in_(concepts))
    # Each table comes before the ones that it refers to.
    for model, condition in (
        (AssessmentAnswer, AssessmentAnswer.question_id.in_(assessed)),
        (QuestionVerdict, QuestionVerdict.quiz_question_id.in_(questions)),
        (QuizAnswer, QuizAnswer.conversation_id.in_(of_material)),
        (TryQuestion, TryQuestion.conversation_id.in_(of_material)),
        (AssessmentQuestion, AssessmentQuestion.concept_id.in_(concepts)),
        (MasteryRecord, MasteryRecord.concept_id.in_(concepts)),
        (TutorTurn, TutorTurn.conversation_id.in_(of_material)),
        (TutorConversation, TutorConversation.material_id == material.id),
        (DoubtedStatement, DoubtedStatement.material_id == material.id),
        (DoubtCheck, DoubtCheck.objective_id.in_(objectives)),
        (QuizQuestion, QuizQuestion.concept_id.in_(concepts)),
        (BuildsOn, BuildsOn.objective_id.in_(objectives)),
        (Concept, Concept.objective_id.in_(objectives)),
        (Objective, Objective.material_id == material.id),
        (ReadingQuestion, ReadingQuestion.material_id == material.id),
        (Page, Page.material_id == material.id),
    ):
        await db.execute(delete(model).where(condition))


async def unlink_spending(db: AsyncSession, material_id: int) -> None:
    """The ledger keeps each line of the session, and forgets the session."""
    await db.execute(
        update(LedgerLine).where(LedgerLine.material_id == material_id).values(material_id=None)
    )


async def delete_session(db: AsyncSession, material: Material) -> None:
    """Deletes every record of the session, and lists its files. See clear_session."""
    await clear_session(db, material)
    await unlink_spending(db, material.id)
    await db.delete(material)


async def delete_files(database: Database, outside: OutsideServices) -> None:
    """Deletes each listed file. One that fails stays in the list. It never raises."""
    try:
        async with database.transaction() as db:
            files = (await db.scalars(select(FileToDelete).order_by(FileToDelete.id))).all()
    except Exception:
        log.exception("Suro could not read the list of files to delete.")
        return
    for file in files:
        try:
            if file.service == "anthropic":
                await outside.ai.delete_file(file.name)
            else:
                await outside.storage.delete(file.name)
            async with database.transaction() as db:
                await db.execute(delete(FileToDelete).where(FileToDelete.id == file.id))
        except Exception:
            log.exception(
                "Suro could not delete the file %d of its list (%s). It tries again later.",
                file.id,
                file.service,
            )
