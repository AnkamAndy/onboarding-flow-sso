import datetime
from unittest.mock import MagicMock, patch

import jwt
from rest_framework.test import APITestCase

from backend.models import SocialAccount, User
from backend.settings import SECRET_KEY
from backend.views.auth.google_oauth import _find_or_create_user, _issue_jwt


def _mock_google_profile(
    sub="google-sub-001",
    email="newuser@example.com",
    given_name="Jane",
    family_name="Doe",
    picture="https://example.com/photo.jpg",
):
    return {
        "sub": sub,
        "email": email,
        "given_name": given_name,
        "family_name": family_name,
        "picture": picture,
    }


def _mock_oauth_session(profile: dict):
    """Return a patched OAuth2Session that returns the given profile from userinfo."""
    mock_session = MagicMock()
    mock_response = MagicMock()
    mock_response.json.return_value = profile
    mock_session.return_value.authorization_url.return_value = (
        "https://accounts.google.com/o/oauth2/v2/auth?state=teststate",
        "teststate",
    )
    mock_session.return_value.fetch_token.return_value = {"access_token": "fake-token"}
    mock_session.return_value.get.return_value = mock_response
    return mock_session


class GoogleLoginViewTestCase(APITestCase):
    @patch("backend.views.auth.google_oauth.OAuth2Session")
    def test_google_login_redirects_to_google(self, mock_session_cls):
        mock_session_cls.return_value.authorization_url.return_value = (
            "https://accounts.google.com/o/oauth2/v2/auth?client_id=x&state=abc",
            "abc",
        )
        response = self.client.get("/auth/google/login")
        self.assertEqual(response.status_code, 302)
        self.assertIn("accounts.google.com", response["Location"])

    @patch("backend.views.auth.google_oauth.OAuth2Session")
    def test_google_login_stores_state_in_session(self, mock_session_cls):
        mock_session_cls.return_value.authorization_url.return_value = (
            "https://accounts.google.com/o/oauth2/v2/auth?state=mystate",
            "mystate",
        )
        self.client.get("/auth/google/login")
        self.assertEqual(self.client.session.get("oauth_state"), "mystate")


