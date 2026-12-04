from django.contrib import admin

from .models import MediaFile


@admin.register(MediaFile)
class MediaFileAdmin(admin.ModelAdmin):
    list_display = ["file_id", "owner", "original_name", "content_type", "byte_size", "created_at"]
    list_filter = ["content_type"]
    search_fields = ["original_name", "checksum", "owner__username"]
    readonly_fields = ["checksum", "byte_size", "width", "height", "created_at"]
