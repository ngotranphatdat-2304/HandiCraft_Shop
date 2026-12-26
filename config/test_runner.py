"""Create the tables whose models are unmanaged in the real project."""
from django.db import connection
from django.test.runner import DiscoverRunner


class HandicraftTestRunner(DiscoverRunner):

    def setup_databases(self, **kwargs):
        # Never run this schema setup against the project's MySQL database.
        if connection.vendor != "sqlite" or connection.settings_dict["NAME"] != ":memory:":
            raise RuntimeError("Handicraft tests require an in-memory SQLite database.")

        old_config = super().setup_databases(**kwargs)

        from apps.accounts.models import User
        from apps.catalog.models import Category, Product, StockItem
        from apps.cart.models import Cart, CartItem
        from apps.orders.models import Order, OrderItem

        tables = connection.introspection.table_names()

        with connection.schema_editor() as editor:
            for model in (
                User,
                Category,
                Product,
                StockItem,
                Cart,
                CartItem,
                Order,
                OrderItem,
            ):
                if model._meta.db_table not in tables:
                    editor.create_model(model)

        return old_config
