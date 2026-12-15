import cloudflare from '@cloudflare/oxlint-config';
import { defineConfig } from 'oxlint';

export default defineConfig({
  extends: [cloudflare],
  env: cloudflare.env,
  ignorePatterns: [...cloudflare.ignorePatterns, 'src/api.gen.ts'],
  // `npm run typecheck` reports the compiler errors, with the stable compiler.
  options: { typeCheck: false },
});
