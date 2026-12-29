#!/usr/bin/env node
// review-canvas install [--force]   copy the skill where Claude Code, Codex, Cursor and Gemini CLI look for it
// review-canvas demo                open the example
// review-canvas <new|build|open|wait|read|list|icons> ...   run the script directly
import { spawnSync } from "node:child_process";
import { cpSync, existsSync, mkdtempSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const skill = join(dirname(fileURLToPath(import.meta.url)), "..", "skills", "review-canvas");
const [cmd, ...rest] = process.argv.slice(2);

function python(args) {
  for (const exe of process.platform === "win32" ? ["py", "python", "python3"] : ["python3", "python"]) {
    const r = spawnSync(exe, [join(skill, "scripts", "review.py"), ...args], { stdio: "inherit" });
    if (r.error?.code !== "ENOENT") process.exit(r.status ?? 1);
  }
  console.error("Review Canvas needs Python 3.9 or newer.");
  process.exit(1);
}

if (cmd === "install") {
  const force = rest.includes("--force");
  for (const dir of [".agents", ".claude"]) {
    const to = join(homedir(), dir, "skills", "review-canvas");
    if (existsSync(to) && !force) console.log(`Already there, left alone: ${to} (use --force to replace it)`);
    else {
      cpSync(skill, to, { recursive: true, force: true });
      console.log(`Installed: ${to}`);
    }
  }
  console.log("Start a new agent session, then ask it to show you something on a review canvas.");
} else if (cmd === "demo") {
  const to = join(mkdtempSync(join(tmpdir(), "review-canvas-")), "fernly-sign-up");
  cpSync(join(skill, "assets", "example"), to, { recursive: true });
  python(["open", to]);
} else if (cmd) python([cmd, ...rest]);
else console.log("Usage: review-canvas <install|demo|new|build|open|wait|read|list|icons>");
