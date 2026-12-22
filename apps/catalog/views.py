from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminRole
from .models import Category, Product, StockItem
from .serializers import CategorySerializer, ProductSerializer, StockUpdateSerializer


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all().order_by('id')
    serializer_class = CategorySerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [AllowAny()]
        return [IsAdminRole()]


class ProductViewSet(viewsets.ModelViewSet):
    serializer_class = ProductSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [AllowAny()]
        return [IsAdminRole()]

    def get_queryset(self):
        queryset = Product.objects.select_related('category', 'stock_item').order_by('id')

        user = self.request.user
        is_admin = bool(user and user.is_authenticated and (user.role == 'admin' or user.is_superuser))
        if not is_admin:
            queryset = queryset.filter(is_active=True)

        category_id = self.request.query_params.get('category')
        if category_id:
            queryset = queryset.filter(category_id=category_id)

        fulfillment_type = self.request.query_params.get('fulfillment_type')
        if fulfillment_type:
            queryset = queryset.filter(fulfillment_type=fulfillment_type)

        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
            )

        return queryset

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=['is_active'])

    @action(detail=True, methods=['patch'], url_path='stock', permission_classes=[IsAdminRole])
    def update_stock(self, request, pk=None):
        product = self.get_object()
        if product.fulfillment_type != Product.FulfillmentType.IN_STOCK:
            return Response(
                {'detail': 'Chỉ sản phẩm có sẵn (in_stock) mới quản lý tồn kho.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        stock_item, _ = StockItem.objects.get_or_create(product=product)
        serializer = StockUpdateSerializer(stock_item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)