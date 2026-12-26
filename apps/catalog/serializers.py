from django.db import transaction
from rest_framework import serializers
from .models import Category, Product, StockItem


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ('id', 'name', 'description')


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    quantity_available = serializers.IntegerField(min_value=0, required=False)

    class Meta:
        model = Product
        fields = (
            'id',
            'category',
            'category_name',
            'name',
            'description',
            'price',
            'fulfillment_type',
            'lead_time_days',
            'is_active',
            'quantity_available',
        )

    def validate(self, attrs):
        fulfillment_type = attrs.get(
            'fulfillment_type',
            getattr(self.instance, 'fulfillment_type', Product.FulfillmentType.IN_STOCK),
        )
        lead_time_days = attrs.get(
            'lead_time_days',
            getattr(self.instance, 'lead_time_days', None),
        )

        if fulfillment_type == Product.FulfillmentType.CUSTOMIZE_FROM_STOCK and not lead_time_days:
            raise serializers.ValidationError({
                'lead_time_days': 'Products customized from stock must have an estimated lead time greater than 0 days.'
            })
        if fulfillment_type == Product.FulfillmentType.IN_STOCK and lead_time_days is not None:
            raise serializers.ValidationError({
                "lead_time_days": "In-stock products must not have a production lead time.",
            })
        return attrs

    def to_representation(self, instance):
        data = super().to_representation(instance)
        stock = getattr(instance, 'stock_item', None)
        data['quantity_available'] = stock.quantity_available if stock else 0
        return data

    @transaction.atomic
    def create(self, validated_data):
        quantity = validated_data.pop('quantity_available', 0)
        product = Product.objects.create(**validated_data)
        StockItem.objects.create(product=product, quantity_available=quantity)
        return product

    @transaction.atomic
    def update(self, instance, validated_data):
        quantity = validated_data.pop('quantity_available', None)
        product = super().update(instance, validated_data)
        stock, _ = StockItem.objects.get_or_create(product=product)
        if quantity is not None:
            stock.quantity_available = quantity
            stock.save()
        return product


class StockUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockItem
        fields = ('product_id', 'quantity_available')
        read_only_fields = ('product_id',)