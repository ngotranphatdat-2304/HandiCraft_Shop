from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product
from .models import Cart, CartItem
from .serializers import (
    CartItemCreateSerializer,
    CartItemSerializer,
    CartItemUpdateSerializer,
    CartSerializer,
)


def _check_stock(product, requested_qty):
    """Kiểm tra tồn kho nếu là sản phẩm có sẵn (in_stock)."""
    if product.fulfillment_type == Product.FulfillmentType.IN_STOCK:
        stock = getattr(product, 'stock_item', None)
        available = stock.quantity_available if stock else 0
        if requested_qty > available:
            return f'Sản phẩm "{product.name}" chỉ còn {available} sản phẩm trong kho.'
    return None


class CartDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        cart = Cart.objects.prefetch_related('items__product').get(pk=cart.pk)
        serializer = CartSerializer(cart)
        return Response(serializer.data, status=status.HTTP_200_OK)


class CartItemCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CartItemCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        product = serializer.validated_data['product']
        quantity = serializer.validated_data['quantity']
        customization_text = serializer.validated_data['customization_text'].strip()

        cart, _ = Cart.objects.get_or_create(user=request.user)

        existing_item = CartItem.objects.filter(
            cart=cart,
            product=product,
            customization_text=customization_text,
        ).first()

        new_qty = (existing_item.quantity + quantity) if existing_item else quantity
        stock_error = _check_stock(product, new_qty)
        if stock_error:
            return Response({'detail': stock_error}, status=status.HTTP_400_BAD_REQUEST)

        if existing_item:
            existing_item.quantity = new_qty
            existing_item.save(update_fields=['quantity'])
            item = existing_item
            http_status = status.HTTP_200_OK
        else:
            item = CartItem.objects.create(
                cart=cart,
                product=product,
                quantity=quantity,
                customization_text=customization_text,
            )
            http_status = status.HTTP_201_CREATED

        cart.save(update_fields=['updated_at'])
        return Response(CartItemSerializer(item).data, status=http_status)


class CartItemDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request, item_id):
        return self._update_item(request, item_id)

    def patch(self, request, item_id):
        return self._update_item(request, item_id)

    def _update_item(self, request, item_id):
        item = get_object_or_404(
            CartItem.objects.select_related('cart', 'product__stock_item'),
            id=item_id,
            cart__user=request.user,
        )

        serializer = CartItemUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        new_qty = serializer.validated_data.get('quantity', item.quantity)
        stock_error = _check_stock(item.product, new_qty)
        if stock_error:
            return Response({'detail': stock_error}, status=status.HTTP_400_BAD_REQUEST)

        item.quantity = new_qty
        if 'customization_text' in serializer.validated_data:
            item.customization_text = serializer.validated_data['customization_text'].strip()
        item.save()

        item.cart.save(update_fields=['updated_at'])
        return Response(CartItemSerializer(item).data, status=status.HTTP_200_OK)

    def delete(self, request, item_id):
        item = get_object_or_404(CartItem, id=item_id, cart__user=request.user)
        cart = item.cart
        item.delete()
        cart.save(update_fields=['updated_at'])
        return Response(status=status.HTTP_204_NO_CONTENT)