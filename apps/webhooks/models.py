from django.db import models
from core.models import BaseModel


# Create your models here.
class WebhookRequest(BaseModel):
    data = models.JSONField()
    endpoint = models.CharField(max_length=256)
    headers = models.JSONField()
    method = models.CharField(max_length=8)

    def __str__(self):
        return self.endpoint
    
    class Meta:
        ordering = ["-created_at"]