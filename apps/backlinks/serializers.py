from rest_framework import serializers
from .models import (
    Website, LinkList, Site, AISearch, SearchResult, ResultSentence, Backlink, Folder, Collaborator, StarredSearch,
    Attachment, Comment
)
from django.db.models import OuterRef
from accounts.models import User
from core.serializers import NameUIDSerializer
from .enums import SearchType, CartTypes, ExistingBacklinkTypes
from drf_extra_fields.fields import Base64ImageField
from core.utils.domain import get_domain, get_root_domain
from core.serializers import CustomDecimalField
from django.db.models import Q
from authors.models import LinkICanBuild, RequestedLink


class CreateWebsiteSerializer(serializers.ModelSerializer):
    #industry_uid = serializers.UUIDField(required=False)
    icon = Base64ImageField(required=False)

    class Meta:
        model = Website
        fields = ["url", "name", "company_name", "icon"]


class UpdateWebsiteSerializer(serializers.ModelSerializer):
    industry_uid = serializers.UUIDField()
    url = serializers.URLField()

    class Meta:
        model = Website
        fields = ["url", "name", "industry_uid", "company_name"]


class WebsiteSerializer(serializers.ModelSerializer):
    industry = NameUIDSerializer()
    searches = serializers.SerializerMethodField()
    backlinks = serializers.SerializerMethodField()

    class Meta:
        model = Website
        fields = [
            "uid", "url", "name", "industry", "company_name", "is_removed", "searches", "backlinks", "state", "icon",
            "author_access_state"
        ]
    
    def get_searches(self, obj):
        return AISearch.objects.filter(website=obj).count()
    
    def get_backlinks(self, obj):
        return Backlink.objects.filter(search_result__ai_search__website=obj).count()


class LinkListMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = LinkList
        fields = ["uid", "name", "no_restrictions", "home_page_only", "blog_post_only", "link_type"]


class SiteSerializer(serializers.ModelSerializer):
    #url = serializers.URLField(required=True)
    cost = serializers.DecimalField(required=False, max_digits=11, decimal_places=2, allow_null=True)
    domain = serializers.CharField(required=False)

    class Meta:
        model = Site
        fields = ["uid", "url", "cost", "domain"]


class SiteDetailSerializer(SiteSerializer):
    link_list = LinkListMiniSerializer()
    status = serializers.SerializerMethodField()
    domain = serializers.CharField()
    class Meta:
        model = Site
        fields = ["uid", "url", "cost", "status", "link_list", "domain", "created_at"]

    def get_status(self, obj):
        return obj.computed_status



class CreateLinkedListSerializer(serializers.ModelSerializer):
    sites = SiteSerializer(many=True, required=False)
    class Meta:
        model = LinkList
        fields = ["uid", "name", "sites", "no_restrictions", "home_page_only", "blog_post_only", "link_type",]


class LinkedListSerializer(serializers.ModelSerializer):
    sites = serializers.SerializerMethodField()
    site_count = serializers.SerializerMethodField()
    class Meta:
        model = LinkList
        fields = ["uid", "name", "site_count", "no_restrictions", "home_page_only", "blog_post_only", "link_type", "sites"]
    
    def get_sites(self, obj:LinkList):
        sites = Site.objects.filter(link_list=obj)
        return SiteSerializer(sites, many=True).data
    
    def get_site_count(self, obj:LinkList):
        return obj.site_set.count()


class CreateAISearchSerializer(serializers.ModelSerializer):
    website_uid = serializers.UUIDField()
    source_uid = serializers.UUIDField(required=False, allow_null=True)
    generated_phrases = serializers.ListField(required=False)
    class Meta:
        model = AISearch
        fields = ["uid", "website_uid", "source_uid", "page_url", "generated_phrases", "primary_keyword", "generated_phrases"]


class SentenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResultSentence
        fields = ["uid", "highlight_link", "complete_sentence"]


class AttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attachment
        fields = ['uid', 'image']



