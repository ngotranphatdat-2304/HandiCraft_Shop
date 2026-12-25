from abc import ABC, abstractmethod
from enum import StrEnum


class UserRole(StrEnum):
    CUSTOMER = "CUSTOMER"
    ADMIN = "ADMIN"

class AbcUser(ABC):
    @property
    @abstractmethod
    def role(self) -> UserRole:
        pass
    @abstractmethod
    def can_manage_catalog(self) -> bool:
        pass
    @abstractmethod
    def can_update_order_status(self) -> bool:
        pass
    @abstractmethod
    def can_manage_cart(self) -> bool:
        pass

class User(AbcUser):
    def __init__(self, full_name: str, email: str):
        full_name = full_name.strip()
        email = email.strip()

        if not full_name:
            raise ValueError("Họ tên không được để trống.")
        if not email:
            raise ValueError("Email không được để trống.")

        self.__full_name = full_name
        self.__email = email

    @property
    def full_name(self) -> str:
        return self.__full_name
    @property
    def email(self) -> str:
        return self.__email


class Customer(User):
    @property
    def role(self) -> UserRole:
        return UserRole.CUSTOMER
    def can_manage_catalog(self) -> bool:
        return False
    def can_update_order_status(self) -> bool:
        return False
    def can_manage_cart(self) -> bool:
        return True


class Admin(User):
    @property
    def role(self) -> UserRole:
        return UserRole.ADMIN
    def can_manage_catalog(self) -> bool:
        return True
    def can_update_order_status(self) -> bool:
        return True
    def can_manage_cart(self) -> bool:
        return False   


def user_from_role(*, full_name: str, email: str, role: str) -> User:
    user_classes = {
        UserRole.CUSTOMER: Customer,
        UserRole.ADMIN: Admin,
    }
    user_class = user_classes[UserRole(role)]
    return user_class(full_name=full_name, email=email)