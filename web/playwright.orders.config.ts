import { defineConfig } from '@playwright/test';
import base from './playwright.config.ts';

// The random orders of clicks and answers: npm run test:orders. They have a config of their own,
// because they run for a fixed time, and a run of the browser tests must not start them.
export default defineConfig(base, { testMatch: '*.orders.ts', use: { trace: 'off' } });
