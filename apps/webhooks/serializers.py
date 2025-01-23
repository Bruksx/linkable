from rest_framework import serializers


class ScrapedSiteSerializer(serializers.Serializer):
    domain = serializers.CharField()
    scraped = serializers.BooleanField()


class ReceiveScrapedWebsiteSerializer(serializers.Serializer):
    sites = ScrapedSiteSerializer(many=True)


class SubmitSearchResultsSerializer(serializers.Serializer):
    results = serializers.JSONField()