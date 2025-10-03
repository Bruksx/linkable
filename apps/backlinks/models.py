from django.db import models
from core.models import BaseModel
from accounts.models import User, UserPlan
from .enums import SearchStatus, LinkFinderStatus, BacklinkStatus, LinkType, WebsiteState, AISearchState
import stripe
from config import settings
from random import randint
from core.enums import BaseEnum
from core.db.fields import DomainField


stripe.api_key = settings.STRIPE_SECRET_KEY


# Create your models here.
class Industry(BaseModel):
    name = models.CharField(max_length=32)

    def __str__(self) -> str:
        return self.name


class Website(BaseModel):
    class AuthorAccessEnum(BaseEnum):
        NOT_REQUESTED = "Not Requested"
        ENABLED = "Enabled"
        INELIGIBLE = "Ineligible"
        PENDING = "Pending"

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=32)
    industry = models.ForeignKey(Industry, null=True, on_delete=models.SET_NULL)
    company_name = models.CharField(max_length=64)
    is_removed = models.BooleanField(default=False)
    url = DomainField(null=True)
    state = models.CharField(default=WebsiteState.CONTACT_SALES.value, choices=WebsiteState.choices())
    icon = models.ImageField(null=True, upload_to="media/website-icon", blank=True)
    author_access_state = models.CharField(
        default=AuthorAccessEnum.NOT_REQUESTED.value, 
        choices=AuthorAccessEnum.choices()
    )
    author_access_request_timestamp = models.DateTimeField(null=True)

    def __str__(self) -> str:
        return self.name


class LinkList(BaseModel):
    class RestrictionTextChoices(BaseEnum):
        HOME_PAGE_ONLY = "Home page only"
        BLOG_POST_ONLY = "Blog post only"
        NO_RESTRICTIONS = "No restrictions"
    name = models.CharField(max_length=64)
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING)
    status = models.CharField(max_length=32, choices=LinkFinderStatus.choices(), default=LinkFinderStatus.PENDING.value)
    no_restrictions = models.BooleanField(default=True)
    home_page_only = models.BooleanField(default=False)
    blog_post_only = models.BooleanField(default=False)
    link_type = models.CharField(default=LinkType.BOTH_TYPES.value, choices=LinkType.choices())
    restriction_text = models.CharField(null=True, choices=RestrictionTextChoices.choices())

    def __str__(self) -> str:
        return self.name


class Collaborator(BaseModel):
    class TypeEnum(BaseEnum):
        OWNER = "owner"
        AUTHOR_PLUS = "author plus"
        COLLABORATOR = "collaborator"
    email = models.EmailField()
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True)
    ai_search = models.ForeignKey("AISearch", on_delete=models.CASCADE)
    is_accepted = models.BooleanField(default=False)
    type = models.CharField(null=True)
    

class AISearch(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True)
    website = models.ForeignKey(Website, on_delete=models.DO_NOTHING)
    page_url = models.URLField()
    primary_keyword = models.CharField(max_length=32, null=True)
    source = models.ForeignKey(LinkList, on_delete=models.SET_NULL, null=True)
    status = models.CharField(max_length=32, choices=SearchStatus.choices(), default=SearchStatus.IN_PROGRESS.value)
    results = models.JSONField(null=True, blank=True)
    state = models.CharField(max_length=16, choices=AISearchState.choices(), null=True, blank=True)
    screenshot = models.ImageField(null=True, upload_to='media/screenshots')
    generated_phrases = models.JSONField(null=True, blank=True)
    folder = models.ForeignKey("Folder", on_delete=models.SET_NULL, null=True, blank=True)
    collaborators = models.ManyToManyField(User, through=Collaborator, related_name="collab_search")

    def __str__(self) -> str:
        return f"{self.primary_keyword}"


class StarredSearch(BaseModel):
    collaborator = models.ForeignKey(Collaborator, on_delete=models.CASCADE)
    ai_search = models.ForeignKey(AISearch, on_delete=models.CASCADE)


