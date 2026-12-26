from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.cart.models import CartItem
from apps.catalog.models import Category, Product, StockItem
from .models import Order, OrderItem


User = get_user_model()


class OrdersTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            email="customer@example.com", full_name="Customer", password="Qa!Orders_82"
        )
        self.other_customer = User.objects.create_user(
            email="other@example.com", full_name="Other Customer", password="Qa!Orders_82"
        )
        self.admin = User.objects.create_admin(
            email="admin@example.com", full_name="Admin", password="Qa!Orders_82"
        )
        category = Category.objects.create(name="Woodcraft")
        self.product = Product.objects.create(category=category, name="Basket", price=150000)
        self.custom_product = Product.objects.create(
            category=category, name="Wooden box", price=80000,
            fulfillment_type=Product.FulfillmentType.CUSTOMIZE_FROM_STOCK, lead_time_days=3,
        )
        StockItem.objects.create(product=self.product, quantity_available=5)
        StockItem.objects.create(product=self.custom_product, quantity_available=5)
        self.checkout_data = {
            "recipient_name": "Test Customer",
            "recipient_phone": "0901234567",
            "shipping_address": "Test address",
        }
        self.client.force_authenticate(user=self.customer)

    def add_item(self, product, quantity=1, customization_text=None):
        response = self.client.post("/api/cart/items/", {
            "product_id": product.id, "quantity": quantity,
            "customization_text": customization_text,
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response

    def checkout(self):
        return self.client.post("/api/orders/checkout/", self.checkout_data, format="json")

    def create_order(self, include_custom=True):
        self.add_item(self.product, 2)
        if include_custom:
            self.add_item(self.custom_product, 1, "Name A")
        response = self.checkout()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response.data["id"]

    def stock(self, product):
        return StockItem.objects.get(product=product).quantity_available

    def change_status(self, order_id, new_status):
        return self.client.patch(f"/api/orders/{order_id}/status/", {"status": new_status}, format="json")

    def change_production(self, order_id, item_id, new_status):
        return self.client.patch(
            f"/api/orders/{order_id}/items/{item_id}/production/",
            {"production_status": new_status}, format="json",
        )

    def test_checkout_deducts_both_stocks_and_clears_cart(self):
        self.add_item(self.product, 2)
        self.add_item(self.custom_product, 1, "Name A")
        self.add_item(self.custom_product, 2, "Name B")
        response = self.checkout()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], "PENDING")
        self.assertEqual(response.data["total_amount"], 540000)
        self.assertEqual(len(response.data["items"]), 3)
        self.assertEqual(self.stock(self.product), 3)
        self.assertEqual(self.stock(self.custom_product), 2)
        self.assertFalse(CartItem.objects.filter(cart__user=self.customer).exists())
        items = OrderItem.objects.filter(order_id=response.data["id"])
        self.assertIsNone(items.get(product=self.product).production_status)
        self.assertEqual(items.filter(product=self.custom_product, production_status="PENDING").count(), 2)
        self.assertEqual(items.get(customization_text="Name A").unit_price, 80000)

    def test_checkout_empty_cart_and_missing_address(self):
        self.assertEqual(self.checkout().status_code, status.HTTP_400_BAD_REQUEST)
        self.add_item(self.product)
        invalid = self.checkout_data.copy()
        invalid.pop("shipping_address")
        response = self.client.post("/api/orders/checkout/", invalid, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Order.objects.exists())
        self.assertEqual(self.stock(self.product), 5)

    def test_checkout_rechecks_stock_and_preserves_cart_on_failure(self):
        self.add_item(self.product, 2)
        self.add_item(self.custom_product, 2, "Name A")
        StockItem.objects.filter(product=self.custom_product).update(quantity_available=1)
        response = self.checkout()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Order.objects.exists())
        self.assertEqual(CartItem.objects.filter(cart__user=self.customer).count(), 2)
        self.assertEqual(self.stock(self.product), 5)
        self.assertEqual(self.stock(self.custom_product), 1)

    def test_cancel_pending_order_restores_stock_once(self):
        order_id = self.create_order()
        url = f"/api/orders/{order_id}/cancel/"
        response = self.client.post(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "CANCELLED")
        self.assertEqual(self.stock(self.product), 5)
        self.assertEqual(self.stock(self.custom_product), 5)
        self.assertEqual(self.client.post(url).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.stock(self.product), 5)
        self.assertEqual(self.stock(self.custom_product), 5)

    def test_order_snapshot_and_customer_access(self):
        order_id = self.create_order(include_custom=False)
        url = f"/api/orders/{order_id}/"
        Product.objects.filter(pk=self.product.pk).update(name="New name", price=1)
        detail = self.client.get(url)
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        self.assertEqual(detail.data["items"][0]["product_name"], "Basket")
        self.assertEqual(detail.data["items"][0]["unit_price"], 150000)
        self.assertEqual(self.change_status(order_id, "CONFIRMED").status_code, status.HTTP_403_FORBIDDEN)
        self.client.force_authenticate(user=self.other_customer)
        self.assertEqual(self.client.get("/api/orders/").data, [])
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.post(url + "cancel/").status_code, status.HTTP_404_NOT_FOUND)
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)
        self.assertEqual(len(self.client.get("/api/orders/", {"status": "pending"}).data), 1)

    def test_order_and_production_status_transitions(self):
        order_id = self.create_order()
        custom = OrderItem.objects.get(order_id=order_id, product=self.custom_product)
        regular = OrderItem.objects.get(order_id=order_id, product=self.product)
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.change_status(order_id, "SHIPPING").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.change_production(order_id, custom.id, "IN_PROGRESS").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.change_status(order_id, "CONFIRMED").status_code, status.HTTP_200_OK)
        self.assertEqual(self.change_production(order_id, regular.id, "IN_PROGRESS").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.change_production(order_id, custom.id, "FINISHED").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.change_status(order_id, "SHIPPING").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.change_production(order_id, custom.id, "IN_PROGRESS").status_code, status.HTTP_200_OK)
        self.assertEqual(self.change_production(order_id, custom.id, "FINISHED").status_code, status.HTTP_200_OK)
        self.assertEqual(self.change_status(order_id, "SHIPPING").status_code, status.HTTP_200_OK)
        self.assertEqual(self.change_status(order_id, "COMPLETED").status_code, status.HTTP_200_OK)
        self.assertEqual(self.change_status(order_id, "PENDING").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.get(pk=order_id).status, "COMPLETED")

    def test_confirmed_order_cannot_be_cancelled(self):
        order_id = self.create_order()
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.change_status(order_id, "CONFIRMED").status_code, status.HTTP_200_OK)
        self.client.force_authenticate(user=self.customer)
        self.assertEqual(self.client.post(f"/api/orders/{order_id}/cancel/").status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.stock(self.product), 3)
        self.assertEqual(self.stock(self.custom_product), 4)

    def test_checkout_permissions(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.checkout().status_code, status.HTTP_401_UNAUTHORIZED)
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.checkout().status_code, status.HTTP_403_FORBIDDEN)
