from django.urls import reverse
from rest_framework.test import APIClient, APITestCase, APIRequestFactory, force_authenticate
from rest_framework import status
from django.contrib.auth import get_user_model
from unittest.mock import patch
from backlinks.models import UserSearch, UserBacklink
from accounts.models import UserPlan
from admin_users.models import Subscription
from accounts.enums import PlanStatus
from . import views

User = get_user_model()

class SetPlanTests(APITestCase):
    def setUp(self):
        self.client = APIRequestFactory()
        self.user = User.objects.create_user(email='user1@mail.com', password='password', username="")
        self.subscription = Subscription.objects.create(
            plan="Free Plan", 
            price_per_month=0, 
            sites_on_linked_list=5,
            searches_per_month=10
        )
        self.url = "/set-plan"
        self.view = views.SetPlan.as_view()

    def test_user_must_be_authenticated(self):
        request = self.client.post(self.url, {"subscription_uid": self.subscription.uid})
        response = self.view(request)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    @patch('accounts.models.User.retrieve_stripe_customer')
    def test_user_already_on_plan(self, mock_retrieve_stripe_customer):
        self.user.plan = self.subscription
        self.user.save()

        request = self.client.post(self.url, {"subscription_uid": self.subscription.uid})
        force_authenticate(request, user=self.user)
        response = self.view(request)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["details"], "You are already on this plan")

    @patch('accounts.models.User.retrieve_stripe_customer')
    def test_no_verified_payment_method(self, mock_retrieve_stripe_customer):
        mock_retrieve_stripe_customer.return_value = {"invoice_settings": {}}
        request = self.client.post(self.url, {"subscription_uid": self.subscription.uid})
        force_authenticate(request, user=self.user)
        response = self.view(request)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(response.data["details"], "User cannot select plan until you attach a Verified Payment Method")

    @patch('accounts.models.User.retrieve_stripe_customer')
    @patch('accounts.models.User.get_latest_subscription_invoice_url')
    @patch('accounts.models.User.create_stripe_subscription')
    def test_successful_plan_update(self, mock_create_subscription, mock_get_invoice_url, mock_retrieve_stripe_customer):
        mock_retrieve_stripe_customer.return_value = {"invoice_settings": {"default_payment_method": "pm_123"}}
        mock_get_invoice_url.return_value = "https://stripe.com/invoice"

        request = self.client.post(self.url, {"subscription_uid": self.subscription.uid})
        force_authenticate(request, user=self.user)
        response = self.view(request)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.plan, self.subscription)
        self.assertEqual(self.user.plan_status, PlanStatus.ACTIVE.value)
        self.assertEqual(UserSearch.objects.filter(user=self.user).count(), 10)
        self.assertEqual(UserBacklink.objects.filter(user=self.user).count(), 5)
        self.assertTrue(UserPlan.objects.filter(user=self.user, plan=self.subscription).exists())
        self.assertEqual(response.data["url"], "https://stripe.com/invoice")