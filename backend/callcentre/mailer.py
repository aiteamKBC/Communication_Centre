"""Sends call-centre email through Microsoft 365 (Graph ``sendMail``) as the college's no-reply mailbox.

The app registration is ``CALLCENTRE_MAIL_TENANT_ID`` / ``CALLCENTRE_MAIL_CLIENT_ID`` /
``CALLCENTRE_MAIL_CLIENT_SECRET`` (Graph profile ``mail``), sending as ``CALLCENTRE_MAIL_SENDER``. It needs the
*application* permission ``Mail.Send`` with admin consent, ideally limited to that one mailbox by an application
access policy. This is the same method the LMS uses for its invitations (``login/email_azure.py``).

Events' recording emails can go out from a Google Workspace mailbox instead (``events_route``, gmail.py):
``CALLCENTRE_EVENTS_MAIL_CLIENT_ID`` / ``_CLIENT_SECRET`` / ``_REFRESH_TOKEN`` (a Google OAuth client and the mailbox's
consent), sending as ``CALLCENTRE_EVENTS_MAIL_SENDER``. While none of the four is set they use the mailbox above.
"""
from django.conf import settings

from . import gmail, graph

SENDER_NAME = 'KBC Learner Support'


class MailError(RuntimeError):
    """The message was not accepted. ``uncertain`` means it may still have gone (a timeout or dropped connection)."""

    def __init__(self, message, uncertain=False):
        super().__init__(message)
        self.uncertain = uncertain


def sender():
    return str(getattr(settings, 'CALLCENTRE_MAIL_SENDER', '') or '').strip()


def missing():
    """Settings still to set before email can be sent (names only)."""
    return graph.missing('mail') + ([] if sender() else ['CALLCENTRE_MAIL_SENDER'])


def configured():
    return not missing()


def events_route():
    """(profile, mailbox) for Events' recording emails: 'gmail' and their own mailbox when all four
    CALLCENTRE_EVENTS_MAIL_* settings are set, the usual ones when none is. Raises MailError when only some are."""
    events_sender = str(getattr(settings, 'CALLCENTRE_EVENTS_MAIL_SENDER', '') or '').strip()
    unset = gmail.missing() + ([] if events_sender else ['CALLCENTRE_EVENTS_MAIL_SENDER'])
    if len(unset) == 4:
        return 'mail', sender()
    if unset:
        raise MailError(f'Event email sending is only partly set up: set {", ".join(unset)}.')
    return 'gmail', events_sender


def send(to, subject, html, cc=(), sender_name=SENDER_NAME, profile='mail', mailbox=None, attachments=()):
    """Send one HTML message; a copy is kept in the sending mailbox's Sent Items. Raises MailError.
    ``profile``/``mailbox`` send from another mailbox: 'gmail' through gmail.py (see ``events_route``).
    ``attachments`` are Graph fileAttachment dicts (inline images referenced as ``cid:``)."""
    if profile == 'gmail':
        if not mailbox:
            raise MailError('Email sending is not configured: CALLCENTRE_EVENTS_MAIL_SENDER.')
        try:
            gmail.send(mailbox, sender_name, to, subject, html, attachments)
        except gmail.GmailError as exc:
            raise MailError(str(exc), uncertain=exc.uncertain) from exc
        return
    if not configured():
        raise MailError(f'Email sending is not configured: {", ".join(missing())}.')
    mailbox = sender()
    message = {
        'subject': subject,
        'body': {'contentType': 'HTML', 'content': html},
        'toRecipients': [{'emailAddress': {'address': to}}],
        'ccRecipients': [{'emailAddress': {'address': address}} for address in cc if address],
        'from': {'emailAddress': {'address': mailbox, 'name': sender_name}},
    }
    if attachments:
        message['attachments'] = list(attachments)
    try:
        graph.request('POST', f'{graph.user_path(mailbox)}/sendMail', {'message': message, 'saveToSentItems': True},
                      profile='mail')
    except graph.GraphError as exc:
        # An HTTP refusal is a definite failure; no status means the request may or may not have reached Microsoft.
        raise MailError(str(exc), uncertain=exc.status is None) from exc
