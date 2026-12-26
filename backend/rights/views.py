import time
import uuid
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from PIL import Image
from rest_framework import serializers
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.views import person
from content.models import Asset, Post, Report
from content.present import asset_brief, post_info, with_reuse_count
from content.views import TermsInput, get_asset, serve
from core.api import Conflict, Forbidden
from core.models import AuditEvent
from core.services import audit, notify

from . import claims, licensing
from .models import Answer, Claim, Evidence, LicenceRequest, PermissionRecord, Purpose, ReportedUse


def HttpUrl(**options):
    return serializers.RegexField(r"^https?://[^\s]+\Z", max_length=500, **options)


class IsReviewer(BasePermission):
    """Reviewers confirm their password again before they can see private evidence."""

    message = "Confirm your password to open the review area."

    def has_permission(self, request, view):
        if not request.user.is_authenticated or not request.user.is_reviewer:
            raise Http404
        return request.session.get("staff_until", 0) > time.time()


# --- licences ----------------------------------------------------------------


def request_info(item, viewer):
    return {
        "id": item.id, "work": asset_brief(item.asset), "requester": person(item.requester),
        "holder": person(item.holder), "purpose": item.purpose, "message": item.message, "state": item.state,
        "reply": item.reply, "used_by": item.used_by.hcid if item.used_by else None,
        "created_at": item.created_at, "to_me": item.holder == viewer,
    }


def items_info(items):
    return [{
        "work": asset_brief(i["work"]), "holder": person(i["holder"]), "answer": i["answer"], "ok": i["ok"],
        "request": {"id": i["request"].id, "state": i["request"].state, "reply": i["request"].reply}
        if i["request"] else None,
    } for i in items]


class ReuseCheckView(APIView):
    def get(self, request, hcid):
        purpose = request.query_params.get("purpose", Purpose.PERSONAL)
        if purpose not in Purpose.values:
            raise serializers.ValidationError({"purpose": "Choose how you will use it."})
        asset = get_asset(hcid)
        items = licensing.check_reuse(request.user, asset, purpose)
        return Response({
            "allowed": all(i["ok"] for i in items),
            "refused": any(i["answer"] == Answer.NO for i in items),
            "limits": licensing.effective_terms(asset),
            "items": items_info(items),
        })


class LicenceView(APIView):
    @transaction.atomic
    def post(self, request, hcid):
        asset = get_asset(hcid)
        if asset.rights_holder != request.user:
            raise Forbidden("Only the creator can change these terms.")
        Asset.objects.select_for_update().get(pk=asset.pk)
        form = TermsInput(data=request.data)
        form.is_valid(raise_exception=True)
        version = licensing.save_licence(asset, form.validated_data)
        audit(request.user, "licence.changed", asset.hcid, version=version.number)
        return Response({"number": version.number}, status=201)


class RequestInput(serializers.Serializer):
    purpose = serializers.ChoiceField(Purpose.choices)
    message = serializers.CharField(max_length=1000)


class RequestPermissionView(APIView):
    """Asks everyone in the chain whose answer is "ask me first"."""

    throttle_scope = "write"

    def post(self, request, hcid):
        form = RequestInput(data=request.data)
        form.is_valid(raise_exception=True)
        if not request.user.email_verified_at:
            raise Forbidden("Confirm your email before you ask for permission.")
        purpose, message = form.validated_data["purpose"], form.validated_data["message"]
        items = licensing.check_reuse(request.user, get_asset(hcid), purpose)
        if any(i["answer"] == Answer.NO for i in items):
            raise Conflict("Someone in this chain does not allow this kind of reuse.")
        waiting = [i for i in items if not i["ok"] and not (i["request"] and i["request"].state == "pending")]
        if not waiting:
            raise Conflict("There is nobody left to ask.")
        if any(request.user.has_block_with(i["holder"]) or i["holder"].deleted_at for i in waiting):
            raise Forbidden("One of the creators cannot be asked.")
        try:
            with transaction.atomic():
                for item in waiting:
                    LicenceRequest.objects.create(
                        asset=item["work"], requester=request.user, holder=item["holder"],
                        licence=item["licence"], purpose=purpose, message=message)
                    notify(item["holder"], "rights",
                           f"{request.user.display_name} asked to reuse “{item['work'].title}”",
                           "/rights?tab=requests", request.user)
        except IntegrityError as exc:
            raise Conflict("You have already asked.") from exc
        return Response({"asked": len(waiting)}, status=201)


