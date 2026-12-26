import secrets
import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

# No I, L, O or U, so an ID survives being read out or copied by hand.
ID_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def random_code(length=10):
    return "".join(secrets.choice(ID_ALPHABET) for _ in range(length))


class MediaFile(models.Model):
    class Kind(models.TextChoices):
        IMAGE = "image"
        AUDIO = "audio"
        VIDEO = "video"

    class State(models.TextChoices):
        UPLOADING = "uploading"
        READY = "ready"
        REJECTED = "rejected"
        REMOVED = "removed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="media")
    kind = models.CharField(max_length=5, choices=Kind)
    state = models.CharField(max_length=10, choices=State, default=State.UPLOADING)
    size = models.PositiveBigIntegerField()
    received = models.PositiveBigIntegerField(default=0)
    parts = models.JSONField(default=list)  # where each piece starts
    # Checksum of the exact bytes the creator uploaded.
    sha256 = models.CharField(max_length=64, blank=True, db_index=True)
    # What viewers get: re-encoded or re-wrapped, without location or device metadata.
    mime = models.CharField(max_length=40, blank=True)
    duration = models.FloatField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def folder(self):
        return f"uploads/{self.id}"

    def part_key(self, offset):
        """The original is kept in the pieces it arrived in, named by where each one starts."""
        return f"{self.folder}/{offset:012d}"

    @property
    def public_key(self):
        return f"{self.folder}/public"


class Asset(models.Model):
    """A registered work: the record behind a public passport."""

    class ClaimStatus(models.TextChoices):
        UNVERIFIED = "unverified"
        REVIEWED = "reviewed"
        DISPUTED = "disputed"
        CORRECTED = "corrected"

    hcid = models.CharField(max_length=40, unique=True)
    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="assets")
    # Set when a review finds that someone else made the work.
    corrected_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="corrected_assets"
    )
    title = models.CharField(max_length=120)
    kind = models.CharField(max_length=5, choices=MediaFile.Kind)
    claim_status = models.CharField(max_length=12, choices=ClaimStatus, default=ClaimStatus.UNVERIFIED)
    evidence_reviewed = models.BooleanField(default=False)
    includes_others_work = models.BooleanField()
    others_work_note = models.CharField(max_length=500, blank=True)
    earlier_url = models.URLField(max_length=500, blank=True)
    earlier_date = models.DateField(null=True)
    withdrawn_at = models.DateTimeField(null=True)
    hidden_at = models.DateTimeField(null=True)
    registered_at = models.DateTimeField(auto_now_add=True)

    @property
    def rights_holder(self):
        return self.corrected_to or self.creator

    @property
    def media(self):
        return self.versions.order_by("-number").first().media

    @staticmethod
    def new_hcid(kind):
        code = {"image": "IMG", "audio": "AUD", "video": "VID"}[kind]
        return f"{settings.CONTENT_ID_PREFIX}-{code}-{random_code()}"


class AssetVersion(models.Model):
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="versions")
    number = models.PositiveIntegerField(default=1)
    media = models.OneToOneField(MediaFile, on_delete=models.PROTECT, related_name="asset_version")
    sha256 = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["asset", "number"], name="asset_version_once"),
            # Two people cannot both register the exact same file.
            models.UniqueConstraint(fields=["sha256"], name="registered_file_once"),
        ]


class PostQuerySet(models.QuerySet):
    def visible_to(self, user):
        live = self.filter(deleted_at=None, hidden_at=None, author__deleted_at=None)
        if not user.is_authenticated:
            return live.filter(visibility=Post.Visibility.PUBLIC)
        return live.filter(
            Q(visibility=Post.Visibility.PUBLIC) | Q(author=user) | Q(author__followers__follower=user)
        ).exclude(author__in=user.blocked_ids()).distinct()


class Post(models.Model):
    class Visibility(models.TextChoices):
        PUBLIC = "public"
        FOLLOWERS = "followers"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="posts")
    text = models.CharField(max_length=2000, blank=True)
    media = models.ForeignKey(MediaFile, null=True, on_delete=models.PROTECT, related_name="posts")
    asset = models.ForeignKey(Asset, null=True, on_delete=models.PROTECT, related_name="posts")
    # Credit added by a review to a post that was never registered.
    credited_source = models.ForeignKey(Asset, null=True, on_delete=models.PROTECT, related_name="credited_posts")
    visibility = models.CharField(max_length=10, choices=Visibility, default=Visibility.PUBLIC)
    hidden_at = models.DateTimeField(null=True)
    deleted_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = PostQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["-created_at", "-id"])]


class Like(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="likes")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["post", "user"], name="like_once")]


class Comment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    text = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class Report(models.Model):
    """A safety report about a post. Disputes about credit are rights.Claim."""

    class Reason(models.TextChoices):
        ABUSE = "abuse"
        SEXUAL = "sexual"
        CHILD_SAFETY = "child_safety"
        VIOLENCE = "violence"
        SPAM = "spam"
        OTHER = "other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    reason = models.CharField(max_length=15, choices=Reason)
    note = models.CharField(max_length=500, blank=True)
    resolved_at = models.DateTimeField(null=True)
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["post", "reporter"], name="report_once")]
