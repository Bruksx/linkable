from .models import LinkICanBuild, WorkingLinkRequest, RequestedLink
from rest_framework import serializers
from core.utils.domain import is_root_domain, get_domain
from backlinks.models import Backlink
from backlinks.serializers import ResultSerializer


class CreateLinkICanBuildSerializer(serializers.ModelSerializer):
    class Meta:
        model = LinkICanBuild
        fields = ["site", "price"]
    
    def validate(self, attrs):
        super().validate(attrs)
        site = attrs.get("site")
        """if not is_root_domain(site):
            raise serializers.ValidationError(f"{site} is not a valid domain")"""
        return attrs



class AddLinkIcanBuildSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=LinkICanBuild.TypeEnum.choices())
    restrictions = serializers.ChoiceField(choices=LinkICanBuild.RestrictionEnum.choices())
    links_i_can_build = CreateLinkICanBuildSerializer(many=True, allow_null=False)

    def validate(self, attrs):
        super().validate(attrs)
        if len(attrs["links_i_can_build"]) > 20:
            raise serializers.ValidationError("You can only add up to 20 links at a time")
        return attrs


class LinkICanBuildSerializer(serializers.ModelSerializer):
    class Meta:
        model = LinkICanBuild
        fields = ["uid", "site", "price", "status", "type", "restrictions"]


class BulkSelectLinkICanBuildSerializer(serializers.Serializer):
    links_i_can_build = serializers.ListField(child=serializers.UUIDField())


class UpdateLinkICanBuildSerializer(serializers.ModelSerializer):
    uid = serializers.UUIDField()
    class Meta:
        model = LinkICanBuild
        fields = ["uid", "price"]


class BulkUpdateLinkICanBuildSerializer(serializers.Serializer):
    links_i_can_build = UpdateLinkICanBuildSerializer(many=True)


class LinkRequestSerializer(serializers.ModelSerializer):
    search_result = ResultSerializer()
    link_i_can_build = LinkICanBuildSerializer()
    class Meta:
        model = RequestedLink
        fields = ["uid", "created_at", "date_accepted", "state", "is_new", "search_result", "link_i_can_build"]


class RejectLinkRequestSerializer(serializers.Serializer):
    reason = serializers.CharField(allow_blank=True, allow_null=True)