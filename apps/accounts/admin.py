from django.contrib import admin
from .models import User, UserPlan, Role, Interest, Discovery, Transaction


# Register your models here.
admin.site.register(User)
admin.site.register(UserPlan)
admin.site.register(Role)
admin.site.register(Interest)
admin.site.register(Discovery)
admin.site.register(Transaction)