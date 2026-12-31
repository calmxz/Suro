"""The split: one AI call that turns a material into objectives, concepts, and quiz questions.

The prompt and the schema are form a of the test of 2026-12-03 (issue #32), word for word, but for
the rule on the language, the rule for a mastery criterion, and the rule against a question that
gives away the answer to another one: see ADR 0021, ADR 0033, and ADR 0015.
"""

import logging
from collections import Counter
from collections.abc import Collection
from typing import Literal, get_args

from pydantic import BaseModel

from suro.database import Database
from suro.ledger import ask
from suro.material.intake import TEXT_PAGES
from suro.material.text_layer import never_guess
from suro.outside import AiRequest, OutsideServices
from suro.replies import Text, UnusableReply, parsed

log = logging.getLogger(__name__)

MODEL = "claude-sonnet-5-5"
EFFORT = "high"
# Thinking counts toward the limit, so it leaves room for the thinking and the whole JSON.
# Sonnet 5.6 needs room for about twice the expected output, and a split on Sonnet 5.5 has written
# 41,718 tokens.
# This is the most that the model allows. #210 measures whether a lower limit is enough.
MAX_TOKENS = 128_000

Kind = Literal["fact_or_definition", "idea", "procedure_or_calculation"]
QuestionType = Literal["explain", "apply", "work_a_problem", "compare", "choose_and_give_reason"]
KINDS = list(get_args(Kind))
QUESTION_TYPES = list(get_args(QuestionType))

SYSTEM = (
    "You work on a study material for a tutoring system for adult learners. "
    "The instructions follow the material."
)

# How to write a mastery criterion, for every call that writes one. It follows the short answer.
CRITERION_RULE = """read the question that you wrote again, and write what an answer to it must show. The criterion holds each part that the question asks for, and nothing that it does not ask for, also when the short answer says more. If the question asks for one thing, the criterion is one claim. If it asks for more, such as two cases, or all the conditions of something, the criterion names each of them. Write it as one sentence. An answer either shows a part or does not. Ask for a part only as exactly as the question does. Leave out what the question already states, examples, secondary points, and details. Do not use degree words such as "fully", "partly", "clearly", or "in detail". A judge uses the criterion for this question only."""

INSTRUCTIONS = f"""You prepare a study material for a tutor of adult learners. Read the attached material and split it into objectives and concepts. The tutor teaches one concept at a time. A quiz then asks the questions that you write, word for word, and a judge checks each learner answer against the mastery criterion of that one question.

Use only the material. Ignore reference lists, navigation text, review questions, and exercises.

Write every text in the language of the material, whatever language that is. If the material mixes languages, mix them in the same way.

Session name
- In session_name, write a name of 2 to 6 words that tells the learner what this material is about.

Objectives
- An objective is a group of concepts that the tutor teaches together and checks with one quiz.
- If the material states its own objectives (for example a "learning objectives" list at the start of a section), use them and keep their meaning. Set from_material to true for each. Copy every stated objective that you found into stated_objectives_found, word for word.
- Write your own objectives only where the material states none.
- Each objective has 2 to 6 concepts. If a stated objective gives only one concept, join it to a neighbor objective. If it gives more than 6, split it in two.
- In builds_on, list the ids of concepts from earlier objectives that a learner needs before this objective. Leave it empty if there are none.

Concepts
- A concept is one idea that the tutor can teach and check on its own.
- The whole material has at most 30 concepts. For a long material, make each concept a broader idea.

For each concept, fill the fields in this order.

1. kind: the kind of knowledge.
   - fact_or_definition: a fact to know or a term to define.
   - idea: an idea that the learner can use to explain or to predict something.
   - procedure_or_calculation: steps to follow or a calculation to do.
2. pages: the pages of the file where the material teaches the concept. Page 1 is the first page of the file, whatever number is printed on it.
3. quote: the one passage that states the concept best. Copy one continuous run of text, word for word, of at most 60 words. Do not shorten it with "...". The passage must be on one of the pages.
4. questions: the quiz questions that check the concept. The learner answers in their own words, without the material.
   - A fact_or_definition gets one question.
   - An idea or a procedure_or_calculation gets two questions of two different types.
   - The types are explain, apply, work_a_problem, compare, and choose_and_give_reason.
   - For work_a_problem, put every number that the learner needs in the question. Use only numbers that the material states. If a problem needs a number that the material does not give, choose another type.
   - No quiz question states a rule, a fact, or a result that another quiz question of the material asks for. This also holds for the questions of two different concepts.
   For each question, fill these fields too.
   - short_answer: a correct answer to this question in 2 or 3 sentences. Use only the material.
   - mastery_criterion: {CRITERION_RULE}

Conflicts
- In conflicts, list each statement on which parts of the material disagree with each other. Leave it empty if there are none.

Give ids as O1, O2, ... for objectives and C1, C2, ... for concepts, numbered across the whole material."""

