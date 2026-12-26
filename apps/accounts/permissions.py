from rest_framework.permissions import BasePermission


class CanManageCatalog(BasePermission):

    message = "You do not have permission to manage categories and products."

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False
        try:
            domain_user = request.user.to_domain_user()
        except ValueError:
            return False
        
        return domain_user.can_manage_catalog()


class CanUpdateOrderStatus(BasePermission):

    message = "You do not have permission to update order statuses."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        try:
            domain_user = request.user.to_domain_user()
        except ValueError:
            return False
        
        return domain_user.can_update_order_status()

class CanManageCart(BasePermission):

    message = "You do not have permission to manage the cart."

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False
        try:
            domain_user = request.user.to_domain_user()
        except ValueError:
            return False

        return domain_user.can_manage_cart()