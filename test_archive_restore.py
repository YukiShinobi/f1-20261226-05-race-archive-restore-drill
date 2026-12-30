import json, tempfile, unittest
from pathlib import Path
from archive_restore import build_manifest, validate_manifest, verify_manifest, write_manifest

class ArchiveManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.root = Path(self.temp.name) / "archive"; self.root.mkdir(); (self.root / "timing").mkdir()
        (self.root / "timing" / "lap-001.csv").write_text("lap,time_ms\n1,90123\n", encoding="utf-8")
        (self.root / "notes.txt").write_text("synthetic fixture\n", encoding="utf-8")
    def tearDown(self): self.temp.cleanup()
    def test_manifest_is_sorted_and_relative(self):
        manifest = build_manifest(self.root); self.assertEqual([f["path"] for f in manifest["files"]], ["notes.txt", "timing/lap-001.csv"])
        self.assertTrue(all(len(f["sha256"]) == 64 for f in manifest["files"]))
    def test_restore_matches_exact_content_and_size(self):
        self.assertTrue(verify_manifest(self.root, build_manifest(self.root))["valid"])
    def test_changed_file_is_reported(self):
        manifest = build_manifest(self.root); (self.root / "notes.txt").write_text("edited after restore\n", encoding="utf-8")
        report = verify_manifest(self.root, manifest); self.assertEqual(report["changed"], ["notes.txt"]); self.assertFalse(report["valid"])
    def test_missing_and_unexpected_files_are_separate(self):
        manifest = build_manifest(self.root); (self.root / "timing" / "lap-001.csv").unlink(); (self.root / "extra.bin").write_bytes(b"not in archive")
        report = verify_manifest(self.root, manifest); self.assertEqual(report["missing"], ["timing/lap-001.csv"]); self.assertEqual(report["unexpected"], ["extra.bin"])
    def test_manifest_write_is_parseable(self):
        output = self.root.parent / "manifest.json"; write_manifest(build_manifest(self.root), output); self.assertEqual(json.loads(output.read_text())["version"], 1)
    def test_rejects_path_traversal_and_duplicate_entries(self):
        manifest = {"version": 1, "files": [{"path": "../secret", "sha256": "0" * 64, "bytes": 0}, {"path": "lap.csv", "sha256": "0" * 64, "bytes": 0}, {"path": "lap.csv", "sha256": "0" * 64, "bytes": 0}]}
        errors = validate_manifest(manifest); self.assertIn("files[0] has an unsafe path", errors); self.assertIn("duplicate path: lap.csv", errors)

if __name__ == "__main__": unittest.main()
