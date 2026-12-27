"""Run the worker: python3 -m quayside.worker [--once]"""

import argparse
import logging
import sys

from quayside.core.config import load_settings
from quayside.worker.worker import Worker

log = logging.getLogger("quayside.worker")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="quayside.worker")
    ap.add_argument("--once", action="store_true", help="stop when the pending folder is empty")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    settings = load_settings("worker")
    log.info("starting with %s", settings)
    worker = Worker(settings)
    worker.install_signal_handlers()
    return worker.run(once=args.once)


if __name__ == "__main__":
    sys.exit(main())