class ResultSerializer(serializers.ModelSerializer):
    sentences = serializers.SerializerMethodField()
    is_requirements_edited = serializers.SerializerMethodField()
    available_author = serializers.SerializerMethodField()
    sent_author_request = serializers.SerializerMethodField()
    backlink_exists_on_page = serializers.SerializerMethodField()
    price = serializers.SerializerMethodField()
    backlink_exists = serializers.SerializerMethodField()
    attachments = AttachmentSerializer(many=True, read_only=True, source='attachment_set')
    has_comment = serializers.SerializerMethodField()
    your_link = serializers.SerializerMethodField()

    class Meta:
        model = SearchResult
        fields = [
            "uid", "url", "your_link", "backlink_exists", "backlink_exists_on_page","available_author", "anchor_text", 
            "directions", "type", "price", "is_requirements_edited", "sent_author_request", "sentences", "attachments",
            "has_comment", 
        ]
    
    def get_sentences(self, obj):
        sentences = ResultSentence.objects.filter(search_result=obj)
        return SentenceSerializer(sentences, many=True).data
    
    def get_is_added_to_cart(self, obj: SearchResult):
        return obj.cartitem_set.filter(search_result__pk=obj.pk).exists()

    def get_is_requirements_edited(self, obj: SearchResult):
        return bool(obj.anchor_text or obj.directions)
    
    def get_backlink_exists_on_domain(self, obj: SearchResult):
        if hasattr(obj, "same_domain"):
            return obj.same_domain
        return Backlink.objects.filter(
                    Q(user=obj.ai_search.user) &  
                    Q(Q(backlink_on_domain=obj.domain) | Q(search_result__domain=obj.domain))
                ).exists()
    
    def get_backlink_exists_on_page(self, obj: SearchResult):
        if hasattr(obj, "same_page"):
            return obj.same_page
        return Backlink.objects.filter(
                    Q(user=obj.ai_search.user) &  
                    Q(backlink_on=obj.url)
                ).exists()
    
    def get_price(self, obj: SearchResult):
        if obj.price:
            return str(obj.price)
        if obj.url:
            root_address = get_root_domain(obj.url)
            site = Site.objects.filter(domain__root__address=root_address, link_list=obj.ai_search.source).first()
            if site:
                if site.cost:
                    return str(site.cost)
    
    def get_backlink_exists(self, obj: SearchResult):
        if hasattr(obj, "same_domain"):
            return obj.same_domain
        return Backlink.objects.filter(
                    Q(user=obj.ai_search.user) &  
                    Q(Q(backlink_on_domain=obj.domain) | Q(search_result__domain=obj.domain))
                ).exists()
    
    def get_available_author(self, obj: SearchResult):
        if not obj.ai_search.source:
            root_domain_url = get_root_domain(obj.url)
            return LinkICanBuild.objects.exclude(
                    author=obj.ai_search.user,
                ).filter(
                    domain__root__address=root_domain_url,
                    status=LinkICanBuild.StatusEnum.ACCEPTED.value,
                ).exists()
        return False
    
    def get_sent_author_request(self, obj: SearchResult):
        return RequestedLink.objects.filter(
            search_result=obj
        ).exists()
    
    def get_has_comment(self, obj: SearchResult):
        if hasattr(obj, "has_comments"):
            return obj.has_comments
        return Comment.objects.filter(search_result=obj).exists()
    
    def get_your_link(self, obj: SearchResult):
        if not obj.your_link:
            return obj.ai_search.page_url
        return obj.your_link


class WebsiteMiniSerializer(serializers.ModelSerializer):
    class Meta:
        model = Website
        fields = ["uid", "name", "company_name", "is_removed", "url"]


class CollaboratorSerializer(serializers.ModelSerializer):
    first_name = serializers.SerializerMethodField()
    last_name = serializers.SerializerMethodField()
    email = serializers.SerializerMethodField()
    user_uid = serializers.SerializerMethodField()
    
    class Meta:
        model = Collaborator
        fields = ["uid", "email", "is_accepted", "first_name", "last_name", "user_uid", "type"]

    def get_first_name(self, obj: Collaborator):
        if obj.user:
            return obj.user.first_name
    
    def get_last_name(self, obj: Collaborator):
        if obj.user:
            return obj.user.last_name
    
    def get_email(self, obj: Collaborator):
        if obj.user:
            return obj.user.email
        return obj.email
    
    def get_user_uid(self, obj: Collaborator):
        if obj.user:
            return str(obj.user.uid)

class FolderMinSerializer(serializers.ModelSerializer):

    class Meta:
        model = Folder
        fields = ["uid", "name"]


