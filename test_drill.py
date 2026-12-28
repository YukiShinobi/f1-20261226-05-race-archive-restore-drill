from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from drill import audit, load_json

FIXTURE = Path(__file__).parent / "fixture"


def entry(path, body=b"timing", lap=1):
    return dict(path=path, car="A", lap=lap, bytes=len(body), sha256=sha256(body).hexdigest())


class DrillTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def audit(self, *files, elapsed=30, deadline=30):
        return audit({"version": 1, "files": list(files)}, self.root, elapsed, deadline)

    def test_same_size_corruption_and_missing_file_have_distinct_evidence(self):
        report = audit(load_json(FIXTURE / "manifest.json"), FIXTURE / "restored", 25000, 30000)
        self.assertFalse(report["ready"])
        self.assertEqual(report["headroom_ms"], 5000)
        self.assertEqual(report["complete_laps"], 1)
        self.assertEqual([lap["status"] for lap in report["laps"]], ["complete", "incomplete", "missing"])
        self.assertEqual(report["laps"][1]["files"][0]["status"], "wrong_digest")

    def test_every_artifact_for_a_lap_is_required(self):
        (self.root / "timing").write_bytes(b"timing")
        report = self.audit(entry("timing"), entry("telemetry"))
        self.assertEqual(report["laps"][0]["status"], "incomplete")
        (self.root / "telemetry").write_bytes(b"timing")
        self.assertTrue(self.audit(entry("timing"), entry("telemetry"))["ready"])

    def test_complete_restore_a_millisecond_late(self):
        (self.root / "timing").write_bytes(b"timing")
        report = self.audit(entry("timing"), elapsed=31)
        self.assertEqual(report["complete_laps"], 1)
        self.assertEqual(report["headroom_ms"], -1)
        self.assertFalse(report["ready"])

    def test_bad_paths_and_duplicate_entries_are_rejected(self):
        for invalid in ("../other", "/absolute", "a//b", "a/./b", "a\\b"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.audit(entry(invalid))
        with self.assertRaises(ValueError):
            self.audit(entry("TIMING"), entry("timing"))

    def test_symlink_and_wrong_size_are_never_accepted(self):
        (self.root / "timing").write_bytes(b"timing")
        (self.root / "link").symlink_to(self.root / "timing")
        for filename in ("timing", "link"):
            with self.subTest(filename=filename):
                status = self.audit(entry(filename, b"x"))["laps"][0]["files"][0]["status"]
                self.assertEqual(status, "symlink" if filename == "link" else "wrong_size")

    def test_cli_returns_hold_with_structured_output(self):
        result = subprocess.run(
            [sys.executable, "drill.py", str(FIXTURE / "manifest.json"), str(FIXTURE / "restored"),
             "--elapsed-ms", "25000", "--deadline-ms", "30000"],
            capture_output=True, text=True, check=False, timeout=5,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)["expected_laps"], 3)
