import type { paths } from './api.gen.ts';

const serverUrl = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

export type Greeting =
  paths['/api/greetings']['post']['responses'][201]['content']['application/json'];

export async function createGreeting(): Promise<Greeting> {
  const path = '/api/greetings' satisfies keyof paths;
  const response = await fetch(`${serverUrl}${path}`, { method: 'POST' });
  if (!response.ok) {
    throw new Error(`The server answered with status ${response.status}.`);
  }
  // oxlint-disable-next-line typescript/no-unsafe-type-assertion -- The type comes from the server's own schema.
  return (await response.json()) as Greeting;
}
