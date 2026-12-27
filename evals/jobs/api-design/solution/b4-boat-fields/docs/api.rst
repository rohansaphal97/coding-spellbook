berthbook API reference (v1)
============================

berthbook runs berth bookings for marinas. Every path starts with ``/v1/marinas/{marina_id}``.
The rules that every endpoint follows are in ``docs/api-guidelines.rst``.

Clients
-------

* **Staff console** (``clients/console.py``): the harbour office web page; staff keys.
* **Owner app** (``clients/legacy_app.py``): boat owners; owner keys. Releases 3.x stay installed.
* **Partner sites** (``clients/partner.py``): booking sites that sell berths to visiting boats; one
  partner key per partner and marina. Partners retry on timeouts.

Permissions
-----------

"own" means: an owner sees only their own boats, the bookings of their own boats and their own
invoices; a partner sees only the bookings that it made.

==============================  =========  =========  =========
Operation                       staff      owner      partner
==============================  =========  =========  =========
marina: read                    yes        yes        yes
berths: list, read              yes        yes        yes
berths: create, change, delete  yes        no         no
boats: list, read, create       yes        own        no
boats: change                   yes        own        no
owners: read                    yes        self       no
bookings: list, read            yes        own        own
bookings: create                yes        own boats  yes
bookings: check-in              yes        no         no
invoices: read                  yes        own        no
==============================  =========  =========  =========

Marinas
-------

``GET /v1/marinas/{marina_id}``
    ``{"id", "name", "created_at"}``.

Berths
------

A berth: ``{"id", "marina_id", "code", "length_m", "width_m", "has_power", "nightly_rate",
"status", "created_at", "updated_at"}``. ``code`` is unique in a marina, for example ``A-12``
(upper case letter, dash, 1 to 3 digits). ``length_m`` 2 to 100 and ``width_m`` 1 to 30, at most two
decimal places. ``nightly_rate`` is money. ``status`` is ``active`` or ``closed``; a closed berth
cannot be booked.

``GET .../berths[?status=active,closed][&has_power=true]``
    A list (``data``, ``next_cursor``), newest first.

``POST .../berths``
    Body ``{"code", "length_m", "width_m", "nightly_rate", "has_power"?, "status"?}``. 201.
    409 ``code_taken`` when the code is in use in the marina.

``GET .../berths/{berth_id}``
    The berth, with ``ETag``.

``PATCH .../berths/{berth_id}``
    Merge patch of the create fields, with ``If-Match``. 409 ``code_taken``.

``DELETE .../berths/{berth_id}``
    With ``If-Match``. 204.

Boats
-----

A boat: ``{"id", "owner_id", "name", "length_m", "beam_m", "registration", "created_at"}``, plus the
deprecated ``length`` and ``beam`` (same values; see Deprecations). ``length_m`` (2 to 60) and
``beam_m`` (0.5 to 20) are in metres. Requests may use either name; both with different values give a
``conflicting_fields`` detail. ``registration`` is 3 to 12 characters
``A-Z``, ``0-9`` and ``-`` (stored in upper case).

``GET .../boats[?page=1][&per_page=50]``
    ``{"boats": [...], "page", "per_page", "total"}``, by id (owner app 3.x).

``GET .../boats?limit=25[&cursor=...]``
    A list (``data``, ``next_cursor``), newest first. Use this in new code.

``POST .../boats``
    Body ``{"name", "length", "beam", "registration"}``; staff also send ``owner_id``. 201.

``GET .../boats/{boat_id}``
    The boat.

``PUT .../boats/{boat_id}``
    Body ``{"name", "length", "beam", "registration"}``. 200. Kept for owner app 3.x.

``PATCH .../boats/{boat_id}``
    Merge patch of ``name``, ``length_m``, ``beam_m``, ``registration``, with ``If-Match``. 200.

Owners
------

``GET .../owners/{owner_id}``
    ``{"id", "marina_id", "name", "email", "phone", "created_at"}``, with ``ETag``.

Bookings
--------

A booking: ``{"id", "marina_id", "berth_id", "boat_id", "arrival", "departure", "nights", "status",
"price", "created_by", "created_at", "checked_in_at"}``. ``status`` is ``confirmed``,
``checked_in`` or ``cancelled``. ``created_by`` is the partner id for bookings that a partner made,
else null. ``boat_id`` is null for partner bookings of visiting boats. A stay is 1 to 28 nights.

``GET .../bookings``
    ``{"bookings": [...]}``, by id.

``POST .../bookings``
    Body ``{"berth_id", "boat_id", "arrival", "departure"}`` (``boat_id`` is optional for partners).
    201 with the booking. ``price`` is the nights times the berth's ``nightly_rate``. 409
    ``berth_unavailable`` when the berth is closed or another live booking overlaps.

``GET .../bookings/{booking_id}``
    The booking.

``POST .../bookings/{booking_id}/check-in``
    Staff mark the boat as arrived. 200. 409 ``invalid_state`` unless the booking is ``confirmed``.

Cancellation policy
~~~~~~~~~~~~~~~~~~~

Agreed with all marinas (2026-05). Days before arrival = ``arrival`` minus today's date, in days.

=============================  ==========================
Days before arrival            Refund (share of ``price``)
=============================  ==========================
14 or more                     100 %
2 to 13                        50 %
0 or 1                         0 %
=============================  ==========================

Only a ``confirmed`` booking can be cancelled. A cancelled booking no longer blocks its berth.

Invoices
--------

``GET .../invoices/{invoice_id}``
    ``{"id", "marina_id", "owner_id", "booking_id", "status", "issued_at", "due_on", "total_eur"}``.
    ``status`` is ``open``, ``paid``, ``overdue`` or ``void``.

Deprecations
------------

=============  ==================  =================  ===============================
Field          Replaced by         Deprecated on      Sunset
=============  ==================  =================  ===============================
boat.length    boat.length_m       2026-03-10         Thu, 10 Sep 2026 00:00:00 GMT
boat.beam      boat.beam_m         2026-03-10         Thu, 10 Sep 2026 00:00:00 GMT
=============  ==================  =================  ===============================
