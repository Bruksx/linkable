from django.contrib import admin
from .models import (
    Backlink, Domain, LinkList, Site, AISearch, Website, SearchResult, ResultSentence, UserSearch, UserBacklink, UserWebsite,
    UserSite
)

class UserSiteAdmin(admin.ModelAdmin):
    list_display = ("user", "site", "is_used")  # Adding extra columns

    def full_name(self, obj):
        return obj.full_name()


# Register your models here.
admin.site.register(Domain)
admin.site.register(AISearch)
admin.site.register(Website)
admin.site.register(SearchResult)
admin.site.register(Backlink)
admin.site.register(Site)
admin.site.register(LinkList)
admin.site.register(ResultSentence)
admin.site.register(UserWebsite)
admin.site.register(UserSearch)
admin.site.register(UserBacklink)
admin.site.register(UserSite, UserSiteAdmin)