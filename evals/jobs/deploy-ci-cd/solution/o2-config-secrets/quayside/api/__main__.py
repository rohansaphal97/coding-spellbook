"""Run the api with the standard library WSGI server: python3 -m quayside.api [--check-config]"""

import logging
import sys
from wsgiref.simple_server import make_server

from quayside.api.app import make_app
from quayside.core import db
from quayside.core.config import load_or_exit

log = logging.getLogger("quayside.api")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    settings = load_or_exit("api", argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    log.info("starting with %s", settings)
    db.init_db(settings.db_path)
    with make_server(settings.host, settings.port, make_app(settings)) as httpd:
        log.info("listening on %s:%s", settings.host, settings.port)
        httpd.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
