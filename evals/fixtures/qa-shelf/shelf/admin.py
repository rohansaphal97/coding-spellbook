"""Admin script: python3 -m shelf.admin shelf.ini <command> ...

    add <email>          add a member (asks for a password)
    disable <email>      stop a member from signing in
    list                 list members
"""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

from .config import load_config
from .users import UserStore


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    _host, _port, data_dir = load_config(Path(argv[0]))
    users = UserStore(data_dir)
    cmd, rest = argv[1], argv[2:]
    if cmd == "add" and len(rest) == 1:
        users.add(rest[0], getpass.getpass("password: "))
    elif cmd == "disable" and len(rest) == 1:
        if users.find(rest[0]) is None:
            print(f"no member {rest[0]}", file=sys.stderr)
            return 1
        users.set_active(rest[0], False)
    elif cmd == "list":
        for email in users.emails():
            print(email)
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
