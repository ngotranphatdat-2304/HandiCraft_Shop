from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator


class Cart(models.Model):

    id = models.BigAutoField(primary_key=True)

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cart"
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "carts"
        managed = False

    def __str__(self):
        return f"Cart {self.id} - User {self.user_id}"


class CartItem(models.Model):

    id = models.BigAutoField(primary_key=True)

    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name="items"
    )

    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.PROTECT,
        related_name="cart_items"
    )

    quantity = models.PositiveBigIntegerField(
        validators=[MinValueValidator(1)]
    )

    customization_text = models.TextField(
        null=True,
        blank=True
    )

    class Meta:
        db_table = "cart_items"
        managed = False

    def __str__(self):
        return f"{self.product.name} - Quantity: {self.quantity}"