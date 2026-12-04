from django.core.validators import MinLengthValidator
from django.db import models
from accounts.models import User
from marketplace.models import Listing


class Comment(models.Model):
    comment_id = models.BigAutoField(primary_key=True)
    sender = models.ForeignKey(User, on_delete=models.PROTECT, related_name="comments")
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="comments")
    content = models.CharField(max_length=1000, validators=[MinLengthValidator(1)])
    moderation_hidden = models.BooleanField(default=False, db_index=True)
    moderation_reason = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "comment_id"]


class Favourite(models.Model):
    favourite_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="favourites")
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="favourited_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "listing"], name="unique_user_listing_favourite")]
