from django.db import transaction
from rest_framework.exceptions import ValidationError

from core.api import Conflict, Forbidden
from core.services import audit, notify
from rights import licensing

from .models import Asset, AssetVersion, MediaFile, Post


def existing_original(media):
    """A registered work with exactly the same bytes, if there is one."""
    if not media or not media.sha256:
        return None
    version = AssetVersion.objects.filter(sha256=media.sha256).select_related("asset").first()
    return version.asset if version else None


@transaction.atomic
def publish(user, *, text, media, visibility, registration, source, purpose):
    if not user.email_verified_at:
        raise Forbidden("Confirm your email before you post. We sent you a link.")
    if not text and not media:
        raise ValidationError({"text": "Write something or add a file."})
    if source and not registration:
        raise ValidationError({"registration": "A reuse gets its own passport, so the credit stays attached."})
    if source and user.has_block_with(source.rights_holder):
        raise Forbidden("You cannot reuse this work.")
    if media and Post.objects.filter(media=media).exists():
        raise Conflict("That file is already in one of your posts.")

    copy_of = existing_original(media)
    asset = register(user, media, registration, source, purpose, copy_of) if registration else None
    post = Post.objects.create(author=user, text=text, media=media, asset=asset, visibility=visibility)
    if copy_of and not asset and copy_of.rights_holder != user and visibility == Post.Visibility.PUBLIC:
        notify(copy_of.rights_holder, "rights", f"A post contains an exact copy of “{copy_of.title}”", f"/p/{post.id}", user)
    return post, copy_of


def register(user, media, data, source, purpose, copy_of):
    if not media:
        raise ValidationError({"media": "Add a photo, sound or video to register."})
    # Take a row lock so the same upload cannot be registered twice at once.
    media = MediaFile.objects.select_for_update().get(pk=media.pk)
    if copy_of:
        raise Conflict("This exact file is already registered.", existing=copy_of.hcid)
    asset = Asset.objects.create(
        hcid=Asset.new_hcid(media.kind),
        creator=user,
        kind=media.kind,
        title=data["title"],
        includes_others_work=data["includes_others_work"] or bool(source),
        others_work_note=data["others_work_note"],
        earlier_url=data["earlier_url"],
        earlier_date=data["earlier_date"],
    )
    AssetVersion.objects.create(asset=asset, media=media, sha256=media.sha256)
    if source:
        licensing.record_reuse(user, source, asset, purpose)
    licensing.save_licence(asset, data["terms"])
    audit(user, "asset.registered", asset.hcid, sha256=media.sha256, source=source.hcid if source else None,
          declaration="I made this, or have permission for everything in it.")
    if source:
        notify(source.rights_holder, "rights", f"{user.display_name} reused “{source.title}” and credited you",
               f"/c/{asset.hcid}", user)
    return asset
