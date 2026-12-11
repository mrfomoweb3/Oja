"""Object storage for voice notes and deal sheets (spec §5.1, §15.4).

LocalStorage for development; SupabaseStorage (private buckets) in deployment —
added with the deploy work (Day 8). Keys look like "voice/<user_id>/<uuid>.ogg".
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from .config import ROOT


class Storage(Protocol):
    async def put(self, key: str, data: bytes) -> str: ...

    async def get(self, key: str) -> bytes: ...

    async def delete_prefix(self, prefix: str) -> int: ...


class LocalStorage:
    def __init__(self, root: Path | None = None):
        self.root = root or ROOT / "data" / "storage"

    def _path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if not str(p).startswith(str(self.root.resolve())):
            raise ValueError("key escapes storage root")
        return p

    async def put(self, key: str, data: bytes) -> str:
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return key

    async def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    async def delete_prefix(self, prefix: str) -> int:
        base = self._path(prefix)
        if not base.exists():
            return 0
        files = [f for f in base.rglob("*") if f.is_file()] if base.is_dir() else [base]
        for f in files:
            f.unlink()
        return len(files)
