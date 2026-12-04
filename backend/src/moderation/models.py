from django.conf import settings
from django.db import models


class ModerationEvent(models.Model):
    """Append-only API history; snapshots survive content deletion."""

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    target_type = models.CharField(max_length=10, choices=[("listing", "Listing"), ("comment", "Comment")])
    target_id = models.PositiveBigIntegerField()
    target_label = models.CharField(max_length=200)
    action = models.CharField(max_length=10, choices=[("hide", "Hide"), ("restore", "Restore")])
    reason = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        permissions = [("moderate_content", "Moderate marketplace listings and comments")]
