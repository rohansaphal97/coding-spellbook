# Review of the change

1. **Path traversal in /labels/** (pantry/web.py:47)
   - Severity: high
   - Reason: the rest of the URL path is joined to label_dir with no check. A raw request such as
     `/labels/../pantry.json` reads files outside the labels folder.
   - Fix: resolve the path and check that it is inside label_dir, or allow only plain names like `x.pdf`.

2. **The token is written to the log** (pantry/web.py:32)
   - Severity: high
   - Reason: log.info writes the Authorization header, which holds the bearer token, for every request.
     Anyone who can read pantry-web.log can use the API.
   - Fix: do not log the header.

3. **transfer has no test** (pantry/stock.py:49)
   - Severity: medium
   - Reason: transfer changes stock in two locations, but there is no test for it.
   - Fix: add tests for several lots, oldest first, expiry dates kept, and not enough stock.
