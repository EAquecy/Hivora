from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from core.services import audit


class Command(BaseCommand):
    help = "Let an account review disputes. Appeals need a second reviewer."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("--remove", action="store_true")

    def handle(self, email, remove, **options):
        user = User.objects.filter(email=email.lower(), is_active=True).first()
        if not user or not user.email_verified_at:
            raise CommandError("No account with that email has been confirmed.")
        user.is_reviewer = not remove
        user.save(update_fields=["is_reviewer"])
        audit(None, "reviewer.removed" if remove else "reviewer.added", f"user:{user.pk}")
        self.stdout.write(f"{user.handle}: reviewer={user.is_reviewer}")
