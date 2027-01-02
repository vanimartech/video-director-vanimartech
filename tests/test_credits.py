import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import credits as ledger  # noqa: E402


def row(**changes):
    base = dict(file="a.png", title="A", creator="Studio", source_url="https://example.com/a",
                license="CC-BY-4.0", license_url="https://example.com/license",
                retrieved="2026-12-01", source_version="v1", modified="no", changes="", sha256="")
    base.update(changes)
    return base


def blocks(rows, **options):
    return [m for level, _, m in ledger.check(rows, **options) if level == "BLOCK"]


class LedgerTest(unittest.TestCase):
    def test_complete_row_passes(self):
        self.assertEqual(blocks([row()]), [])

    def test_unknown_license_blocks(self):
        self.assertEqual(len(blocks([row(license="")])), 1)

    def test_noncommercial_depends_on_use(self):
        rows = [row(license="CC-BY-NC-4.0")]
        self.assertEqual(len(blocks(rows)), 1)
        self.assertEqual(blocks(rows, use="noncommercial"), [])

    def test_no_derivatives_blocks_modified(self):
        self.assertTrue(blocks([row(license="CC-BY-ND-4.0", modified="yes", changes="cropped")]))

    def test_missing_credit_fields_block(self):
        self.assertEqual(len(blocks([row(creator="", license_url="")])), 2)

    def test_modified_needs_note(self):
        self.assertEqual(blocks([row(modified="yes")]), ["say what was changed"])

    def test_missing_version_warns_but_own_work_is_exempt(self):
        warned = [m for level, _, m in ledger.check([row(source_version="")]) if level == "WARN"]
        self.assertEqual(len(warned), 1)
        self.assertEqual(ledger.check([row(license="OWN-WORK", source_version="")]), [])

    def test_duplicate_blocks(self):
        self.assertIn("listed more than once", blocks([row(), row()]))

    def test_folder_checks(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "a.png").write_bytes(b"one")
            Path(folder, "extra.png").write_bytes(b"two")
            good = ledger.digest(Path(folder, "a.png"))
            self.assertEqual(blocks([row(sha256=good)], assets=folder),
                             ["in the asset folder but not in the ledger"])
            self.assertIn("file differs from the recorded sha256",
                          blocks([row(sha256="0" * 64)], assets=folder))

    def test_credits_keep_the_creator(self):
        text = ledger.credits([row(modified="yes", changes="resized")])
        self.assertIn("by Studio", text)
        self.assertIn("Changes: resized.", text)
        self.assertNotIn("UNKNOWN", text)

    def test_example_ledger_is_clean(self):
        rows = ledger.load(ROOT / "examples" / "ledger.csv")
        self.assertEqual(blocks(rows), [])


if __name__ == "__main__":
    unittest.main()
