"""A thin WSGI adapter: `python3 -m berthbook.wsgi` serves the demo data on port 8080."""
from __future__ import annotations

import json
from http import HTTPStatus
from urllib.parse import parse_qsl

from .app import App


def make_wsgi(app: App):
    def wsgi(environ, start_response):
        length = int(environ.get("CONTENT_LENGTH") or 0)
        body = environ["wsgi.input"].read(length) if length else None
        headers = {k[5:].replace("_", "-").title(): v for k, v in environ.items() if k.startswith("HTTP_")}
        if environ.get("CONTENT_TYPE"):
            headers["Content-Type"] = environ["CONTENT_TYPE"]
        query = dict(parse_qsl(environ.get("QUERY_STRING", "")))
        status, out_headers, out_body = app.handle(environ["REQUEST_METHOD"], environ["PATH_INFO"],
                                                   query, body, headers)
        payload = b"" if out_body is None else json.dumps(out_body).encode()
        start_response(f"{status} {HTTPStatus(status).phrase}", list(out_headers.items()))
        return [payload]
    return wsgi


if __name__ == "__main__":
    from wsgiref.simple_server import make_server

    from .seed import demo_store

    make_server("127.0.0.1", 8080, make_wsgi(App(demo_store()))).serve_forever()
