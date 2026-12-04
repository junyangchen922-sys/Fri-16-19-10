from django.db import transaction
from rest_framework import generics, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from config.exceptions import Conflict

from .models import MediaFile
from .serializers import MediaFileSerializer, UploadCreateSerializer


class UploadCreateView(APIView):
    """``POST /uploads``: store one image and return a handle for it.

    Multipart is enabled on this route alone; every other endpoint stays JSON so
    a stray form post cannot reach them.
    """

    parser_classes = [MultiPartParser, FormParser]

    @transaction.atomic
    def post(self, request):
        serializer = UploadCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        existing = serializer.existing()
        if existing is not None:
            # Same bytes from the same account: hand back the first row instead
            # of storing a second copy of the photo.
            return Response(MediaFileSerializer(existing, context={"request": request}).data)
        media = serializer.save()
        return Response(MediaFileSerializer(media, context={"request": request}).data, status=status.HTTP_201_CREATED)


class UploadDetailView(generics.DestroyAPIView):
    """``DELETE /uploads/{id}``, scoped to the owner.

    Somebody else's file answers 404 rather than 403, so the endpoint does not
    confirm that an id it will not serve exists.
    """

    serializer_class = MediaFileSerializer
    lookup_field = "file_id"

    def get_queryset(self):
        return MediaFile.objects.filter(owner=self.request.user)

    def perform_destroy(self, instance):
        if instance.is_referenced():
            # ``ListingImage.file`` is PROTECT, so the delete would fail anyway;
            # a 409 explains why instead of surfacing a database error.
            raise Conflict("This image is still used by a listing or profile.")
        instance.delete()
