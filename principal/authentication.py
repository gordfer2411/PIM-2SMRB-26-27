from django.contrib.auth.backends import ModelBackend

from allauth.account.auth_backends import AuthenticationBackend


def email_is_verified(user):
    verification = getattr(user, 'email_verification', None)
    return bool(verification and verification.email_verified)


class VerifiedEmailBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        user = super().authenticate(
            request,
            username=username,
            password=password,
            **kwargs,
        )
        if user is not None and not email_is_verified(user):
            return None
        return user


class VerifiedAllauthBackend(AuthenticationBackend):
    def authenticate(self, request, **credentials):
        user = super().authenticate(request, **credentials)
        if user is not None and not email_is_verified(user):
            return None
        return user
