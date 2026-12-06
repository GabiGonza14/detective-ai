import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const apiProxy = {
  "/api": {
    target: "http://127.0.0.1:8000",
    timeout: 320_000,
    proxyTimeout: 320_000,
  },
};

export default defineConfig({
  plugins: [react()],
  server: { host: "127.0.0.1", strictPort: true, proxy: apiProxy },
  preview: { host: "127.0.0.1", strictPort: true, proxy: apiProxy },
  test: {
    environment: "jsdom",
    include: ["tests/**/*.test.{ts,tsx}"],
  },
});
