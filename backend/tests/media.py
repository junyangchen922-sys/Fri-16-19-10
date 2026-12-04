"""Test-case support for the tests that write real bytes to storage."""

import shutil
import tempfile

from django.test import override_settings


class MediaRootMixin:
    """Point ``MEDIA_ROOT`` at a temporary directory for the whole test class.

    The upload path writes actual files, so without this every run would leave
    images inside ``backend/media`` and the assertions about what is on disk
    would depend on previous runs. The directory is created once per class and
    removed afterwards, which also keeps the working tree clean.
    """

    @classmethod
    def setUpClass(cls):
        cls._media_root = tempfile.mkdtemp(prefix="test-media-")
        cls._media_override = override_settings(MEDIA_ROOT=cls._media_root)
        cls._media_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._media_override.disable()
        shutil.rmtree(cls._media_root, ignore_errors=True)
