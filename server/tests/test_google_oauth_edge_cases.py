from unittest.mock import MagicMock, patch

from rest_framework.test import APITestCase

from backend.models import SocialAccount, User
from backend.views.auth.google_oauth import _find_or_create_user


def _mock_profile(sub="sub-x", email="user@example.com", given_name="Test", family_name="User", picture=""):
    return {"sub": sub, "email": email, "given_name": given_name, "family_name": family_name, "picture": picture}


def _mock_oauth_returning(profile):
    mock_cls = MagicMock()
    mock_response = MagicMock()
    mock_response.json.return_value = profile
    mock_cls.return_value.fetch_token.return_value = {"access_token": "tok"}
    mock_cls.return_value.get.return_value = mock_response
    return mock_cls


class UsernameCollisionTestCase(APITestCase):
    def test_username_collision_generates_unique_username(self):
        """If the email-prefix username is taken, a unique suffix is appended."""
        User(username="jane", email="other@example.com", password="pass").save()

        profile = _mock_profile(sub="col-sub", email="jane@example.com")
        user, created = _find_or_create_user(profile)

        self.assertTrue(created)
        self.assertNotEqual(user.username, "jane")
        self.assertTrue(user.username.startswith("jane"))
        self.assertEqual(User.objects.count(), 2)

    def test_no_integrity_error_on_collision(self):
        """_find_or_create_user must not raise even when the base username exists."""
        for i in range(3):
            User(username=f"bob{i}", email=f"bob{i}@x.com", password="p").save()
        User(username="bob", email="other@x.com", password="p").save()

        profile = _mock_profile(sub="bob-sub", email="bob@example.com")
        try:
            user, _ = _find_or_create_user(profile)
        except Exception as e:
            self.fail(f"_find_or_create_user raised unexpectedly: {e}")


class SSOPasswordTestCase(APITestCase):
    def test_sso_user_password_not_verifiable(self):
        """An SSO-created user's password must never match any input string."""
        profile = _mock_profile(sub="pwd-sub", email="pwdtest@example.com")
        user, _ = _find_or_create_user(profile)

        self.assertFalse(user.verify_password("anything"))
        self.assertFalse(user.verify_password(""))
        self.assertFalse(user.verify_password(user.password))

    def test_sso_user_salt_is_empty(self):
        profile = _mock_profile(sub="salt-sub", email="salttest@example.com")
        user, _ = _find_or_create_user(profile)
        self.assertEqual(user.salt, "")


class CallbackErrorHandlingTestCase(APITestCase):
    def _set_session_state(self, state="teststate"):
        session = self.client.session
        session["oauth_state"] = state
        session.save()

    @patch("backend.views.auth.google_oauth.OAuth2Session")
    def test_token_fetch_failure_redirects_gracefully(self, mock_cls):
        mock_cls.return_value.fetch_token.side_effect = Exception("network error")
        self._set_session_state("teststate")

        response = self.client.get(
            "/auth/google/callback", {"code": "code", "state": "teststate"}
        )

        self.assertIn("/login?error=google_auth_failed", response["Location"])

    @patch("backend.views.auth.google_oauth.OAuth2Session")
    def test_userinfo_fetch_failure_redirects_gracefully(self, mock_cls):
        mock_cls.return_value.fetch_token.return_value = {"access_token": "tok"}
        mock_cls.return_value.get.side_effect = Exception("timeout")
        self._set_session_state("teststate")

        response = self.client.get(
            "/auth/google/callback", {"code": "code", "state": "teststate"}
        )

        self.assertIn("/login?error=google_auth_failed", response["Location"])


class NoDuplicateSocialAccountTestCase(APITestCase):
    def test_no_duplicate_social_account_on_repeated_login(self):
        """Calling _find_or_create_user twice with the same sub must not create duplicates."""
        profile = _mock_profile(sub="dup-sub", email="dup@example.com")

        _find_or_create_user(profile)
        _find_or_create_user(profile)

        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(SocialAccount.objects.filter(provider="google", provider_user_id="dup-sub").count(), 1)

    def test_state_consumed_after_successful_callback(self):
        """oauth_state session key must be deleted after a successful callback."""
        profile = _mock_profile(sub="state-sub", email="state@example.com")
        mock_cls = _mock_oauth_returning(profile)

        with patch("backend.views.auth.google_oauth.OAuth2Session", mock_cls):
            session = self.client.session
            session["oauth_state"] = "teststate"
            session.save()

            self.client.get("/auth/google/callback", {"code": "code", "state": "teststate"})

        self.assertIsNone(self.client.session.get("oauth_state"))
