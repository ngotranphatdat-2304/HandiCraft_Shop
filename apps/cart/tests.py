from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.catalog.models import Category, Product, StockItem
from .models import Cart, CartItem


User = get_user_model()


class CartTests(APITestCase):

    def setUp(self):
        self.customer = User.objects.create_user(
            email="a@example.com", full_name="Customer A", password="Qa!Cart_82"
        )
        self.other_customer = User.objects.create_user(
            email="b@example.com", full_name="Customer B", password="Qa!Cart_82"
        )
        self.admin = User.objects.create_admin(
            email="admin@example.com", full_name="Test Admin", password="Qa!Cart_82"
        )

        self.category = Category.objects.create(name="Test Category")

        self.product = Product.objects.create(
            category=self.category,
            name="Bamboo basket",
            price=150000,
            fulfillment_type=Product.FulfillmentType.IN_STOCK,
            is_active=True,
        )
        StockItem.objects.create(product=self.product, quantity_available=5)

        self.custom_product = Product.objects.create(
            category=self.category,
            name="Custom wooden box",
            price=80000,
            fulfillment_type=Product.FulfillmentType.CUSTOMIZE_FROM_STOCK,
            lead_time_days=3,
            is_active=True,
        )
        StockItem.objects.create(product=self.custom_product, quantity_available=5)

        self.client.force_authenticate(user=self.customer)

    def add_item(self, product=None, quantity=1, customization_text=None):
        if product is None:
            product = self.product

        return self.client.post(
            "/api/cart/items/",
            {
                "product_id": product.id,
                "quantity": quantity,
                "customization_text": customization_text,
            },
            format="json",
        )

    def item_url(self, item_id):
        return f"/api/cart/items/{item_id}/"

    def test_get_empty_cart(self):
        response = self.client.get("/api/cart/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["id"])
        self.assertEqual(response.data["items"], [])
        self.assertEqual(response.data["total_price"], 0)
        self.assertFalse(Cart.objects.filter(user=self.customer).exists())

    def test_add_item_and_get_cart(self):
        response = self.add_item(quantity=2)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["quantity"], 2)
        self.assertEqual(response.data["unit_price"], 150000)
        self.assertEqual(response.data["subtotal"], 300000)

        cart = self.client.get("/api/cart/")
        self.assertEqual(cart.status_code, status.HTTP_200_OK)
        self.assertEqual(len(cart.data["items"]), 1)
        self.assertEqual(cart.data["total_price"], 300000)
        self.assertEqual(StockItem.objects.get(product=self.product).quantity_available, 5)

    def test_mixed_cart_returns_exact_integer_vnd_totals(self):
        self.assertEqual(self.add_item(quantity=2).status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            self.add_item(
                product=self.custom_product, quantity=3, customization_text="Name A"
            ).status_code,
            status.HTTP_201_CREATED,
        )

        cart = self.client.get("/api/cart/")
        self.assertEqual(cart.status_code, status.HTTP_200_OK)
        self.assertEqual(len(cart.data["items"]), 2)
        self.assertEqual(cart.data["total_price"], 2 * 150000 + 3 * 80000)

        items_by_name = {item["product_name"]: item for item in cart.data["items"]}
        self.assertEqual(items_by_name["Bamboo basket"]["unit_price"], 150000)
        self.assertEqual(items_by_name["Bamboo basket"]["subtotal"], 300000)
        self.assertEqual(items_by_name["Custom wooden box"]["unit_price"], 80000)
        self.assertEqual(items_by_name["Custom wooden box"]["subtotal"], 240000)

    def test_add_same_product_increases_quantity(self):
        first = self.add_item(quantity=2)
        second = self.add_item(quantity=1)

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(first.data["id"], second.data["id"])
        self.assertEqual(second.data["quantity"], 3)
        self.assertEqual(CartItem.objects.count(), 1)

    def test_add_in_stock_customization_rules(self):
        rejected = self.add_item(
            product=self.product, quantity=1, customization_text="Engrave me"
        )
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)

        # Empty string and whitespace normalize to None and succeed
        empty_res = self.add_item(
            product=self.product, quantity=1, customization_text=""
        )
        self.assertEqual(empty_res.status_code, status.HTTP_201_CREATED)
        self.assertIsNone(empty_res.data["customization_text"])

        ws_res = self.add_item(
            product=self.product, quantity=1, customization_text="   "
        )
        self.assertEqual(ws_res.status_code, status.HTTP_200_OK)
        self.assertEqual(ws_res.data["id"], empty_res.data["id"])
        self.assertEqual(ws_res.data["quantity"], 2)

    def test_add_rejects_invalid_quantity_and_insufficient_stock(self):
        invalid = self.add_item(quantity=0)
        too_large = self.add_item(quantity=1000001)
        too_many = self.add_item(quantity=6)

        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(too_large.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(too_many.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Cart.objects.filter(user=self.customer).exists())

        self.assertEqual(self.add_item(quantity=4).status_code, status.HTTP_201_CREATED)
        response = self.add_item(quantity=2)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CartItem.objects.get().quantity, 4)

    def test_add_rejects_missing_inactive_or_unstocked_product(self):
        missing = self.client.post(
            "/api/cart/items/",
            {"product_id": 999999, "quantity": 1},
            format="json",
        )
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)

        inactive = Product.objects.create(
            category=self.category,
            name="Inactive Basket",
            price=100000,
            fulfillment_type=Product.FulfillmentType.IN_STOCK,
            is_active=False,
        )
        StockItem.objects.create(product=inactive, quantity_available=10)
        self.assertEqual(
            self.add_item(product=inactive).status_code, status.HTTP_400_BAD_REQUEST
        )

        unstocked = Product.objects.create(
            category=self.category,
            name="No Stock Record",
            price=100000,
            fulfillment_type=Product.FulfillmentType.IN_STOCK,
            is_active=True,
        )
        self.assertEqual(
            self.add_item(product=unstocked).status_code, status.HTTP_400_BAD_REQUEST
        )

    def test_customize_from_stock_requires_customization_and_checks_aggregated_stock(self):
        for bad_text in (None, "", "   "):
            res = self.add_item(product=self.custom_product, customization_text=bad_text)
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

        first = self.add_item(
            product=self.custom_product, quantity=2, customization_text="Name A"
        )
        second = self.add_item(
            product=self.custom_product, quantity=2, customization_text="Name B"
        )

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertNotEqual(first.data["id"], second.data["id"])
        self.assertEqual(CartItem.objects.count(), 2)

        # Adding same customization_text increments existing item (total = 5, at stock limit)
        same = self.add_item(
            product=self.custom_product, quantity=1, customization_text="Name A"
        )
        self.assertEqual(same.status_code, status.HTTP_200_OK)
        self.assertEqual(same.data["id"], first.data["id"])
        self.assertEqual(same.data["quantity"], 3)

        # Exceeding aggregated stock limit (3 + 2 + 1 = 6 > 5) is rejected
        overflow = self.add_item(
            product=self.custom_product, quantity=1, customization_text="Name C"
        )
        self.assertEqual(overflow.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CartItem.objects.count(), 2)

    def test_update_item_quantity(self):
        added = self.add_item(quantity=2)
        self.assertEqual(added.status_code, status.HTTP_201_CREATED)
        item_id = added.data["id"]

        updated = self.client.patch(
            self.item_url(item_id), {"quantity": 4}, format="json"
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["quantity"], 4)

        for bad_qty in (0, -1, 1000001, 6):
            rejected = self.client.patch(
                self.item_url(item_id), {"quantity": bad_qty}, format="json"
            )
            self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CartItem.objects.get(id=item_id).quantity, 4)

    def test_update_item_validation_edges(self):
        in_stock_item_id = self.add_item(quantity=1).data["id"]
        custom_a_id = self.add_item(
            product=self.custom_product, quantity=2, customization_text="Name A"
        ).data["id"]
        self.add_item(
            product=self.custom_product, quantity=2, customization_text="Name B"
        )

        # Empty payload rejected
        self.assertEqual(
            self.client.patch(self.item_url(in_stock_item_id), {}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        # Cannot set customization_text on IN_STOCK
        self.assertEqual(
            self.client.patch(
                self.item_url(in_stock_item_id),
                {"customization_text": "Invalid"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        # Cannot clear customization_text on CUSTOMIZE_FROM_STOCK
        self.assertEqual(
            self.client.patch(
                self.item_url(custom_a_id),
                {"customization_text": "   "},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        # Can update customization_text to a new unique value
        renamed = self.client.patch(
            self.item_url(custom_a_id),
            {"customization_text": "Name A Updated"},
            format="json",
        )
        self.assertEqual(renamed.status_code, status.HTTP_200_OK)
        self.assertEqual(renamed.data["customization_text"], "Name A Updated")

        # Aggregated stock limit across sibling items (4 + 2 = 6 > 5)
        self.assertEqual(
            self.client.patch(
                self.item_url(custom_a_id), {"quantity": 4}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Non-existent item returns 404
        self.assertEqual(
            self.client.patch(
                self.item_url(999999), {"quantity": 1}, format="json"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Updating item whose product became inactive fails with 400
        self.product.is_active = False
        self.product.save(update_fields=["is_active"])
        self.assertEqual(
            self.client.patch(
                self.item_url(in_stock_item_id), {"quantity": 2}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_update_customization_cannot_duplicate_another_item(self):
        first = self.add_item(product=self.custom_product, customization_text="Name A")
        second = self.add_item(product=self.custom_product, customization_text="Name B")
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)

        item_id = first.data["id"]
        response = self.client.patch(
            self.item_url(item_id), {"customization_text": "Name B"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CartItem.objects.get(id=item_id).customization_text, "Name A")

    def test_delete_item(self):
        added = self.add_item()
        self.assertEqual(added.status_code, status.HTTP_201_CREATED)
        item_id = added.data["id"]

        response = self.client.delete(self.item_url(item_id))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(CartItem.objects.filter(id=item_id).exists())
        self.assertTrue(Cart.objects.filter(user=self.customer).exists())

        response = self.client.delete(self.item_url(item_id))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_clear_cart_and_idempotent_empty_clear(self):
        # Clearing when no cart exists yet returns 204
        self.assertEqual(
            self.client.delete("/api/cart/items/").status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertEqual(self.add_item().status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            self.add_item(product=self.custom_product, customization_text="Name A").status_code,
            status.HTTP_201_CREATED,
        )

        self.client.force_authenticate(user=self.other_customer)
        other = self.add_item()
        self.assertEqual(other.status_code, status.HTTP_201_CREATED)

        self.client.force_authenticate(user=self.customer)
        response = self.client.delete("/api/cart/items/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(CartItem.objects.filter(cart__user=self.customer).exists())
        self.assertTrue(CartItem.objects.filter(cart__user=self.other_customer).exists())
        self.assertTrue(Cart.objects.filter(user=self.customer).exists())

        # Clearing again on an already empty cart returns 204
        self.assertEqual(
            self.client.delete("/api/cart/items/").status_code,
            status.HTTP_204_NO_CONTENT,
        )

    def test_customer_cannot_access_another_cart_item(self):
        added = self.add_item()
        self.assertEqual(added.status_code, status.HTTP_201_CREATED)
        item_id = added.data["id"]

        self.client.force_authenticate(user=self.other_customer)

        cart = self.client.get("/api/cart/")
        self.assertEqual(cart.status_code, status.HTTP_200_OK)
        self.assertEqual(cart.data["items"], [])

        updated = self.client.patch(
            self.item_url(item_id), {"quantity": 2}, format="json"
        )
        deleted = self.client.delete(self.item_url(item_id))

        self.assertEqual(updated.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(deleted.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(CartItem.objects.get(id=item_id).quantity, 1)

    def test_guest_and_admin_cannot_access_any_cart_endpoint(self):
        item_id = self.add_item().data["id"]

        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get("/api/cart/").status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.add_item().status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.delete("/api/cart/items/").status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(
            self.client.patch(self.item_url(item_id), {"quantity": 2}, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.delete(self.item_url(item_id)).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.client.get("/api/cart/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.add_item().status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete("/api/cart/items/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.patch(self.item_url(item_id), {"quantity": 2}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(self.item_url(item_id)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
