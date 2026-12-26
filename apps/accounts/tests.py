from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase


User = get_user_model()


class AccountsTests(APITestCase):

    def setUp(self):
        self.password = "Qa!Handicraft_82"
        self.register_data = {
            "full_name": "Test Customer",
            "email": "customer@example.com",
            "password": self.password,
        }

    def create_customer(self):
        return User.objects.create_user(
            email=self.register_data["email"],
            full_name=self.register_data["full_name"],
            password=self.password,
        )

    def test_register_customer(self):
        response = self.client.post(
            "/api/auth/register/", self.register_data, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["user"]["role"], "CUSTOMER")
        self.assertNotIn("password", response.data["user"])

        user = User.objects.get(email=self.register_data["email"])
        self.assertTrue(user.check_password(self.password))
        self.assertNotEqual(user.password, self.password)

    def test_register_duplicate_email(self):
        self.create_customer()

        response = self.client.post(
            "/api/auth/register/", self.register_data, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)
        self.assertEqual(User.objects.count(), 1)

    def test_register_invalid_email_and_weak_password(self):
        data = self.register_data.copy()
        data["email"] = "invalid-email"
        response = self.client.post("/api/auth/register/", data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

        data = self.register_data.copy()
        data["password"] = "123"
        response = self.client.post("/api/auth/register/", data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)
        self.assertEqual(User.objects.count(), 0)

    def test_register_cannot_create_admin(self):
        data = self.register_data.copy()
        data["role"] = "ADMIN"

        response = self.client.post("/api/auth/register/", data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("role", response.data)
        self.assertEqual(str(response.data["role"][0]), "You cannot specify a role during registration.")
        self.assertFalse(User.objects.filter(email=data["email"]).exists())

    def test_login_and_profile(self):
        user = self.create_customer()

        response = self.client.post(
            "/api/auth/login/",
            {"email": user.email, "password": self.password},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + response.data["access"])
        profile = self.client.get("/api/auth/profile/")

        self.assertEqual(profile.status_code, status.HTTP_200_OK)
        self.assertEqual(profile.data["id"], user.id)
        self.assertEqual(profile.data["email"], user.email)
        self.assertNotIn("password", profile.data)

    def test_login_wrong_password(self):
        user = self.create_customer()

        response = self.client.post(
            "/api/auth/login/",
            {"email": user.email, "password": "wrong-password"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotIn("access", response.data)

    def test_refresh_token(self):
        user = self.create_customer()
        login = self.client.post(
            "/api/auth/login/",
            {"email": user.email, "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, status.HTTP_200_OK)

        response = self.client.post(
            "/api/auth/refresh/", {"refresh": login.data["refresh"]}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertNotIn("refresh", response.data)

        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + response.data["access"])
        profile = self.client.get("/api/auth/profile/")
        self.assertEqual(profile.status_code, status.HTTP_200_OK)
        self.assertEqual(profile.data["id"], user.id)

    def test_profile_requires_authentication(self):
        response = self.client.get("/api/auth/profile/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.credentials(HTTP_AUTHORIZATION="Bearer invalid-token")
        response = self.client.get("/api/auth/profile/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_admin_role_and_login(self):
        admin = User.objects.create_admin(
            email="admin@example.com", full_name="Test Admin", password=self.password
        )
        self.assertEqual(admin.role, "ADMIN")

        response = self.client.post(
            "/api/auth/login/",
            {"email": admin.email, "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"]["role"], "ADMIN")

        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + response.data["access"])
        profile = self.client.get("/api/auth/profile/")
        self.assertEqual(profile.status_code, status.HTTP_200_OK)
        self.assertEqual(profile.data["role"], "ADMIN")

    def test_domain_permissions_by_role(self):
        customer = self.create_customer().to_domain_user()
        admin = User.objects.create_admin(
            email="admin@example.com", full_name="Test Admin", password=self.password
        ).to_domain_user()

        self.assertTrue(customer.can_manage_cart())
        self.assertFalse(customer.can_manage_catalog())
        self.assertFalse(customer.can_update_order_status())
        self.assertFalse(admin.can_manage_cart())
        self.assertTrue(admin.can_manage_catalog())
        self.assertTrue(admin.can_update_order_status())
