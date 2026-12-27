"""Run the service with the standard library WSGI server."""

import logging
import sys
from wsgiref.simple_server import make_server

from .app import SeedApp
from .config import Settings


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    settings = Settings.from_env()
    with make_server(settings.host, settings.port, SeedApp(settings)) as httpd:
        logging.getLogger("seedvault").info("listening on %s:%s", settings.host, settings.port)
        httpd.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
