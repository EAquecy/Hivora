from django.core.management.base import BaseCommand

from rights.claims import expire_disputed_reuses


class Command(BaseCommand):
    help = "Hide reuses whose time to agree terms has run out. Run this once a day."

    def handle(self, *args, **options):
        self.stdout.write(f"Hidden: {expire_disputed_reuses()}")
