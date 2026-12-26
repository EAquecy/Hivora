"""Disputes: filing, answering, deciding and appealing."""
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from accounts.models import User
from content.models import Asset, Post, random_code
from core.api import Conflict, Forbidden
from core.services import audit, notify

from . import licensing
from .models import Answer, Claim, LicenceRequest, LineageEdge, PermissionRecord, Purpose

ACTIVE = (Claim.State.OPEN, Claim.State.APPEALED)
Kind, State, Outcome = Claim.Kind, Claim.State, Claim.Outcome


def settle_status(asset):
    """Work out the public label from the facts, so it cannot drift."""
    asset.refresh_from_db()
    if asset.claims.filter(kind=Kind.OWNERSHIP, state__in=ACTIVE).exists():
        status = Asset.ClaimStatus.DISPUTED
    elif asset.corrected_to_id:
        status = Asset.ClaimStatus.CORRECTED
    elif asset.evidence_reviewed:
        status = Asset.ClaimStatus.REVIEWED
    else:
        status = Asset.ClaimStatus.UNVERIFIED
    asset.claim_status = status
    asset.save(update_fields=["claim_status"])


def tell(claim, user, text):
    notify(user, "rights", text, f"/claims/{claim.ref}")


@transaction.atomic
def file_claim(user, *, kind, asset, post, source, statement):
    # Lock the account so the open-claim limit holds when requests arrive together.
    user = User.objects.select_for_update().get(pk=user.pk)
    if not user.email_verified_at:
        raise Forbidden("Confirm your email before you open a dispute.")
    if user.claims_made.filter(bad_faith=True).count() >= settings.BAD_FAITH_LIMIT:
        raise Forbidden("You can no longer open disputes, because earlier ones were found to be made in bad faith.")
    if user.claims_made.filter(state__in=ACTIVE).count() >= settings.MAX_OPEN_CLAIMS:
        raise Conflict(f"You already have {settings.MAX_OPEN_CLAIMS} open disputes. Wait for one to be decided.")

    if post and post.asset:
        asset = post.asset
    post = None if asset else post
    respondent = asset.rights_holder if asset else post.author

    if kind == Kind.OWNERSHIP and not asset:
        raise ValidationError("This post is not registered, so nobody claims it. Ask for credit instead.")
    if kind in (Kind.MISSING_CREDIT, Kind.WRONG_LINK) and not source:
        raise ValidationError({"source": "Give the Content ID of the original work."})
    if kind == Kind.MISSING_CREDIT:
        if source.rights_holder != user:
            raise Forbidden("Only the creator of the original can ask for this credit.")
        if asset and source.pk in {w.pk for w in licensing.chain(asset)}:
            raise Conflict("That work already credits this original.")
        if asset and asset.pk in {w.pk for w in licensing.chain(source)}:
            raise Conflict("Your work is recorded as made from that one, so it cannot also be its source.")
    if kind == Kind.WRONG_LINK:
        edge = asset and LineageEdge.objects.filter(source=source, derivative=asset).exclude(
            status=LineageEdge.Status.REMOVED).exists()
        if not edge:
            raise ValidationError({"source": "Those two works are not linked."})
        if user not in (source.rights_holder, asset.rights_holder):
            raise Forbidden("Only the creators of the two linked works can dispute the link.")
        if user == asset.rights_holder:
            respondent = source.rights_holder
    elif respondent == user:
        raise Conflict("You cannot open a dispute about your own work.")
    if Claim.objects.filter(claimant=user, kind=kind, asset=asset, post=post, state__in=ACTIVE).exists():
        raise Conflict("You already have an open dispute about this.")

    claim = Claim.objects.create(
        ref=f"CLM-{random_code(8)}", kind=kind, asset=asset, post=post, source=source, claimant=user,
        respondent=respondent, statement=statement,
        respond_by=timezone.now() + timedelta(days=settings.CLAIM_RESPONSE_DAYS),
    )
    audit(user, "claim.filed", claim.ref, kind=kind)
    if asset:
        settle_status(asset)
    tell(claim, respondent, f"Someone opened a dispute about “{subject(claim)}”. You can reply.")
    return claim


def subject(claim):
    return claim.asset.title if claim.asset else "your post"


def locked(claim):
    return Claim.objects.select_for_update().get(pk=claim.pk)


@transaction.atomic
def respond(user, claim, text):
    claim = locked(claim)
    if user != claim.respondent or claim.state != State.OPEN or claim.response:
        raise Conflict("This dispute is not waiting for your reply.")
    claim.response = text
    claim.save(update_fields=["response"])
    audit(user, "claim.answered", claim.ref)
    tell(claim, claim.claimant, f"There is a reply to your dispute {claim.ref}")
    return claim


@transaction.atomic
def withdraw(user, claim):
    claim = locked(claim)
    if user != claim.claimant or claim.state != State.OPEN:
        raise Conflict("This dispute can no longer be withdrawn.")
    claim.state = State.WITHDRAWN
    claim.save(update_fields=["state"])
    set_hidden(claim, False)
    if claim.asset:
        settle_status(claim.asset)
    audit(user, "claim.withdrawn", claim.ref)
    tell(claim, claim.respondent, f"The dispute {claim.ref} was withdrawn")
    return claim


