"""Where private files live: a folder in development, a private Supabase Storage bucket online.

Nothing here checks who is asking. Views do that before they call in.
"""
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from functools import cache

import httpx
from django.conf import settings


class FolderStore:
    def _path(self, key):
        return settings.MEDIA_ROOT / key

    def put(self, key, data):
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def size(self, key):
        return self._path(key).stat().st_size

    def read(self, key, start, end):
        """Bytes from start up to, but not including, end."""
        with open(self._path(key), "rb") as handle:
            handle.seek(start)
            return handle.read(end - start)

    def delete_folder(self, prefix):
        shutil.rmtree(self._path(prefix), ignore_errors=True)


class SupabaseStore:
    """Signs in as a storage-only account, so this server never holds the project's master key."""

    def __init__(self):
        self.http = httpx.Client(
            base_url=settings.SUPABASE_URL, headers={"apikey": settings.SUPABASE_PUBLISHABLE_KEY}, timeout=30,
            transport=httpx.HTTPTransport(retries=2),
        )
        self.bucket = settings.SUPABASE_BUCKET
        self.lock = threading.Lock()
        self.token, self.renew_at = None, 0

    def _auth(self):
        with self.lock:
            if time.monotonic() >= self.renew_at:
                response = self.http.post(
                    "/auth/v1/token", params={"grant_type": "password"},
                    json={"email": settings.SUPABASE_STORAGE_EMAIL, "password": settings.SUPABASE_STORAGE_PASSWORD},
                )
                response.raise_for_status()
                session = response.json()
                self.token = session["access_token"]
                self.renew_at = time.monotonic() + session["expires_in"] - 120
            return {"Authorization": f"Bearer {self.token}"}

    def _call(self, method, path, headers=None, **kwargs):
        response = self.http.request(
            method, f"/storage/v1/object/{path}", headers={**self._auth(), **(headers or {})}, **kwargs)
        # Storage answers 400 for a missing file on some routes and 404 on others.
        if method in ("GET", "HEAD") and response.status_code in (400, 404):
            raise FileNotFoundError(path)
        response.raise_for_status()
        return response

    def put(self, key, data):
        self._call("POST", f"{self.bucket}/{key}", content=data,
                   headers={"x-upsert": "true", "Content-Type": "application/octet-stream"})

    def size(self, key):
        return int(self._call("HEAD", f"authenticated/{self.bucket}/{key}").headers["Content-Length"])

    def read(self, key, start, end):
        return self._call("GET", f"authenticated/{self.bucket}/{key}",
                          headers={"Range": f"bytes={start}-{end - 1}"}).content

    def delete_folder(self, prefix):
        while found := self._call(
            "POST", f"list/{self.bucket}", json={"prefix": prefix, "limit": 1000}
        ).json():
            names = [f"{prefix}/{item['name']}" for item in found]
            removed = self._call("DELETE", self.bucket, json={"prefixes": names}).json()
            if not removed:
                raise RuntimeError(f"Storage did not delete {prefix}")


@cache
def store():
    return SupabaseStore() if settings.SUPABASE_URL else FolderStore()


def read_all(keys):
    """Yield whole small files in order, fetching a few at a time."""
    with ThreadPoolExecutor(8) as pool:
        yield from pool.map(lambda key: store().read(key, 0, store().size(key)), keys)
