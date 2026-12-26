from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from apps.cart.models import Cart
from apps.catalog.models import Product, StockItem
from .models import Order, OrderItem


ALLOWED_ORDER_STATUS_TRANSITIONS = {
    Order.Status.PENDING: {Order.Status.CONFIRMED, Order.Status.CANCELLED},
    Order.Status.CONFIRMED: {Order.Status.SHIPPING},
    Order.Status.SHIPPING: {Order.Status.COMPLETED},
    Order.Status.COMPLETED: set(),
    Order.Status.CANCELLED: set(),
}

ALLOWED_PRODUCTION_STATUS_TRANSITIONS = {
    OrderItem.ProductionStatus.PENDING: {OrderItem.ProductionStatus.IN_PROGRESS},
    OrderItem.ProductionStatus.IN_PROGRESS: {OrderItem.ProductionStatus.FINISHED},
    OrderItem.ProductionStatus.FINISHED: set(),
}


@transaction.atomic
def checkout_from_cart(*, user, recipient_name, recipient_phone, shipping_address):
    # Đồng bộ với CartService: khóa cùng bản ghi User trước khi đọc giỏ.
    user = get_user_model().objects.select_for_update().get(pk=user.pk)
    cart = Cart.objects.filter(user=user).first()
    if not cart or not cart.items.exists():
        raise ValidationError({'detail': 'Giỏ hàng đang trống, không thể đặt hàng.'})

    cart_items = list(cart.items.select_related('product'))

    # Khóa các dòng tồn kho liên quan (sắp xếp theo product_id để tránh deadlock)
    stock_product_ids = sorted({
        item.product_id
        for item in cart_items
        if item.product.fulfillment_type in (
            Product.FulfillmentType.IN_STOCK,
            Product.FulfillmentType.CUSTOMIZE_FROM_STOCK,
        )
    })
    locked_stocks = {
        s.product_id: s
        for s in StockItem.objects.select_for_update().filter(product_id__in=stock_product_ids).order_by('product_id')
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
        elif product.fulfillment_type == Product.FulfillmentType.CUSTOMIZE_FROM_STOCK:
            if not item.customization_text or not item.customization_text.strip():
                raise ValidationError({'detail': f'Vui lòng cung cấp nội dung tùy chỉnh cho sản phẩm "{product.name}".'})
            stock_deductions[product.id] = stock_deductions.get(product.id, 0) + item.quantity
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
            if product.fulfillment_type == Product.FulfillmentType.CUSTOMIZE_FROM_STOCK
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

    # Hoàn lại tồn kho cho IN_STOCK và CUSTOMIZE_FROM_STOCK còn ở trạng thái PENDING
    stock_restores = {}
    for item in order.items.all():
        if not item.product_id:
            continue
        should_restore = item.fulfillment_type == Product.FulfillmentType.IN_STOCK or (
            item.fulfillment_type == Product.FulfillmentType.CUSTOMIZE_FROM_STOCK
            and item.production_status == OrderItem.ProductionStatus.PENDING
        )
        if should_restore:
            stock_restores[item.product_id] = stock_restores.get(item.product_id, 0) + item.quantity

    for product_id, qty in sorted(stock_restores.items()):
        StockItem.objects.filter(product_id=product_id).update(
            quantity_available=F('quantity_available') + qty
        )

    order.status = Order.Status.CANCELLED
    order.save(update_fields=['status'])
    return order


@transaction.atomic
def update_order_status(*, order_id, new_status):
    order = get_object_or_404(
        Order.objects.select_for_update().prefetch_related('items'),
        pk=order_id,
    )
    if new_status is None or new_status == order.status:
        return order

    if order.status == Order.Status.CANCELLED:
        raise ValidationError({'status': 'Không thể cập nhật đơn hàng đã hủy.'})
    if order.status == Order.Status.COMPLETED:
        raise ValidationError({'status': 'Không thể cập nhật đơn hàng đã hoàn thành.'})

    allowed_next = ALLOWED_ORDER_STATUS_TRANSITIONS.get(order.status, set())
    if new_status not in allowed_next:
        raise ValidationError({
            'status': f'Không thể chuyển trạng thái đơn hàng từ {order.status} sang {new_status}.'
        })

    if new_status == Order.Status.CANCELLED:
        return cancel_order(order=order)

    if order.status == Order.Status.CONFIRMED and new_status == Order.Status.SHIPPING:
        has_unfinished_custom = any(
            item.fulfillment_type == Product.FulfillmentType.CUSTOMIZE_FROM_STOCK
            and item.production_status != OrderItem.ProductionStatus.FINISHED
            for item in order.items.all()
        )
        if has_unfinished_custom:
            raise ValidationError({
                'status': 'Không thể chuyển sang đang giao (SHIPPING) khi vẫn còn sản phẩm tùy chỉnh chưa hoàn tất sản xuất (FINISHED).'
            })

    order.status = new_status
    order.save(update_fields=['status'])
    return order


@transaction.atomic
def update_order_item_production_status(*, order_id, item_id, new_production_status):
    order = get_object_or_404(Order.objects.select_for_update(), pk=order_id)
    item = get_object_or_404(OrderItem, id=item_id, order=order)

    if order.status != Order.Status.CONFIRMED:
        raise ValidationError({
            'detail': 'Chỉ được cập nhật tiến độ sản xuất khi đơn hàng đang ở trạng thái đã xác nhận (CONFIRMED).'
        })
    if item.fulfillment_type != Product.FulfillmentType.CUSTOMIZE_FROM_STOCK:
        raise ValidationError({
            'detail': 'Chỉ sản phẩm tùy chỉnh từ mẫu có sẵn (CUSTOMIZE_FROM_STOCK) mới cập nhật tiến độ sản xuất.'
        })

    if new_production_status == item.production_status:
        return item

    allowed_next = ALLOWED_PRODUCTION_STATUS_TRANSITIONS.get(item.production_status, set())
    if new_production_status not in allowed_next:
        raise ValidationError({
            'production_status': f'Không thể chuyển tiến độ sản xuất từ {item.production_status} sang {new_production_status}.'
        })

    item.production_status = new_production_status
    item.save(update_fields=['production_status'])
    return item