"""Run automated tests using an isolated in-memory SQLite database."""
import os
import sys

DEFAULT_TESTS = [
    "apps.accounts.tests",
    "apps.catalog.tests",
    "apps.cart.tests",
    "apps.orders.tests",
]

if __name__ == "__main__":
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.test_settings"
    from django.core.management import execute_from_command_line

    args = sys.argv[1:]
    flags_with_values = {"-v", "--verbosity", "--tag", "--exclude-tag", "--buffer", "--timing", "--pattern", "-p", "--top-level-directory", "-t", "--parallel", "--testrunner"}
    has_explicit_labels = False
    skip_next = False
    for arg in args:
        if skip_next:
            skip_next = False
            continue
        if arg in flags_with_values:
            skip_next = True
            continue
        if not arg.startswith("-"):
            has_explicit_labels = True
            break
    test_args = args if has_explicit_labels else [*DEFAULT_TESTS, *args]

    execute_from_command_line([sys.argv[0], "test", *test_args])
