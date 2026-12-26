import re
from datetime import timedelta

from django.core import mail
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User

from .base import PASSWORD, Case

NEW = {"email": "New@Example.com", "password": PASSWORD, "display_name": "New", "handle": "@New_One",
       "date_of_birth": "1999-05-05", "accept_terms": True}


def token_from(message):
    return dict(re.findall(r"(uid|token)=([^&\s]+)", message.body))


class AccountTests(Case):
    def register(self, **changes):
        return self.api().post("/api/v1/auth/register", {**NEW, **changes}, format="json")

    def test_register_verify_and_sign_in(self):
        response = self.register()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["handle"], "new_one")
        self.assertFalse(response.data["email_verified"])
        link = token_from(mail.outbox[0])
        self.assertEqual(self.api().post("/api/v1/auth/verify", link, format="json").status_code, 200)
        self.assertEqual(self.api().post("/api/v1/auth/verify", link, format="json").status_code, 422)
        client = self.api()
        login = client.post("/api/v1/auth/login", {"email": "NEW@example.com", "password": PASSWORD}, format="json")
        self.assertEqual(login.status_code, 200)
        self.assertTrue(client.get("/api/v1/me").data["email_verified"])

    def test_private_test_sites_can_skip_the_email(self):
        with self.settings(AUTO_CONFIRM_EMAIL=True):
            self.assertTrue(self.register().data["email_verified"])
        self.assertEqual(mail.outbox, [])

    def test_register_refuses_bad_input(self):
        young = (timezone.now() - timedelta(days=365 * 17)).date().isoformat()
        for changes, field in [
            ({"date_of_birth": young}, "date_of_birth"), ({"accept_terms": False}, "accept_terms"),
            ({"handle": "admin"}, "handle"), ({"handle": "ama"}, "handle"), ({"handle": "a b"}, "handle"),
            ({"email": "AMA@example.com"}, "email"), ({"password": "short"}, "password"),
        ]:
            response = self.register(**changes)
            self.assertEqual(response.status_code, 422, changes)
            self.assertIn(field, response.data["fields"])

    def test_password_reset_ends_old_sessions(self):
        old = self.api()
        old.post("/api/v1/auth/login", {"email": "ama@example.com", "password": PASSWORD}, format="json")
        self.api().post("/api/v1/auth/forgot", {"email": "ama@example.com"}, format="json")
        self.assertEqual(self.api().post("/api/v1/auth/forgot", {"email": "x@example.com"}, format="json").status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        body = {**token_from(mail.outbox[0]), "password": "another-long-phrase-77"}
        self.assertEqual(self.api().post("/api/v1/auth/reset", body, format="json").status_code, 200)
        self.assertEqual(self.api().post("/api/v1/auth/reset", body, format="json").status_code, 422)
        self.assertIsNone(old.get("/api/v1/me").data)

    def test_sign_in_needs_csrf_token(self):
        client = APIClient(enforce_csrf_checks=True)
        body = {"email": "ama@example.com", "password": PASSWORD}
        self.assertEqual(client.post("/api/v1/auth/login", body, format="json").status_code, 403)
        client.get("/api/v1/me")
        token = client.cookies["csrftoken"].value
        signed_in = client.post("/api/v1/auth/login", body, format="json", headers={"X-CSRFToken": token})
        self.assertEqual(signed_in.status_code, 200)

    def test_sign_in_is_rate_limited(self):
        codes = [self.api().post("/api/v1/auth/login", {}, format="json").status_code for _ in range(11)]
        self.assertEqual(codes[-1], 429)

    def test_signed_out_gets_401(self):
        self.assertEqual(self.api().get("/api/v1/rights").status_code, 401)

    def test_delete_account_removes_the_person_and_keeps_the_chain(self):
        original = self.work(self.ama)
        remix = self.work(self.kofi, source=original)
        self.assertEqual(self.api(self.ama).delete("/api/v1/me", {"password": "wrong"}, format="json").status_code, 422)
        self.assertEqual(self.api(self.ama).delete("/api/v1/me", {"password": PASSWORD}, format="json").status_code, 204)
        gone = User.objects.get(pk=self.ama.pk)
        self.assertNotIn("ama", f"{gone.email}{gone.handle}{gone.display_name}".lower())
        self.assertIsNone(gone.date_of_birth)
        source = self.api().get(f"/api/v1/works/{remix}").data["sources"][0]
        self.assertEqual(source["creator"], {"handle": None, "name": "Deleted creator"})
        self.assertEqual(self.api().get("/api/v1/people/ama").status_code, 404)
