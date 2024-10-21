from rest_framework import serializers
from .models import User
from admin_users.models import Subscription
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
    plan = serializers.CharField()
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "role", "plan", "stripe_customer_id", "profile_picture", "token"]

    def get_token(self, obj):
        return obj.get_token()


class UserProfileSerializer(serializers.ModelSerializer):
    token = serializers.SerializerMethodField()
    plan = serializers.CharField()
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "role", "plan", "stripe_customer_id", "profile_picture"]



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
    plan = serializers.CharField()
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "profile_picture", "plan"]


class SubScriptionSerializer(serializers.ModelSerializer):
    is_active = serializers.SerializerMethodField()
    class Meta:
        model = Subscription
        fields = ["uid", "plan", "price_per_month", "searches_per_month", "sites_on_linked_list", "is_active"]
    
    def get_is_active(self, obj):
        user = self.context.get("request").user
        return user.plan == obj


class AttachPaymentMethodSerializer(serializers.Serializer):
    payment_method_id = serializers.CharField(required=True)