class AnswerInput(serializers.Serializer):
    approve = serializers.BooleanField()
    reply = serializers.CharField(max_length=1000, allow_blank=True, default="")


class AnswerRequestView(APIView):
    @transaction.atomic
    def post(self, request, pk):
        item = get_object_or_404(LicenceRequest.objects.select_for_update(), pk=pk, holder=request.user)
        form = AnswerInput(data=request.data)
        form.is_valid(raise_exception=True)
        if item.state != LicenceRequest.State.PENDING:
            raise Conflict("You have already answered this.")
        approve = form.validated_data["approve"]
        item.state = LicenceRequest.State.APPROVED if approve else LicenceRequest.State.DECLINED
        item.reply = form.validated_data["reply"]
        item.answered_at = timezone.now()
        item.save()
        audit(request.user, f"licence.{item.state}", item.asset.hcid, request=str(item.id))
        notify(item.requester, "rights", f"Your request to reuse “{item.asset.title}” was {item.state}",
               f"/reuse/{item.asset.hcid}?purpose={item.purpose}", request.user)
        return Response(request_info(item, request.user))


# --- rights centre -----------------------------------------------------------


def permission_info(record, viewer):
    return {
        "id": record.id, "source": asset_brief(record.source), "derivative": asset_brief(record.derivative),
        "resolve_by": record.resolve_by, "can_accept": record.source.rights_holder == viewer,
    }


def use_info(use):
    return {"id": use.id, "work": asset_brief(use.asset), "url": use.url, "note": use.note, "state": use.state,
            "created_at": use.created_at}


class RightsView(APIView):
    def get(self, request):
        me = request.user
        mine = Q(creator=me, corrected_to=None) | Q(corrected_to=me)
        works = Asset.objects.filter(mine, withdrawn_at=None).order_by("-registered_at")
        requests = LicenceRequest.objects.filter(Q(holder=me) | Q(requester=me)).select_related(
            "asset__creator", "asset__corrected_to", "requester", "holder", "used_by")
        cases = Claim.objects.filter(Q(claimant=me) | Q(respondent=me)).select_related("asset", "claimant", "respondent")
        ids = list(works.values_list("pk", flat=True))
        disputed = PermissionRecord.objects.filter(state=PermissionRecord.State.SOURCE_DISPUTED).filter(
            Q(source__in=ids) | Q(derivative__in=ids)).select_related("source", "derivative")
        uses = ReportedUse.objects.filter(reporter=me).select_related("asset__creator", "asset__corrected_to")
        return Response({
            "works": [with_reuse_count(a) for a in works[:100]],
            "requests": [request_info(r, me) for r in requests[:100]],
            "claims": [claim_brief(c, me) for c in cases[:100]],
            "terms_needed": [permission_info(p, me) for p in disputed[:100]],
            "reported": [use_info(u) for u in uses[:100]],
        })


class AcceptPermissionView(APIView):
    @transaction.atomic
    def post(self, request, pk):
        record = get_object_or_404(PermissionRecord.objects.select_for_update(), pk=pk)
        if record.source.rights_holder != request.user:
            raise Http404
        if record.state != PermissionRecord.State.SOURCE_DISPUTED:
            raise Conflict("This is already settled.")
        record.state, record.resolve_by = PermissionRecord.State.ACTIVE, None
        record.save(update_fields=["state", "resolve_by"])
        audit(request.user, "permission.agreed", record.derivative.hcid, source=record.source.hcid)
        notify(record.derivative.rights_holder, "rights",
               f"The creator of “{record.source.title}” agreed to your reuse", f"/c/{record.derivative.hcid}")
        return Response({"ok": True})


class ReportedUseInput(serializers.Serializer):
    work = serializers.CharField(max_length=40)
    url = HttpUrl()
    note = serializers.CharField(max_length=500, allow_blank=True, default="")


