import factory
from factory.django import DjangoModelFactory
from django.utils import timezone
from django.contrib.auth.hashers import make_password
from uuid import uuid4
from .models import (
    Role, User, Discovery, 
)
from admin_users.models import Subscription  # Adjust if needed


class RoleFactory(DjangoModelFactory):
    class Meta:
        model = Role

    name = factory.Sequence(lambda n: f"Role {n}")


class DiscoveryFactory(DjangoModelFactory):
    class Meta:
        model = Discovery

    name = factory.Sequence(lambda n: f"Discovery {n}")


class SubscriptionFactory(DjangoModelFactory):
    class Meta:
        model = Subscription

    plan = factory.Sequence(lambda n: f"Plan {n}")
    stripe_price_id = factory.LazyFunction(lambda: f"price_{uuid4().hex[:12]}")
    sites_on_linked_list = 3
    searches_per_month = 5
    websites_per_month = 2
    ai_anchor_per_month = 2
    price_per_month = 100


class UserFactory(DjangoModelFactory):
    class Meta:
        model = User

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    username = factory.LazyAttribute(lambda o: o.email)
    password = factory.LazyFunction(lambda: make_password("password123"))
    first_name = "Test"
    last_name = "User"
    role = factory.SubFactory(RoleFactory)
    discovery = factory.SubFactory(DiscoveryFactory)
    plan = factory.SubFactory(SubscriptionFactory)
    plan_status = "active"
    plan_set_at = factory.LazyFunction(timezone.now)