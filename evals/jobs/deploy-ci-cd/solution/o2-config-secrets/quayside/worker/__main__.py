"""Run the worker: python3 -m quayside.worker [--once] [--check-config]"""

import argparse
import logging
import sys

from quayside.core.config import load_or_exit
from quayside.worker.worker import Worker

log = logging.getLogger("quayside.worker")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="quayside.worker")
    ap.add_argument("--once", action="store_true", help="stop when the pending folder is empty")
    ap.add_argument("--check-config", action="store_true", help="validate the settings and exit")
    args = ap.parse_args(argv)
    settings = load_or_exit("worker", ["--check-config"] if args.check_config else [])
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    log.info("starting with %s", settings)
    return Worker(settings).run(once=args.once)


if __name__ == "__main__":
    sys.exit(main())
