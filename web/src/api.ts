import type { components, operations, paths } from './api.gen.ts';
import { inTime } from './asking.ts';

const serverUrl = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';
export const noAnswer = 'Suro did not answer. Try again.';
// Not "Try again": the work can still run on the server, and a second request with no ID would pay
// twice.
export const unreachable = 'Suro did not answer. Reload the page later.';
// Cloudflare Access answers with a redirect to its sign-in, which only a new page can follow. A
// reload deletes typed text, and a sign-in in another tab counts for this one too.
const signInEnded =
  'Your sign-in has ended. Reload the page to sign in again. To keep what you typed, sign in again in a new tab first, and then send it here.';
// The tries of a concept that is not explained yet. `TRIES` in `server/suro/judge/judge.py` is the source.
export const TRIES = 3;

export type Material = components['schemas']['MaterialView'];
export type UnreadablePage = components['schemas']['UnreadablePage'];
export type Teaching = components['schemas']['TeachingView'];
export type PracticeType = Material['question_types'][number];
export type PanelConcept = components['schemas']['PanelConcept'];
export type QuizQuestion = components['schemas']['QuizQuestionView'];
type TutorEvent = operations['sendMessage']['responses'][200]['itemContent']['application/jsonl'];
/** How a streamed reply ends: Suro saved it, or Suro saved nothing. */
export type ReplyEnd = Exclude<TutorEvent, { type: 'text' | 'restarted' }>;
/** Gets each piece of a reply. The first piece of a reply that starts again replaces the others. */
type OnText = (text: string, isNew: boolean) => void;
type Started = components['schemas']['MaterialStarted'];
type Given = components['schemas']['MaterialGiven'];
export type Session = components['schemas']['SessionView'];

/** The reply of the server, or its message about why it refused the request. */
export type Answer<T> = { ok: true; value: T } | { ok: false; message: string };

type Path =
  | keyof paths
  | `/api/materials/${number}`
  | `/api/materials/${number}/${'continue' | 'split-again' | 'name' | 'archived'}`
  | `/api/materials/${number}/objectives/${'order' | 'removed' | 'question-types' | 'change' | 'know'}`
  | `/api/materials/${number}/readings/${number | 'skip-all'}`
  | `/api/materials/${number}/teaching`
  | `/api/materials/${number}/teaching/${'start' | 'messages' | 'offer'}`
  | `/api/materials/${number}/quiz/${'start' | 'answers' | 'read-again' | 'break'}`
  | `/api/materials/${number}/assessment/${'start' | 'check' | 'answers' | 'read-again'}`
  | `/api/materials/${number}/gap/${'work' | 'explain' | 'again' | 'ask' | 'answers' | 'later'}`;

async function ask(path: Path, init?: RequestInit): Promise<Response> {
  return fetch(`${serverUrl}${path}`, { ...init, redirect: 'manual' });
}

/** The server's message about why it refused the request. It throws for any other failure. */
async function refusal(response: Response): Promise<{ ok: false; message: string }> {
  if (response.type === 'opaqueredirect') {
    return { ok: false, message: signInEnded };
  }
  const body: unknown = await response.json().catch(() => null);
  if (typeof body === 'object' && body !== null && 'detail' in body) {
    if (typeof body.detail === 'string') {
      return { ok: false, message: body.detail };
    }
  }
  throw new Error(`The server answered with status ${response.status}.`);
}

async function send<T>(path: Path, init?: RequestInit): Promise<Answer<T>> {
  const response = await ask(path, init);
  if (!response.ok) {
    return refusal(response);
  }
  // It throws when the reply breaks off, as when the connection breaks: the request is lost.
  const body: unknown = await response.json();
  // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- The type comes from the server's own schema.
  return { ok: true, value: body as T };
}

/** Reads from the server. It throws when no answer comes in time, so no screen waits forever. */
async function read<T>(path: Path): Promise<Answer<T>> {
  return inTime(send<T>(path));
}

/**
 * Sends a request whose reply is newline-delimited JSON, and passes on each piece of text as it
 * arrives. It resolves with the last event that is not text, or null when there is none, and
 * throws when the connection breaks.
 */