class ReportedUsesView(APIView):
    throttle_scope = "write"

    def post(self, request):
        form = ReportedUseInput(data=request.data)
        form.is_valid(raise_exception=True)
        asset = get_asset(form.validated_data["work"])
        if asset.rights_holder != request.user:
            raise Forbidden("You can only report uses of your own work.")
        use = ReportedUse.objects.create(
            asset=asset, reporter=request.user, url=form.validated_data["url"], note=form.validated_data["note"])
        return Response(use_info(use), status=201)


class ReportedUseView(APIView):
    def patch(self, request, pk):
        use = get_object_or_404(ReportedUse, pk=pk, reporter=request.user)
        state = request.data.get("state")
        if state not in ReportedUse.State.values:
            raise serializers.ValidationError({"state": "Choose a status."})
        use.state = state
        use.save(update_fields=["state"])
        return Response(use_info(use))


# --- disputes ----------------------------------------------------------------


def claim_brief(claim, viewer):
    return {
        "ref": claim.ref, "kind": claim.kind, "state": claim.state,
        "outcome": claim.appeal_outcome or claim.outcome, "created_at": claim.created_at,
        "title": claim.asset.title if claim.asset else "Unregistered post",
        "role": "claimant" if viewer == claim.claimant else "respondent" if viewer == claim.respondent else "reviewer",
        "waiting_reply": claim.state == Claim.State.OPEN and not claim.response,
    }


def claim_info(claim, viewer, reviewing=False):
    role = "reviewer" if reviewing else claim_brief(claim, viewer)["role"]
    evidence = [{
        "id": e.id, "by": person(e.uploader), "mine": e.uploader == viewer, "note": e.note, "url": e.url,
        "file_name": e.file_name, "created_at": e.created_at,
    } for e in claim.evidence.select_related("uploader").order_by("created_at") if reviewing or e.uploader == viewer]
    history = AuditEvent.objects.filter(target=claim.ref).select_related("actor")
    names = {claim.claimant_id: person(claim.claimant), claim.respondent_id: person(claim.respondent)}
    loser = claim.claimant if claim.outcome == Claim.Outcome.REJECTED else claim.respondent
    post_visible = claim.post and (reviewing or Post.objects.visible_to(viewer).filter(pk=claim.post_id).exists())
    return {
        **claim_brief(claim, viewer), "role": role,
        "work": asset_brief(claim.asset) if claim.asset else None,
        "post": claim.post_id if post_visible else None,
        "source": asset_brief(claim.source) if claim.source else None,
        "claimant": person(claim.claimant), "respondent": person(claim.respondent),
        "statement": claim.statement, "response": claim.response, "respond_by": claim.respond_by,
        "first_outcome": claim.outcome, "reasoning": claim.reasoning,
        "appeal_statement": claim.appeal_statement, "appeal_outcome": claim.appeal_outcome,
        "appeal_reasoning": claim.appeal_reasoning,
        "hidden": bool(claim.undo.get("hidden")) and claim.kind == Claim.Kind.LEGAL_NOTICE,
        "evidence": evidence,
        "other_evidence": claim.evidence.exclude(uploader=viewer).count() if not reviewing else 0,
        "can_respond": role == "respondent" and claim.state == "open" and not claim.response,
        "can_withdraw": role == "claimant" and claim.state == "open",
        "can_appeal": claim.state == "decided" and viewer == loser and not reviewing
        and timezone.now() < claim.decided_at + timedelta(days=settings.APPEAL_DAYS),
        "can_add_evidence": not reviewing and claim.state in claims.ACTIVE,
        # Parties never learn which member of staff handled the case.
        "history": [{"action": h.action, "at": h.created_at,
                     "by": names.get(h.actor_id) or ({"handle": None, "name": "Reviewer"})}
                    for h in history if reviewing or h.action != "evidence.opened"],
    }


def my_claim(request, ref):
    return get_object_or_404(
        Claim.objects.filter(Q(claimant=request.user) | Q(respondent=request.user)), ref=ref.upper())


