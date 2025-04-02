from django.test import TestCase
from django.contrib.auth import get_user_model
from django.shortcuts import reverse
from django_q.tasks import async_task
from unittest.mock import patch
from rest_framework.test import APIClient
from rest_framework import status
from .models import AISearch
from rest_framework.test import APIClient, APITestCase, APIRequestFactory, force_authenticate
from . import views
from core.services.tasks.ai import fetch_search_results


User = get_user_model()


class RerunSearchTestCase(TestCase):
    def setUp(self):
        self.client = APIRequestFactory()
        self.user = User.objects.create_user(username="user", email="testuser@mail.com", password="testpass")
        self.ai_search = AISearch.objects.create(user=self.user)
        self.deleted_ai_search = AISearch.objects.create(user=self.user)
        self.view = views.RerunSearch.as_view()

    @patch("django_q.tasks.async_task")
    def test_rerun_search_success(self, mock_async_task):
        url = f"ai-search/{self.ai_search.uid}/rerun"
        request = self.client.post(url)
        force_authenticate(request, self.user)
        response = self.view(request)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["ai_search"]["uid"], str(self.ai_search.uid))
        mock_async_task.assert_called_once_with(
            fetch_search_results,
            search_uid=str(self.ai_search.uid),
            q_options={"retry": 60 * 6, "timeout": 60 * 5},
        )

    def test_rerun_search_not_found(self):
        url = f"ai-search/{self.ai_search.uid}/rerun"
        request = self.client.post(url)
        force_authenticate(request, self.user)
        response = self.view(request)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)