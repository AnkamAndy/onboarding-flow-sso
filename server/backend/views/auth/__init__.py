from .google_oauth import GoogleLoginView, GoogleCallbackView  # noqa: F401
from django.contrib.auth.middleware import get_user
from django.db import IntegrityError
from django.http import HttpResponse, JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from backend.services.auth_service import (
    authenticate_user,
    register_user,
    get_user_profile,
    AuthenticationError,
)


class Login(APIView):
    def post(self, request: Request):
        """expects username and password in request.data"""
        try:
            body = request.data
            username = body.get("username")
            password = body.get("password")

            if not (username and password):
                return JsonResponse(
                    {
                        "error": "Username and password required",
                    },
                    status=400,
                )

            user_dict = authenticate_user(username, password)
            return JsonResponse(user_dict, status=200)
        except AuthenticationError as e:
            return JsonResponse({"error": str(e)}, status=401)
        except Exception as e:
            HttpResponse(status=500)


class Register(APIView):
    def post(self, request: Request):
        # expects {username, email, password} in request.data
        try:
            body = request.data
            username = body.get("username")
            password = body.get("password")
            email = body.get("email")
            if not (username and password and email):
                return JsonResponse(
                    {
                        "error": "Username, password, and email required",
                    },
                    status=400,
                )
            if len(password) < 6:
                return JsonResponse(
                    {
                        "error": "Password must be at least 6 characters",
                    },
                    status=400,
                )

            user_dict = register_user(username, email, password)
            return JsonResponse(user_dict, status=201)
        except IntegrityError as e:
            return JsonResponse({"error": "User already exists"}, status=401)
        except Exception as e:
            return HttpResponse(status=500)


class LogOut(APIView):
    def delete(self, request: Request):
        return HttpResponse(status=204)


class AuthenticatedUser(APIView):
    def get(self, request: Request):
        try:
            user = get_user(request)

            if user.is_anonymous:
                return JsonResponse({})

            user_dict = get_user_profile(user)
            return JsonResponse(user_dict)

        except Exception as e:
            return HttpResponse(status=500)
