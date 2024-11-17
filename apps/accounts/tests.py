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
from rest_framework.test import APIClient
from rest_framework import status
from django.core import mail
from .models import VerificationCode, Role, Discovery, Interest, UserInterest
from django.test import TestCase
from rest_framework.test import APIClient
from .serializers import (
    NameUIDSerializer, UserProfileSerializer, UserDetailSerializer, UserProfileSerializer,
)
import base64
from django.contrib.auth import get_user_model
import uuid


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


class SendOTPTests(APITestCase):
    def setUp(self):
        self.client = APIRequestFactory()
        self.url = "/send-otp/"  # Adjust the URL based on your configuration
        self.email = "test@example.com"
        self.existing_user = User.objects.create(email=self.email)
        self.view = views.SendOTP.as_view()

    def test_send_otp_to_new_email(self):
        """Test sending OTP to a new email address"""
        new_email = "newuser@example.com"
        request = self.client.post(self.url, {"email": new_email}, format="json")
        response = self.view(request)
        response.render()
        # Assertions
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["message"], 
            "Verification code has been sent! Check your email"
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [new_email])
        self.assertTrue(
            VerificationCode.objects.filter(email=new_email).exists()
        )

    def test_send_otp_to_existing_email(self):
        """Test sending OTP to an email address that already exists"""
        request = self.client.post(self.url, {"email": self.email}, format="json")
        response = self.view(request)
        response.render()

        # Assertions
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            response.data["message"], 
            "an account with this email already exists"
        )
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(
            VerificationCode.objects.filter(email=self.email).exists()
        )

    def test_send_otp_with_empty_email(self):
        """Test sending OTP with an empty email"""
        request = self.client.post(self.url, {"email": ""}, format="json")
        response = self.view(request)
        # Assertions
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)  # Serializer should return validation error
        self.assertEqual(len(mail.outbox), 0)


class RoleListTests(TestCase):
    def setUp(self):
        self.client = APIRequestFactory()
        self.url = "/roles/"  
        self.roles = Role.objects.all()
        self.view = views.RoleList.as_view()

    def test_get_all_roles(self):
        """Test retrieving all roles"""
        request = self.client.get(self.url)
        response = self.view(request)
        # Assertions
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        serialized_data = NameUIDSerializer(self.roles, many=True).data
        self.assertEqual(response.data["roles"], serialized_data)


class DiscoveryListTests(TestCase):
    def setUp(self):
        self.client = APIRequestFactory()
        self.url = "/discoveries/"
        self.discoveries = Discovery.objects.all()
        self.view = views.DiscoveryList.as_view()

    def test_get_all_roles(self):
        """Test retrieving all discoveries"""
        request = self.client.get(self.url)
        response = self.view(request)
        # Assertions
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        serialized_data = NameUIDSerializer(self.discoveries, many=True).data
        self.assertEqual(response.data["discoveries"], serialized_data)


class InterestListTests(TestCase):
    def setUp(self):
        self.client = APIRequestFactory()
        self.url = "/interests/"
        self.interests = Interest.objects.all()
        self.view = views.InterestList.as_view()

    def test_get_all_roles(self):
        """Test retrieving all discoveries"""
        request = self.client.get(self.url)
        response = self.view(request)
        # Assertions
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        serialized_data = NameUIDSerializer(self.interests, many=True).data
        self.assertEqual(response.data["interests"], serialized_data)


