from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.test import APITestCase

from .permissions import CanManageCart, CanManageCatalog, CanUpdateOrderStatus
from .user import UserRole, user_from_role


User = get_user_model()


class AccountsTests(APITestCase):

    def setUp(self):
        self.password = "Qa!Handicraft_82"
        self.register_data = {
            "full_name": "Test Customer",
            "email": "customer@example.com",
            "password": self.password,
        }

    def create_customer(self, email=None, full_name=None):
        return User.objects.create_user(
            email=email or self.register_data["email"],
            full_name=full_name or self.register_data["full_name"],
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

    def test_register_trims_full_name_and_validates_blank_or_missing_fields(self):
        trimmed_data = self.register_data.copy()
        trimmed_data["full_name"] = "  Nguyen Van A  "
        response = self.client.post(
            "/api/auth/register/", trimmed_data, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["user"]["full_name"], "Nguyen Van A")

        missing = self.client.post("/api/auth/register/", {}, format="json")
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("full_name", missing.data)
        self.assertIn("email", missing.data)
        self.assertIn("password", missing.data)

        blank_fields = {
            "full_name": "   ",
            "email": "   ",
            "password": "",
        }
        blank_res = self.client.post(
            "/api/auth/register/", blank_fields, format="json"
        )
        self.assertEqual(blank_res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("full_name", blank_res.data)
        self.assertIn("email", blank_res.data)
        self.assertIn("password", blank_res.data)

    def test_register_duplicate_email(self):
        self.create_customer()

        response = self.client.post(
            "/api/auth/register/", self.register_data, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)
        self.assertEqual(User.objects.count(), 1)

    def test_register_duplicate_email_case_insensitive(self):
        self.create_customer(email="customer@example.com")

        data = self.register_data.copy()
        data["email"] = "Customer@Example.com"
        response = self.client.post("/api/auth/register/", data, format="json")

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

    def test_register_password_validators_similarity_common_numeric(self):
        weak_passwords = [
            "password123",
            "123456789",
            "customer@example.com",
        ]
        for bad_password in weak_passwords:
            data = self.register_data.copy()
            data["password"] = bad_password
            response = self.client.post("/api/auth/register/", data, format="json")
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn("password", response.data)

        # Similar to email local-part (Django checks username/email by default, not full_name)
        data = self.register_data.copy()
        data["email"] = "handicraftlover@example.com"
        data["password"] = "handicraftlover"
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

    def test_login_validation_and_unknown_email(self):
        unknown = self.client.post(
            "/api/auth/login/",
            {"email": "nonexistent@example.com", "password": self.password},
            format="json",
        )
        self.assertEqual(unknown.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertNotIn("access", unknown.data)

        missing = self.client.post("/api/auth/login/", {}, format="json")
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", missing.data)
        self.assertIn("password", missing.data)

        bad_email = self.client.post(
            "/api/auth/login/",
            {"email": "not-an-email", "password": self.password},
            format="json",
        )
        self.assertEqual(bad_email.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", bad_email.data)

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

    def test_refresh_token_invalid_and_missing(self):
        invalid = self.client.post(
            "/api/auth/refresh/", {"refresh": "invalid.jwt.token"}, format="json"
        )
        self.assertEqual(invalid.status_code, status.HTTP_401_UNAUTHORIZED)

        missing = self.client.post("/api/auth/refresh/", {}, format="json")
        self.assertEqual(missing.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("refresh", missing.data)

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

    def test_domain_user_capabilities_and_invalid_role_permissions(self):
        customer = self.create_customer()
        admin = User.objects.create_admin(
            email="admin2@example.com", full_name="Admin Two", password=self.password
        )

        cust_domain = customer.to_domain_user()
        self.assertEqual(cust_domain.role, UserRole.CUSTOMER)
        self.assertTrue(cust_domain.can_manage_cart())
        self.assertFalse(cust_domain.can_manage_catalog())
        self.assertFalse(cust_domain.can_update_order_status())

        admin_domain = admin.to_domain_user()
        self.assertEqual(admin_domain.role, UserRole.ADMIN)
        self.assertFalse(admin_domain.can_manage_cart())
        self.assertTrue(admin_domain.can_manage_catalog())
        self.assertTrue(admin_domain.can_update_order_status())

        with self.assertRaises(ValueError):
            user_from_role(
                full_name="Bad Role", email="bad@example.com", role="MANAGER"
            )

        # Permissions return False cleanly for users with invalid role strings
        customer.role = "INVALID"
        fake_request = type("Req", (), {"user": customer})()
        self.assertFalse(CanManageCart().has_permission(fake_request, None))
        self.assertFalse(CanManageCatalog().has_permission(fake_request, None))
        self.assertFalse(CanUpdateOrderStatus().has_permission(fake_request, None))

    def test_user_manager_rejects_blank_inputs_and_weak_admin_password(self):
        for kwargs in (
            {"email": "u1@example.com", "full_name": "   ", "password": self.password},
            {"email": "   ", "full_name": "Name", "password": self.password},
            {"email": "u2@example.com", "full_name": "Name", "password": ""},
        ):
            with self.assertRaises(ValueError):
                User.objects.create_user(**kwargs)
            with self.assertRaises(ValueError):
                User.objects.create_admin(**kwargs)

        with self.assertRaises(DjangoValidationError):
            User.objects.create_admin(
                email="weakadmin@example.com",
                full_name="Weak Admin",
                password="123",
            )
