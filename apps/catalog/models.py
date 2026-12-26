from django.db import models


class Category(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=255, unique=True)
    description = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'categories'
        managed = False

    def __str__(self):
        return self.name


class Product(models.Model):
    class FulfillmentType(models.TextChoices):
        IN_STOCK = 'IN_STOCK', 'In stock'
        CUSTOMIZE_FROM_STOCK = 'CUSTOMIZE_FROM_STOCK', 'Customized from stock'

    id = models.BigAutoField(primary_key=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    price = models.PositiveBigIntegerField()
    fulfillment_type = models.CharField(
        max_length=20,
        choices=FulfillmentType.choices,
        default=FulfillmentType.IN_STOCK,
    )
    lead_time_days = models.PositiveIntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'products'
        managed = False

    def __str__(self):
        return self.name


class StockItem(models.Model):
    product = models.OneToOneField(
        Product,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name='stock_item',
    )
    quantity_available = models.PositiveBigIntegerField(default=0)

    class Meta:
        db_table = 'stock_items'
        managed = False

    def __str__(self):
        return f'{self.product.name} - SL: {self.quantity_available}'
