import subprocess
from unittest import mock

from PIL import Image

from content.models import MediaFile

from .base import CLOSED, Case, picture


class UploadTests(Case):
    def test_resumes_after_a_dropped_connection(self):
        data, client = picture(5), self.api(self.ama)
        pk = client.post("/api/v1/uploads", {"kind": "image", "size": len(data)}, format="json").data["id"]
        url, half = f"/api/v1/uploads/{pk}", len(data) // 2

        def put(at, piece):
            return client.put(f"{url}?offset={at}", piece, content_type="application/octet-stream").data["received"]

        self.assertEqual(put(0, data[:half]), half)
        self.assertEqual(put(0, data[:half]), half)  # sent twice: ignored
        self.assertEqual(put(half + 5, data[half + 5:]), half)  # gap: told where to resume
        self.assertEqual(client.post(f"{url}/finish").status_code, 422)
        self.assertEqual(client.get(url).data["received"], half)
        self.assertEqual(put(half, data[half:]), len(data))
        self.assertEqual(client.post(f"{url}/finish").status_code, 200)
        self.assertEqual(self.api(self.kofi).get(url).status_code, 404)

    def test_refuses_wrong_type_and_size(self):
        self.assertEqual(self.upload(self.ama, b"<svg onload=alert(1)>").status_code, 422)
        self.assertEqual(self.upload(self.ama, b"#EXTM3U\nfile:///etc/passwd", "video").status_code, 422)
        self.assertEqual(self.upload(self.ama, picture(1), "audio").status_code, 422)
        big = self.api(self.ama).post("/api/v1/uploads", {"kind": "image", "size": 11 * 1024 * 1024}, format="json")
        self.assertEqual(big.status_code, 422)

    def test_location_data_is_removed_from_photos(self):
        exif = Image.Exif()
        exif[0x010F] = "SecretPhoneMaker"
        exif.get_ifd(0x8825)[1] = "N"
        media = MediaFile.objects.get(pk=self.upload(self.ama, picture(9, "JPEG", exif)).data["id"])
        self.assertIn(b"SecretPhoneMaker", (self.folder / media.part_key(0)).read_bytes())
        self.assertNotIn(b"SecretPhoneMaker", (self.folder / media.public_key).read_bytes())
        with Image.open(self.folder / media.public_key) as image:
            self.assertEqual(len(image.getexif()), 0)

    def sound(self, seconds, name="s.webm", codec="libopus"):
        path = self.folder / name
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=duration={seconds}", "-metadata",
                        "title=Secret", "-c:a", codec, str(path)], check=True)
        return path.read_bytes()

    def test_audio_works_and_can_seek(self):
        response = self.upload(self.ama, self.sound(2), "audio")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertAlmostEqual(response.data["duration"], 2, delta=0.1)
        part = self.api(self.ama).get(response.data["url"], headers={"Range": "bytes=0-9"})
        self.assertEqual((part.status_code, len(part.content)), (206, 10))
        self.assertTrue(part["Content-Range"].startswith("bytes 0-9/"))
        whole = self.api(self.ama).get(response.data["url"])
        self.assertEqual(len(whole.getvalue()), int(whole["Content-Length"]))
        self.assertNotIn(b"Secret", whole.getvalue())

    def test_audio_length_limit(self):
        with self.settings(UPLOAD_MAX_SECONDS={"audio": 1, "video": 1}):
            self.assertEqual(self.upload(self.ama, self.sound(2), "audio").status_code, 422)


