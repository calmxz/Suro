// Takes pictures of a saved session with real replies: npm run look:real -- <material id> [text ...]
//
// It takes a picture of each text at a wide and at a narrow width, or of the full page when no text
// is given. A text is all the words of a heading, a button, or a paragraph. LOOK_DATABASE names the
// database, which is suro_dev by default. The server gets no key, so no call can cost money, and
// the pages can only read.
import { execFileSync, spawn } from 'node:child_process';
import { mkdtemp, mkdir, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { chromium } from '@playwright/test';
import { createServer } from 'vite';

const appUrl = 'http://127.0.0.1:4205';
const serverPort = 8040;
const serverUrl = `http://127.0.0.1:${serverPort}`;
const [id, ...texts] = process.argv.slice(2);
if (id === undefined || !/^\d+$/.test(id)) {
  throw new Error('Give the ID of a material: npm run look:real -- 19 "Come back to these"');
}

/** Starts the server, and waits until it listens. The result stops it. */
async function startServer(materialFolder: string): Promise<() => void> {
  const env = Object.fromEntries(
    Object.entries(process.env).filter(([name]) => !name.startsWith('ANTHROPIC_')),
  );
  const database = process.env['LOOK_DATABASE'] ?? 'suro_dev';
  const server = spawn('uv', ['run', 'uvicorn', 'suro.main:app', '--port', String(serverPort)], {
    cwd: '../server',
    env: {
      ...env,
      SURO_DATABASE_URL: `postgresql+asyncpg://suro:suro@127.0.0.1:54329/${database}`,
      SURO_MATERIAL_FOLDER: materialFolder,
      SURO_WEB_ORIGIN: appUrl,
    },
    stdio: ['ignore', 'ignore', 'pipe'],
  });
  await new Promise<void>((resolve, reject) => {
    server.once('error', reject);
    server.once('exit', (code) => {
      reject(new Error(`The server stopped with code ${code}.`));
    });
    let log = '';
    server.stderr.on('data', (piece: Buffer) => {
      process.stderr.write(piece);
      log += piece.toString();
      // Uvicorn prints this after it has the port, so another program on the port cannot pass.
      if (log.includes('Uvicorn running on')) {
        resolve();
      }
    });
  });
  return () => {
    // On Windows, a stop of uv alone leaves its Python process on the port.
    if (process.platform === 'win32') {
      execFileSync('taskkill', ['/pid', String(server.pid), '/t', '/f'], { stdio: 'ignore' });
    } else {
      server.kill();
    }
  };
}

async function takePictures(folder: string) {
  const browser = await chromium.launch();
  try {
    for (const [name, width] of [
      ['wide', 1280],
      ['narrow', 390],
    ] as const) {
      const page = await browser.newPage({ viewport: { width, height: 1000 } });
      await page.route(`${serverUrl}/**`, async (route) => {
        await (route.request().method() === 'GET' ? route.continue() : route.abort());
      });
      const address = `${appUrl}/?material=${id}`;
      if (texts.length === 0) {
        await page.goto(address);
        await page.waitForLoadState('networkidle');
        const file = path.join(folder, `real-${id}-${name}.png`);
        await page.screenshot({ path: file, fullPage: true });
        process.stdout.write(`${file}\n`);
      }
      for (const [n, text] of texts.entries()) {
        await page.goto(address);
        await page.waitForLoadState('networkidle');
        const found = page.getByText(text, { exact: true }).filter({ visible: true }).first();
        // On a narrow screen, the concept panel is closed at first.
        if (!(await found.isVisible())) {
          await page.getByRole('button', { name: 'Concepts', exact: true }).click();
        }
        await found.scrollIntoViewIfNeeded();
        const file = path.join(folder, `real-${id}-${name}-${n + 1}.png`);
        await page.screenshot({ path: file });
        process.stdout.write(`${file}\n`);
      }
    }
  } finally {
    await browser.close();
  }
}

const folder = path.join(tmpdir(), 'suro-look');
await mkdir(folder, { recursive: true });
const app = await createServer({
  define: { 'import.meta.env.VITE_API_URL': JSON.stringify(serverUrl) },
  server: { host: '127.0.0.1', port: 4205, strictPort: true },
});
// An empty folder keeps the files of the materials safe, because the database suro uses them too.
const materialFolder = await mkdtemp(path.join(tmpdir(), 'suro-no-materials-'));
try {
  await app.listen();
  const stopServer = await startServer(materialFolder);
  try {
    await takePictures(folder);
  } finally {
    stopServer();
  }
} finally {
  await app.close();
  await rm(materialFolder, { recursive: true });
}
