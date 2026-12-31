import path from "node:path";
import { defineConfig } from "@playwright/test";

const tmp = path.join(__dirname, "e2e/.tmp");
const python = process.env.PYTHON ?? path.join(__dirname, "../backend/.venv/bin/python");

export default defineConfig({
  testDir: "e2e",
  timeout: 120_000,
  workers: 1,
  use: {
    baseURL: "http://localhost:3100",
    trace: "retain-on-failure",
    launchOptions: { executablePath: process.env.CHROMIUM_PATH || undefined },
  },
  webServer: [
    {
      command: `${python} manage.py flush --no-input && ${python} manage.py runserver 8100 --noreload`,
      cwd: "../backend",
      url: "http://localhost:8100/api/v1/me",
      env: {
        DJANGO_SETTINGS_MODULE: "config.e2e_settings",
        DEBUG: "1",
        DB_NAME: process.env.E2E_DB_NAME ?? "hivora_e2e",
        WEB_ORIGIN: "http://localhost:3100",
        MEDIA_ROOT: path.join(tmp, "media"),
        AUTH_RATE: "200/min",
        EMAIL_BACKEND: "django.core.mail.backends.filebased.EmailBackend",
        EMAIL_FILE_PATH: path.join(tmp, "mail"),
      },
    },
    {
      command: "npx next build && npx next start -p 3100",
      url: "http://localhost:3100/login",
      timeout: 180_000,
      env: { BACKEND_URL: "http://localhost:8100", NEXT_PUBLIC_SITE_URL: "http://localhost:3100" },
    },
  ],
});
