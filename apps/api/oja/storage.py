"""Object storage for voice notes and deal sheets (spec §5.1, §15.4).

LocalStorage for development; SupabaseStorage (a private bucket) in deployment, so the API and
the timer worker (separate machines) see the same files. Keys look like "voice/<user_id>/<uuid>.ogg".
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol
from urllib.parse import quote

import httpx

from .config import ROOT, settings


class Storage(Protocol):
    async def put(self, key: str, data: bytes) -> str: ...

    async def get(self, key: str) -> bytes: ...

    async def delete_prefix(self, prefix: str) -> int: ...

    async def delete_keys(self, keys: list[str]) -> int: ...


class LocalStorage:
    def __init__(self, root: Path | None = None):
        self.root = root or (Path(settings().storage_dir) if settings().storage_dir else ROOT / "data" / "storage")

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

    async def delete_keys(self, keys: list[str]) -> int:
        """Exact objects (a missing one is fine: it's already gone)."""
        n = 0
        for k in keys:
            p = self._path(k)
            if p.is_file():
                p.unlink()
                n += 1
        return n


class SupabaseStorage:
    """Supabase Storage REST API with the service key (server-side only; the bucket stays private).
    VERIFY on first deploy: endpoints per supabase.com/docs/reference/api (storage)."""

    def __init__(self, url: str, service_key: str, bucket: str, client: httpx.AsyncClient | None = None):
        self.base = url.rstrip("/") + "/storage/v1"
        self.bucket = bucket
        self.headers = {"Authorization": f"Bearer {service_key}", "apikey": service_key}
        self.client = client or httpx.AsyncClient(timeout=30)

    @staticmethod
    def _key(key: str) -> str:
        if ".." in key.split("/") or key.startswith("/"):
            raise ValueError("bad storage key")
        return quote(key)

    async def put(self, key: str, data: bytes) -> str:
        r = await self.client.post(f"{self.base}/object/{self.bucket}/{self._key(key)}", content=data,
                                   headers={**self.headers, "x-upsert": "true",
                                            "Content-Type": "application/octet-stream"})
        r.raise_for_status()
        return key

    async def get(self, key: str) -> bytes:
        r = await self.client.get(f"{self.base}/object/authenticated/{self.bucket}/{self._key(key)}",
                                  headers=self.headers)
        if r.status_code in (400, 404):
            raise FileNotFoundError(key)
        r.raise_for_status()
        return r.content

    async def _list(self, prefix: str) -> list[str]:
        """All object paths under prefix (recursing into folders)."""
        r = await self.client.post(f"{self.base}/object/list/{self.bucket}", headers=self.headers,
                                   json={"prefix": prefix, "limit": 1000, "offset": 0})
        r.raise_for_status()
        out: list[str] = []
        for e in r.json():
            path = f"{prefix.rstrip('/')}/{e['name']}"
            if e.get("id") is None:  # a folder
                out += await self._list(path)
            else:
                out.append(path)
        return out

    async def delete_prefix(self, prefix: str) -> int:
        paths = await self._list(prefix)
        if paths:
            r = await self.client.request("DELETE", f"{self.base}/object/{self.bucket}", headers=self.headers,
                                          json={"prefixes": paths})
            r.raise_for_status()
        return len(paths)

    async def delete_keys(self, keys: list[str]) -> int:
        """Exact objects, in batches (Supabase ignores keys that don't exist)."""
        for i in range(0, len(keys), 500):
            batch = [k for k in keys[i:i + 500] if self._key(k)]
            r = await self.client.request("DELETE", f"{self.base}/object/{self.bucket}", headers=self.headers,
                                          json={"prefixes": batch})
            r.raise_for_status()
        return len(keys)


def make_storage() -> Storage:
    s = settings()
    if s.supabase_url and s.supabase_service_key:
        return SupabaseStorage(s.supabase_url, s.supabase_service_key, s.storage_bucket)
    return LocalStorage()
