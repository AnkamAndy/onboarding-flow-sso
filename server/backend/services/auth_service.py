from backend.models import User
from backend.services.jwt_service import issue_jwt


_EXCLUDE_FIELDS = {"password", "salt"}


class AuthenticationError(Exception):
    pass


class RegistrationError(Exception):
    pass


def authenticate_user(username: str, password: str) -> dict:
    try:
        user = User.objects.get(username=username)
    except User.DoesNotExist:
        raise AuthenticationError(f"No user found for username: {username}")

    if not user.verify_password(password):
        raise AuthenticationError("Wrong username and/or password")

    token = issue_jwt(user.id)
    user_dict = user.to_dict()
    user_dict["token"] = token
    return user_dict


def register_user(username: str, email: str, password: str) -> dict:
    user = User(
        username=username,
        email=email,
        password=password,
    )
    user.save()

    token = issue_jwt(user.id)
    user_dict = user.to_dict()
    user_dict["token"] = token
    return user_dict


def get_user_profile(user) -> dict:
    user_json_fields = [
        "id",
        "username",
        "email",
        "photoUrl",
        "firstName",
        "lastName",
        "completedOnboarding",
        "createdAt",
        "updatedAt",
    ]
    user_dict = user.to_dict(user_json_fields)
    user_dict["is_sso"] = user.is_sso
    return user_dict
