Operations
==========

Sites
-----

The library has two desks: Main and Eastside. Each desk PC runs its own install of the
``toolshed`` package. Both installs use the same shared data folder (``TOOLSHED_DATA`` points
to the network share), so a loan made at Main is visible at Eastside at once.

The share also holds a copy of the repository (``/mnt/share/toolshed``). The office PC and
the mail host run their jobs from that copy, see ``deploy/``.

Upgrades
--------

A volunteer upgrades the Main PC first. The Eastside PC is upgraded on the volunteer's next
visit, usually one week later. During that week the two desks run different releases
against the same data folder. The copy on the share is updated on the same day as Main.

The kiosk
---------

The self-service kiosk at Main has no network. On the first Saturday of each month a
volunteer brings a USB stick with the current ``kiosk/`` folder and a fresh members
snapshot (``tools/make_kiosk_snapshot.py``), and copies them onto the kiosk box. Once a week
a volunteer copies ``kiosk_loans.csv`` from the box and runs ``toolshed import-kiosk``.

Backups
-------

The office PC copies the whole share to the backup disk every night (``deploy/crontab.office``).
The disk keeps one copy per day of the month.

Known problems
--------------

* The monthly report now takes about 9 minutes (about 40,000 loans and 3,000 members).
  In 2021, with 6,000 loans and 900 members, it took 20 seconds.
