import { spawn } from 'node:child_process';
import { test as base } from '@playwright/test';
import { build, preview } from 'vite';

// Each worker adds its index to these ports. They differ from the ports of a normal start, so both
// can run at once.
const firstServerPort = 8010;
const firstAppPort = 4183;
const host = '127.0.0.1';

/**
 * Starts the scripted server, and waits until it listens. Its port names its database too. The
 * result stops it, and throws when it stopped before that.
 */
async function startServer(port: number, appUrl: string): Promise<() => Promise<void>> {
  const server = spawn('uv', ['run', 'python', '-m', 'tests.browser_server'], {
    cwd: '../server',
    env: { ...process.env, PORT: String(port), SURO_WEB_ORIGIN: appUrl, STOP_WITH_STDIN: '1' },
    stdio: ['pipe', 'ignore', 'pipe'],
  });
  let early: Error | undefined;
  const stopped = new Promise<void>((resolve) => {
    server.once('exit', (code) => {
      early = new Error(`The scripted server on port ${port} stopped with code ${code}.`);
      resolve();
    });
  });
  // Its own line, and not an answer on the port: another program could give that answer.
  const listens = new Promise<void>((resolve, reject) => {
    server.once('error', reject);
    let log = '';
    server.stderr.on('data', (piece: Buffer) => {
      process.stderr.write(piece);
      log += piece.toString();
      if (log.includes('Uvicorn running on')) {
        resolve();
      }
    });
  });
  await Promise.race([listens, stopped]);
  if (early !== undefined) {
    throw early;
  }
  return async () => {
    if (early !== undefined) {
      throw early;
    }
    server.stdin.end();
    await stopped;
  };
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
      const stopServer = await startServer(serverPort, appUrl);
      await provide(appUrl);
      await app.close();
      await stopServer();
    },
    { scope: 'worker', timeout: 60_000 },
  ],
  baseURL: async ({ appUrl }, provide) => {
    await provide(appUrl);
  },
});
