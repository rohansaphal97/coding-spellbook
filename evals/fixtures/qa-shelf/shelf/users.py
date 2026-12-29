"""Member accounts in users.json. Passwords are stored as salted PBKDF2 hashes."""

from __future__ import annotations

import hashlib
import hmac
import os
from pathlib import Path

from .storage import read_json, write_json

ITERATIONS = 200_000


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt if salt is not None else os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt_hex, _, _digest = stored.partition("$")
    return hmac.compare_digest(hash_password(password, bytes.fromhex(salt_hex)), stored)


class UserStore:
    def __init__(self, data_dir: Path):
        self.path = Path(data_dir) / "users.json"

    def _load(self) -> dict:
        return read_json(self.path, {})

    def add(self, email: str, password: str, admin: bool = False) -> None:
        users = self._load()
        key = email.strip().lower()
        if key in users:
            raise ValueError(f"{key} already exists")
        users[key] = {"password": hash_password(password), "admin": admin, "active": True}
        write_json(self.path, users)

    def find(self, email: str) -> dict | None:
        return self._load().get(email.strip().lower())

    def check_login(self, email: str, password: str) -> bool:
        user = self.find(email)
        return bool(user and user["active"] and verify_password(password, user["password"]))

    def set_active(self, email: str, active: bool) -> None:
        users = self._load()
        users[email.strip().lower()]["active"] = active
        write_json(self.path, users)

    def emails(self) -> list[str]:
        return sorted(self._load())
