from rest_framework.permissions import BasePermission


class CanManageCatalog(BasePermission):

    message = "Bạn không có quyền quản lý danh mục và sản phẩm."

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False
        try:
            domain_user = request.user.to_domain_user()
        except ValueError:
            return False
        
        return domain_user.can_manage_catalog()


class CanUpdateOrderStatus(BasePermission):

    message = "Bạn không có quyền cập nhật trạng thái đơn hàng."

    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        try:
            domain_user = request.user.to_domain_user()
        except ValueError:
            return False
        
        return domain_user.can_update_order_status()

class CanManageCart(BasePermission):

    message = "Bạn không có quyền sử dụng giỏ hàng."

    def has_permission(self, request, view):

        if not request.user.is_authenticated:
            return False
        try:
            domain_user = request.user.to_domain_user()
        except ValueError:
            return False

        return domain_user.can_manage_cart()