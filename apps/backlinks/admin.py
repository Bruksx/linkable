from django.contrib import admin
from .models import UserBacklink, UserSearch


# Register your models here.
admin.site.register(UserSearch)
admin.site.register(UserBacklink)