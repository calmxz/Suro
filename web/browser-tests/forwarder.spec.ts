import { once } from 'node:events';
import { createServer } from 'node:http';
import type { IncomingMessage, RequestListener } from 'node:http';
import { expect, test } from '@playwright/test';
import { onRequest } from '../functions/api/[[path]].ts';

/** Runs a server in the place of Suro's own one, and gives its address to the test. */
async function withServer(answer: RequestListener, run: (url: string) => Promise<void>) {
  const server = createServer(answer).listen(0, '127.0.0.1');
  await once(server, 'listening');
  const address = server.address();
  if (address === null || typeof address === 'string') {
    throw new Error('The server has no port.');
  }
  try {
    await run(`http://127.0.0.1:${address.port}`);
  } finally {
    server.closeAllConnections();
    server.close();
  }
}

async function bodyOf(request: IncomingMessage) {
  return Buffer.concat(await request.toArray()).toString();
}

test('the forwarder passes on the method, the path, the token, and the body', async () => {
  let got: object = {};
  await withServer(
    (request, response) => {
      void bodyOf(request).then((body) => {
        const { method, url, headers } = request;
        got = { method, url, token: headers['cf-access-jwt-assertion'], host: headers.host, body };
        response.writeHead(202, { 'X-Suro': 'yes' }).end('taken');
      });
    },
    async (url) => {
      const request = new Request('https://suro.example/api/materials/text?a=1', {
        method: 'POST',
        body: 'Cells.',
        headers: { 'Cf-Access-Jwt-Assertion': 'the token' },
      });

      const response = await onRequest({ request, env: { SURO_SERVER_URL: url } });

      expect(response.status).toBe(202);
      expect(response.headers.get('X-Suro')).toBe('yes');
      expect(await response.text()).toBe('taken');
      expect(got).toEqual({
        method: 'POST',
        url: '/api/materials/text?a=1',
        token: 'the token',
        host: new URL(url).host,
        body: 'Cells.',
      });
    },
  );
});

test('the forwarder passes on each piece of a stream when it arrives', async () => {
  await withServer(
    // The reply never ends, so a forwarder that waits for the end gives nothing.
    (_, response) => response.write('first'),
    async (url) => {
      const request = new Request('https://suro.example/api/materials/1/teaching/start');

      const response = await onRequest({ request, env: { SURO_SERVER_URL: url } });

      const piece = await response.body?.getReader().read();
      expect(new TextDecoder().decode(piece?.value)).toBe('first');
    },
  );
});

test('no path and no redirect takes the token to another host', async () => {
  const urls: Array<string | undefined> = [];
  await withServer(
    (request, response) => {
      urls.push(request.url);
      response.writeHead(302, { Location: 'http://evil.example/' }).end();
    },
    async (url) => {
      const request = new Request('https://suro.example//evil.example/api');

      const response = await onRequest({ request, env: { SURO_SERVER_URL: url } });

      expect(response.status).toBe(302);
      expect(urls).toEqual(['//evil.example/api']);
    },
  );
});
