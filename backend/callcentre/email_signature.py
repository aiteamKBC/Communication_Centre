"""The signature at the foot of Events' recording emails: Sarah Smith's contact details and the college's three logos
(Kent Business College, PMI Authorized Training Partner, CIM Accredited Apprenticeship Provider).

The logos travel inside the email as inline attachments (``cid:``), so they show without the reader allowing
remote images. The two links that may change are settings: ``CALLCENTRE_EVENTS_SIGNATURE_BOOKING_URL`` (the
"Book an Appointment" link) and ``CALLCENTRE_EVENTS_SIGNATURE_LINKEDIN_URL``.
"""
import base64
from functools import lru_cache
from html import escape
from pathlib import Path

from django.conf import settings

ASSETS = Path(__file__).resolve().parent / 'email_assets'
NAME, ROLE = 'Sarah Smith', 'Business Developer'
PHONES = '+441622958772 or +441622958955'
ADDRESS = '39 Maidstone Innovation Centre, Gidds Pond Way, Weavering, Maidstone ME14 5FY'
BOOKING_LINE = 'Book a meeting with me to discuss this further, please use the following link'
BOOKING_URL = ('https://bookings.cloud.microsoft/book/ComplianceMeetingwithJennifer@kentbusinesscollege.com/'
               's/9nmCp10uMUWen89mOwYSSA2?ismsaljsauthenabled')
LINKEDIN_LABEL = 'Kent Business College | LinkedIn'
WEBSITE_LABEL, WEBSITE_URL = 'www.kentbusinesscollege.com', 'https://www.kentbusinesscollege.com'
LOGO_HEIGHT = 120
# (content id, file, alt text, width at LOGO_HEIGHT)
LOGOS = (
    ('kbc-crest', 'kbc-crest.png', 'Kent Business College', 120),
    ('pmi-training-partner', 'pmi-training-partner.png', 'PMI Authorized Training Partner', 120),
    ('cim-apprenticeship-provider', 'cim-apprenticeship-provider.png', 'CIM Accredited Apprenticeship Provider', 183),
)
TEXT = 'margin:0;color:#222222;font-size:14px;line-height:1.5'
LINK = 'color:#1F4FD8;text-decoration:underline'


def _setting(name, default=''):
    return str(getattr(settings, name, '') or default).strip()


def booking_url():
    return _setting('CALLCENTRE_EVENTS_SIGNATURE_BOOKING_URL', BOOKING_URL)


def linkedin_url():
    return _setting('CALLCENTRE_EVENTS_SIGNATURE_LINKEDIN_URL', 'https://uk.linkedin.com/company/kentbusinesscollege')


def _link(url, label, style=LINK):
    return (f'<a href="{escape(url, quote=True)}" target="_blank" rel="noopener noreferrer" style="{style}">'
            f'{escape(label)}</a>')


def html():
    booking = booking_url()
    booking_label = _link(booking, 'Book an Appointment', 'color:#222222;text-decoration:underline') if booking else 'Book an Appointment'
    logos = ''.join(
        f'<td style="padding:0 6px 0 0;vertical-align:top"><img src="cid:{cid}" alt="{escape(alt, quote=True)}" '
        f'width="{width}" height="{LOGO_HEIGHT}" style="display:block;border:1px solid #E6E6E6;border-radius:6px;'
        f'background:#ffffff"></td>'
        for cid, _, alt, width in LOGOS)
    return (
        '<div style="margin:24px 0 0">'
        f'<p style="{TEXT}"><strong>Best Regards,</strong></p>'
        f'<p style="{TEXT}">{escape(NAME)}</p>'
        f'<p style="{TEXT}">{escape(ROLE)}</p>'
        f'<p style="{TEXT}">Contact: <em>{escape(PHONES)}</em></p>'
        f'<p style="{TEXT}">Address: {escape(ADDRESS)}</p>'
        f'<p style="{TEXT}"><em>{escape(BOOKING_LINE)}</em>: {booking_label}</p>'
        f'<p style="{TEXT}">LinkedIn: {_link(linkedin_url(), LINKEDIN_LABEL)}</p>'
        f'<p style="{TEXT}">Website: {_link(WEBSITE_URL, WEBSITE_LABEL)}</p>'
        '<table role="presentation" cellpadding="0" cellspacing="0" style="margin:8px 0 0"><tr>'
        f'{logos}</tr></table></div>'
    )


def text():
    booking = booking_url()
    return '\n'.join((
        'Best Regards,', NAME, ROLE, f'Contact: {PHONES}', f'Address: {ADDRESS}',
        f'{BOOKING_LINE}: Book an Appointment' + (f' ({booking})' if booking else ''),
        f'LinkedIn: {linkedin_url()}', f'Website: {WEBSITE_LABEL}',
    ))


@lru_cache(maxsize=1)
def attachments():
    """The logos as Graph inline file attachments, matched by the ``cid:`` sources in ``html``."""
    return tuple({
        '@odata.type': '#microsoft.graph.fileAttachment',
        'name': filename,
        'contentType': 'image/png',
        'contentId': cid,
        'isInline': True,
        'contentBytes': base64.b64encode((ASSETS / filename).read_bytes()).decode('ascii'),
    } for cid, filename, _, _ in LOGOS)
