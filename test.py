"""Run the Accounts and Cart tests using an isolated test database."""
import os
import sys

if __name__ == "__main__":
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.test_settings"
    from django.core.management import execute_from_command_line

    execute_from_command_line(
        [sys.argv[0], "test", "apps.accounts.tests", "apps.cart.tests", *sys.argv[1:]]
    )

