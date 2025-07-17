from django.db import models
from core.models import BaseModel
from core.enums import BaseEnum
from accounts.models import User
from backlinks.models import AISearch, Comment, Collaborator, SearchResult, Backlink


class Notification(BaseModel):
    class TypeEnum(BaseEnum):
        COMMENT = "comment"
        COLLABORATION = "collaboration"
        INTEREST = "interest"
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    text = models.TextField()
    ai_search = models.ForeignKey(AISearch, on_delete=models.CASCADE)
    is_read = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)
    type = models.CharField(max_length=64, choices=TypeEnum.choices())

    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sender", null=True)
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, null=True)
    collaborator = models.ForeignKey(Collaborator, on_delete=models.CASCADE, null=True)
    search_result = models.ForeignKey(SearchResult, on_delete=models.CASCADE, null=True)
    ai_search = models.ForeignKey(AISearch, on_delete=models.CASCADE, null=True)
    backlink = models.ForeignKey(Backlink, on_delete=models.CASCADE, null=True)

    def __str__(self):
        return self.text