from django.db import models
from django_softdelete.models import SoftDeleteModel
import uuid
from random import randint


# Create your models here.
class BaseModel(SoftDeleteModel):
    uid = models.UUIDField(unique=True, default=uuid.uuid4)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

    @classmethod
    def get_new_order_id(cls):
        while True:
            order_id = "".join([str(randint(0, 9)) for _ in range(7)])
            if not cls.objects.filter(order_id=order_id).exists():
                return order_id