class RootDomain(BaseModel):
    class ScrapeStatus(BaseEnum):
        IN_PROGRESS = "In Progress"
        COMPLETED = "Completed"
        IN_QUEUE = "In Queue"
        FAILED = "Failed"
        STOPPED = "Stopped"
    
    class PermissionEnum(BaseEnum):
        ALLOWED = "Allowed"
        BLOCKED = "Blocked"
    
    class QueueTypeEnum(BaseEnum):
        LOW_VOLUME = "Low Volume"
        HIGH_VOLUME = "High Volume"

    address = models.CharField(max_length=256)
    is_blocked_for_authors = models.BooleanField(default=False)
    scrape_status = models.CharField(null=True, choices=ScrapeStatus.choices(), default=ScrapeStatus.IN_QUEUE.value)
    urls_crawled = models.IntegerField(null=True)
    urls_found = models.IntegerField(null=True)
    forwarded_for_scraping = models.BooleanField(default=False)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    time_taken = models.DurationField(null=True, blank=True)
    permission = models.CharField(default=PermissionEnum.ALLOWED.value, choices=PermissionEnum.choices())
    queue_type = models.CharField(default=QueueTypeEnum.LOW_VOLUME.value, choices=QueueTypeEnum.choices())

    def __str__(self):
        return self.address


class Domain(BaseModel):
    class StatusEnum(BaseEnum):
        PENDING = "Pending"
        READY = "Ready"
        FAILED= "Failed"

    root = models.ForeignKey(RootDomain, on_delete=models.SET_NULL, null=True, blank=True)
    address = models.CharField(max_length=256)
    is_scraped = models.BooleanField(default=False)
    status = models.CharField(max_length=32, choices=StatusEnum.choices(), default=StatusEnum.PENDING.value)
    forwarded_for_scraping = models.BooleanField(default=False)

    def __str__(self) -> str:
        return f"{self.address}"


class Site(BaseModel):
    class StatusEnum(BaseEnum):
        PENDING = "Pending"
        READY = "Ready"
        FAILED= "Failed"
    link_list = models.ForeignKey(LinkList, on_delete=models.CASCADE)
    domain = models.ForeignKey(Domain, on_delete=models.DO_NOTHING, null=True)
    url = DomainField(null=True)
    cost = models.DecimalField(decimal_places=2, max_digits=11, null=True)
    status = models.CharField(max_length=32, choices=StatusEnum.choices(), default=StatusEnum.PENDING.value)
    is_active = models.BooleanField(default=True)
    status_text = models.CharField(null=True, max_length=32)

    def __str__(self) -> str:
        return f"{self.url}"


