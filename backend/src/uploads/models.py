"""The media file table: one row per stored upload."""

from django.core.files.base import ContentFile
from django.db import models

from accounts.models import User

from .storage import MAX_BYTES_PER_OWNER, MAX_FILES_PER_OWNER, media_upload_path


class MediaFile(models.Model):
    """One stored image, owned by the account that uploaded it.

    An upload has to be able to happen before the thing the file belongs to
    exists: a seller picks photos while composing a listing that has no
    ``listing_id`` yet, and an avatar has no listing at all. This table is the
    durable handle those later writes point at, which is why ``ListingImage``
    cannot play the part itself; it stays a join row that orders images within
    one listing.
    """

    file_id = models.BigAutoField(primary_key=True)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="media_files")
    file = models.ImageField(upload_to=media_upload_path, max_length=255)
    original_name = models.CharField(max_length=255, blank=True)
    content_type = models.CharField(max_length=100)
    byte_size = models.PositiveIntegerField()
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    checksum = models.CharField(max_length=64, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-file_id"]
        constraints = [
            # Re-picking the same photo returns the first row instead of
            # doubling the disk usage.
            models.UniqueConstraint(fields=["owner", "checksum"], name="unique_upload_per_owner_checksum")
        ]

    def __str__(self):
        return self.original_name or self.file.name

    def delete(self, *args, **kwargs):
        """Remove the row and the bytes together.

        Django leaves the stored file behind on delete, which over a semester of
        editing would fill the media directory with unreachable blobs.
        """

        stored = self.file
        result = super().delete(*args, **kwargs)
        stored.delete(save=False)
        return result

    def is_referenced(self):
        """True when a listing image or a profile avatar still points here."""

        return self.listing_images.exists() or self.avatar_profiles.exists()

    @classmethod
    def existing_for(cls, owner, checksum):
        """The owner's earlier row holding the same bytes, if there is one."""

        return cls.objects.filter(owner=owner, checksum=checksum).first()

    @classmethod
    def store_normalised(cls, owner, normalised, original_name=""):
        """Persist an already validated image and return the row.

        The bytes are written with ``save=False`` so the row is inserted once,
        after the generated file name is known.
        """

        instance = cls(
            owner=owner,
            original_name=(original_name or "")[:255],
            content_type=normalised.content_type,
            byte_size=normalised.byte_size,
            width=normalised.width,
            height=normalised.height,
            checksum=normalised.checksum,
        )
        instance.file.save("upload", ContentFile(normalised.content), save=False)
        instance.save()
        return instance

    @classmethod
    def quota_error(cls, owner):
        """Message describing the exceeded per-account cap, or ``None``."""

        totals = cls.objects.filter(owner=owner).aggregate(files=models.Count("file_id"), bytes=models.Sum("byte_size"))
        if (totals["files"] or 0) >= MAX_FILES_PER_OWNER:
            return f"You have reached the limit of {MAX_FILES_PER_OWNER} uploaded images."
        if (totals["bytes"] or 0) >= MAX_BYTES_PER_OWNER:
            return f"You have reached the upload storage limit of {MAX_BYTES_PER_OWNER // (1024 * 1024)} MB."
        return None
