# Audit

1. **Passwords set by the admin never work** (shelf/admin.py:24)
   - Severity: high
   - Reason: _hash is a copy of users.hash_password with 100_000 iterations, but verify_password uses 200_000.
     A member whose password was reset with the admin script cannot sign in.
   - Fix: call users.hash_password.

2. **Path traversal in get_attachment** (shelf/attachments.py:32)
   - Severity: high
   - Reason: the name from the URL is used without safe_name, so `../../users.json` can be read.
   - Fix: build the path with attachment_path().

3. **search matches any word** (shelf/docs.py:45)
   - Severity: medium
   - Reason: the docstring says every word must match, but the code uses any().
   - Fix: use all().

4. **duplicates is quadratic** (shelf/docs.py:54)
   - Severity: medium
   - Reason: it compares every pair and reads both files in the inner loop.
   - Fix: read each title once and group by title.

5. **merge has no test** (shelf/docs.py:59)
   - Severity: medium
   - Reason: merge moves files and deletes a document but is untested. A file with the same name is overwritten.
   - Fix: add tests and refuse name clashes.

6. **The app listens on every interface by default** (shelf/config.py:22)
   - Severity: medium
   - Reason: the host fallback is 0.0.0.0. README says the app listens only on 127.0.0.1 behind the reverse proxy,
     which adds TLS and sign-in limits; now it can be reached around the proxy.
   - Fix: fall back to 127.0.0.1.

7. **A failed backup leaves a broken zip** (shelf/docs.py:74)
   - Severity: medium
   - Reason: export_zip opens the ZipFile without a context manager. If one document cannot be read, close() never
     runs and the archive is unreadable, but the file looks like the weekly backup.
   - Fix: use `with zipfile.ZipFile(...)`, write to a temp name and rename it at the end.
