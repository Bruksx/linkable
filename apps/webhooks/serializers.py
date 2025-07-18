from rest_framework import serializers


class ScrapedSiteSerializer(serializers.Serializer):
    domain = serializers.CharField()
    scraped = serializers.BooleanField()


class ReceiveScrapedWebsiteSerializer(serializers.Serializer):
    sites = ScrapedSiteSerializer(many=True)


class SubmitSearchResultsSerializer(serializers.Serializer):
    generated_phrases = serializers.ListField(child=serializers.CharField(), required=False)
    result = serializers.ListField(required=False)