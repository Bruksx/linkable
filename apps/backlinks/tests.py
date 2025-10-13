from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework import status
from .models import (
    Website, Backlink, UserBacklink, Site, Collaborator, SearchResult, UserSearch, AISearch,
    Attachment
)
from accounts.models import UserPlan, Subscription
from rest_framework.test import APIRequestFactory, force_authenticate, APITestCase
from . import views
from .factories import (
    WebsiteFactory, AISearchFactory, LinkListFactory, SearchResultFactory, SiteFactory, CommentFactory,
    BacklinkFactory
)
from accounts.factories import UserFactory
from rest_framework import status
from django.contrib.auth import get_user_model
from notifications.models import Notification
from .enums import SearchType, SearchStatus, ExistingBacklinkTypes, SearchResultActivityEnum
from unittest.mock import patch, MagicMock
from authors.models import LinkICanBuild
from django.test import TestCase
from django.utils.timezone import now, timedelta
from core.services.tasks.ai import fetch_search_results
from requests.exceptions import ConnectTimeout
from backlinks.service import get_domain, get_root_domain


User = get_user_model()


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


class BacklinkPostTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="test@example.com", password="testpass", username="test456")
        self.client.force_authenticate(user=self.user)
        self.url = "/backlinks/"

    def create_user_plan(self, user, backlink_checks=5):
        subscription = Subscription.objects.create(
            plan = "test plan",
            price_per_month = "100.00",
            searches_per_month = 100,
            sites_on_linked_list = 100,
            ai_anchor_per_month = 100,
            backlink_checks = backlink_checks,
        )
        plan = UserPlan.objects.create(user=self.user, plan=subscription)
        self.user.plan = subscription
        self.user.save()
        Website.objects.create(
            user=self.user,
            url="mysite.com",
            company_name="mysite"
        )
        return plan

    """@patch("backlinks.service.check_user_backlinks", new_callable=AsyncMock)
    def test_successful_backlink_creation(self, mock_check_backlinks):
        mock_check_backlinks.return_value = None
        self.create_user_plan(self.user, backlink_checks=5)
        payload = {
            "backlinks": [
                {
                    "backlink_on": "https://example.com/page1",
                    "linking_to": "https://mysite.com",
                    "anchor_text": "My Site",
                    "price": 10.0
                }
            ]
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(UserBacklink.objects.filter(user=self.user).count(), 1)"""

    def test_plan_does_not_support_backlinks(self):
        plan = self.create_user_plan(self.user, backlink_checks=0)
        payload = {
            "backlinks": [
                {
                    "backlink_on": "https://example.com/page1",
                    "linking_to": "https://mysite.com",
                    "anchor_text": "My Site",
                    "price": 10.0
                },
                {
                    "backlink_on": "https://example.com/page1",
                    "linking_to": "https://mysite2.com",
                    "anchor_text": None,
                    "price": 10.0
                },
                {
                    "backlink_on": "https://example.com/page1",
                    "linking_to": "https://mysite2.com",
                    "anchor_text": "",
                    "price": 10.0
                }
            ]
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["details"], "your subscription plan does not support this feature")

    def test_exceeded_backlink_limit(self):
        plan = self.create_user_plan(self.user, backlink_checks=1)

        # Use up 1 backlink
        backlink = Backlink.objects.create(
            user=self.user,
            backlink_on="https://example.com/page1",
            linking_to="https://mysite.com",
            anchor_text="text",
            order_id=Backlink.get_new_order_id()
        )
        UserBacklink.objects.create(user=self.user, backlink=backlink, user_plan=plan)

        payload = {
            "backlinks": [
                {
                    "backlink_on": "https://example.com/page2",
                    "linking_to": "https://mysite.com",
                    "anchor_text": "My Site",
                    "price": 15.0
                }
            ]
        }

        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["details"], "You have no available backlink checks")

    def test_invalid_serializer_input(self):
        plan = self.create_user_plan(self.user, backlink_checks=5)
        payload = {
            "backlinks": [
                {
                    "linking_to": "https://mysite.com",
                }
            ]
        }
        response = self.client.post(self.url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("backlinks", response.data)


class LinkListPutTest(APITestCase):
    def setUp(self):
        self.user = UserFactory.create()
        self.plan = self.user.plan
        self.plan.sites_on_linked_list = 3
        self.plan.save()
        self.link_list = LinkListFactory.create(user=self.user)
        self.client.force_authenticate(user=self.user)
        self.url = f"/backlinks/linked-list/{self.link_list.uid}"

    def test_successful_put_with_valid_sites(self):
        payload = {
            "name": "Updated Name",
            "sites": [{"url": "https://example.com", "cost": 123.45}]
        }

        response = self.client.put(self.url, data=payload, format="json")
        self.assertEqual(response.status_code, 200)

        self.link_list.refresh_from_db()
        self.assertEqual(self.link_list.name, "Updated Name")

        site = Site.objects.filter(link_list=self.link_list).first()
        self.assertIsNotNone(site)
        self.assertEqual(site.url, "https://example.com")
        self.assertEqual(float(site.cost), 123.45)

    def test_put_over_limit(self, *mocks):
        payload = {
            "name":f"{self.link_list.name}",
            "sites": [
                {"url": "https://a.com"},
                {"url": "https://b.com"},
                {"url": "https://c.com"},
                {"url": "https://d.com"}  
            ]
        }
        response = self.client.put(self.url, data=payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Unable to add sites", response.json()["message"])

    def test_put_with_invalid_plan(self):
        self.plan.sites_on_linked_list = 0
        self.plan.save()

        payload = {
            "name":f"{self.link_list.name}",
            "sites": [{"url": "https://a.com"}]
        }

        response = self.client.put(self.url, data=payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("not allowed, your plan does not support this feature", response.json()["message"])


class RequestAuthorAccessForWebsiteTest(APITestCase):
    def setUp(self):
        self.user = UserFactory()
        self.other_user = UserFactory()
        self.website = WebsiteFactory(user=self.user, is_removed=False)
        self.url = f"/backlinks/website/{self.website.uid}/request-author-access"
        self.client.force_authenticate(user=self.user)

    def test_successful_author_access_request(self):
        response = self.client.post(self.url)
        data = response.json()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(data["message"], "success")

        self.website.refresh_from_db()
        self.assertEqual(self.website.author_access_state, Website.AuthorAccessEnum.PENDING.value)

    def test_denied_if_not_website_owner(self):
        self.client.force_authenticate(user=self.other_user)
        response = self.client.post(self.url)
        data = response.json()
        self.assertEqual(response.status_code, 403)
        self.assertEqual(data["message"], "not allowed")

    def test_denied_if_website_removed(self):
        self.website.is_removed = True
        self.website.save()
        response = self.client.post(self.url)
        data = response.json()
        self.assertEqual(response.status_code, 403)
        self.assertEqual(data["message"], "not allowed!")




class AddCollaboratorTests(APITestCase):
    def setUp(self):
        self.user = UserFactory.create()
        self.invited_user = UserFactory.create()
        self.client.force_authenticate(self.user)

        self.ai_search = AISearchFactory.create(user=self.user)

        self.url = f"/backlinks/ai-search/{self.ai_search.uid}/add-collaborator"

    def test_add_collaborator_and_create_notification(self):
        response = self.client.post(self.url, {"email": self.invited_user.email}, format='json')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["detail"], "added")

        # collaborator was created
        collaborator = Collaborator.objects.get(email=self.invited_user.email, ai_search=self.ai_search)
        self.assertEqual(collaborator.user, self.invited_user)
        self.assertEqual(collaborator.type, Collaborator.TypeEnum.COLLABORATOR.value)

        # notification was created for the invited_user
        notifications = Notification.objects.filter(user=self.invited_user, ai_search=self.ai_search)
        self.assertEqual(notifications.count(), 1)

    def test_add_collaborator_invalid_email(self):
        response = self.client.post(self.url, {"email": "not-an-email"}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_existing_collaborator_does_not_duplicate(self):
        # Add once
        self.client.post(self.url, {"email": self.invited_user.email}, format='json')
        # Add again
        response = self.client.post(self.url, {"email": self.invited_user.email}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Should still be only one collaborator
        self.assertEqual(
            Collaborator.objects.filter(email=self.invited_user.email, ai_search=self.ai_search).count(), 1
        )

    def test_notification_not_sent_to_ai_search_owner(self):
        """Owner should not receive their own notification"""
        # Add a second collaborator
        Collaborator.objects.create(
            email=self.invited_user.email, user=self.invited_user,
            ai_search=self.ai_search, type=Collaborator.TypeEnum.COLLABORATOR.value
        )

        # Add a third user
        third_user = UserFactory.create()
        response = self.client.post(self.url, {"email": third_user.email}, format='json')

        notified_users = Notification.objects.filter(ai_search=self.ai_search).values_list('user__email', flat=True)
        self.assertNotIn(self.user.email, notified_users)
        self.assertIn(self.invited_user.email, notified_users)


class CollaboratorListViewTests(APITestCase):
    def setUp(self):
        self.user = UserFactory.create()

        self.other_user = UserFactory()
        self.third_user = UserFactory()

        self.ai_search = AISearchFactory.create(user=self.user)
        self.another_search = AISearchFactory.create()

        # Add collaborators to the same ai_search
        Collaborator.objects.create(user=self.user, ai_search=self.ai_search)
        Collaborator.objects.create(user=self.other_user, ai_search=self.ai_search)

        # Third user is in a different ai_search
        Collaborator.objects.create(user=self.third_user, ai_search=self.another_search)

        self.client.force_authenticate(self.user)
        self.url = "/backlinks/collaborators"

    def test_authenticated_user_sees_team_members(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        collaborators = response.data["collaborators"]
        # Only one other teammate should be shown
        self.assertEqual(len(collaborators), 2)
        self.assertEqual(collaborators[0]["email"], self.user.email)

    def test_no_team_members(self):
        solo_user = UserFactory.create(email="solo@example.com")
        search = AISearchFactory(user=solo_user)
        Collaborator.objects.create(user=solo_user, ai_search=search)
        self.client.force_authenticate(solo_user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["collaborators"]), 1)


class MoveAllToInterestedTests(APITestCase):
    def setUp(self):
        self.user = UserFactory()
        self.user.set_password("testpass123")
        self.user.save()
        self.client.force_authenticate(self.user)
        self.url = "/backlinks/ai-search/result/{}/intrested-all"

    def test_updates_all_matching_root_domains(self):
        ai_search = AISearchFactory(user=self.user)
        target_result = SearchResultFactory(
            ai_search=ai_search,
            url="https://example.com/page-1"
        )
        # Related results with same root domain
        related_results = [
            SearchResultFactory(ai_search=ai_search, url="https://example.com/page-2"),
            SearchResultFactory(ai_search=ai_search, url="https://example.com/about"),
        ]
        unrelated_result = SearchResultFactory(
            ai_search=ai_search, url="https://othersite.com"
        )

        response = self.client.post(f"/backlinks/ai-search/result/{target_result.uid}/interested-all")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["details"], "updated")

        # Refresh and check
        for sr in [target_result] + related_results:
            sr.refresh_from_db()
            self.assertEqual(sr.is_interested, True)

        unrelated_result.refresh_from_db()
        self.assertNotEqual(
            unrelated_result.status, SearchType.INTERESTED.value
        )

    def test_forbidden_if_not_owner(self):
        other_user = UserFactory()
        ai_search = AISearchFactory(user=other_user)
        target_result = SearchResultFactory(
            ai_search=ai_search, url="https://example.com/page-1"
        )

        response = self.client.post(
            f"/backlinks/ai-search/result/{target_result.uid}/interested-all"
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["details"], "Not allowed")


class MoveAllToNotInterestedTests(APITestCase):
    def setUp(self):
        self.user = UserFactory()
        self.user.set_password("testpass123")
        self.user.save()
        self.client.force_authenticate(self.user)
        self.url = "/backlinks/ai-search/result/{}/not-intrested-all"

    def test_updates_all_matching_root_domains(self):
        ai_search = AISearchFactory(user=self.user)
        target_result = SearchResultFactory(
            ai_search=ai_search,
            url="https://example.com/page-1"
        )
        # Related results with same root domain
        related_results = [
            SearchResultFactory(ai_search=ai_search, url="https://example.com/page-2"),
            SearchResultFactory(ai_search=ai_search, url="https://example.com/about"),
        ]
        unrelated_result = SearchResultFactory(
            ai_search=ai_search, url="https://othersite.com"
        )

        response = self.client.post(f"/backlinks/ai-search/result/{target_result.uid}/not-interested-all")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["details"], "updated")

        # Refresh and check
        for sr in [target_result] + related_results:
            sr.refresh_from_db()
            self.assertEqual(sr.is_interested, False)

        unrelated_result.refresh_from_db()
        self.assertNotEqual(
            unrelated_result.is_interested, False
        )

    def test_forbidden_if_not_owner(self):
        other_user = UserFactory()
        ai_search = AISearchFactory(user=other_user)
        target_result = SearchResultFactory(
            ai_search=ai_search, url="https://example.com/page-1"
        )

        response = self.client.post(
            f"/backlinks/ai-search/result/{target_result.uid}/not-interested-all"
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["details"], "Not allowed")


class RerunSearchTests(APITestCase):

    def setUp(self):
        self.user = UserFactory()
        self.client.force_authenticate(user=self.user)
        self.website = WebsiteFactory()
        self.source = LinkListFactory.create(user=self.user)
        self.ai_search = AISearchFactory(user=self.user, website=self.website, source=self.source)
        self.last_search = UserSearch.objects.create(
            user=self.user,
            ai_search=self.ai_search,
        )

    def test_user_not_owner_returns_403(self):
        other_user = UserFactory()
        self.ai_search.user = other_user
        self.ai_search.save()

        url = f"/backlinks/ai-search/{self.ai_search.uid}/rerun"
        response = self.client.post(url)
        self.assertEqual(response.status_code, 403)
        self.assertIn("Not allowed", response.data["details"])

    def test_website_removed_returns_400(self):
        self.ai_search.website.is_removed = True
        self.ai_search.website.save()

        url = f"/backlinks/ai-search/{self.ai_search.uid}/rerun"
        response = self.client.post(url)
        self.assertEqual(response.status_code, 400)
        self.assertIn("paused website", response.data["details"])

    def test_no_new_sites_returns_400(self):
        SearchResultFactory.create(ai_search=self.ai_search)
        url = f"/backlinks/ai-search/{self.ai_search.uid}/rerun"
        response = self.client.post(url)
        self.assertEqual(response.status_code, 400)
        self.assertIn("No new sites", response.data["details"])

    def test_rerun_success_with_unused_user_search(self):
        # Create new sites after the last search timestamp
        SiteFactory.create(link_list=self.ai_search.source)

        url = url = f"/backlinks/ai-search/{self.ai_search.uid}/rerun"
        response = self.client.post(url)

        self.assertEqual(response.status_code, 200)
        self.ai_search.refresh_from_db()
        self.assertEqual(self.ai_search.status, SearchStatus.IN_PROGRESS.value)
        self.assertIn("ai_search", response.data)


class SearchResultViewTests(APITestCase):
    def setUp(self):
        self.user = UserFactory()
        self.client.force_authenticate(user=self.user)
        self.ai_search = AISearchFactory(user=self.user)
        self.search_result = SearchResultFactory(ai_search=self.ai_search)
        self.collaborator = Collaborator.objects.create(user=self.user, ai_search=self.search_result.ai_search)
        self.url = f"/backlinks/ai-search/result/{self.search_result.uid}/"

    def test_retrieve_search_result_success(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["uid"], str(self.search_result.uid))

    def test_retrieve_search_result_forbidden_if_not_collaborator(self):
        other_user = UserFactory()
        self.client.force_authenticate(user=other_user)

        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Not allowed", response.data["details"])


class GetSearchResultsTest(APITestCase):
    def setUp(self):
        self.user = UserFactory()
        self.client.force_authenticate(user=self.user)
        self.ai_search = AISearchFactory(user=self.user)
        self.search_result = SearchResultFactory(ai_search=self.ai_search)
        self.collaborator = Collaborator.objects.create(
            user=self.user,
            ai_search=self.ai_search
        )
        self.url = f"/backlinks/ai-search/{self.ai_search.uid}/"

    def test_filter_by_type_interested(self):
        self.search_result.is_interested = True
        self.search_result.save()
        query_string = f"type={SearchType.INTERESTED.value}"
        response = self.client.get(self.url, QUERY_STRING=query_string)
        self.assertEqual(len(response.data["results"]), 1)

    def test_filter_by_backlink_same_domain(self):
        Backlink.objects.create(user=self.user, backlink_on_domain=self.search_result.domain)
        query_string = f"backlink_filter={ExistingBacklinkTypes.BACKLINK_SAME_DOMAIN.value}"
        response = self.client.get(self.url, QUERY_STRING=query_string)
        self.assertEqual(len(response.data["results"]), 1)

    def test_search_matches_url(self):
        self.search_result.url = "https://uniquedomain.com/page"
        self.search_result.save()
        query_string = "search=uniquedomain"
        response = self.client.get(self.url, QUERY_STRING=query_string)
        self.assertEqual(len(response.data["results"]), 1)

    def test_filter_with_comment(self):
        CommentFactory.create(
            user=self.user, 
            search_result=self.search_result, 
            text="Good"
        )
        query_string = f"activity={SearchResultActivityEnum.WITH_COMMENTS.value}"
        response = self.client.get(self.url, QUERY_STRING=query_string)
        self.assertEqual(len(response.data["results"]), 1)
    
    def test_backlink_filter_hide_same_domain(self):
        BacklinkFactory(
            user=self.user,
            backlink_on_domain=self.search_result.domain
        )
        query_string = f"backlink_filter={ExistingBacklinkTypes.HIDE_SAME_DOMAIN.value}"
        response = self.client.get(self.url, QUERY_STRING=query_string)
        self.assertEqual(len(response.data["results"]), 0)
    
    def test_backlink_filter_hide_same_page(self):
        BacklinkFactory(
            user=self.user,
            backlink_on=self.search_result.url
        )
        query_string = f"backlink_filter={ExistingBacklinkTypes.HIDE_SAME_PAGE.value}"
        response = self.client.get(self.url, QUERY_STRING=query_string)
        self.assertEqual(len(response.data["results"]), 0)


"""class FetchSearchResultsTests(TestCase):
    def setUp(self):
        self.user = UserFactory.create()
        self.link_list = LinkListFactory.create(user=self.user)
        self.ai_search = AISearchFactory.create(user=self.user, source=self.link_list)
        self.user_search = UserSearch.objects.create(
            user=self.user,
            ai_search=self.ai_search,
            created_at=now(),
            is_used=True
        )
        self.site = Site.objects.create(
            url="https://s1.com",
            link_list=self.link_list,
            is_active=True,
            created_at=now()
        )
        SearchResultFactory.create(ai_search=self.ai_search)

    def _make_website(self, url):
        return WebsiteFactory.create()

    @patch("apps.core.services.ai.ai_results_fetcher.request_results")
    def test_fetch_search_results_success(self, mock_request):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"result": "ok"}
        mock_request.return_value = mock_resp
        fetch_search_results(str(self.ai_search.uid), user_search=self.user_search)

    @patch("apps.core.services.ai.ai_results_fetcher.request_results")
    def test_fetch_search_results_non_200_marks_failed(self, mock_request):
        mock_resp = MagicMock()
        mock_resp.status_code = 500
        mock_resp.json.return_value = {"error": "server error"}
        mock_request.return_value = mock_resp
        fetch_search_results(str(self.ai_search.uid), user_search=self.user_search)
        mock_request.assert_called_once()
        self.ai_search.refresh_from_db()
        self.user_search.refresh_from_db()

        self.assertEqual(self.ai_search.status, "FAILED")
        self.assertEqual(self.ai_search.state, "FAILED")
        self.assertFalse(self.user_search.is_used)

    @patch("apps.core.services.ai.ai_results_fetcher.request_results")
    def test_fetch_search_results_json_decode_error(self, mock_request):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.side_effect = json.JSONDecodeError("err", "doc", 0)
        mock_resp.text = "raw text"
        mock_request.return_value = mock_resp

        data = fetch_search_results(str(self.ai_search.uid), user_search=self.user_search)
        self.assertEqual(data, "raw text")

    def test_fetch_search_results_no_ai_search(self):
        result = fetch_search_results(str(uuid.uuid4()), user_search=self.user_search)
        self.assertIsNone(result)"""


class SearchResultViewsTests(APITestCase):

    def setUp(self):
        self.owner = UserFactory()
        self.other_user = UserFactory()
        self.ai_search = AISearchFactory(user=self.owner)
        self.website = WebsiteFactory(user=self.owner, url="example.com")
        self.search_result = SearchResultFactory(ai_search=self.ai_search)

        self.url = f"/backlinks/ai-search/result/{self.search_result.uid}/"

    def test_put_success(self):
        self.client.force_authenticate(user=self.owner)
        data = {
            "anchor_text": "here",
            "description": "New description",
            "your_link": "https://example.com/new-page",
            "attachments": [],
            "directions": "Link inserts",
            "price": 22
        }

        response = self.client.put(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.search_result.refresh_from_db()
        self.assertEqual(self.search_result.anchor_text, "here")
        self.assertEqual(self.search_result.website.url, "example.com")

    def test_patch_success(self):
        self.client.force_authenticate(user=self.owner)
        data = {
            "your_link": "https://example.com/new-page",
        }
        response = self.client.patch(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.search_result.refresh_from_db()

    def test_put_forbidden_if_not_owner(self):
        self.client.force_authenticate(user=self.other_user)
        data = {
            "your_link": "https://example.com",
        }
        response = self.client.patch(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Not allowed", response.data["details"])

    def test_put_forbidden_if_website_not_owned(self):
        self.client.force_authenticate(user=self.owner)
        data = {
            "title": "Invalid Domain",
            "your_link": "https://notyourdomain.com",
        }
        response = self.client.patch(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("is not on your website list", response.data["details"])



class GetDomainTests(TestCase):
    def test_with_subdomain(self):
        url = "https://blog.example.com/path"
        result = get_domain(url)
        self.assertEqual(result, "blog.example.com")

    def test_without_subdomain(self):
        url = "https://example.com"
        result = get_domain(url)
        self.assertEqual(result, "example.com")

    def test_with_multiple_subdomains(self):
        url = "https://a.b.example.co.uk"
        result = get_domain(url)
        self.assertEqual(result, "a.b.example.co.uk")

    def test_with_http(self):
        url = "http://example.org/page"
        result = get_domain(url)
        self.assertEqual(result, "example.org")

    def test_with_www(self):
        url = "https://www.example.net"
        result = get_domain(url)
        self.assertEqual(result, "www.example.net")