from django.conf import settings
from django.http import HttpResponseRedirect
from requests_oauthlib import OAuth2Session
from rest_framework.views import APIView
from rest_framework.request import Request

from backend.services.google_oauth_service import find_or_create_user
from backend.services.jwt_service import issue_jwt

_find_or_create_user = find_or_create_user
_issue_jwt = issue_jwt

_GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
_GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
_GOOGLE_SCOPES = ["openid", "email", "profile"]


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
            return HttpResponseRedirect(
                f"{settings.FRONTEND_URL}/login?error=google_auth_failed"
            )

        stored_state = request.session.get("oauth_state")
        incoming_state = request.GET.get("state")
        if not stored_state or stored_state != incoming_state:
            return HttpResponseRedirect(
                f"{settings.FRONTEND_URL}/login?error=invalid_state"
            )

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

            user, _ = find_or_create_user(google_profile)
            token = issue_jwt(user.id)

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
            return HttpResponseRedirect(
                f"{settings.FRONTEND_URL}/login?error=google_auth_failed"
            )
