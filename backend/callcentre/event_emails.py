"""Recording emails for the Events hub: the copies a director queued in Events ("Email the recording"), sent from
the college email template (booking_email.layout): from CALLCENTRE_EVENTS_MAIL_SENDER through Gmail when the
CALLCENTRE_EVENTS_MAIL_* settings are set, otherwise from this server's Microsoft 365 mailbox (see mailer.events_route).

Events lists the queued copies in each sync response (``recording_emails``); ``send_all`` sends each one and returns
its result for Events' ``integration/recording-emails/``: ``sent``; ``failed`` with the reason; or ``dry_run`` while
email sending is switched to record-only on the Settings tab (nothing is sent, and the copy can be sent again later).

A copy written from one of Events' email templates carries ``html``: the email's body, already rendered for the person
(Events' email_templates.py), with the recording button and passcode inside it. It may hold only <p>, <h3>, <ul>,
<ol>, <li>, <strong>, <br>, <a href="https://…">, <p class="button"> and <p class="note">; anything else and the copy
is not sent. ``styled`` gives those tags the college style. A copy without ``html`` is the director's own wording,
sent with the recording button after it.
"""
import re

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email
from django.utils import timezone

from . import email_settings, email_signature, mailer
from .booking_email import TEXT_STYLE, layout

SENDER_NAME = 'Kent Business College Events'
BUTTON = 'Watch the recording'
HTTPS = URLValidator(schemes=['https'])
MESSAGE_MAX, HTML_MAX = 20000, 60000
TAG = re.compile(r'<[^>]*>')
ALLOWED_TAG = re.compile(r'</?(?:p|h3|ul|ol|li|strong)>|<br>|<p class="(?:button|note)">|<a href="https://[^"<>\s]+">|</a>')
BUTTON_STYLE = ('display:inline-block;background:#241453;color:#ffffff;text-decoration:none;font-weight:bold;'
                'font-size:15px;padding:12px 22px;border-radius:6px')
STYLES = (
    (re.compile(r'<p class="button"><a href="([^"]+)">'),
     rf'<p style="margin:14px 0 8px"><a href="\1" target="_blank" rel="noopener noreferrer" style="{BUTTON_STYLE}">'),
    (re.compile(r'<a href="([^"]+)">'), r'<a href="\1" target="_blank" rel="noopener noreferrer" style="color:#241453">'),
    (re.compile(r'<p class="note">'), '<p style="margin:0 0 14px;color:#6B6B6B;font-size:13px;line-height:1.5">'),
    (re.compile(r'<p>'), f'<p style="{TEXT_STYLE}">'),
    (re.compile(r'<h3>'), '<h3 style="margin:22px 0 10px;color:#241453;font-size:17px">'),
    (re.compile(r'<(ul|ol)>'), r'<\1 style="margin:0 0 14px;padding-left:22px;color:#4C4C4C;font-size:15px;line-height:1.6">'),
    (re.compile(r'<li>'), '<li style="margin:0 0 6px">'),
)


def styled(fragment):
    """The template body in the college style; None when it holds anything but the allowed tags."""
    if not isinstance(fragment, str) or not fragment.strip() or len(fragment) > HTML_MAX:
        return None
    if any(not ALLOWED_TAG.fullmatch(tag) for tag in TAG.findall(fragment)) or re.search('[<>]', TAG.sub('', fragment)):
        return None
    for pattern, replacement in STYLES:
        fragment = pattern.sub(replacement, fragment)
    return fragment


