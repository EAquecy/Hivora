from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from core.models import AuditEvent
from rights import claims
from rights.models import Claim, PermissionRecord

from .base import ASK, PASSWORD, Case, picture


class ClaimTests(Case):
    def status(self, hcid):
        return self.api().get(f"/api/v1/works/{hcid}").data["claim_status"]

    def open(self, **body):
        response = self.claim(self.esi, **body)
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["ref"]

    def test_overturned_claim_corrects_credit_and_protects_good_faith_reuse(self):
        stolen = self.work(self.ama)
        remix = self.work(self.kofi, source=stolen)
        ref = self.open(kind="ownership", work=stolen)
        self.assertEqual(self.status(stolen), "disputed")
        self.respond(self.ama, ref)
        self.assertEqual(self.decide(self.reviewer("r1"), ref, "upheld").status_code, 200)

        record = self.api().get(f"/api/v1/works/{stolen}").data
        self.assertEqual((record["claim_status"], record["creator"]["handle"]), ("corrected", "esi"))
        self.assertEqual(record["registered_by"]["handle"], "ama")
        self.assertTrue(self.api().get(f"/api/v1/works/{remix}").data["source_disputed"])
        self.assertTrue(any("Agree terms" in n["text"] for n in self.api(self.kofi).get("/api/v1/notifications").data))
        # The old claimant loses control of the terms and the real creator gains it.
        self.assertEqual(self.api(self.ama).post(f"/api/v1/works/{stolen}/licence", ASK, format="json").status_code, 403)
        self.assertEqual(self.api(self.esi).post(f"/api/v1/works/{stolen}/licence", ASK, format="json").status_code, 201)

        needed = self.api(self.esi).get("/api/v1/rights").data["terms_needed"][0]
        self.assertTrue(needed["can_accept"])
        self.assertEqual(self.api(self.kofi).post(f"/api/v1/permissions/{needed['id']}/accept").status_code, 404)
        self.assertEqual(self.api(self.esi).post(f"/api/v1/permissions/{needed['id']}/accept").status_code, 200)
        self.assertFalse(self.api().get(f"/api/v1/works/{remix}").data["source_disputed"])

    def test_reuse_is_hidden_when_time_runs_out(self):
        stolen = self.work(self.ama)
        remix = self.work(self.kofi, source=stolen)
        ref = self.open(kind="ownership", work=stolen)
        self.respond(self.ama, ref)
        self.decide(self.reviewer("r1"), ref, "upheld")
        self.assertEqual(claims.expire_disputed_reuses(), 0)
        self.assertEqual(claims.expire_disputed_reuses(timezone.now() + timedelta(days=31)), 1)
        self.assertTrue(self.api().get(f"/api/v1/works/{remix}").data["hidden"])

    def test_appeal_needs_a_second_reviewer_and_restores_everything(self):
        work = self.work(self.ama)
        remix = self.work(self.kofi, source=work)
        ref = self.open(kind="ownership", work=work)
        self.respond(self.ama, ref)
        first, second = self.reviewer("r1"), self.reviewer("r2")
        self.decide(first, ref, "upheld")
        url, body = f"/api/v1/claims/{ref}/appeal", {"text": "I have the project file from 2024."}
        self.assertEqual(self.api(self.esi).post(url, body, format="json").status_code, 409)
        self.assertEqual(self.api(self.ama).post(url, body, format="json").status_code, 200)
        self.assertEqual(self.decide(first, ref, "rejected").status_code, 403)
        self.assertEqual(self.decide(second, ref, "rejected", evidence_reviewed=True).status_code, 200)
        self.assertEqual(self.status(work), "reviewed")
        self.assertEqual(self.api().get(f"/api/v1/works/{work}").data["creator"]["handle"], "ama")
        self.assertEqual(PermissionRecord.objects.get(derivative__hcid=remix).state, "active")
        self.assertEqual(self.api(self.esi).post(url, body, format="json").status_code, 409)

    def test_the_other_person_gets_time_to_reply(self):
        ref = self.open(kind="ownership", work=self.work(self.ama))
        reviewer = self.reviewer("r1")
        self.assertEqual(self.decide(reviewer, ref, "upheld").status_code, 409)
        Claim.objects.filter(ref=ref).update(respond_by=timezone.now() - timedelta(hours=1))
        self.assertEqual(self.decide(reviewer, ref, "rejected").status_code, 200)

    def test_missing_credit_on_a_work_and_on_a_plain_post(self):
        mine = self.work(self.esi)
        copy = self.work(self.ama)
        plain = self.publish(self.kofi, register=False).data["id"]
        reviewer = self.reviewer("r1")
        for target, who in (({"work": copy}, self.ama), ({"post": plain}, self.kofi)):
            ref = self.open(kind="missing_credit", source=mine, **target)
            self.respond(who, ref)
            self.assertEqual(self.decide(reviewer, ref, "upheld").status_code, 200)
        self.assertEqual(self.api().get(f"/api/v1/works/{copy}").data["sources"][0]["hcid"], mine)
        self.assertEqual(self.api().get(f"/api/v1/posts/{plain}").data["credit"]["sources"][0]["hcid"], mine)

    def test_wrong_link(self):
        original = self.work(self.esi)
        remix = self.work(self.kofi, source=original)
        self.assertEqual(self.claim(self.ama, kind="wrong_link", work=remix, source=original).status_code, 403)
        ref = self.open(kind="wrong_link", work=remix, source=original)
        self.respond(self.kofi, ref)
        self.decide(self.reviewer("r1"), ref, "upheld")
        self.assertEqual(self.api().get(f"/api/v1/works/{remix}").data["sources"], [])

    def test_only_a_legal_notice_hides_content(self):
        work, plain = self.work(self.ama), self.work(self.ama)
        reviewer = self.reviewer("r1")
        dispute = self.open(kind="ownership", work=plain)
        self.assertEqual(reviewer.post(f"/api/v1/staff/claims/{dispute}/hide").status_code, 409)
        notice = self.open(kind="legal_notice", work=work)
        self.assertEqual(reviewer.post(f"/api/v1/staff/claims/{notice}/hide").status_code, 200)
        self.assertTrue(self.api().get(f"/api/v1/works/{work}").data["hidden"])
        self.assertEqual(len(self.api(self.kofi).get("/api/v1/posts").data["posts"]), 1)
        self.respond(self.ama, notice)
        self.decide(reviewer, notice, "rejected")
        self.assertFalse(self.api().get(f"/api/v1/works/{work}").data["hidden"])

    def test_limits_on_filing(self):
        works = [self.work(self.ama) for _ in range(4)]
        self.assertEqual(self.claim(self.ama, kind="ownership", work=works[0]).status_code, 409)
        refs = [self.open(kind="ownership", work=w) for w in works[:3]]
        self.assertEqual(self.claim(self.esi, kind="ownership", work=works[3]).status_code, 409)
        reviewer = self.reviewer("r1")
        for ref in refs[:2]:
            self.respond(self.ama, ref)
            self.decide(reviewer, ref, "rejected", bad_faith=True)
        self.assertEqual(self.claim(self.esi, kind="ownership", work=works[3]).status_code, 403)

    def test_evidence_is_private_and_every_look_is_logged(self):
        ref = self.open(kind="ownership", work=self.work(self.ama))
        esi = self.api(self.esi)
        added = esi.post(f"/api/v1/claims/{ref}/evidence", {
            "note": "Original photo", "file": SimpleUploadedFile("a.html", picture(3))}, format="multipart")
        self.assertEqual(added.status_code, 201, added.data)
        bad = esi.post(f"/api/v1/claims/{ref}/evidence", {
            "note": "x", "file": SimpleUploadedFile("a.pdf", b"<script>")}, format="multipart")
        self.assertEqual(bad.status_code, 422)
        url = f"/api/v1/evidence/{added.data['evidence'][0]['id']}"
        self.assertEqual(self.api(self.ama).get(f"/api/v1/claims/{ref}").data["other_evidence"], 1)
        self.assertEqual(self.api(self.ama).get(f"/api/v1/claims/{ref}").data["evidence"], [])
        self.assertEqual(self.api(self.ama).get(url).status_code, 404)
        self.assertEqual(self.api().get(url).status_code, 401)
        self.assertEqual(self.api(self.kofi).get(f"/api/v1/claims/{ref}").status_code, 404)
        opened = self.reviewer("r1").get(url)
        self.assertIn("attachment", opened["Content-Disposition"])
        self.assertTrue(AuditEvent.objects.filter(action="evidence.opened", target=ref).exists())

    def test_review_area_needs_the_role_and_the_password(self):
        self.assertEqual(self.api(self.ama).get("/api/v1/staff/queue").status_code, 404)
        self.assertEqual(self.api(self.ama).post(
            "/api/v1/staff/unlock", {"password": PASSWORD}, format="json").status_code, 404)
        reviewer = self.person("r9", reviewer=True)
        self.assertEqual(self.api(reviewer).get("/api/v1/staff/queue").status_code, 403)

    def test_reviewer_cannot_judge_their_own_case(self):
        reviewer = self.reviewer("r1")
        ref = reviewer.post("/api/v1/claims", {
            "kind": "ownership", "work": self.work(self.ama), "confirm": True,
            "statement": "This belongs to me, the reviewer."}, format="json").data["ref"]
        self.assertEqual(self.decide(reviewer, ref, "upheld").status_code, 404)

    def test_safety_report_hides_a_post(self):
        post = self.publish(self.ama, register=False).data["id"]
        self.api(self.kofi).post(f"/api/v1/posts/{post}/report", {"reason": "abuse"}, format="json")
        reviewer = self.reviewer("r1")
        report = reviewer.get("/api/v1/staff/queue").data["reports"][0]["id"]
        self.assertEqual(reviewer.post(f"/api/v1/staff/reports/{report}", {"hide": True}, format="json").status_code, 200)
        self.assertEqual(self.api().get(f"/api/v1/posts/{post}").status_code, 404)
