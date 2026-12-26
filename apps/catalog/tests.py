from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Category, Product, StockItem


User = get_user_model()


class CategoryTests(APITestCase):

    def setUp(self):
        self.customer = User.objects.create_user(
            email="customer@example.com",
            full_name="Test Customer",
            password="Qa!Catalog_82",
        )
        self.admin = User.objects.create_admin(
            email="admin@example.com",
            full_name="Test Admin",
            password="Qa!Catalog_82",
        )
        self.category = Category.objects.create(
            name="Bamboo & Rattan",
            description="Handwoven bamboo items",
        )
        self.empty_category = Category.objects.create(
            name="Pottery",
            description="Ceramic crafts",
        )
        Product.objects.create(
            category=self.category,
            name="Bamboo Basket",
            description="Natural weave basket",
            price=150000,
            fulfillment_type=Product.FulfillmentType.IN_STOCK,
            is_active=True,
        )

    def category_url(self, category_id):
        return f"/api/categories/{category_id}/"

    def test_public_list_and_retrieve_categories(self):
        guest_list = self.client.get("/api/categories/")
        self.assertEqual(guest_list.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item["id"] for item in guest_list.data},
            {self.category.id, self.empty_category.id},
        )

        guest_detail = self.client.get(self.category_url(self.category.id))
        self.assertEqual(guest_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(guest_detail.data["name"], self.category.name)

        self.client.force_authenticate(user=self.customer)
        customer_list = self.client.get("/api/categories/")
        self.assertEqual(customer_list.status_code, status.HTTP_200_OK)
        self.assertEqual(len(customer_list.data), 2)

        customer_detail = self.client.get(self.category_url(self.empty_category.id))
        self.assertEqual(customer_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(customer_detail.data["name"], self.empty_category.name)

    def test_admin_create_update_delete_unused_category(self):
        self.client.force_authenticate(user=self.admin)

        created = self.client.post(
            "/api/categories/",
            {"name": "Silk", "description": "Traditional silk goods"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        category_id = created.data["id"]
        self.assertEqual(created.data["name"], "Silk")

        updated = self.client.patch(
            self.category_url(category_id),
            {"description": "Handwoven Vietnamese silk"},
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["description"], "Handwoven Vietnamese silk")

        deleted = self.client.delete(self.category_url(category_id))
        self.assertEqual(deleted.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Category.objects.filter(id=category_id).exists())

    def test_create_duplicate_category_name_rejected(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.post(
            "/api/categories/",
            {"name": self.category.name, "description": "Duplicate"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", response.data)

    def test_category_validation_put_duplicate_update_and_404(self):
        self.assertEqual(
            self.client.get(self.category_url(999999)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.post("/api/categories/", {}, format="json").status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.post(
                "/api/categories/", {"name": "   "}, format="json"
            ).status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        put_res = self.client.put(
            self.category_url(self.empty_category.id),
            {"name": "Ceramics", "description": "Updated via PUT"},
            format="json",
        )
        self.assertEqual(put_res.status_code, status.HTTP_200_OK)
        self.assertEqual(put_res.data["name"], "Ceramics")
        self.assertEqual(put_res.data["description"], "Updated via PUT")

        dup_update = self.client.patch(
            self.category_url(self.empty_category.id),
            {"name": self.category.name},
            format="json",
        )
        self.assertEqual(dup_update.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("name", dup_update.data)

    def test_delete_category_with_products_rejected(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.delete(self.category_url(self.category.id))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", response.data)
        self.assertTrue(Category.objects.filter(id=self.category.id).exists())

    def test_guest_and_customer_cannot_modify_categories(self):
        payload = {"name": "Wood", "description": "Carved wood"}

        self.assertEqual(
            self.client.post("/api/categories/", payload, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.patch(
                self.category_url(self.empty_category.id),
                {"name": "Updated"},
                format="json",
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.delete(self.category_url(self.empty_category.id)).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.client.force_authenticate(user=self.customer)
        self.assertEqual(
            self.client.post("/api/categories/", payload, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                self.category_url(self.empty_category.id),
                {"name": "Updated"},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(self.category_url(self.empty_category.id)).status_code,
            status.HTTP_403_FORBIDDEN,
        )


class ProductTests(APITestCase):

    def setUp(self):
        self.customer = User.objects.create_user(
            email="customer@example.com",
            full_name="Test Customer",
            password="Qa!Catalog_82",
        )
        self.admin = User.objects.create_admin(
            email="admin@example.com",
            full_name="Test Admin",
            password="Qa!Catalog_82",
        )
        self.bamboo = Category.objects.create(name="Bamboo")
        self.wood = Category.objects.create(name="Wood")

        self.in_stock_product = Product.objects.create(
            category=self.bamboo,
            name="Bamboo Basket",
            description="Handwoven storage basket",
            price=150000,
            fulfillment_type=Product.FulfillmentType.IN_STOCK,
            is_active=True,
        )
        StockItem.objects.create(product=self.in_stock_product, quantity_available=10)

        self.custom_product = Product.objects.create(
            category=self.wood,
            name="Engraved Wooden Box",
            description="Gift box with custom engraving",
            price=250000,
            fulfillment_type=Product.FulfillmentType.CUSTOMIZE_FROM_STOCK,
            lead_time_days=4,
            is_active=True,
        )
        StockItem.objects.create(product=self.custom_product, quantity_available=5)

        self.inactive_product = Product.objects.create(
            category=self.bamboo,
            name="Archived Mat",
            description="Discontinued woven mat",
            price=90000,
            fulfillment_type=Product.FulfillmentType.IN_STOCK,
            is_active=False,
        )
        StockItem.objects.create(product=self.inactive_product, quantity_available=2)

    def product_url(self, product_id):
        return f"/api/products/{product_id}/"

    def stock_url(self, product_id):
        return f"/api/products/{product_id}/stock/"

    def test_visibility_for_guest_customer_and_admin(self):
        guest_list = self.client.get("/api/products/")
        self.assertEqual(guest_list.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item["id"] for item in guest_list.data},
            {self.in_stock_product.id, self.custom_product.id},
        )
        self.assertEqual(
            self.client.get(self.product_url(self.inactive_product.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.client.force_authenticate(user=self.customer)
        customer_list = self.client.get("/api/products/")
        self.assertEqual(customer_list.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item["id"] for item in customer_list.data},
            {self.in_stock_product.id, self.custom_product.id},
        )
        self.assertEqual(
            self.client.get(self.product_url(self.inactive_product.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        self.client.force_authenticate(user=self.admin)
        admin_list = self.client.get("/api/products/")
        self.assertEqual(admin_list.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item["id"] for item in admin_list.data},
            {
                self.in_stock_product.id,
                self.custom_product.id,
                self.inactive_product.id,
            },
        )
        self.assertEqual(
            self.client.get(self.product_url(self.inactive_product.id)).status_code,
            status.HTTP_200_OK,
        )

    def test_filter_products_by_category_type_and_search(self):
        by_category = self.client.get(f"/api/products/?category={self.bamboo.id}")
        self.assertEqual(by_category.status_code, status.HTTP_200_OK)
        self.assertEqual([item["id"] for item in by_category.data], [self.in_stock_product.id])

        for bad_value in ("abc", "0", "-1"):
            bad_response = self.client.get(f"/api/products/?category={bad_value}")
            self.assertEqual(bad_response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("category", bad_response.data)

        by_in_stock = self.client.get("/api/products/?fulfillment_type=in_stock")
        self.assertEqual(by_in_stock.status_code, status.HTTP_200_OK)
        self.assertEqual([item["id"] for item in by_in_stock.data], [self.in_stock_product.id])

        by_custom = self.client.get(
            "/api/products/?fulfillment_type=CUSTOMIZE_FROM_STOCK"
        )
        self.assertEqual(by_custom.status_code, status.HTTP_200_OK)
        self.assertEqual([item["id"] for item in by_custom.data], [self.custom_product.id])

        search_by_name = self.client.get("/api/products/?search=basket")
        self.assertEqual(search_by_name.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in search_by_name.data], [self.in_stock_product.id]
        )

        search_by_description = self.client.get("/api/products/?search=ENGRAVING")
        self.assertEqual(search_by_description.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in search_by_description.data], [self.custom_product.id]
        )

        combined = self.client.get(
            f"/api/products/?category={self.bamboo.id}&fulfillment_type=in_stock&search=basket"
        )
        self.assertEqual(combined.status_code, status.HTTP_200_OK)
        self.assertEqual([item["id"] for item in combined.data], [self.in_stock_product.id])

        no_match = self.client.get("/api/products/?search=no-such-product-xyz")
        self.assertEqual(no_match.status_code, status.HTTP_200_OK)
        self.assertEqual(no_match.data, [])

    def test_product_without_stock_item_reports_zero(self):
        no_stock = Product.objects.create(
            category=self.bamboo,
            name="Unstocked Fan",
            price=40000,
            fulfillment_type=Product.FulfillmentType.IN_STOCK,
            is_active=True,
        )
        response = self.client.get(self.product_url(no_stock.id))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["quantity_available"], 0)

    def test_admin_create_products_and_stock_items(self):
        self.client.force_authenticate(user=self.admin)

        in_stock = self.client.post(
            "/api/products/",
            {
                "category": self.bamboo.id,
                "name": "Bamboo Tray",
                "description": "Round serving tray",
                "price": 120000,
                "fulfillment_type": Product.FulfillmentType.IN_STOCK,
                "quantity_available": 15,
            },
            format="json",
        )
        self.assertEqual(in_stock.status_code, status.HTTP_201_CREATED)
        self.assertEqual(in_stock.data["category_name"], self.bamboo.name)
        self.assertEqual(in_stock.data["quantity_available"], 15)
        self.assertEqual(
            StockItem.objects.get(product_id=in_stock.data["id"]).quantity_available, 15
        )

        default_stock = self.client.post(
            "/api/products/",
            {
                "category": self.bamboo.id,
                "name": "Bamboo Coaster",
                "price": 45000,
                "fulfillment_type": Product.FulfillmentType.IN_STOCK,
            },
            format="json",
        )
        self.assertEqual(default_stock.status_code, status.HTTP_201_CREATED)
        self.assertEqual(default_stock.data["quantity_available"], 0)
        self.assertEqual(
            StockItem.objects.get(product_id=default_stock.data["id"]).quantity_available,
            0,
        )

        custom = self.client.post(
            "/api/products/",
            {
                "category": self.wood.id,
                "name": "Custom Keychain",
                "price": 65000,
                "fulfillment_type": Product.FulfillmentType.CUSTOMIZE_FROM_STOCK,
                "lead_time_days": 3,
                "quantity_available": 20,
            },
            format="json",
        )
        self.assertEqual(custom.status_code, status.HTTP_201_CREATED)
        self.assertEqual(custom.data["lead_time_days"], 3)
        self.assertEqual(custom.data["quantity_available"], 20)
        self.assertEqual(
            StockItem.objects.get(product_id=custom.data["id"]).quantity_available, 20
        )

    def test_create_product_validation_errors(self):
        self.client.force_authenticate(user=self.admin)

        missing_lead_time = self.client.post(
            "/api/products/",
            {
                "category": self.wood.id,
                "name": "Invalid Custom 1",
                "price": 80000,
                "fulfillment_type": Product.FulfillmentType.CUSTOMIZE_FROM_STOCK,
            },
            format="json",
        )
        self.assertEqual(missing_lead_time.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("lead_time_days", missing_lead_time.data)

        zero_lead_time = self.client.post(
            "/api/products/",
            {
                "category": self.wood.id,
                "name": "Invalid Custom 2",
                "price": 80000,
                "fulfillment_type": Product.FulfillmentType.CUSTOMIZE_FROM_STOCK,
                "lead_time_days": 0,
            },
            format="json",
        )
        self.assertEqual(zero_lead_time.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("lead_time_days", zero_lead_time.data)

        in_stock_with_lead_time = self.client.post(
            "/api/products/",
            {
                "category": self.bamboo.id,
                "name": "Invalid In Stock",
                "price": 80000,
                "fulfillment_type": Product.FulfillmentType.IN_STOCK,
                "lead_time_days": 2,
            },
            format="json",
        )
        self.assertEqual(in_stock_with_lead_time.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("lead_time_days", in_stock_with_lead_time.data)

        negative_quantity = self.client.post(
            "/api/products/",
            {
                "category": self.bamboo.id,
                "name": "Negative Stock Product",
                "price": 80000,
                "fulfillment_type": Product.FulfillmentType.IN_STOCK,
                "quantity_available": -5,
            },
            format="json",
        )
        self.assertEqual(negative_quantity.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("quantity_available", negative_quantity.data)

        bad_category = self.client.post(
            "/api/products/",
            {
                "category": 999999,
                "name": "Missing Category Product",
                "price": 80000,
                "fulfillment_type": Product.FulfillmentType.IN_STOCK,
            },
            format="json",
        )
        self.assertEqual(bad_category.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("category", bad_category.data)

        negative_price = self.client.post(
            "/api/products/",
            {
                "category": self.bamboo.id,
                "name": "Negative Price Product",
                "price": -1000,
                "fulfillment_type": Product.FulfillmentType.IN_STOCK,
            },
            format="json",
        )
        self.assertEqual(negative_price.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("price", negative_price.data)

        bad_type = self.client.post(
            "/api/products/",
            {
                "category": self.bamboo.id,
                "name": "Bad Type Product",
                "price": 80000,
                "fulfillment_type": "MADE_TO_ORDER",
            },
            format="json",
        )
        self.assertEqual(bad_type.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("fulfillment_type", bad_type.data)

    def test_admin_update_product_and_fulfillment_type_rules(self):
        self.client.force_authenticate(user=self.admin)

        updated = self.client.patch(
            self.product_url(self.in_stock_product.id),
            {"price": 175000, "quantity_available": 25},
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["price"], 175000)
        self.assertEqual(updated.data["quantity_available"], 25)
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 25
        )

        # IN_STOCK -> CUSTOMIZE_FROM_STOCK without lead_time_days fails
        bad_to_custom = self.client.patch(
            self.product_url(self.in_stock_product.id),
            {"fulfillment_type": Product.FulfillmentType.CUSTOMIZE_FROM_STOCK},
            format="json",
        )
        self.assertEqual(bad_to_custom.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("lead_time_days", bad_to_custom.data)

        # CUSTOMIZE_FROM_STOCK -> IN_STOCK without clearing lead_time_days fails
        bad_to_stock = self.client.patch(
            self.product_url(self.custom_product.id),
            {"fulfillment_type": Product.FulfillmentType.IN_STOCK},
            format="json",
        )
        self.assertEqual(bad_to_stock.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("lead_time_days", bad_to_stock.data)

        # Clearing lead_time_days allows switching to IN_STOCK
        ok_to_stock = self.client.patch(
            self.product_url(self.custom_product.id),
            {
                "fulfillment_type": Product.FulfillmentType.IN_STOCK,
                "lead_time_days": None,
            },
            format="json",
        )
        self.assertEqual(ok_to_stock.status_code, status.HTTP_200_OK)
        self.assertEqual(
            ok_to_stock.data["fulfillment_type"], Product.FulfillmentType.IN_STOCK
        )
        self.assertIsNone(ok_to_stock.data["lead_time_days"])

        # Switching IN_STOCK -> CUSTOMIZE_FROM_STOCK with valid lead_time_days succeeds
        ok_to_custom = self.client.patch(
            self.product_url(self.in_stock_product.id),
            {
                "fulfillment_type": Product.FulfillmentType.CUSTOMIZE_FROM_STOCK,
                "lead_time_days": 5,
            },
            format="json",
        )
        self.assertEqual(ok_to_custom.status_code, status.HTTP_200_OK)
        self.assertEqual(
            ok_to_custom.data["fulfillment_type"],
            Product.FulfillmentType.CUSTOMIZE_FROM_STOCK,
        )
        self.assertEqual(ok_to_custom.data["lead_time_days"], 5)

        # Full PUT update works and reactivating an inactive product restores public visibility
        put_res = self.client.put(
            self.product_url(self.inactive_product.id),
            {
                "category": self.bamboo.id,
                "name": "Reactivated Mat",
                "description": "Back in stock",
                "price": 95000,
                "fulfillment_type": Product.FulfillmentType.IN_STOCK,
                "is_active": True,
                "quantity_available": 8,
            },
            format="json",
        )
        self.assertEqual(put_res.status_code, status.HTTP_200_OK)
        self.assertTrue(put_res.data["is_active"])
        self.assertEqual(put_res.data["quantity_available"], 8)

        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.get(self.product_url(self.inactive_product.id)).status_code,
            status.HTTP_200_OK,
        )

    def test_admin_soft_delete_product(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.delete(self.product_url(self.in_stock_product.id))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)

        self.in_stock_product.refresh_from_db()
        self.assertFalse(self.in_stock_product.is_active)

        # Admin can still see it
        admin_detail = self.client.get(self.product_url(self.in_stock_product.id))
        self.assertEqual(admin_detail.status_code, status.HTTP_200_OK)
        self.assertFalse(admin_detail.data["is_active"])

        # Guest and customer cannot see it
        self.client.force_authenticate(user=None)
        self.assertEqual(
            self.client.get(self.product_url(self.in_stock_product.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.client.force_authenticate(user=self.customer)
        self.assertEqual(
            self.client.get(self.product_url(self.in_stock_product.id)).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_admin_update_stock_endpoint(self):
        self.client.force_authenticate(user=self.admin)

        in_stock_res = self.client.patch(
            self.stock_url(self.in_stock_product.id),
            {"quantity_available": 42},
            format="json",
        )
        self.assertEqual(in_stock_res.status_code, status.HTTP_200_OK)
        self.assertEqual(in_stock_res.data["quantity_available"], 42)
        self.assertEqual(
            StockItem.objects.get(product=self.in_stock_product).quantity_available, 42
        )

        # Also works for CUSTOMIZE_FROM_STOCK and creates StockItem if missing
        no_stock_product = Product.objects.create(
            category=self.wood,
            name="Carved Box",
            price=300000,
            fulfillment_type=Product.FulfillmentType.CUSTOMIZE_FROM_STOCK,
            lead_time_days=5,
            is_active=True,
        )
        custom_res = self.client.patch(
            self.stock_url(no_stock_product.id),
            {"quantity_available": 7},
            format="json",
        )
        self.assertEqual(custom_res.status_code, status.HTTP_200_OK)
        self.assertEqual(custom_res.data["quantity_available"], 7)
        self.assertEqual(
            StockItem.objects.get(product=no_stock_product).quantity_available, 7
        )

        # Negative quantity rejected
        bad_res = self.client.patch(
            self.stock_url(self.in_stock_product.id),
            {"quantity_available": -1},
            format="json",
        )
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Setting stock to 0 works and product_id is read-only
        zero_res = self.client.patch(
            self.stock_url(self.in_stock_product.id),
            {"product_id": 999999, "quantity_available": 0},
            format="json",
        )
        self.assertEqual(zero_res.status_code, status.HTTP_200_OK)
        self.assertEqual(zero_res.data["product_id"], self.in_stock_product.id)
        self.assertEqual(zero_res.data["quantity_available"], 0)

        # Non-existent product returns 404
        self.assertEqual(
            self.client.patch(
                self.stock_url(999999), {"quantity_available": 5}, format="json"
            ).status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_guest_and_customer_cannot_modify_products_or_stock(self):
        create_payload = {
            "category": self.bamboo.id,
            "name": "Unauthorized Product",
            "price": 100000,
            "fulfillment_type": Product.FulfillmentType.IN_STOCK,
        }

        self.assertEqual(
            self.client.post("/api/products/", create_payload, format="json").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.patch(
                self.product_url(self.in_stock_product.id),
                {"price": 1},
                format="json",
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.delete(self.product_url(self.in_stock_product.id)).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.patch(
                self.stock_url(self.in_stock_product.id),
                {"quantity_available": 99},
                format="json",
            ).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

        self.client.force_authenticate(user=self.customer)
        self.assertEqual(
            self.client.post("/api/products/", create_payload, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                self.product_url(self.in_stock_product.id),
                {"price": 1},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(self.product_url(self.in_stock_product.id)).status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(
                self.stock_url(self.in_stock_product.id),
                {"quantity_available": 99},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )
