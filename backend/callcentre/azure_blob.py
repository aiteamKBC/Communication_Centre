"""Files in Azure Blob Storage: the coaches' evidence (coach_evidence.py) is kept there.

The container is ``AZURE_STORAGE_CONTAINER`` in the account ``AZURE_STORAGE_ACCOUNT_NAME``, reached as the app
registration ``AZURE_STORAGE_TENANT_ID`` / ``AZURE_STORAGE_CLIENT_ID`` / ``AZURE_STORAGE_CLIENT_SECRET`` (a role such
as Storage Blob Data Contributor on the container). Every file goes under ``CALLCENTRE_EVIDENCE_PREFIX``
(``coach-evidence`` by default), since the container may hold other files.

A file is written once and never replaces one already there. It comes back through this server, which checks who
may read it: nobody needs access to the storage account to download one here.
"""
import os
import threading
from time import monotonic
from urllib.parse import quote

import requests

DEFAULT_PREFIX = 'coach-evidence'
SCOPE = 'https://storage.azure.com/.default'
API_VERSION = '2021-08-06'
TIMEOUT = 60
SETTINGS = {'account': 'AZURE_STORAGE_ACCOUNT_NAME', 'container': 'AZURE_STORAGE_CONTAINER',
            'tenant_id': 'AZURE_STORAGE_TENANT_ID', 'client_id': 'AZURE_STORAGE_CLIENT_ID',
            'client_secret': 'AZURE_STORAGE_CLIENT_SECRET'}

_lock = threading.Lock()
_tokens = {}   # credentials -> (token, expires_at)


class StorageError(RuntimeError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def settings():
    values = {key: os.environ.get(name, '').strip() for key, name in SETTINGS.items()}
    values['prefix'] = os.environ.get('CALLCENTRE_EVIDENCE_PREFIX', '').strip().strip('/') or DEFAULT_PREFIX
    return values


def missing():
    """Env names still to set (names only, never values)."""
    values = settings()
    return [name for key, name in SETTINGS.items() if not values[key]]


def configured():
    return not missing()


def _token(values):
    key = (values['tenant_id'], values['client_id'], values['client_secret'])
    with _lock:
        cached = _tokens.get(key)
        if cached and cached[1] > monotonic():
            return cached[0]
        try:
            response = requests.post(
                f"https://login.microsoftonline.com/{quote(values['tenant_id'])}/oauth2/v2.0/token", timeout=TIMEOUT,
                data={'client_id': values['client_id'], 'client_secret': values['client_secret'], 'scope': SCOPE,
                      'grant_type': 'client_credentials'})
        except requests.RequestException as exc:
            raise StorageError(f'Microsoft sign-in unavailable ({type(exc).__name__}).') from exc
        token = response.json().get('access_token') if response.status_code == 200 else None
        if not token:
            raise StorageError(f'Microsoft sign-in refused ({response.status_code}).', response.status_code)
        _tokens[key] = (token, monotonic() + max(int(response.json().get('expires_in', 3600)) - 120, 60))
        return token


def _call(method, account, container, name, **kwargs):
    values = settings()
    if not configured():
        raise StorageError('Azure storage is not set up for evidence files.')
    url = f'https://{account}.blob.core.windows.net/{quote(container)}/{quote(name)}'
    headers = {'Authorization': f'Bearer {_token(values)}', 'x-ms-version': API_VERSION, **kwargs.pop('headers', {})}
    try:
        return requests.request(method, url, headers=headers, timeout=TIMEOUT, **kwargs)
    except requests.RequestException as exc:
        raise StorageError(f'Azure storage unavailable ({type(exc).__name__}).') from exc


def upload(path, content, content_type):
    """Put ``content`` at ``<prefix>/<path>`` and return where it is: {account, container, name}.
    Raises StorageError, also when a file is already at that name."""
    values = settings()
    name = f"{values['prefix']}/{path}"
    response = _call('PUT', values['account'], values['container'], name, data=content, headers={
        'x-ms-blob-type': 'BlockBlob', 'x-ms-blob-content-type': content_type, 'If-None-Match': '*'})
    if response.status_code != 201:
        raise StorageError(f'Azure storage refused the file ({response.status_code}).', response.status_code)
    return {'account': values['account'], 'container': values['container'], 'name': name}


def download(account, container, name):
    """The bytes of a file. Raises StorageError."""
    response = _call('GET', account, container, name)
    if response.status_code != 200:
        raise StorageError(f'Azure storage could not send the file ({response.status_code}).', response.status_code)
    return response.content
