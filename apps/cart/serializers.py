from decimal import Decimal
from rest_framework import serializers
from apps.catalog.models import Product
from .models import Cart, CartItem


class CartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    unit_price = serializers.DecimalField(
        source='product.price', max_digits=12, decimal_places=2, read_only=True
    )
    fulfillment_type = serializers.CharField(source='product.fulfillment_type', read_only=True)
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = (
            'id',
            'product',
            'product_name',
            'unit_price',
            'fulfillment_type',
            'quantity',
            'customization_text',
            'subtotal',
        )

    def get_subtotal(self, obj):
        return obj.product.price * obj.quantity


class CartItemCreateSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.filter(is_active=True).select_related('stock_item')
    )
    quantity = serializers.IntegerField(min_value=1, default=1)
    customization_text = serializers.CharField(required=False, allow_blank=True, default='')


class CartItemUpdateSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1, required=False)
    customization_text = serializers.CharField(required=False, allow_blank=True)


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_amount = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ('id', 'updated_at', 'items', 'total_amount')

    def get_total_amount(self, obj):
        total = sum(
            (item.product.price * item.quantity for item in obj.items.all()),
            Decimal('0.00'),
        )
        return total