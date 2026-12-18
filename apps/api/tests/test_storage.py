"""Storage backends: Supabase (deployment, against a fake HTTP server) and the container ROOT."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from oja.storage import SupabaseStorage


def fake_supabase() -> tuple[httpx.AsyncClient, dict[str, bytes], list[httpx.Request]]:
    files: dict[str, bytes] = {}
    seen: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        assert req.headers["apikey"] == "svc" and req.headers["authorization"] == "Bearer svc"
        path = req.url.path.removeprefix("/storage/v1")
        if req.method == "POST" and path.startswith("/object/list/oja-private"):
            prefix = json.loads(req.content)["prefix"].rstrip("/") + "/"
            names: dict[str, Any] = {}
            for k in files:
                if k.startswith(prefix):
                    head, _, rest = k[len(prefix):].partition("/")
                    names[head] = None if rest else "id"
            return httpx.Response(200, json=[{"name": n, "id": i} for n, i in names.items()])
        if req.method == "POST" and path.startswith("/object/oja-private/"):
            assert req.headers["x-upsert"] == "true"
            files[path.removeprefix("/object/oja-private/")] = req.content
            return httpx.Response(200, json={"Key": path})
        if req.method == "GET" and path.startswith("/object/authenticated/oja-private/"):
            key = path.removeprefix("/object/authenticated/oja-private/")
            return httpx.Response(200, content=files[key]) if key in files else httpx.Response(400)
        if req.method == "DELETE" and path == "/object/oja-private":
            for p in json.loads(req.content)["prefixes"]:
                files.pop(p, None)
            return httpx.Response(200, json=[])
        return httpx.Response(500)

    return httpx.AsyncClient(transport=httpx.MockTransport(handler)), files, seen


@pytest.mark.asyncio
async def test_put_get_delete_prefix_recursively() -> None:
    client, files, _ = fake_supabase()
    st = SupabaseStorage("https://x.supabase.co/", "svc", "oja-private", client)
    await st.put("voice/u1/a.ogg", b"A")
    await st.put("voice/u1/b.ogg", b"B")
    await st.put("deals/d1/en.pdf", b"P")
    await st.put("deals/d1/sub/x.png", b"X")
    assert await st.get("voice/u1/a.ogg") == b"A"
    assert await st.delete_prefix("deals/d1") == 2
    assert set(files) == {"voice/u1/a.ogg", "voice/u1/b.ogg"}
    with pytest.raises(FileNotFoundError):
        await st.get("deals/d1/en.pdf")


@pytest.mark.asyncio
async def test_rejects_path_traversal() -> None:
    client, _, seen = fake_supabase()
    st = SupabaseStorage("https://x.supabase.co", "svc", "oja-private", client)
    with pytest.raises(ValueError):
        await st.put("../other-bucket/x", b"")
    assert not seen


def test_root_works_inside_a_container(monkeypatch: Any) -> None:
    from pathlib import Path

    from oja.config import project_root

    monkeypatch.delenv("OJA_ROOT", raising=False)
    assert project_root(Path("/app/oja/config.py")) == Path("/app")  # parents[3] would raise here
    assert project_root(Path("/r/apps/api/oja/config.py")) == Path("/r")
    monkeypatch.setenv("OJA_ROOT", "/srv/oja")
    assert project_root(Path("/app/oja/config.py")) == Path("/srv/oja")


@pytest.mark.asyncio
async def test_delete_exact_keys() -> None:
    client, files, _ = fake_supabase()
    st = SupabaseStorage("https://x.supabase.co", "svc", "oja-private", client)
    await st.put("voice/u1/a.ogg", b"A")
    await st.put("voice/u1/b.ogg", b"B")
    await st.delete_keys(["voice/u1/a.ogg", "voice/u1/gone.ogg"])
    assert set(files) == {"voice/u1/b.ogg"}