TASK = "Split this material."

_QUESTION = {
    "type": "object",
    "properties": {
        "type": {"type": "string", "enum": QUESTION_TYPES},
        "question": {"type": "string"},
        "short_answer": {"type": "string"},
        "mastery_criterion": {"type": "string"},
    },
    "required": ["type", "question", "short_answer", "mastery_criterion"],
    "additionalProperties": False,
}

CONCEPT_SCHEMA = {
    "type": "object",
    "properties": {
        "id": {"type": "string"},
        "name": {"type": "string"},
        "kind": {"type": "string", "enum": KINDS},
        "pages": {"type": "array", "items": {"type": "integer"}},
        "quote": {"type": "string"},
        "questions": {"type": "array", "items": _QUESTION},
    },
    "required": ["id", "name", "kind", "pages", "quote", "questions"],
    "additionalProperties": False,
}

SCHEMA = {
    "type": "object",
    "properties": {
        "session_name": {"type": "string"},
        "material_states_objectives": {"type": "boolean"},
        "stated_objectives_found": {"type": "array", "items": {"type": "string"}},
        "objectives": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "title": {"type": "string"},
                    "from_material": {"type": "boolean"},
                    "builds_on": {"type": "array", "items": {"type": "string"}},
                    "concepts": {
                        "type": "array",
                        "items": CONCEPT_SCHEMA,
                    },
                },
                "required": ["id", "title", "from_material", "builds_on", "concepts"],
                "additionalProperties": False,
            },
        },
        "conflicts": {"type": "array", "items": {"type": "string"}},
        "notes": {"type": "string"},
    },
    "required": [
        "session_name",
        "material_states_objectives",
        "stated_objectives_found",
        "objectives",
        "conflicts",
        "notes",
    ],
    "additionalProperties": False,
}


class Question(BaseModel):
    type: QuestionType
    question: Text
    short_answer: Text
    mastery_criterion: Text


class Concept(BaseModel):
    id: Text
    name: Text
    kind: Kind
    pages: list[int]
    quote: Text
    questions: list[Question]


class Objective(BaseModel):
    id: Text
    title: Text
    from_material: bool
    builds_on: list[Text]
    concepts: list[Concept]


class Split(BaseModel):
    session_name: Text
    objectives: list[Objective]
    conflicts: list[Text]


class SplitRefused(Exception):
    """The model refused the split. The learner can try it again."""