def check_reviewer(reviewer, claim):
    if reviewer.pk in (claim.claimant_id, claim.respondent_id):
        raise Forbidden("You are part of this case, so someone else has to review it.")
    if claim.state == State.APPEALED and reviewer.pk == claim.decided_by_id:
        raise Forbidden("You made the first decision, so someone else has to hear the appeal.")
    if claim.state not in ACTIVE:
        raise Conflict("This case is not waiting for a decision.")


def set_hidden(claim, hidden):
    """Hide or restore the content of a legal notice."""
    if claim.kind != Kind.LEGAL_NOTICE:
        return
    if not hidden:
        others = Claim.objects.filter(
            kind=Kind.LEGAL_NOTICE, asset=claim.asset, post=claim.post, undo__hidden=True).exclude(pk=claim.pk)
        if others.exists():
            claim.undo = {}
            claim.save(update_fields=["undo"])
            return
    if not hidden and not claim.undo.get("hidden"):
        return
    when = timezone.now() if hidden else None
    if claim.asset:
        Asset.objects.filter(pk=claim.asset_id).update(hidden_at=when)
        Post.objects.filter(asset=claim.asset).update(hidden_at=when)
    else:
        Post.objects.filter(pk=claim.post_id).update(hidden_at=when)
    claim.undo = {"hidden": True} if hidden else {}
    claim.save(update_fields=["undo"])


@transaction.atomic
def hide_now(reviewer, claim):
    """The fast track: a valid legal notice hides content while the case is heard."""
    claim = locked(claim)
    check_reviewer(reviewer, claim)
    if claim.kind != Kind.LEGAL_NOTICE:
        raise Conflict("Content stays up during a credit dispute. Only a legal notice can hide it.")
    set_hidden(claim, True)
    audit(reviewer, "content.hidden", claim.ref)
    tell(claim, claim.respondent, f"“{subject(claim)}” is hidden while a legal notice is reviewed. You can reply.")
    return claim


@transaction.atomic
def decide(reviewer, claim, *, outcome, reasoning, bad_faith=False, evidence_reviewed=False):
    claim = locked(claim)
    check_reviewer(reviewer, claim)
    appeal = claim.state == State.APPEALED
    if not appeal and not claim.response and timezone.now() < claim.respond_by:
        raise Conflict("The other person still has time to reply.")
    if bad_faith and outcome != Outcome.REJECTED:
        raise ValidationError({"bad_faith": "Only a rejected dispute can be marked as bad faith."})

    before = claim.outcome
    if appeal:
        claim.appeal_outcome, claim.appeal_reasoning = outcome, reasoning
        claim.appeal_decided_by, claim.state = reviewer, State.CLOSED
    else:
        claim.outcome, claim.reasoning = outcome, reasoning
        claim.decided_by, claim.decided_at, claim.state = reviewer, timezone.now(), State.DECIDED
    claim.bad_faith = bad_faith
    claim.save()

    if outcome == Outcome.UPHELD and before != Outcome.UPHELD:
        apply(claim)
    elif outcome == Outcome.REJECTED:
        undo(claim)
        if evidence_reviewed and claim.kind == Kind.OWNERSHIP:
            Asset.objects.filter(pk=claim.asset_id).update(evidence_reviewed=True)
    if claim.asset:
        settle_status(claim.asset)
    audit(reviewer, "claim.appeal_decided" if appeal else "claim.decided", claim.ref, outcome=outcome)
    word = "appeal decision" if appeal else "decision"
    for party in (claim.claimant, claim.respondent):
        tell(claim, party, f"There is a {word} on dispute {claim.ref}")
    return claim


def dispute_records(records):
    """Give people who reused in good faith a fixed time to agree terms with the right person."""
    resolve_by = timezone.now() + timedelta(days=settings.DISPUTED_REUSE_DAYS)
    changed = []
    for record in records.select_related("derivative__creator", "derivative__corrected_to", "source"):
        record.state, record.resolve_by = PermissionRecord.State.SOURCE_DISPUTED, resolve_by
        record.save(update_fields=["state", "resolve_by"])
        changed.append(record.pk)
        notify(
            record.derivative.rights_holder, "rights",
            f"The credit for “{record.source.title}” changed after a review. "
            f"Agree terms with the creator by {resolve_by:%d %B %Y} to keep “{record.derivative.title}” up.",
            "/rights",
        )
    return changed


