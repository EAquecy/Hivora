"""How works and posts are described to the website."""
from accounts.views import person
from rights import licensing
from rights.models import LineageEdge, PermissionRecord

from .models import Post


def media_info(media):
    if not media or media.state != "ready":
        return None
    return {"id": media.id, "kind": media.kind, "duration": media.duration, "url": f"/api/v1/media/{media.id}"}


def asset_brief(asset):
    return {
        "hcid": asset.hcid,
        "title": asset.title,
        "kind": asset.kind,
        "creator": person(asset.rights_holder),
        "claim_status": asset.claim_status,
        "registered_at": asset.registered_at,
        "available": not (asset.withdrawn_at or asset.hidden_at),
    }


def with_reuse_count(asset):
    count = asset.derivative_edges.exclude(status=LineageEdge.Status.REMOVED).count()
    return {**asset_brief(asset), "reuses": count}


def sources(asset):
    edges = asset.source_edges.exclude(status=LineageEdge.Status.REMOVED).select_related(
        "source__creator", "source__corrected_to"
    )
    return [{**asset_brief(e.source), "link": e.status} for e in edges]


def passport(asset, viewer):
    licence = licensing.current_licence(asset)
    post = Post.objects.visible_to(viewer).filter(asset=asset).order_by("created_at").first()
    hidden = asset.hidden_at or asset.withdrawn_at
    return {
        **with_reuse_count(asset),
        "registered_by": person(asset.creator),
        "corrected": bool(asset.corrected_to_id),
        "withdrawn": bool(asset.withdrawn_at),
        "hidden": bool(asset.hidden_at),
        "includes_others_work": asset.includes_others_work,
        "others_work_note": asset.others_work_note,
        "earlier_url": asset.earlier_url,
        "earlier_date": asset.earlier_date,
        "sha256": asset.versions.order_by("-number").first().sha256,
        "licence": {
            "number": licence.number,
            "since": licence.created_at,
            "own": {t: getattr(licence, t) for t in licensing.TERMS},
            "effective": licensing.effective_terms(asset),
        },
        "sources": sources(asset),
        "source_disputed": asset.permissions.filter(state=PermissionRecord.State.SOURCE_DISPUTED).exists(),
        "media": media_info(asset.media) if post and not hidden else None,
        "post": post.id if post and not hidden else None,
        "is_mine": viewer.is_authenticated and asset.rights_holder == viewer,
    }


def post_info(post, viewer):
    signed_in = viewer.is_authenticated
    credit = None
    if post.asset:
        credit = {"passport": asset_brief(post.asset), "sources": sources(post.asset)}
    elif post.credited_source:
        credit = {"passport": None, "sources": [{**asset_brief(post.credited_source), "link": "reviewed"}]}
    return {
        "id": post.id,
        "author": person(post.author),
        "text": post.text,
        "media": media_info(post.media),
        "credit": credit,
        "visibility": post.visibility,
        "created_at": post.created_at,
        "likes": post.likes.count(),
        "liked": signed_in and post.likes.filter(user=viewer).exists(),
        "comments": post.comments.count(),
        "is_mine": signed_in and post.author == viewer,
    }
