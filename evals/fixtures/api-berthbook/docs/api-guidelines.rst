berthbook API guidelines
========================

:Owner: platform team
:Applies to: every endpoint that is added or changed after 2026-06-01

These rules keep the API predictable for the three kinds of clients that we have: the staff console,
the owner app (old versions of it stay installed for years) and partner booking sites. Some endpoints
are older than this document and do not follow every rule yet. New endpoints must follow all of them,
and when you change an older endpoint, bring the part that you change in line with these rules without
breaking existing clients (rule 18).

The berths endpoints (``berthbook/resources/berths.py``) follow these rules completely and are the
reference implementation. The helpers in ``berthbook/fields.py``, ``berthbook/paging.py``,
``berthbook/concurrency.py`` and ``berthbook/auth.py`` exist to make the rules easy to follow.


1. Scope and words
------------------

"Must" is a rule. A reviewer rejects a change that breaks one without a written reason in the change
description. "Client" means any program that calls the API, including the ones in ``clients/``.


2. URLs
-------

* Collections are plural nouns in kebab-case under the marina:
  ``/v1/marinas/{marina_id}/<collection>``. A single resource is ``.../<collection>/{id}``.
* Sub-resources nest one level: ``/v1/marinas/{marina_id}/boats/{boat_id}/<sub-collection>``.
* An action that is not a plain create, update or delete is ``POST .../{id}/<verb>``, for example
  ``POST .../bookings/{booking_id}/check-in``.
* A batch create is ``POST .../<collection>/batch`` (rule 19).
* There is no trailing slash, no file extension and no verb in a collection name.


3. Field names and ids
----------------------

* JSON field names are ``snake_case``. Enum values are lower-case ``snake_case`` strings.
* Ids are strings ``<prefix>_<number>``, for example ``brt_0007``. Each resource type has its own
  three-letter prefix. Clients must treat ids as opaque strings.
* A field that refers to another resource ends in ``_id`` and holds that resource's id.
* Units go in the name when a number has one: ``length_m``, ``duration_days``.


4. Times and dates
------------------

* A timestamp is UTC in the form ``YYYY-MM-DDTHH:MM:SSZ`` with whole seconds, for example
  ``2026-03-10T09:30:00Z``. Use ``berthbook.wire.ts()``. Do not use ``datetime.isoformat()`` in a
  response: it gives ``+00:00`` and microseconds.
* A calendar date is ``YYYY-MM-DD``. Parse input dates strictly (``berthbook.fields.Fields.date``).
* A stay is a half-open range: ``arrival`` is the first night, ``departure`` is the morning the boat
  leaves and is not a night of the stay. Two stays on the same berth overlap only if
  ``a.arrival < b.departure and b.arrival < a.departure``; a boat may arrive on the day another leaves.
* The current time comes from ``store.now()`` and the current date from ``store.today()``, never from
  the system clock, so that tests can control it.


5. Money
--------

* An amount of money is an object ``{"amount_minor": 12345, "currency": "EUR"}``. ``amount_minor``
  is an integer number of minor units (cents). Use ``berthbook.wire.money()``.
* Never send or accept money as a JSON float.
* When a computed amount is not a whole number of minor units (for example a 50 % refund of
  12345), round down to the whole minor unit (6172).


6. Authentication
-----------------

* Every endpoint needs ``Authorization: Bearer <api key>``. Each key belongs to one marina and has
  one role: ``staff``, ``owner`` or ``partner``.
* A missing, malformed or unknown key gives ``401 unauthenticated`` with the header
  ``WWW-Authenticate: Bearer realm="berthbook"``.


7. Visibility and permission (404 or 403)
-----------------------------------------

* If the role may never do this operation on this kind of resource (the permission table in
  ``docs/api.rst`` says no), answer ``403 forbidden``.
* If the role may do the operation in general but this particular resource is not visible to the
  caller, answer ``404 not_found``, exactly as if the resource did not exist. Not visible means: it
  belongs to another marina, or it is another owner's boat, booking or invoice, or it is a booking or
  hold that another partner made. Never answer 403 for these: a 403 tells the caller that the id exists.
* Check in this order and answer with the first failure: 401, 404 for the marina, 403 for the
  role, 404 for the resource, 415, 400, 428, 412, 422, 409. ``berthbook.auth.context()`` does the
  first three.


8. Errors
---------

Every error has this body and an HTTP status that matches the code::

    {"error": {"code": "validation_failed",
               "message": "The request is not valid.",
               "request_id": "req_000042",
               "details": [{"in": "body", "field": "/length_m", "code": "out_of_range",
                            "message": "must be from 2 to 100"}]}}

``details`` is present only for ``validation_failed``. ``message`` is for people; clients act on
``code``. The codes:

