"""Who may reuse what. Every rule about permission lives here.

A reuse needs a yes from everyone above it in the chain, not only from the person
whose work was picked up. A remixer can only license what they added.
"""
from rest_framework.exceptions import ValidationError

from core.api import Conflict

from .models import Answer, LicenceRequest, LicenceVersion, LineageEdge, PermissionRecord, Purpose

TERMS = ("remix", "commercial", "adverts")
RANK = {Answer.NO: 0, Answer.ASK: 1, Answer.YES: 2}
NEEDS = {
    Purpose.PERSONAL: ("remix",),
    Purpose.COMMERCIAL: ("remix", "commercial"),
    Purpose.ADVERT: ("remix", "commercial", "adverts"),
}


def current_licence(asset):
    return asset.licences.order_by("-number").first()


def chain(asset):
    """The work itself followed by every work it was made from."""
    found, queue = {asset.pk: asset}, [asset]
    while queue:
        edges = (
            LineageEdge.objects.filter(derivative=queue.pop(0))
            .exclude(status=LineageEdge.Status.REMOVED)
            .select_related("source__creator", "source__corrected_to")
        )
        for edge in edges:
            if edge.source_id not in found:
                found[edge.source_id] = edge.source
                queue.append(edge.source)
    return list(found.values())


def strictest(answers):
    return min(answers, key=RANK.__getitem__)


def effective_terms(asset):
    """What people can really do with a work once everyone above it is counted."""
    licences = [current_licence(work) for work in chain(asset)]
    return {term: strictest(getattr(lic, term) for lic in licences) for term in TERMS}


def check_reuse(user, asset, purpose):
    """List what each person in the chain says about this reuse."""
    items = []
    for work in chain(asset):
        licence = current_licence(work)
        holder = work.rights_holder
        request = None
        if holder == user:
            answer = "own"
        elif work.withdrawn_at or work.hidden_at:
            answer = Answer.NO
        else:
            answer = strictest(getattr(licence, term) for term in NEEDS[purpose])
            if answer == Answer.ASK:
                request = (
                    LicenceRequest.objects.filter(asset=work, requester=user, purpose=purpose, used_by=None, holder=holder)
                    .order_by("-created_at").first()
                )
        ok = answer in ("own", Answer.YES) or bool(request and request.state == LicenceRequest.State.APPROVED)
        items.append({"work": work, "licence": licence, "holder": holder, "answer": answer, "request": request, "ok": ok})
    return items


def record_reuse(user, source, derivative, purpose):
    """Link a new work to its source and store who permitted it. Call inside a transaction."""
    # Lock the chain so a licence change or a second publish cannot slip in between.
    works = type(source).objects.select_for_update().filter(pk__in=[work.pk for work in chain(source)])
    list(works.order_by("pk"))
    items = check_reuse(user, source, purpose)
    if not all(item["ok"] for item in items):
        raise Conflict("You need permission from everyone whose work is in this before you can publish it.")
    link(source, derivative, LineageEdge.Status.DECLARED)
    for item in items:
        grant = item["request"] if item["answer"] == Answer.ASK else None
        if grant:
            used = LicenceRequest.objects.filter(pk=grant.pk, used_by=None).update(used_by=derivative)
            if not used:
                raise Conflict("That permission has already been used for another work.")
        PermissionRecord.objects.create(
            derivative=derivative, source=item["work"], licence=item["licence"], grant=grant, purpose=purpose
        )


def link(source, derivative, status):
    if derivative.pk in {work.pk for work in chain(source)}:
        raise Conflict("That link would make a work its own source.")
    edge, created = LineageEdge.objects.get_or_create(
        source=source, derivative=derivative, defaults={"status": status}
    )
    if not created:
        edge.status = status
        edge.save(update_fields=["status"])
    return edge


def save_licence(asset, terms):
    """Add a licence version. Earlier permissions keep the version they were given under."""
    if terms["remix"] == Answer.NO and (terms["commercial"] != Answer.NO or terms["adverts"] != Answer.NO):
        raise ValidationError({"remix": "If nobody may reuse this, commercial use and adverts must be no as well."})
    if RANK[terms["adverts"]] > RANK[terms["commercial"]]:
        raise ValidationError({"adverts": "Adverts are commercial use, so this cannot be looser than commercial use."})
    for work in chain(asset)[1:]:
        above = current_licence(work)
        for term in TERMS:
            if RANK[terms[term]] > RANK[getattr(above, term)]:
                raise ValidationError({
                    term: f"This cannot be looser than the terms of “{work.title}”, which your work is built on."
                })
    last = current_licence(asset)
    return LicenceVersion.objects.create(asset=asset, number=last.number + 1 if last else 1, **terms)
