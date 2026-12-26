from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F
from rest_framework.exceptions import ValidationError

from apps.cart.models import Cart
from apps.catalog.models import Product, StockItem
from .models import Order, OrderItem


@transaction.atomic
def checkout_from_cart(*, user, recipient_name, recipient_phone, shipping_address):
    # Đồng bộ với CartService: khóa cùng bản ghi User trước khi đọc giỏ.
    user = get_user_model().objects.select_for_update().get(pk=user.pk)
    cart = Cart.objects.filter(user=user).first()
    if not cart or not cart.items.exists():
        raise ValidationError({'detail': 'Giỏ hàng đang trống, không thể đặt hàng.'})

    cart_items = list(cart.items.select_related('product'))

    # Khóa các dòng tồn kho liên quan (sắp xếp theo product_id để tránh deadlock)
    in_stock_ids = sorted({
        item.product_id
        for item in cart_items
        if item.product.fulfillment_type == Product.FulfillmentType.IN_STOCK
    })
    locked_stocks = {
        s.product_id: s
        for s in StockItem.objects.select_for_update().filter(product_id__in=in_stock_ids).order_by('product_id')
    }

    # Kiểm tra hợp lệ toàn bộ sản phẩm trước khi trừ kho
    stock_deductions = {}
    for item in cart_items:
        product = item.product
        if not product.is_active:
            raise ValidationError({'detail': f'Sản phẩm "{product.name}" hiện đã ngừng bán.'})

        if item.quantity <= 0:
            raise ValidationError({'detail': f'Số lượng sản phẩm "{product.name}" không hợp lệ.'})

        if product.fulfillment_type == Product.FulfillmentType.IN_STOCK:
            if item.customization_text is not None:
                raise ValidationError({'detail': f'Sản phẩm "{product.name}" có sẵn không hỗ trợ tùy chỉnh.'})
            stock_deductions[product.id] = stock_deductions.get(product.id, 0) + item.quantity
        elif product.fulfillment_type == Product.FulfillmentType.MADE_TO_ORDER:
            if not item.customization_text or not item.customization_text.strip():
                raise ValidationError({'detail': f'Vui lòng cung cấp nội dung tùy chỉnh cho sản phẩm "{product.name}".'})
        else:
            raise ValidationError({'detail': f'Loại sản phẩm "{product.name}" không hợp lệ.'})

    for product_id, total_qty in stock_deductions.items():
        stock = locked_stocks.get(product_id)
        available = stock.quantity_available if stock else 0
        if total_qty > available:
            product_name = next(i.product.name for i in cart_items if i.product_id == product_id)
            raise ValidationError({
                'detail': f'Sản phẩm "{product_name}" chỉ còn {available} sản phẩm trong kho.'
            })

    # Trừ tồn kho bằng F() expression
    for product_id, total_qty in stock_deductions.items():
        StockItem.objects.filter(product_id=product_id).update(
            quantity_available=F('quantity_available') - total_qty
        )

    # Tính tổng tiền & tạo Order
    total_amount = sum(
        (item.product.price * item.quantity for item in cart_items),
        0,
    )
    order = Order.objects.create(
        user=user,
        status=Order.Status.PENDING,
        recipient_name=recipient_name,
        recipient_phone=recipient_phone,
        shipping_address=shipping_address,
        total_amount=total_amount,
    )

    # Tạo OrderItem (snapshot tên, giá, loại hàng tại thời điểm đặt)
    order_items = []
    for item in cart_items:
        product = item.product
        prod_status = (
            OrderItem.ProductionStatus.PENDING
            if product.fulfillment_type == Product.FulfillmentType.MADE_TO_ORDER
            else None
        )
        order_items.append(
            OrderItem(
                order=order,
                product=product,
                product_name=product.name,
                unit_price=product.price,
                quantity=item.quantity,
                fulfillment_type=product.fulfillment_type,
                customization_text=item.customization_text,
                production_status=prod_status,
            )
        )
    OrderItem.objects.bulk_create(order_items)

    # Xóa sạch giỏ hàng sau khi đặt thành công
    cart.items.all().delete()
    cart.save(update_fields=['updated_at'])

    return Order.objects.prefetch_related('items').get(pk=order.pk)


@transaction.atomic
def cancel_order(*, order):
    # Khóa bản ghi đơn hàng để tránh hủy trùng
    order = Order.objects.select_for_update().prefetch_related('items').get(pk=order.pk)

    if order.status != Order.Status.PENDING:
        raise ValidationError({
            'detail': 'Chỉ có thể hủy đơn hàng khi đang ở trạng thái chờ xác nhận (PENDING).'
        })

    # Hoàn lại tồn kho cho các món IN_STOCK
    for item in order.items.all():
        if item.fulfillment_type == Product.FulfillmentType.IN_STOCK and item.product_id:
            StockItem.objects.filter(product_id=item.product_id).update(
                quantity_available=F('quantity_available') + item.quantity
            )

    order.status = Order.Status.CANCELLED
    order.save(update_fields=['status'])
    return order