def apply(claim):
    if claim.kind == Kind.LEGAL_NOTICE:
        set_hidden(claim, True)
        return
    if claim.kind == Kind.OWNERSHIP:
        asset = claim.asset
        claim.undo = {"corrected_to": asset.corrected_to_id, "evidence_reviewed": asset.evidence_reviewed}
        asset.corrected_to = None if claim.claimant == asset.creator else claim.claimant
        asset.evidence_reviewed = False
        asset.save(update_fields=["corrected_to", "evidence_reviewed"])
        LicenceRequest.objects.filter(asset=asset, state=LicenceRequest.State.PENDING).update(
            state=LicenceRequest.State.DECLINED, answered_at=timezone.now(),
            reply="Closed because the credit for this work was corrected. Please ask the new creator.")
        records = asset.permissions_given.filter(state=PermissionRecord.State.ACTIVE).exclude(
            derivative__creator=claim.claimant)
        claim.undo["records"] = dispute_records(records)
    elif claim.kind == Kind.MISSING_CREDIT and claim.post:
        claim.undo = {"credited_source": claim.post.credited_source_id}
        Post.objects.filter(pk=claim.post_id).update(credited_source=claim.source)
    elif claim.kind == Kind.MISSING_CREDIT:
        licensing.link(claim.source, claim.asset, LineageEdge.Status.REVIEWED)
        licence = licensing.current_licence(claim.source)
        record, _ = PermissionRecord.objects.update_or_create(
            derivative=claim.asset, source=claim.source,
            defaults={"licence": licence, "grant": None, "purpose": Purpose.PERSONAL,
                      "state": PermissionRecord.State.ACTIVE, "resolve_by": None})
        if licensing.effective_terms(claim.source)["remix"] != Answer.YES:
            dispute_records(PermissionRecord.objects.filter(pk=record.pk))
        claim.undo = {"linked": True}
    elif claim.kind == Kind.WRONG_LINK:
        edge = LineageEdge.objects.get(source=claim.source, derivative=claim.asset)
        claim.undo = {"edge_status": edge.status}
        edge.status = LineageEdge.Status.REMOVED
        edge.save(update_fields=["status"])
        PermissionRecord.objects.filter(source=claim.source, derivative=claim.asset).update(
            state=PermissionRecord.State.ENDED)
    claim.save(update_fields=["undo"])


def undo(claim):
    """Reverse apply() when an appeal overturns the first decision."""
    if claim.kind == Kind.LEGAL_NOTICE:
        set_hidden(claim, False)
        return
    past, active = claim.undo, PermissionRecord.State.ACTIVE
    if not past:
        return
    if claim.kind == Kind.OWNERSHIP:
        Asset.objects.filter(pk=claim.asset_id).update(
            corrected_to=past["corrected_to"], evidence_reviewed=past["evidence_reviewed"])
        PermissionRecord.objects.filter(
            pk__in=past["records"], state=PermissionRecord.State.SOURCE_DISPUTED).update(state=active, resolve_by=None)
    elif claim.kind == Kind.MISSING_CREDIT and claim.post:
        Post.objects.filter(pk=claim.post_id).update(credited_source=past["credited_source"])
    elif claim.kind == Kind.MISSING_CREDIT:
        LineageEdge.objects.filter(source=claim.source, derivative=claim.asset).update(
            status=LineageEdge.Status.REMOVED)
        PermissionRecord.objects.filter(source=claim.source, derivative=claim.asset).update(
            state=PermissionRecord.State.ENDED, resolve_by=None)
    elif claim.kind == Kind.WRONG_LINK:
        licensing.link(claim.source, claim.asset, past["edge_status"])
        PermissionRecord.objects.filter(source=claim.source, derivative=claim.asset).update(state=active)
    claim.undo = {}
    claim.save(update_fields=["undo"])


@transaction.atomic
def appeal(user, claim, statement):
    claim = locked(claim)
    loser = claim.claimant if claim.outcome == Outcome.REJECTED else claim.respondent
    if claim.state != State.DECIDED or user != loser:
        raise Conflict("Only the person the decision went against can appeal, and only once.")
    if timezone.now() > claim.decided_at + timedelta(days=settings.APPEAL_DAYS):
        raise Conflict(f"Appeals close {settings.APPEAL_DAYS} days after a decision.")
    claim.state, claim.appellant, claim.appeal_statement = State.APPEALED, user, statement
    claim.save(update_fields=["state", "appellant", "appeal_statement"])
    if claim.asset:
        settle_status(claim.asset)
    audit(user, "claim.appealed", claim.ref)
    tell(claim, claim.respondent if user == claim.claimant else claim.claimant, f"Dispute {claim.ref} was appealed")
    return claim


@transaction.atomic
def expire_disputed_reuses(now=None):
    """Hide reuses whose time to agree terms has run out. Skips cases still under appeal."""
    due = PermissionRecord.objects.select_for_update(of=("self",)).filter(
        state=PermissionRecord.State.SOURCE_DISPUTED, resolve_by__lt=now or timezone.now()
    ).exclude(source__claims__state=State.APPEALED).exclude(derivative__claims__state=State.APPEALED)
    done = 0
    for record in due.select_related("derivative__creator", "derivative__corrected_to"):
        work = record.derivative
        record.state = PermissionRecord.State.ENDED
        record.save(update_fields=["state"])
        hidden = timezone.now()
        Asset.objects.filter(pk=work.pk).update(hidden_at=hidden)
        Post.objects.filter(asset=work).update(hidden_at=hidden)
        audit(None, "content.hidden", work.hcid, reason="terms not agreed in time")
        notify(work.rights_holder, "rights", f"“{work.title}” is hidden because terms were not agreed in time",
               f"/c/{work.hcid}")
        done += 1
    return done
