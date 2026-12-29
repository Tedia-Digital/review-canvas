// Records the example's clip and error page screenshot. Needs Playwright and ffmpeg. Run from the repo root.
import { pathToFileURL } from "node:url";import { execFileSync } from "node:child_process";
const { chromium } = await import(process.env.PLAYWRIGHT || "playwright"), dir = "skills/review-canvas/assets/example/";
const b = await chromium.launch({ channel: "chrome" }), size = { width: 480, height: 540 };
const s = await b.newPage({ viewport: { width: 480, height: 320 }, deviceScaleFactor: 2 });
await s.goto(pathToFileURL(dir + "expired.html").href); await s.waitForTimeout(700); await s.screenshot({ path: dir + "expired.png" });
const c = await b.newContext({ viewport: size, recordVideo: { dir: "/tmp/review-canvas-clip", size } }), p = await c.newPage();
await p.goto(pathToFileURL(dir + "form-long.html").href); await p.waitForTimeout(400);
for (const [i, v] of ["Maya", "Reyes", "maya@example.com", "hunter22", "555 0142"].entries()) await p.locator("input").nth(i).pressSequentially(v, { delay: 45 });
await p.waitForTimeout(900); await p.evaluate(() => { document.body.style.transition = "opacity .5s"; document.body.style.opacity = 0; }); await p.waitForTimeout(700);
const v = await p.video().path(); await c.close(); await b.close();
execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-ss", "0.3", "-i", v, "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24", "-movflags", "+faststart", dir + "filling.mp4"]);
