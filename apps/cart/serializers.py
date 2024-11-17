from rest_framework import serializers
from accounts.models import CartItem
from backlinks.models import SearchResult


class CartSearchResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = SearchResult
        fields = ["uid", "url"]

class CartItemSerializer(serializers.ModelSerializer):
    search_result = CartSearchResultSerializer()
    class Meta:
        model = CartItem
        fields = ["uid", "search_result"]