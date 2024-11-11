from django.contrib import admin
from .models import UserBacklink, UserSearch, Domain, LinkList, Site


# Register your models here.
admin.site.register(UserSearch)
admin.site.register(UserBacklink)
admin.site.register(Domain)