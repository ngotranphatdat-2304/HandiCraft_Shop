from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import CanManageCart
from .models import Cart
from .serializers import CartSerializer, CartItemSerializer, AddCartItemSerializer, UpdateCartItemSerializer
from .services import CartService, CartServiceError, CartItemNotFound


@api_view(["GET"])
@permission_classes([IsAuthenticated, CanManageCart])
def test_cart_permission(request):

    return Response(
        {
            "message": "Bạn có quyền sử dụng giỏ hàng.",
            "user_id": request.user.id,
            "role": request.user.role
        },
        status=status.HTTP_200_OK
    )

@api_view(["GET"])
@permission_classes([IsAuthenticated, CanManageCart])
def get_cart(request):

    cart_record = Cart.objects.filter(
        user=request.user
    ).prefetch_related(
        "items__product"
    ).first()

    if cart_record is None:

        response_data = {
            "id": None,
            "updated_at": None,
            "items": [],
            "total_price": "0.00"
        }

        return Response(
            response_data,
            status=status.HTTP_200_OK
        )

    serializer = CartSerializer(cart_record)

    return Response(
        serializer.data,
        status=status.HTTP_200_OK
    )

@api_view(["POST", "DELETE"])
@permission_classes([IsAuthenticated, CanManageCart])
def cart_items(request):

    # Xử lý DELETE
    if request.method == "DELETE":
        CartService.clear_cart(
            user=request.user
        )
        return Response(
            status=status.HTTP_204_NO_CONTENT
        )

    # Xử lý POST
    serializer = AddCartItemSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    product_id = serializer.validated_data["product_id"]
    quantity = serializer.validated_data["quantity"]
    customization_text = serializer.validated_data["customization_text"]

    try:
        cart_item, item_created = CartService.add_item(
            user=request.user,
            product_id=product_id,
            quantity=quantity,
            customization_text=customization_text
        )
    except CartServiceError as error:
        return Response(
            {"detail": str(error)},
            status=status.HTTP_400_BAD_REQUEST
        )

    response_serializer = CartItemSerializer(cart_item)

    if item_created:
        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED
        )
    return Response(
        response_serializer.data,
        status=status.HTTP_200_OK
    )

@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated, CanManageCart])
def cart_item_detail(request, item_id):

    # Xử lý DELETE
    if request.method == "DELETE":
        try:
            CartService.delete_item(
                user=request.user,
                item_id=item_id
            )
        except CartItemNotFound as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_404_NOT_FOUND
            )
        return Response(
            status=status.HTTP_204_NO_CONTENT
        )

    # Xử lý PATCH
    serializer = UpdateCartItemSerializer(
        data=request.data
    )

    if not serializer.is_valid():
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )
    try:
        cart_item = CartService.update_item(
            user=request.user,
            item_id=item_id,
            changes=serializer.validated_data
        )
    except CartItemNotFound as error:
        return Response(
            {"detail": str(error)},
            status=status.HTTP_404_NOT_FOUND
        )
    except CartServiceError as error:
        return Response(
            {"detail": str(error)},
            status=status.HTTP_400_BAD_REQUEST
        )

    response_serializer = CartItemSerializer(
        cart_item
    )

    return Response(
        response_serializer.data,
        status=status.HTTP_200_OK
    )

    