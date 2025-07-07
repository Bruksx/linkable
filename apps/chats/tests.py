from rest_framework import status
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from accounts.models import User
from backlinks.models import SearchResult, Backlink, Collaborator, Comment, Attachment,  AISearch
from accounts.factories import UserFactory
from backlinks.factories import AISearchFactory, SearchResultFactory, BacklinkFactory
from rest_framework.test import APITestCase


User = get_user_model()

class CreateCommentViewTests(APITestCase):
    def setUp(self):
        self.owner = UserFactory.create()
        self.collaborator_user = UserFactory.create()
        self.other_user = UserFactory.create()

        self.client.force_authenticate(self.collaborator_user)

        self.ai_search = AISearchFactory.create(user=self.owner)
        self.search_result = SearchResultFactory.create(ai_search=self.ai_search)
        self.backlink = BacklinkFactory.create(user=self.collaborator_user)

        Collaborator.objects.create(user=self.collaborator_user, ai_search=self.ai_search)

        self.url = "/chats/comments"

    def test_create_comment_successfully_with_search_result(self):
        payload = {
            "text": "This is a comment",
            "search_result_uid": self.search_result.uid,
            "attachments": [],
        }
        response = self.client.post(self.url, payload, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["detail"], "comment sent!")
        self.assertTrue(Comment.objects.filter(search_result=self.search_result, user=self.collaborator_user).exists())

    def test_comment_rejected_if_not_collaborator(self):
        self.client.force_authenticate(self.other_user)
        payload = {
            "text": "Unauthorized comment",
            "search_result_uid": self.search_result.uid,
            "attachments": []
        }
        response = self.client.post(self.url, payload, format='json')
        self.assertEqual(response.status_code, 403)
        self.assertIn("not allowed", response.data["detail"])

    def test_create_comment_with_backlink(self):
        payload = {
            "text": "Backlink comment",
            "backlink_uid": self.backlink.uid,
            "attachments": []
        }
        response = self.client.post(self.url, payload, format='json')

        self.assertEqual(response.status_code, 200)
        comment = Comment.objects.get(backlink=self.backlink)
        self.assertEqual(comment.user, self.collaborator_user)

    def test_authentication_required(self):
        self.client.logout()
        payload = {"text": "Comment", "search_result_uid": self.search_result.uid}
        response = self.client.post(self.url, payload)
        self.assertEqual(response.status_code, 401)