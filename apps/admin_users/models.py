from django.db import models
from core.models import BaseModel
from accounts.models import User
import stripe
from config import settings


stripe.api_key = settings.STRIPE_SECRET_KEY


# Create your models here.
class Subscription(BaseModel):
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    plan = models.CharField(max_length=64)
    price_per_month = models.DecimalField(max_digits=11, decimal_places=2)
    searches_per_month = models.IntegerField()
    sites_on_linked_list = models.IntegerField()
    stripe_price_id = models.CharField(unique=True, null=True)

    def __str__(self) -> str:
        return self.plan
    
    def create_price(self):
        if not self.stripe_price_id:
            response = stripe.Price.create(
                currency="usd",
                unit_amount=int(self.price_per_month) * 100,
                recurring={"interval": "month"},
                product_data={"name": self.plan},
            )
            self.stripe_price_id = response["id"]
            self.save()

    def update_price(self):
        stripe.Price.modify(
            self.stripe_price_id,
            unit_amount=self.price_per_month
        )


class Resource(BaseModel):
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    name = models.CharField(max_length=64)
    link = models.URLField()
    description = models.TextField()
    image = models.ImageField(upload_to="resource")

    def __str__(self) -> str:
        return self.name


class Support(BaseModel):
    sender = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    subject = models.CharField(max_length=32)
    body = models.TextField()

    def __str__(self) -> str:
        return self.subject


class SupportAttatchment(BaseModel):
    support = models.ForeignKey(Support, on_delete=models.CASCADE)
    file = models.FileField(upload_to="support-attachment")