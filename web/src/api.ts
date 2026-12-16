import type { components, paths } from './api.gen.ts';

const serverUrl = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

export type Material = components['schemas']['MaterialView'];
export type UnreadablePage = components['schemas']['UnreadablePage'];
type Started = components['schemas']['MaterialStarted'];

/** The reply of the server, or its message about why it refused the request. */
export type Answer<T> = { ok: true; value: T } | { ok: false; message: string };

async function send<T>(
  path: keyof paths | `/api/materials/${number}` | `/api/materials/${number}/continue`,
  init?: RequestInit,
): Promise<Answer<T>> {
  const response = await fetch(`${serverUrl}${path}`, init);
  const body: unknown = await response.json().catch(() => null);
  if (response.ok) {
    // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- The type comes from the server's own schema.
    return { ok: true, value: body as T };
  }
  if (typeof body === 'object' && body !== null && 'detail' in body) {
    if (typeof body.detail === 'string') {
      return { ok: false, message: body.detail };
    }
  }
  throw new Error(`The server answered with status ${response.status}.`);
}

export async function givePdf(file: File): Promise<Answer<Started>> {
  const form = new FormData();
  form.append('file', file);
  return send('/api/materials/pdf', { method: 'POST', body: form });
}

export async function giveText(text: string): Promise<Answer<Started>> {
  const body = JSON.stringify({ text } satisfies components['schemas']['PastedText']);
  const headers = { 'Content-Type': 'application/json' };
  return send('/api/materials/text', { method: 'POST', body, headers });
}

/** Reads on without the pages that Suro could not read. */
export async function continueMaterial(id: number): Promise<Answer<Started>> {
  return send(`/api/materials/${id}/continue`, { method: 'POST' });
}

export async function getMaterial(id: number): Promise<Answer<Material>> {
  return send(`/api/materials/${id}`);
}
