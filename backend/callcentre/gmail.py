"""Sends Events' recording emails from a Google Workspace mailbox (e.g. office@kentbusinesscollege.org) through the
Gmail API, as that mailbox (mailer.events_route).

Google's OAuth client (``CALLCENTRE_EVENTS_MAIL_CLIENT_ID`` / ``_CLIENT_SECRET``) cannot send on its own: the
mailbox signs in once and grants ``gmail.send``, which gives a refresh token (``CALLCENTRE_EVENTS_MAIL_REFRESH_TOKEN``,
from ``manage.py events_gmail_token``). Each send trades it for a short-lived access token.
"""
import base64
import os
import threading
from email.message import EmailMessage
from email.utils import formataddr
from time import monotonic

import requests

SCOPE = 'https://www.googleapis.com/auth/gmail.send'
AUTH_URL = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN_URL = 'https://oauth2.googleapis.com/token'
SEND_URL = 'https://gmail.googleapis.com/gmail/v1/users/me/messages/send'
TIMEOUT = 30
ENV = ('CALLCENTRE_EVENTS_MAIL_CLIENT_ID', 'CALLCENTRE_EVENTS_MAIL_CLIENT_SECRET', 'CALLCENTRE_EVENTS_MAIL_REFRESH_TOKEN')

_lock = threading.Lock()
_tokens = {}   # (client id, refresh token) -> (access token, expires_at)


class GmailError(RuntimeError):
    """``uncertain``: the send request may have reached Google (a timeout or dropped connection)."""

    def __init__(self, message, status=None, uncertain=False):
        super().__init__(message)
        self.status = status
        self.uncertain = uncertain


def _env(name):
    return os.environ.get(name, '').strip()


def missing():
    """Env names still to set (names only, never values)."""
    return [name for name in ENV if not _env(name)]


def configured():
    return not missing()


def _access_token():
    client_id, client_secret, refresh_token = (_env(name) for name in ENV)
    key = (client_id, refresh_token)
    with _lock:
        cached = _tokens.get(key)
        if cached and cached[1] > monotonic():
            return cached[0]
        try:
            response = requests.post(TOKEN_URL, data={
                'client_id': client_id, 'client_secret': client_secret, 'refresh_token': refresh_token,
                'grant_type': 'refresh_token'}, timeout=TIMEOUT)
        except requests.RequestException as exc:
            raise GmailError(f'Google sign-in unavailable ({type(exc).__name__}).') from exc
        try:
            data = response.json()
        except ValueError:
            data = {}
        if response.status_code != 200 or not data.get('access_token'):
            reason = data.get('error') or ''
            hint = (' The refresh token was revoked or has expired: run manage.py events_gmail_token again.'
                    if reason == 'invalid_grant' else '')
            raise GmailError(f'Google sign-in refused ({response.status_code} {reason}).'.replace(' )', ')') + hint,
                             response.status_code)
        _tokens[key] = (data['access_token'], monotonic() + max(int(data.get('expires_in', 3600)) - 120, 60))
        return data['access_token']


def mime(mailbox, sender_name, to, subject, html, attachments=()):
    """The message as RFC 822 bytes: HTML with the inline images (Graph-style fileAttachment dicts) it shows."""
    message = EmailMessage()
    message['From'] = formataddr((sender_name, mailbox))
    message['To'] = to
    message['Subject'] = subject
    message.set_content('This email is best viewed in an email app that shows HTML.')
    message.add_alternative(html, subtype='html')
    body = message.get_payload()[1]
    for item in attachments:
        maintype, _, subtype = (item.get('contentType') or 'application/octet-stream').partition('/')
        body.add_related(base64.b64decode(item['contentBytes']), maintype=maintype, subtype=subtype,
                         cid=f"<{item['contentId']}>", filename=item.get('name'), disposition='inline')
    return message.as_bytes()


def send(mailbox, sender_name, to, subject, html, attachments=()):
    """Send one message as the signed-in mailbox (kept in its Sent folder). Raises GmailError."""
    if not configured():
        raise GmailError(f'Gmail sending is not configured: {", ".join(missing())}.')
    raw = base64.urlsafe_b64encode(mime(mailbox, sender_name, to, subject, html, attachments)).decode('ascii')
    try:
        response = requests.post(SEND_URL, json={'raw': raw}, timeout=TIMEOUT,
                                 headers={'Authorization': f'Bearer {_access_token()}'})
    except requests.RequestException as exc:
        raise GmailError(f'Gmail unavailable ({type(exc).__name__}).', uncertain=True) from exc
    if response.status_code >= 400:
        try:
            reason = response.json().get('error', {}).get('status', '')
        except (ValueError, AttributeError):
            reason = ''
        raise GmailError(f'Gmail refused the email ({response.status_code} {reason}).'.replace(' )', ')'),
                         response.status_code)
