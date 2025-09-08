from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from backlinks.models import RootDomain


class UpdateRootDomainTests(APITestCase):
    def setUp(self):
        self.root_domain = RootDomain.objects.create(address="example.com")
        self.url = f"/webhook/ai/domain/{self.root_domain.address}/"

    def test_patch_updates_root_domain(self):
        payload = {
            "urls_found": 83647,
            "urls_crawled": 3647,
            "scrape_status": "In Progress",
            "time_taken": "3 04:00:00",
            "started_at": "2025-08-31T18:39:14.121Z",
            "completed_at": "2025-08-31T18:39:14.121Z"
        }
        response = self.client.patch(self.url, data=payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.root_domain.refresh_from_db()
        self.assertEqual(self.root_domain.urls_found, 83647)
        self.assertEqual(self.root_domain.scrape_status, "In Progress")
        self.assertEqual(self.root_domain.urls_crawled, 3647)