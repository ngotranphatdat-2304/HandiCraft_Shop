from django.conf import settings
from django.db import models
from apps.catalog.models import Product


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Chờ xác nhận'
        PROCESSING = 'processing', 'Đang xử lý'
        SHIPPING = 'shipping', 'Đang giao'
        COMPLETED = 'completed', 'Hoàn thành'
        CANCELLED = 'cancelled', 'Đã hủy'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='orders',
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    recipient_name = models.CharField(max_length=150)
    recipient_phone = models.CharField(max_length=20)
    shipping_address = models.TextField()
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'orders'


class OrderItem(models.Model):
    class ProductionStatus(models.TextChoices):
        NOT_REQUIRED = 'not_required', 'Không cần sản xuất'
        QUEUED = 'queued', 'Chờ làm'
        IN_PROGRESS = 'in_progress', 'Đang làm'
        DONE = 'done', 'Hoàn tất'

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True)
    product_name = models.CharField(max_length=200)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    quantity = models.PositiveIntegerField()
    fulfillment_type = models.CharField(max_length=20, choices=Product.FulfillmentType.choices)
    customization_text = models.TextField(blank=True, default='')
    production_status = models.CharField(
        max_length=20,
        choices=ProductionStatus.choices,
        default=ProductionStatus.NOT_REQUIRED,
    )

    class Meta:
        db_table = 'order_items'