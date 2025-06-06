from .models import LinkICanBuild, WorkingLinkRequest
from rest_framework import serializers
from core.utils.domain import is_root_domain, get_domain
from backlinks.models import Backlink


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


class LinkRequestSerializer(serializers.ModelSerializer):
    backlink_on = serializers.SerializerMethodField()
    linking_to = serializers.SerializerMethodField()
    price = serializers.SerializerMethodField()
    anchor_text = serializers.SerializerMethodField()
    directions = serializers.SerializerMethodField()
    type = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    date_accepted = serializers.SerializerMethodField()
    date_rejected = serializers.SerializerMethodField()
    date_built = serializers.SerializerMethodField()

    class Meta:
        model = Backlink
        fields = [
            "uid", "backlink_on", "linking_to", "status", "price", "anchor_text", "directions", "created_at", "type",
            "order_id", "date_built", "date_accepted", "date_rejected"
        ]
    
    def get_backlink_on(self, obj:Backlink):
        if obj.search_result:
            return obj.search_result.url
        return obj.backlink_on
    
    def get_linking_to(self, obj):
        return ""
    
    def get_price(self, obj:Backlink):
        user = self.context["request"].user
        link = LinkICanBuild.objects.filter(author=user, domain=obj.search_result.domain).first()
        return str(link.price)
    
    def get_anchor_text(self, obj:Backlink):
        if obj.search_result:
            anchor_text = obj.search_result.anchor_text
        anchor_text = obj.anchor_text
        return anchor_text
    
    def get_directions(self, obj: Backlink):
        if obj.search_result:
            return obj.search_result.directions
    
    def get_type(self, obj: Backlink):
        if obj.search_result:
            return obj.search_result.ai_search.source.link_type
    
    def get_status(self, obj: Backlink):
        user = self.context["request"].user
        working_link_request = WorkingLinkRequest.objects.filter(author=user, backlink=obj).first()
        if working_link_request:
            return working_link_request.type
        return "Requested"
    
    def get_date_accepted(self, obj: Backlink):
        user = self.context["request"].user
        working_link_request = WorkingLinkRequest.objects.filter(backlink=obj, author=user).first()
        if working_link_request:
            if working_link_request.type == WorkingLinkRequest.TypeEnum.ACCEPTED.value:
                return working_link_request.updated_at.isoformat()
    
    def get_date_rejected(self, obj: Backlink):
        user = self.context["request"].user
        working_link_request = WorkingLinkRequest.objects.filter(backlink=obj, author=user).first()
        if working_link_request:
            if working_link_request.type == WorkingLinkRequest.TypeEnum.REJECTED.value:
                return working_link_request.updated_at.isoformat()
    
    def get_date_built(self, obj: Backlink):
        user = self.context["request"].user
        working_link_request = WorkingLinkRequest.objects.filter(backlink=obj, author=user).first()
        if working_link_request:
            if working_link_request.type == WorkingLinkRequest.TypeEnum.BUILT.value:
                return working_link_request.date_built.isoformat()


class BulkSelectLinkICanBuildSerializer(serializers.Serializer):
    links_i_can_build = serializers.ListField(child=serializers.UUIDField())


class UpdateLinkICanBuildSerializer(serializers.ModelSerializer):
    uid = serializers.UUIDField()
    class Meta:
        model = LinkICanBuild
        fields = ["uid", "price"]


class BulkUpdateLinkICanBuildSerializer(serializers.Serializer):
    links_i_can_build = UpdateLinkICanBuildSerializer(many=True)