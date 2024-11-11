from django.contrib import admin
from .models import UserBacklink, UserSearch, Domain, LinkList, Site, AISearch


# Register your models here.
admin.site.register(UserSearch)
admin.site.register(UserBacklink)
admin.site.register(Domain)
admin.site.register(AISearch)