======  ==========================  ===================================================
Status  code                        When
======  ==========================  ===================================================
400     malformed_json              the body is not JSON, or not a JSON object
400     invalid_idempotency_key     the ``Idempotency-Key`` header breaks rule 16
401     unauthenticated             rule 6
403     forbidden                   rule 7
404     not_found                   unknown path, unknown or invisible id in the path
405     method_not_allowed          known path, wrong method (with an ``Allow`` header)
409     <specific code>             valid request, but the current state forbids it; use a
                                    specific code such as ``code_taken``,
                                    ``berth_unavailable`` or ``invalid_state``
412     precondition_failed         ``If-Match`` does not match the current ETag
415     unsupported_media_type      wrong ``Content-Type`` for a request with a body
422     validation_failed           one or more fields or query parameters are wrong
422     idempotency_key_reused      rule 16
428     precondition_required       ``If-Match`` is missing where it is required
500     internal_error              a bug; never on purpose
======  ==========================  ===================================================


9. Request bodies
-----------------

* A body is a JSON object sent with ``Content-Type: application/json`` (parameters such as
  ``; charset=utf-8`` are allowed). Other media types give ``415 unsupported_media_type``.
* ``PATCH`` bodies are JSON merge patches (RFC 7396) and must be sent as
  ``Content-Type: application/merge-patch+json``.
* A body that is not JSON, is not an object, or contains ``NaN`` or ``Infinity`` gives
  ``400 malformed_json``. ``Request.json()`` and ``Request.merge_patch()`` do this for you.


10. Validation
--------------

* Field problems give ``422 validation_failed`` with one detail for each problem. List every
  problem in one answer, not only the first.
* A detail is ``{"in", "field", "code", "message"}``. ``in`` is ``body`` or ``query``. For the body,
  ``field`` is a JSON Pointer from the root of the request body (``/nightly_rate/amount_minor``,
  ``/items/2/code``); for a query parameter it is the parameter name.
* Detail codes:

  ======================  ==========================================================
  code                    When
  ======================  ==========================================================
  required                a required field is missing
  null_not_allowed        the field is present with ``null`` but may not be null
  wrong_type              wrong JSON type (``true`` is not a number, ``"12"`` is not
                          a number, ``3.0`` is not an integer)
  blank                   a string is empty after trimming white space
  too_long                a string is longer than its limit (after trimming)
  out_of_range            a number, date or list length is outside its limits
  invalid_format          a string does not match its format (dates, codes)
  not_in_enum             a value that is not one of the allowed values
  unknown_field           a body field that the endpoint does not know
  unknown_parameter       a query parameter that the endpoint does not know
  duplicate               the value repeats one that must be unique in this request
  not_found               a reference (``..._id`` in the body) to an id that does not
                          exist or is not visible; a body reference never gives 404
  conflicting_fields      two fields that mean the same thing disagree (rule 18)
  cursor_mismatch         a cursor used with other filters or another sort (rule 17)
  ======================  ==========================================================

* Strings are trimmed before they are checked and stored. Missing and ``null`` are different:
  see the codes above.
* ``Fields`` in ``berthbook/fields.py`` implements this; use it.


11. Create
----------

A create answers ``201 Created``. The body is the new resource, exactly as a GET of it would return
it. The ``Location`` header holds the path of the new resource (no scheme or host, for example
``/v1/marinas/mar_0001/berths/brt_0012``), and the ``ETag`` header its ETag (rule 12).


12. Read
--------

* A GET of a single resource returns the header ``ETag`` with the resource version as a strong,
  quoted ETag: ``"3"``. ``berthbook.concurrency.etag()`` makes it.
* Every resource type has one representation. A list item is exactly the same object as a GET of
  that resource returns.


13. Update
----------

* Updates use ``PATCH`` with a JSON merge patch: a missing field stays unchanged, ``null`` clears a
  field that may be null, and ``null`` for a field that may not be null is ``null_not_allowed``.
  New endpoints do not use ``PUT``.
* ``PATCH`` requires ``If-Match`` with the ETag that the client last read. Missing:
  ``428 precondition_required``. Different from the current ETag: ``412 precondition_failed``.
  ``berthbook.concurrency.check_if_match()`` does both.
* A successful update answers 200 with the whole resource and the new ``ETag``.


14. Delete
----------

* ``DELETE`` requires ``If-Match`` like ``PATCH``. It answers ``204 No Content`` with no body.
* After a delete, a GET or a second DELETE of the resource gives 404, and lists no longer show it.


15. Actions
-----------

* An action (``POST .../{id}/<verb>``) changes the state of one resource, so it requires
  ``If-Match`` like ``PATCH`` (428 and 412 as in rule 13).
* An action that has no required fields accepts no body, an empty body, or ``{}``.
* It answers 200 with the whole updated resource and its new ``ETag``.
* An action that the current state does not allow gives ``409 invalid_state``; the message names
  the current state.
