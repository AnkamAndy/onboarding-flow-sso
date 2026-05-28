from backend.models import User


ONBOARDING_STEPS = [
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

_ALLOWED_FIELDS = {
    "firstName",
    "lastName",
    "bio",
    "country",
    "receiveNotifications",
    "receiveUpdates",
}

_EXCLUDE_FIELDS = {"password", "salt"}


class OnboardingValidationError(Exception):
    pass


def get_onboarding_schema() -> dict:
    return {"steps": ONBOARDING_STEPS}


def parse_steps_payload(steps) -> dict:
    if not isinstance(steps, list):
        raise OnboardingValidationError("steps must be a list")
    merged = {}
    for step in steps:
        if not isinstance(step, list):
            raise OnboardingValidationError("each step must be a list")
        for item in step:
            if not isinstance(item, dict):
                raise OnboardingValidationError("each form field must be an object")
            name = item.get("name")
            if name not in _ALLOWED_FIELDS:
                continue
            if "value" not in item:
                raise OnboardingValidationError(f"Missing value for field: {name}")
            merged[name] = item.get("value")
    return merged


def validate_required_fields(values: dict, user=None):
    for step in ONBOARDING_STEPS:
        for field in step:
            if not field.get("required"):
                continue
            name = field["name"]
            typ = field["type"]
            if name not in values:
                if user and getattr(user, name, None):
                    continue
                raise OnboardingValidationError(f"Missing required field: {name}")
            val = values[name]
            if typ == "yes-no":
                if not isinstance(val, bool):
                    raise OnboardingValidationError(
                        f"Invalid value for {name}: a yes or no answer is required"
                    )
            else:
                if not isinstance(val, str) or not val.strip():
                    raise OnboardingValidationError(
                        f"Invalid value for {name}: cannot be empty"
                    )


def submit_onboarding(user, steps_payload) -> dict:
    if user.completedOnboarding:
        raise OnboardingValidationError("Onboarding already completed")

    merged = parse_steps_payload(steps_payload)
    validate_required_fields(merged, user=user)

    updates = {"completedOnboarding": True}
    for name, value in merged.items():
        updates[name] = value

    User.objects.filter(id=user.id).update(**updates)
    updated_user = User.objects.get(id=user.id)

    return {k: v for k, v in updated_user.to_dict().items() if k not in _EXCLUDE_FIELDS}
