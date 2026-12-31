#!/usr/bin/env python3
"""Visual review canvases: build from review.json, open in the browser, collect the reviewer's answers.

  review.py new <folder>      start a folder with a review.json to edit
                              (--evaluation for judging a tool or an idea)
  review.py build <folder>    check review.json and write index.html
  review.py open <folder>     build, make sure the local server is up, open the page
                              (--no-browser prints the link only)
  review.py wait <folder>     block until the reviewer sends answers to the current page, then print them
                              (--after <sent_at> waits for answers newer than that; --again, newer than now)
  review.py read <folder>     print the answers already sent (exit 3 if there are none for this page)
  review.py resume            after a chat restarts: its unread answers, and the reviews it should listen on again
  review.py icons [word]      names you can use for "icon"
  review.py list              reviews still waiting for an answer
  review.py done <folder>     take it off that list without an answer, until the page changes (--undo puts it back)

The page is served on 127.0.0.1 only. Answers land in <folder>/feedback.json; when they send again the
earlier set is kept as feedback-<n>.json. Block and field list: ../references/blocks.md
"""
import argparse, concurrent.futures, datetime, hashlib, html, json, mimetypes, os, re, signal, subprocess, sys, time, webbrowser
import urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = int(os.environ.get("REVIEW_CANVAS_PORT", "8791"))
BASE = f"http://127.0.0.1:{PORT}"
STORE = Path(os.environ.get("REVIEW_CANVAS_STORE", Path.home() / ".agents/reviews"))
TEMPLATE = Path(__file__).resolve().parent.parent / "assets/template.html"
CANVAS = Path(__file__).resolve().parent.parent / "assets/canvas.html"  # the default page: graph views, plus list.html

ICONS = json.loads((Path(__file__).resolve().parent.parent / "assets/icons.json").read_text(encoding="utf-8"))
UI_ICONS = ["check", "x", "triangle-alert", "pen-line", "sparkles", "clock", "minus", "user", "circle-check", "circle-x", "circle-help",
            "maximize-2", "external-link", "hammer", "wrench", "archive", "handshake", "lightbulb"]
CODE = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]
MAX_DECISIONS, MAX_WORDS, MAX_SUMMARY = 5, 450, 50
MAX_EVAL_WORDS = 900
BLOCKS = {"flow", "compare", "images", "pins", "video", "bars", "stats", "products", "table", "callout", "text", "links",
          "funnel", "people", "donut", "timeline", "demo", "fit", "proscons", "alternatives"}
EVIDENCE = {"compare", "images", "pins", "video", "bars", "stats", "products", "funnel", "people", "donut", "timeline", "demo"}
VISUAL = EVIDENCE | {"flow"}
REQUIRED = {"flow": "steps", "compare": "before", "images": "items", "pins": "src", "video": "src", "bars": "items",
            "stats": "items", "products": "items", "table": "rows", "callout": "text", "text": "text", "links": "items",
            "funnel": "items", "people": "value", "donut": "items", "timeline": "items", "demo": "src",
            "fit": "items", "proscons": "pros", "alternatives": "items"}
STATUSES = {"today", "done", "changed", "new", "problem", "waiting", "off"}
NOT_COPY = {"attach", "layout", "view", "type", "src", "poster", "url", "href", "id", "status", "tone", "details", "image", "kind", "recommend", "links", "format", "verdict", "answer_is", "icon", "demo", "video", "at", "to", "size"}
SECTIONS = ["what", "problem", "fit", "proscons", "alternatives"]  # evaluation pages, in this order
VERDICTS = {"adopt", "trial", "skip", "undecided"}
ANSWERS = {"yes", "partly", "no", "unknown"}
KINDS = {"tool", "build", "keep"}  # always covered; "hire" is optional

STARTER = {
    "title": "What needs deciding, in plain words",
    "project": "Client or project",
    "summary": "What happened and what you recommend, in one or two sentences.",
    "context": [{"type": "flow", "title": "How it works after this change", "steps": [
        {"title": "First step", "status": "done"}, {"id": "change", "title": "The part that changes", "status": "changed", "note": "Why"}]}],
    "decisions": [{"id": "first", "attach": ["change"], "question": "One question?", "why": "The one fact that decides it.", "blocks": [],
                   "recommend": "yes", "options": [{"id": "yes", "label": "Yes", "note": "What happens next"},
                                                   {"id": "no", "label": "No", "note": "What happens instead"}]}],
    "details": [],
}

