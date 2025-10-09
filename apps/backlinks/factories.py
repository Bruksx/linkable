import factory
from factory.django import DjangoModelFactory
from accounts.models import User
from .models import (
    Industry, Website, LinkList, AISearch, RootDomain, Domain, Site,
    UserSearch, UserBacklink, UserWebsite, UserAIAnchor, UserSite,
    SearchResult, ResultSentence, Backlink, Comment
)
from .enums import (
    SearchStatus, LinkFinderStatus, BacklinkStatus,
    LinkType, WebsiteState, AISearchState
)
import uuid
from decimal import Decimal
from faker import Faker

fake = Faker()



class UserFactory(DjangoModelFactory):
    class Meta:
        model = User

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    password = factory.PostGenerationMethodCall("set_password", "testpass123")


class IndustryFactory(DjangoModelFactory):
    class Meta:
        model = Industry

    name = factory.Faker("company")


class WebsiteFactory(DjangoModelFactory):
    class Meta:
        model = Website

    user = factory.SubFactory(UserFactory)
    name = factory.LazyFunction(lambda: fake.word()[:64])
    industry = factory.SubFactory(IndustryFactory)
    company_name = factory.Faker("company")
    url = factory.Faker("domain_name")
    state = WebsiteState.CONTACT_SALES.value


class LinkListFactory(DjangoModelFactory):
    class Meta:
        model = LinkList

    name = factory.Faker("catch_phrase")
    user = factory.SubFactory(UserFactory)
    status = LinkFinderStatus.PENDING.value
    no_restrictions = True
    home_page_only = False
    blog_post_only = False
    link_type = LinkType.BOTH_TYPES.value


class AISearchFactory(DjangoModelFactory):
    class Meta:
        model = AISearch

    user = factory.SubFactory(UserFactory)
    website = factory.SubFactory(WebsiteFactory)
    page_url = factory.Faker("url")
    primary_keyword = factory.LazyFunction(lambda: fake.word()[:32])
    source = factory.SubFactory(LinkListFactory)
    status = SearchStatus.IN_PROGRESS.value
    results = factory.LazyFunction(dict)
    generated_phrases = factory.LazyFunction(list)


class RootDomainFactory(DjangoModelFactory):
    class Meta:
        model = RootDomain

    address = factory.Faker("domain_name")


class DomainFactory(DjangoModelFactory):
    class Meta:
        model = Domain

    root = factory.SubFactory(RootDomainFactory)
    address = factory.Faker("domain_name")
    is_scraped = False
    status = Domain.StatusEnum.PENDING.value


class SiteFactory(DjangoModelFactory):
    class Meta:
        model = Site

    link_list = factory.SubFactory(LinkListFactory)
    domain = factory.SubFactory(DomainFactory)
    url = factory.Faker("domain_name")
    cost = Decimal("100.00")
    status = Site.StatusEnum.PENDING.value


class SearchResultFactory(DjangoModelFactory):
    class Meta:
        model = SearchResult

    ai_search = factory.SubFactory(AISearchFactory)
    url = factory.Faker("url")
    is_interested = None
    is_ordered = False
    anchor_text = factory.Faker("word")
    directions = factory.Faker("sentence")
    status = BacklinkStatus.IN_PROGRESS.value
    domain = factory.SubFactory(DomainFactory)
    site = factory.SubFactory(SiteFactory)


class ResultSentenceFactory(DjangoModelFactory):
    class Meta:
        model = ResultSentence

    search_result = factory.SubFactory(SearchResultFactory)
    complete_sentence = factory.Faker("sentence")
    highlight_link = factory.Faker("url")


class BacklinkFactory(DjangoModelFactory):
    class Meta:
        model = Backlink

    user = factory.SubFactory(UserFactory)
    search_result = factory.SubFactory(SearchResultFactory)
    status = BacklinkStatus.IN_PROGRESS.value
    accepted_by = factory.SubFactory(UserFactory)
    stripe_price_id = factory.LazyFunction(lambda: f"price_{uuid.uuid4().hex[:8]}")
    stripe_product_id = factory.LazyFunction(lambda: f"prod_{uuid.uuid4().hex[:8]}")
    price = Decimal("150.00")
    payment_link_id = factory.LazyFunction(lambda: f"plink_{uuid.uuid4().hex[:8]}")
    order_id = factory.LazyFunction(lambda: str(uuid.uuid4()))


class UserSearchFactory(DjangoModelFactory):
    class Meta:
        model = UserSearch

    user = factory.SubFactory(UserFactory)
    is_used = False
    ai_search = factory.SubFactory(AISearchFactory)


class UserBacklinkFactory(DjangoModelFactory):
    class Meta:
        model = UserBacklink

    user = factory.SubFactory(UserFactory)
    is_used = False
    backlink = factory.SubFactory(BacklinkFactory)


class UserWebsiteFactory(DjangoModelFactory):
    class Meta:
        model = UserWebsite

    user = factory.SubFactory(UserFactory)
    is_used = False
    website = factory.SubFactory(WebsiteFactory)


class UserAIAnchorFactory(DjangoModelFactory):
    class Meta:
        model = UserAIAnchor

    user = factory.SubFactory(UserFactory)
    is_used = False
    search_result = factory.SubFactory(SearchResultFactory)


class UserSiteFactory(DjangoModelFactory):
    class Meta:
        model = UserSite

    user = factory.SubFactory(UserFactory)
    is_used = False
    site = factory.SubFactory(SiteFactory)


class CommentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Comment

    backlink = factory.SubFactory(BacklinkFactory)
    search_result = factory.SubFactory(SearchResultFactory)
    text = factory.Faker("sentence")
    user = factory.SubFactory(UserFactory)
    type = factory.Iterator(Comment.CommentTypeEnum.choice_values())