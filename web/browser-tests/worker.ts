import { spawn } from 'node:child_process';
import type { ChildProcessByStdio } from 'node:child_process';
import { once } from 'node:events';
import type { Readable, Writable } from 'node:stream';
import { test as base } from '@playwright/test';
import { build, preview } from 'vite';

// Each worker adds its index to these ports. They differ from the ports of a normal start, so both
// can run at once.
const firstServerPort = 8010;
const firstAppPort = 4183;
const host = '127.0.0.1';

type Server = ChildProcessByStdio<Writable, null, Readable>;

/** Starts the scripted server, and waits until it listens. Its port names its database too. */
async function startServer(port: number, appUrl: string): Promise<Server> {
  const server = spawn('uv', ['run', 'python', '-m', 'tests.browser_server'], {
    cwd: '../server',
    env: { ...process.env, PORT: String(port), SURO_WEB_ORIGIN: appUrl, STOP_WITH_STDIN: '1' },
    stdio: ['pipe', 'ignore', 'pipe'],
  });
  // Its own line, and not an answer on the port: another program could give that answer.
  await new Promise<void>((resolve, reject) => {
    server.once('error', reject);
    server.once('exit', (code) => {
      reject(new Error(`The scripted server on port ${port} stopped with code ${code}.`));
    });
    let log = '';
    server.stderr.on('data', (piece: Buffer) => {
      process.stderr.write(piece);
      log += piece.toString();
      if (log.includes('Uvicorn running on')) {
        resolve();
      }
    });
  });
  return server;
}

/**
 * The tests of one worker share a scripted server, its database, and a build of the app that
 * knows the address of that server. No two workers share a learner, who has one step at a time.
 */
export const test = base.extend<object, { appUrl: string }>({
  appUrl: [
    // oxlint-disable-next-line no-empty-pattern -- Playwright reads the fixtures from this pattern.
    async ({}, provide, { parallelIndex }) => {
      const appPort = firstAppPort + parallelIndex;
      const serverPort = firstServerPort + parallelIndex;
      const appUrl = `http://${host}:${appPort}`;
      const outDir = `node_modules/.browser-test/${parallelIndex}`;
      // Playwright sets NODE_ENV to "test", and Vite would then build React for development.
      process.env['NODE_ENV'] = 'production';
      await build({
        logLevel: 'warn',
        build: { outDir },
        define: {
          'import.meta.env.VITE_API_URL': JSON.stringify(`http://${host}:${serverPort}`),
          // The scripted server answers at once, so the app asks it again after 100 ms, not 2 s.
          'import.meta.env.VITE_ASK_EVERY_MS': JSON.stringify('100'),
        },
      });
      const app = await preview({
        build: { outDir },
        preview: { host, port: appPort, strictPort: true },
      });
      const server = await startServer(serverPort, appUrl);
      await provide(appUrl);
      const stopped = once(server, 'exit');
      server.stdin.end();
      await stopped;
      await app.close();
    },
    { scope: 'worker', timeout: 60_000 },
  ],
  baseURL: async ({ appUrl }, provide) => {
    await provide(appUrl);
  },
});
