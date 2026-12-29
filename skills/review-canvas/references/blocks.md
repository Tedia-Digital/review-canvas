# review.json fields

Copy is plain text plus `**bold**` and `[label](https://...)`. `src`, `poster` and `image` take an `https://` URL or a file inside the
review folder. JPG, PNG, WebP, GIF and MP4 (H.264) are safe choices.

```json
{
  "title": "Which header should we use?",
  "project": "Project name",
  "summary": "What happened and what I recommend.",
  "context": [ <block>, ... ],
  "decisions": [ <decision>, ... ],
  "details": [ <block>, ... ]
}
```

Limits checked by the script: 5 decisions, 50 words in the summary, 450 words outside `details` (aim for under 250), at least one visual. `"sample": true` marks a demo page: it gets a banner and stays off
the waiting list.

## Pictures anywhere

A flow step, a branch, an option, an item to approve and an alternative can each carry one of these. The first one present is drawn:

| Field | What it shows |
|---|---|
| `demo` | A small self-contained HTML file running live in the page, in a sandbox. Set its size with `"size": [width, height]`. Use it for buttons, forms, menus, hovers and animations. |
| `video` | An MP4 or WebM that plays muted on a loop, like a GIF |
| `image` | A picture. Clicking enlarges it. |
| `icon` | A drawing in a colored circle. `review.py icons` lists the names and `review.py icons mail` searches them. If you leave it out, one is picked from the title. Check that the pick makes sense. |

**Numbers draw themselves.** Give flow steps a numeric `value` and the path between them gets thinner as the count drops, with the loss printed under it. Give
options a numeric `value` (same unit for all of them) and each gets a comparison bar. `show` is the printed version, such as `"$97 a month"`.

How to record a clip or cut out a live demo: [clips.md](clips.md).

## Canvas layout (the default)

Every page opens as a graph the reviewer can pan, zoom and rearrange, with four views
switched at the top: **Workflow** (a poster: title, panels, and decisions on the right), **Mind map** (title in
the middle, topics branching both ways), **Board** (big cards, decisions in the first row) and **List** (the normal page, built as
`list.html`). Answers are shared between views. Wiring:

- Give a block or a flow step (or branch) an `"id"`.
- Give a decision `"attach": ["step-id", "block-id"]` to pin its number on those, so the reviewer sees what each question is about. An evaluation section can be named too (`"fit"`). No attach means no pin, and a warning.
- `"view": "mind"` picks the view it opens in (`flow`, `mind` or `board`; otherwise the last one they used). Their view and any boxes they move are remembered.
- `"layout": "list"` builds only the plain scrolling page.

A flow with 3 to 6 steps and a few branches reads best. Keep step titles to a few words and notes under 10 words.

## Decisions

Pick one (or several with `"multi": true`):

```json
{"id": "header", "question": "Which header?", "why": "The deciding fact.",
 "links": [{"label": "Product in Admin", "url": "https://..."}, {"label": "Order #1234", "url": "https://..."}], "blocks": [], "recommend": "b", "confirm": false,
 "options": [{"id": "a", "label": "Taller logo", "note": "What happens next", "image": "a.png"},
             {"id": "b", "label": "Logo on the left", "note": "What happens next", "image": "b.png"}]}
```

`links` shows under the question and doesn't count toward the word limit. A decision with no link gets a warning.
`recommend` is an option id (a list with `multi`). Ids are lowercase letters, digits and hyphens.

Approve or reject each item:

```json
{"id": "photos", "question": "Which photos can go live?", "kind": "each",
 "items": [{"id": "p1", "title": "Front view", "image": "p1.jpg", "note": "Replaces the blurry one", "url": "https://..."}]}
```

## Blocks

Every block takes an optional `title`. The reviewer can comment on each block in `context`.

| type | fields |
|---|---|
| `flow` | `steps: [{title, icon? or image/video/demo, value?, note?, status?, label?, branches?: [{when, title, ..., then?: [step]}]}]`. Status: `today` (how it is now, neutral), `done` (works, or a good result), `changed`, `new`, `problem`, `waiting`, `off`. `label` replaces the status wording. The main arrow continues from the step, not from its branches, so put follow-ups that belong to one branch in its `then`. For before and after, use two flows. |
| `compare` | `before: {src, caption?, label?}`, `after: {...}`. Images or clips. `"slider": true` lays two same-size images on top of each other with a handle to drag. |
| `demo` | `src` (an HTML file in the folder), `size?: [w, h]`, `url?` for a link to the real page |
| `funnel` | `items: [{label, value, highlight?}]`, largest first. Draws the shrinking shape and the losses. |
| `people` | `value`, `of` (up to 100), `label`, `icon?`, `show?`, `tone?`: `good` or `bad`. Draws one figure per person or thing. |
| `donut` | `items: [{label, value}]`, `unit?`. Parts of a whole, up to 6. |
| `timeline` | `items: [{at, to?, label, icon?}]`. Times like `"9:30am"` or dates like `"2027-01-15"`, up to 6. `to` draws a span. Close events are nudged apart so labels fit. |
| `images` | `items: [{src, caption?}]` |
| `pins` | `src`, `pins: [{x, y, text}]` with x and y in percent from the top left |
| `video` | `src`, `poster?`, `chapters?: [{at: seconds, label}]` |
| `bars` | `items: [{label, value, icon?, show?, highlight?}]`. `show` is the printed value, such as `"$4,314"`. Use one unit per block. |
| `stats` | `items: [{value, label, icon?}]` |
| `products` | `items: [{title, image?, price?, note?, url?}]` |
| `table` | `head?: []`, `rows: [[]]`. Up to 4 columns. A cell that says only `yes` or `no` becomes a check or a cross. |
| `callout` | `text`, `tone?`: `risk`, `good` or `unknown` |
| `text` | `text` |
| `links` | `items: [{label, url}]` |

## Evaluation pages

`review.py new <folder> --evaluation` starts a page that judges a tool or an idea. It has a `verdict` (`adopt`, `trial`, `skip` or
`undecided`) and five `sections`: `what`, `problem`, `fit`, `proscons` and `alternatives`. Each section has an `answer` and `blocks`. The limit is
900 words. Three more blocks go with it: `fit` (`items: [{need, answer_is, note, url?}]`, where `answer_is` is `yes`, `partly`, `no` or `unknown`),
`proscons` (`pros: []`, `cons: []`) and `alternatives` (`items: [{title, kind, cost, good, bad, url?, best?}]`, covering `tool`, `build` and `keep`).

## Answers

`feedback.json`: `sent_at`, `answers: [{id, question, answered, choice | items, note}]`, `comments: [{on, text}]`, `overall`, and `text`, the
readable version that `wait` and `read` print. `choice` can be `["discuss"]`, shown as "Other": follow the note. With no note, don't proceed.
