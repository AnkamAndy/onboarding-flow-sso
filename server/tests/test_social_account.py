import datetime

import jwt
from django.db import IntegrityError
from rest_framework.test import APITestCase

from backend.models import SocialAccount, User
from backend.settings import SECRET_KEY


def make_user(username="testuser", email="test@example.com", password="password123"):
    user = User(username=username, email=email, password=password)
    user.save()
    return user


class SocialAccountModelTestCase(APITestCase):
    def test_create_social_account(self):
        user = make_user()
        sa = SocialAccount(user=user, provider="google", provider_user_id="google-sub-123")
        sa.save()

        self.assertEqual(SocialAccount.objects.count(), 1)
        sa = SocialAccount.objects.get()
        self.assertEqual(sa.user, user)
        self.assertEqual(sa.provider, "google")
        self.assertEqual(sa.provider_user_id, "google-sub-123")
        self.assertIsNotNone(sa.created_at)

    def test_unique_together_constraint(self):
        user = make_user()
        SocialAccount.objects.create(user=user, provider="google", provider_user_id="same-sub")
        with self.assertRaises(IntegrityError):
            SocialAccount.objects.create(user=user, provider="google", provider_user_id="same-sub")

    def test_different_provider_allowed(self):
        user = make_user()
        SocialAccount.objects.create(user=user, provider="google", provider_user_id="sub-abc")
        SocialAccount.objects.create(user=user, provider="okta", provider_user_id="sub-abc")
        self.assertEqual(SocialAccount.objects.count(), 2)

    def test_cascade_delete(self):
        user = make_user()
        SocialAccount.objects.create(user=user, provider="google", provider_user_id="sub-xyz")
        self.assertEqual(SocialAccount.objects.count(), 1)
        user.delete()
        self.assertEqual(SocialAccount.objects.count(), 0)

    def test_skip_password_hash_flag(self):
        raw_password = "raw-not-hashed-value"
        user = User(username="sso-user", email="sso@example.com", password=raw_password)
        user._skip_password_hash = True
        user.save()

        saved = User.objects.get(username="sso-user")
        self.assertEqual(saved.password, raw_password)
        self.assertEqual(saved.salt, "")

    def test_skip_password_hash_false_by_default(self):
        user = make_user(username="normal-user", email="normal@example.com")
        saved = User.objects.get(username="normal-user")
        self.assertNotEqual(saved.password, "password123")
        self.assertTrue(saved.verify_password("password123"))
