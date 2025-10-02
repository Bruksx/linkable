from django.contrib import admin
from .models import (
    Backlink, Domain, LinkList, Site, AISearch, Website, SearchResult, ResultSentence, UserSearch, UserBacklink, 
    UserWebsite, RootDomain, StarredSearch, Collaborator, UserBacklinkCheck, Comment
)
from .enums import BacklinkStatus
from django.contrib import messages
from .service import create_domain_and_root


class UserSiteAdmin(admin.ModelAdmin):
    list_display = ("user", "site", "is_used")

    def full_name(self, obj):
        return obj.full_name()

class AISearchAdmin(admin.ModelAdmin):
    list_display = ("user", "primary_keyword", "status", "page_url")
    ordering = ("user",)


class DomainAdmin(admin.ModelAdmin):
    list_display = ("address", "root", "status", "root__scrape_status")
    search_fields = ("address", "root__address")


class SiteAdmin(admin.ModelAdmin):
    search_fields = ("domain__address", "url", )
    list_display = ("link_list__user", "domain", "created_at",)
    list_filter = ("link_list__user", "created_at", )


class RootDomainAdmin(admin.ModelAdmin):
    list_display = ("address", "is_blocked_for_authors", "scrape_status", "created_at")
    ordering = ("-created_at", )
    search_fields = ("address", )


class UserBacklinkCheckAdmin(admin.ModelAdmin):
    list_display = ("user", )


def update_to_not_run(modeladmin, request, queryset):
    updated = queryset.update(status=BacklinkStatus.CHECK_NOT_RUN.value, check_count=0)
    modeladmin.message_user(
        request,
        f"{updated} item(s) marked as not run.",
        messages.SUCCESS
    )

def update_backlink_domain(modeladmin, request, queryset):
    for backlink in queryset:
        _, domain = create_domain_and_root(backlink.backlink_on)
        backlink.backlink_on_domain = domain
        backlink.save()
    modeladmin.message_user(
        request,
        "updated domains.",
        messages.SUCCESS
    )
    
class BacklinkAdmin(admin.ModelAdmin):
    list_display = ("user", "linking_to", "backlink_on", "status", "check_count", "anchor_text", "last_check")
    list_per_page = 200
    actions = (update_to_not_run, update_backlink_domain)


class SearchResultAdmin(admin.ModelAdmin):
    list_display = ("created_at", "ai_search", "url", "site", "price", "website", )
    search_fields = ("ai_search__primary_keyword", "url", "site__domain__address", "uid")


# Register your models here.
admin.site.register(Domain, DomainAdmin)
admin.site.register(AISearch, AISearchAdmin)
admin.site.register(Website)
admin.site.register(SearchResult, SearchResultAdmin)
admin.site.register(Backlink, BacklinkAdmin)
admin.site.register(Site, SiteAdmin)
admin.site.register(LinkList)
admin.site.register(ResultSentence)
admin.site.register(UserWebsite)
admin.site.register(UserSearch)
admin.site.register(UserBacklink)
admin.site.register(RootDomain, RootDomainAdmin)
admin.site.register(StarredSearch)
admin.site.register(Collaborator)
admin.site.register(UserBacklinkCheck, UserBacklinkCheckAdmin)
admin.site.register(Comment)