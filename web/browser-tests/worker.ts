import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { expect, test as base } from '@playwright/test';
import type { BrowserContext } from '@playwright/test';
import { build, preview } from 'vite';

// Each worker adds its index to these ports. They differ from the ports of a normal start, so both
// can run at once.
const firstServerPort = 8010;
const firstAppPort = 4183;
const host = '127.0.0.1';

function portsOf(parallelIndex: number) {
  return { appPort: firstAppPort + parallelIndex, serverPort: firstServerPort + parallelIndex };
}

export function serverUrlOf(parallelIndex: number) {
  return `http://${host}:${portsOf(parallelIndex).serverPort}`;
}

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
  const stoppedEarly = () =>
    new Error(`The scripted server on port ${port} stopped with code ${server.exitCode}.`);
  // Its own line, and not an answer on the port: another program could give that answer. The port
  // is open before this line, so an early request waits and is not refused.
  await new Promise<void>((resolve, reject) => {
    server.once('error', reject);
    server.once('exit', () => {
      reject(stoppedEarly());
    });
    let log = '';
    server.stderr.on('data', (piece: Buffer) => {
      process.stderr.write(piece);
      log += piece.toString();
      if (log.includes('Application startup complete')) {
        resolve();
      }
    });
  });
  return async () => {
    if (server.exitCode !== null || server.signalCode !== null) {
      throw stoppedEarly();
    }
    const stopped = once(server, 'exit');
    server.stdin.end();
    await stopped;
  };
}

/**
 * Builds the app of a worker with the address of its server, and serves it. The port comes first.
 * When another program holds it, this fails before the build deletes the app that is there.
 */
export async function startApp(parallelIndex: number) {
  const { appPort, serverPort } = portsOf(parallelIndex);
  const outDir = `node_modules/.browser-test/${parallelIndex}`;
  const app = await preview({
    build: { outDir },
    preview: { host, port: appPort, strictPort: true },
  });
  await build({
    logLevel: 'warn',
    build: { outDir },
    define: {
      'import.meta.env.VITE_API_URL': JSON.stringify(`http://${host}:${serverPort}`),
      // The scripted server answers at once, so the app asks it again after 100 ms, not 2 s.
      'import.meta.env.VITE_ASK_EVERY_MS': JSON.stringify('100'),
    },
  });
  return app;
}

/**
 * For the end of a test. A poll can still run then, and its handler would fail when the browser
 * closes. Without the handlers, Playwright sends each request that a test held back on to the
 * server, where it could disturb the next test. So the pages go offline first.
 */
export async function endRequests(context: BrowserContext) {
  await context.setOffline(true);
  await Promise.all(context.pages().map((page) => page.unrouteAll({ behavior: 'ignoreErrors' })));
}

/**
 * Waits until no step of the learner runs. A test can end while Suro still reads a material or
 * writes a reply, and the next test shares its learner, so the server would refuse its material.
 */
export async function endSteps(serverUrl: string) {
  await expect
    .poll(async () => await (await fetch(`${serverUrl}/test/busy`)).text(), {
      message: 'The server still runs a step of this test.',
    })
    .toBe('false');
}

/**
 * The tests of one worker share a scripted server, its database, and a build of the app that
 * knows the address of that server. No two workers share a learner, who has one step at a time.
 */
export const test = base.extend<object, { appUrl: string }>({
  appUrl: [
    // oxlint-disable-next-line no-empty-pattern -- Playwright reads the fixtures from this pattern.
    async ({}, provide, { parallelIndex }) => {
      const { appPort, serverPort } = portsOf(parallelIndex);
      const appUrl = `http://${host}:${appPort}`;
      const app = await startApp(parallelIndex);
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
  context: async ({ context }, provide, { parallelIndex }) => {
    await provide(context);
    await endRequests(context);
    await endSteps(serverUrlOf(parallelIndex));
  },
});
