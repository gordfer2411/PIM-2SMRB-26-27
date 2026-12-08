from pathlib import Path
import os
import sys

from google.auth.exceptions import GoogleAuthError
from google_auth_oauthlib.flow import InstalledAppFlow
from oauthlib.oauth2.rfc6749.errors import OAuth2Error
from requests.exceptions import RequestException


GMAIL_SEND_SCOPE = 'https://www.googleapis.com/auth/gmail.send'
AUTHORIZATION_EMAIL = 'pachangon.proyecto@gmail.com'
TOKEN_FILE = Path(__file__).resolve().with_name('gmail_token.txt')


def load_env_file(env_path=None):
    if env_path is None:
        env_path = Path(__file__).resolve().with_name('.env')
    if not env_path.is_file():
        return

    for line_number, raw_line in enumerate(
        env_path.read_text(encoding='utf-8-sig').splitlines(),
        start=1,
    ):
        line = raw_line.strip()
        if not line or line.startswith('#'):
            continue

        key, separator, value = line.partition('=')
        key = key.strip()
        if not separator or not key.isidentifier():
            raise ValueError(f'Invalid .env entry on line {line_number}.')

        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        os.environ.setdefault(key, value)


def main() -> int:
    load_env_file()
    client_id = os.environ.get('GMAIL_API_CLIENT_ID', '').strip()
    client_secret = os.environ.get('GMAIL_API_CLIENT_SECRET', '').strip()
    if not client_id or not client_secret:
        print('No se pudo obtener el refresh token.')
        return 1

    flow = InstalledAppFlow.from_client_config(
        {
            'installed': {
                'client_id': client_id,
                'client_secret': client_secret,
                'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
                'token_uri': 'https://oauth2.googleapis.com/token',
                'redirect_uris': ['http://localhost'],
            },
        },
        scopes=[GMAIL_SEND_SCOPE],
    )

    try:
        credentials = flow.run_local_server(
            port=0,
            authorization_prompt_message=None,
            success_message=(
                'Autorizacion completada. Ya puedes cerrar esta ventana.'
            ),
            open_browser=True,
            access_type='offline',
            prompt='consent select_account',
            login_hint=AUTHORIZATION_EMAIL,
        )
        if not credentials.refresh_token:
            print('No se pudo obtener el refresh token.')
            return 1

        TOKEN_FILE.write_text(
            credentials.refresh_token + '\n',
            encoding='utf-8',
        )
    except (
        GoogleAuthError,
        OAuth2Error,
        RequestException,
        OSError,
        ValueError,
    ):
        print('No se pudo obtener el refresh token.')
        return 1

    print('Refresh token obtenido y guardado correctamente.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
