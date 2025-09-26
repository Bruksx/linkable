from django.contrib import admin
from .models import User, UserPlan, Role, Interest, Discovery, Transaction, UserPlan

class UserPlanAdmin(admin.ModelAdmin):
    list_display = ["created_at", "user", "plan", "type", "next_billing_date"]
    ordering = ["-created_at"]

# Register your models here.
admin.site.register(User)
admin.site.register(Role)
admin.site.register(Interest)
admin.site.register(Discovery)
admin.site.register(Transaction)
admin.site.register(UserPlan, UserPlanAdmin)