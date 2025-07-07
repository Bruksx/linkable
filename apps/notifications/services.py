from .models import Notification
from backlinks.models import Collaborator, Comment


class NotificationService:

    @classmethod
    def create_collaboration_notification(cls, collaborator:Collaborator):
        collaborators = Collaborator.objects.filter(
            ai_search=collaborator.ai_search, 
            user__isnull=False,
        ).exclude(
            user=collaborator.ai_search.user,
        )
        fullname = collaborator.ai_search.user.get_full_name()
        new_notifications = []
        for i in collaborators:
            notification = Notification(
                user=i.user,
                ai_search=collaborator.ai_search,
                collaborator=collaborator,
                text=f"{fullname} added {collaborator.email} for collaboration",
                sender=collaborator.ai_search.user,
                type=Notification.TypeEnum.COLLABORATION.value
            )
            new_notifications.append(notification)
        return Notification.objects.bulk_create(new_notifications)
    
    @classmethod
    def create_comment_notification(cls, comment:Comment):
        collaborators = Collaborator.objects.filter(
            ai_search=comment.search_result.ai_search, 
            user__isnull=False
        ).exclude(
            user=comment.user,
        )
        fullname = comment.user.get_full_name()
        new_notifications = []
        for i in collaborators:
            notification = Notification(
                user=i.user,
                ai_search=comment.search_result.ai_search if comment.search_result else None,
                text=f"{fullname} added a comment",
                sender=comment.user,
                search_result=comment.search_result,
                comment=comment,
                type=Notification.TypeEnum.COMMENT.value,
            )
            new_notifications.append(notification)
        return Notification.objects.bulk_create(new_notifications)