from rest_framework import serializers
from .models import User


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
        fields = ["first_name", "last_name", "email", "token"]

    def get_token(self, obj):
        return obj.get_token()


class ResetPasswordSerializer(serializers.Serializer):
    password = serializers.CharField()
    token = serializers.CharField()