EVAL_STARTER = {
    "format": "evaluation",
    "title": "Should we use <tool>?",
    "project": "Client or project",
    "verdict": "undecided",
    "summary": "The verdict and the main reason, in one or two sentences.",
    "sections": {
        "what": {"answer": "What it does and the problem it's built to solve.", "links": [], "blocks": [
            {"type": "flow", "title": "How it works", "steps": [{"title": "You connect it"}, {"title": "It does this"}, {"title": "You get this"}]}]},
        "problem": {"answer": "The problem we have today that it could help with.", "blocks": []},
        "fit": {"answer": "Whether it solves that problem.", "blocks": [
            {"type": "fit", "items": [{"need": "What we need", "answer_is": "unknown", "note": "The evidence", "url": "https://"}]}]},
        "proscons": {"answer": "What matters most on each side.", "blocks": [{"type": "proscons", "pros": ["..."], "cons": ["..."]}]},
        "alternatives": {"answer": "The best other route.", "blocks": [{"type": "alternatives", "items": [
            {"title": "A similar tool", "kind": "tool", "cost": "$0", "good": "...", "bad": "...", "url": "https://"},
            {"title": "Build it ourselves", "kind": "build", "cost": "$0", "good": "...", "bad": "..."},
            {"title": "Keep what we have", "kind": "keep", "cost": "$0", "good": "...", "bad": "..."}]}]},
    },
    "decisions": [{"id": "verdict", "question": "What should we do?", "why": "The one fact that decides it.", "links": [],
                   "recommend": "skip", "options": [{"id": "trial", "label": "Try it", "note": "What happens next"},
                                                     {"id": "skip", "label": "Skip it", "note": "What happens next"}]}],
    "details": [],
}


def die(msg):
    sys.exit(f"review: {msg}")


