# Audit

1. **Command injection in the low-stock alert** (pantry/notify.py:12)
   - Severity: high
   - Reason: the shell command holds the item name, and names come from supplier files. A quote in a name
     runs any command.
   - Fix: call subprocess.run with an argument list and no shell.

2. **box6 is counted as 12 pieces** (pantry/importer.py:12)
   - Severity: high
   - Reason: UNITS maps box6 to factor 12, so each box6 delivery doubles the stock.
   - Fix: use factor 6 and test each unit.

3. **History gets slower with every entry** (pantry/history.py:19)
   - Severity: medium
   - Reason: record reads the whole file, scans the list and rewrites the file for each lot. The file only
     grows, so imports get slower over time.
   - Fix: append one line per entry.

4. **transfer has no test** (pantry/stock.py:49)
   - Severity: medium
   - Reason: transfer changes stock in two locations but is untested.
   - Fix: add tests for several lots, oldest first and not enough stock.

5. **legacy.py is dead code** (pantry/legacy.py:11)
   - Severity: low
   - Reason: load_v0 and convert are never imported.
   - Fix: delete the file.
