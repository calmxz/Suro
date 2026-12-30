# Suro

Suro is an adaptive AI tutor. A learner uploads a material, and Suro teaches it until the learner reaches mastery.

## Language

**Learner**:
An adult who uses Suro to understand a material.
_Avoid_: Student, user

**Material**:
A PDF, a set of page photos, or pasted text that a learner gives Suro to teach. Files that a learner gives together count as one material.
_Avoid_: Document, lesson, upload, source

**Topic**:
What a material is about.
_Avoid_: Subject

**Session**:
All of one learner's work on one material, from the upload onward. A session is in progress until the learner reaches mastery of the material, and then it is complete. A session can pause and continue on a later day, and it never closes. A learner can have more than one session in progress.
_Avoid_: Conversation, chat, course

**Step**:
The smallest part of a session that Suro does not cut: one concept's explanation with its practice question, or one reply of Suro to a learner's message. Reading a new material also counts as a step. A verdict in a quiz is not a step, because Suro reads an answer while the learner answers the next question.
_Avoid_: Turn, stage

**Practice question**:
A question that Suro asks while it teaches a concept. Suro uses the answer to adapt its teaching. The answer gets no verdict.
_Avoid_: Check, exercise, drill

**Missing idea**:
An idea that a material assumes and that the learner lacks. It is not a concept of the material, so it has no mastery.
_Avoid_: Prerequisite, background

**Concept**:
One idea in a material that Suro teaches and checks on its own.
_Avoid_: Topic, subject, point

**Objective**:
A group of concepts that Suro teaches together and checks with one quiz. An objective has no mastery of its own.
_Avoid_: Lesson, module, unit

**Mastery criterion**:
Suro's statement of each part that one question asks for. It guides the judge, and the question decides what a complete answer needs. A concept has one mastery criterion for each of its quiz questions. A question that Suro writes later, such as a question for a new try, gets its own mastery criterion.
_Avoid_: Rubric, checklist, pass mark

**Source**:
A page outside the material that a learner can open to check a fact that Suro states.
_Avoid_: Reference, citation, link

**Outside fact**:
A claim about the topic that the material does not state and that a learner could look up. Suro searches for a source for each one. An everyday comparison and an invented example are not outside facts.
_Avoid_: External fact, side fact, enrichment

**Doubted statement**:
A statement of the material that a model believes is false: the check at the start of an objective, the tutor, or the judge names it. A doubt decides nothing, and the learner does not see it. It only picks what Suro searches a source for.
_Avoid_: Flagged statement, suspect statement

**Disputed statement**:
A statement of the material that Suro doubts and shows to the learner on a card. With a checked source, the card has the correction, the learner chooses a version, and the questions on the concept wait for that choice. With no checked source, the card says that Suro could not confirm the statement, and nothing waits.
_Avoid_: Wrong statement, error in the material, source of truth

**Mastery**:
The state in which a learner has shown, by explaining or applying a concept, that they understand it. A concept reaches mastery when the latest verdict on each of its quiz questions is move on, or when its questions in the final assessment end with a move on. After the final assessment, a move on in a new try or in a new check counts too. A learner reaches mastery of a material when every concept that is not skipped and not unavailable has a move on in the final assessment, or in a new try or a new check after it.
_Avoid_: Demonstrated understanding, completion, proficiency

**Not checked**:
The state of a concept before Suro gives a verdict on any answer about it. The concept is not a gap, and it is not at mastery.
_Avoid_: Unknown, new

**Gap**:
A concept that Suro has checked and for which the learner has not reached mastery.
_Avoid_: Weakness, mistake

**Skipped**:
The state of a concept in an objective that the learner removed. Suro does not teach or check it.
_Avoid_: Dropped, excluded

**Unavailable**:
The state of a concept that Suro cannot teach or cannot check because the AI model refused the request. The concept is not a gap, and it is not skipped.
_Avoid_: Blocked, refused, failed

**Quiz**:
The questions that Suro asks at the end of an objective. Each concept in the objective gets one or two questions, and each answer gets a verdict.
_Avoid_: Test, objective check

**Final assessment**:
The new questions that Suro asks on every concept that is not skipped and not unavailable, after every objective has had its quiz. The learner chooses when to take it, and a session is complete only with it. It has the last word on a concept: a move on closes a gap, and a concept that ends it with no move on is a gap.
_Avoid_: Exam, final test

**New check**:
New questions on one concept that the learner asks for after the final assessment, with its rules. It is for any concept of a complete session, and for a gap that no new try can close. It has the last word on the concept, as the final assessment does.
_Avoid_: Retest, second assessment

**Side question**:
Something that a learner asks Suro while the question of a new try is open, with "Ask Suro first". Suro replies, the open question stays open, and no try is used.
_Avoid_: Free message, follow-up question

**Verdict**:
Suro's judgment of one answer in which a learner explains or applies a concept: move on, probe, or reteach.
_Avoid_: Grade, score, result

**Move on**:
The verdict that the answer shows what its question asks about the concept.
_Avoid_: Pass, correct

**Probe**:
The verdict that the learner is on the way to mastery: the answer has no important error, but it is incomplete or vague. An answer that only repeats the material gets no move on: its verdict is a probe or a reteach. The concept is still a gap.
_Avoid_: Partial, almost

**Reteach**:
The verdict that the answer has an important error or shows almost nothing about the concept. The concept is still a gap.
_Avoid_: Fail, wrong

**AI spending cap**:
The most that Suro can spend on AI in one month, for the owner and all learners together.
_Avoid_: Spending cap with no "AI", budget, limit, quota

**Cloud Run cap**:
The most that Suro can spend on Google Cloud Run in one month. It does not cover the database or the file storage.
_Avoid_: Spending cap, server cap, hosting cap

**Learner pool**:
The part of the AI spending cap that all learners share.
_Avoid_: Learner budget, shared budget

**Learner allowance**:
The part of the learner pool that one learner can use in one month.
_Avoid_: Quota, credits, session limit

**Place**:
The right of one learner to start sessions. Suro has a fixed number of places, and a place belongs to one email.
_Avoid_: Slot, seat, spot

**Waitlist**:
The people who asked for a place when Suro was full, in the order they asked. v1 has no waitlist.
_Avoid_: Queue, waiting list
