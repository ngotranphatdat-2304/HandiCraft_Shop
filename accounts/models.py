from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models

from .user import Customer, UserRole, user_from_role
from .user import User as DomainUser


class UserManager(BaseUserManager):
    def create_user(self, email: str, full_name: str, password: str):
        if not password:
            raise ValueError("Mật khẩu không được để trống.")

        customer = Customer(full_name=full_name, email=email)
        normalized_email = self.normalize_email(customer.email)

        # self.model là lớp User Django được gắn với manager này
        user_record = self.model(
            full_name=customer.full_name,
            email=normalized_email,
            role=customer.role.value,
        )

        user_record.set_password(password)
        user_record.save(using=self._db)
        return user_record


class User(AbstractBaseUser):
    class Role(models.TextChoices):
        CUSTOMER = UserRole.CUSTOMER.value, "Khách hàng"
        ADMIN = UserRole.ADMIN.value, "Quản trị viên"

    id = models.BigAutoField(primary_key=True)
    full_name = models.CharField(max_length=255)
    email = models.EmailField(max_length=254, unique=True)
    password = models.CharField(max_length=255, db_column="password_hash")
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