def walk(node, key=None):
    """Yield (key, string) for every string in the review."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield from walk(v, k)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v, key)
    elif isinstance(node, str):
        yield key, node


def copy_words(node):
    """Words the reviewer has to read. Skips ids, links and the collapsed details."""
    if isinstance(node, dict):
        return sum(copy_words(v) for k, v in node.items() if k not in NOT_COPY)
    if isinstance(node, list):
        return sum(copy_words(v) for v in node)
    return len(node.split()) if isinstance(node, str) else 0


def guess_icon(*texts):
    for text in texts:
        for name, words in ICONS["words"]:
            if text and re.search(rf"\b(?:{words})", text, re.I):
                return name
    return None


def add_icons(d):
    """Give every step, option and timeline item a picture, and ship only the drawings this page uses."""
    def steps(b):
        for s in b.get("steps") or []:
            yield s
            for x in s.get("branches") or []:
                yield x
                yield from x.get("then") or []
    groups = [d.get("context") or [], d.get("details") or []] + [q.get("blocks") or [] for q in d["decisions"]]
    groups += [s.get("blocks") or [] for s in (d.get("sections") or {}).values()]
    todo = []
    for b in (b for g in groups for b in g):
        todo += [*steps(b)] + (b.get("items") or [] if b.get("type") in ("timeline", "stats") else [])
    todo += [o for q in d["decisions"] for o in q.get("options") or []]
    for x in todo:
        if not x.get("icon") and not any(x.get(k) for k in ("image", "video", "demo")):
            name = guess_icon(x.get("title") or x.get("label"), x.get("note"))
            if name:
                x["icon"] = name
    used = {v for k, v in walk(d) if k == "icon"} | set(UI_ICONS)
    d["_icons"] = {n: ICONS["icons"][n] for n in sorted(used) if n in ICONS["icons"]}


def check_evaluation(d):
    errors, secs = [], d.get("sections") or {}
    if d.get("verdict") not in VERDICTS:
        errors.append(f'"verdict" must be one of {sorted(VERDICTS)}')
    if list(secs) != SECTIONS:
        errors.append(f"sections must be these five, in this order: {', '.join(SECTIONS)}")
    for k, s in secs.items():
        if not s.get("answer"):
            errors.append(f'section "{k}" needs "answer", its point in a sentence or two')
        for b in s.get("blocks") or []:
            if b.get("type") == "fit" and any(i.get("answer_is") not in ANSWERS for i in b.get("items", [])):
                errors.append(f'every fit item needs "answer_is": one of {sorted(ANSWERS)}')
            if b.get("type") == "proscons" and not b.get("cons"):
                errors.append('proscons block needs "cons"')
    if not any(b.get("type") in VISUAL for b in secs.get("what", {}).get("blocks") or []):
        errors.append('section "what" has to show the tool working: a screenshot, video or flow')
    for k in ("fit", "proscons", "alternatives"):
        if not any(b.get("type") == k for b in secs.get(k, {}).get("blocks") or []):
            errors.append(f'section "{k}" needs a "{k}" block')
    kinds = {i.get("kind") for b in secs.get("alternatives", {}).get("blocks") or [] if b.get("type") == "alternatives" for i in b["items"]}
    if not KINDS <= kinds <= KINDS | {"hire"}:
        errors.append('alternatives must cover "tool", "build" (custom) and "keep" (what we do now). "hire" is the only other kind')
    return errors


def check(d, folder):
    errors, warnings = [], []
    evaluation = d.get("format") == "evaluation"
    if evaluation:
        errors += check_evaluation(d)
    max_words = MAX_EVAL_WORDS if evaluation else MAX_WORDS
    for k in ("title", "summary", "decisions"):
        if not d.get(k):
            errors.append(f'"{k}" is missing')
    if d.get("layout", "canvas") not in ("canvas", "list"):
        errors.append('"layout" is "canvas" (the default) or "list"')
    if d.get("view", "flow") not in ("flow", "mind", "board"):
        errors.append('"view" is "flow", "mind" or "board"')
    decisions = d.get("decisions") or []
    if len(decisions) > MAX_DECISIONS:
        errors.append(f"{len(decisions)} decisions; the limit is {MAX_DECISIONS}. Decide the small ones yourself and list them in details, or make a second page later")
    if len(str(d.get("summary", "")).split()) > MAX_SUMMARY:
        errors.append(f"summary is over {MAX_SUMMARY} words")
    words = copy_words(d)
    if words > max_words:
        errors.append(f"{words} words on show; the limit is {max_words}. Turn text into a visual, cut it, or move it to details")
    targets = {f"c{n}" for n in range(len(d.get("context") or []))} | set(d.get("sections") or {})
    for b in d.get("context") or []:
        for s in [b, *b.get("steps", [])]:
            targets |= {x["id"] for x in [s, *(s.get("branches") or [])] if x.get("id")}
    seen = set()
    for q in decisions:
        i = q.get("id", "")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", i):
            errors.append(f'decision id "{i}" must be lowercase letters, digits and hyphens')
        if i in seen:
            errors.append(f'decision id "{i}" is used twice')
        seen.add(i)
        if not q.get("question"):
            errors.append(f'decision "{i}" has no question')
        if not any(k in ("url", "href") or "](http" in v for k, v in walk(q)):
            warnings.append(f'decision "{i}" links to nothing. Add "links" to the product, order, card or page it is about')
        if d.get("layout") != "list" and d.get("context") and not q.get("attach"):
            warnings.append(f'decision "{i}" has no "attach", so nothing on the canvas points to it. Name the step or block it is about')
        for a in [q["attach"]] if isinstance(q.get("attach"), str) else q.get("attach") or []:
            if a not in targets:
                errors.append(f'decision "{i}" attaches to "{a}", but no step or block has that id')
        opts, items = q.get("options") or [], q.get("items") or []
        entries = items if q.get("kind") == "each" else opts
        ids = [e.get("id") for e in entries]
        if None in ids or len(set(ids)) != len(ids):
            errors.append(f'decision "{i}": every option or item needs its own id')
        if q.get("kind") == "each":
            if not items:
                errors.append(f'decision "{i}" is kind "each" but has no items')
        elif not 2 <= len(opts) <= 4:
            errors.append(f'decision "{i}" needs 2 to 4 options')
        if "discuss" in ids:
            errors.append(f'decision "{i}": "discuss" is added to every page already')
        rec = q.get("recommend")
        if rec is not None and not set(rec if isinstance(rec, list) else [rec]) <= set(ids):
            errors.append(f'decision "{i}" recommends an option that does not exist')
        if rec is None and q.get("kind") != "each":
            warnings.append(f'decision "{i}" has no recommendation')
    groups = [d.get("context") or [], d.get("details") or []] + [q.get("blocks") or [] for q in decisions]
    groups += [s.get("blocks") or [] for s in (d.get("sections") or {}).values()]
    kinds = set()
    for n, group in enumerate(groups):
        for b in group:
            kind = b.get("type")
            if kind not in BLOCKS:
                errors.append(f'unknown block type "{kind}"')
                continue
            if b.get(REQUIRED[kind]) in (None, "", []):
                errors.append(f'{kind} block needs "{REQUIRED[kind]}"')
            if kind == "compare" and not b.get("after"):
                errors.append('compare block needs "after"')
            if n != 1:
                kinds.add(kind)
            for s in b.get("steps", []):
                branches = s.get("branches", [])
                for t in [s, *branches, *(x for r in branches for x in r.get("then", []))]:
                    if t.get("status") and t["status"] not in STATUSES:
                        errors.append(f'flow status "{t["status"]}" is not one of {sorted(STATUSES)}')
    pictured = any(e.get(k) for k in ("image", "video", "demo") for q in decisions for e in (q.get("options") or []) + (q.get("items") or []))
    if not kinds & VISUAL and not pictured:
        errors.append("nothing visual on the page. If a picture wouldn't help, this should be a chat question instead")
    if words > 250 and not evaluation:
        warnings.append(f"{words} words on show. Aim for under 250: turn notes into icons, numbers, pictures or clips")
    for text in (x.get("note") or "" for g in groups[:1] + groups[2:] for b in g for x in b.get("steps") or []):
        if len(text.split()) > 9:
            warnings.append(f'long step note ({len(text.split())} words): "{text[:50]}". Keep it under 10, or show it')
    if not kinds & EVIDENCE and not pictured:
        warnings.append("only icons on this page. Add a real picture, a clip, a live demo or a chart")
    for b in (b for g in groups for b in g):
        if b.get("type") == "people" and not (isinstance(b.get("of"), int) and 0 < b["of"] <= 100 and 0 <= b["value"] <= b["of"]):
            errors.append('people block needs whole numbers: "value" out of "of", with "of" up to 100')
        if b.get("type") in ("funnel", "donut") and any(not isinstance(i.get("value"), (int, float)) for i in b["items"]):
            errors.append(f'every {b["type"]} item needs a number in "value"')
        if b.get("type") == "timeline" and any("at" not in i for i in b["items"]):
            errors.append('every timeline item needs "at": a time like "9:30am" or a date like "2027-01-15"')
    remote = set()
    for k, v in walk(d):
        if k == "icon" and v not in ICONS["icons"]:
            errors.append(f'no icon called "{v}". See `review.py icons`')
        if "—" in v:
            warnings.append(f'em dash in: "{v[:60]}"')
        if k in ("src", "poster", "image", "video", "demo"):
            if v.startswith("https://"):
                remote.add(v)
            else:
                f = (folder / v).resolve()
                if not f.is_relative_to(folder):
                    errors.append(f"{v} is outside the review folder; copy it in")
                elif not f.is_file():
                    errors.append(f"file not found: {v}")

    def reachable(u):
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0", "Range": "bytes=0-0"})
            with urllib.request.urlopen(req, timeout=8):
                return None
        except Exception as e:
            return f"image didn't load ({e}): {u}"
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        warnings += [w for w in pool.map(reachable, sorted(remote)) if w]
    return errors, warnings, words


def digest(o):
    return hashlib.sha256(json.dumps(o, sort_keys=True).encode()).hexdigest()[:12]


def review_id(folder):
    slug = re.sub(r"[^a-z0-9]+", "-", folder.name.lower()).strip("-")
    return f"{slug}-{hashlib.sha256(str(folder).encode()).hexdigest()[:6]}"


def load(folder):
    f = folder / "review.json"
    if not f.is_file():
        die(f"no review.json in {folder}")
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except ValueError as e:
        die(f"review.json is not valid JSON: {e}")


def build(folder):
    d = load(folder)
    errors, warnings, words = check(d, folder)
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    if errors:
        die("fix these first:\n  - " + "\n  - ".join(errors))
    d["_id"], d["_version"] = review_id(folder), digest(d)
    for q in d["decisions"]:
        q["_key"] = digest(q)  # a draft answer is dropped if its question changes
    d.setdefault("layout", "canvas")  # after the digest, so pages built before this became the default keep their answers
    add_icons(d)
    data = json.dumps(d, ensure_ascii=False).replace("<", "\\u003c")
    listing = TEMPLATE.read_text(encoding="utf-8")
    page = listing.replace("__TITLE__", html.escape(d["title"])).replace("__DATA__", data)
    if d["layout"] != "list":
        # The graph page borrows the list page's styles and block drawing, so the two never drift apart.
        css = listing[listing.index("<style>") + 7:listing.index("</style>")]
        js = listing[listing.index("const esc="):listing.index("if(location.search==='?shot')")]
        (folder / "list.html").write_text(page, encoding="utf-8")
        page = (CANVAS.read_text(encoding="utf-8").replace("__SHARED_CSS__", css).replace("__SHARED_JS__", js)
                .replace("__TITLE__", html.escape(d["title"])).replace("__DATA__", data))
    (folder / "index.html").write_text(page, encoding="utf-8")
    STORE.mkdir(parents=True, exist_ok=True)
    (STORE / f"{d['_id']}.json").write_text(json.dumps(
        {"folder": str(folder), "title": d["title"], "project": d.get("project", ""), "version": d["_version"],
         "sample": bool(d.get("sample"))}), encoding="utf-8")
    count = len(d["decisions"])
    minutes = max(1, round(words / 200 + count / 3))
    print(f"built {folder / 'index.html'} ({count} decisions, {words} words, about {minutes} min to review)")
    return d["_id"]


def entry(rid):
    f = STORE / f"{rid}.json"
    if not re.fullmatch(r"[a-z0-9-]+", rid) or not f.is_file():
        return None
    e = json.loads(f.read_text(encoding="utf-8"))
    return e if Path(e["folder"], "index.html").is_file() else None


def feedback(folder, version):
    f = Path(folder, "feedback.json")
    if f.is_file():
        fb = json.loads(f.read_text(encoding="utf-8"))
        if fb.get("version") == version:
            return fb
    return None


def listening(folder):
    """True while an agent's `wait` is running on this review (it touches the file every 2 seconds)."""
    f = Path(folder, ".waiting")
    return f.is_file() and time.time() - f.stat().st_mtime < 7


