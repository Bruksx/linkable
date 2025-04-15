from django.test import TestCase
from django.contrib.auth import get_user_model
from django.shortcuts import reverse
from django_q.tasks import async_task
from unittest.mock import patch
from rest_framework import status
from .models import AISearch, Website
from rest_framework.test import APIRequestFactory, force_authenticate
from . import views
from core.services.tasks.ai import fetch_search_results
from .factories import WebsiteFactory, AISearchFactory


User = get_user_model()


class RerunSearchTestCase(TestCase):
    def setUp(self):
        self.client = APIRequestFactory()
        self.user = User.objects.create_user(username="user", email="testuser@mail.com", password="testpass")
        self.ai_search = AISearchFactory.create(user=self.user)
        self.deleted_ai_search = AISearchFactory.create(user=self.user)
        self.view = views.RerunSearch.as_view()

    #@patch("django_q.tasks.async_task")
    def test_rerun_search_success(self):
        url = f"ai-search/{self.ai_search.uid}/rerun"
        request = self.client.post(url)
        force_authenticate(request, self.user)
        response = self.view(request, self.ai_search.uid)
        response.render()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["ai_search"]["uid"], str(self.ai_search.uid))
        """mock_async_task.assert_called_once_with(
            fetch_search_results,
            search_uid=str(self.ai_search.uid),
            q_options={"retry": 60 * 6, "timeout": 60 * 5},
        )"""

    """def test_rerun_search_not_found(self):
        url = f"ai-search/{self.ai_search.uid}/rerun"
        request = self.client.post(url)
        force_authenticate(request, self.user)
        response = self.view(request, self.ai_search.uid)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)"""


class UndoSearchTests(TestCase):
    def setUp(self):
        self.client = APIRequestFactory()
        self.user = User.objects.create_user(email="user@example.com", password="testpass123", username="user1")
        self.other_user = User.objects.create_user(email="other@example.com", password="testpass123", username="user2")

        self.website = WebsiteFactory(
            user=self.user
        )
        self.other_website = WebsiteFactory.create(
            user=self.other_user
        )

        self.search_1 = AISearchFactory.create(
            user=self.user
        )
        self.search_2 = AISearchFactory.create(
            user=self.user
        )
        self.other_search = AISearchFactory.create(
            user=self.other_user
        )
        self.view = views.UndoSearch.as_view()

    def test_authenticated_user_can_undo_searches(self):
        url = f"ai-search/{self.search_1.uid}/undo"
        request = self.client.post(url, {"ai_search_uids": [str(self.search_1.uid), str(self.search_2.uid)]}, format="json")
        force_authenticate(request, self.user)
        response = self.view(request)
        response.render()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.search_1.refresh_from_db()
        self.search_2.refresh_from_db()
        self.assertIsNone(self.search_1.state)
        self.assertIsNone(self.search_2.state)