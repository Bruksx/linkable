from rest_framework import serializers


class NameUIDSerializer(serializers.Serializer):
    uid = serializers.UUIDField()
    name = serializers.CharField()



class CustomDecimalField(serializers.DecimalField):
    def to_internal_value(self, data):
        if data == "":
            return None
        return super().to_internal_value(data)