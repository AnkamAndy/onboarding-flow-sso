import datetime

import jwt
from django.conf import settings


def issue_jwt(user_id: int) -> str:
    return jwt.encode(
        {
            "id": user_id,
            "exp": datetime.datetime.utcnow() + datetime.timedelta(seconds=86400),
        },
        settings.SECRET_KEY,
        algorithm="HS256",
    )
