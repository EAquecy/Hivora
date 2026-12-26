import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from content.models import Asset, Post
from core.models import AppendOnly


class Answer(models.TextChoices):
    NO = "no"
    ASK = "ask"
    YES = "yes"


class Purpose(models.TextChoices):
    PERSONAL = "personal"
    COMMERCIAL = "commercial"
    ADVERT = "advert"


class LicenceVersion(AppendOnly):
    """The creator's answers. Credit is always required, so it is not a question."""

    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="licences")
    number = models.PositiveIntegerField()
    remix = models.CharField(max_length=3, choices=Answer)
    commercial = models.CharField(max_length=3, choices=Answer)
    adverts = models.CharField(max_length=3, choices=Answer)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["number"]
        constraints = [models.UniqueConstraint(fields=["asset", "number"], name="licence_version_once")]


class LineageEdge(models.Model):
    """`derivative` was made from `source`."""

    class Status(models.TextChoices):
        DECLARED = "declared"
        REVIEWED = "reviewed"
        REMOVED = "removed"

    source = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="derivative_edges")
    derivative = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="source_edges")
    status = models.CharField(max_length=10, choices=Status, default=Status.DECLARED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["source", "derivative"], name="lineage_once"),
            models.CheckConstraint(condition=~Q(source=F("derivative")), name="lineage_not_self"),
        ]


class LicenceRequest(models.Model):
    """One request to one rights holder. An approval covers one published reuse."""

    class State(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        DECLINED = "declined"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="requests")
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="licence_requests")
    # Who has to answer, fixed at the time of asking.
    holder = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requests_received")
    licence = models.ForeignKey(LicenceVersion, on_delete=models.PROTECT, related_name="+")
    purpose = models.CharField(max_length=10, choices=Purpose)
    message = models.CharField(max_length=1000)
    state = models.CharField(max_length=10, choices=State, default=State.PENDING)
    reply = models.CharField(max_length=1000, blank=True)
    used_by = models.ForeignKey(Asset, null=True, on_delete=models.PROTECT, related_name="grants_used")
    created_at = models.DateTimeField(auto_now_add=True)
    answered_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["asset", "requester", "purpose"], condition=Q(state="pending"), name="one_pending_request"
            )
        ]


class PermissionRecord(models.Model):
    """Why a reuse was allowed: one row for every work above it in the chain."""

    class State(models.TextChoices):
        ACTIVE = "active"
        SOURCE_DISPUTED = "source_disputed"
        ENDED = "ended"

    derivative = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="permissions")
    source = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="permissions_given")
    licence = models.ForeignKey(LicenceVersion, on_delete=models.PROTECT, related_name="+")
    grant = models.ForeignKey(LicenceRequest, null=True, on_delete=models.PROTECT, related_name="+")
    purpose = models.CharField(max_length=10, choices=Purpose)
    state = models.CharField(max_length=15, choices=State, default=State.ACTIVE)
    resolve_by = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["derivative", "source"], name="permission_once")]


class Claim(models.Model):
    class Kind(models.TextChoices):
        OWNERSHIP = "ownership"
        MISSING_CREDIT = "missing_credit"
        WRONG_LINK = "wrong_link"
        LEGAL_NOTICE = "legal_notice"

    class State(models.TextChoices):
        OPEN = "open"
        DECIDED = "decided"
        APPEALED = "appealed"
        CLOSED = "closed"
        WITHDRAWN = "withdrawn"

    class Outcome(models.TextChoices):
        UPHELD = "upheld"
        REJECTED = "rejected"

    ref = models.CharField(max_length=20, unique=True)
    kind = models.CharField(max_length=15, choices=Kind)
    # The work or post complained about.
    asset = models.ForeignKey(Asset, null=True, on_delete=models.PROTECT, related_name="claims")
    post = models.ForeignKey(Post, null=True, on_delete=models.PROTECT, related_name="claims")
    # The source to credit, or the source of the link that is wrong.
    source = models.ForeignKey(Asset, null=True, on_delete=models.PROTECT, related_name="+")
    claimant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="claims_made")
    respondent = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="claims_received")
    statement = models.CharField(max_length=3000)
    response = models.CharField(max_length=3000, blank=True)
    respond_by = models.DateTimeField()
    state = models.CharField(max_length=10, choices=State, default=State.OPEN)
    outcome = models.CharField(max_length=10, choices=Outcome, blank=True)
    reasoning = models.CharField(max_length=3000, blank=True)
    # What the decision changed, so an appeal can put it back exactly.
    undo = models.JSONField(default=dict)
    bad_faith = models.BooleanField(default=False)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+")
    decided_at = models.DateTimeField(null=True)
    appellant = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+")
    appeal_statement = models.CharField(max_length=3000, blank=True)
    appeal_outcome = models.CharField(max_length=10, choices=Outcome, blank=True)
    appeal_reasoning = models.CharField(max_length=3000, blank=True)
    appeal_decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(asset__isnull=False) | Q(post__isnull=False), name="claim_has_target")
        ]


class Evidence(models.Model):
    """Private. The person who added it and reviewers can open it, nobody else."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    claim = models.ForeignKey(Claim, on_delete=models.PROTECT, related_name="evidence")
    uploader = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    note = models.CharField(max_length=500)
    url = models.URLField(max_length=500, blank=True)
    file_name = models.CharField(max_length=120, blank=True)
    mime = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def path(self):
        return settings.MEDIA_ROOT / "evidence" / str(self.id)


class ReportedUse(models.Model):
    """A link outside the platform, reported by a creator. Nothing is fetched or scanned."""

    class State(models.TextChoices):
        UNCREDITED = "uncredited"
        CREDITED = "credited"
        RESOLVED = "resolved"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="reported_uses")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    url = models.URLField(max_length=500)
    note = models.CharField(max_length=500, blank=True)
    state = models.CharField(max_length=10, choices=State, default=State.UNCREDITED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
