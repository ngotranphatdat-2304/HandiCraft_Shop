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

        category = Category.objects.create(name="Test Category")

        self.product = Product.objects.create(
            category=category,
            name="Bamboo basket",
            price=150000,
            fulfillment_type=Product.FulfillmentType.IN_STOCK,
            is_active=True,
        )
        StockItem.objects.create(product=self.product, quantity_available=5)

        self.custom_product = Product.objects.create(
            category=category,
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
        self.assertEqual(response.data["subtotal"], 300000)

        cart = self.client.get("/api/cart/")
        self.assertEqual(cart.status_code, status.HTTP_200_OK)
        self.assertEqual(len(cart.data["items"]), 1)
        self.assertEqual(cart.data["total_price"], 300000)
        self.assertEqual(StockItem.objects.get(product=self.product).quantity_available, 5)

    def test_add_same_product_increases_quantity(self):
        first = self.add_item(quantity=2)
        second = self.add_item(quantity=1)

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_200_OK)
        self.assertEqual(first.data["id"], second.data["id"])
        self.assertEqual(second.data["quantity"], 3)
        self.assertEqual(CartItem.objects.count(), 1)

    def test_add_rejects_invalid_quantity_and_insufficient_stock(self):
        invalid = self.add_item(quantity=0)
        too_many = self.add_item(quantity=6)

        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(too_many.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Cart.objects.filter(user=self.customer).exists())

        self.assertEqual(self.add_item(quantity=4).status_code, status.HTTP_201_CREATED)
        response = self.add_item(quantity=2)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CartItem.objects.get().quantity, 4)

    def test_customize_from_stock_requires_customization(self):
        missing = self.add_item(product=self.custom_product)
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)

        first = self.add_item(product=self.custom_product, customization_text="Name A")
        second = self.add_item(product=self.custom_product, customization_text="Name B")

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        self.assertNotEqual(first.data["id"], second.data["id"])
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

        rejected = self.client.patch(
            self.item_url(item_id), {"quantity": 6}, format="json"
        )
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CartItem.objects.get(id=item_id).quantity, 4)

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

    def test_clear_cart(self):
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

    def test_guest_and_admin_cannot_access_cart(self):
        self.client.force_authenticate(user=None)
        guest = self.client.get("/api/cart/")
        self.assertEqual(guest.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.admin)
        admin = self.client.get("/api/cart/")
        self.assertEqual(admin.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.add_item().status_code, status.HTTP_403_FORBIDDEN)

    def test_customized_items_share_stock(self):
        first = self.add_item(self.custom_product, 3, "Name A")
        second = self.add_item(self.custom_product, 2, "Name B")
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)

        rejected = self.add_item(self.custom_product, 1, "Name C")
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)
        updated = self.client.patch(
            self.item_url(first.data["id"]), {"quantity": 4}, format="json"
        )
        self.assertEqual(updated.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CartItem.objects.get(id=first.data["id"]).quantity, 3)
        self.assertEqual(StockItem.objects.get(product=self.custom_product).quantity_available, 5)

    def test_in_stock_product_rejects_customization(self):
        response = self.add_item(customization_text="Name A")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(CartItem.objects.exists())

    def test_inactive_product_cannot_be_added_or_updated(self):
        added = self.add_item()
        self.assertEqual(added.status_code, status.HTTP_201_CREATED)
        self.product.is_active = False
        self.product.save(update_fields=["is_active"])

        self.assertEqual(self.add_item().status_code, status.HTTP_400_BAD_REQUEST)
        response = self.client.patch(
            self.item_url(added.data["id"]), {"quantity": 2}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(CartItem.objects.get(id=added.data["id"]).quantity, 1)
