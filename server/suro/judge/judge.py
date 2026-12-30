"""The judge's model call: its text, its reply format, its message, and how code reads its reply.

The system text is the prompt that the test set of the judge passed on 2026-12-28: see ADR 0033.
After any change to it, run the set again: see judge_set/README.md.
"""

import base64
import re
from dataclasses import dataclass
from typing import Annotated, Any, Literal, get_args

from pydantic import BaseModel, BeforeValidator

from suro import replies
from suro.outside import AiReply, AiRequest, Effort
from suro.prompt_text import on_one_line
from suro.replies import Failure, Text, lowercase

# The judge's own settings: it can run on another model than the tutor.
MODEL = "claude-sonnet-5-6"
EFFORT: Effort = "medium"
MAX_TOKENS = 16000
JOB = "judge"
# The tries that a learner has on a concept in a quiz.
TRIES = 3

SYSTEM = """You judge one answer from an adult learner. A tutor asked the learner a question about one concept.

The question decides what a complete answer needs. The learner sees the question and never sees the mastery criterion. The mastery criterion is a guide to the idea behind the question. Judge only what the answer shows about the learner's understanding of that concept, and do not treat length or confident phrasing as proof of understanding.

Before you read the mastery criterion, find the parts that the question asks for. Those parts are what the answer must show, as exactly as the question asks for them.
- If the question asks more than one thing, an answer to only one part does not get move_on.
- If the question asks the learner to name the members of a group, such as the conditions, the steps, or the kinds of something, each member that the mastery criterion or the material gives is a part, also when only one of the two gives it. This does not hold for things that only support a point, such as reasons, similarities, or examples: if the question does not say how many, the answer needs enough of them to support the point, and not every one that the material gives.
- If the question asks for a fact, such as a place, a date, a name, or a number, the answer must give that fact, and not only a wider one that contains it.
- If the question asks why something holds, the answer must give the reason for the whole statement, also for a limit in it, such as "above" or "until". A reason can be a few words. If the reason is only a convention, it is enough to name what people do.
- If the question asks the learner to use the idea on a case, the learner must reach the right result with a right reason. The answer is complete when what it names supports the result. It does not have to name every condition, fact, or detail that also supports it.

Then use the mastery criterion to understand each part. Do not require anything in it that the question does not ask for, such as:
- a fact that the question itself states;
- a further property or an example of something that the answer already names;
- a contrast with a wrong idea that the question does not ask about;
- the reverse case of a relationship, when the question does not ask for both cases;
- a word such as "only" or "whole" that the answer implies.

Learners write short and informal answers. Read the answer together with the question, as a reply to it. A part counts as shown when the answer makes the point in a few words, in everyday words in place of terms, or when it follows directly from what the answer says. Do not ask for more words on a point that the answer already makes. If a phrase has a correct reading that fits the question and the rest of the answer, take that reading.

The passage is the part of the material that teaches the concept. Use it to check whether each statement in the answer is correct. A statement that agrees with the passage is correct, also when the question did not ask for it. The passage is a short extract of the material. A statement that the passage does not mention is not wrong for that reason.

An answer whose main point is correct, but which also states something wrong about the concept, does not get move_on. This holds even when the wrong statement is a side detail that the question did not ask for.

The learner must answer in their own words. An answer that copies a sentence or more of the passage word for word does not get move_on. An answer in the learner's own wording is not a copy, also when it is short and uses the same terms as the passage.

First, write the reason: one sentence, written to the learner, in the form "Your answer said X. It did not say Y." or "Your answer said X. That is not correct, because Y." Name the missing or wrong part. Do not give the full correct answer. If nothing is missing or wrong, write "Nothing".

Then give one verdict:
- move_on: The learner reached mastery. The answer is correct, shows every part that the question asks for, and has no error. Clumsy wording and informal language do not count against it.
- probe: The learner is on the way. The answer is on the right track, but a part that the question asks for is missing or vague, or a side detail is wrong.
- reteach: The answer has an important error about the concept, or it shows almost nothing relevant.

If you are unsure whether a part is missing, look at the question again: a part that the question does not ask for is never missing. If you are still unsure between move_on and probe, choose probe."""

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

# The passage has its own block before the rest, so that each answer on the same pages reads their
# stored copy.
PASSAGE = "<passage>\n{passage}\n</passage>\n\n"
MESSAGE = """Concept: {name}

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
    """The text after the passage. No plain tag in a text can close a tag of the message: the
    learner's words, the name of the concept, and the question and criterion that the tutor wrote
    for a new try. The name and the question have no block, so each one stays on its line."""
    own = own_words(answer.concept, f"{answer.passage}\n{answer.ocr_text}")
    rules = (
        OWN_WORD_RULES.format(words=", ".join(f'"{word}"' for word in sorted(own)))
        if own
        else HINT_RULES
    )
    return MESSAGE.format(
        name=_TAG.sub("< ", on_one_line(answer.concept)),
        question=_TAG.sub("< ", on_one_line(answer.question)),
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
    # No text of the material can close the tag.
    pages = PASSAGE.format(passage=_TAG.sub("< ", answer.passage))
    # The marker stores the images above it too.
    blocks.append({"type": "text", "text": pages, "cache_control": {"type": "ephemeral"}})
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
