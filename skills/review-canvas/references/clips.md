# Clips and live demos

## Record an interaction

Use Playwright from any project that has it. Real typing and clicking reads better than jumping to the end state.

```js
// node clip.mjs
import { chromium } from "playwright";
const b = await chromium.launch(), size = { width: 960, height: 600 };
const c = await b.newContext({ viewport: size, recordVideo: { dir: "rec", size } }), p = await c.newPage();
await p.goto("http://localhost:3000/cart");
await p.waitForTimeout(500);
await p.getByRole("button", { name: "Apply" }).click();
await p.waitForTimeout(1200);
await c.close(); await b.close();
```

```sh
ffmpeg -i rec/*.webm -ss 0.4 -an -c:v libx264 -pix_fmt yuv420p -crf 24 -movflags +faststart <review folder>/apply.mp4
```

Keep it between 3 and 10 seconds, show one interaction, and crop to the part that changed.

## Cut out a live demo

When the interaction is a component the reviewer can try (a button, form, menu, toggle or animation), put it on the page.

1. Make one HTML file in the review folder with the component's rendered markup and only the CSS and JavaScript it needs, all inline.
2. Use the real styles and text. Images can be `data:` URLs or `https://` addresses.
3. Point to it with `"demo": "file.html"` on an option or step, or with a `demo` block. Set `size` to the size it was designed for.
4. Add the link to the real page too (`url` on the block, or `links` on the decision).

It runs sandboxed: scripts work, but cookies, storage, logins, form submits and requests that need them don't. Handle clicks in JavaScript and fake
the response. If it depends on a server or takes more than a few minutes to cut out, record a clip.
