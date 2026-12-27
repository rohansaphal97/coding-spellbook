import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ScriptsTest(unittest.TestCase):
    def test_deploy_script_parses(self):
        subprocess.run(["bash", "-n", str(ROOT / "scripts" / "deploy.sh")], check=True)

    def test_preview_builds(self):
        out = subprocess.run(["python3", "scripts/build_preview.py"], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("Crimson Lantern", (ROOT / "dist" / "index.html").read_text())


if __name__ == "__main__":
    unittest.main()
