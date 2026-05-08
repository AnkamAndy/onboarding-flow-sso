from django.db import models

from .utils import CustomModel


class SocialAccount(CustomModel):
    user = models.ForeignKey(
        "backend.User",
        on_delete=models.CASCADE,
        related_name="social_accounts",
    )
    provider = models.TextField()
    provider_user_id = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("provider", "provider_user_id")]
