import io
import shutil
import tempfile
from datetime import date
from pathlib import Path

from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient, APITestCase

from accounts.models import User

YES = {"remix": "yes", "commercial": "yes", "adverts": "yes"}
ASK = {"remix": "yes", "commercial": "ask", "adverts": "ask"}
CLOSED = {"remix": "no", "commercial": "no", "adverts": "no"}
PASSWORD = "a-long-test-phrase-91"
STATEMENT = "I recorded this first and can show the original file."


def picture(seed=0, fmt="PNG", exif=None):
    out = io.BytesIO()
    image = Image.new("RGB", (40, 30), (seed % 256, (seed * 7) % 256, 90))
    image.save(out, fmt, **({"exif": exif} if exif else {}))
    return out.getvalue()


class Case(APITestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.folder = Path(tempfile.mkdtemp())
        cls.media_settings = override_settings(MEDIA_ROOT=cls.folder)
        cls.media_settings.enable()

    @classmethod
    def tearDownClass(cls):
        cls.media_settings.disable()
        shutil.rmtree(cls.folder, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        cache.clear()
        self.seed = 0
        self.ama, self.kofi, self.esi = (self.person(n) for n in ("ama", "kofi", "esi"))

    def person(self, handle, verified=True, reviewer=False):
        user = User.objects.create_user(
            email=f"{handle}@example.com", password=PASSWORD, handle=handle, display_name=handle.title(),
            date_of_birth=date(1995, 1, 1), email_verified_at=timezone.now() if verified else None, is_reviewer=reviewer)
        return user

    def api(self, user=None):
        client = APIClient()
        if user:
            client.force_login(user)
        return client

    def reviewer(self, handle):
        user = self.person(handle, reviewer=True)
        client = self.api(user)
        self.assertEqual(client.post("/api/v1/staff/unlock", {"password": PASSWORD}, format="json").status_code, 200)
        return client

    def upload(self, user, data=None, kind="image"):
        if data is None:
            self.seed += 1
            data = picture(self.seed)
        client = self.api(user)
        started = client.post("/api/v1/uploads", {"kind": kind, "size": len(data)}, format="json")
        self.assertEqual(started.status_code, 201, started.data)
        url = f"/api/v1/uploads/{started.data['id']}"
        for at in range(0, len(data), 1024 * 1024):
            client.put(f"{url}?offset={at}", data[at:at + 1024 * 1024], content_type="application/octet-stream")
        return client.post(f"{url}/finish")

    def publish(self, user, terms=None, source=None, purpose="personal", media=None, register=True, **extra):
        body = {"text": "hello", "source": source, "purpose": purpose,
                "media": media or self.upload(user).data["id"], **extra}
        if register:
            body["registration"] = {
                "title": f"Work by {user.handle}", "includes_others_work": False, "declaration": True,
                "terms": terms or YES}
        return self.api(user).post("/api/v1/posts", body, format="json")

    def work(self, user, **kwargs):
        response = self.publish(user, **kwargs)
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["credit"]["passport"]["hcid"]

    def claim(self, user, **body):
        return self.api(user).post(
            "/api/v1/claims", {"statement": STATEMENT, "confirm": True, **body}, format="json")

    def decide(self, reviewer, ref, outcome, **extra):
        return reviewer.post(
            f"/api/v1/staff/claims/{ref}/decide",
            {"outcome": outcome, "reasoning": "The dated original file settles this.", **extra}, format="json")

    def respond(self, user, ref):
        return self.api(user).post(f"/api/v1/claims/{ref}/respond", {"text": STATEMENT}, format="json")
