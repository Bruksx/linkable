from django.urls import reverse
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from django.contrib.auth import get_user_model
from backlinks.models import Domain, RootDomain
from backlinks.service import create_domain_and_root
from .models import LinkICanBuild

User = get_user_model()

class LinksICanBuildTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(email="test@example.com", password="testpass", username="u3526")
        self.user.type = "author"
        self.user.save()
        self.client.force_authenticate(user=self.user)
        self.url = "/authors/links-i-can-build"

    def test_create_link_successfully(self):
        data = {
            "links_i_can_build": [
                {"site": "https://sub.example.com", "price": 99.99}
            ],
            "type": "Link inserts only",
            "restrictions": []
        }

        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(LinkICanBuild.objects.count(), 1)
        self.assertEqual(Domain.objects.count(), 1)
        self.assertEqual(RootDomain.objects.count(), 1)

    def test_prevent_duplicate_link(self):
        # Create one beforehand
        domain_url = "sub.example.com"
        root_domain, domain = create_domain_and_root(domain_url)
        LinkICanBuild.objects.create(
            author=self.user,
            site=domain_url,
            domain=domain,
            type="guest_post",
            restrictions="None",
            price=99.99
        )

        data = {
            "links_i_can_build": [
                {"site": "https://sub.example.com", "price": 120.00}
            ],
            "type": "Link inserts only",
            "restrictions": []
        }

        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("detail", response.data)
        self.assertIn("already on your sites list", response.data["detail"])

    def test_missing_required_fields(self):
        data = {
            "links_i_can_build": [
                {"price": 50.0}  # Missing 'site'
            ],
            "type": "Link inserts only",
            "restrictions": []
        }

        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("site", str(response.data))

    def test_create_domain_and_root_function(self):
        root_domain, domain = create_domain_and_root("https://blog.subdomain.example.com")
        self.assertEqual(domain.address, "blog.subdomain.example.com") 
        self.assertEqual(root_domain.address, "example.com")
        self.assertTrue(Domain.objects.filter(address=domain.address).exists())
        self.assertTrue(RootDomain.objects.filter(address=root_domain.address).exists())