from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from apps.cart.models import Cart, CartItem
from apps.catalog.models import Category, Product, StockItem
from .models import Order, OrderItem
from .services import cancel_order


User = get_user_model()


class OrderTests(APITestCase):

    def setUp(self):
        self.customer = User.objects.create_user(
            email="customer@example.com",
            full_name="Customer A",
            password="Qa!Orders_82",
        )
        self.other_customer = User.objects.create_user(
            email="other@example.com",
            full_name="Customer B",
            password="Qa!Orders_82",
        )
        self.admin = User.objects.create_admin(
            email="admin@example.com",
            full_name="Test Admin",
            password="Qa!Orders_82",
        )

        self.category = Category.objects.create(name="Handicrafts")

        self.in_stock_product = Product.objects.create(
            category=self.category,
            name="Bamboo Basket",
            price=150000,
            fulfillment_type=Product.FulfillmentType.IN_STOCK,
            is_active=True,
        )
        StockItem.objects.create(product=self.in_stock_product, quantity_available=10)

        self.custom_product = Product.objects.create(
            category=self.category,
            name="Custom Wooden Box",
            price=200000,
            fulfillment_type=Product.FulfillmentType.CUSTOMIZE_FROM_STOCK,
            lead_time_days=4,
            is_active=True,
        )
        StockItem.objects.create(product=self.custom_product, quantity_available=5)

        self.shipping_payload = {
            "recipient_name": "Nguyen Van A",
            "recipient_phone": "0901234567",
            "shipping_address": "123 Le Loi, Q1, TP.HCM",
        }

    def add_cart_item(self, user, product, quantity, customization_text=None):
        cart, _ = Cart.objects.get_or_create(user=user)
        return CartItem.objects.create(
            cart=cart,
            product=product,
            quantity=quantity,
            customization_text=customization_text,
        )

    def create_order_via_checkout(self, user, items):
        for product, quantity, customization_text in items:
            self.add_cart_item(user, product, quantity, customization_text)

        self.client.force_authenticate(user=user)
        response = self.client.post(
            "/api/orders/checkout/", self.shipping_payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        return response

    def order_url(self, order_id):
        return f"/api/orders/{order_id}/"

    def status_url(self, order_id):
        return f"/api/orders/{order_id}/status/"

    def production_url(self, order_id, item_id):
        return f"/api/orders/{order_id}/items/{item_id}/production/"

    def cancel_url(self, order_id):
        return f"/api/orders/{order_id}/cancel/"

    # --- Checkout ---

    def test_checkout_permissions_and_validation(self):
        guest_res = self.client.post(
            "/api/orders/checkout/", self.shipping_payload, format="json"
        )
        self.assertEqual(guest_res.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=self.admin)
        admin_res = self.client.post(
            "/api/orders/checkout/", self.shipping_payload, format="json"
        )
        self.assertEqual(admin_res.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.customer)
        missing_fields = self.client.post(
            "/api/orders/checkout/", {"recipient_name": "Only Name"}, format="json"
        )
        self.assertEqual(missing_fields.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("recipient_phone", missing_fields.data)
        self.assertIn("shipping_address", missing_fields.data)

        # No cart yet
        no_cart = self.client.post(
            "/api/orders/checkout/", self.shipping_payload, format="json"
        )
        self.assertEqual(no_cart.status_code, status.HTTP_400_BAD_REQUEST)

        # Cart exists but has 0 items
        Cart.objects.create(user=self.customer)
        empty_cart = self.client.post(
            "/api/orders/checkout/", self.shipping_payload, format="json"
        )
        self.assertEqual(empty_cart.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)

        # Whitespace-only shipping fields rejected
        ws_res = self.client.post(
            "/api/orders/checkout/",
            {
                "recipient_name": "   ",
                "recipient_phone": "   ",
                "shipping_address": "   ",
            },
            format="json",
        )
        self.assertEqual(ws_res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_checkout_single_type_carts_other_cart_intact_and_sequential_depletion(self):
        # Other customer has an item that must stay untouched
        self.add_cart_item(self.other_customer, self.in_stock_product, 1)

        # IN_STOCK-only checkout
        order1 = self.create_order_via_checkout(
            self.customer, [(self.in_stock_product, 7, None)]
        ).data
        self.assertEqual(order1["total_amount"], 7 * 150000)
        self.assertIsNone(order1["items"][0]["production_status"])
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 3
        )
        self.assertEqual(
            CartItem.objects.filter(cart__user=self.other_customer).count(), 1
        )

        # CUSTOMIZE_FROM_STOCK-only checkout
        order2 = self.create_order_via_checkout(
            self.customer, [(self.custom_product, 2, "Only Custom")]
        ).data
        self.assertEqual(order2["total_amount"], 2 * 200000)
        self.assertEqual(
            order2["items"][0]["production_status"],
            OrderItem.ProductionStatus.PENDING,
        )
        self.assertEqual(
            StockItem.objects.get(product=self.custom_product).quantity_available, 3
        )

        # Second checkout exceeding remaining stock (4 > 3) fails
        self.add_cart_item(self.customer, self.in_stock_product, 4)
        self.client.force_authenticate(user=self.customer)
        overflow = self.client.post(
            "/api/orders/checkout/", self.shipping_payload, format="json"
        )
        self.assertEqual(overflow.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 3
        )

    def test_checkout_success_deducts_stock_clears_cart_and_snapshots(self):
        response = self.create_order_via_checkout(
            self.customer,
            [
                (self.in_stock_product, 2, None),
                (self.custom_product, 1, "Engrave A"),
                (self.custom_product, 2, "Engrave B"),
            ],
        )

        self.assertEqual(response.data["status"], Order.Status.PENDING)
        self.assertEqual(response.data["user_email"], self.customer.email)
        self.assertEqual(response.data["total_amount"], 2 * 150000 + 3 * 200000)
        self.assertEqual(len(response.data["items"]), 3)

        items_by_text = {
            item["customization_text"]: item for item in response.data["items"]
        }
        self.assertIsNone(items_by_text[None]["production_status"])
        self.assertEqual(items_by_text[None]["subtotal"], 300000)
        self.assertEqual(
            items_by_text["Engrave A"]["production_status"],
            OrderItem.ProductionStatus.PENDING,
        )
        self.assertEqual(items_by_text["Engrave A"]["subtotal"], 200000)
        self.assertEqual(
            items_by_text["Engrave B"]["production_status"],
            OrderItem.ProductionStatus.PENDING,
        )
        self.assertEqual(items_by_text["Engrave B"]["subtotal"], 400000)

        # Stock decremented accurately (including aggregated custom product items)
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 8
        )
        self.assertEqual(
            StockItem.objects.get(product=self.custom_product).quantity_available, 2
        )

        # Cart cleared
        self.assertFalse(CartItem.objects.filter(cart__user=self.customer).exists())

        # Snapshot integrity after mutating Product
        self.in_stock_product.name = "Renamed Basket"
        self.in_stock_product.price = 999999
        self.in_stock_product.save()

        detail = self.client.get(self.order_url(response.data["id"]))
        self.assertEqual(detail.status_code, status.HTTP_200_OK)
        snapshot_item = next(
            i for i in detail.data["items"] if i["product"] == self.in_stock_product.id
        )
        self.assertEqual(snapshot_item["product_name"], "Bamboo Basket")
        self.assertEqual(snapshot_item["unit_price"], 150000)
        self.assertEqual(snapshot_item["subtotal"], 300000)

    def test_checkout_rejects_inactive_product_atomically(self):
        self.add_cart_item(self.customer, self.in_stock_product, 2)
        inactive = Product.objects.create(
            category=self.category,
            name="Old Vase",
            price=100000,
            fulfillment_type=Product.FulfillmentType.IN_STOCK,
            is_active=False,
        )
        StockItem.objects.create(product=inactive, quantity_available=5)
        self.add_cart_item(self.customer, inactive, 1)

        self.client.force_authenticate(user=self.customer)
        response = self.client.post(
            "/api/orders/checkout/", self.shipping_payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 10
        )
        self.assertEqual(CartItem.objects.filter(cart__user=self.customer).count(), 2)

    def test_checkout_rejects_insufficient_or_missing_stock_atomically(self):
        # Aggregated quantity (3 + 3 = 6) exceeds stock (5)
        self.add_cart_item(self.customer, self.custom_product, 3, "Text 1")
        self.add_cart_item(self.customer, self.custom_product, 3, "Text 2")

        self.client.force_authenticate(user=self.customer)
        response = self.client.post(
            "/api/orders/checkout/", self.shipping_payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(
            StockItem.objects.get(product=self.custom_product).quantity_available, 5
        )
        self.assertEqual(CartItem.objects.filter(cart__user=self.customer).count(), 2)

        # Missing StockItem treated as 0 available
        CartItem.objects.filter(cart__user=self.customer).delete()
        no_stock_product = Product.objects.create(
            category=self.category,
            name="Unstocked Cup",
            price=50000,
            fulfillment_type=Product.FulfillmentType.IN_STOCK,
            is_active=True,
        )
        self.add_cart_item(self.customer, no_stock_product, 1)
        missing_stock_res = self.client.post(
            "/api/orders/checkout/", self.shipping_payload, format="json"
        )
        self.assertEqual(missing_stock_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(CartItem.objects.filter(cart__user=self.customer).count(), 1)

    def test_checkout_rejects_invalid_customization_in_cart(self):
        self.client.force_authenticate(user=self.customer)

        # IN_STOCK item with customization_text set
        bad_in_stock = self.add_cart_item(
            self.customer, self.in_stock_product, 1, "Not allowed"
        )
        res1 = self.client.post(
            "/api/orders/checkout/", self.shipping_payload, format="json"
        )
        self.assertEqual(res1.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 10
        )
        bad_in_stock.delete()

        # CUSTOMIZE_FROM_STOCK item with blank/whitespace customization_text
        self.add_cart_item(self.customer, self.custom_product, 1, "   ")
        res2 = self.client.post(
            "/api/orders/checkout/", self.shipping_payload, format="json"
        )
        self.assertEqual(res2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(
            StockItem.objects.get(product=self.custom_product).quantity_available, 5
        )
        self.assertEqual(CartItem.objects.filter(cart__user=self.customer).count(), 1)

    # --- List & Detail ---

    def test_order_list_detail_permissions_and_status_filter(self):
        self.assertEqual(
            self.client.get("/api/orders/").status_code, status.HTTP_401_UNAUTHORIZED
        )

        order_a = self.create_order_via_checkout(
            self.customer, [(self.in_stock_product, 1, None)]
        ).data
        order_b = self.create_order_via_checkout(
            self.other_customer, [(self.in_stock_product, 1, None)]
        ).data

        # Confirm order_b as admin for status filtering
        self.client.force_authenticate(user=self.admin)
        confirm_res = self.client.patch(
            self.status_url(order_b["id"]),
            {"status": Order.Status.CONFIRMED},
            format="json",
        )
        self.assertEqual(confirm_res.status_code, status.HTTP_200_OK)

        # Customer A only sees own order and gets 404 on Customer B's order
        self.client.force_authenticate(user=self.customer)
        cust_list = self.client.get("/api/orders/")
        self.assertEqual(cust_list.status_code, status.HTTP_200_OK)
        self.assertEqual({o["id"] for o in cust_list.data}, {order_a["id"]})
        self.assertEqual(
            self.client.get(self.order_url(order_b["id"])).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Admin sees all orders and can filter by status case-insensitively
        self.client.force_authenticate(user=self.admin)
        admin_list = self.client.get("/api/orders/")
        self.assertEqual(admin_list.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {o["id"] for o in admin_list.data}, {order_a["id"], order_b["id"]}
        )

        self.assertEqual(
            self.client.get(self.order_url(order_a["id"])).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.get(self.order_url(order_b["id"])).status_code,
            status.HTTP_200_OK,
        )

        pending_filter = self.client.get("/api/orders/?status=pending")
        self.assertEqual(pending_filter.status_code, status.HTTP_200_OK)
        self.assertEqual({o["id"] for o in pending_filter.data}, {order_a["id"]})

        confirmed_filter = self.client.get("/api/orders/?status=CONFIRMED")
        self.assertEqual(confirmed_filter.status_code, status.HTTP_200_OK)
        self.assertEqual({o["id"] for o in confirmed_filter.data}, {order_b["id"]})

        # Non-existent order returns 404 for both admin and customer
        self.assertEqual(
            self.client.get(self.order_url(999999)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.client.force_authenticate(user=self.customer)
        self.assertEqual(
            self.client.get(self.order_url(999999)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        cust_pending = self.client.get("/api/orders/?status=pending")
        self.assertEqual(cust_pending.status_code, status.HTTP_200_OK)
        self.assertEqual({o["id"] for o in cust_pending.data}, {order_a["id"]})

        cust_empty = self.client.get("/api/orders/?status=COMPLETED")
        self.assertEqual(cust_empty.status_code, status.HTTP_200_OK)
        self.assertEqual(cust_empty.data, [])

    # --- Status updates ---

    def test_order_status_permissions_and_in_stock_lifecycle(self):
        order_id = self.create_order_via_checkout(
            self.customer, [(self.in_stock_product, 1, None)]
        ).data["id"]

        # Guest & Customer rejected
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.patch(
                self.status_url(order_id), {"status": Order.Status.CONFIRMED}, format="json"
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.client.force_authenticate(user=self.customer)
        self.assertEqual(
            self.client.patch(
                self.status_url(order_id), {"status": Order.Status.CONFIRMED}, format="json"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.patch(
                self.status_url(999999), {"status": Order.Status.CONFIRMED}, format="json"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.patch(
                self.status_url(order_id), {"status": "INVALID"}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(self.status_url(order_id), {}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Idempotent same-status update
        same_res = self.client.patch(
            self.status_url(order_id), {"status": Order.Status.PENDING}, format="json"
        )
        self.assertEqual(same_res.status_code, status.HTTP_200_OK)
        self.assertEqual(same_res.data["status"], Order.Status.PENDING)

        # Invalid skips from PENDING
        for target in (Order.Status.SHIPPING, Order.Status.COMPLETED):
            bad = self.client.patch(
                self.status_url(order_id), {"status": target}, format="json"
            )
            self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

        # PENDING -> CONFIRMED
        self.assertEqual(
            self.client.patch(
                self.status_url(order_id), {"status": Order.Status.CONFIRMED}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )

        # Invalid transitions from CONFIRMED
        for target in (Order.Status.COMPLETED, Order.Status.CANCELLED):
            bad = self.client.patch(
                self.status_url(order_id), {"status": target}, format="json"
            )
            self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

        # CONFIRMED -> SHIPPING -> COMPLETED
        self.assertEqual(
            self.client.patch(
                self.status_url(order_id), {"status": Order.Status.SHIPPING}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )
        completed_res = self.client.patch(
            self.status_url(order_id), {"status": Order.Status.COMPLETED}, format="json"
        )
        self.assertEqual(completed_res.status_code, status.HTTP_200_OK)
        self.assertEqual(completed_res.data["status"], Order.Status.COMPLETED)

        # Cannot update COMPLETED order
        self.assertEqual(
            self.client.patch(
                self.status_url(order_id), {"status": Order.Status.CANCELLED}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_custom_order_shipping_guard_and_production_lifecycle(self):
        order_data = self.create_order_via_checkout(
            self.customer,
            [
                (self.in_stock_product, 1, None),
                (self.custom_product, 1, "Engrave 1"),
                (self.custom_product, 1, "Engrave 2"),
            ],
        ).data
        order_id = order_data["id"]

        in_stock_item = next(
            i for i in order_data["items"] if i["product"] == self.in_stock_product.id
        )
        custom_items = [
            i for i in order_data["items"] if i["product"] == self.custom_product.id
        ]
        c_item_1, c_item_2 = custom_items[0]["id"], custom_items[1]["id"]

        # Guest & Customer rejected on production update
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_1),
                {"production_status": OrderItem.ProductionStatus.IN_PROGRESS},
                format="json",
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.client.force_authenticate(user=self.customer)
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_1),
                {"production_status": OrderItem.ProductionStatus.IN_PROGRESS},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Admin cannot update production while order is PENDING
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_1),
                {"production_status": OrderItem.ProductionStatus.IN_PROGRESS},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Confirm order
        self.assertEqual(
            self.client.patch(
                self.status_url(order_id), {"status": Order.Status.CONFIRMED}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )

        # Cannot update IN_STOCK item production status
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, in_stock_item["id"]),
                {"production_status": OrderItem.ProductionStatus.IN_PROGRESS},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Cannot skip PENDING -> FINISHED, missing/invalid production_status
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_1),
                {"production_status": OrderItem.ProductionStatus.FINISHED},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_1), {}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_1),
                {"production_status": "INVALID"},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Cannot ship while custom items are PENDING
        self.assertEqual(
            self.client.patch(
                self.status_url(order_id), {"status": Order.Status.SHIPPING}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Idempotent same-status production update
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_1),
                {"production_status": OrderItem.ProductionStatus.PENDING},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )

        # Progress item 1 to IN_PROGRESS; cannot revert to PENDING; still cannot ship
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_1),
                {"production_status": OrderItem.ProductionStatus.IN_PROGRESS},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_1),
                {"production_status": OrderItem.ProductionStatus.PENDING},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                self.status_url(order_id), {"status": Order.Status.SHIPPING}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Finish item 1; cannot revert to IN_PROGRESS; still cannot ship because item 2 is PENDING
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_1),
                {"production_status": OrderItem.ProductionStatus.FINISHED},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_1),
                {"production_status": OrderItem.ProductionStatus.IN_PROGRESS},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.patch(
                self.status_url(order_id), {"status": Order.Status.SHIPPING}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Finish item 2 -> now SHIPPING and COMPLETED succeed
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_2),
                {"production_status": OrderItem.ProductionStatus.IN_PROGRESS},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_2),
                {"production_status": OrderItem.ProductionStatus.FINISHED},
                format="json",
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.patch(
                self.status_url(order_id), {"status": Order.Status.SHIPPING}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )

        # Cannot update production once order is SHIPPING
        self.assertEqual(
            self.client.patch(
                self.production_url(order_id, c_item_2),
                {"production_status": OrderItem.ProductionStatus.FINISHED},
                format="json",
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        completed_mixed = self.client.patch(
            self.status_url(order_id), {"status": Order.Status.COMPLETED}, format="json"
        )
        self.assertEqual(completed_mixed.status_code, status.HTTP_200_OK)
        final_in_stock = next(
            i for i in completed_mixed.data["items"] if i["product"] == self.in_stock_product.id
        )
        self.assertIsNone(final_in_stock["production_status"])

    def test_production_update_404_for_missing_order_or_foreign_item(self):
        order_1 = self.create_order_via_checkout(
            self.customer, [(self.custom_product, 1, "Order 1")]
        ).data
        order_2 = self.create_order_via_checkout(
            self.other_customer, [(self.custom_product, 1, "Order 2")]
        ).data
        item_2_id = order_2["items"][0]["id"]

        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.patch(
                self.production_url(999999, item_2_id),
                {"production_status": OrderItem.ProductionStatus.IN_PROGRESS},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.patch(
                self.production_url(order_1["id"], item_2_id),
                {"production_status": OrderItem.ProductionStatus.IN_PROGRESS},
                format="json",
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_admin_cancel_via_status_endpoint_restores_stock(self):
        order_id = self.create_order_via_checkout(
            self.customer,
            [
                (self.in_stock_product, 3, None),
                (self.custom_product, 2, "Custom A"),
            ],
        ).data["id"]
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 7
        )
        self.assertEqual(
            StockItem.objects.get(product=self.custom_product).quantity_available, 3
        )

        self.client.force_authenticate(user=self.admin)
        res = self.client.patch(
            self.status_url(order_id), {"status": Order.Status.CANCELLED}, format="json"
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["status"], Order.Status.CANCELLED)
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 10
        )
        self.assertEqual(
            StockItem.objects.get(product=self.custom_product).quantity_available, 5
        )

        # Cannot update CANCELLED order afterwards
        self.assertEqual(
            self.client.patch(
                self.status_url(order_id), {"status": Order.Status.CONFIRMED}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    # --- Cancel endpoint ---

    def test_customer_cancel_own_pending_order_and_foreign_order_blocked(self):
        order_id = self.create_order_via_checkout(
            self.customer,
            [
                (self.in_stock_product, 2, None),
                (self.custom_product, 2, "Gift"),
            ],
        ).data["id"]

        # Guest cannot cancel
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.post(self.cancel_url(order_id)).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        # Other customer cannot cancel
        self.client.force_authenticate(user=self.other_customer)
        self.assertEqual(
            self.client.post(self.cancel_url(order_id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(Order.objects.get(pk=order_id).status, Order.Status.PENDING)
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 8
        )

        # Owner cancels PENDING order -> stock restored
        self.client.force_authenticate(user=self.customer)
        res = self.client.post(self.cancel_url(order_id))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["status"], Order.Status.CANCELLED)
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 10
        )
        self.assertEqual(
            StockItem.objects.get(product=self.custom_product).quantity_available, 5
        )

        # Cancelling again returns 400 and does NOT double-restore stock
        again = self.client.post(self.cancel_url(order_id))
        self.assertEqual(again.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 10
        )
        self.assertEqual(
            StockItem.objects.get(product=self.custom_product).quantity_available, 5
        )

    def test_admin_can_cancel_pending_order_and_cannot_cancel_later_statuses(self):
        pending_order_id = self.create_order_via_checkout(
            self.customer, [(self.in_stock_product, 2, None)]
        ).data["id"]

        self.client.force_authenticate(user=self.admin)
        cancel_res = self.client.post(self.cancel_url(pending_order_id))
        self.assertEqual(cancel_res.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel_res.data["status"], Order.Status.CANCELLED)
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 10
        )

        # Order progressing through CONFIRMED -> SHIPPING -> COMPLETED cannot be cancelled
        order_id = self.create_order_via_checkout(
            self.customer, [(self.in_stock_product, 1, None)]
        ).data["id"]
        self.client.force_authenticate(user=self.admin)

        for next_status in (
            Order.Status.CONFIRMED,
            Order.Status.SHIPPING,
            Order.Status.COMPLETED,
        ):
            self.assertEqual(
                self.client.patch(
                    self.status_url(order_id), {"status": next_status}, format="json"
                ).status_code,
                status.HTTP_200_OK,
            )
            self.assertEqual(
                self.client.post(self.cancel_url(order_id)).status_code,
                status.HTTP_400_BAD_REQUEST,
            )
            self.assertEqual(
                StockItem.objects.get(product=self.in_stock_product).quantity_available,
                9,
            )

    def test_cancel_multiple_custom_items_and_non_pending_custom_restore_rule(self):
        # Multiple CUSTOMIZE_FROM_STOCK items of the same product restore summed quantity
        order_id = self.create_order_via_checkout(
            self.customer,
            [
                (self.custom_product, 2, "Text A"),
                (self.custom_product, 2, "Text B"),
            ],
        ).data["id"]
        self.assertEqual(
            StockItem.objects.get(product=self.custom_product).quantity_available, 1
        )
        self.assertEqual(
            self.client.post(self.cancel_url(order_id)).status_code, status.HTTP_200_OK
        )
        self.assertEqual(
            StockItem.objects.get(product=self.custom_product).quantity_available, 5
        )

        # Non-existent cancel returns 404 for both customer and admin
        self.assertEqual(
            self.client.post(self.cancel_url(999999)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.post(self.cancel_url(999999)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # Service-level rule: IN_PROGRESS custom item is NOT restored, IN_STOCK item IS restored
        mixed_id = self.create_order_via_checkout(
            self.customer,
            [
                (self.in_stock_product, 2, None),
                (self.custom_product, 2, "Already Started"),
            ],
        ).data["id"]
        order = Order.objects.get(pk=mixed_id)
        OrderItem.objects.filter(
            order=order, fulfillment_type=Product.FulfillmentType.CUSTOMIZE_FROM_STOCK
        ).update(production_status=OrderItem.ProductionStatus.IN_PROGRESS)

        cancel_order(order=order)
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 10
        )
        self.assertEqual(
            StockItem.objects.get(product=self.custom_product).quantity_available, 3
        )
