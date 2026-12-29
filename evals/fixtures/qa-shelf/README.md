# shelf

A small self-hosted document shelf for a team: members sign in, write documents
and attach files to them. An admin script manages the member accounts.

- Settings are in `shelf.ini` (see `shelf/config.py`).
- The app listens only on 127.0.0.1. The reverse proxy in front of it adds
  TLS and limits sign-in attempts; nothing may reach the app without it.
- Data is plain files under the data folder: `users.json`, one JSON file per
  document in `docs/`, and attachments in `files/<doc id>/`.
- Attachment names come from the browser upload, so they are not trusted.
- About 40 members and a few thousand documents.

Run the tests:

    python3 -m unittest discover -s tests
