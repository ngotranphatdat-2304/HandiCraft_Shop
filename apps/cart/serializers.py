from rest_framework import serializers

class CartItemSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    product_id = serializers.IntegerField(read_only=True)
    product_name = serializers.CharField(
        source="product.name",
        read_only=True
    )
    unit_price = serializers.IntegerField(
        source="product.price",
        read_only=True
    )
    quantity = serializers.IntegerField(read_only=True)
    customization_text = serializers.CharField(
        allow_null=True,
        read_only=True
    )

    subtotal = serializers.SerializerMethodField()

    def get_subtotal(self, obj):
        return int(obj.product.price * obj.quantity)


class CartSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)
    items = CartItemSerializer(
        many=True,
        read_only=True
    )
    total_price = serializers.SerializerMethodField()

    def get_total_price(self, obj):

        total_price = 0

        for item in obj.items.all():
            subtotal = item.product.price * item.quantity
            total_price = total_price + subtotal

        return int(total_price)


class AddCartItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(
        min_value=1
    )
    quantity = serializers.IntegerField(
        min_value=1
    )
    customization_text = serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=True,
        trim_whitespace=True,
        default=None
    )

    def validate_customization_text(self, value):
        if value is None:
            return None
        if value == "":
            return None
        return value

class UpdateCartItemSerializer(serializers.Serializer):

    quantity = serializers.IntegerField(
        min_value=1,
        max_value=1000000,
        required=False
    )
    customization_text = serializers.CharField(
        required=False,
        allow_null=True,
        allow_blank=True,
        trim_whitespace=True
    )
    def validate_customization_text(self, value):
        if value is None:
            return None
        if value == "":
            return None
        return value

    def validate(self, attrs):
        if not attrs:
            raise serializers.ValidationError(
                "Please provide at least one field to update."
            )
        return attrs