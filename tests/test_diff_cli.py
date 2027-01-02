import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pawsnap


class DiffCliTest(unittest.TestCase):
    def test_snapshot_comparison(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = pawsnap.Repo.init(root)
            old_files = {"removed": b"abc", "changed": b"\x00", "same": b"abc"}
            new_files = {"added": b"", "changed": b"\xff\x00", "same": b"abc"}
            def snapshot(files, parent):
                doc = {"p": [parent] if parent else [], "b": "main", "m": "test",
                       "a": "tester", "t": 0,
                       "f": {p: repo.store_blob(data) for p, data in files.items()}}
                sid = pawsnap.sha256_hex(pawsnap.canonical(doc))
                pawsnap.write_json(repo.den / "snapshots" / (sid + ".json"), doc)
                return sid
            first = snapshot(old_files, None)
            second = snapshot(new_files, first)
            cli = Path(pawsnap.__file__).resolve().parent / "paw"
            def run(*args):
                return subprocess.run([str(cli), "diff", *args], cwd=root,
                                      text=True, capture_output=True)
            result = run(first[:12], second, "--json")
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(json.loads(result.stdout), {
                "added": ["added"], "removed": ["removed"], "changed": ["changed"],
                "sizes": {"before": 7, "after": 5, "delta": -2}})
            result = run(second, first)
            self.assertEqual(result.returncode, 1)
            self.assertIn("+:removed\n", result.stdout)
            self.assertIn("-:added\n", result.stdout)
            self.assertIn("M:changed\n", result.stdout)
            self.assertIn("bytes: 5 -> 7 (+2)", result.stdout)
            self.assertEqual(run(first, first).returncode, 0)
            self.assertEqual(run("invalid", second).returncode, 2)
            self.assertEqual(run("--json", first).returncode, 2)
            (repo.den / "blobs" / pawsnap.sha256_hex(b"abc")).unlink()
            result = run(first, first, "--json")
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
