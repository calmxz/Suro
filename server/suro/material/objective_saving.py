"""Saves the objectives, the concepts, and the quiz questions that a model wrote."""

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from suro.material import split
from suro.models import (
    BuildsOn,
    Concept,
    DoubtCheck,
    DoubtedStatement,
    Material,
    Objective,
    QuizQuestion,
    TutorConversation,
)
from suro.review.objective_change import Changed
from suro.sessions import session_name
from suro.sessions.deleting import list_files
from suro.tutor.tutor_queries import objectives_of


async def add_concept(
    db: AsyncSession, objective_id: int, position: int, c: split.Concept
) -> Concept:
    """Saves a concept with its quiz questions."""
    concept = Concept(
        objective_id=objective_id,
        position=position,
        name=c.name,
        kind=c.kind,
        pages=c.pages,
        quote=c.quote,
    )
    db.add(concept)
    await db.flush()
    db.add_all(
        QuizQuestion(
            concept_id=concept.id,
            position=question_position,
            type=q.type,
            question=q.question,
            short_answer=q.short_answer,
            mastery_criterion=q.mastery_criterion,
        )
        for question_position, q in enumerate(c.questions)
    )
    return concept


async def save_split(
    db: AsyncSession, material_id: int, result: split.Split, broken: list[str]
) -> None:
    # With the lock, a rename at the same moment is not lost.
    material = await db.get_one(Material, material_id, with_for_update=True)
    if not material.renamed:
        material.session_name = session_name.of_split(result.session_name) or material.session_name
    material.conflicts = result.conflicts
    material.broken_rules = broken
    material.status = "ready"
    # The ids O1 and C1 of the model only resolve the references.
    concept_ids: dict[str, int] = {}
    objectives = []
    for position, o in enumerate(result.objectives):
        objective = Objective(
            material_id=material_id, position=position, title=o.title, from_material=o.from_material
        )
        db.add(objective)
        await db.flush()
        objectives.append(objective)
        for concept_position, c in enumerate(o.concepts):
            concept = await add_concept(db, objective.id, concept_position, c)
            # A reference to an id that two concepts share goes to the first one.
            concept_ids.setdefault(c.id, concept.id)
    for objective, o in zip(objectives, result.objectives, strict=True):
        db.add_all(
            BuildsOn(objective_id=objective.id, concept_id=concept_ids[i])
            for i in set(o.builds_on) & concept_ids.keys()
        )


async def save_change(db: AsyncSession, material_id: int, change: Changed) -> None:
    """Saves the objectives after a change, before any teaching started.

    A concept that did not change keeps its row, and so its quiz questions. A changed concept is
    a new row, so it is not checked. An objective keeps its check for doubted statements only
    while it holds the same concepts.
    """
    # A start that failed leaves a conversation with no turn, on the pages of before the change.
    files = await db.scalars(
        delete(TutorConversation)
        .where(TutorConversation.material_id == material_id)
        .returning(TutorConversation.file_id)
    )
    list_files(db, "anthropic", files)
    # The rows of this transaction, by the IDs of the call: the change holds those of an earlier one.
    entries = {e.objective.id: e for e in await objectives_of(db, material_id)}
    concept_rows = {c.id: c for e in entries.values() for c in e.concepts}
    current = {i: entries[e.objective.id] for i, e in change.current.objectives.items()}
    current_concepts = {i: concept_rows[c.id] for i, c in change.current.concepts.items()}

    concept_ids: dict[str, int] = {}
    saved_ids: set[int] = set()
    saved = []
    for position, o in enumerate(change.split.objectives):
        rows = [current_concepts.get(c.id) for c in o.concepts]
        old = current.get(o.id)
        same = old is not None and {c.id for c in old.concepts} == {
            None if r is None else r.id for r in rows
        }
        if old is not None and same and old.objective.id not in saved_ids:
            objective = old.objective
        else:
            objective = Objective(material_id=material_id)
            db.add(objective)
        objective.position, objective.title = position, o.title
        objective.from_material, objective.removed = o.from_material, False
        await db.flush()
        saved_ids.add(objective.id)
        saved.append((objective.id, o))
        for concept_position, (c, row) in enumerate(zip(o.concepts, rows, strict=True)):
            if row is None:
                concept = await add_concept(db, objective.id, concept_position, c)
            else:
                concept = row
                concept.objective_id, concept.position = objective.id, concept_position
            concept_ids[c.id] = concept.id
    await db.flush()

    # What the reply left out goes, but for an objective that the learner removed. A removed one
    # that the reply names came back, so its old row goes too.
    named = {o.id for o in change.split.objectives}
    moved = set(concept_ids.values())
    stay, gone = [], []
    for i, entry in current.items():
        if entry.objective.id in saved_ids:
            continue
        stays = (
            entry.objective.removed
            and i not in named
            and any(c.id not in moved for c in entry.concepts)
        )
        (stay if stays else gone).append(entry)
    for position, entry in enumerate(stay, len(saved)):
        entry.objective.position = position
    gone_ids = [e.objective.id for e in gone]
    gone_concepts = [c.id for e in gone for c in e.concepts if c.id not in moved]
    # A removed objective that stays keeps its links, but for those to a concept that goes.
    await db.execute(
        delete(BuildsOn).where(
            BuildsOn.objective_id.in_([*saved_ids, *gone_ids])
            | BuildsOn.concept_id.in_(gone_concepts)
        )
    )
    names = {i: c.id for i, c in current_concepts.items()} | concept_ids
    links = {
        (objective_id, names[i]) for objective_id, o in saved for i in o.builds_on if i in names
    }
    db.add_all(
        BuildsOn(objective_id=objective_id, concept_id=concept_id)
        for objective_id, concept_id in links
        if concept_id not in gone_concepts
    )
    await db.execute(delete(QuizQuestion).where(QuizQuestion.concept_id.in_(gone_concepts)))
    await db.execute(delete(Concept).where(Concept.id.in_(gone_concepts)))
    # A removed objective that lost a concept keeps no check of the pages of that concept.
    changed_ids = [e.objective.id for e in stay if any(c.id in moved for c in e.concepts)]
    for model in (DoubtedStatement, DoubtCheck):
        await db.execute(delete(model).where(model.objective_id.in_([*gone_ids, *changed_ids])))
    await db.execute(delete(Objective).where(Objective.id.in_(gone_ids)))
