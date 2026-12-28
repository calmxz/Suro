"""The judge's model call: its text, its reply format, its message, and how code reads its reply.

The system text is the prompt that the judge test of 2026-12-04 ran: system("v4") in critfix.py
on the branch prototype/material-split. See ADR 0004. Never reword it.
"""

import base64
import re
from dataclasses import dataclass
from typing import Annotated, Any, Literal, get_args

from pydantic import BaseModel, BeforeValidator

from suro import replies
from suro.outside import AiReply, AiRequest, Effort
from suro.replies import Failure, Text, lowercase

# The judge's own settings: it can run on another model than the tutor.
MODEL = "claude-sonnet-5-6"
EFFORT: Effort = "medium"
MAX_TOKENS = 16000
JOB = "judge"
# The tries that a learner has on a concept in a quiz.
TRIES = 3

SYSTEM = 'You judge one answer from an adult learner. A tutor asked the learner a question about one concept.\n\nThe mastery criterion states the core idea that an answer must show. Judge only what the answer shows about the learner\'s understanding of that concept. Do not ask for details beyond the mastery criterion, and do not treat length or confident phrasing as proof of understanding.\n\nAn answer whose main point is correct, but which also states something wrong about the concept, does not get move_on. This holds even when the wrong statement is a side detail that the question did not ask for.\n\nIf the question asks more than one thing, an answer to only one part does not get move_on.\n\nRead the question before the mastery criterion. The learner sees the question and never sees the mastery criterion. Require a part of the mastery criterion only if a correct answer to the question, as asked, must state it. Do not require any of these:\n- a fact that the question itself states;\n- a contrast with a wrong idea that the question does not ask about;\n- the reverse case of a relationship, when the question does not ask for both cases;\n- a word such as "only" or "whole" that the answer implies.\n\nThe passage is the part of the material that teaches the concept. Use it to check whether each statement in the answer is correct. A statement that agrees with the passage is correct, also when the question did not ask for it.\n\nThe learner must answer in their own words. An answer that copies a sentence or more of the passage word for word does not get move_on. An answer in the learner\'s own wording is not a copy, also when it is short and uses the same terms as the passage.\n\nUse the passage only to check whether a statement in the answer is wrong. Never require a detail from the passage that the mastery criterion does not state. The passage is a short extract of the material. A statement that the passage does not mention is not wrong for that reason.\n\nFirst, write the reason: one sentence, written to the learner, in the form "Your answer said X. It did not say Y." or "Your answer said X. That is not correct, because Y." Name the missing or wrong part. Do not give the full correct answer. If nothing is missing or wrong, write "Nothing".\n\nThen give one verdict:\n- move_on: The learner reached mastery. The answer is correct, shows every required part of the mastery criterion, and has no error. Clumsy wording and informal language do not count against it.\n- probe: The learner is on the way. The answer is on the right track, but a required part of the mastery criterion is missing or vague, or a side detail is wrong.\n- reteach: The answer has an important error about the concept, or it shows almost nothing relevant.\n\nIf you are unsure between move_on and probe, choose probe.'

Verdict = Literal["move_on", "probe", "reteach"]
# A judge call that gave no verdict.
JudgeFailure = Failure

# The reason comes first, as in the test. The tutor reads the reason, and the learner the hint.
SCHEMA = {
    "type": "object",
    "properties": {
        "reason": {"type": "string"},
        "verdict": {"type": "string", "enum": list(get_args(Verdict))},
        "hint": {"type": "string"},
    },
    "required": ["reason", "verdict", "hint"],
    "additionalProperties": False,
}

MESSAGE = """Concept: {name}

<passage>
{passage}
</passage>

The tutor asked: {question}

<criterion>
{criterion}
</criterion>

The learner answered:
<answer>
{answer}
</answer>

This is try {try_number} of {tries} on this concept.

{hint}"""

# The hint says more with each try, and never the full answer: see ADR 0017.
FIRST_HINT = (
    "Last, write the hint: one sentence to the learner that says where the answer falls short, "
    "and does not say what fills it."
)
LATER_HINT = (
    "Last, write the hint: one sentence to the learner with a stronger hint that names the "
    "missing part."
)
# What the learner reads in place of a hint that is empty, or that holds "mastery" or "gap"
# where the concept does not use the word.
PLAIN_HINT = "Your answer did not show the whole idea yet."
_NO_FULL_ANSWER = (
    "If the hint names the passage, call it the learner's own material, in the language of the "
    'hint: in English, "your material". '
    'Never state the full correct answer in the hint, and never use the words "mastery" or "gap"'
)
_MOVE_ON = 'If the verdict is move_on, write "Nothing".'
HINT_RULES = f"{_NO_FULL_ANSWER}. {_MOVE_ON}"
# See ADR 0021.
HINT_LANGUAGE = (
    "Write the hint in the language of the learner's answer, whatever language that is: an English "
    "answer gets an English hint, and an answer that mixes languages gets the same mix. If the "
    "answer shows no language, such as a number, use the language of the question."
)
# HINT_RULES for a concept whose name or passage holds one of the words: see #125.
OWN_WORD_RULES = (
    _NO_FULL_ANSWER + ", with one exception. The name or the passage of this concept holds "
    "these words: {words}. The hint may use these words, and only in the meaning that the "
    "concept gives them. " + _MOVE_ON
)

