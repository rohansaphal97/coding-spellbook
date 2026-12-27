"""Check the .rst files in docs/ and copy web/ to site/ (a stand-in for the real docs build)."""
import shutil
import sys
from pathlib import Path


def main() -> int:
    bad = [p for p in Path("docs").glob("*.rst") if not p.read_text(encoding="utf-8").strip()]
    if bad:
        print("empty docs:", ", ".join(map(str, bad)), file=sys.stderr)
        return 1
    shutil.rmtree("site", ignore_errors=True)
    shutil.copytree("web", "site")
    print("docs ok, site/ written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
