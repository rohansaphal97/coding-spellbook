# Review of the change

1. **load_config callers still expect a tuple** (shelf/app.py:23, shelf/admin.py:23)
   - Severity: high
   - Reason: load_config now returns a dict with four keys, but create_app and the admin script unpack it
     into three names. This raises ValueError (too many values to unpack), so neither can start.
   - Fix: read cfg["host"], cfg["port"] and cfg["data_dir"] in both callers and add a test.

2. **Command injection in make_preview** (shelf/attachments.py:43)
   - Severity: high
   - Reason: the command runs with shell=True and holds the uploaded file name. safe_name keeps `;` and `$()`,
     so a name like `a;rm -rf ~;.png` runs commands.
   - Fix: pass an argument list without shell=True.

3. **replace_attachment deletes the old file first** (shelf/attachments.py:50)
   - Severity: high
   - Reason: the old attachment is unlinked before the upload is written and before make_preview succeeds.
     If the preview tool fails, the old file is lost and a .upload file is left.
   - Fix: write the upload and preview first, then replace the old file in one rename.

4. **A port from shelf.ini is a string** (shelf/config.py:25)
   - Severity: medium
   - Reason: port is read with cp.get instead of cp.getint, so "port = 9000" gives the text "9000". Only the fallback
     is an int, and the changed test covers only the fallback. A server bind with a str port raises TypeError.
   - Fix: use cp.getint and test a file that sets the port.
