# Audit

1. **New documents can overwrite old ones** (shelf/docs.py:22)
   - Severity: high
   - Reason: the id is the number of files plus one. After delete(), a new document gets the id of an
     existing one and overwrites it.
   - Fix: use uuid4 ids again.

2. **SMTP password in the source code** (shelf/mailer.py:10)
   - Severity: high
   - Reason: the password is hard-coded, so anyone with the code can use the mail account.
   - Fix: read it from the environment and change the password.

3. **Each page view reads every document** (shelf/docs.py:40)
   - Severity: medium
   - Reason: view() calls backlinks(), which calls search() and reads all document files.
   - Fix: keep an index, or compute backlinks when a document is saved.

4. **rename_member has no test** (shelf/users.py:53)
   - Severity: medium
   - Reason: it moves an account but is untested; it overwrites an account that already uses the new address.
   - Fix: add tests and refuse an address that exists.

5. **compat.py is dead code** (shelf/compat.py:9)
   - Severity: low
   - Reason: nothing imports it.
   - Fix: delete the file.
