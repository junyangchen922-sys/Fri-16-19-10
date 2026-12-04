"""Settings for the automated test suites.

The project targets PostgreSQL, so everything is inherited from
``config.settings``.  Exporting ``TEST_DATABASE_ENGINE=sqlite`` swaps in an
in-memory SQLite database so the same suites can also be executed on a machine
without a local PostgreSQL server.
"""

import os

from .settings import *  # noqa: F401,F403

if os.getenv("TEST_DATABASE_ENGINE", "postgresql").lower() == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": ":memory:",
            "TEST": {"NAME": ":memory:"},
        }
    }
else:
    DATABASES["default"]["TEST"] = {"NAME": os.getenv("TEST_POSTGRES_DB", "test_secondhand")}  # noqa: F405

# Fast but still exercises the real hash/verify pipeline.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
DEBUG = False
