from django.contrib import admin
from .models import WebhookRequest

class WebhookrequestAdmin(admin.ModelAdmin):
    ordering = ["updated_at"]
    list_display = ["created_at", "method", "endpoint"]


# Register your models here.
admin.site.register(WebhookRequest, WebhookrequestAdmin)