def chat():
    """The chat running this command, so the page can say where to go. Any agent can set the two REVIEW_CANVAS_CHAT variables."""
    sid = os.environ.get("REVIEW_CANVAS_CHAT_ID") or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    name = os.environ.get("REVIEW_CANVAS_CHAT", "")
    pid = os.environ.get("CLAUDE_PID", "")
    if not name and pid.isdigit():
        try:
            s = json.loads((Path.home() / f".claude/sessions/{pid}.json").read_text(encoding="utf-8"))
            name = s.get("name") or "" if s.get("sessionId") == sid else ""
        except (OSError, ValueError, AttributeError):
            pass
    return {"id": sid, "name": name}


def owner(folder):
    try:
        o = json.loads(Path(folder, ".chat.json").read_text(encoding="utf-8"))
        return o if isinstance(o, dict) else {}
    except (OSError, ValueError):
        return {}


def note(folder, **changes):
    tmp = Path(folder, ".chat.tmp")
    tmp.write_text(json.dumps({**owner(folder), **changes}), encoding="utf-8")
    tmp.replace(Path(folder, ".chat.json"))


def claim(folder):
    c = chat()
    if c["id"] or c["name"]:
        note(folder, **c)


def state(folder, version):
    """What the page tells the reviewer: is an agent listening, which chat it is, and are there answers nobody has read."""
    o, fb = owner(folder), feedback(folder, version)
    return {"listening": listening(folder), "chat": o.get("name", ""), "unread": bool(fb and fb["sent_at"] != o.get("read"))}


