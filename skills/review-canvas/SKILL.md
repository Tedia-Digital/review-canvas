---
name: review-canvas
description: Turn a decision into a visual canvas the user can explore and answer in the browser. Use when the user has to review, approve or choose something that is dense or easier to see than to read, before sending a long explanation or a multi-part question. Examples are before/after changes, comparing designs, a workflow or process change, an audit with problems to act on, a batch of items to approve, a plan that needs sign-off, or two or more connected decisions. Also when the user says "show me", "make me a review page", "canvas", "this is a wall of text" or "I can't picture it". Not for one simple question.
license: MIT
compatibility: Needs Python 3.9+ and a web browser on the user's computer
---

# Review canvas

Turn a dense decision into one visual canvas the user can answer in a couple of minutes. You write a short `review.json`. The script
builds the page, opens it in their browser and brings the answers back to you. Never hand-write the page's HTML.

## Canvas or chat?

| Situation | Use |
|---|---|
| One question whose options explain themselves, or a yes/no with one fact behind it | Chat |
| A finished task with nothing to decide | Chat |
| They have to picture it: layout, before/after, a flow, photos, footage | Canvas |
| Two or more connected decisions, or 4+ items to approve or reject | Canvas |
| You're about to write more than about 150 words so they can answer | Canvas |

## Steps

`R` below is `scripts/review.py` in this skill's folder. Use its full path. If you work from a cloud computer, as Grok Bot does, run every
command on the user's computer, because that's where the page has to open.

1. **Decide what needs them.** Settle everything you can yourself. Keep at most 5 decisions, each with your recommendation.
   For a proposal, the first decision is whether to do it at all.
2. **Gather visuals:** screenshots, clips, a cut-out of the real component, and the numbers behind the decision. Copy local files into the review folder.
3. **Write it.** `python3 R new <project>/reviews/<YYYY-MM-DD>-<slug>`, then edit `review.json`. Blocks and fields:
   [references/blocks.md](references/blocks.md). Worked example: [assets/example/review.json](assets/example/review.json).
4. **Check it.** `python3 R build <folder>` lists errors and warnings. Fix them, then look at the page yourself if you have a browser tool:
   `index.html?shot&view=flow` shows the whole canvas and `list.html?shot` shows it as a plain page.
5. **Open it.** `python3 R open <folder>` opens their browser and prints the link. Open it once, when it's ready.
6. **Wait.** Run `python3 R wait <folder>` as a background command, so their answers wake you. Without background commands, ask them to type
   "done", then run `python3 R read <folder>`. Meanwhile, tell them in two or three lines what's being decided and give the link.
   The listener stops when the chat closes or restarts. When a chat resumes, or a notice says a `wait` task stopped, run `python3 R resume`
   before anything else. It prints answers this chat missed and the `wait` commands to start again. The page shows whether an agent is
   listening, and says the answers are saved for the next round if not. Agents other than Claude Code should set `REVIEW_CANVAS_CHAT_ID`
   (any fixed ID for the chat) and `REVIEW_CANVAS_CHAT` (its name) for this to work.
7. **Act on the answers.** Say what you're doing in a line or two. The output ends with a `wait ... --after` command. Run it in the background
   first, so you also hear about later changes. The latest send replaces the earlier ones. To revise the page, edit the same `review.json` and
   `open` it again. The link stays the same.

## Design it like an infographic

Before writing, ask what picture would explain each point with the words covered up.

| They need to see | Use |
|---|---|
| How a process works or what changes in it | `flow`, with a `status` on the steps that matter |
| How many are left after each step | `value` on the flow steps, or a `funnel` |
| How many out of a group | `people` |
| Parts of a whole | `donut` |
| When things happen | `timeline` |
| What changed on a screen | `compare`, with `slider` when the two images line up |
| Where the problems are on a screen | `pins` |
| Which of several designs to pick | `demo`, `video` or `image` on each option |
| Something they can click, type in or hover | `demo` |
| How something moves or behaves | `video` |
| Which items to approve | a decision with `"kind": "each"` |
| Sizes, money or counts side by side | `bars`, or `stats` for one to three numbers |

- **An interaction is a clip or a live demo, never a sentence.** See [references/clips.md](references/clips.md).
- **Text is a label:** a few words per step, one line per option. Longer material goes in `details`, which stays collapsed.
- **Connect every decision** to the step or panel it's about with `attach`. Its number gets pinned there.
- **Link to the real thing** in each decision's `links`: the live page, the preview, the ticket.
- Write for someone who hasn't seen the work. Leave out file names, IDs and internal labels. Use real numbers and real pictures, and say what you haven't checked.

## Rules

- **An answer approves only the option they picked,** as the page described it. No answer means no approval. A note that limits or contradicts the
  choice wins. If it's unclear, ask before acting.
- **"Other"** means their note is the answer. "Other" with no note approves nothing.
- **Set `"confirm": true`** when sending the answer sets off something live, paid, sent to people or hard to undo. "Pick all recommended" skips it, so
  they have to pick it themselves.
- **Anything they need to weigh goes on the page.** Don't leave a risk only in chat.
- **Never send answers yourself.** To test a page, copy the folder elsewhere and set `REVIEW_CANVAS_PORT` and `REVIEW_CANVAS_STORE` to other values.
- **The page is served on 127.0.0.1**, so it opens only on this computer. Keep passwords, tokens and payment details off it.

`python3 R list` shows every review still waiting, as does http://127.0.0.1:8791/.
`python3 R done <folder>` takes one off that list without an answer (`--undo` puts it back). It isn't an approval. Only run it when the
user says they're finished with that review. A changed page goes back on the list.