async def split(
    database: Database,
    outside: OutsideServices,
    *,
    learner_id: int,
    material_id: int,
    file_id: str,
    pasted_text: bool,
    scans: list[int],
) -> Split:
    """Runs the split on an uploaded material. It raises SplitRefused, or UnusableReply.

    A split that does not fit in the reply raises MaterialTooLong, which is an UnusableReply.
    """
    request = AiRequest(
        job="split",
        model=MODEL,
        effort=EFFORT,
        system=SYSTEM,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "document", "source": {"type": "file", "file_id": file_id}},
                    {
                        "type": "text",
                        "text": INSTRUCTIONS
                        + "\n\n"
                        + TASK
                        + (TEXT_PAGES if pasted_text else "")
                        + never_guess(scans),
                    },
                ],
            }
        ],
        output_schema=SCHEMA,
        max_tokens=MAX_TOKENS,
    )
    reply = await ask(
        database,
        outside,
        request,
        learner_id=learner_id,
        material_id=material_id,
        after_refusal="offered_try_again",
    )
    if reply.stop_reason == "refusal":
        raise SplitRefused
    result = parsed(reply, "split", Split)
    if not any(o.concepts for o in result.objectives):
        raise UnusableReply("the split has no concepts")
    return result


def without_left_out(result: Split, page_count: int, left_out: set[int]) -> Split:
    """The split with only the pages of each concept that Suro reads. It raises UnusableReply.

    A page outside the material does not fit the column, and Suro does not teach a left-out
    page: the broken rules name both. A concept on left-out pages only goes, and so does an
    objective that loses all its concepts.
    """
    objectives = []
    for o in result.objectives:
        concepts = []
        for c in o.concepts:
            named = [p for p in c.pages if 1 <= p <= page_count]
            pages = [p for p in named if p not in left_out]
            # A concept that names no page of the material stays, with its broken rule.
            if pages or not named:
                concepts.append(c.model_copy(update={"pages": pages}))
        if concepts or not o.concepts:
            objectives.append(o.model_copy(update={"concepts": concepts}))
    if not any(o.concepts for o in objectives):
        raise UnusableReply("the split has no concepts on pages that Suro could read")
    return result.model_copy(update={"objectives": objectives})


def broken_rules(
    result: Split,
    page_count: int,
    left_out: set[int],
    *,
    in_any_order: Collection[str] = (),
) -> list[str]:
    """The rules of the split that this reply breaks. Suro saves the split anyway.

    An objective can build on the concepts in_any_order wherever they are.
    """
    broken = []
    concepts = [c for o in result.objectives for c in o.concepts]
    if len(concepts) > 30:
        broken.append(f"The material has {len(concepts)} concepts, more than 30.")
    ids = Counter(c.id for c in concepts)
    broken.extend(f"{i} is the id of {n} concepts." for i, n in ids.items() if n > 1)
    earlier: set[str] = set()
    for objective in result.objectives:
        if not 2 <= len(objective.concepts) <= 6:
            broken.append(f"{objective.id} has {len(objective.concepts)} concepts, not 2 to 6.")
        for concept_id in objective.builds_on:
            if concept_id in in_any_order:
                continue
            if concept_id not in ids:
                broken.append(f"{objective.id} builds on {concept_id}, which no concept has.")
            elif concept_id not in earlier:
                broken.append(f"{objective.id} builds on {concept_id}, which is not earlier.")
        for c in objective.concepts:
            words = len(c.quote.split())
            if not 1 <= words <= 60:
                broken.append(f"{c.id} has a quote of {words} words, not 1 to 60.")
            if not c.pages or any(not 1 <= page <= page_count for page in c.pages):
                broken.append(f"{c.id} names the pages {c.pages}, not pages 1 to {page_count}.")
            if named := sorted(set(c.pages) & left_out):
                broken.append(
                    f"{c.id} names the pages {c.pages}, and Suro left out the pages {named}."
                )
            types = [q.type for q in c.questions]
            if c.kind == "fact_or_definition":
                if len(types) != 1:
                    broken.append(f"{c.id} is a fact with {len(types)} questions, not 1.")
            elif len(types) != 2 or types[0] == types[1]:
                broken.append(f"{c.id} is {c.kind} with the questions {types}, not 2 types.")
        earlier.update(c.id for c in objective.concepts)
    if broken:
        log.warning("The split of material breaks %d rules: %s", len(broken), broken)
    return broken
