import { defineConfig } from 'oxfmt';

export default defineConfig({
  singleQuote: true,
  ignorePatterns: ['src/api.gen.ts', 'openapi.json'],
});
