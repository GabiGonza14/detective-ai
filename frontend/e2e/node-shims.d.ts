// Minimal ambient declarations for the Node APIs used by playwright.config.ts.
// The project has no @types/node and tsconfig sets "types": []. If @types/node
// is ever added, delete this file.
declare module "node:os" {
  export function tmpdir(): string;
}

declare const process: {
  env: Record<string, string | undefined>;
};