# The learner never reads these words. A whole word only: "gaps" yes, "gaping" no.
_HIDDEN_WORDS = re.compile(r"\b(?:master\w*|gaps?)\b", re.IGNORECASE)


def hidden_words(text: str) -> set[str]:
    return {word.lower() for word in _HIDDEN_WORDS.findall(text)}


def own_words(concept: str, passage: str) -> set[str]:
    """The concept's own words: the hidden words that its name or passage holds."""
    return hidden_words(f"{concept}\n{passage}")


def holds_hidden_word(text: str, own: set[str]) -> bool:
    """The text holds a hidden word that is not one of the concept's own words.

    A final "s" does not count: "gaps" is the own word "gap".
    """
    allowed = {word.removesuffix("s") for word in own}
    return any(word.removesuffix("s") not in allowed for word in hidden_words(text))


# A tag of the message inside a text that it holds, such as </answer>.
_TAG = re.compile(r"<(?=\s*/?\s*(?:answer|criterion|passage)\b)", re.IGNORECASE)


@dataclass(frozen=True)
class AnswerToJudge:
    """What the judge reads for one answer: the answer and its question, criterion and passage."""

    concept: str
    passage: str
    question: str
    criterion: str
    answer: str
    try_number: int
    # The text that the OCR read on the pages that the judge gets as images. Only code reads it.
    ocr_text: str = ""
    # The number and the JPEG of each such page.
    images: tuple[tuple[int, bytes], ...] = ()


# The text of a page that the judge gets as an image, in the passage.
SEE_IMAGE = (
    "This page is the image above. Never guess at a word or a number that you cannot read there, and "
    "do not hold it against the answer."
)


def passage(pages: list[tuple[int, str]], quote: str) -> str:
    """The text of the readable pages of a concept in page order, or its quote if it has none."""
    if not pages:
        return quote
    return "\n\n".join(f"[page {number}]\n{text}" for number, text in sorted(pages))


def message(answer: AnswerToJudge) -> str:
    """The one text of the request. No text in it can close a tag: the learner's words, the
    material, and the question and criterion that the tutor wrote for a new try."""
    own = own_words(answer.concept, f"{answer.passage}\n{answer.ocr_text}")
    rules = (
        OWN_WORD_RULES.format(words=", ".join(f'"{word}"' for word in sorted(own)))
        if own
        else HINT_RULES
    )
    return MESSAGE.format(
        name=answer.concept,
        passage=_TAG.sub("< ", answer.passage),
        question=_TAG.sub("< ", answer.question),
        criterion=_TAG.sub("< ", answer.criterion),
        answer=_TAG.sub("< ", answer.answer),
        try_number=answer.try_number,
        tries=TRIES,
        hint=" ".join((FIRST_HINT if answer.try_number == 1 else LATER_HINT, HINT_LANGUAGE, rules)),
    )


def content(answer: AnswerToJudge) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for number, image in answer.images:
        data = base64.b64encode(image).decode()
        source = {"type": "base64", "media_type": "image/jpeg", "data": data}
        blocks.append({"type": "text", "text": f"Page {number} of the passage is this image:"})
        blocks.append({"type": "image", "source": source})
    return [*blocks, {"type": "text", "text": message(answer)}]


def request(answer: AnswerToJudge) -> AiRequest:
    return AiRequest(
        job=JOB,
        model=MODEL,
        effort=EFFORT,
        system=SYSTEM,
        messages=[{"role": "user", "content": content(answer)}],
        output_schema=SCHEMA,
        max_tokens=MAX_TOKENS,
        cache_system=True,
    )


class JudgeReply(BaseModel):
    reason: Text
    verdict: Annotated[Verdict, BeforeValidator(lowercase)]
    # A reply with no hint still gives a usable verdict.
    hint: Text = ""


def read(reply: AiReply) -> JudgeReply | JudgeFailure:
    """The verdict with its reason and hint, or the failure of the call."""
    return replies.read_small(reply, JOB, JudgeReply)
