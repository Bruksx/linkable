from accounts.factories import UserFactory
from backlinks.factories import WebsiteFactory
from backlinks.models import Website
from rest_framework.test import APITestCase
from accounts.enums import TypeChoice


class AuthorPlusViewsTests(APITestCase):
    def setUp(self):
        self.admin_user = UserFactory(type=TypeChoice.ADMIN.value)  
        self.client.force_authenticate(user=self.admin_user)
        self.url = "/admin/author-plus/"

        self.website1 = WebsiteFactory(
            user__first_name="John", user__last_name="Doe", url="https://site1.com",
            author_access_state=Website.AuthorAccessEnum.PENDING
        )
        self.website2 = WebsiteFactory(
            user__first_name="Jane", user__last_name="Smith", url="https://site2.com",
            author_access_state=Website.AuthorAccessEnum.ENABLED
        )
        WebsiteFactory(
            author_access_state=Website.AuthorAccessEnum.NOT_REQUESTED.value
        )  

    def test_list_all_websites(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['results']), 2)
        self.assertIn("John", str(response.data))  

    def test_filter_by_search_name(self):
        response = self.client.get(self.url, {"search": "Jane"})
        self.assertEqual(len(response.data["results"]), 1)
        self.assertIn("Jane", str(response.data))

    def test_filter_by_url(self):
        response = self.client.get(self.url, {"search": "site1"})
        self.assertEqual(len(response.data["results"]), 1)
        self.assertIn("site1.com", str(response.data))

    def test_filter_by_status(self):
        response = self.client.get(self.url, {"status": Website.AuthorAccessEnum.NOT_REQUESTED.value})
        self.assertEqual(len(response.data["results"]), 0)

    def test_ordering_by_status(self):
        response = self.client.get(self.url, {"ordering": "status"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 2)

    def test_ordering_by_fullname_desc(self):
        response = self.client.get(self.url, {"ordering": "-fullname"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 2)


class EnableAuthorPlusStatusTests(APITestCase):
    def setUp(self):
        self.admin_user = UserFactory(type=TypeChoice.ADMIN.value)
        self.client.force_authenticate(user=self.admin_user)
        self.website = WebsiteFactory(
            author_access_state=Website.AuthorAccessEnum.PENDING.value
        )
        self.url = f"/admin/author-plus/{self.website.uid}/enable"

    def test_enable_author_plus(self):
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 200)
        self.website.refresh_from_db()
        self.assertEqual(self.website.author_access_state, Website.AuthorAccessEnum.ENABLED.value)


class MakeIneligibleAuthorPlusStatusTests(APITestCase):
    def setUp(self):
        self.admin_user = UserFactory(is_staff=True)
        self.client.force_authenticate(user=self.admin_user)
        self.website = WebsiteFactory(
            author_access_state=Website.AuthorAccessEnum.INELIGIBLE.value
        )
        self.url = f"/admin/author-plus/{self.website.uid}/ineligible"

    def test_make_ineligible_author_plus(self):
        response = self.client.post(self.ineligible_url)
        self.assertEqual(response.status_code, 200)
        self.website.refresh_from_db()
        self.assertEqual(self.website.author_access_state, Website.AuthorAccessEnum.INELIGIBLE.value)