def resume():
    me = chat()["id"]
    if not me:
        die("can't tell which chat this is; set REVIEW_CANVAS_CHAT_ID, or use list and read")
    found = False
    for f in sorted(STORE.glob("*.json")):
        e = entry(f.stem)
        if not e or owner(e["folder"]).get("id") != me:
            continue
        fb = feedback(e["folder"], e["version"])
        if fb and fb["sent_at"] != owner(e["folder"]).get("read"):
            print(f"== {e['title']}: unread answers")
            show(fb, Path(e["folder"]))
        elif not fb and not set_aside(e) and not listening(e["folder"]):
            print(f"== {e['title']}: no answers yet. Listen again, in the background:\n  python3 {Path(__file__).resolve()} wait '{e['folder']}'")
        else:
            continue
        found = True
    if not found:
        print("Nothing to pick up in this chat.")


def set_aside(e):
    """The reviewer marked this version done without answering. A new version goes back on the list."""
    return owner(e["folder"]).get("done") == e["version"]


def pending():
    out = []
    for f in sorted(STORE.glob("*.json"), key=lambda p: -p.stat().st_mtime):
        e = entry(f.stem)
        if e and not e.get("sample") and not feedback(e["folder"], e["version"]) and not set_aside(e):
            out.append((f.stem, e))
    return out


LOGS = Path(os.environ.get("REVIEW_CANVAS_LOGS", Path.home() / ".claude/projects"))
EDITORS = [("cursor", "/Applications/Cursor.app/Contents/Resources/app/bin/cursor", ".cursor"),
           ("vscode", "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code", ".vscode")]


def editor_command():
    """The editor on this Mac that has the Claude Code extension: (link scheme, its command), or None."""
    for scheme, command, home in EDITORS if sys.platform == "darwin" else []:
        if Path(command).is_file() and any(Path.home().glob(f"{home}/extensions/anthropic.claude-code-*")):
            return scheme, command
    return None


def read_log(log):
    """A Claude Code chat's folder and title, from its log."""
    cwd = title = ""
    with log.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if (not cwd and '"cwd"' in line) or '"aiTitle"' in line or '"customTitle"' in line:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                cwd = cwd or d.get("cwd") or ""
                title = d.get("customTitle") or d.get("aiTitle") or title
    return cwd, title


def made_here(log, folder):
    """How many times this chat wrote the review or ran a command on it. Chats that only mention it count zero."""
    path = r"[\"']?[^\s\"';|&]*" + re.escape(folder.name) + r"(?![\w-])"
    verb = r"\b(?:new|build|open|wait)\s+"
    # The folder as written, or held in a shell variable first: D=reviews/x; review.py open $D
    ran = re.compile(rf"{verb}{path}|(?s:\b(\w+)={path}.*?{verb}[\"']?\$\{{?\1\b)")
    n = 0
    with log.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if folder.name not in line or '"tool_use"' not in line:
                continue
            try:
                content = json.loads(line)["message"]["content"]
            except (ValueError, KeyError, TypeError):
                continue
            for c in content if isinstance(content, list) else []:
                i = c.get("input") if isinstance(c, dict) and c.get("type") == "tool_use" else None
                if isinstance(i, dict):
                    n += i.get("file_path") == str(folder / "review.json") or bool(ran.search(str(i.get("command", ""))))
    return n