class PostTests(Case):
    def test_media_follows_post_visibility(self):
        media = self.upload(self.ama).data
        self.assertEqual(self.api().get(media["url"]).status_code, 404)
        self.publish(self.ama, media=media["id"], register=False, visibility="followers")
        self.assertEqual(self.api().get(media["url"]).status_code, 404)
        self.assertEqual(self.api(self.kofi).get(media["url"]).status_code, 404)
        self.api(self.kofi).post("/api/v1/people/ama/follow")
        self.assertEqual(self.api(self.kofi).get(media["url"]).status_code, 200)

    def test_blocked_people_cannot_see_each_other(self):
        post = self.publish(self.ama, register=False).data["id"]
        self.api(self.ama).post("/api/v1/people/kofi/block")
        kofi = self.api(self.kofi)
        self.assertEqual(kofi.get(f"/api/v1/posts/{post}").status_code, 404)
        self.assertEqual(kofi.get("/api/v1/posts").data["posts"], [])
        self.assertEqual(kofi.post(f"/api/v1/posts/{post}/like").status_code, 404)
        self.assertEqual(kofi.get("/api/v1/people/ama").status_code, 404)

    def test_like_comment_and_delete(self):
        post = self.publish(self.ama, register=False).data["id"]
        kofi = self.api(self.kofi)
        kofi.post(f"/api/v1/posts/{post}/like")
        self.assertEqual(kofi.post(f"/api/v1/posts/{post}/like").data["likes"], 1)
        comment = kofi.post(f"/api/v1/posts/{post}/comments", {"text": "nice"}, format="json").data["id"]
        self.assertEqual(self.api(self.esi).delete(f"/api/v1/comments/{comment}").status_code, 404)
        self.assertEqual(self.api(self.ama).delete(f"/api/v1/comments/{comment}").status_code, 204)
        self.assertEqual(kofi.delete(f"/api/v1/posts/{post}").status_code, 403)
        self.assertEqual(self.api(self.ama).delete(f"/api/v1/posts/{post}").status_code, 204)
        self.assertEqual(self.api(self.ama).get("/api/v1/notifications").data[0]["kind"], "social")

    def test_unconfirmed_email_cannot_post(self):
        new = self.person("newbie", verified=False)
        self.assertEqual(self.publish(new, register=False).status_code, 403)

    def test_feed_pages(self):
        with mock.patch("content.views.Feed.page_size", 2):
            for _ in range(3):
                self.publish(self.ama, register=False)
            first = self.api().get("/api/v1/posts").data
            second = self.api().get(f"/api/v1/posts?{first['next']}").data
        ids = {p["id"] for p in first["posts"] + second["posts"]}
        self.assertEqual((len(ids), second["next"]), (3, None))


class RegistrationTests(Case):
    def test_ids_are_random_and_claims_start_unverified(self):
        a, b = self.work(self.ama), self.work(self.ama)
        self.assertRegex(a, r"^HCID-IMG-[0-9A-HJKMNP-TV-Z]{10}$")
        self.assertNotEqual(a[:14], b[:14])
        self.assertEqual(self.api().get(f"/api/v1/works/{a}").data["claim_status"], "unverified")

    def test_exact_copy_cannot_be_registered_again(self):
        data = picture(77)
        original = self.work(self.ama, media=self.upload(self.ama, data).data["id"])
        copy = self.upload(self.kofi, data).data
        self.assertEqual(copy["existing"]["hcid"], original)
        refused = self.publish(self.kofi, media=copy["id"])
        self.assertEqual((refused.status_code, refused.data["existing"]), (409, original))
        self.assertEqual(self.publish(self.kofi, media=copy["id"], register=False).status_code, 201)
        texts = [n["text"] for n in self.api(self.ama).get("/api/v1/notifications").data]
        self.assertTrue(any("exact copy" in t for t in texts))

    def test_declaration_and_other_peoples_work(self):
        media = self.upload(self.ama).data["id"]
        body = {"media": media, "registration": {"title": "X", "includes_others_work": True, "declaration": False,
                                                 "terms": CLOSED}}
        response = self.api(self.ama).post("/api/v1/posts", body, format="json")
        self.assertEqual(response.status_code, 422)
        body["registration"]["declaration"] = True
        response = self.api(self.ama).post("/api/v1/posts", body, format="json")
        self.assertIn("whose work", response.data["error"])

    def test_deleting_a_registered_post_keeps_the_passport(self):
        post = self.publish(self.ama).data
        self.api(self.ama).delete(f"/api/v1/posts/{post['id']}")
        record = self.api().get(f"/api/v1/works/{post['credit']['passport']['hcid']}").data
        self.assertTrue(record["withdrawn"])
        self.assertIsNone(record["media"])
