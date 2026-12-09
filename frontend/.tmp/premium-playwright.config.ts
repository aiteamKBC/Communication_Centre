import { defineConfig, devices } from '@playwright/test';
export default defineConfig({
  testDir: '../tests/ui', timeout: 45000, expect: { timeout: 10000 },
  use: { baseURL: 'http://127.0.0.1:3198', trace: 'retain-on-failure', screenshot: 'only-on-failure' },
  webServer: { command: 'npm run dev -- --host 127.0.0.1 --port 3198 --strictPort', url: 'http://127.0.0.1:3198', reuseExistingServer: false, timeout: 120000, env: { VITE_ENABLE_ACTIVITY_TRACKING: 'false', VITE_ENABLE_REALTIME: 'false' } },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
});
