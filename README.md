# Review Canvas

I built Review Canvas because I wanted to see what my coding agent needed me to decide without scrolling through a long page. When the agent has something for me to look at, it opens a canvas in my browser, and each question is pinned to the part of the picture it's about. I answer there, and the agent picks up my answers and keeps going.

![A demo: the canvas opens, the view changes to a mind map and a board, a live sign-up form gets filled in, three answers are picked and sent, and the agent prints them](docs/demo.gif)

It works with Claude Code, Codex, Cursor, Gemini CLI and other agents that load skills. It's free, and it runs on your computer. There's no account and no tracking. ([Watch the demo as a video](docs/demo.mp4).)

## Install

```sh
npx skills add Tedia-Digital/review-canvas
```

Or add it to Claude Code as a plugin:

```
/plugin marketplace add Tedia-Digital/review-canvas
/plugin install review-canvas@tedia-digital
```

You need Python 3.9 or newer and a browser. There's nothing else to install.

## Try it

Start a new session and ask your agent for something you'd normally have to read about:

> Look at our checkout and show me what you'd change on a review canvas.

> Mock up three versions of this button and let me try them on a review canvas.

The agent also loads the skill when it's about to send you a long explanation with several questions in it.

To see the example from the demo, clone this repo and run:

```sh
python3 skills/review-canvas/scripts/review.py open skills/review-canvas/assets/example
```

## What a page can show

| Block | What you see |
|---|---|
| Flow | Icons, screenshots or clips joined by a path. When the steps have counts, such as visitors at each stage of a checkout, the path gets thinner where people drop off. |
| Live demo | Real HTML running in the page, so you can click the button or fill in the form before you choose it |
| Video | Clips that play in place. The agent can record them, or you can give it yours. |
| Compare | Before and after, side by side or with a slider |
| Pins | Numbered marks on a screenshot |
| Funnel, donut, bars, people, timeline | Charts drawn from the numbers the agent gives it |
| Approve or reject | A grid of items with two buttons each |

You can look at the same page as a workflow, a mind map, a board or a plain list, and drag the boxes around.

## How it works

1. The agent writes a small `review.json` file.
2. A Python script checks it and builds the page. The check stops the agent at five decisions and 450 words, because I didn't want another wall of text.
3. The page opens at `127.0.0.1:8791`. The agent waits in the background.
4. You press Send. Your answers are saved to `feedback.json` next to the page, and the agent reads them.

You can change an answer and send it again. If the agent isn't running, your answers wait for it.

The fields are documented in [blocks.md](skills/review-canvas/references/blocks.md), and [review.json](skills/review-canvas/assets/example/review.json) is a full example.

## Privacy and security

The server listens on your computer only and refuses requests from other websites. Live demos run in a sandbox, so they can't send answers for you. If a page uses images from the web, your browser loads them from wherever they're hosted.

## Contributing

Issues and pull requests are welcome. Run the tests with `python3 -m unittest discover -s test`.

## Credits

Made by Joe Sasson at [Tedia Digital](https://tediadigital.com), a Shopify agency. The icons are from [Lucide](https://lucide.dev) (ISC license). Review Canvas is released under the [MIT license](LICENSE).
