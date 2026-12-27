Carrier manifest
================

Every evening the warehouse uploads one CSV file with a row per parcel. The carrier's
importer is strict; it rejects the whole file when one row breaks these rules. It also opens
the file in a spreadsheet for the depot staff, so the file must not be able to run
spreadsheet formulas.

``shipkit.manifest.to_csv(rows: list[dict]) -> str``

Rows and columns
----------------

M1. The first line is the header: the names in ``COLUMNS``, in that order. With no rows the
    text is the header line alone.

M2. One line per row, in the order given. A column that is missing from a row, or whose
    value is ``None``, is an empty field.

M3. A key that is not in ``COLUMNS`` raises ``ManifestError`` naming the key (it is almost
    always a typo).

M4. Every line ends with CR LF (``"\r\n"``), the last line too.

Values
------

M5. ``weight_kg`` is a ``Decimal`` written with exactly three decimals (``1.5`` ->
    ``1.500``). ``price`` is a ``Decimal`` written with exactly two decimals. Both round half
    up. A float in any column raises ``TypeError``.

M6. Other values are written with ``str()``.

Quoting
-------

M7. A field is put in double quotes when it contains a comma, a double quote, a CR or a LF,
    or when it starts or ends with a space. A double quote inside a quoted field is written
    twice: ``say "hi"`` -> ``"say ""hi"""``.

M8. Formula guard: a text field (any value that is not a ``Decimal``) that starts with
    ``=``, ``+``, ``-``, ``@``, a tab or a CR gets a single quote (``'``) in front of it. The
    guard is applied first and quoting (M7) after it, so ``=1,2`` -> ``"'=1,2"``. Decimal
    values are never guarded: a price of ``-3.00`` is written ``-3.00``.