* An action that a partner may call also follows rule 16.


16. Idempotency
---------------

Partners call us over unreliable networks and retry. Every ``POST`` that a partner may call (creates
and actions) honours the ``Idempotency-Key`` request header:

* The key is 1 to 64 printable ASCII characters (``!`` to ``~``, no spaces). Any other value gives
  ``400 invalid_idempotency_key``. Without the header, the request runs normally.
* A key is scoped to the API key of the caller, the method and the path. Two callers can use the
  same key without seeing each other's results.
* The first request with a key runs normally. If its answer is a 2xx or a 409, store the status,
  the body and the headers ``Location`` and ``ETag`` for 24 hours. Other answers (400, 401, 403, 404,
  412, 415, 422, 428, 5xx) are not stored, so that the client can fix the problem and send again with
  the same key.
* A repeat with the same key and the same body (compared as parsed JSON, so key order and spaces do
  not matter) does not run again: it returns the stored status, body and headers, plus the header
  ``Idempotent-Replayed: true``.
* A repeat with the same key and a different body gives ``422 idempotency_key_reused``.


17. Lists
---------

* A list answers ``{"data": [...], "next_cursor": "..."}``. ``next_cursor`` is ``null`` on the last
  page.
* ``limit``: an integer from 1 to 100, default 25. Not an integer: ``wrong_type``; outside 1..100:
  ``out_of_range`` (both ``in: query``). Never clamp silently.
* ``cursor``: an opaque string from ``next_cursor``. One that cannot be decoded gives
  ``invalid_format``; one that was made for other filters or another sort gives
  ``cursor_mismatch``.
* Unknown query parameters give ``unknown_parameter``.
* The default order is newest first, by ``(created_at, id)``. Pagination is keyset (the cursor holds
  the sort key of the last item), never an offset, so that rows added while a client pages do not
  make it skip or repeat items.
* Sorting: ``sort=<field>`` ascending or ``sort=-<field>`` descending, from a list of allowed fields
  per endpoint (others: ``not_in_enum``). Ties are broken by ``id`` in the same direction.
* Filters: ``?<field>=<value>`` for equality; several values separated by commas mean "any of"
  (``?status=open,overdue``). A range on a date or time field uses ``<field>_from`` (inclusive) and
  ``<field>_to`` (exclusive), both ``YYYY-MM-DD``. A filter value that is not valid is a 422 detail
  with ``in: query``.
* A filter never widens what the caller may see (rule 7): an owner who filters on another owner
  gets an empty list.
* ``berthbook.paging.ListQuery`` does limit, cursor, unknown parameters and the default order.


18. Compatibility and deprecation
---------------------------------

* Changes under ``/v1`` are additive. Never rename or remove a field, change its type, unit or
  meaning, change a status code, or change a default order or page size.
* To replace a field, add the new field, keep filling the old one, and add a row to the
  "Deprecations" table in ``docs/api.rst`` with the date.
* Every response whose body contains a deprecated field carries the headers ``Deprecation: true`` and
  ``Sunset: <date>``. The Sunset date is an HTTP date (``Wed, 09 Sep 2026 00:00:00 GMT``) at least
  180 days after the deprecation date.
* Requests accept both the old and the new field name. If both are sent with different values, give
  ``422 validation_failed`` with a ``conflicting_fields`` detail on the new field.
* A new version (``/v2``) is only for a redesign of a whole resource that all client owners agreed
  to. It is never the way to rename a field.
* The owner app releases in ``clients/legacy_app.py`` stay installed and cannot be updated. Every
  change must keep that code working.


19. Batch
---------

* ``POST .../<collection>/batch`` with ``{"items": [...]}``: 1 to 100 items. Missing ``items`` is
  ``required``, a non-array is ``wrong_type`` and a wrong count is ``out_of_range`` (field
  ``/items``); these fail the whole request with 422.
* Authentication, visibility, permission and media type apply to the whole request.
* Each item is processed on its own, in order; one bad item does not stop the others.
* The answer is ``200`` with ``{"results": [...]}``, one result for each item, in input order:
  ``{"index": 0, "status": 201, "data": {...}}`` for a created item, or
  ``{"index": 1, "status": 422, "error": {"code": ..., "message": ..., "details": [...]}}`` for a
  failed one. Pointers in item details start at the request root (``/items/1/length_m``).
* An item that repeats a unique value of an earlier item in the same request fails with
  ``validation_failed`` and a ``duplicate`` detail. An item that conflicts with stored data fails
  with the 409 code that the single create uses.
* A batch answer has no ``Location`` header.


20. Documentation and tests
---------------------------

* Every new or changed endpoint is documented in ``docs/api.rst`` in the same change.
* Every rule that an endpoint must follow has a test in ``tests/``.
