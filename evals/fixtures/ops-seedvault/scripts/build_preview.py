"""Write dist/index.html: a static page of the sample catalog, for pull request previews."""
import html
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from seedvault.catalog import Catalog, create_db  # noqa: E402


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        db = str(Path(tmp) / "preview.db")
        create_db(db)
        rows = Catalog(db).list_varieties()
    items = "\n".join(f"<li>{html.escape(r['name'])} ({html.escape(r['crop'])}): {r['packets']} packets</li>"
                      for r in rows)
    Path("dist").mkdir(exist_ok=True)
    Path("dist/index.html").write_text(f"<!doctype html><title>seedvault</title><ul>\n{items}\n</ul>\n",
                                       encoding="utf-8")
    print(f"wrote dist/index.html ({len(rows)} varieties)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
