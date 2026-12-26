from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers
from django.contrib.auth import authenticate

from .models import User


class UserSerializer(serializers.Serializer):
    """Chuyển đối tượng User Django thành dữ liệu trả về cho client."""

    id = serializers.IntegerField(read_only=True)
    full_name = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)
    role = serializers.CharField(read_only=True)


class RegisterSerializer(serializers.Serializer):
    """Kiểm tra dữ liệu đăng ký và tạo tài khoản khách hàng."""

    full_name = serializers.CharField(
        max_length=255,
        required=True,
        allow_blank=False,
        trim_whitespace=True,
    )

    email = serializers.EmailField(
        max_length=254,
        required=True,
        allow_blank=False,
    )

    password = serializers.CharField(
        required=True,
        allow_blank=False,
        trim_whitespace=False,
        write_only=True,
    )

    def validate_email(self, value):
        normalized_email = User.objects.normalize_email(value)

        email_exists = User.objects.filter(
            email__iexact=normalized_email
        ).exists()

        if email_exists:
            raise serializers.ValidationError("This email is already in use.")

        return normalized_email

    def validate(self, attrs):
        if "role" in self.initial_data:
            raise serializers.ValidationError({
                "role": "You cannot specify a role during registration."
            })
        
        full_name = attrs["full_name"]
        email = attrs["email"]
        password = attrs["password"]

        # Đối tượng tạm trong bộ nhớ để Django kiểm tra mật khẩu
        # dựa trên thông tin tài khoản và các validator đã cấu hình.
        temporary_user = User(
            full_name=full_name,
            email=email,
        )

        try:
            validate_password(password, user=temporary_user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({
                "password": error.messages,
            })

        return attrs

    def create(self, validated_data):
        full_name = validated_data["full_name"]
        email = validated_data["email"]
        password = validated_data["password"]

        try:
            with transaction.atomic():
                user_record = User.objects.create_user(
                    email=email,
                    full_name=full_name,
                    password=password,
                )
        except IntegrityError:
            # Hai request có thể cùng vượt qua validate_email().
            # Kiểm tra lại nếu database từ chối INSERT do email đã tồn tại.
            email_exists = User.objects.filter(
                email__iexact=email
            ).exists()

            if email_exists:
                raise serializers.ValidationError({
                    "email": "This email is already in use.",
                })

            # Không che giấu những lỗi toàn vẹn dữ liệu khác.
            raise

        return user_record


class LoginSerializer(serializers.Serializer):

    email = serializers.EmailField(
        max_length=254,
        required=True,
        allow_blank=False,
    )

    password = serializers.CharField(
        required=True,
        allow_blank=False,
        trim_whitespace=False,
        write_only=True,
    )

    def validate(self, attrs):
        email = attrs["email"]
        password = attrs["password"]

        user_record = authenticate(
            request=self.context.get("request"),
            username=email,
            password=password,
        )

        if user_record is None:
            raise serializers.ValidationError(
                "Incorrect email or password."
            )

        attrs["user"] = user_record

        return attrs