class ClaimInput(serializers.Serializer):
    kind = serializers.ChoiceField(Claim.Kind.choices)
    work = serializers.CharField(max_length=40, allow_null=True, default=None)
    post = serializers.UUIDField(allow_null=True, default=None)
    source = serializers.CharField(max_length=40, allow_blank=True, allow_null=True, default=None)
    statement = serializers.CharField(max_length=3000, min_length=20)
    confirm = serializers.BooleanField()

    def validate_confirm(self, value):
        if not value:
            raise serializers.ValidationError("Confirm that what you wrote is true.")
        return value

    def validate(self, data):
        if not data["work"] and not data["post"]:
            raise serializers.ValidationError("Say which work or post this is about.")
        return data


class ClaimsView(APIView):
    throttle_scope = "write"

    def post(self, request):
        form = ClaimInput(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        post = None
        if data["post"]:
            # A block must not stop someone from disputing a public post.
            posts = Post.objects.filter(deleted_at=None).filter(
                Q(visibility="public") | Q(author__followers__follower=request.user)).distinct()
            post = get_object_or_404(posts, pk=data["post"])
        claim = claims.file_claim(
            request.user, kind=data["kind"], statement=data["statement"], post=post,
            asset=get_asset(data["work"]) if data["work"] else None,
            source=get_asset(data["source"]) if data["source"] else None)
        return Response(claim_info(claim, request.user), status=201)


class ClaimView(APIView):
    def get(self, request, ref):
        return Response(claim_info(my_claim(request, ref), request.user))


class ClaimActionView(APIView):
    def post(self, request, ref, action):
        claim = my_claim(request, ref)
        if action == "withdraw":
            claim = claims.withdraw(request.user, claim)
        else:
            text = serializers.CharField(max_length=3000, min_length=20).run_validation(request.data.get("text"))
            claim = {"respond": claims.respond, "appeal": claims.appeal}[action](request.user, claim, text)
        return Response(claim_info(claim, request.user))


EVIDENCE_TYPES = {b"%PDF-": "application/pdf"}


def evidence_type(upload):
    """Accept PDFs and images only, judged by content and not by file name."""
    head = upload.read(5)
    upload.seek(0)
    if head in EVIDENCE_TYPES:
        return EVIDENCE_TYPES[head]
    try:
        with Image.open(upload) as image:
            image.verify()
            mime = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}.get(image.format)
    except Exception:  # Pillow raises many types for damaged files
        mime = None
    upload.seek(0)
    if not mime:
        raise serializers.ValidationError({"file": "Add a PDF, JPEG, PNG or WebP. For audio or video, add a link."})
    return mime


class EvidenceInput(serializers.Serializer):
    note = serializers.CharField(max_length=500)
    url = HttpUrl(allow_blank=True, default="")
    file = serializers.FileField(required=False)


class EvidenceListView(APIView):
    parser_classes = [MultiPartParser, JSONParser]
    throttle_scope = "write"

    def post(self, request, ref):
        claim = my_claim(request, ref)
        if claim.state not in claims.ACTIVE:
            raise Conflict("This dispute is closed.")
        if claim.evidence.filter(uploader=request.user).count() >= 10:
            raise Conflict("You can add up to 10 pieces of evidence.")
        form = EvidenceInput(data=request.data)
        form.is_valid(raise_exception=True)
        upload = form.validated_data.get("file")
        item = Evidence(id=uuid.uuid4(), claim=claim, uploader=request.user,
                        note=form.validated_data["note"], url=form.validated_data["url"])
        if upload:
            if upload.size > settings.EVIDENCE_MAX_BYTES:
                raise serializers.ValidationError({"file": "That file is over 10 MB."})
            item.mime, item.file_name = evidence_type(upload), upload.name[-120:]
            item.path.parent.mkdir(parents=True, exist_ok=True)
            with open(item.path, "wb") as out:
                for piece in upload.chunks():
                    out.write(piece)
        item.save()
        audit(request.user, "evidence.added", claim.ref)
        return Response(claim_info(claim, request.user), status=201)


