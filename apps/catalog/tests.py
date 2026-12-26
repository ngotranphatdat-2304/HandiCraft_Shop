from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Category, Product, StockItem


User = get_user_model()


class CatalogTests(APITestCase):
    def setUp(self):
        self.customer = User.objects.create_user(
            email="customer@example.com", full_name="Customer", password="Qa!Catalog_82"
        )
        self.admin = User.objects.create_admin(
            email="admin@example.com", full_name="Admin", password="Qa!Catalog_82"
        )
        self.category = Category.objects.create(name="Woodcraft")
        self.product_data = {
            "category": self.category.id,
            "name": "Wooden box",
            "price": 80000,
            "fulfillment_type": "IN_STOCK",
            "quantity_available": 5,
        }

    def create_product(self, **changes):
        data = self.product_data.copy()
        data.update(changes)
        return self.client.post("/api/products/", data, format="json")

    def test_public_catalog_and_admin_only_write(self):
        self.assertEqual(self.client.get("/api/categories/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.get("/api/products/").status_code, status.HTTP_200_OK)
        self.assertEqual(self.create_product().status_code, status.HTTP_401_UNAUTHORIZED)
        self.client.force_authenticate(user=self.customer)
        self.assertEqual(self.create_product().status_code, status.HTTP_403_FORBIDDEN)
        response = self.client.post("/api/categories/", {"name": "Ceramics"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_category_crud(self):
        self.client.force_authenticate(user=self.admin)
        created = self.client.post("/api/categories/", {"name": "Ceramics"}, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        url = f"/api/categories/{created.data['id']}/"
        updated = self.client.patch(url, {"description": "Handmade items"}, format="json")
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["description"], "Handmade items")
        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_204_NO_CONTENT)

    def test_create_both_product_types_with_stock(self):
        self.client.force_authenticate(user=self.admin)
        for kind, lead_time in [("IN_STOCK", None), ("CUSTOMIZE_FROM_STOCK", 3)]:
            with self.subTest(kind=kind):
                response = self.create_product(fulfillment_type=kind, lead_time_days=lead_time)
                self.assertEqual(response.status_code, status.HTTP_201_CREATED)
                self.assertEqual(response.data["fulfillment_type"], kind)
                self.assertEqual(response.data["quantity_available"], 5)
                self.assertEqual(response.data["price"], 80000)
                self.assertEqual(StockItem.objects.get(product_id=response.data["id"]).quantity_available, 5)

    def test_invalid_product_type_and_lead_time(self):
        self.client.force_authenticate(user=self.admin)
        for changes in [
            {"fulfillment_type": "MADE_TO_ORDER"},
            {"fulfillment_type": "CUSTOMIZE_FROM_STOCK"},
            {"fulfillment_type": "CUSTOMIZE_FROM_STOCK", "lead_time_days": 0},
            {"lead_time_days": 3},
            {"quantity_available": -1},
        ]:
            with self.subTest(changes=changes):
                self.assertEqual(self.create_product(**changes).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Product.objects.exists())

    def test_update_product_and_stock(self):
        self.client.force_authenticate(user=self.admin)
        created = self.create_product(fulfillment_type="CUSTOMIZE_FROM_STOCK", lead_time_days=3)
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        product_id = created.data["id"]
        url = f"/api/products/{product_id}/"
        updated = self.client.patch(url, {"price": 90000}, format="json")
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["price"], 90000)
        stock_url = url + "stock/"
        stock = self.client.patch(stock_url, {"quantity_available": 12}, format="json")
        self.assertEqual(stock.status_code, status.HTTP_200_OK)
        self.assertEqual(StockItem.objects.get(product_id=product_id).quantity_available, 12)
        self.assertEqual(self.client.patch(stock_url, {"quantity_available": -1}, format="json").status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(user=self.customer)
        self.assertEqual(self.client.patch(stock_url, {"quantity_available": 20}, format="json").status_code, status.HTTP_403_FORBIDDEN)

    def test_product_filters_and_soft_delete(self):
        self.client.force_authenticate(user=self.admin)
        first = self.create_product()
        second = self.create_product(name="Custom sign", fulfillment_type="CUSTOMIZE_FROM_STOCK", lead_time_days=2)
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_201_CREATED)
        url = f"/api/products/{first.data['id']}/"
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Product.objects.get(pk=first.data["id"]).is_active)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(url).status_code, status.HTTP_404_NOT_FOUND)
        result = self.client.get("/api/products/", {"category": self.category.id, "fulfillment_type": "customize_from_stock", "search": "sign"})
        self.assertEqual(result.status_code, status.HTTP_200_OK)
        self.assertEqual([item["id"] for item in result.data], [second.data["id"]])
        self.assertEqual(self.client.get("/api/products/", {"category": "abc"}).status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_delete_category_with_products(self):
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.create_product().status_code, status.HTTP_201_CREATED)
        response = self.client.delete(f"/api/categories/{self.category.id}/")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(Category.objects.filter(pk=self.category.id).exists())
