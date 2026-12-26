from rest_framework import serializers
from .models import Order, OrderItem


class OrderItemSerializer(serializers.ModelSerializer):
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = (
            'id',
            'product',
            'product_name',
            'unit_price',
            'quantity',
            'fulfillment_type',
            'customization_text',
            'production_status',
            'subtotal',
        )

    def get_subtotal(self, obj):
        return obj.unit_price * obj.quantity


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    user_email = serializers.CharField(source='user.email', read_only=True)

    class Meta:
        model = Order
        fields = (
            'id',
            'user',
            'user_email',
            'status',
            'recipient_name',
            'recipient_phone',
            'shipping_address',
            'total_amount',
            'created_at',
            'items',
        )


class CheckoutSerializer(serializers.Serializer):
    recipient_name = serializers.CharField(max_length=255)
    recipient_phone = serializers.CharField(max_length=32)
    shipping_address = serializers.CharField()


class OrderStatusUpdateSerializer(serializers.ModelSerializer):
    status = serializers.ChoiceField(choices=Order.Status.choices)

    class Meta:
        model = Order
        fields = ('status',)


class ProductionStatusUpdateSerializer(serializers.ModelSerializer):
    production_status = serializers.ChoiceField(choices=OrderItem.ProductionStatus.choices)

    class Meta:
        model = OrderItem
        fields = ('production_status',)