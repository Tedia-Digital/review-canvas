"""Build the example, then answer it over HTTP the way the page does."""
import json, os, shutil, subprocess, sys, tempfile, unittest, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "skills/review-canvas"
SCRIPT, EXAMPLE, PORT = ROOT / "scripts/review.py", ROOT / "assets/example", "8796"


class ReviewCanvas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp()).resolve()
        cls.env = {**os.environ, "REVIEW_CANVAS_PORT": PORT, "REVIEW_CANVAS_STORE": str(cls.tmp / "store"),
                   "REVIEW_CANVAS_LOGS": str(cls.tmp / "logs")}
        (cls.tmp / "logs/project").mkdir(parents=True)
        cls.folder = cls.tmp / "example"
        shutil.copytree(EXAMPLE, cls.folder)
        r = cls.run_it("open", cls.folder, "--no-browser")
        assert r.returncode == 0, r.stderr
        cls.url = r.stdout.strip().splitlines()[-1]

    @classmethod
    def tearDownClass(cls):
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health") as r:
            os.kill(json.load(r)["pid"], 15)

    @classmethod
    def run_it(cls, *args, **env):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], env={**cls.env, **env}, capture_output=True, text=True, encoding="utf-8")

    def edited(self, change):
        folder = Path(tempfile.mkdtemp(dir=self.tmp)) / "r"
        shutil.copytree(EXAMPLE, folder)
        d = json.loads((folder / "review.json").read_text(encoding="utf-8"))
        change(d)
        (folder / "review.json").write_text(json.dumps(d), encoding="utf-8")
        return self.run_it("build", folder)

    def post(self, body, url=None, to="feedback", **headers):
        req = urllib.request.Request((url or self.url) + to, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    def status(self, path):
        try:
            with urllib.request.urlopen(self.url + path) as r:
                return r.status, r.headers
        except urllib.error.HTTPError as e:
            return e.code, e.headers

    def version(self, name="example"):
        return json.loads(next((self.tmp / "store").glob(f"{name}-*.json")).read_text(encoding="utf-8"))["version"]

    def test_example_has_no_warnings(self):
        r = self.run_it("build", self.folder)
        self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_new_review_builds(self):
        folder = self.tmp / "fresh"
        self.assertEqual(self.run_it("new", folder).returncode, 0)
        self.assertEqual(self.run_it("build", folder).returncode, 0)

    def test_answers_round_trip(self):
        self.assertEqual(self.post({"version": "old", "text": "x"}), 409)
        self.assertEqual(self.post({"version": self.version(), "text": "1. Which form? Email and password ✓"}), 200)
        r = self.run_it("wait", self.folder)
        self.assertIn("Email and password ✓", r.stdout)

    def test_resume_finds_what_the_chat_missed(self):
        folder, me = self.tmp / "missed", {"REVIEW_CANVAS_CHAT_ID": "chat-1", "REVIEW_CANVAS_CHAT": "Signup work"}
        shutil.copytree(EXAMPLE, folder)
        url = self.run_it("open", folder, "--no-browser", **me).stdout.strip().splitlines()[-1]
        self.assertIn("no answers yet", self.run_it("resume", **me).stdout)
        self.assertEqual(self.post({"version": self.version("missed"), "text": "Pick the short form"}, url), 200)
        with urllib.request.urlopen(url + "status") as r:
            self.assertEqual(json.load(r), {"listening": False, "chat": "Signup work", "unread": True})
        self.assertIn("Nothing to pick up", self.run_it("resume", REVIEW_CANVAS_CHAT_ID="chat-2").stdout)
        self.assertIn("Pick the short form", self.run_it("resume", **me).stdout)
        self.assertIn("Nothing to pick up", self.run_it("resume", **me).stdout)

    def real(self, name):
        """A copy that isn't marked as a sample, so it belongs on the waiting list."""
        folder = self.tmp / name
        shutil.copytree(EXAMPLE, folder)
        d = json.loads((folder / "review.json").read_text(encoding="utf-8"))
        d.pop("sample", None)
        d["title"] = name
        (folder / "review.json").write_text(json.dumps(d), encoding="utf-8")
        return folder, self.run_it("open", folder, "--no-browser").stdout.strip().splitlines()[-1]

    def page(self, url):
        with urllib.request.urlopen(url) as r:
            return r.read().decode("utf-8")

    def test_done_leaves_the_list_until_the_page_changes(self):
        folder, url = self.real("finished")
        self.assertIn("doneButton(document", self.page(url))
        self.assertEqual(self.post({"done": True}, url, "done", Origin="https://evil.example"), 403)
        self.assertIn("finished", self.run_it("list").stdout)
        self.assertEqual(self.post({"done": True}, url, "done"), 200)
        self.assertNotIn("finished", self.run_it("list").stdout)
        self.assertFalse((folder / "feedback.json").exists())
        self.run_it("done", folder, "--undo")
        self.assertIn("finished", self.run_it("list").stdout)
        self.run_it("done", folder)
        self.assertNotIn("finished", self.run_it("list").stdout)
        d = json.loads((folder / "review.json").read_text(encoding="utf-8"))
        d["summary"] += " Changed."
        (folder / "review.json").write_text(json.dumps(d), encoding="utf-8")
        self.run_it("build", folder)
        self.assertIn("finished", self.run_it("list").stdout)

    def test_finds_the_chat_that_made_it(self):
        folder, url = self.real("lost-chat")
        # The chat running these tests may have been saved on it, so start without one.
        (folder / ".chat.json").unlink(missing_ok=True)
        ids = ["%s-0000-4000-8000-000000000000" % (c * 8) for c in "ab"]
        commands = ["ls reviews/lost-chat", "D=reviews/lost-chat; python3 review.py open $D"]
        logs = self.tmp / "logs/project"
        only_mentions = logs / f"{ids[0]}.jsonl"
        for sid, command in zip(ids, commands):
            if sid == ids[1]:
                self.assertFalse(json.loads(self.page(url + "chat"))["found"])
            lines = [{"cwd": str(self.tmp)}, {"aiTitle": "Signup work"},
                     {"message": {"content": [{"type": "tool_use", "input": {"command": command}}]}}]
            (logs / f"{sid}.jsonl").write_text("\n".join(map(json.dumps, lines)), encoding="utf-8")
        found = json.loads(self.page(url + "chat"))
        self.assertTrue(only_mentions.exists())
        self.assertEqual((found["found"], found["name"]), (True, "Signup work"))
        self.assertTrue(found["command"].endswith("claude --resume " + ids[1]))
        self.assertEqual(self.post({"new": True}, url, "chat", Origin="https://evil.example"), 403)

    def test_other_sites_cannot_answer(self):
        body = {"version": self.version(), "text": "x"}
        self.assertEqual(self.post(body, Origin="https://evil.example"), 403)
        self.assertEqual(self.post(body, Origin="null"), 403)
        self.assertEqual(self.post(body, Host="evil.example"), 403)

    def test_files_outside_the_review_stay_private(self):
        self.assertEqual(self.status("..%2Fstore%2Fserver.log")[0], 404)
        self.assertEqual(self.status(".waiting")[0], 404)

    def test_demos_are_sandboxed(self):
        code, headers = self.status("form-short.html")
        self.assertEqual((code, headers["Content-Security-Policy"]), (200, "sandbox allow-scripts"))

    def test_limits(self):
        self.assertIn("words on show", self.edited(lambda d: d["context"].append({"type": "text", "text": "word " * 500})).stderr)
        self.assertIn("the limit is 5", self.edited(lambda d: d["decisions"].extend(d["decisions"])).stderr)
        self.assertIn("no step or block", self.edited(lambda d: d["decisions"][0].update(attach=["nope"])).stderr)
        self.assertIn("no icon called", self.edited(lambda d: d["context"][0]["steps"][0].update(icon="nope")).stderr)

    def test_zero_is_a_real_number(self):
        self.assertEqual(self.edited(lambda d: d["context"][1].update(value=0)).returncode, 0)


if __name__ == "__main__":
    unittest.main()
