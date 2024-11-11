from rest_framework.response import Response
from rest_framework import serializers


class ValidateSerializerMixin:
    def validate_serializer(self, request, attribute="data"):
        self.get_serializer()
        serializer: serializers.Serializer = self.serializer_class(data= getattr(request, attribute))
        if not serializer.is_valid():
            raise serializers.ValidationError(serializer.errors)

        return serializer.validated_data