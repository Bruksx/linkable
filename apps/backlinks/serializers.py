from rest_framework import serializers
from .models import Website
from core.serializers import NameUIDSerializer


class CreateWebsiteSerializer(serializers.ModelSerializer):
    industry_uid = serializers.UUIDField()
    url = serializers.URLField()

    class Meta:
        model = Website
        fields = ["url", "name", "industry_uid", "company_name"]


class UpdateWebsiteSerializer(serializers.ModelSerializer):
    industry_uid = serializers.UUIDField()
    url = serializers.URLField()

    class Meta:
        model = Website
        fields = ["url", "name", "industry_uid", "company_name"]


class WebsiteSerializer(serializers.ModelSerializer):
    industry = NameUIDSerializer()
    class Meta:
        model = Website
        fields = ["uid", "url", "name", "industry", "company_name"]