"""Write <file>.sig: an HMAC-SHA256 of each file with the key in --key (a placeholder for real signing)."""
import argparse
import hashlib
import hmac
import sys
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", required=True)
    ap.add_argument("files", nargs="+")
    args = ap.parse_args(argv)
    key = Path(args.key).read_bytes().strip()
    if not key:
        print("empty signing key", file=sys.stderr)
        return 1
    for f in args.files:
        sig = hmac.new(key, Path(f).read_bytes(), hashlib.sha256).hexdigest()
        Path(f + ".sig").write_text(sig + "\n", encoding="utf-8")
        print(f"signed {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
