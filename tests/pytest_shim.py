"""Run simple pytest-style test functions under unittest, for machines without pytest.

Supports what tests/test_verify_gate.py uses: @mark.parametrize with one or more names, and the
fixtures tmp_path, monkeypatch (setattr, setenv, delenv) and capsys (readouterr).
"""

from __future__ import annotations

import inspect
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path


class _Mark:
    @staticmethod
    def parametrize(names, values, ids=None):
        def deco(fn):
            fn._params = ([n.strip() for n in names.split(",")], list(values), ids)
            return fn
        return deco


mark = _Mark()
_MISSING = object()


class MonkeyPatch:
    def __init__(self) -> None:
        self._undo = []

    def setattr(self, obj, name, value) -> None:
        old = getattr(obj, name, _MISSING)
        self._undo.append(lambda: delattr(obj, name) if old is _MISSING else setattr(obj, name, old))
        setattr(obj, name, value)

    def setenv(self, name, value) -> None:
        old = os.environ.get(name)
        self._undo.append(lambda: os.environ.pop(name, None) if old is None else os.environ.__setitem__(name, old))
        os.environ[name] = value

    def delenv(self, name, raising=True) -> None:
        if name not in os.environ:
            if raising:
                raise KeyError(name)
            return
        old = os.environ.pop(name)
        self._undo.append(lambda: os.environ.__setitem__(name, old))

    def undo(self) -> None:
        while self._undo:
            self._undo.pop()()


class CapSys:
    def __init__(self) -> None:
        self._old = (sys.stdout, sys.stderr)
        sys.stdout, sys.stderr = io.StringIO(), io.StringIO()

    def readouterr(self):
        out, err = sys.stdout.getvalue(), sys.stderr.getvalue()
        sys.stdout, sys.stderr = io.StringIO(), io.StringIO()
        return out, err

    def close(self) -> None:
        sys.stdout, sys.stderr = self._old


def _call(fn, extra):
    wanted = inspect.signature(fn).parameters
    tmp, mp, cap = None, MonkeyPatch(), None
    kwargs = dict(extra)
    try:
        if "tmp_path" in wanted:
            tmp = tempfile.TemporaryDirectory()
            kwargs["tmp_path"] = Path(tmp.name)
        if "monkeypatch" in wanted:
            kwargs["monkeypatch"] = mp
        if "capsys" in wanted:
            cap = CapSys()
            kwargs["capsys"] = cap
        fn(**kwargs)
    finally:
        if cap:
            cap.close()
        mp.undo()
        if tmp:
            tmp.cleanup()


def make_case(namespace: dict, name: str = "ShimTests") -> type:
    """A unittest.TestCase with one method per module-level test_* function."""
    methods = {}
    for fname, fn in list(namespace.items()):
        if not (fname.startswith("test_") and callable(fn)):
            continue

        def method(self, fn=fn):
            names, values, _ = getattr(fn, "_params", ([], [()], None))
            for value in values:
                args = dict(zip(names, value if len(names) > 1 else (value,))) if names else {}
                with self.subTest(**{k: str(v)[:40] for k, v in args.items()}):
                    _call(fn, args)

        methods[fname] = method
    return type(name, (unittest.TestCase,), methods)
