from rest_framework.response import Response
from rest_framework import serializers


class ValidateSerializerMixin:
    def validate_serializer(self, request):
        self.get_serializer()
        serializer: serializers.Serializer = self.serializer_class(data=request.data)
        if not serializer.is_valid():
            raise serializers.ValidationError(serializer.errors)

        return serializer.validated_data