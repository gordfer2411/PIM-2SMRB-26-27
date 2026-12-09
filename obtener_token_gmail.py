from pathlib import Path
import os
import re
import sys

from google.auth.exceptions import GoogleAuthError
from google_auth_oauthlib.flow import InstalledAppFlow
from oauthlib.oauth2.rfc6749.errors import OAuth2Error
from requests.exceptions import RequestException


GMAIL_SEND_SCOPE = 'https://www.googleapis.com/auth/gmail.send'
AUTHORIZATION_EMAIL = 'pachangon.proyecto@gmail.com'
TOKEN_FILE = Path(__file__).resolve().with_name('gmail_token.txt')
SENSITIVE_OAUTH_FIELD_PATTERN = re.compile(
    r"""(?i)["']?(?P<field>client_id|client_secret|access_token|"""
    r"""refresh_token|id_token|authorization|code)["']?\s*[:=]\s*"""
    r"""["']?[^,\s;&"']+"""
)
URL_PATTERN = re.compile(r'https?://\S+', re.IGNORECASE)


def sanitize_oauth_description(description, client_id, client_secret):
    if not isinstance(description, str):
        return 'Descripción no disponible.'

    sanitized = description
    for sensitive_value in (client_id, client_secret):
        if sensitive_value and len(sensitive_value) >= 8:
            sanitized = sanitized.replace(sensitive_value, '[redactado]')

    sanitized = URL_PATTERN.sub('[URL omitida]', sanitized)
    sanitized = SENSITIVE_OAUTH_FIELD_PATTERN.sub(
        lambda match: f"{match.group('field')}=[redactado]",
        sanitized,
    )
    sanitized = ' '.join(sanitized.split())
    return sanitized[:300] or 'Descripción no disponible.'


def get_oauth_error_details(exception, client_id, client_secret):
    error_code = getattr(exception, 'error', None)
    description = getattr(exception, 'description', None)
    if description is None:
        description = getattr(exception, 'error_description', None)

    response_data = getattr(exception, 'response_data', None)
    if not isinstance(response_data, dict):
        response_data = next(
            (argument for argument in exception.args if isinstance(argument, dict)),
            None,
        )
    if isinstance(response_data, dict):
        error_code = error_code or response_data.get('error')
        description = (
            description
            or response_data.get('error_description')
        )

    if not isinstance(error_code, str):
        return None

    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,80}', error_code):
        error_code = '[redactado]'

    return (
        error_code,
        sanitize_oauth_description(description, client_id, client_secret),
    )


def get_exception_diagnostic(exception):
    if isinstance(exception, OAuth2Error):
        return 'Google rechazó la solicitud OAuth.'
    if isinstance(exception, GoogleAuthError):
        return 'Error de autenticación con Google.'
    if isinstance(exception, RequestException):
        return 'No se pudo completar la comunicación con Google.'
    if isinstance(exception, OSError):
        return 'Error de red local o de acceso al archivo del token.'
    if isinstance(exception, ValueError):
        return 'La configuración o respuesta recibida no es válida.'
    return 'Error durante la autorización o el guardado del token.'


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

    print(
        'GMAIL_API_CLIENT_ID: '
        f"{'presente' if client_id else 'ausente'}."
    )
    print(
        'GMAIL_API_CLIENT_SECRET: '
        f"{'presente' if client_secret else 'ausente'}."
    )

    client_config = {
        'installed': {
            'client_id': client_id,
            'client_secret': client_secret,
            'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
            'token_uri': 'https://oauth2.googleapis.com/token',
            'redirect_uris': ['http://localhost'],
        },
    }
    is_desktop_client = (
        'installed' in client_config and 'web' not in client_config
    )
    print(
        'Tipo de cliente OAuth configurado: '
        f"{'Aplicación de escritorio' if is_desktop_client else 'no es escritorio'}."
    )

    if not client_id or not client_secret:
        print('No se pudo obtener el refresh token.')
        return 1

    if not is_desktop_client:
        print('El cliente OAuth debe ser de tipo Aplicación de escritorio.')
        return 1

    flow = InstalledAppFlow.from_client_config(
        client_config,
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
    ) as exception:
        print(f'Excepción: {type(exception).__name__}.')
        oauth_error = get_oauth_error_details(
            exception,
            client_id,
            client_secret,
        )
        if oauth_error:
            error_code, description = oauth_error
            print(
                f'Error OAuth de Google: código={error_code}; '
                f'descripción={description}'
            )
        else:
            print(f'Diagnóstico: {get_exception_diagnostic(exception)}')
        return 1

    print('Refresh token obtenido y guardado correctamente.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
