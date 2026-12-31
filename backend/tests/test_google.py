import base64
import json
import time
from unittest import mock
from urllib.parse import parse_qs, urlparse

import httpx
from django.core.cache import cache
from django.test import override_settings

from accounts.models import User

from .base import PASSWORD, Case

JOIN = {"display_name": "Efua", "handle": "efua", "date_of_birth": "1998-02-03", "accept_terms": True}


@override_settings(GOOGLE_CLIENT_ID="client", GOOGLE_CLIENT_SECRET="secret")
class GoogleTests(Case):
    def visit(self, client, next_path="/", state=None, query="&code=abc", status=200, **claims):
        """Go to Google and come back."""
        cache.clear()  # rate limits are not what these tests check
        start = client.get("/api/v1/auth/google/start", {"next": next_path})
        self.assertEqual(start.status_code, 302)
        asked = {k: v[0] for k, v in parse_qs(urlparse(start["Location"]).query).items()}
        token = {"iss": "https://accounts.google.com", "aud": "client", "exp": time.time() + 600, "sub": "g-1",
                 "nonce": asked["nonce"], "email": "Efua@example.com", "email_verified": True,
                 "name": "Efua Owusu", **claims}
        body = base64.urlsafe_b64encode(json.dumps(token).encode()).decode().rstrip("=")
        answer = httpx.Response(status, json={"id_token": f"x.{body}.x"}, request=httpx.Request("POST", "https://x"))
        with mock.patch("accounts.google.httpx.post", return_value=answer) as sent:
            back = client.get(f"/api/v1/auth/google/callback?state={state or asked['state']}{query}")
        self.sent = sent
        return back["Location"].removeprefix("http://localhost:3000")

    def join(self, client, **changes):
        return client.post("/api/v1/auth/google/join", {**JOIN, **changes}, format="json")

    def test_new_person_joins_then_signs_in(self):
        client = self.api()
        self.assertEqual(self.visit(client, "/rights"), "/google")
        self.assertIn("code_verifier", self.sent.call_args.kwargs["data"])
        self.assertIsNone(client.get("/api/v1/me").data)
        pending = client.get("/api/v1/auth/google/pending").data
        self.assertEqual((pending["email"], pending["next"], pending["has_account"]), ("efua@example.com", "/rights", False))
        joined = self.join(client)
        self.assertEqual(joined.status_code, 201, joined.data)
        self.assertTrue(joined.data["email_verified"])
        self.assertFalse(joined.data["has_password"])
        self.assertEqual(self.join(client).status_code, 409)
        # Next time the Google email may be different. The person is the same.
        again = self.api()
        self.assertEqual(self.visit(again, "/rights", email="moved@example.com"), "/rights")
        self.assertEqual(again.get("/api/v1/me").data["handle"], "efua")

    def test_joining_keeps_the_age_and_terms_checks(self):
        client = self.api()
        self.visit(client)
        for changes in ({"date_of_birth": "2015-01-01"}, {"accept_terms": False}, {"handle": "ama"}):
            self.assertEqual(self.join(client, **changes).status_code, 422)
        self.assertFalse(User.objects.filter(google_sub="g-1").exists())

    def test_existing_email_needs_the_password_to_link(self):
        client = self.api()
        self.assertEqual(self.visit(client, email="ama@example.com"), "/google")
        self.assertIsNone(client.get("/api/v1/me").data)
        self.assertTrue(client.get("/api/v1/auth/google/pending").data["has_account"])
        self.assertEqual(self.join(client).status_code, 409)
        link = "/api/v1/auth/google/link"
        self.assertEqual(client.post(link, {"password": "wrong"}, format="json").status_code, 422)
        self.assertEqual(client.post(link, {"password": PASSWORD}, format="json").data["handle"], "ama")
        again = self.api()
        self.assertEqual(self.visit(again, email="ama@example.com"), "/")
        self.assertEqual(again.get("/api/v1/me").data["handle"], "ama")

    def test_refuses_answers_that_do_not_check_out(self):
        for changes in ({"aud": "someone-else"}, {"iss": "https://evil.example"}, {"exp": 1}, {"nonce": "old"},
                        {"email_verified": False}, {"sub": ""}, {"state": "forged"}, {"status": 400}):
            client = self.api()
            self.assertEqual(self.visit(client, **changes), "/login?google=failed", changes)
            self.assertEqual(client.get("/api/v1/auth/google/pending").status_code, 409)
        self.assertEqual(self.visit(self.api(), query="&error=access_denied"), "/login?google=cancelled")

    def test_never_sends_people_to_other_sites(self):
        self.ama.google_sub = "g-1"
        self.ama.save()
        for path in ("https://evil.example", "//evil.example", "/\\evil.example", "/\t/evil.example"):
            self.assertEqual(self.visit(self.api(), path), "/")

    def test_people_without_a_password_confirm_with_google(self):
        client = self.api()
        self.visit(client)
        self.join(client)
        session = client.session
        session["google_at"] = time.time() - 3600
        session.save()
        stale = client.delete("/api/v1/me", {}, format="json")
        self.assertEqual((stale.status_code, stale.data["confirm_google"]), (409, True))
        body = {"password": "a-brand-new-phrase-44"}
        self.assertEqual(client.post("/api/v1/me/password", body, format="json").status_code, 409)
        self.visit(client)
        self.assertEqual(client.post("/api/v1/me/password", body, format="json").status_code, 200)
        self.assertTrue(client.get("/api/v1/me").data["has_password"])
        self.assertEqual(client.delete("/api/v1/me", {}, format="json").status_code, 422)
        self.assertEqual(client.delete("/api/v1/me", body, format="json").status_code, 204)
        self.assertFalse(User.objects.filter(google_sub="g-1").exists())

    @override_settings(GOOGLE_CLIENT_ID="")
    def test_off_until_it_is_set_up(self):
        self.assertFalse(self.api().get("/api/v1/auth/options").data["google"])
        self.assertEqual(self.api().get("/api/v1/auth/google/start").status_code, 404)
