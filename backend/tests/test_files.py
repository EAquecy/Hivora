import json
from unittest import mock

import httpx
from django.test import SimpleTestCase, override_settings

from core.files import SupabaseStore


class FakeSupabase:
    """Enough of the Storage API to check what we send it."""

    def __init__(self):
        self.files, self.sign_ins = {}, 0

    def __call__(self, request):
        path = request.url.path
        if path == "/auth/v1/token":
            self.sign_ins += 1
            return httpx.Response(200, json={"access_token": "t", "expires_in": 3600})
        assert request.headers["Authorization"] == "Bearer t"
        path = path.removeprefix("/storage/v1/object/")
        if path == "list/box":
            prefix = json.loads(request.content)["prefix"] + "/"
            names = [k.removeprefix(prefix) for k in self.files if k.startswith(prefix)]
            return httpx.Response(200, json=[{"name": n} for n in names])
        if request.method == "DELETE":
            gone = [k for k in json.loads(request.content)["prefixes"] if self.files.pop(k, None) is not None]
            return httpx.Response(200, json=gone)
        if request.method == "POST":
            self.files[path.removeprefix("box/")] = request.content
            return httpx.Response(200, json={})
        data = self.files.get(path.removeprefix("authenticated/box/"))
        if data is None:
            return httpx.Response(400)
        if request.method == "HEAD":
            return httpx.Response(200, headers={"Content-Length": str(len(data))})
        start, end = request.headers["Range"].removeprefix("bytes=").split("-")
        return httpx.Response(206, content=data[int(start):int(end) + 1])


@override_settings(SUPABASE_URL="https://x.test", SUPABASE_BUCKET="box")
class SupabaseStoreTests(SimpleTestCase):
    def test_round_trip(self):
        fake = FakeSupabase()
        with mock.patch("core.files.httpx.HTTPTransport", lambda **_: httpx.MockTransport(fake)):
            store = SupabaseStore()
        store.put("a/1", b"hello world")
        store.put("ab/1", b"kept")
        self.assertEqual(store.size("a/1"), 11)
        self.assertEqual(store.read("a/1", 6, 11), b"world")
        store.delete_folder("a")
        self.assertRaises(FileNotFoundError, store.size, "a/1")
        self.assertEqual(store.size("ab/1"), 4)
        self.assertEqual(fake.sign_ins, 1)