class EvidenceFileView(APIView):
    def get(self, request, pk):
        item = get_object_or_404(Evidence.objects.exclude(file_name=""), pk=pk)
        if item.uploader != request.user:
            if not IsReviewer().has_permission(request, self):
                raise Forbidden(IsReviewer.message)
            if request.user.pk in (item.claim.claimant_id, item.claim.respondent_id):
                raise Http404
            audit(request.user, "evidence.opened", item.claim.ref, evidence=str(item.id))
        return serve(request, item.path, item.mime, download_name=item.file_name)


# --- review area -------------------------------------------------------------


class StaffUnlockView(APIView):
    throttle_scope = "auth"

    def post(self, request):
        if not request.user.is_reviewer:
            raise Http404
        if not request.user.check_password(str(request.data.get("password", ""))):
            raise serializers.ValidationError({"password": "That password is not right."})
        request.session["staff_until"] = time.time() + settings.STAFF_UNLOCK_SECONDS
        audit(request.user, "staff.unlocked", f"user:{request.user.pk}")
        return Response({"ok": True})


class StaffQueueView(APIView):
    permission_classes = [IsReviewer]

    def get(self, request):
        cases = Claim.objects.exclude(Q(claimant=request.user) | Q(respondent=request.user)).select_related(
            "asset", "claimant", "respondent")
        if request.query_params.get("done"):
            cases = cases.exclude(state__in=claims.ACTIVE)
        else:
            cases = cases.filter(state__in=claims.ACTIVE).order_by("created_at")
        # Legal notices come first because they are time-critical.
        rows = sorted(cases[:200], key=lambda c: c.kind != Claim.Kind.LEGAL_NOTICE)
        reports = Report.objects.filter(resolved_at=None).select_related("post__author", "reporter").order_by("created_at")
        return Response({
            "claims": [{**claim_brief(c, request.user), "claimant": person(c.claimant),
                        "respondent": person(c.respondent)} for c in rows],
            "reports": [{"id": r.id, "reason": r.reason, "note": r.note, "created_at": r.created_at,
                         "post": post_info(r.post, request.user)} for r in reports[:100]],
        })


def staff_claim(request, ref):
    claim = get_object_or_404(Claim, ref=ref.upper())
    if request.user.pk in (claim.claimant_id, claim.respondent_id):
        raise Http404
    return claim


class StaffClaimView(APIView):
    permission_classes = [IsReviewer]

    def get(self, request, ref):
        return Response(claim_info(staff_claim(request, ref), request.user, reviewing=True))


class DecisionInput(serializers.Serializer):
    outcome = serializers.ChoiceField(Claim.Outcome.choices)
    reasoning = serializers.CharField(max_length=3000, min_length=20)
    bad_faith = serializers.BooleanField(default=False)
    evidence_reviewed = serializers.BooleanField(default=False)


class StaffActionView(APIView):
    permission_classes = [IsReviewer]

    def post(self, request, ref, action):
        claim = staff_claim(request, ref)
        if action == "hide":
            claim = claims.hide_now(request.user, claim)
        else:
            form = DecisionInput(data=request.data)
            form.is_valid(raise_exception=True)
            claim = claims.decide(request.user, claim, **form.validated_data)
        return Response(claim_info(claim, request.user, reviewing=True))


class StaffReportView(APIView):
    permission_classes = [IsReviewer]

    @transaction.atomic
    def post(self, request, pk):
        report = get_object_or_404(Report.objects.select_for_update(), pk=pk, resolved_at=None)
        if request.user in (report.post.author, report.reporter):
            raise Forbidden("You are part of this report, so someone else has to handle it.")
        hide = bool(request.data.get("hide"))
        if hide:
            now = timezone.now()
            Post.objects.filter(pk=report.post_id).update(hidden_at=now)
            if report.post.asset:
                Asset.objects.filter(pk=report.post.asset_id).update(hidden_at=now)
            notify(report.post.author, "rights", "One of your posts was hidden after a safety review", "/terms")
        Report.objects.filter(post=report.post, resolved_at=None).update(
            resolved_at=timezone.now(), resolved_by=request.user)
        audit(request.user, "report.hidden" if hide else "report.dismissed", f"post:{report.post_id}")
        return Response({"ok": True})
