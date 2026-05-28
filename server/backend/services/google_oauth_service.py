import hashlib
import os
import random
import string

from backend.models import SocialAccount, User


def make_unusable_password() -> str:
    return hashlib.sha256(os.urandom(32)).hexdigest()


def unique_username(base: str) -> str:
    username = base
    while User.objects.filter(username=username).exists():
        suffix = "".join(random.choices(string.digits, k=4))
        username = f"{base}{suffix}"
    return username


def find_or_create_user(google_profile: dict) -> tuple:
    """Returns (user, created) where created=True means a new User was inserted."""
    sub = google_profile["sub"]
    email = google_profile["email"]

    try:
        sa = SocialAccount.objects.get(provider="google", provider_user_id=sub)
        return sa.user, False
    except SocialAccount.DoesNotExist:
        pass

    try:
        user = User.objects.get(email=email)
        SocialAccount.objects.create(user=user, provider="google", provider_user_id=sub)
        return user, False
    except User.DoesNotExist:
        pass

    base = email.split("@")[0]
    username = unique_username(base)

    user = User(
        username=username,
        email=email,
        firstName=google_profile.get("given_name", ""),
        lastName=google_profile.get("family_name", ""),
        photoUrl=google_profile.get("picture", ""),
        password=make_unusable_password(),
        salt="",
    )
    user._skip_password_hash = True
    user.save()

    SocialAccount.objects.create(user=user, provider="google", provider_user_id=sub)
    return user, True