class GoogleCallbackViewTestCase(APITestCase):
    def _set_session_state(self, state="teststate"):
        session = self.client.session
        session["oauth_state"] = state
        session.save()

    @patch("backend.views.auth.google_oauth.OAuth2Session")
    def test_callback_creates_new_user(self, mock_session_cls):
        profile = _mock_google_profile()
        mock_session_cls.side_effect = _mock_oauth_session(profile).side_effect
        mock_session_cls.return_value = _mock_oauth_session(profile).return_value

        self._set_session_state("teststate")
        response = self.client.get(
            "/auth/google/callback", {"code": "authcode", "state": "teststate"}
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/sso/callback", response["Location"])
        self.assertIn("token=", response["Location"])
        self.assertTrue(User.objects.filter(email="newuser@example.com").exists())
        self.assertTrue(
            SocialAccount.objects.filter(provider="google", provider_user_id="google-sub-001").exists()
        )

    @patch("backend.views.auth.google_oauth.OAuth2Session")
    def test_callback_links_existing_user_by_email(self, mock_session_cls):
        existing = User(username="existing", email="newuser@example.com", password="pass123")
        existing.save()

        profile = _mock_google_profile(sub="brand-new-sub")
        mock_session_cls.return_value = _mock_oauth_session(profile).return_value

        self._set_session_state("teststate")
        self.client.get("/auth/google/callback", {"code": "authcode", "state": "teststate"})

        self.assertEqual(User.objects.count(), 1)
        sa = SocialAccount.objects.get(provider="google", provider_user_id="brand-new-sub")
        self.assertEqual(sa.user, existing)

    @patch("backend.views.auth.google_oauth.OAuth2Session")
    def test_callback_returns_existing_sso_user(self, mock_session_cls):
        user = User(username="ssouser", email="sso@example.com", password="pass123")
        user.save()
        SocialAccount.objects.create(user=user, provider="google", provider_user_id="existing-sub")

        profile = _mock_google_profile(sub="existing-sub", email="sso@example.com")
        mock_session_cls.return_value = _mock_oauth_session(profile).return_value

        self._set_session_state("teststate")
        self.client.get("/auth/google/callback", {"code": "authcode", "state": "teststate"})

        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(SocialAccount.objects.count(), 1)

    @patch("backend.views.auth.google_oauth.OAuth2Session")
    def test_callback_completed_onboarding_redirects_to_home(self, mock_session_cls):
        user = User(username="doneuser", email="done@example.com", password="pass123")
        user.save()
        User.objects.filter(id=user.id).update(completedOnboarding=True)
        SocialAccount.objects.create(user=user, provider="google", provider_user_id="done-sub")

        profile = _mock_google_profile(sub="done-sub", email="done@example.com")
        mock_session_cls.return_value = _mock_oauth_session(profile).return_value

        self._set_session_state("teststate")
        response = self.client.get(
            "/auth/google/callback", {"code": "authcode", "state": "teststate"}
        )

        self.assertIn("next=home", response["Location"])

    @patch("backend.views.auth.google_oauth.OAuth2Session")
    def test_callback_new_user_redirects_to_onboarding(self, mock_session_cls):
        profile = _mock_google_profile(sub="new-sub-999", email="brand@new.com")
        mock_session_cls.return_value = _mock_oauth_session(profile).return_value

        self._set_session_state("teststate")
        response = self.client.get(
            "/auth/google/callback", {"code": "authcode", "state": "teststate"}
        )

        self.assertIn("next=onboarding", response["Location"])

    def test_callback_invalid_state_redirects(self):
        self._set_session_state("correct-state")
        response = self.client.get(
            "/auth/google/callback", {"code": "authcode", "state": "wrong-state"}
        )
        self.assertIn("/login?error=invalid_state", response["Location"])

    def test_callback_missing_session_state_redirects(self):
        response = self.client.get(
            "/auth/google/callback", {"code": "authcode", "state": "somestate"}
        )
        self.assertIn("/login?error=invalid_state", response["Location"])

    def test_callback_error_param_redirects(self):
        response = self.client.get("/auth/google/callback", {"error": "access_denied"})
        self.assertIn("/login?error=google_auth_failed", response["Location"])

    @patch("backend.views.auth.google_oauth.OAuth2Session")
    def test_new_user_has_google_profile_fields(self, mock_session_cls):
        profile = _mock_google_profile(
            sub="profile-sub",
            email="profile@example.com",
            given_name="Alice",
            family_name="Smith",
            picture="https://example.com/alice.jpg",
        )
        mock_session_cls.return_value = _mock_oauth_session(profile).return_value

        self._set_session_state("teststate")
        self.client.get("/auth/google/callback", {"code": "authcode", "state": "teststate"})

        user = User.objects.get(email="profile@example.com")
        self.assertEqual(user.firstName, "Alice")
        self.assertEqual(user.lastName, "Smith")
        self.assertEqual(user.photoUrl, "https://example.com/alice.jpg")

    @patch("backend.views.auth.google_oauth.OAuth2Session")
    def test_sso_user_password_not_verifiable(self, mock_session_cls):
        profile = _mock_google_profile(sub="pwd-sub", email="pwd@example.com")
        mock_session_cls.return_value = _mock_oauth_session(profile).return_value

        self._set_session_state("teststate")
        self.client.get("/auth/google/callback", {"code": "authcode", "state": "teststate"})

        user = User.objects.get(email="pwd@example.com")
        self.assertFalse(user.verify_password("anything"))
        self.assertFalse(user.verify_password(""))

    @patch("backend.views.auth.google_oauth.OAuth2Session")
    def test_state_consumed_after_callback(self, mock_session_cls):
        profile = _mock_google_profile(sub="state-sub", email="state@example.com")
        mock_session_cls.return_value = _mock_oauth_session(profile).return_value

        self._set_session_state("teststate")
        self.client.get("/auth/google/callback", {"code": "authcode", "state": "teststate"})

        self.assertIsNone(self.client.session.get("oauth_state"))


class FindOrCreateUserTestCase(APITestCase):
    def test_creates_new_user_from_profile(self):
        profile = _mock_google_profile()
        user, created = _find_or_create_user(profile)
        self.assertTrue(created)
        self.assertEqual(user.email, "newuser@example.com")
        self.assertEqual(user.firstName, "Jane")

    def test_returns_existing_sso_user(self):
        existing = User(username="ssoexist", email="ssoexist@example.com", password="pass")
        existing.save()
        SocialAccount.objects.create(user=existing, provider="google", provider_user_id="sub-exist")

        profile = _mock_google_profile(sub="sub-exist", email="ssoexist@example.com")
        user, created = _find_or_create_user(profile)
        self.assertFalse(created)
        self.assertEqual(user.id, existing.id)

    def test_links_existing_email_user(self):
        existing = User(username="emailuser", email="emailuser@example.com", password="pass")
        existing.save()

        profile = _mock_google_profile(sub="new-google-sub", email="emailuser@example.com")
        user, created = _find_or_create_user(profile)
        self.assertFalse(created)
        self.assertEqual(user.id, existing.id)
        self.assertTrue(SocialAccount.objects.filter(user=existing, provider="google").exists())
