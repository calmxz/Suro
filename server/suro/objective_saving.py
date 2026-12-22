"""Saves the objectives, the concepts, and the quiz questions that a model wrote."""

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from suro import split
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
from suro.objective_change import Changed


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
    material = await db.get_one(Material, material_id)
    material.session_name = result.session_name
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
    await db.execute(delete(TutorConversation).where(TutorConversation.material_id == material_id))
    entries = change.current.entries
    links = [(e.objective.id, c.id) for e in entries for c in e.builds_on]
    objective_ids = [e.objective.id for e in entries]
    await db.execute(delete(BuildsOn).where(BuildsOn.objective_id.in_(objective_ids)))

    held = {e.objective.id: {c.id for c in e.concepts} for e in entries}
    concept_ids: dict[str, int] = {}
    saved_ids: set[int] = set()
    saved = []
    for position, o in enumerate(change.split.objectives):
        rows = [change.current.concepts.get(c.id) for c in o.concepts]
        old = change.current.objectives.get(o.id)
        same = old is not None and held[old.id] == {None if r is None else r.id for r in rows}
        if old is not None and same and old.id not in saved_ids:
            objective = await db.get_one(Objective, old.id)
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
                concept = await db.get_one(Concept, row.id)
                concept.objective_id, concept.position = objective.id, concept_position
            concept_ids.setdefault(c.id, concept.id)
    await db.flush()

    # What the reply left out goes, but for an objective that the learner removed. A removed one
    # that the reply names came back, so its old row goes too.
    named = {
        old.id for o in change.split.objectives if (old := change.current.objectives.get(o.id))
    }
    left = [e for e in entries if e.objective.id not in saved_ids]
    moved = set(concept_ids.values())
    stay = [
        e
        for e in left
        if (e.objective.removed and e.objective.id not in named)
        and any(c.id not in moved for c in e.concepts)
    ]
    for position, entry in enumerate(stay, len(saved)):
        (await db.get_one(Objective, entry.objective.id)).position = position
    gone = [e for e in left if e not in stay]
    gone_ids = [e.objective.id for e in gone]
    gone_concepts = [c.id for e in gone for c in e.concepts if c.id not in moved]
    await db.execute(delete(QuizQuestion).where(QuizQuestion.concept_id.in_(gone_concepts)))
    await db.execute(delete(Concept).where(Concept.id.in_(gone_concepts)))
    # A removed objective that lost a concept keeps no check of the pages of that concept.
    changed_ids = [e.objective.id for e in stay if any(c.id in moved for c in e.concepts)]
    for model in (DoubtedStatement, DoubtCheck):
        await db.execute(delete(model).where(model.objective_id.in_([*gone_ids, *changed_ids])))
    await db.execute(delete(Objective).where(Objective.id.in_(gone_ids)))

    names = concept_ids | {i: c.id for i, c in change.current.concepts.items()}
    new_links = {
        (objective_id, names[i]) for objective_id, o in saved for i in o.builds_on if i in names
    }
    new_links |= {link for link in links if link[0] in {e.objective.id for e in stay}}
    db.add_all(
        BuildsOn(objective_id=objective_id, concept_id=concept_id)
        for objective_id, concept_id in new_links
        if concept_id not in gone_concepts
    )
