from rest_framework import serializers


class NameUIDSerializer(serializers.Serializer):
    uid = serializers.UUIDField()
    name = serializers.CharField()