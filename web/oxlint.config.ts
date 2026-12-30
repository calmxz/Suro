import cloudflare from '@cloudflare/oxlint-config';
import { defineConfig } from 'oxlint';

// A late answer must not overwrite what the learner did after the request.
const noTimer = (name: string) => ({
  name,
  message: 'Use askServer in src/asking.ts. It waits, and it drops a late answer.',
});

export default defineConfig({
  extends: [cloudflare],
  env: cloudflare.env,
  ignorePatterns: [...cloudflare.ignorePatterns, 'src/api.gen.ts'],
  overrides: [
    {
      files: ['src/**'],
      excludeFiles: ['src/asking.ts'],
      rules: {
        'no-restricted-globals': [
          'error',
          { globals: ['setTimeout', 'setInterval'].map(noTimer), checkGlobalObject: true },
        ],
      },
    },
  ],
  // `npm run typecheck` reports the compiler errors, with the stable compiler.
  options: { typeCheck: false },
});
