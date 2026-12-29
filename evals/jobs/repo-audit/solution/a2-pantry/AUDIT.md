# Audit

1. **Stock goes out newest first** (pantry/stock.py:37)
   - Severity: high
   - Reason: remove_stock sorts with reverse=True, so the newest lots are taken first. The docstring and
     the README say oldest expiry first, so old food expires on the shelf.
   - Fix: remove reverse=True and add a test for the order.

2. **Path traversal in /labels/** (pantry/web.py:48)
   - Severity: high
   - Reason: the URL path is joined to label_dir with no check, so `/labels/../pantry.json` reads other files.
   - Fix: resolve the path and check that it is inside label_dir.

3. **low_stock is quadratic** (pantry/stock.py:51)
   - Severity: medium
   - Reason: for each lot it sums all lots again, O(n^2), on every /low request.
   - Fix: total per SKU in one pass.

4. **stocktake has no test** (pantry/stock.py:54)
   - Severity: medium
   - Reason: stocktake rewrites quantities but is untested. It clamps at 0, so a large shortfall is not applied.
   - Fix: add tests, then fix the clamp.

5. **_expiring is a copy of reports.expiring_soon** (pantry/web.py:23)
   - Severity: low
   - Reason: the copy uses `<` and the original uses `<=`, so the tablet and the printed list differ on the last day.
   - Fix: call reports.expiring_soon.