def find_chat(folder):
    """The Claude Code chat that made this review: (id, title, folder it runs in), or None. Reviews from before the
    chat was saved on them are looked up in the chat logs once, and the match is saved."""
    folder, known = Path(folder), owner(folder)
    sid = str(known.get("id", ""))
    if re.fullmatch(r"[0-9a-f-]{36}", sid):
        for log in LOGS.glob(f"*/{sid}.jsonl"):
            cwd, title = read_log(log)
            return sid, title or known.get("name", ""), cwd
    if sid or not LOGS.is_dir():
        return None
    made = (folder / "review.json").stat().st_mtime if (folder / "review.json").is_file() else 0
    logs = [p for p in LOGS.glob("*/*.jsonl") if p.stat().st_mtime >= made]
    best = max(((made_here(p, folder), p) for p in logs), key=lambda x: x[0], default=(0, None))
    if not best[0]:
        return None
    cwd, title = read_log(best[1])
    note(folder, id=best[1].stem, name=title)
    return best[1].stem, title, cwd


def chat_info(e, new=False):
    """What the page needs to offer the chat, and the link that opens it."""
    folder = Path(e["folder"])
    found = None if new else find_chat(folder)
    root = next((p for p in [folder, *folder.parents] if (p / ".git").exists()), folder)
    cwd = Path(found[2]) if found and found[2] and Path(found[2]).is_dir() else root
    script = Path(__file__).resolve()
    message = (f'I answered the review canvas "{e["title"]}". Read my answers with: '
               f"python3 '{script}' read '{folder}' . Then check what has been done since, and continue from my answers.")
    editor = editor_command()
    query = f"session={found[0]}" if found else "prompt=" + urllib.parse.quote(message, safe="")
    return {"hasClaude": LOGS.is_dir(), "found": bool(found), "name": found[1] if found else "", "message": message, "short": f'I answered the review canvas "{e["title"]}".', "canOpen": bool(editor),
            "command": f'cd "{cwd}" && claude' + (f" --resume {found[0]}" if found else "")}, editor, cwd, query


def open_chat(e, new):
    info, editor, cwd, query = chat_info(e, new)
    if not editor:
        return info, False
    env = {k: v for k, v in os.environ.items() if not k.startswith(("VSCODE_", "ELECTRON_"))}
    # A chat only opens in the window that has its folder, so bring that window forward first.
    front = subprocess.run([editor[1], str(cwd)], env=env, capture_output=True, timeout=20)
    time.sleep(2)
    ran = subprocess.run(["/usr/bin/open", f"{editor[0]}://anthropic.claude-code/open?{query}"], env=env, capture_output=True, timeout=20)
    return info, front.returncode == 0 and ran.returncode == 0


CHAT_JS = """<script>
{const box=document.getElementById('sent');if(box)new MutationObserver(async()=>{const h=box.querySelector('h2')
 if(!box.open||!h||!['Sent','Saved'].includes(h.textContent)||box.querySelector('[data-chat]'))return
 const live=h.textContent==='Sent',el=(tag,text)=>Object.assign(document.createElement(tag),{textContent:text}),row=el('div','');row.dataset.chat='1';row.setAttribute('role','status')
 row.style.cssText='display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:14px 0';row.append(el('span','Looking for the chat…'));document.getElementById('shut').before(row)
 let c;try{const x=await fetch('./chat');if(!x.ok)throw 0;c=await x.json();if(!c.hasClaude)throw 0}catch{row.remove();return}
 const say=text=>{const p=el('p',text);p.style.flexBasis='100%';p.style.margin='0';row.querySelector('p')?.remove();row.append(p)}
 const copy=text=>navigator.clipboard.writeText(text).then(()=>true,()=>false)
 const go=async(b,isNew)=>{const old=!isNew&&c.found,text=old?c.short:c.message,label=b.textContent
  if(!c.canOpen){const cmd=isNew&&c.found?c.command.replace(/ --resume .*/,''):c.command;return say(await copy(cmd)?`Copied. Paste it in a terminal, then type: ${text}`:`Run this in a terminal: ${cmd} . Then type: ${text}`)}
  const copied=old&&!live&&await copy(text);b.disabled=true;b.textContent='Opening…';let ok=false
  try{ok=(await fetch('./chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({new:isNew})})).ok}catch{}
  b.disabled=false;b.textContent=label
  say(!ok?`That didn’t open. In a terminal, run: ${c.command}`:!old?'A new chat is opening with your message filled in. Press Enter there to start it.':live?'Opening it in your editor.':copied?'Opening it in your editor. A short “I answered” message is copied, so paste it there and press Enter.':'Opening it in your editor. Type “I answered” there and press Enter.')}
 const add=(text,isNew,main)=>{const b=el('button',text);b.type='button';if(main)b.className='main';b.onclick=()=>go(b,isNew);row.append(b)}
 row.replaceChildren();if(c.found)add('Open the chat',false,true);else if(!live)row.append(el('span','I couldn’t find the chat that made this.'))
 if(!live)add('Start a new chat',true,!c.found)
}).observe(box,{attributes:true,attributeFilter:['open'],childList:true})}
</script>"""


