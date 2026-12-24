from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.core.validators import validate_email
from django.contrib.auth.password_validation import validate_password
from django.db import models

from .user import UserRole, user_from_role
from .user import User as DomainUser


class UserManager(BaseUserManager):

    def create_user(self, email: str, full_name: str, password: str):
        full_name = full_name.strip()
        email = email.strip()

        if not full_name:
            raise ValueError("Họ tên không được để trống.")
        if not email:
            raise ValueError("Email không được để trống.")
        if not password:
            raise ValueError("Mật khẩu không được để trống.")

        normalized_email = self.normalize_email(email)

        user_record = self.model(
            full_name=full_name,
            email=normalized_email,
            role=UserRole.CUSTOMER.value,
        )

        user_record.set_password(password)
        user_record.save(using=self._db)
        return user_record

    def create_admin(self, email: str, full_name: str, password: str):
        full_name = full_name.strip()
        email = email.strip()

        if not full_name:
            raise ValueError("Họ tên không được để trống.")
        if not email:
            raise ValueError("Email không được để trống.")
        if not password:
            raise ValueError("Mật khẩu không được để trống.")

        normalized_email = self.normalize_email(email)
        validate_email(normalized_email)

        user_record = self.model(
            full_name=full_name,
            email=normalized_email,
            role=UserRole.ADMIN.value,
        )

        validate_password(password, user=user_record)

        user_record.set_password(password)
        user_record.save(using=self._db)
        return user_record


class User(AbstractBaseUser):

    class Role(models.TextChoices):
        CUSTOMER = UserRole.CUSTOMER.value, "Khách hàng"
        ADMIN = UserRole.ADMIN.value, "Quản trị viên"

    id = models.BigAutoField(primary_key=True)
    full_name = models.CharField(max_length=255)
    email = models.EmailField(
        max_length=254,
        unique=True,
    )
    password = models.CharField(
        max_length=255,
        db_column="password_hash",
    )
    role = models.CharField(
        max_length=8,
        choices=Role.choices,
        default=Role.CUSTOMER,
    )

    last_login = None
    is_staff = False

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        db_table = "users"
        managed = False

    def __str__(self) -> str:
        return self.email

    def to_domain_user(self) -> DomainUser:
        return user_from_role(
            full_name=self.full_name,
            email=self.email,
            role=self.role,
        )