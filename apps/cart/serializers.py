from rest_framework import serializers

class CartItemSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    product_id = serializers.IntegerField(read_only=True)
    product_name = serializers.CharField(
        source="product.name",
        read_only=True
    )
    unit_price = serializers.DecimalField(
        source="product.price",
        max_digits=21,
        decimal_places=2,
        read_only=True
    )
    quantity = serializers.IntegerField(read_only=True)
    customization_text = serializers.CharField(
        allow_null=True,
        read_only=True
    )

    subtotal = serializers.SerializerMethodField()

    def get_subtotal(self, obj):
        subtotal = obj.product.price * obj.quantity
        return format(subtotal, ".2f")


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

        return format(total_price, ".2f")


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
                "Vui lòng cung cấp dữ liệu cần cập nhật."
            )
        return attrs