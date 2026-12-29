# Review of the change

1. **Reset tokens use a weak random source** (shelf/users.py:67)
   - Severity: high
   - Reason: random.choices uses a PRNG that is predictable. Tokens for password reset must not be guessable.
   - Fix: use secrets.token_urlsafe(32).

2. **A reset token can be used again** (shelf/users.py:80)
   - Severity: high
   - Reason: reset_password sets the new password but does not delete the token, so the same link works
     again until it expires.
   - Fix: remove user["reset"] before write_json.

3. **admin.py still calls users.find** (shelf/admin.py:29)
   - Severity: high
   - Reason: find was renamed to find_by_email, so `admin disable` raises AttributeError.
   - Fix: call find_by_email in admin.py.

4. **The reset flow has no tests** (shelf/users.py:61)
   - Severity: medium
   - Reason: create_reset_token and reset_password are security logic but are untested.
   - Fix: add tests for single use, expiry after 30 minutes, an unknown token and an inactive member.

5. **The members page breaks after one reset request** (shelf/members.py:21)
   - Severity: medium
   - Reason: list_members passes every key of the user record except the password into Member(**...). The new
     "reset" key makes it raise TypeError (unexpected keyword).
   - Fix: pass only admin and active, or store reset tokens outside the user record.
