# berthbook

The booking backend of a group of marinas. Harbour staff manage berths and bookings, boat owners use
the owner app, and partner booking sites sell berths to visiting boats.

* `berthbook/app.py` - `App(store).handle(method, path, query, body, headers)` returns
  `(status, headers, body_dict)`. `berthbook/wsgi.py` is a thin WSGI adapter.
* `berthbook/resources/` - one module per resource; `berthbook/routes.py` lists them.
* `berthbook/fields.py`, `paging.py`, `concurrency.py`, `auth.py`, `wire.py` - shared helpers.
* `berthbook/store.py` - in-memory storage.
* `clients/` - the client code of the staff console, the owner app and the partner library.
* `docs/api.rst` - the API reference; `docs/api-guidelines.rst` - the API rules.

Standard library only (Python 3.10+). Run the tests with:

    python3 -m unittest discover -s tests
