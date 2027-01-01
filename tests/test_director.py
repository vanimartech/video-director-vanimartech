import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

import director as d  # noqa: E402
import film  # noqa: E402

INTRO = HERE.parent / "examples" / "intro.json"
FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = d.main([str(a) for a in args])
    return code, out.getvalue() + err.getvalue()


def plan(**more):
    return {"size": [320, 240], "fps": 12, "scenes": [
        {"beats": 2, "look": "paper-pop", "text": "Hi"}, {"beats": 2, "look": "window-light", "shot": "close", "text": "Yes"}], **more}


class PlanTests(unittest.TestCase):
    def test_intro_has_no_notes_and_is_thirty_seconds(self):
        p = d.settle(d.load(INTRO))
        self.assertEqual(p["seconds"], 30)
        self.assertEqual(d.review(p), [])

    def test_wrong_length_is_refused(self):
        with self.assertRaisesRegex(film.FilmError, "add up to 2 s"):
            d.settle(plan(seconds=30))

    def test_every_bad_field_is_named_at_once(self):
        with self.assertRaises(film.FilmError) as e:
            d.settle(plan(scenes=[{"look": "x"}, {"look": "big-type", "shot": "huge", "beats": 0}]))
        for word in ("scene 1: look", "scene 2: shot", "scene 2: beats"):
            self.assertIn(word, str(e.exception))

    def test_too_much_text_and_twin_scenes(self):
        p = d.settle(plan(scenes=[{"look": "fog-city", "beats": 2, "text": "這一句話真的太長了根本沒有人看得完"}, {"look": "fog-city"}]))
        notes = " ".join(d.review(p))
        self.assertIn("to read", notes)
        self.assertIn("same look and same shot", notes)

    def test_never_list(self):
        p = d.settle(plan(scenes=[{"look": "fog-city", "text": "The BEST ever"}]))
        self.assertIn("never list", " ".join(d.review(p, ["best"])))

    def test_quick_plan_hits_the_length(self):
        for n, secs in ((3, 15), (5, 30), (9, 20)):
            p = d.settle(d.quick_plan(["word " * i for i in range(1, n + 1)], seconds=secs))
            self.assertEqual(p["seconds"], secs)

    def test_cut_times_follow_the_beat(self):
        p = d.settle(plan(bpm=90))
        self.assertAlmostEqual(p["edges"][1], 2 * 60 / 90, places=5)


class AskTests(unittest.TestCase):
    def test_dependent_questions_wait(self):
        now, later = d.open_questions({})
        self.assertIn("viewer", [q[0] for q in now])
        self.assertIn("message", [q[0] for q in later])
        now, _ = d.open_questions({"decisions": {"viewer": "x"}})
        self.assertIn("message", [q[0] for q in now])

    def test_intro_is_settled(self):
        self.assertEqual(run("ask", INTRO)[0], 0)


class PromptTests(unittest.TestCase):
    def test_own_prompt_wins(self):
        s = {"look": "fog-city", "shot": "wide", "move": "push"}
        self.assertIn("wide shot", film.prompt(s))
        self.assertEqual(film.prompt({**s, "prompt": "mine"}), "mine")


@unittest.skipUnless(FFMPEG, "ffmpeg is needed to make a film")
class FilmTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)

    def save(self, p):
        f = self.dir / "film.json"
        f.write_text(json.dumps(p), encoding="utf-8")
        return f

    def test_film_passes_its_own_proof(self):
        code, text = run("make", self.save(plan()), "--out", self.dir / "a.mp4")
        self.assertEqual(code, 0, text)
        self.assertEqual(text.count("PASS"), 6)

    def test_proof_fails_on_another_plan(self):
        run("make", self.save(plan()), "--out", self.dir / "a.mp4")
        other = self.save(plan(size=[640, 480], bpm=100))
        code, text = run("proof", self.dir / "a.mp4", other)
        self.assertEqual(code, 1)
        self.assertIn("FAIL  length", text)
        self.assertIn("FAIL  size", text)

    def test_generator_fills_scenes_and_keeps_existing_clips(self):
        tool = self.dir / "tool.py"
        tool.write_text("import subprocess,sys\nopen(sys.argv[3],'a').write(sys.argv[1]+'\\n')\n"
                        "subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc=size=160x120:rate=12:duration=0.5',sys.argv[2]],check=True)\n")
        log = self.dir / "log.txt"
        cmd = f'"{sys.executable}" "{tool}" "{{prompt}}" {{out}} "{log}"'
        for _ in range(2):
            code, text = run("make", self.save(plan()), "--out", self.dir / "b.mp4", "--generator", cmd)
            self.assertEqual(code, 0, text)
        self.assertEqual(len(log.read_text().splitlines()), 2)

    def test_prompt_text_cannot_become_a_command(self):
        p = plan(scenes=[{"beats": 2, "look": "fog-city", "prompt": 'x"; touch hacked; "{out}'}])
        code, text = run("make", self.save(p), "--out", self.dir / "c.mp4", "--generator", f'"{sys.executable}" -c "import sys; sys.exit(sys.argv[1])" "{{prompt}}"')
        self.assertEqual(code, 2)
        self.assertIn("touch hacked", text)
        self.assertFalse((self.dir / "hacked").exists() or os.path.exists("hacked"))

    def test_never_word_stops_the_film(self):
        words = self.dir / "never.txt"
        words.write_text("yes\n")
        code, _ = run("make", self.save(plan()), "--out", self.dir / "d.mp4", "--never", words)
        self.assertEqual(code, 2)
        self.assertFalse((self.dir / "d.mp4").exists())


if __name__ == "__main__":
    unittest.main()
