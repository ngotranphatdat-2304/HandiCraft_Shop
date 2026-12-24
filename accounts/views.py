from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from django.contrib.auth import authenticate
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import RegisterSerializer, UserSerializer, LoginSerializer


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

@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):

    serializer = LoginSerializer(
        data=request.data,
        context={"request": request},
    )

    if not serializer.is_valid():
        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )

    user_record = serializer.validated_data["user"]

    refresh_token = RefreshToken.for_user(user_record)
    access_token = refresh_token.access_token

    user_serializer = UserSerializer(user_record)

    response_data = {
        "message": "Đăng nhập thành công.",
        "access": str(access_token),
        "refresh": str(refresh_token),
        "user": user_serializer.data,
    }

    return Response(
        response_data,
        status=status.HTTP_200_OK,
    )

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def profile(request):

    user_record = request.user

    serializer = UserSerializer(user_record)

    return Response(
        serializer.data,
        status=status.HTTP_200_OK,
    )
