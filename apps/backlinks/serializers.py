from rest_framework import serializers
from .models import Website, LinkList, Site, AISearch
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
        fields = ["uid", "url", "name", "industry", "company_name", "is_removed"]


class SiteSerializer(serializers.ModelSerializer):
    url = serializers.URLField(required=True)
    cost = serializers.DecimalField(required=True, max_digits=11, decimal_places=2)
    class Meta:
        model = Site
        fields = ["uid", "url", "cost"]


class CreateLinkedListSerializer(serializers.ModelSerializer):
    sites = SiteSerializer(many=True, required=False)
    class Meta:
        model = LinkList
        fields = ["uid", "name", "sites"]


class LinkedListSerializer(serializers.ModelSerializer):
    sites = serializers.SerializerMethodField()
    site_count = serializers.SerializerMethodField()
    class Meta:
        model = LinkList
        fields = ["uid", "name", "site_count", "sites"]
    
    def get_sites(self, obj:LinkList):
        print("here")
        sites = Site.objects.filter(link_list=obj)
        print(sites)
        return SiteSerializer(sites, many=True).data
    
    def get_site_count(self, obj:LinkList):
        return obj.site_set.count()


class CreateAISearchSerializer(serializers.ModelSerializer):
    website_uid = serializers.UUIDField()
    source_uid = serializers.UUIDField()
    class Meta:
        model = AISearch
        fields = ["uid", "website_uid", "source_uid", "primary_keyword", "page_url"]


class AISearchSerializer(serializers.ModelSerializer):
    source = NameUIDSerializer()
    website = NameUIDSerializer()
    class Meta:
        model = AISearch
        fields = ["uid", "primary_keyword", "page_url", "status", "created_at", "source", "website"]



class AISearchDashboardSerializer(serializers.ModelSerializer):
    backlink_opportunities = serializers.SerializerMethodField()
    class Meta:
        model = AISearch
        fields = ["uid", "primary_keyword", "backlink_opportunities"]
    
    def get_backlink_opportunities(self, obj):
        return 0