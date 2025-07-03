from django.db import models
from core.models import BaseModel
from accounts.models import User
from core.enums import BaseEnum
from backlinks.models import Domain, Backlink, SearchResult


class LinkICanBuild(BaseModel):

    class TypeEnum(BaseEnum):
        LINK_INSERTS_ONLY = "Link inserts only"
        GUEST_POST_ONLY = "Guest posts only"
        BOTH_TYPES = "Both types"
    
    class RestrictionEnum(BaseEnum):
        NO_RESTRICTIONS = "No restrictions"
        NO_HOME_PAGES = "No home pages"
        BLOG_POST_ONLY = "Blog posts only"

    class StatusEnum(BaseEnum):
        ACCEPTED = "Accepted"
        PENDING = "Pending"
        REJECTED = "Rejected"
        BLOCKED = "Blocked"

    author = models.ForeignKey(User, on_delete=models.CASCADE)
    site = models.URLField()
    domain = models.ForeignKey(Domain, on_delete=models.DO_NOTHING, null=True)
    price = models.DecimalField(decimal_places=2, max_digits=11, null=True)
    type = models.CharField(max_length=64, choices=TypeEnum.choices(), null=True)
    restrictions = models.CharField(max_length=64, choices=RestrictionEnum.choices())
    status = models.CharField(max_length=16, choices=StatusEnum.choices(), default=StatusEnum.PENDING.value)

    def __str__(self) -> str:
        return self.site


class WorkingLinkRequest(BaseModel):
    class TypeEnum(BaseEnum):
        ACCEPTED = "Accepted"
        REJECTED = "Rejected"
        BUILT = "Built"
    author = models.ForeignKey(User, null=True, on_delete=models.CASCADE)
    backlink = models.ForeignKey(Backlink, on_delete=models.CASCADE)
    type = models.CharField(max_length=32, choices=TypeEnum.choices())
    date_built = models.DateTimeField(null=True)


class RequestedLink(BaseModel):
    class StateEnum(BaseEnum):
        REQUESTED = "Requested"
        ACCEPTED = "Accepted"
        DECLINED = "Declined"
    backlink = models.ForeignKey(Backlink, null=True, on_delete=models.CASCADE)
    search_result = models.ForeignKey(SearchResult, null=True, on_delete=models.CASCADE)
    link_i_can_build = models.ForeignKey(LinkICanBuild, on_delete=models.CASCADE)
    is_new = models.BooleanField(default=True)
    state = models.CharField(default=StateEnum.REQUESTED.value, choices=StateEnum.choices())
    date_accepted = models.DateTimeField(null=True)
    decline_reason = models.TextField(null=True)