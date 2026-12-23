import fs from 'node:fs';
import { defineConfig, devices } from '@playwright/test';

const localChromeChannel =
  process.env.PW_CHROME_CHANNEL || (!process.env.CI && fs.existsSync('/usr/bin/google-chrome') ? 'chrome' : undefined);

export default defineConfig({
  testDir: './tests',
  fullyParallel: false,
  retries: 0,
  workers: 1,
  timeout: 15_000,
  reporter: [['list']],
  use: {
    baseURL: 'http://127.0.0.1:4173',
    trace: 'retain-on-failure',
  },
  webServer: {
    command: 'node app-server.mjs',
    url: 'http://127.0.0.1:4173/health',
    reuseExistingServer: !process.env.CI,
    timeout: 10_000,
  },
  projects: [
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        ...(localChromeChannel ? { channel: localChromeChannel } : {}),
      },
    },
  ],
});
