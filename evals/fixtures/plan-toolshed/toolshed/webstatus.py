"""Read-only status page for the tablet at the desk: python3 -m toolshed.webstatus

Shows the tools that are out and the overdue loans. It only reads the data folder.
"""

import html
from http.server import BaseHTTPRequestHandler, HTTPServer

from toolshed import catalog, config, loans, storage
from toolshed.dates import format_date, today

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>Toolshed status</title></head>
<body><h1>Toolshed status {day}</h1>
<h2>Overdue ({n_overdue})</h2><ul>{overdue}</ul>
<h2>Out ({n_out})</h2><ul>{out}</ul>
</body></html>
"""


def render(day=None):
    day = day or today()
    names = {t.tool_id: t.name for t in catalog.list_tools()}
    out = [l for l in storage.read_loans() if l.is_open]
    late = loans.overdue_loans(today=day)

    def item(l):
        name = html.escape(names.get(l.tool_id, l.tool_id))
        return f"<li>{html.escape(l.tool_id)} {name} - {html.escape(l.member_id)}, due {format_date(l.due_date)}</li>"

    return PAGE.format(day=format_date(day), n_overdue=len(late), overdue="".join(map(item, late)),
                       n_out=len(out), out="".join(map(item, out)))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = render().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass


def main():
    HTTPServer(("0.0.0.0", config.STATUS_PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
