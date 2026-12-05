"""One-time sign-in that lets the Communication Centre send Events' recording emails from a Google Workspace mailbox.

Run it on a computer with a browser (not the server), with the Google OAuth client in the environment or typed in:

    python manage.py events_gmail_token --mailbox office@kentbusinesscollege.org

Sign in as that mailbox and allow "Send email on your behalf". The command prints the refresh token to put in the
server's backend/.env as CALLCENTRE_EVENTS_MAIL_REFRESH_TOKEN. A "Desktop app" OAuth client works as it is; a
"Web application" client needs http://localhost:<port>/ added to its authorised redirect URIs.
"""
import getpass
import os
import secrets
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

import requests
from django.core.management.base import BaseCommand, CommandError

from callcentre import gmail


class Command(BaseCommand):
    help = 'Sign in once as the Events mailbox (Gmail) and print the refresh token for CALLCENTRE_EVENTS_MAIL_REFRESH_TOKEN.'

    def add_arguments(self, parser):
        parser.add_argument('--mailbox', default=os.environ.get('CALLCENTRE_EVENTS_MAIL_SENDER', ''),
                            help='The mailbox to sign in as (suggested to Google).')
        parser.add_argument('--port', type=int, default=8765, help='Local port Google returns to (default 8765).')

    def handle(self, *args, **options):
        client_id = os.environ.get('CALLCENTRE_EVENTS_MAIL_CLIENT_ID', '').strip() or input('Google OAuth client ID: ').strip()
        client_secret = (os.environ.get('CALLCENTRE_EVENTS_MAIL_CLIENT_SECRET', '').strip()
                         or getpass.getpass('Google OAuth client secret (hidden): ').strip())
        if not client_id or not client_secret:
            raise CommandError('The client ID and secret are both needed.')
        redirect_uri = f'http://localhost:{options["port"]}/'
        state = secrets.token_urlsafe(24)
        query = {'client_id': client_id, 'redirect_uri': redirect_uri, 'response_type': 'code', 'scope': gmail.SCOPE,
                 'access_type': 'offline', 'prompt': 'consent', 'state': state}
        if options['mailbox']:
            query['login_hint'] = options['mailbox']
        url = f'{gmail.AUTH_URL}?{urlencode(query)}'

        received = {}

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                received.update({key: values[0] for key, values in parse_qs(urlparse(self.path).query).items()})
                self.send_response(200)
                self.send_header('Content-Type', 'text/plain; charset=utf-8')
                self.end_headers()
                self.wfile.write(b'Done. You can close this tab and go back to the terminal.')

            def log_message(self, *args):
                pass

        try:
            server = HTTPServer(('127.0.0.1', options['port']), Handler)
        except OSError as exc:
            raise CommandError(f'Port {options["port"]} is busy; pass another with --port.') from exc
        self.stdout.write(f'Opening Google sign-in. If no browser opens, visit:\n\n{url}\n')
        webbrowser.open(url)
        with server:
            while not received:
                server.handle_request()

        if received.get('state') != state:
            raise CommandError('The answer from Google did not match this sign-in; run the command again.')
        if 'code' not in received:
            raise CommandError(f'Google did not grant access ({received.get("error", "no code")}).')
        response = requests.post(gmail.TOKEN_URL, data={
            'code': received['code'], 'client_id': client_id, 'client_secret': client_secret,
            'redirect_uri': redirect_uri, 'grant_type': 'authorization_code'}, timeout=gmail.TIMEOUT)
        data = response.json() if response.content else {}
        if response.status_code != 200 or not data.get('refresh_token'):
            raise CommandError(f'Google refused the sign-in ({response.status_code} {data.get("error", "")}).')
        if gmail.SCOPE not in str(data.get('scope', '')).split():
            raise CommandError('Access was granted without "Send email on your behalf"; run again and allow it.')
        self.stdout.write(self.style.SUCCESS('Signed in. Add this line to the server\'s backend/.env (keep it secret):'))
        self.stdout.write(f'\nCALLCENTRE_EVENTS_MAIL_REFRESH_TOKEN={data["refresh_token"]}\n')