class OnboardTests(TestCase):
    def setUp(self):
        self.client = APIRequestFactory()
        self.url = "/onboard/"  # Adjust the URL to match your endpoint
        self.user = User.objects.create_user(
            email="testuser@example.com", password="password123", username="testuser@example.com"
        )
        self.role = Role.objects.first()
        self.discovery = Discovery.objects.first()
        self.interests = Interest.objects.all()
        self.view = views.Onboard.as_view()

    def test_onboard_success(self):
        """Test successful onboarding"""
        payload = {
            "role_uid": self.role.uid,
            "discovery_uid": self.discovery.uid,
            "interests": [self.interests[0].uid, self.interests[1].uid],
        }
        request = self.client.post(self.url, payload, format="json")
        force_authenticate(request, self.user)
        response = self.view(request)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, self.role)
        self.assertEqual(self.user.discovery, self.discovery)
        
        # Check User Interests
        user_interests = UserInterest.objects.filter(user=self.user)
        self.assertEqual(user_interests.count(), 2)
        self.assertTrue(
            all(interest.interest in self.interests for interest in user_interests)
        )
        
        # Check serialized response
        expected_data = UserProfileSerializer(self.user).data
        self.assertEqual(response.data["user"], expected_data)

    def test_onboard_invalid_role(self):
        """Test onboarding with invalid role UID"""
        payload = {
            "role_uid": uuid.uuid4(),
            "discovery_uid": self.discovery.uid,
            "interests": [self.interests[0].uid, self.interests[1].uid],
        }
        request = self.client.post(self.url, payload, format="json")
        force_authenticate(request, self.user)
        response = self.view(request)

        # Assertions
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_onboard_invalid_discovery(self):
        """Test onboarding with invalid discovery UID"""
        invalid_discovery_uid = uuid.uuid4()
        payload = {
            "role_uid": self.role.uid,
            "discovery_uid": uuid.uuid4(),
            "interests": [self.interests[0].uid, self.interests[1].uid],
        }
        request = self.client.post(self.url, payload, format="json")
        force_authenticate(request, self.user)
        response = self.view(request)
        # Assertions
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_onboard_invalid_interests(self):
        """Test onboarding with invalid interest UIDs"""
        invalid_uid = uuid.uuid4()
        payload = {
            "role_uid": self.role.uid,
            "discovery_uid": self.discovery.uid,
            "interests": [invalid_uid],
        }
        request = self.client.post(self.url, payload, format="json")
        force_authenticate(request, self.user)
        response = self.view(request)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_onboard_unauthenticated(self):
        """Test onboarding without authentication"""
        payload = {
            "role_uid": self.role.uid,
            "discovery_uid": self.discovery.uid,
            "interests": [self.interests[0].uid, self.interests[1].uid],
        }
        request = self.client.post(self.url, payload, format="json")
        response = self.view(request, self.user)

        # Assertions
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class AccountViewsTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = User.objects.create_user(
            email="testuser@example.com", password="password123", username="testuser@example.com"
        )
        self.view = views.AccountViews.as_view()
        self.url = "/account/"

    def test_get_user_profile(self):
        """Test retrieving the user profile"""
        request = self.factory.get(self.url)
        force_authenticate(request, user=self.user)
        response = self.view(request)

        # Assertions
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        expected_data = UserProfileSerializer(self.user).data
        self.assertEqual(response.data["user"], expected_data)

    def test_create_account_existing_email(self):
        """Test account creation with an existing email"""
        payload = {
            "first_name": "john",
            "last_name": "Doe",
            "email": self.user.email,
            "otp": "123456",
            "password": "new_password",
        }
        request = self.factory.post(self.url, payload, format="json")
        response = self.view(request)

        # Assertionsx
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["message"], "an account with this email already exists")

    def test_create_account_incorrect_otp(self):
        """Test account creation with an incorrect OTP"""
        payload = {
            "first_name": "john",
            "last_name": "Doe",
            "email": "new_email@mail.com",
            "otp": "23893",
            "password": "new_password",
        }
        request = self.factory.post(self.url, payload, format="json")
        response = self.view(request)

        # Assertions
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["message"], "Incorrect Otp")

    def test_update_user_profile_success(self):
        """Test updating the user profile successfully"""
        image_data = base64.b64encode(b"fake-image-content").decode("utf-8")
        profile_picture_base64 = f"data:image/png;base64,{image_data}"
        payload = {
            "password": "password123",
            "new_password": "new_secure_password",
            "first_name": "Updated",
            "last_name": "User",
            #"profile_picture": profile_picture_base64,
        }
        request = self.factory.patch(self.url, payload, format="json")
        force_authenticate(request, user=self.user)
        response = self.view(request)

        # Assertions
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("new_secure_password"))
        self.assertEqual(self.user.first_name, payload["first_name"])
        self.assertEqual(self.user.last_name, payload["last_name"])
        expected_data = UserDetailSerializer(self.user).data
        self.assertEqual(response.data["user"], expected_data)

    def test_update_user_profile_incorrect_password(self):
        """Test updating the user profile with an incorrect password"""
        payload = {
            "password": "wrong_password",
            "new_password": "new_secure_password",
        }
        request = self.factory.patch(self.url, payload, format="json")
        force_authenticate(request, user=self.user)
        response = self.view(request)

        # Assertions
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["detail"], "Incorrect Password")