from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import CanManageCart, CanUpdateOrderStatus
from apps.catalog.models import Product
from .models import Order, OrderItem
from .serializers import (
    CheckoutSerializer,
    OrderItemSerializer,
    OrderSerializer,
    OrderStatusUpdateSerializer,
    ProductionStatusUpdateSerializer,
)
from .services import cancel_order, checkout_from_cart


def _is_admin(request, view):
    return CanUpdateOrderStatus().has_permission(request, view)


class CheckoutView(APIView):
    permission_classes = [IsAuthenticated, CanManageCart]

    def post(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order = checkout_from_cart(
            user=request.user,
            recipient_name=serializer.validated_data['recipient_name'],
            recipient_phone=serializer.validated_data['recipient_phone'],
            shipping_address=serializer.validated_data['shipping_address'],
        )
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderListView(generics.ListAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = Order.objects.select_related('user').prefetch_related('items').order_by('-created_at')
        if not _is_admin(self.request, self):
            queryset = queryset.filter(user=self.request.user)

        order_status = self.request.query_params.get('status')
        if order_status:
            queryset = queryset.filter(status=order_status.upper())
        return queryset


class OrderDetailView(generics.RetrieveAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = Order.objects.select_related('user').prefetch_related('items')
        if not _is_admin(self.request, self):
            queryset = queryset.filter(user=self.request.user)
        return queryset


class OrderStatusUpdateView(APIView):
    permission_classes = [IsAuthenticated, CanUpdateOrderStatus]

    @transaction.atomic
    def patch(self, request, pk):
        order = get_object_or_404(Order.objects.select_for_update(), pk=pk)
        serializer = OrderStatusUpdateSerializer(order, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data.get('status', order.status)
        if new_status != order.status:
            if order.status == Order.Status.CANCELLED:
                raise ValidationError({'status': 'Không thể cập nhật đơn hàng đã hủy.'})
            if new_status == Order.Status.CANCELLED:
                order = cancel_order(order=order)
            else:
                serializer.save()
        return Response(OrderSerializer(order).data, status=status.HTTP_200_OK)


class OrderItemProductionUpdateView(APIView):
    permission_classes = [IsAuthenticated, CanUpdateOrderStatus]

    def patch(self, request, pk, item_id):
        item = get_object_or_404(OrderItem, id=item_id, order_id=pk)
        if item.fulfillment_type != Product.FulfillmentType.MADE_TO_ORDER:
            return Response(
                {'detail': 'Chỉ sản phẩm đặt làm (made_to_order) mới cập nhật tiến độ sản xuất.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ProductionStatusUpdateSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(OrderItemSerializer(item).data, status=status.HTTP_200_OK)


class OrderCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        if _is_admin(request, self):
            order = get_object_or_404(Order, pk=pk)
        else:
            order = get_object_or_404(Order, pk=pk, user=request.user)

        cancelled_order = cancel_order(order=order)
        return Response(OrderSerializer(cancelled_order).data, status=status.HTTP_200_OK)