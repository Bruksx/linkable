from rest_framework import serializers
from drf_extra_fields.fields import Base64ImageField


class CreateCommentSerializer(serializers.Serializer):
    search_result_uid = serializers.UUIDField(required=False, allow_null=True)
    backlink_uid = serializers.UUIDField(required=False, allow_null=True)
    text = serializers.CharField(
        required=False, 
        allow_null=True,
    )
    attachments = serializers.ListField(
        child=Base64ImageField(), 
        required=False, 
        allow_empty=True,
    )

    class Meta:
        ref_name = "CreateComment2"

    def validate(self, attrs):
        if not attrs.get("search_result_uid") and not attrs.get("backlink_uid"):
            raise serializers.ValidationError("one of 'search_result_uid' or 'backlink_uid' must be provided")
        if not attrs.get("text") and not attrs.get("attachments"):
            raise serializers.ValidationError("one of 'text' or 'attachments' must be provided")
        return attrs


class GetCommentSerialier(serializers.Serializer):
    search_result_uid = serializers.UUIDField(required=False, allow_null=True)
    backlink_uid = serializers.UUIDField(required=False, allow_null=True)

    def validate(self, attrs):
        if not attrs.get("search_result_uid") and not attrs.get("backlink_uid"):
            raise serializers.ValidationError("one of 'search_result_uid' or 'backlink_uid' must be provided")
        return attrs


class PatchCommentSerializer(serializers.Serializer):
    text = serializers.CharField(
        required=False, 
        allow_null=True, 
    )
    attachments = serializers.ListField(
        child=Base64ImageField(), 
        required=False, 
        allow_empty=True,
    )

    def validate(self, attrs):
        if not attrs.get("text") and not attrs.get("attachments"):
            raise serializers.ValidationError("one of 'text' or 'attachments' must be provided")
        return attrs


class PutCommentSerializer(serializers.Serializer):
    text = serializers.CharField(
        required=False, 
        allow_null=True, 
    )
    attachment_uids = serializers.ListField(
        child=serializers.UUIDField(), 
        required=False, 
        allow_empty=True,
    )
    attachments = serializers.ListField(
        child=Base64ImageField(), 
        required=False, 
        allow_empty=True,
    )

    def validate(self, attrs):
        if not attrs.get("text") and not attrs.get("attachments"):
            raise serializers.ValidationError("one of 'text' or 'attachments' must be provided")
        return attrs