from .models import Website
from accounts.models import User
from factory.django import DjangoModelFactory
import faker


fake = faker()


class WebsiteFactory(DjangoModelFactory):
    pass