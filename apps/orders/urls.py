from django.urls import path
from .views import (
    CheckoutView,
    OrderCancelView,
    OrderDetailView,
    OrderItemProductionUpdateView,
    OrderListView,
    OrderStatusUpdateView,
)

urlpatterns = [
    path('checkout/', CheckoutView.as_view(), name='order-checkout'),
    path('', OrderListView.as_view(), name='order-list'),
    path('<int:pk>/', OrderDetailView.as_view(), name='order-detail'),
    path('<int:pk>/status/', OrderStatusUpdateView.as_view(), name='order-status-update'),
    path(
        '<int:pk>/items/<int:item_id>/production/',
        OrderItemProductionUpdateView.as_view(),
        name='order-item-production-update',
    ),
    path('<int:pk>/cancel/', OrderCancelView.as_view(), name='order-cancel'),
]