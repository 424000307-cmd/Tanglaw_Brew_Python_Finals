import secrets

from django.conf import settings
from django.db import models


class ApiToken(models.Model):
    """One API token per user. The Tkinter dashboard sends it in the
    `Authorization: Token <key>` header instead of a username/password."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="api_token"
    )
    key = models.CharField(max_length=40, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Token for {self.user}"

    @staticmethod
    def generate_key():
        return secrets.token_hex(20)  # 40 hex characters

    @classmethod
    def issue_for(cls, user):
        """Create (or replace) the token for `user` and return it."""
        cls.objects.filter(user=user).delete()
        return cls.objects.create(user=user, key=cls.generate_key())
