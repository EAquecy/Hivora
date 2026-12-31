import secrets
from datetime import date

from django.conf import settings
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.contrib.sessions.models import Session
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from content.models import Comment, Like, Post
from content.storage import remove_media
from core.models import Notification
from core.services import audit

from .models import Block, Follow, User


class EmailTokenGenerator(PasswordResetTokenGenerator):
    key_salt = "accounts.verify-email"

    def _make_hash_value(self, user, timestamp):
        return f"{user.pk}{user.email}{user.email_verified_at}{timestamp}"


password_tokens = PasswordResetTokenGenerator()
email_tokens = EmailTokenGenerator()


def age_on(born, today):
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def old_enough(born):
    return age_on(born, timezone.now().date()) >= settings.MINIMUM_AGE and born > date(1900, 1, 1)


def _link(user, path, token):
    # The token sits after "#", so it never reaches server logs or other sites.
    return f"{settings.WEB_ORIGIN}/{path}#uid={urlsafe_base64_encode(force_bytes(user.pk))}&token={token}"


def user_from_uid(uid):
    try:
        return User.objects.filter(pk=force_str(urlsafe_base64_decode(uid)), is_active=True).first()
    except (ValueError, OverflowError):
        return None


def send_verification(user):
    send_mail(
        f"Confirm your email for {settings.BRAND_NAME}",
        f"Open this link to confirm your email and start posting:\n\n"
        f"{_link(user, 'verify', email_tokens.make_token(user))}\n",
        None,
        [user.email],
    )


def send_password_reset(user):
    send_mail(
        f"Reset your {settings.BRAND_NAME} password",
        f"Open this link to choose a new password. It works for two hours:\n\n"
        f"{_link(user, 'reset', password_tokens.make_token(user))}\n\n"
        "If you did not ask for this, ignore this email.\n",
        None,
        [user.email],
    )


def end_sessions(user):
    for session in Session.objects.filter(expire_date__gt=timezone.now()).iterator():
        if session.get_decoded().get("_auth_user_id") == str(user.pk):
            session.delete()


@transaction.atomic
def delete_account(user):
    """Remove the person. Registered works keep an entry that says "Deleted creator"."""
    now = timezone.now()
    for post in Post.objects.filter(author=user, deleted_at=None):
        post.text = ""
        post.deleted_at = now
        post.save(update_fields=["text", "deleted_at"])
    user.assets.filter(withdrawn_at=None).update(withdrawn_at=now)
    user.assets.update(others_work_note="", earlier_url="")
    for media in user.media.exclude(state="removed"):
        remove_media(media)
    Comment.objects.filter(author=user).delete()
    Like.objects.filter(user=user).delete()
    Follow.objects.filter(Q(follower=user) | Q(followed=user)).delete()
    Block.objects.filter(Q(blocker=user) | Q(blocked=user)).delete()
    Notification.objects.filter(Q(recipient=user) | Q(actor=user)).delete()

    suffix = secrets.token_hex(8)
    user.email = f"deleted-{suffix}@deleted.invalid"
    user.handle = f"deleted_{suffix}"
    user.display_name = "Deleted creator"
    user.bio = ""
    user.google_sub = None
    user.date_of_birth = user.email_verified_at = None
    user.is_active = user.is_reviewer = False
    user.deleted_at = now
    user.set_unusable_password()
    user.save()
    audit(user, "account.deleted", f"user:{user.pk}")
    transaction.on_commit(lambda: end_sessions(user))