class UserSearch(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    is_used = models.BooleanField(default=False)
    ai_search = models.ForeignKey(AISearch, on_delete=models.DO_NOTHING, null=True)

    class Meta:
        ordering = ["user", "is_used"]

    def __str__(self):
        return f"{self.user.email} {self.is_used}"


class UserBacklink(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    is_used = models.BooleanField(default=False)
    backlink = models.ForeignKey("Backlink", on_delete=models.DO_NOTHING, null=True, blank=True)
    user_plan = models.ForeignKey(UserPlan, on_delete=models.SET_NULL, null=True)

    class Meta:
        ordering = ["user", "is_used"]

    def __str__(self):
        return f"{self.user.email} {self.is_used}"


class UserWebsite(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    is_used = models.BooleanField(default=False)
    website = models.ForeignKey(Website, on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return f"{self.user.email} {self.is_used}"


class UserAIAnchor(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    is_used = models.BooleanField(default=False)
    search_result = models.ForeignKey("SearchResult", on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return f"{self.user.email} {self.is_used}"


class UserSite(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    is_used = models.BooleanField(default=False)
    site = models.ForeignKey(Site, on_delete=models.SET_NULL, null=True)

    class Meta:
        ordering = ["user", "is_used"]

    def __str__(self):
        return f"{self.user.email} {self.is_used}"



class SearchResult(BaseModel):
    class TypeEnum(BaseEnum):
        LINK_INSERT = "Link Insert"
        GUEST_POST = "Guest Post"

    ai_search = models.ForeignKey(AISearch, on_delete=models.CASCADE)
    url = models.URLField(max_length=512)
    your_link = models.URLField(max_length=512, null=True, blank=True)
    is_interested = models.BooleanField(null=True)
    is_ordered = models.BooleanField(default=False)
    anchor_text = models.CharField(max_length=64, null=True, blank=True)
    directions = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=16, default=BacklinkStatus.IN_PROGRESS.value, choices=BacklinkStatus.choices())
    domain = models.ForeignKey(Domain, null=True, on_delete=models.DO_NOTHING)
    site = models.ForeignKey(Site, null=True, on_delete=models.CASCADE, blank=True)
    is_requirements_updated = models.BooleanField(default=False)
    website = models.ForeignKey(Website, on_delete=models.SET_NULL, null=True, blank=True)
    price = models.DecimalField(null=True, decimal_places=2, max_digits=11, blank=True)
    type = models.CharField(null=True, default=TypeEnum.LINK_INSERT.value, choices=TypeEnum.choices())

    def __str__(self) -> str:
        return f"{self.url}"


class ResultSentence(BaseModel):
    search_result = models.ForeignKey(SearchResult, on_delete=models.CASCADE, null=True)
    complete_sentence = models.TextField()
    highlight_link = models.URLField(max_length=8192)

    def __str__(self) -> str:
        return f"{self.complete_sentence}"


class Backlink(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True)
    search_result = models.ForeignKey(SearchResult, on_delete=models.CASCADE, null=True)
    status = models.CharField(
        max_length=32, 
        default=BacklinkStatus.CHECK_NOT_RUN.value, 
        choices=BacklinkStatus.choices()
    )
    accepted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name="accepted_backlinks", blank=True)
    stripe_price_id = models.CharField(max_length=32, null=True)
    stripe_product_id = models.CharField(max_length=32, null=True)
    price = models.DecimalField(null=True, decimal_places=2, max_digits=11)
    payment_link_id = models.CharField(null=True, unique=True)
    order_id = models.CharField(unique=True, null=True)

    backlink_on = models.URLField(max_length=512, null=True)
    backlink_on_domain = models.ForeignKey(Domain, on_delete=models.SET_NULL, null=True)
    linking_to = models.URLField(max_length=512, null=True)
    anchor_text = models.CharField(max_length=512, null=True, blank=True)
    directions = models.TextField(null=True)

    check_count = models.IntegerField(default=0)
    last_check = models.DateTimeField(null=True)
    
    def create_stripe_price(self, stripe_account=None):
        price = stripe.Price.create(
            currency="usd",
            unit_amount=int(self.price * 100),
            product_data={"name": f"Backlink for {self.search_result.anchor_text}"},
            stripe_account= stripe_account
        )
        self.stripe_price_id = price["id"]
        self.stripe_product_id = price["product"]
        self.save()
    
    def create_checkout_session(self):
        self.create_stripe_price(stripe_account=self.accepted_by.stripe_account_id)
        """if not self.stripe_price_id:
            self.create_stripe_price()"""
        payment_link = stripe.PaymentLink.create(
            line_items=[{"price": self.stripe_price_id, "quantity": 1}],
            stripe_account=f"{self.accepted_by.stripe_account_id}",
            payment_intent_data={
                "metadata":{
                    "backlink_uid": str(self.uid),
                },
            },
            metadata={
                "backlink_uid": str(self.uid),
            },
        )
        self.payment_link_id = payment_link.id
        self.save()
        return payment_link


class UserBacklinkCheck(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    is_used = models.BooleanField(default=True)
    backlink = models.ForeignKey(Backlink, on_delete=models.DO_NOTHING)
    status = models.CharField(max_length=32, choices=BacklinkStatus.choices())
    plan = models.ForeignKey(UserPlan, on_delete=models.DO_NOTHING)
    

class Folder(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True)
    name = models.CharField(max_length=32)

    def __str__(self):
        return self.name


class Comment(BaseModel):
    class CommentTypeEnum(BaseEnum):
        TEXT = "text"
        INTEREST = "interest"
        ACCEPTED = "accepted"
        DECLINE = "decline"
        INVITE = "invite"
        REQUEST = "request"
        ADDED = "added"

    backlink = models.ForeignKey(Backlink, on_delete=models.CASCADE, null=True)
    search_result = models.ForeignKey(SearchResult, on_delete=models.CASCADE, null=True)
    text = models.TextField(null=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    type = models.CharField(choices=CommentTypeEnum.choices(), null=True)


class Attachment(BaseModel):
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, null=True)
    search_result = models.ForeignKey(SearchResult, on_delete=models.CASCADE, null=True)
    backlink = models.ForeignKey(Backlink, on_delete=models.CASCADE, null=True)
    image = models.ImageField(upload_to="media/attachments/", null=True)


class AIUsage(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    keyword = models.CharField(max_length=128)