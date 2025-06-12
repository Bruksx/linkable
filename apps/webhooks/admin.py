from django.contrib import admin
from .models import WebhookRequest

class WebhookrequestAdmin(admin.ModelAdmin):
    list_display = ["created_at", "method", "endpoint"]
    ordering = ["-created_at"]


# Register your models here.
admin.site.register(WebhookRequest, WebhookrequestAdmin)