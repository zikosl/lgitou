// Build for the browser tests: the payment is open with a fake payee.
// NEXT_PUBLIC_* values are fixed at build time, so they are set here.
// Run: npm run build:e2e, then npm run e2e. Never deploy this build.
import { spawnSync } from "node:child_process";

const result = spawnSync("npx", ["next", "build"], {
  stdio: "inherit",
  shell: true,
  env: { ...process.env, NEXT_PUBLIC_PAYEE_NAME: "Test Payee", NEXT_DIST_DIR: ".next-e2e" },
});
process.exit(result.status ?? 1);
