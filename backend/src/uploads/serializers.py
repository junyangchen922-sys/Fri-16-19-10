"""Serialisers for the upload endpoints and the URL helper other apps reuse."""

from rest_framework import serializers

from .models import MediaFile
from .storage import ALLOWED_LABEL, ImageRejected, checksum_for, normalise_image


def absolute_media_url(file_field, request=None):
    """Public URL for a stored file, absolute whenever a request is available.

    The React client runs on a different port from the API, so a bare
    ``/media/...`` path would resolve against the dev server and 404. Falling
    back to the relative path keeps the helper usable outside a request, such as
    from a management command.
    """

    if not file_field:
        return ""
    url = file_field.url
    return request.build_absolute_uri(url) if request is not None else url


class MediaFileSerializer(serializers.ModelSerializer):
    """The upload response body, shared by create and the nested read paths."""

    url = serializers.SerializerMethodField()

    class Meta:
        model = MediaFile
        fields = ["file_id", "url", "width", "height", "byte_size", "content_type", "original_name", "created_at"]
        read_only_fields = ["file_id", "width", "height", "byte_size", "content_type", "original_name", "created_at"]

    def get_url(self, obj):
        return absolute_media_url(obj.file, self.context.get("request"))


class UploadCreateSerializer(serializers.Serializer):
    """``POST /uploads``.

    A plain ``FileField`` is used rather than DRF's ``ImageField`` because the
    format decision belongs to :mod:`uploads.storage`, which also re-encodes the
    bytes; running Pillow twice over the same upload would be wasted work.
    """

    file = serializers.FileField(write_only=True)

    def validate_file(self, value):
        raw = value.read()
        try:
            self.normalised = normalise_image(raw)
        except ImageRejected as exc:
            raise serializers.ValidationError(str(exc)) from exc
        # The quota is checked last: it costs a query, and a file that would be
        # rejected on its own merits should not need one.
        quota_error = MediaFile.quota_error(self.context["request"].user)
        if quota_error:
            raise serializers.ValidationError(quota_error)
        return value

    def existing(self):
        """The caller's earlier row with the same bytes, if there is one."""

        return MediaFile.existing_for(self.context["request"].user, self.normalised.checksum)

    def create(self, validated_data):
        return MediaFile.store_normalised(self.context["request"].user, self.normalised, validated_data["file"].name)


def resolve_owned_files(owner, file_ids):
    """Map the caller's file ids to rows, rejecting anything they do not own.

    A file belonging to another account is reported as an unknown id rather than
    as a permission error, so the response never confirms that someone else's
    upload exists.
    """

    owned = {media.file_id: media for media in MediaFile.objects.filter(owner=owner, file_id__in=file_ids)}
    missing = [file_id for file_id in file_ids if file_id not in owned]
    if missing:
        raise serializers.ValidationError(f"Unknown image file id: {', '.join(str(file_id) for file_id in missing)}.")
    return owned


__all__ = [
    "ALLOWED_LABEL",
    "MediaFileSerializer",
    "UploadCreateSerializer",
    "absolute_media_url",
    "checksum_for",
    "resolve_owned_files",
]
