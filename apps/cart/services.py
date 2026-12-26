from django.contrib.auth import get_user_model
from django.db import transaction

from apps.catalog.models import Product, StockItem

from .models import Cart, CartItem


class CartServiceError(Exception):
    pass
class CartItemNotFound(CartServiceError):
    pass

class CartService:
    @staticmethod
    @transaction.atomic
    def add_item(user, product_id: int, quantity: int, customization_text: str | None = None):

        # 1. Kiểm tra số lượng
        max_quantity = 1000000
        if quantity <= 0 or quantity > max_quantity:
            raise CartServiceError(
                "Invalid product quantity."
            )

        # 2. Kiểm tra sản phẩm
        product = Product.objects.filter(
            id=product_id
        ).first()

        if product is None:
            raise CartServiceError(
                "Product not found."
            )
        if not product.is_active:
            raise CartServiceError(
                "This product is no longer available for sale."
            )

        # 3. Kiểm tra loại sản phẩm
        fulfillment_type = product.fulfillment_type
        if fulfillment_type == Product.FulfillmentType.IN_STOCK:
            if customization_text is not None:
                raise CartServiceError(
                    "In-stock products do not support customization."
                )
        elif fulfillment_type == Product.FulfillmentType.CUSTOMIZE_FROM_STOCK:
            if not customization_text:
                raise CartServiceError(
                    "Please provide customization instructions."
                )
        else:
            raise CartServiceError(
                "Invalid product fulfillment type."
            )

        # 4. Khóa User và tìm hoặc tạo Cart
        User = get_user_model()
        locked_user = User.objects.select_for_update().get(
            id=user.id
        )
        cart, cart_created = Cart.objects.get_or_create(
            user=locked_user
        )

        # 5. Tìm CartItem trùng lặp
        existing_items = CartItem.objects.filter(
            cart=cart,
            product=product
        ).order_by("id")

        cart_item = None
        current_quantity = 0

        for item in existing_items:
            current_quantity = current_quantity + item.quantity

            if cart_item is None:
                if item.customization_text == customization_text:
                    cart_item = item

        # 6. Kiểm tra tồn kho
        if fulfillment_type in (
            Product.FulfillmentType.IN_STOCK,
            Product.FulfillmentType.CUSTOMIZE_FROM_STOCK,
        ):
            stock_item = StockItem.objects.filter(
                product=product
            ).first()

            if stock_item is None:
                raise CartServiceError(
                    "Stock information not found."
                )

            requested_quantity = current_quantity + quantity

            if requested_quantity > stock_item.quantity_available:
                raise CartServiceError(
                    "Requested quantity exceeds available stock."
                )

        # 7. Tạo hoặc cập nhật CartItem
        if cart_item is None:
            cart_item = CartItem.objects.create(
                cart=cart,
                product=product,
                quantity=quantity,
                customization_text=customization_text
            )
            item_created = True
        else:
            new_quantity = cart_item.quantity + quantity
            if new_quantity > max_quantity:
                raise CartServiceError(
                    "Product quantity exceeds the allowed limit."
                )

            cart_item.quantity = new_quantity

            cart_item.save(
                update_fields=["quantity"]
            )
            item_created = False

        # 8. Cập nhật thời gian giỏ hàng
        cart.save(update_fields=["updated_at"])

        return cart_item, item_created

    @staticmethod
    @transaction.atomic
    def update_item(user, item_id: int, changes: dict):

        # 1. Khóa User
        User = get_user_model()
        locked_user = User.objects.select_for_update().get(
            id=user.id
        )

        # 2. Tìm CartItem thuộc người dùng
        cart_item = CartItem.objects.filter(
            id=item_id,
            cart__user=locked_user
        ).select_related(
            "cart",
            "product"
        ).first()

        if cart_item is None:
            raise CartItemNotFound(
                "Cart item not found."
            )

        # 3. Xác định giá trị sau cập nhật
        new_quantity = changes.get(
            "quantity",
            cart_item.quantity
        )

        new_customization_text = changes.get(
            "customization_text",
            cart_item.customization_text
        )

        if new_quantity <= 0 or new_quantity > 1000000:
            raise CartServiceError(
                "Invalid product quantity."
            )

        # 4. Kiểm tra sản phẩm
        product = cart_item.product
        if not product.is_active:
            raise CartServiceError(
                "This product is no longer available for sale."
            )

        # 5. Kiểm tra loại sản phẩm
        fulfillment_type = product.fulfillment_type
        if fulfillment_type == Product.FulfillmentType.IN_STOCK:
            if new_customization_text is not None:
                raise CartServiceError(
                    "In-stock products do not support customization."
                )
        elif fulfillment_type == Product.FulfillmentType.CUSTOMIZE_FROM_STOCK:
            if not new_customization_text:
                raise CartServiceError(
                    "Please provide customization instructions."
                )
        else:
            raise CartServiceError(
                "Invalid product fulfillment type."
            )

        # 6. Kiểm tra các CartItem cùng sản phẩm
        other_items = CartItem.objects.filter(
            cart=cart_item.cart,
            product=product
        ).exclude(
            id=cart_item.id
        )

        other_quantity = 0

        for item in other_items:
            other_quantity = other_quantity + item.quantity

            if new_customization_text != cart_item.customization_text:
                if item.customization_text == new_customization_text:
                    raise CartServiceError(
                        "These customization instructions already exist for this product in the cart."
                    )

        # 7. Kiểm tra tồn kho
        if fulfillment_type in (
            Product.FulfillmentType.IN_STOCK,
            Product.FulfillmentType.CUSTOMIZE_FROM_STOCK,
        ):

            stock_item = StockItem.objects.filter(
                product=product
            ).first()

            if stock_item is None:
                raise CartServiceError(
                    "Stock information not found."
                )

            requested_quantity = other_quantity + new_quantity

            if requested_quantity > stock_item.quantity_available:
                raise CartServiceError(
                    "Requested quantity exceeds available stock."
                )

        # 8. Cập nhật CartItem
        cart_item.quantity = new_quantity
        cart_item.customization_text = new_customization_text
        cart_item.save(
            update_fields=[
                "quantity",
                "customization_text"
            ]
        )

        # 9. Cập nhật thời gian Cart
        cart_item.cart.save(
            update_fields=["updated_at"]
        )
        return cart_item


    @staticmethod
    @transaction.atomic
    def delete_item(user, item_id: int):

        # 1. Khóa User
        User = get_user_model()
        locked_user = User.objects.select_for_update().get(
            id=user.id
        )

        # 2. Tìm CartItem thuộc người dùng
        cart_item = CartItem.objects.filter(
            id=item_id,
            cart__user=locked_user
        ).select_related("cart").first()

        if cart_item is None:
            raise CartItemNotFound(
                "Cart item not found."
            )

        # 3. Lấy Cart chứa CartItem
        cart = cart_item.cart

        # 4. Xóa CartItem
        cart_item.delete()

        # 5. Cập nhật thời gian giỏ hàng
        cart.save(
            update_fields=["updated_at"]
        )

    @staticmethod
    @transaction.atomic
    def clear_cart(user):

        # 1. Khóa User
        User = get_user_model()
        locked_user = User.objects.select_for_update().get(
            id=user.id
        )

        # 2. Tìm Cart của người dùng
        cart = Cart.objects.filter(
            user=locked_user
        ).first()

        if cart is None:
            return

        # 3. Xóa toàn bộ CartItem
        deleted_count, deleted_details = cart.items.all().delete()

        # 4. Cập nhật thời gian giỏ hàng
        if deleted_count > 0:
            cart.save(
                update_fields=["updated_at"]
            )