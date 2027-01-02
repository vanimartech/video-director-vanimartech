import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import voicefit  # noqa: E402


def row(**values):
    return {k: str(v) for k, v in values.items()}


class VoiceFitTest(unittest.TestCase):
    def test_short_scene_gets_a_hold(self):
        scene = voicefit.plan([row(start=0, end=3, line="x", voice_seconds=5)], lead=0.5, tail=0.5)[0]
        self.assertEqual(scene["hold_seconds"], 3)
        self.assertEqual((scene["voice_start"], scene["voice_end"], scene["new_end"]), (0.5, 5.5, 6))

    def test_long_scene_is_untouched_and_clock_carries_on(self):
        scenes = voicefit.plan([row(start=2, end=12, line="x", voice_seconds=4), row(start=12, end=14)])
        self.assertEqual(scenes[0]["hold_seconds"], 0)
        self.assertEqual((scenes[1]["new_start"], scenes[1]["new_end"]), (10, 12))
        self.assertIsNone(scenes[1]["voice_start"])

    def test_long_freeze_is_flagged(self):
        notes = voicefit.plan([row(start=0, end=1, line="x", voice_seconds=20)])[0]["notes"]
        self.assertTrue(any("shorten" in n for n in notes))

    def test_estimate_handles_mixed_languages(self):
        self.assertAlmostEqual(voicefit.speaking_seconds("one two three", 60), 3)
        self.assertAlmostEqual(voicefit.speaking_seconds("歡迎光臨", 60, 60), 4)
        self.assertAlmostEqual(voicefit.speaking_seconds("打開 app", 60, 60), 3)

    def test_bad_rows(self):
        for rows in ([row(start=3, end=3)], [row(start=0, end=5), row(start=4, end=6)],
                     [row(start=0, end=5, hold_at=9)], [row(start=0, end="nan")], []):
            with self.assertRaises(ValueError):
                voicefit.plan(rows)

    def test_captions_cover_the_voice(self):
        text = voicefit.captions(voicefit.plan([row(start=0, end=9, line="It costs 3.5 dollars. 很好。", voice_seconds=6)], lead=1))
        self.assertIn("It costs 3.5 dollars.", text)
        self.assertEqual(text.count("-->"), 2)
        self.assertIn("00:00:01,000", text)
        self.assertIn("00:00:07,000", text)

    def test_filter_runs_in_ffmpeg(self):
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("ffmpeg is not installed")
        scenes = voicefit.plan([row(start=0, end=1, line="x", voice_seconds=1.5), row(start=1, end=2)], lead=0, tail=0)
        with tempfile.TemporaryDirectory() as folder:
            graph, out = Path(folder, "g.txt"), Path(folder, "o.mp4")
            graph.write_text(voicefit.ffmpeg_filter(scenes, 20))
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=64x64:r=20:d=2", "-filter_complex",
                            graph.read_text(), "-map", "[v]", str(out)], check=True)
            length = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                     str(out)], check=True, capture_output=True, text=True).stdout
        self.assertAlmostEqual(float(length), 2.5, delta=0.11)

    def test_command_line(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = voicefit.main([str(ROOT / "examples/scenes.csv")])
        self.assertEqual(code, 0)
        self.assertIn("Clay room: hold", out.getvalue())


if __name__ == "__main__":
    unittest.main()
