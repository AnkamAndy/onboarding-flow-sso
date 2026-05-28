from django.contrib.auth.middleware import get_user
from django.http import HttpResponse, JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from backend.services.onboarding_service import (
    get_onboarding_schema,
    submit_onboarding,
    OnboardingValidationError,
)


class Onboarding(APIView):
    def get(self, request: Request):
        """Get onboarding form schema"""
        try:
            user = get_user(request)

            if user.is_anonymous:
                return HttpResponse(status=401)

            return JsonResponse(get_onboarding_schema(), safe=False)
        except Exception as e:
            return HttpResponse(status=500)

    def post(self, request: Request):
        """Save onboarding form responses for the authenticated user"""
        try:
            user = get_user(request)

            if user.is_anonymous:
                return HttpResponse(status=401)

            steps = request.data.get("steps", [])
            user_dict = submit_onboarding(user, steps)
            return JsonResponse(user_dict, status=200)
        except OnboardingValidationError as e:
            return JsonResponse({"error": str(e)}, status=400)
        except Exception as e:
            return HttpResponse(status=500)
