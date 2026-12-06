import { defineConfig, devices } from "@playwright/test";
import { tmpdir } from "node:os";

// One unique stamp per run, shared with the worker processes that re-load this file.
process.env.DETECTIVE_E2E_STAMP ??= String(Date.now());
const stamp = process.env.DETECTIVE_E2E_STAMP;
const tempDir = tmpdir().replace(/\\/g, "/");

const distDir = decodeURIComponent(new URL("./dist", import.meta.url).pathname)
  .replace(/^\/([A-Za-z]:)/, "$1");

// The real backend serves frontend/dist (local production, D12). The build is
// run beforehand with `npm run build`. cwd is ../backend; backslashes keep the
// relative command valid for cmd.exe on Windows.
const PYTHON = ".venv\\Scripts\\python.exe";

function backend(port: number, fakeMode: "valid" | "unavailable") {
  return {
    command: `${PYTHON} -m uvicorn app.main:app --host 127.0.0.1 --port ${port}`,
    cwd: "../backend",
    url: `http://127.0.0.1:${port}/api/levels`,
    reuseExistingServer: false,
    timeout: 60_000,
    env: {
      AI_PROVIDER: "fake",
      FAKE_AI_MODE: fakeMode,
      NARRATIVE_FALLBACK: "off",
      DETECTIVE_DB_PATH: `${tempDir}/detective-e2e-${stamp}-${fakeMode}.sqlite3`,
      FRONTEND_DIST: distDir,
    },
  };
}

export default defineConfig({
  testDir: "e2e",
  forbidOnly: true,
  retries: 0,
  // The backend allows a single generation at a time (409 otherwise).
  workers: 1,
  reporter: "list",
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [backend(8765, "valid"), backend(8766, "unavailable")],
});
