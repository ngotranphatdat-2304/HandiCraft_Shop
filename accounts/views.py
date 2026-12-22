from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .serializers import RegisterSerializer, UserSerializer


@api_view(["POST"])
@permission_classes([AllowAny])

def register(request):

    serializer = RegisterSerializer(data=request.data)

    if not serializer.is_valid():
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    user_record = serializer.save()

    user_serializer = UserSerializer(user_record)

    response_data = {
        "message": "Đăng ký tài khoản thành công.",
        "user": user_serializer.data,
    }

    return Response(
        response_data,
        status=status.HTTP_201_CREATED,
    )