// A second copy of the site on port 3200, against the local API on 8010, in its
// own build folder: the site already running on 3100 is not touched.
// Run: node scripts/preview.mjs   (from web/)
import { spawn, spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const cwd = fileURLToPath(new URL("..", import.meta.url));
const env = {
  ...process.env,
  API_URL: process.env.API_URL || "http://127.0.0.1:8010",
  NEXT_DIST_DIR: ".next-preview",
};
const build = spawnSync("npx", ["next", "build"], { cwd, env, stdio: "inherit", shell: true });
if (build.status !== 0) process.exit(build.status ?? 1);
spawn("npx", ["next", "start", "-H", "127.0.0.1", "-p", "3200"], {
  cwd,
  env,
  stdio: "inherit",
  shell: true,
});
