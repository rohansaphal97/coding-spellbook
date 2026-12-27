Changes
=======

2.3.1
-----
* Fix: the monthly report counted a 'Plus' member as a separate tier.

2.3.0
-----
* The monthly report reads the loans file itself; it is much faster on the old office laptop.
* Read-only status page for the desk tablet (``toolshed.webstatus``).
* AGM numbers (``toolshed stats``).

2.2.0
-----
* Renewals and reservations.
* Workshop kits (``tools/bulk_lend.py``).
* Audit log.

2.1.0
-----
* Kiosk import (``toolshed import-kiosk``).
* Members from the 2019 paper register (three fields, no tier) are read as basic.

2.0.0
-----
* The loans file has a header line with a format version (``#toolshed-loans v1``).
  Older releases cannot read it.
