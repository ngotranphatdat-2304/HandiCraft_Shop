from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from apps.catalog.models import Product


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending confirmation'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        SHIPPING = 'SHIPPING', 'Shipping'
        COMPLETED = 'COMPLETED', 'Completed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='orders',
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    recipient_name = models.CharField(max_length=255)
    recipient_phone = models.CharField(max_length=32)
    shipping_address = models.TextField()
    total_amount = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'orders'
        managed = False


class OrderItem(models.Model):
    class ProductionStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending production'
        IN_PROGRESS = 'IN_PROGRESS', 'In progress'
        FINISHED = 'FINISHED', 'Finished'

    id = models.BigAutoField(primary_key=True)
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    product_name = models.CharField(max_length=255)
    unit_price = models.PositiveBigIntegerField()
    quantity = models.PositiveBigIntegerField(validators=[MinValueValidator(1)])
    fulfillment_type = models.CharField(max_length=20, choices=Product.FulfillmentType.choices)
    customization_text = models.TextField(blank=True, null=True)
    production_status = models.CharField(
        max_length=11,
        choices=ProductionStatus.choices,
        blank=True,
        null=True,
    )

    class Meta:
        db_table = 'order_items'
        managed = False