def _valid(item):
    """The well-formed copy, cleaned; None when Events sent something unusable."""
    if not isinstance(item, dict) or not isinstance(item.get('id'), str):
        return None
    address = str(item.get('address') or '').strip().lower()
    url = str(item.get('recording_url') or '').strip()
    subject = ' '.join(str(item.get('subject') or '').split())[:180]
    message = str(item.get('message') or '').strip()[:MESSAGE_MAX]
    try:
        validate_email(address)
        HTTPS(url)
    except ValidationError:
        return {'id': item['id'], 'invalid': True}
    if not subject or not message:
        return {'id': item['id'], 'invalid': True}
    body_html = ''
    if item.get('html'):
        body_html = styled(item['html'])
        if body_html is None:
            return {'id': item['id'], 'invalid': True, 'detail': 'The email holds formatting the Communication Centre does not send.'}
    first = ' '.join(str(item.get('first_name') or '').split()) or (str(item.get('name') or '').split() or ['there'])[0]
    return {'id': item['id'], 'address': address, 'url': url, 'subject': subject, 'message': message,
            'passcode': str(item.get('passcode') or '').strip()[:64], 'first_name': first[:80], 'body_html': body_html}


def render(copy):
    """(text, html) of one copy in the college template: greeting, message, the recording button and passcode,
    signed with email_signature (its logos go as inline attachments, see send_all).
    A templated copy's body already holds its button and passcode."""
    signature = (email_signature.text(), email_signature.html())
    if copy.get('body_html'):
        return layout(copy['subject'], copy['first_name'], copy['message'], '', body_html=copy['body_html'],
                      signature=signature)
    help_line = f'Passcode: {copy["passcode"]}' if copy['passcode'] else ''
    return layout(copy['subject'], copy['first_name'], copy['message'], '', BUTTON, copy['url'], help_line,
                  signature=signature)


TEST_COPY = {
    'subject': 'Test: event recording email', 'first_name': 'there', 'passcode': 'TEST-1234', 'body_html': '',
    'url': 'https://www.kentbusinesscollege.com',
    'message': ('This is a test of the recording email Kent Business College Events sends after an event. '
                'The button below stands in for the recording link.'),
}


def send_test(address):
    """One sample recording email to ``address``, the way send_all sends a real copy (same mailbox, template and
    signature) but whatever the sending mode: a director asked for it on the Settings tab.
    Returns the mailbox it went from; raises ValueError (bad address) or mailer.MailError."""
    address = str(address or '').strip().lower()
    try:
        validate_email(address)
    except ValidationError:
        raise ValueError('Enter a valid email address to send the test to.') from None
    profile, mailbox = mailer.events_route()
    _, html = render(TEST_COPY)
    mailer.send(address, TEST_COPY['subject'], html, sender_name=SENDER_NAME, profile=profile, mailbox=mailbox,
                attachments=email_signature.attachments())
    return mailbox


def send_all(raw):
    """Send each queued copy; [{id, status, detail, sent_at}] for Events. Never raises."""
    if not isinstance(raw, list) or not raw:
        return []
    live = email_settings.current()['email_mode'] == 'live'
    route, route_error = ('mail', ''), ''
    if live:
        try:
            route = mailer.events_route()
        except mailer.MailError as exc:
            route_error = str(exc)
    results = []
    for item in raw:
        copy = _valid(item)
        if copy is None:
            continue
        if copy.get('invalid'):
            results.append({'id': copy['id'], 'status': 'failed',
                            'detail': copy.get('detail') or 'The email address or recording link is not valid.'})
            continue
        if not live:
            results.append({'id': copy['id'], 'status': 'dry_run',
                            'detail': 'Email sending is in dry run on the Communication Centre: recorded, not sent.'})
            continue
        if route_error:
            results.append({'id': copy['id'], 'status': 'failed', 'detail': route_error[:500]})
            continue
        _, html = render(copy)
        try:
            mailer.send(copy['address'], copy['subject'], html, sender_name=SENDER_NAME, profile=route[0], mailbox=route[1],
                        attachments=email_signature.attachments())
        except mailer.MailError as exc:
            detail = ('Microsoft 365 did not confirm the email; check the mailbox’s Sent Items before sending again.'
                      if exc.uncertain else str(exc))
            results.append({'id': copy['id'], 'status': 'failed', 'detail': detail[:500]})
            continue
        results.append({'id': copy['id'], 'status': 'sent', 'detail': '', 'sent_at': timezone.now().isoformat()})
    return results
