"""Recording emails for the Events hub: the copies a director queued in Events ("Email the recording"), sent from
this server's Microsoft 365 mailbox (CALLCENTRE_MAIL_SENDER, see mailer.py) in the college email template
(booking_email.layout).

Events lists the queued copies in each sync response (``recording_emails``); ``send_all`` sends each one and returns
its result for Events' ``integration/recording-emails/``: ``sent``; ``failed`` with the reason; or ``dry_run`` while
email sending is switched to record-only on the Settings tab (nothing is sent, and the copy can be sent again later).
"""
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email
from django.utils import timezone

from . import email_settings, mailer
from .booking_email import layout

SENDER_NAME = 'Kent Business College Events'
SIGN_OFF = 'The Events Team'
BUTTON = 'Watch the recording'
HTTPS = URLValidator(schemes=['https'])


def _valid(item):
    """The well-formed copy, cleaned; None when Events sent something unusable."""
    if not isinstance(item, dict) or not isinstance(item.get('id'), str):
        return None
    address = str(item.get('address') or '').strip().lower()
    url = str(item.get('recording_url') or '').strip()
    subject = ' '.join(str(item.get('subject') or '').split())[:180]
    message = str(item.get('message') or '').strip()[:5000]
    try:
        validate_email(address)
        HTTPS(url)
    except ValidationError:
        return {'id': item['id'], 'invalid': True}
    if not subject or not message:
        return {'id': item['id'], 'invalid': True}
    return {'id': item['id'], 'address': address, 'url': url, 'subject': subject, 'message': message,
            'passcode': str(item.get('passcode') or '').strip()[:64],
            'first_name': (str(item.get('name') or '').split() or ['there'])[0]}


def render(copy):
    """(text, html) of one copy in the college template: greeting, message, the recording button and passcode."""
    help_line = f'Passcode: {copy["passcode"]}' if copy['passcode'] else ''
    return layout(copy['subject'], copy['first_name'], copy['message'], SIGN_OFF, BUTTON, copy['url'], help_line)


def send_all(raw):
    """Send each queued copy; [{id, status, detail, sent_at}] for Events. Never raises."""
    if not isinstance(raw, list) or not raw:
        return []
    live = email_settings.current()['email_mode'] == 'live'
    results = []
    for item in raw:
        copy = _valid(item)
        if copy is None:
            continue
        if copy.get('invalid'):
            results.append({'id': copy['id'], 'status': 'failed', 'detail': 'The email address or recording link is not valid.'})
            continue
        if not live:
            results.append({'id': copy['id'], 'status': 'dry_run',
                            'detail': 'Email sending is in dry run on the Communication Centre: recorded, not sent.'})
            continue
        _, html = render(copy)
        try:
            mailer.send(copy['address'], copy['subject'], html, sender_name=SENDER_NAME)
        except mailer.MailError as exc:
            detail = ('Microsoft 365 did not confirm the email; check the mailbox’s Sent Items before sending again.'
                      if exc.uncertain else str(exc))
            results.append({'id': copy['id'], 'status': 'failed', 'detail': detail[:500]})
            continue
        results.append({'id': copy['id'], 'status': 'sent', 'detail': '', 'sent_at': timezone.now().isoformat()})
    return results
