"""Run the api with the standard library WSGI server: python3 -m quayside.api

On SIGTERM or SIGINT, /readyz answers 503 at once, the server keeps answering for
QUAYSIDE_API_DRAIN_SECONDS, then stops and the process exits 0 (docs/runbook.rst).
"""

import logging
import signal
import sys
import threading
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer, make_server

from quayside.api.app import make_app
from quayside.core import db
from quayside.core.config import load_settings

log = logging.getLogger("quayside.api")


class Server(ThreadingMixIn, WSGIServer):
    daemon_threads = True


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    settings = load_settings("api")
    log.info("starting with %s", settings)
    db.init_db(settings.db_path)
    app = make_app(settings)
    stop = threading.Event()

    def on_signal(signum, frame):
        if not stop.is_set():
            log.info("signal %s: draining for %ss", signum, settings.api_drain_seconds)
            app.draining = True
            stop.set()

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    with make_server(settings.host, settings.port, app, server_class=Server) as httpd:
        log.info("listening on %s:%s", settings.host, settings.port)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        while not stop.wait(0.5):
            pass
        stop.clear()
        threading.Event().wait(settings.api_drain_seconds)
        httpd.shutdown()
        thread.join()
    log.info("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
