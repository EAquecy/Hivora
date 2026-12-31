from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower

RESERVED_HANDLES = {"admin", "support", "staff", "moderator", "official", "help", "deleted", "hivora"}
handle_validator = RegexValidator(r"^[a-z0-9_]{3,30}\Z", "Use 3 to 30 lowercase letters, numbers or underscores.")


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **fields):
        user = self.model(email=self.normalize_email(email).lower(), **fields)
        user.set_password(password)
        user.save()
        return user


class User(AbstractBaseUser):
    email = models.EmailField(unique=True)
    # Google's permanent number for the person. Their Google email can change, this does not.
    google_sub = models.CharField(max_length=255, null=True, unique=True)  # noqa: DJ001 (empty must not clash)
    handle = models.CharField(max_length=30, unique=True, validators=[handle_validator])
    display_name = models.CharField(max_length=60)
    bio = models.CharField(max_length=200, blank=True)
    date_of_birth = models.DateField(null=True)
    terms_accepted_at = models.DateTimeField(null=True)
    email_verified_at = models.DateTimeField(null=True)
    is_reviewer = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    # Deleting an account wipes the person and keeps this empty row, so credit chains stay whole.
    deleted_at = models.DateTimeField(null=True)

    objects = UserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["handle", "display_name"]

    class Meta:
        constraints = [models.UniqueConstraint(Lower("email"), name="user_email_ci")]

    def blocked_ids(self):
        """Everyone this person blocked, and everyone who blocked them."""
        pairs = Block.objects.filter(Q(blocker=self) | Q(blocked=self)).values_list("blocker_id", "blocked_id")
        return {pk for pair in pairs for pk in pair if pk != self.pk}

    def has_block_with(self, other):
        return Block.objects.filter(Q(blocker=self, blocked=other) | Q(blocker=other, blocked=self)).exists()


class Follow(models.Model):
    follower = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="following")
    followed = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="followers")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["follower", "followed"], name="follow_once"),
            models.CheckConstraint(condition=~Q(follower=F("followed")), name="follow_not_self"),
        ]


class Block(models.Model):
    blocker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocks")
    blocked = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocked_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["blocker", "blocked"], name="block_once"),
            models.CheckConstraint(condition=~Q(blocker=F("blocked")), name="block_not_self"),
        ]
