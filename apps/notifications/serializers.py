from rest_framework import serializers
from .models import Notification
from backlinks.models import  AISearch, Website, SearchResult
from backlinks.serializers import CollaboratorSerializer
from accounts.models import User


class SenderSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['uid', 'first_name', 'last_name']


class NotificationWebsiteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Website
        fields = ["uid", "url", "name"]


class NotificationAISearch(serializers.ModelSerializer):
    website = NotificationWebsiteSerializer()
    class Meta:
        model = AISearch
        fields = ["uid", "page_url", "primary_keyword", "website"] 


class NotificationSearchResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = SearchResult
        fields = ["uid", "url"]


class NotificationSerializer(serializers.ModelSerializer):
    sender = SenderSerializer(read_only=True)
    ai_search = NotificationAISearch()
    collaborator = CollaboratorSerializer()
    search_result = NotificationSearchResultSerializer()

    class Meta:
        model = Notification
        fields = [
            'uid', 'text', 'type', 'is_read', 'is_archived', 'created_at', 'sender', 'ai_search', 'collaborator',
            'search_result',
        ]


class UpdateNotificationsSerializer(serializers.Serializer):
    notification_uids = serializers.ListField(child=serializers.UUIDField())