async function stream(
  path: Path,
  init: RequestInit,
  onText: OnText,
): Promise<Answer<ReplyEnd | null>> {
  const response = await ask(path, init);
  if (!response.ok) {
    return refusal(response);
  }
  if (response.body === null) {
    throw new Error('The reply has no body.');
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  // A line can arrive in two chunks, and a chunk can hold several lines.
  let rest = '';
  let end: ReplyEnd | null = null;
  const pass = (line: string) => {
    if (line.trim() === '') {
      return;
    }
    // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- The type comes from the server's own schema.
    const event = JSON.parse(line) as TutorEvent;
    if (event.type === 'text' || event.type === 'restarted') {
      onText(event.text, event.type === 'restarted');
    } else {
      end = event;
    }
  };
  for (;;) {
    const { done, value } = await reader.read();
    if (done) {
      break;
    }
    const lines = (rest + value).split('\n');
    rest = lines.pop() ?? '';
    lines.forEach(pass);
  }
  pass(rest);
  return { ok: true, value: end };
}

export async function givePdf(file: File): Promise<Answer<Given>> {
  const form = new FormData();
  form.append('file', file);
  return send('/api/materials/pdf', { method: 'POST', body: form });
}

export async function giveText(text: string): Promise<Answer<Given>> {
  const body = JSON.stringify({ text } satisfies components['schemas']['PastedText']);
  const headers = { 'Content-Type': 'application/json' };
  return send('/api/materials/text', { method: 'POST', body, headers });
}

/** Gives photos of pages, in the order of the pages. */
export async function givePhotos(photos: Array<Blob>): Promise<Answer<Given>> {
  const form = new FormData();
  photos.forEach((photo, index) => form.append('files', photo, `page-${index + 1}.jpg`));
  return send('/api/materials/photos', { method: 'POST', body: form });
}

/** Reads on without the pages that Suro could not read, or with them as pictures. */
export async function continueMaterial(
  id: number,
  useAsPictures: boolean,
): Promise<Answer<Started>> {
  const choice = { use_as_pictures: useAsPictures } satisfies components['schemas']['Continue'];
  return post(`/api/materials/${id}/continue`, choice);
}

/** Tries only the split of the material again. */
export async function splitAgain(id: number): Promise<Answer<Started>> {
  return send(`/api/materials/${id}/split-again`, { method: 'POST' });
}

export async function getMaterial(id: number): Promise<Answer<Material>> {
  return read(`/api/materials/${id}`);
}

/** A POST with a JSON body, and with the ID of a request that can get lost. */
function postOf(value: object, messageId?: string): RequestInit {
  const type = { 'Content-Type': 'application/json' };
  const headers = messageId === undefined ? type : { ...type, 'Message-Id': messageId };
  return { method: 'POST', body: JSON.stringify(value), headers };
}

async function post<T>(path: Path, value: object, messageId?: string): Promise<Answer<T>> {
  return send(path, postOf(value, messageId));
}

/** The learner's sessions, the newest first. */
export async function listSessions(): Promise<Answer<Array<Session>>> {
  return read('/api/materials');
}

/** Names a session. The reply is the new list, as for each act on a session. */
export async function renameSession(id: number, name: string): Promise<Answer<Array<Session>>> {
  const body = { name } satisfies components['schemas']['NewName'];
  return post(`/api/materials/${id}/name`, body);
}

/** Puts a session in the archive, or brings it back. */
export async function archiveSession(
  id: number,
  archived: boolean,
): Promise<Answer<Array<Session>>> {
  const body = { archived } satisfies components['schemas']['Archived'];
  return post(`/api/materials/${id}/archived`, body);
}

/** Deletes everything of a session. */
export async function deleteSession(id: number): Promise<Answer<Array<Session>>> {
  return send(`/api/materials/${id}`, { method: 'DELETE' });
}

/** The learner's order: every objective of the material once, also the removed ones. */
export async function orderObjectives(id: number, ids: Array<number>): Promise<Answer<Material>> {
  const body = { objective_ids: ids } satisfies components['schemas']['ObjectiveOrder'];
  return post(`/api/materials/${id}/objectives/order`, body);
}

/** Removes an objective, or puts it back. */
export async function removeObjective(
  id: number,
  objectiveId: number,
  removed: boolean,
): Promise<Answer<Material>> {
  const body = {
    objective_id: objectiveId,
    removed,
  } satisfies components['schemas']['RemovedObjective'];
  return post(`/api/materials/${id}/objectives/removed`, body);
}

/** The types of practice question that the learner prefers. */
export async function preferQuestionTypes(
  id: number,
  types: Array<PracticeType>,
): Promise<Answer<Material>> {
  const body = { types } satisfies components['schemas']['PreferredTypes'];
  return post(`/api/materials/${id}/objectives/question-types`, body);
}

export type SeenAnswer = components['schemas']['SeenAnswer'];
/** An answer on a reading that the learner gave, with the text for "typed". */
export type GivenAnswer = SeenAnswer & { answer: NonNullable<SeenAnswer['answer']> };

/**
 * The learner's answer to a question on a reading. Seen is the answer that it replaces: Suro refuses
 * the new one when it has another answer by then. It throws when no reply comes in time, because the
 * next click waits for it.
 */
export async function answerReading(
  id: number,
  readingId: number,
  { answer, typed }: GivenAnswer,
  seen: SeenAnswer,
): Promise<Answer<Material>> {
  // Only these fields: the seen answer can be a whole reading.
  const body = {
    answer,
    typed,
    seen: { answer: seen.answer, typed: seen.typed },
  } satisfies components['schemas']['ReadingAnswer'];
  return inTime(post(`/api/materials/${id}/readings/${readingId}`, body));
}

/** Skips each question on a reading that has no answer. It throws as answerReading does. */
export async function skipReadings(id: number): Promise<Answer<Material>> {
  return inTime(send(`/api/materials/${id}/readings/skip-all`, { method: 'POST' }));
}

/** The address of the part of the page that a question on a reading is about. */
export function readingPicture(id: number, readingId: number): string {
  return `${serverUrl}/api/materials/${id}/readings/${readingId}/picture`;
}

/** Asks Suro to change the objectives. Suro works on it after the reply. */
export async function changeObjectives(
  id: number,
  messageId: string,
  text: string,
): Promise<Answer<Material>> {
  const body = { text } satisfies components['schemas']['RequestedChange'];
  return post(`/api/materials/${id}/objectives/change`, body, messageId);
}

/** Opens the quiz of an objective with no teaching. */
export async function knowObjective(id: number, objectiveId: number): Promise<Answer<Teaching>> {
  const body = { objective_id: objectiveId } satisfies components['schemas']['KnownObjective'];
  return post(`/api/materials/${id}/objectives/know`, body);
}

export async function getTeaching(id: number): Promise<Answer<Teaching>> {
  return read(`/api/materials/${id}/teaching`);
}

/** Starts the first objective, or the next one after a quiz. Streams the tutor's first reply. */
export async function startTeaching(
  id: number,
  messageId: string,
  onText: OnText,
): Promise<Answer<ReplyEnd | null>> {
  const headers = { 'Message-Id': messageId };
  return stream(`/api/materials/${id}/teaching/start`, { method: 'POST', headers }, onText);
}

/** Streams the tutor's reply to the learner's message. */
export async function sendMessage(
  id: number,
  messageId: string,
  text: string,
  onText: OnText,
): Promise<Answer<ReplyEnd | null>> {
  const body = { text } satisfies components['schemas']['LearnerMessage'];
  return stream(`/api/materials/${id}/teaching/messages`, postOf(body, messageId), onText);
}

/** The learner takes the quiz now, or goes on learning. */
export async function answerQuizOffer(id: number, accept: boolean): Promise<Answer<Teaching>> {
  const body = JSON.stringify({ accept } satisfies components['schemas']['OfferAnswer']);
  const headers = { 'Content-Type': 'application/json' };
  return send(`/api/materials/${id}/teaching/offer`, { method: 'POST', body, headers });
}

/** Starts the quiz after the teaching of the objective ended. */
export async function startQuiz(id: number): Promise<Answer<Teaching>> {
  return send(`/api/materials/${id}/quiz/start`, { method: 'POST' });
}

/** Saves the answer to the open quiz question. Suro reads it after the reply. */
export async function answerQuiz(
  id: number,
  messageId: string,
  questionId: number,
  text: string,
): Promise<Answer<Teaching>> {
  const answer = {
    question_id: questionId,
    text,
  } satisfies components['schemas']['QuizAnswerBody'];
  return post(`/api/materials/${id}/quiz/answers`, answer, messageId);
}

/** Suro reads again each answer whose reading broke off. */
export async function readQuizAgain(id: number): Promise<Answer<Teaching>> {
  return send(`/api/materials/${id}/quiz/read-again`, { method: 'POST' });
}

/**
 * Starts the final assessment on the next objective, or gets the question that it needs. The reply
 * streams only its end.
 */
export async function startAssessment(
  id: number,
  messageId: string,
  onText: OnText,
): Promise<Answer<ReplyEnd | null>> {
  const headers = { 'Message-Id': messageId };
  return stream(`/api/materials/${id}/assessment/start`, { method: 'POST', headers }, onText);
}

/** Starts a new check of a concept, after the final assessment. The reply streams only its end. */
export async function checkAgain(
  id: number,
  messageId: string,
  conceptId: number,
  onText: OnText,
): Promise<Answer<ReplyEnd | null>> {
  const body = { concept_id: conceptId } satisfies components['schemas']['ConceptToCheck'];
  return stream(`/api/materials/${id}/assessment/check`, postOf(body, messageId), onText);
}

/** Saves the answer to the open question of the final assessment. */
export async function answerAssessment(
  id: number,
  messageId: string,
  questionId: number,
  text: string,
): Promise<Answer<Teaching>> {
  const answer = {
    question_id: questionId,
    text,
  } satisfies components['schemas']['AssessmentAnswerBody'];
  return post(`/api/materials/${id}/assessment/answers`, answer, messageId);
}

/** Suro reads again each answer of the final assessment whose reading broke off. */
export async function readAssessmentAgain(id: number): Promise<Answer<Teaching>> {
  return send(`/api/materials/${id}/assessment/read-again`, { method: 'POST' });
}

/** The learner takes a break after a quiz. To go on, they start the next objective. */
export async function takeBreak(id: number): Promise<Answer<Teaching>> {
  return send(`/api/materials/${id}/quiz/break`, { method: 'POST' });
}

/** The learner works on a concept that is not explained yet. */
export async function workOnGap(id: number, conceptId: number): Promise<Answer<Teaching>> {
  const body = JSON.stringify({
    concept_id: conceptId,
  } satisfies components['schemas']['GapChoice']);
  const headers = { 'Content-Type': 'application/json' };
  return send(`/api/materials/${id}/gap/work`, { method: 'POST', body, headers });
}

/** Streams the tutor's new explanation of the concept. Text null: the learner skips. */
export async function explainGap(
  id: number,
  messageId: string,
  conceptId: number,
  text: string | null,
  onText: OnText,
): Promise<Answer<ReplyEnd | null>> {
  const unclear = { concept_id: conceptId, text } satisfies components['schemas']['Unclear'];
  return stream(`/api/materials/${id}/gap/explain`, postOf(unclear, messageId), onText);
}

/**
 * Streams the tutor's reply on a concept after a refusal: Suro explains it, or asks a new question
 * in place of one whose answer it could not check.
 */
export async function tryAgain(
  id: number,
  messageId: string,
  conceptId: number,
  onText: OnText,
): Promise<Answer<ReplyEnd | null>> {
  const body = { concept_id: conceptId } satisfies components['schemas']['GapChoice'];
  return stream(`/api/materials/${id}/gap/again`, postOf(body, messageId), onText);
}

/** Streams the tutor's reply to a side question. The question of the try stays open. */
export async function askFirst(
  id: number,
  messageId: string,
  questionId: number,
  text: string,
  onText: OnText,
): Promise<Answer<ReplyEnd | null>> {
  const asked = { question_id: questionId, text } satisfies components['schemas']['SideQuestion'];
  return stream(`/api/materials/${id}/gap/ask`, postOf(asked, messageId), onText);
}

/** Saves the answer to the question of the try. Suro reads it after the reply. */
export async function answerGap(
  id: number,
  messageId: string,
  questionId: number,
  text: string,
): Promise<Answer<Teaching>> {
  const answer = { question_id: questionId, text } satisfies components['schemas']['GapAnswer'];
  return post(`/api/materials/${id}/gap/answers`, answer, messageId);
}

/** The learner comes back to the concept later. */
export async function leaveGap(id: number): Promise<Answer<Teaching>> {
  return send(`/api/materials/${id}/gap/later`, { method: 'POST' });
}
