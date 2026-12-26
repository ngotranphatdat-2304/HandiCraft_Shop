"""Settings used only by the automated test suite."""
from .settings import *

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

SECRET_KEY = "handicraft-local-test-key-not-for-production"
TEST_RUNNER = "config.test_runner.HandicraftTestRunner"
# Faster password hashing is appropriate only for isolated tests.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Existing SQL tables are unmanaged; build them from current models in the runner,
# not from older migration definitions that may have different column options.
MIGRATION_MODULES = {
    "accounts": None,
    "catalog": None,
    "cart": None,
    "orders": None,
}