class AISearchSerializer(serializers.ModelSerializer):
    source = NameUIDSerializer()
    website = WebsiteMiniSerializer()
    opportunities = serializers.SerializerMethodField()
    interests = serializers.SerializerMethodField()
    interested = serializers.SerializerMethodField()
    not_interested = serializers.SerializerMethodField()
    collaborators = serializers.SerializerMethodField()
    is_starred = serializers.SerializerMethodField()
    folder = FolderMinSerializer()
    is_author_type = serializers.SerializerMethodField()

    class Meta:
        model = AISearch
        fields = [
            "uid", "primary_keyword", "page_url", "status", "created_at", "source", "website", "opportunities", 
            "interests", "interested", "not_interested", "created_at", "state", "screenshot", "generated_phrases",
            "collaborators", "is_starred", "folder", "is_author_type"
        ]
    
    def get_opportunities(self, obj):
        return SearchResult.objects.filter(ai_search=obj, is_interested=None).count()
    
    def get_interests(self, obj):
        return SearchResult.objects.filter(ai_search=obj, is_interested=True).count()
    
    def get_interested(self, obj):
        return SearchResult.objects.filter(ai_search=obj, is_interested=True).count()
    
    def get_not_interested(self, obj):
        return SearchResult.objects.filter(ai_search=obj, is_interested=False).count()
    
    def get_is_starred(self, obj:AISearch):
        request = self.context["request"]
        user = request.user
        collaborator = Collaborator.objects.filter(user=user, ai_search=obj).first()
        return StarredSearch.objects.filter(collaborator=collaborator, ai_search=obj).exists()
    
    def get_collaborators(self, obj:AISearch):
        collaborators = Collaborator.objects.filter(ai_search=obj)
        return CollaboratorSerializer(collaborators, many=True).data
    
    def get_is_author_type(self, obj:AISearch):
        return obj.source == None
    

class AISearchResultsSerializer(AISearchSerializer):
    results = serializers.SerializerMethodField()
    generated_phrases = serializers.SerializerMethodField()

    class Meta:
        model = AISearch
        fields = [
            "uid", "primary_keyword", "generated_phrases", "page_url", "status", "created_at", "source", "website", 
            "results", "added_to_backlinks",
        ]
    
    def get_results(self, obj:AISearch):
        results = SearchResult.objects.filter(ai_search=obj)
        return ResultSerializer(results, many=True).data
    
    def get_generated_phrases(self, obj:AISearch):
        results = obj.results
        if results:
            return results.get("generated_phrases")
    


class AISearchDashboardSerializer(serializers.ModelSerializer):
    backlink_opportunities = serializers.SerializerMethodField()
    class Meta:
        model = AISearch
        fields = ["uid", "primary_keyword", "backlink_opportunities"]
    
    def get_backlink_opportunities(self, obj):
        return SearchResult.objects.filter(ai_search=obj).count()


class AISearchFilterSerializer(serializers.Serializer):
    shopping_cart = serializers.ChoiceField(choices=CartTypes.choices(), required=False)
    type = serializers.ChoiceField(choices=SearchType.choices(), required=False)
    status = serializers.ChoiceField(
        choices=["All", "Starred", "Not Starred"],
        required=False,
    )
    sort_by = serializers.ChoiceField(
        choices=["newest to oldest", "oldest to newest", "last modified"],
        required=False,
    )


class AddToCartSerializer(serializers.Serializer):
    anchor_text = serializers.CharField(required=True)
    directions = serializers.CharField(required=False)


class UpdateSearchResultSerializer(serializers.Serializer):
    anchor_text = serializers.CharField(required=False)
    directions = serializers.CharField(required=False)
    attachments = serializers.ListField(child=Base64ImageField(), required=False)


class AddManyToCartSerializer(serializers.Serializer):
    search_result_uids = serializers.ListField(child=serializers.UUIDField(), required=True)
    anchor_text = serializers.CharField(required=True)
    directions = serializers.CharField(required=False)


class BacklinkSerializer(serializers.ModelSerializer):
    anchor_text = serializers.SerializerMethodField()
    directions = serializers.SerializerMethodField()
    backlink_on = serializers.SerializerMethodField()
    linking_to = serializers.SerializerMethodField()
    attachments = serializers.SerializerMethodField()
    created_by = serializers.SerializerMethodField()
    search_result_uid = serializers.SerializerMethodField()
    ai_search_uid = serializers.SerializerMethodField()

    class Meta:
        model = Backlink
        fields = [
            "uid", "order_id", "status", "anchor_text", "directions", "price", "backlink_on", "linking_to",
            "attachments", "created_at", "search_result_uid", "ai_search_uid", "created_by",
        ]
    
    def get_search_result_uid(self, obj:Backlink):
        if obj.search_result:
            return str(obj.search_result.uid)
        
    def get_ai_search_uid(self, obj:Backlink):
        if obj.search_result:
            if obj.search_result.ai_search:
                return str(obj.search_result.ai_search.uid)

    def get_anchor_text(self, obj: Backlink):
        if obj.search_result:
            return obj.search_result.anchor_text
        return obj.anchor_text
    
    def get_directions(self, obj: Backlink):
        if obj.search_result:
            return obj.search_result.directions
    
    def get_backlink_on(self, obj: Backlink):
        if obj.search_result:
            return obj.search_result.url
        return obj.backlink_on
    
    def get_linking_to(self, obj: Backlink):
        if obj.search_result:
            return obj.search_result.ai_search.page_url
        return obj.linking_to
    
    def get_attachments(self, obj: Backlink):
        attachments = Attachment.objects.filter(
            Q(backlink=obj) |
            (
                Q(backlink__search_result=obj.search_result) &
                ~Q(backlink__search_result=None)
            )
        )
        return AttachmentSerializer(attachments, many=True).data
    
    def get_created_by(self, obj:Backlink):
        if obj.search_result:
            return "AI Link Finder"
        else:
            return "Added By User"



