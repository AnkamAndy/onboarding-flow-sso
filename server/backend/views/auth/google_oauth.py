import datetime
import hashlib
import os
import random
import string

import jwt
from django.conf import settings
from django.http import HttpResponseRedirect
from requests_oauthlib import OAuth2Session
from rest_framework.views import APIView
from rest_framework.request import Request

from backend.models import SocialAccount, User

_GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
_GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
_GOOGLE_SCOPES = ["openid", "email", "profile"]


def _make_unusable_password() -> str:
    return hashlib.sha256(os.urandom(32)).hexdigest()


def _issue_jwt(user_id: int) -> str:
    return jwt.encode(
        {
            "id": user_id,
            "exp": datetime.datetime.utcnow() + datetime.timedelta(seconds=86400),
        },
        settings.SECRET_KEY,
        algorithm="HS256",
    )


def _unique_username(base: str) -> str:
    username = base
    while User.objects.filter(username=username).exists():
        suffix = "".join(random.choices(string.digits, k=4))
        username = f"{base}{suffix}"
    return username


def _find_or_create_user(google_profile: dict) -> tuple:
    """Returns (user, created) where created=True means a new User was inserted."""
    sub = google_profile["sub"]
    email = google_profile["email"]

    # 1. Existing SSO link
    try:
        sa = SocialAccount.objects.get(provider="google", provider_user_id=sub)
        return sa.user, False
    except SocialAccount.DoesNotExist:
        pass

    # 2. Email match — link to existing password account
    try:
        user = User.objects.get(email=email)
        SocialAccount.objects.create(user=user, provider="google", provider_user_id=sub)
        return user, False
    except User.DoesNotExist:
        pass

    # 3. Brand new user
    base = email.split("@")[0]
    username = _unique_username(base)

    user = User(
        username=username,
        email=email,
        firstName=google_profile.get("given_name", ""),
        lastName=google_profile.get("family_name", ""),
        photoUrl=google_profile.get("picture", ""),
        password=_make_unusable_password(),
        salt="",
    )
    user._skip_password_hash = True
    user.save()

    SocialAccount.objects.create(user=user, provider="google", provider_user_id=sub)
    return user, True


class GoogleLoginView(APIView):
    def get(self, request: Request):
        oauth = OAuth2Session(
            client_id=settings.GOOGLE_CLIENT_ID,
            redirect_uri=settings.GOOGLE_REDIRECT_URI,
            scope=_GOOGLE_SCOPES,
        )
        authorization_url, state = oauth.authorization_url(
            _GOOGLE_AUTH_URL,
            access_type="online",
        )
        request.session["oauth_state"] = state
        request.session.save()
        return HttpResponseRedirect(authorization_url)


class GoogleCallbackView(APIView):
    def get(self, request: Request):
        if request.GET.get("error"):
            return HttpResponseRedirect(f"{settings.FRONTEND_URL}/login?error=google_auth_failed")

        stored_state = request.session.get("oauth_state")
        incoming_state = request.GET.get("state")
        if not stored_state or stored_state != incoming_state:
            return HttpResponseRedirect(f"{settings.FRONTEND_URL}/login?error=invalid_state")

        try:
            oauth = OAuth2Session(
                client_id=settings.GOOGLE_CLIENT_ID,
                redirect_uri=settings.GOOGLE_REDIRECT_URI,
                state=stored_state,
            )
            oauth.fetch_token(
                _GOOGLE_TOKEN_URL,
                client_secret=settings.GOOGLE_CLIENT_SECRET,
                code=request.GET.get("code"),
            )
            userinfo_response = oauth.get(_GOOGLE_USERINFO_URL)
            google_profile = userinfo_response.json()

            user, _ = _find_or_create_user(google_profile)
            token = _issue_jwt(user.id)

            del request.session["oauth_state"]
            request.session.save()

            if user.completedOnboarding:
                redirect_path = "home"
            else:
                redirect_path = "onboarding"

            return HttpResponseRedirect(
                f"{settings.FRONTEND_URL}/sso/callback?token={token}&next={redirect_path}"
            )
        except Exception:
            return HttpResponseRedirect(f"{settings.FRONTEND_URL}/login?error=google_auth_failed")
