from rest_framework import serializers
from .models import User
from drf_extra_fields.fields import Base64ImageField


class EmailInputSerializer(serializers.Serializer):
    email = serializers.CharField()


class CreateAccountSerializer(serializers.ModelSerializer):
    otp = serializers.CharField()
    first_name = serializers.CharField(required=True)
    last_name = serializers.CharField(required=True)

    class Meta:
        model = User
        fields = ["first_name", "last_name", "otp", "email", "password"]
    

class AuthUserSerializer(serializers.ModelSerializer):
    token = serializers.SerializerMethodField()
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "role", "token"]

    def get_token(self, obj):
        return obj.get_token()


class ResetPasswordSerializer(serializers.Serializer):
    password = serializers.CharField()
    token = serializers.CharField()


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField()


class UpdateAccountSerializer(serializers.ModelSerializer):
    new_password = serializers.CharField(required=False)
    profile_picture = Base64ImageField()
    class Meta:
        model = User
        fields = ["first_name", "last_name", "profile_picture", "password", "new_password"]


class UserDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "profile_picture"]