class UpdateSearchResultsSerializer(serializers.Serializer):
    search_result_uids = serializers.ListField(
        child = serializers.UUIDField(),
        required=True
    )


class PauseWebsiteSerializer(serializers.Serializer):
    is_removed = serializers.BooleanField()


class FolderSerializer(serializers.ModelSerializer):
    search_count = serializers.SerializerMethodField()

    class Meta:
        model = Folder
        fields = ["uid", "name", "search_count"]
    
    def get_search_count(self, obj):
        return AISearch.objects.filter(folder=obj).count()
    

class DeleteFolderSerializer(serializers.Serializer):
    folder_uids = serializers.ListField(child=serializers.UUIDField())


class FolderContentSerializer(serializers.Serializer):
    ai_search_uids = serializers.ListField(child=serializers.UUIDField())


class MutateAISearchesSerializer(serializers.Serializer):
    ai_search_uids = serializers.ListField(child=serializers.UUIDField())


class AddCollabouratorSerializer(serializers.Serializer):
    email = serializers.EmailField()


class GeneratePhraseSerializer(serializers.Serializer):
    primary_keyword = serializers.CharField()
    landing_page = serializers.CharField()


class CreateCommentSerializer(serializers.Serializer):
    text = serializers.CharField()
    attachments = serializers.ListField(child=Base64ImageField())


class CommentUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["uid", "email", "first_name", "last_name"]


class CommentSerializer(serializers.ModelSerializer):
    attachments = AttachmentSerializer(many=True, source="attachment_set")
    user = CommentUserSerializer()

    class Meta:
        model = Comment
        fields = ["uid", "type", "text", "attachments", "created_at", "user"]


class CreateBacklinkSerializer(serializers.Serializer):
    backlink_on = serializers.URLField()
    linking_to = serializers.URLField()
    anchor_text = serializers.CharField(allow_null=True, required=False, allow_blank=True)
    price = serializers.DecimalField(required=False, max_digits=11, decimal_places=2, allow_null=True)


class CreateBacklinkListSerializer(serializers.Serializer):
    backlinks = serializers.ListField(child=CreateBacklinkSerializer())


class AddScreenshotsSerializer(serializers.Serializer):
    screenshots = serializers.ListField(child=Base64ImageField())
    search_result_uid = serializers.UUIDField(required=False, allow_null=True)
    backlink_uid = serializers.UUIDField(required=False, allow_null=True)

    def validate(self, attrs):
        if not attrs.get("backlink_uid") and not attrs.get("search_result_uid"):
            raise serializers.ValidationError("one of 'search_result_uid' or 'backlink_uid' is required")
        return attrs


class DeleteBacklinkSerializer(serializers.Serializer):
    backlink_uids = serializers.ListField(child=serializers.UUIDField())


class PutUpdateSearchResultSerializer(serializers.Serializer):
    anchor_text = serializers.CharField()
    directions = serializers.CharField(allow_null=True, allow_blank=True)
    your_link = serializers.URLField()
    price = CustomDecimalField(max_digits=11, decimal_places=2)
    attachments = serializers.ListField(child=Base64ImageField(), required=False)


class PatchUpdateSearchResultSerializer(serializers.Serializer):
    anchor_text = serializers.CharField(required=False, allow_null=True, allow_blank=True)
    directions = serializers.CharField(allow_null=True, allow_blank=True, required=False)
    your_link = serializers.URLField()
    price = CustomDecimalField(max_digits=11, decimal_places=2, required=False, allow_null=True)
    attachments = serializers.ListField(child=Base64ImageField(), required=False)