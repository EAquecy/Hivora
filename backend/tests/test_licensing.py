from content.models import Asset
from core.api import Conflict
from rights import licensing
from rights.models import LicenceRequest, LicenceVersion, LineageEdge, PermissionRecord

from .base import ASK, CLOSED, YES, Case


class ReuseTests(Case):
    def check(self, user, hcid, purpose):
        return self.api(user).get(f"/api/v1/works/{hcid}/reuse?purpose={purpose}").data

    def ask(self, user, hcid, purpose="advert"):
        return self.api(user).post(
            f"/api/v1/works/{hcid}/request", {"purpose": purpose, "message": "For a radio advert"}, format="json")

    def answer(self, user, approve):
        item = LicenceRequest.objects.get(holder=user, state="pending")
        return self.api(user).post(f"/api/v1/licence-requests/{item.id}", {"approve": approve}, format="json")

    def test_free_reuse_credits_the_source(self):
        original = self.work(self.ama)
        remix = self.api().get(f"/api/v1/works/{self.work(self.kofi, source=original)}").data
        self.assertEqual(remix["sources"][0]["hcid"], original)
        self.assertTrue(remix["includes_others_work"])
        self.assertEqual(self.api().get(f"/api/v1/works/{original}").data["reuses"], 1)

    def test_no_means_no(self):
        original = self.work(self.ama, terms=CLOSED)
        self.assertEqual(self.publish(self.kofi, source=original).status_code, 409)
        self.assertEqual(self.ask(self.kofi, original, "personal").status_code, 409)
        self.assertEqual(Asset.objects.filter(creator=self.kofi).count(), 0)

    def test_a_reuse_must_have_a_passport(self):
        original = self.work(self.ama)
        self.assertEqual(self.publish(self.kofi, source=original, register=False).status_code, 422)

    def test_remix_cannot_have_looser_terms(self):
        original = self.work(self.ama, terms=ASK)
        self.assertEqual(self.publish(self.kofi, source=original, terms=YES).status_code, 422)
        self.assertEqual(self.publish(self.kofi, source=original, terms=ASK).status_code, 201)

    def test_advert_needs_everyone_in_the_chain(self):
        original = self.work(self.ama, terms=ASK)
        remix = self.work(self.kofi, source=original, terms=ASK)
        self.assertEqual(self.ask(self.esi, remix).data["asked"], 2)
        self.answer(self.kofi, True)
        self.assertFalse(self.check(self.esi, remix, "advert")["allowed"])
        self.assertEqual(self.publish(self.esi, source=remix, purpose="advert", terms=ASK).status_code, 409)
        self.answer(self.ama, True)
        advert = self.work(self.esi, source=remix, purpose="advert", terms=ASK)
        records = PermissionRecord.objects.filter(derivative__hcid=advert)
        self.assertEqual(records.count(), 2)
        self.assertTrue(all(r.grant_id for r in records))
        # One approval covers one reuse.
        self.assertEqual(self.publish(self.esi, source=remix, purpose="advert", terms=ASK).status_code, 409)

    def test_a_declined_request_blocks_and_only_the_holder_can_answer(self):
        original = self.work(self.ama, terms=ASK)
        self.ask(self.kofi, original)
        self.assertEqual(self.ask(self.kofi, original).status_code, 409)
        item = LicenceRequest.objects.get()
        self.assertEqual(self.api(self.kofi).post(
            f"/api/v1/licence-requests/{item.id}", {"approve": True}, format="json").status_code, 404)
        self.answer(self.ama, False)
        self.assertEqual(self.publish(self.kofi, source=original, purpose="advert", terms=ASK).status_code, 409)

    def test_tighter_source_terms_limit_the_remix_but_keep_history(self):
        original = self.work(self.ama)
        remix = self.work(self.kofi, source=original)
        change = self.api(self.ama).post(f"/api/v1/works/{original}/licence", CLOSED, format="json")
        self.assertEqual(change.data["number"], 2)
        self.assertTrue(self.check(self.esi, remix, "personal")["refused"])
        self.assertEqual(self.api().get(f"/api/v1/works/{remix}").data["licence"]["effective"], CLOSED)
        record = PermissionRecord.objects.get(derivative__hcid=remix)
        self.assertEqual((record.licence.number, record.state), (1, "active"))
        self.assertEqual(self.api(self.kofi).post(
            f"/api/v1/works/{original}/licence", YES, format="json").status_code, 403)

    def test_licence_versions_cannot_be_edited(self):
        self.work(self.ama)
        version = LicenceVersion.objects.get()
        with self.assertRaises(TypeError):
            version.save()
        with self.assertRaises(TypeError):
            version.delete()

    def test_adverts_cannot_be_looser_than_commercial(self):
        bad = {"remix": "yes", "commercial": "no", "adverts": "yes"}
        self.assertEqual(self.publish(self.ama, terms=bad).status_code, 422)

    def test_no_loops_in_the_family_tree(self):
        a = Asset.objects.get(hcid=self.work(self.ama))
        b = Asset.objects.get(hcid=self.work(self.kofi, source=a.hcid))
        c = Asset.objects.get(hcid=self.work(self.esi, source=b.hcid))
        for source, derivative in ((c, a), (b, a), (a, a)):
            with self.assertRaises(Conflict):
                licensing.link(source, derivative, LineageEdge.Status.DECLARED)
        tree = self.api().get(f"/api/v1/works/{b.hcid}/lineage").data
        self.assertEqual((len(tree["works"]), len(tree["links"])), (3, 2))

    def test_reported_links(self):
        original = self.work(self.ama)
        body = {"work": original, "url": "https://example.com/v/1"}
        self.assertEqual(self.api(self.kofi).post("/api/v1/reported-uses", body, format="json").status_code, 403)
        self.assertEqual(self.api(self.ama).post("/api/v1/reported-uses", body, format="json").status_code, 201)
        body["url"] = "javascript:alert(1)"
        self.assertEqual(self.api(self.ama).post("/api/v1/reported-uses", body, format="json").status_code, 422)