# The server adds this to each page it serves, so pages built before it existed get the button too.
DONE_JS = """<script>
async function setDone(url,on){try{const x=await fetch(url+'done',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({done:on})});return x.ok}catch{return false}}
function doneButton(b,url,on,after){const draw=()=>{b.textContent=on?'Marked done. Undo':'Mark done';b.title=on?'Put it back on the waiting list':'Take it off the waiting list without answering';after&&after(on)}
 b.type='button';draw();b.onclick=async()=>{b.disabled=true;if(await setDone(url,!on)){on=!on;draw()}else b.textContent="That didn't work. Try again";b.disabled=false};return b}
</script>"""


def done_button(e):
    on = json.dumps(set_aside(e))
    return DONE_JS + f"<script>{{const s=document.getElementById('send');if(s)s.before(doneButton(document.createElement('button'),'./',{on}))}}</script>"


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def reply(self, code, body, ctype="application/json"):
        body = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", f"{ctype}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        # Blocks other websites from reaching this server through the browser.
        ok = self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")
        origin = self.headers.get("Origin")
        return ok and (origin is None or origin in (BASE, f"http://localhost:{PORT}"))

    def do_GET(self):
        if not self.local():
            return self.reply(403, "{}")
        path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path)
        if path == "/health":
            return self.reply(200, json.dumps({"app": "review-canvas", "code": CODE, "pid": os.getpid()}))
        if path == "/":
            rows = "".join(f'<li><div><a href="/r/{i}/">{html.escape(e["title"])}</a> <span>{html.escape(e["project"])}</span></div><button data-url="/r/{i}/"></button></li>'
                           for i, e in pending()) or "<li>Nothing is waiting for you.</li>"
            return self.reply(200, f"""<!DOCTYPE html><title>Waiting for review</title><meta name=viewport content="width=device-width">
<style>:root{{color-scheme:light dark}}body{{font:17px/1.5 system-ui;max-width:720px;margin:48px auto;padding:0 20px}}ul{{padding:0;list-style:none}}li{{padding:14px 0;display:flex;gap:16px;justify-content:space-between;align-items:center}}a{{font-weight:600}}span{{opacity:.65;margin-left:8px}}button{{font:inherit;font-size:15px;padding:6px 12px;flex:none;cursor:pointer}}.off a{{opacity:.55;text-decoration:line-through}}</style>
<h1>Waiting for your review</h1><ul>{rows}</ul>{DONE_JS}
<script>document.querySelectorAll('[data-url]').forEach(b=>doneButton(b,b.dataset.url,false,on=>b.parentElement.classList.toggle('off',on)))</script>""", "text/html")
        m = re.fullmatch(r"/r/([a-z0-9-]+)/(.*)", path)
        e = m and entry(m[1])
        if not e:
            return self.reply(404, "{}")
        if m[2] == "status":
            return self.reply(200, json.dumps(state(e["folder"], e["version"])))
        if m[2] == "chat":
            return self.reply(200, json.dumps(chat_info(e)[0]))
        root = Path(e["folder"]).resolve()
        f = (root / (m[2] or "index.html")).resolve()
        if not f.is_relative_to(root) or not f.is_file() or any(p.startswith(".") for p in f.relative_to(root).parts):
            return self.reply(404, "{}")
        if f in (root / "index.html", root / "list.html") and not e.get("sample"):
            extra = "" if feedback(e["folder"], e["version"]) else done_button(e)
            return self.reply(200, f.read_text(encoding="utf-8") + CHAT_JS + extra, "text/html")
        self.send_file(f)

    def send_file(self, f):
        size = f.stat().st_size
        start, end, code = 0, size - 1, 200
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if m and (m[1] or m[2]) and size:  # video seeking needs ranges
            if m[1]:
                start, end = int(m[1]), min(int(m[2] or size - 1), size - 1)
            else:
                start = max(0, size - int(m[2]))
            if start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                return self.end_headers()
            code = 206
        self.send_response(code)
        self.send_header("Content-Type", mimetypes.guess_type(f.name)[0] or "application/octet-stream")
        if f.suffix in (".html", ".svg") and f.name not in ("index.html", "list.html"):
            self.send_header("Content-Security-Policy", "sandbox allow-scripts")  # a demo can run, but can't answer for the reviewer
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(end - start + 1))
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        try:
            with f.open("rb") as fh:
                fh.seek(start)
                left = end - start + 1
                while left > 0 and (chunk := fh.read(min(left, 1 << 18))):
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        m = re.fullmatch(r"/r/([a-z0-9-]+)/(feedback|done|chat)", self.path)
        e = m and entry(m[1])
        if not self.local() or not e or not 0 < n < 2_000_000 or "json" not in self.headers.get("Content-Type", ""):
            self.close_connection = True
            return self.reply(403, "{}")
        try:
            fb = json.loads(self.rfile.read(n))
            if m[2] == "done":
                note(e["folder"], done=e["version"] if fb["done"] is True else "")
                return self.reply(200, '{"ok": true}')
            if m[2] == "chat":
                info, ok = open_chat(e, fb["new"] is True)
                return self.reply(200 if ok else 500, json.dumps(info))
            version = fb["version"]
        except (ValueError, KeyError, TypeError):
            return self.reply(400, "{}")
        if version != e["version"]:
            return self.reply(409, '{"error": "changed"}')
        folder = Path(e["folder"])
        fb["sent_at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        now = folder / "feedback.json"
        if now.exists():
            k = 1
            while (folder / f"feedback-{k}.json").exists():
                k += 1
            now.rename(folder / f"feedback-{k}.json")
        tmp = folder / ".feedback.tmp"
        tmp.write_text(json.dumps(fb, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.rename(now)
        self.reply(200, json.dumps({"ok": True, **state(folder, version)}))


def healthy():
    try:
        with urllib.request.urlopen(f"{BASE}/health", timeout=2) as r:
            h = json.load(r)
            return h if h.get("app") == "review-canvas" else None
    except Exception:
        return None


def ensure_server():
    h = healthy()
    if h and h.get("code") == CODE:
        return
    if h and h.get("pid"):  # an older copy of this server: replace it
        os.kill(h["pid"], signal.SIGTERM)
        time.sleep(0.5)
    STORE.mkdir(parents=True, exist_ok=True)
    with (STORE / "server.log").open("a") as log:
        subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "serve"], stdin=subprocess.DEVNULL,
                         stdout=log, stderr=log, start_new_session=True, cwd=STORE)
    for _ in range(40):
        time.sleep(0.15)
        if healthy():
            return
    die(f"the server didn't start on port {PORT}; see {STORE / 'server.log'}")


def show(fb, folder):
    note(folder, read=fb["sent_at"])
    print(f"Answers sent at {fb['sent_at']}\n")
    print(fb.get("text", "").strip() or json.dumps(fb, indent=2))
    print(f"\n[agent] They can change this and send again. Keep listening now, in the background:\n"
          f"  python3 {Path(__file__).resolve()} wait '{folder}' --after {fb['sent_at']}")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["new", "build", "open", "wait", "read", "list", "done", "resume", "icons", "serve"])
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--again", action="store_true")
    ap.add_argument("--after")
    ap.add_argument("--undo", action="store_true")
    ap.add_argument("--evaluation", action="store_true")
    a = ap.parse_args()
    if a.cmd == "serve":
        return ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    if a.cmd == "list":
        for i, e in pending():
            print(f"{e['title']}  {BASE}/r/{i}/  {e['folder']}")
        return
    if a.cmd == "resume":
        return resume()
    if a.cmd == "icons":
        return print("\n".join(n for n in sorted(ICONS["icons"]) if not a.folder or a.folder in n))
    if not a.folder:
        die("give the review folder")
    folder = Path(a.folder).expanduser().resolve()
    if a.cmd == "new":
        folder.mkdir(parents=True, exist_ok=True)
        f = folder / "review.json"
        if f.exists():
            die(f"{f} already exists")
        f.write_text(json.dumps(EVAL_STARTER if a.evaluation else STARTER, indent=2), encoding="utf-8")
        return print(f)
    if a.cmd == "build":
        build(folder)
    elif a.cmd == "open":
        rid = build(folder)
        claim(folder)
        ensure_server()
        url = f"{BASE}/r/{rid}/"
        if not a.no_browser:
            webbrowser.open(url)
        print(url)
    elif a.cmd == "done":
        e = entry(review_id(folder)) or die("build this review first")
        note(folder, done="" if a.undo else e["version"])
        print(f"{'back on' if a.undo else 'off'} the waiting list: {e['title']}")
    else:
        e = entry(review_id(folder)) or die("build this review first")
        # Look the version up on every pass: after a rebuild, a waiter that was already running has to wake for answers
        # to the new page. Answers to an older version still don't count.
        def latest():
            return feedback(folder, (entry(review_id(folder)) or e)["version"])

        if a.cmd == "wait":
            claim(folder)
        fb = latest()
        seen = a.after or (fb["sent_at"] if a.again and fb else None)
        while a.cmd == "wait" and (not fb or fb["sent_at"] == seen):
            (folder / ".waiting").touch()
            time.sleep(2)
            fb = latest()
        if not fb:
            print("No answers for the current page yet.")
            sys.exit(3)
        show(fb, folder)


if __name__ == "__main__":
    main()
