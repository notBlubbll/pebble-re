"""Run the documentation link check as part of the test suite."""

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class DocLinksTest(unittest.TestCase):
    def test_all_relative_links_and_anchors_resolve(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "_re" / "check_doc_links.py")],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
