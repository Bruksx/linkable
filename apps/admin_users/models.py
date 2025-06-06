from django.db import models
from core.models import BaseModel
import stripe
from config import settings
from core.enums import BaseEnum


stripe.api_key = settings.STRIPE_SECRET_KEY


# Create your models here.
class Subscription(BaseModel):
    created_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)
    plan = models.CharField(max_length=64)
    price_per_month = models.DecimalField(max_digits=11, decimal_places=2)
    searches_per_month = models.IntegerField()
    sites_on_linked_list = models.IntegerField()
    stripe_price_id = models.CharField(unique=True, null=True)
    stripe_product_id = models.CharField(unique=True, null=True)
    infinite_websites = models.BooleanField(default=True)
    websites_per_month = models.IntegerField(null=True, blank=True)
    ai_anchor_per_month = models.IntegerField(null=True, blank=True)
    backlink_checks = models.IntegerField(null=True)
    export_link_opportunities = models.BooleanField(default=True)


    def __str__(self) -> str:
        return self.plan
    
    def create_product(self):
        stripe_price = stripe.Price.create(
            product_data={"name": self.plan},
            currency="usd",
            unit_amount=100 * int(self.price_per_month),
            recurring={"interval": "month"},
        )
        self.stripe_price_id = stripe_price["id"]
        self.stripe_product_id = stripe_price["product"]
        self.save()

    def update_product(self, *, new_amount=None):
        if new_amount:
            stripe_price = stripe.Price.create(
                product=self.stripe_product_id,
                unit_amount=int(new_amount) * 100,
                recurring={"interval": "month"},
                currency="usd",
            )
            self.stripe_price_id = stripe_price["id"]
            stripe.Product.modify(
                self.stripe_product_id,
                name=self.plan,
                default_price=stripe_price["id"],
            )
        else:
            stripe.Product.modify(
                self.stripe_product_id,
                name=self.plan,
            )
            self.save(update_fields=["stripe_price_id"])


class Resource(BaseModel):
    created_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)
    name = models.CharField(max_length=64)
    subtitle = models.CharField(max_length=256, null=True)
    link = models.URLField()
    description = models.TextField()
    image = models.ImageField(upload_to="media/resource")

    def __str__(self) -> str:
        return self.name


class Support(BaseModel):
    class SupportSubject(BaseEnum):
        SUPPPORT = "Support - I have technical issues or need assistance with my account"
        PARTNERSHIPS = "Partnerships"
        REQUEST_A_FEATURE = "Request a Feature"
        GENERAL_INQUIRY = "General Inquiry"
        SALES_AND_BILLING = "Sales & Billing - I want to upgrade or have a question about my payments"
    sender = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, choices=SupportSubject.choices())
    subject = models.CharField(max_length=128)
    body = models.TextField()

    def __str__(self) -> str:
        return self.subject


class SupportAttatchment(BaseModel):
    support = models.ForeignKey(Support, on_delete=models.CASCADE)
    file = models.ImageField(upload_to="media/support-attachment")