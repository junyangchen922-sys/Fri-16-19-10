"""Delete uploads nothing points at.

A browser tab abandoned midway through composing a listing leaves stored bytes
with no owner in the data model, and nothing else in the system ever collects
them. The age floor keeps the command from deleting a file that a seller
uploaded seconds ago and is about to attach.
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from uploads.models import MediaFile

DEFAULT_MIN_AGE_HOURS = 24


class Command(BaseCommand):
    help = "Delete uploaded images that no listing or profile references."

    def add_arguments(self, parser):
        parser.add_argument("--min-age-hours", type=int, default=DEFAULT_MIN_AGE_HOURS, help="Only consider files older than this. Default: 24.")
        parser.add_argument("--dry-run", action="store_true", help="Report what would be deleted without deleting it.")

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(hours=options["min_age_hours"])
        candidates = MediaFile.objects.filter(created_at__lt=cutoff, listing_images__isnull=True, avatar_profiles__isnull=True)
        deleted = 0
        freed = 0
        for media in candidates:
            freed += media.byte_size
            if not options["dry_run"]:
                media.delete()
            deleted += 1
        verb = "Would delete" if options["dry_run"] else "Deleted"
        self.stdout.write(self.style.SUCCESS(f"{verb} {deleted} orphan upload(s), {freed // 1024} KiB."))
