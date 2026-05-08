from django.contrib.auth.middleware import get_user
from django.http import HttpResponse, JsonResponse
from rest_framework.request import Request
from rest_framework.views import APIView

from backend.models import User

_STEPS = [
    [
        {
            "name": "firstName",
            "label": "First Name",
            "type": "text",
            "required": True,
        },
        {
            "name": "lastName",
            "label": "Last Name",
            "type": "text",
        },
        {
            "name": "bio",
            "label": "Bio",
            "type": "multiline-text",
        },
    ],
    [
        {
            "name": "country",
            "label": "Country",
            "type": "text",
            "required": True,
        },
        {
            "name": "receiveNotifications",
            "label": "I would like to receive email notifications for new messages when I'm logged out",
            "type": "yes-no",
            "required": True,
        },
        {
            "name": "receiveUpdates",
            "label": "I would like to receive updates about the product via email",
            "type": "yes-no",
            "required": True,
        },
    ],
]

_ALLOWED_FIELDS = {"firstName", "lastName", "bio", "country", "receiveNotifications", "receiveUpdates"}

_EXCLUDE_FIELDS = {"password", "salt"}


def _parse_steps_payload(steps):
    if not isinstance(steps, list):
        return None, "steps must be a list"
    merged = {}
    for step in steps:
        if not isinstance(step, list):
            return None, "each step must be a list"
        for item in step:
            if not isinstance(item, dict):
                return None, "each form field must be an object"
            name = item.get("name")
            if name not in _ALLOWED_FIELDS:
                continue
            if "value" not in item:
                return None, f"Missing value for field: {name}"
            merged[name] = item.get("value")
    return merged, None


def _validate_required_onboarding_values(values: dict, user=None):
    for step in _STEPS:
        for field in step:
            if not field.get("required"):
                continue
            name = field["name"]
            typ = field["type"]
            if name not in values:
                # SSO users may have fields pre-filled on the User record — skip if so
                if user and getattr(user, name, None):
                    continue
                return f"Missing required field: {name}"
            val = values[name]
            if typ == "yes-no":
                if not isinstance(val, bool):
                    return f"Invalid value for {name}: a yes or no answer is required"
            else:
                if not isinstance(val, str) or not val.strip():
                    return f"Invalid value for {name}: cannot be empty"
    return None


class Onboarding(APIView):
    def get(self, request: Request):
        """Get onboarding form schema"""
        try:
            user = get_user(request)

            if user.is_anonymous:
                return HttpResponse(status=401)

            return JsonResponse({"steps": _STEPS}, safe=False)
        except Exception as e:
            return HttpResponse(status=500)

    def post(self, request: Request):
        """Save onboarding form responses for the authenticated user"""
        try:
            user = get_user(request)

            if user.is_anonymous:
                return HttpResponse(status=401)

            if user.completedOnboarding:
                return JsonResponse({"error": "Onboarding already completed"}, status=400)

            steps = request.data.get("steps", [])
            merged, parse_error = _parse_steps_payload(steps)
            if parse_error:
                return JsonResponse({"error": parse_error}, status=400)

            validation_error = _validate_required_onboarding_values(merged, user=user)
            if validation_error:
                return JsonResponse({"error": validation_error}, status=400)

            updates = {"completedOnboarding": True}
            for name, value in merged.items():
                updates[name] = value

            User.objects.filter(id=user.id).update(**updates)
            updated_user = User.objects.get(id=user.id)

            user_dict = {k: v for k, v in updated_user.to_dict().items() if k not in _EXCLUDE_FIELDS}

            return JsonResponse(user_dict, status=200)
        except Exception as e:
            return HttpResponse(status=500)
