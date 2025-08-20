from backlinks.models import Comment, Backlink
from accounts.models import User
from backlinks.models import Attachment


class CommentService:
    def create_interest_comment(author:User, backlink:Backlink):
        comment = Comment.objects.create(
            backlink=backlink,
            type=Comment.CommentTypeEnum.INTEREST.value,
            text=f"{author.first_name} {author.last_name} is interested in this link opportunity",
            user=author
        )
        return comment

    def create_requests_comment(user:User, backlink:Backlink):
        comment = Comment.objects.create(
            backlink=backlink,
            type=Comment.CommentTypeEnum.REQUEST.value,
            text=f"{user.first_name} {user.last_name} sent request to you",
            user=user
        )
        return comment

    @classmethod
    def create_accepted_comment(cls, author:User, search_result):
        comment = Comment.objects.create(
            search_result=search_result,
            type=Comment.CommentTypeEnum.ACCEPTED.value,
            text=f"{author.first_name} {author.last_name} accepted request to build link",
            user=author
        )
        return comment

    @classmethod
    def create_declined_comment(author:User, backlink:Backlink):
        comment = Comment.objects.create(
            backlink=backlink,
            type=Comment.CommentTypeEnum.DECLINE.value,
            text=f"{author.first_name} {author.last_name} declined request to build link",
            user=author,
        )
        return comment
    
    def create_new_backlink_comment(backlink:Backlink):
        comment = Comment.objects.create(
            backlink=backlink,
            type=Comment.CommentTypeEnum.ADDED.value,
            text=f"{backlink.user.first_name} {backlink.user.last_name} added this to my backlinks",
            user=backlink.user,
        )
        return comment


def save_attachments(comment, attachment_data):
    for attch in attachment_data["attachments"]:
        attachment = Attachment(
            comment=comment,
            image=attch,
        )
        attachment.save()