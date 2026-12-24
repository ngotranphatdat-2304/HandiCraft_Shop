from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True, default='')

    class Meta:
        db_table = 'categories'

    def __str__(self):
        return self.name


class Product(models.Model):
    class FulfillmentType(models.TextChoices):
        IN_STOCK = 'in_stock', 'Có sẵn'
        MADE_TO_ORDER = 'made_to_order', 'Đặt làm'

    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default='')
    price = models.DecimalField(max_digits=12, decimal_places=2)
    fulfillment_type = models.CharField(
        max_length=20,
        choices=FulfillmentType.choices,
        default=FulfillmentType.IN_STOCK,
    )
    lead_time_days = models.PositiveIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'products'

    def __str__(self):
        return self.name


class StockItem(models.Model):
    product = models.OneToOneField(
        Product,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name='stock_item',
    )
    quantity_available = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'stock_items'

    def __str__(self):
        return f'{self.product.name} - SL: {self.quantity_available}'
