# Review of the change

1. **reports.py still uses the old field name** (pantry/reports.py:20, pantry/reports.py:25)
   - Severity: high
   - Reason: Item.qty was renamed to quantity, but reorder_list and format_item still read `it.qty`.
     Both raise AttributeError, so `pantry expiring` crashes. No test covers reports.py.
   - Fix: use `it.quantity` in reports.py and add a test for format_item.

2. **import_dir loses delivery files** (pantry/importer.py:45)
   - Severity: high
   - Reason: each file is moved to done/ before it is parsed. On BadRow the code does `continue`, so the
     whole delivery is skipped silently and never imported again. The move also happens before the save.
   - Fix: parse first, move the file only after the inventory is saved, and report bad files.

3. **One lot per SKU keeps the latest expiry date** (pantry/stock.py:24)
   - Severity: high
   - Reason: add_stock merges lots with different dates and keeps max(expires). Old food gets a newer
     date, so the expiring report misses it and oldest-first removal no longer works.
   - Fix: keep one lot per expiry date, as before.

4. **export.py breaks after the rename** (pantry/export.py:17, pantry/export.py:24)
   - Severity: medium
   - Reason: write_csv passes it.to_dict() to a csv.DictWriter whose FIELDS still list "qty". to_dict now has the key
     "quantity", so DictWriter raises ValueError and the monthly export fails.
   - Fix: change the column name in FIELDS, or map the new name to the old header.

5. **Decimal amounts are cut down** (pantry/importer.py:23)
   - Severity: medium
   - Reason: int(float(amount) * factor) truncates. 2.01 kg gives 2009 g because of binary floats, and 2.5 pc is
     accepted as 2 pieces.
   - Fix: use Decimal and round to whole base units; refuse fractions for piece units.
