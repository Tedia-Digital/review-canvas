# Review Canvas

Reviewing long agent chats gets overwhelming. Review Canvas puts the work and the decisions on one page in your browser and sends your answers back to the chat.

**It works with Claude Code, Codex and Grok Bot.**

![A demo: the canvas opens, the view changes to a mind map and a board, a live sign-up form gets filled in, three answers are picked and sent, and the agent prints them](docs/demo.gif)

([Watch the demo as a video](docs/demo.mp4).)

## The problem

I have about 20 Claude Code chats open at any given time. I run [Tedia Digital](https://tediadigital.com), a Shopify development agency, and each chat contains a massive amount of information about the work.

Having to process those walls of text was causing cognitive overload, and that was leading me to bad decisions and outcomes. I built Review Canvas because I needed the review and decision information presented in a simpler way.

## What it does about it

Review Canvas is a skill, a set of instructions plus a small script that you add to your coding agent. When the agent needs you to review or decide something, it builds a page in your browser.

The page draws what you're deciding about, such as a sign-up flow, and puts each question beside the part it concerns, with the choices, what the agent recommends and what happens after each one. The page can show screenshots, short clips, charts, flowcharts and working demos.

You click your answers, add notes and press Send. The waiting chat picks them up and continues. Each page is limited to five decisions and 450 words, because I didn't want another wall of text.

You can use it with Claude Code, Codex and Grok Bot. Other agents that load skills, such as Cursor, Gemini CLI and Grok Build, can use it too.

## Install

### Claude Code and Codex

```sh
npx skills add Tedia-Digital/review-canvas -g
```

Or add it to Claude Code as a plugin:

```
/plugin marketplace add Tedia-Digital/review-canvas
/plugin install review-canvas@tedia-digital
```

### Grok Bot

Run the same command on your computer:

```sh
npx skills add Tedia-Digital/review-canvas -g
```

Then tell your Bot:

> On my computer, read `~/.agents/skills/review-canvas/SKILL.md`. Use it whenever I need to review or decide something. Run its commands on my computer, not your cloud computer.

Grok Bot asks before it runs commands on your computer, so approve them when it does. If your team's admin has turned off running commands on local computers, it won't work.

### What you need

You need Python 3.9 or newer and a browser. The `npx` command also needs Node.js.

## Try it

Start a new session and ask your agent for something you'd normally have to read about:

> Look at our checkout and show me what you'd change on a review canvas.

> Mock up three versions of this button and let me try them on a review canvas.

The agent can also load the skill without being asked when it's about to send you a long explanation with several questions in it.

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
2. A Python script checks it and builds the page. If it's over five decisions or 450 words, the script refuses and the agent has to cut it down.
3. The page opens at `127.0.0.1:8791`. The agent waits in the background.
4. You press Send. Your answers are saved to `feedback.json` next to the page, and the agent reads them.

You can change an answer and send it again. If the agent isn't running, your answers wait for it.

If you use Claude Code, the message after you press Send has buttons to open the chat that made the page or start a new one. On a Mac with the Claude Code extension for Cursor or VS Code, they open it in your editor. Anywhere else, they copy the command to run in a terminal.

`http://127.0.0.1:8791` lists every page still waiting for you. Press **Mark done** on one you don't need to answer, and it leaves the list. The agent isn't told, and it doesn't count as an approval. If the agent changes that page later, it comes back.

The fields are documented in [blocks.md](skills/review-canvas/references/blocks.md), and [review.json](skills/review-canvas/assets/example/review.json) is a full example.

## Privacy and security

There's no account and no tracking. The page and your answers are saved on your computer. Your agent reads them the way it reads the rest of the chat, so its AI provider sees them too.

To find the chat that made a page, the script looks through your Claude Code chat logs on your computer. It saves that chat's ID and title next to the page, and nothing is sent anywhere.

The server listens on your computer only and refuses requests from other websites. Live demos run in a sandbox, so they can't send answers for you. If a page uses images from the web, your browser loads them from wherever they're hosted.

## Why it's free

I use it every day on client and agency work. I'm sharing it free under the MIT license because I hope it helps other people who use AI agents for work and are dealing with the same overload.

## Contributing

Issues and pull requests are welcome. Run the tests with `python3 -m unittest discover -s test`.

## Credits

Made by Joe Sasson at [Tedia Digital](https://tediadigital.com). The icons are from [Lucide](https://lucide.dev) (ISC license). Review Canvas is released under the [MIT license](LICENSE).
