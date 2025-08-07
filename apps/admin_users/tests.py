from accounts.factories import UserFactory
from backlinks.factories import WebsiteFactory
from backlinks.models import Website
from rest_framework.test import APITestCase
from accounts.enums import TypeChoice
from unittest.mock import patch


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
        self.admin_user = UserFactory(type=TypeChoice.ADMIN.value)
        self.client.force_authenticate(user=self.admin_user)
        self.website = WebsiteFactory(
            author_access_state=Website.AuthorAccessEnum.PENDING.value
        )
        self.url = f"/admin/author-plus/{self.website.uid}/ineligible"

    def test_make_ineligible_author_plus(self):
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 200)
        self.website.refresh_from_db()
        self.assertEqual(self.website.author_access_state, Website.AuthorAccessEnum.INELIGIBLE.value)


class UserListViewTests(APITestCase):
    def setUp(self):
        self.admin_user = UserFactory.create(type="admin")
        self.client.force_authenticate(user=self.admin_user)
        self.url = "/admin/users"

    def test_get_user_list(self):
        UserFactory.create()
        UserFactory.create()

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertIn("results", response.data)
        self.assertGreaterEqual(len(response.data["results"]), 2)

    def test_get_user_list_with_search(self):
        UserFactory.create(email="searchme@example.com", first_name="Find", last_name="Me", type="author")
        url_params = f"search=find"
        response = self.client.get(self.url, QUERY_STRING=url_params)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(any("Find" in u["first_name"] for u in response.data["results"]))

    def test_get_user_list_with_type_filter(self):
        UserFactory.create(email="filtered@example.com",  type="admin")
        url_params = "type=admin"
        response = self.client.get(self.url, QUERY_STRING=url_params)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(all(u["type"] == "admin" for u in response.data["results"]))


class SubscriptionDetailsViewTest(APITestCase):
    def setUp(self):
        self.user = UserFactory.create(type="admin")
        self.user2 = UserFactory.create()
        self.client.force_authenticate(user=self.user)
        self.url = f"/admin/users/{self.user2.uid}"

    def test_get_subscription_details_success(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)