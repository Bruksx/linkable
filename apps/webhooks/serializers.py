from rest_framework import serializers
from backlinks.models import RootDomain


class ScrapedSiteSerializer(serializers.Serializer):
    domain = serializers.CharField()
    scraped = serializers.BooleanField()


class ReceiveScrapedWebsiteSerializer(serializers.Serializer):
    sites = ScrapedSiteSerializer(many=True)


class SubmitSearchResultsSerializer(serializers.Serializer):
    generated_phrases = serializers.ListField(child=serializers.CharField(), required=False)
    result = serializers.ListField(required=False)


class UpdateRootDomainSerializer(serializers.ModelSerializer):
    class Meta:
        model = RootDomain
        fields = [
            "urls_found", "urls_crawled", "scrape_status", "time_taken", "started_at", "completed_at",
            "scrape_status", "queue_type",
        ]