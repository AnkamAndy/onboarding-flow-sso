import datetime

import jwt
from rest_framework.test import APITestCase

from backend.models import SocialAccount, User
from backend.settings import SECRET_KEY


def _make_jwt(user_id):
    return jwt.encode(
        {"id": user_id, "exp": datetime.datetime.utcnow() + datetime.timedelta(seconds=86400)},
        SECRET_KEY,
        algorithm="HS256",
    )


def _make_user(username="user", email="user@example.com", password="pass123", **kwargs):
    user = User(username=username, email=email, password=password, **kwargs)
    user.save()
    return user


STEP2_PAYLOAD = {
    "steps": [
        [
            {"name": "country", "value": "Canada"},
            {"name": "receiveNotifications", "value": True},
            {"name": "receiveUpdates", "value": False},
        ]
    ]
}


class SSOOnboardingTestCase(APITestCase):
    def test_sso_user_submits_step2_only(self):
        """SSO user with pre-filled firstName can submit Step 2 fields only."""
        user = _make_user(username="ssouser", email="sso@example.com")
        User.objects.filter(id=user.id).update(firstName="Jane", lastName="Doe")
        user.refresh_from_db()
        SocialAccount.objects.create(user=user, provider="google", provider_user_id="sub-sso-1")

        token = _make_jwt(user.id)
        response = self.client.post(
            "/api/onboarding",
            STEP2_PAYLOAD,
            format="json",
            HTTP_X_ACCESS_TOKEN=token,
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["completedOnboarding"])
        self.assertEqual(data["country"], "Canada")

    def test_non_sso_user_requires_firstname(self):
        """Non-SSO user without firstName must submit it; step-2-only payload is rejected."""
        user = _make_user(username="pwduser", email="pwd@example.com")
        token = _make_jwt(user.id)

        response = self.client.post(
            "/api/onboarding",
            STEP2_PAYLOAD,
            format="json",
            HTTP_X_ACCESS_TOKEN=token,
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("firstName", response.json()["error"])

    def test_auth_user_returns_is_sso_true(self):
        """GET /auth/user includes is_sso=True for users with a SocialAccount."""
        user = _make_user(username="ssocheck", email="ssocheck@example.com")
        SocialAccount.objects.create(user=user, provider="google", provider_user_id="sub-check")
        token = _make_jwt(user.id)

        response = self.client.get("/auth/user", HTTP_X_ACCESS_TOKEN=token)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["is_sso"])

    def test_auth_user_returns_is_sso_false(self):
        """GET /auth/user includes is_sso=False for plain password users."""
        user = _make_user(username="pwdcheck", email="pwdcheck@example.com")
        token = _make_jwt(user.id)

        response = self.client.get("/auth/user", HTTP_X_ACCESS_TOKEN=token)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["is_sso"])

    def test_auth_user_returns_firstname_and_lastname(self):
        """GET /auth/user includes firstName and lastName fields."""
        user = _make_user(username="namecheck", email="namecheck@example.com")
        User.objects.filter(id=user.id).update(firstName="Alice", lastName="Smith")
        token = _make_jwt(user.id)

        response = self.client.get("/auth/user", HTTP_X_ACCESS_TOKEN=token)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["firstName"], "Alice")
        self.assertEqual(data["lastName"], "Smith")

    def test_auth_user_returns_completed_onboarding(self):
        """GET /auth/user includes completedOnboarding field."""
        user = _make_user(username="donecheck", email="donecheck@example.com")
        User.objects.filter(id=user.id).update(completedOnboarding=True)
        token = _make_jwt(user.id)

        response = self.client.get("/auth/user", HTTP_X_ACCESS_TOKEN=token)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["completedOnboarding"])
