import base64

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials
from requests.exceptions import RequestException


GMAIL_SEND_SCOPE = 'https://www.googleapis.com/auth/gmail.send'
GMAIL_MESSAGES_SEND_URL = (
    'https://gmail.googleapis.com/gmail/v1/users/me/messages/send'
)
GOOGLE_TOKEN_URI = 'https://oauth2.googleapis.com/token'


class GmailApiError(OSError):
    pass


class GmailApiEmailBackend(BaseEmailBackend):
    def __init__(self, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently, **kwargs)
        self.client_id = settings.GMAIL_API_CLIENT_ID
        self.client_secret = settings.GMAIL_API_CLIENT_SECRET
        self.refresh_token = settings.GMAIL_API_REFRESH_TOKEN
        self.timeout = settings.GMAIL_API_TIMEOUT_SECONDS

    def send_messages(self, email_messages):
        messages = [
            message for message in email_messages if message.recipients()
        ]
        if not messages:
            return 0

        credentials = Credentials(
            token=None,
            refresh_token=self.refresh_token,
            token_uri=GOOGLE_TOKEN_URI,
            client_id=self.client_id,
            client_secret=self.client_secret,
            scopes=[GMAIL_SEND_SCOPE],
        )
        session = AuthorizedSession(
            credentials,
            max_refresh_attempts=1,
            refresh_timeout=self.timeout,
        )
        sent_count = 0
        try:
            for message in messages:
                raw_message = base64.urlsafe_b64encode(
                    message.message().as_bytes()
                ).decode('ascii')
                try:
                    response = session.post(
                        GMAIL_MESSAGES_SEND_URL,
                        json={'raw': raw_message},
                        timeout=self.timeout,
                    )
                    response.raise_for_status()
                except (GoogleAuthError, RequestException) as error:
                    if self.fail_silently:
                        continue
                    raise GmailApiError(
                        'Gmail API request failed.'
                    ) from error
                sent_count += 1
        finally:
            session.close()

        return sent_count
