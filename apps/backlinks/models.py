from django.db import models
from core.models import BaseModel
from accounts.models import User
from .enums import SearchStatus, LinkFinderStatus, BacklinkStatus


# Create your models here.
class Industry(BaseModel):
    name = models.CharField(max_length=32)

    def __str__(self) -> str:
        return self.name


class Website(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=32)
    industry = models.ForeignKey(Industry, null=True, on_delete=models.SET_NULL)
    company_name = models.CharField(max_length=64)
    is_removed = models.BooleanField(default=False)
    url = models.URLField(null=True)

    def __str__(self) -> str:
        return self.name


class LinkList(BaseModel):
    name = models.CharField(max_length=64)
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING)
    status = models.CharField(max_length=32, choices=LinkFinderStatus.choices(), default=LinkFinderStatus.PENDING.value)

    def __str__(self) -> str:
        return self.name
    

class AISearch(BaseModel):
    website = models.ForeignKey(Website, on_delete=models.DO_NOTHING)
    page_url = models.URLField()
    primary_keyword = models.CharField(max_length=32)
    source = models.ForeignKey(LinkList, on_delete=models.SET_NULL, null=True)
    status = models.CharField(max_length=32, choices=SearchStatus.choices(), default=SearchStatus.IN_PROGRESS.value)


class Domain(BaseModel):
    address = models.CharField(max_length=128)
    is_scraped = models.BooleanField(default=False)

    def __str__(self) -> str:
        return self.address


class Site(BaseModel):
    link_list = models.ForeignKey(LinkList, on_delete=models.CASCADE)
    domain = models.ForeignKey(Domain, on_delete=models.DO_NOTHING, null=True)
    url = models.URLField(null=True)
    cost = models.DecimalField(decimal_places=2, max_digits=11, null=True)
    status = models.CharField(max_length=32, choices=SearchStatus.choices(), default=SearchStatus.IN_PROGRESS.value)

    def __str__(self) -> str:
        return str(self.url)


class Backlink(BaseModel):
    ai_search = models.ForeignKey(AISearch, on_delete=models.PROTECT)
    status = models.CharField(max_length=16, default=BacklinkStatus.IN_PROGRESS.value, choices=BacklinkStatus.choices())


class UserSearch(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    is_used = models.BooleanField(default=False)
    ai_search = models.ForeignKey(AISearch, on_delete=models.DO_NOTHING, null=True)


class UserBacklink(BaseModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    is_used = models.BooleanField(default=False)
    backlink = models.ForeignKey(Backlink, on_delete=models.DO_NOTHING, null=True)


class Result(BaseModel):
    url = models.URLField()


class ResultSentence(BaseModel):
    result = models.ForeignKey(Result, on_delete=models.CASCADE)
    complete_sentence = models.TextField()
    highlight_url = models.URLField()


class SiteResult(BaseModel):
    site = models.ForeignKey(Site, on_delete=models.SET_NULL, null=True)
    result = models.ForeignKey(Result, on_delete=models.PROTECT)