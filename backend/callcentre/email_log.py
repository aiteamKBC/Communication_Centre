"""The director's Emails page: the booking, catch-up and cancellation emails the Communication Centre sent, and the
ones it did not send, in one list.

* Catch-up and booking: a case's booking emails (callcenter_email) — the booking link a specialist sent, the learner's
  confirmation and the coach's notice of a booked session. On a missed-lecture case they are catch-up emails.
* Cancellation: the note to the coach when a review meeting was cancelled or moved from the Engagement Centre
  (callcenter_review_meeting_event ``coach_note``).

Automatic reminders, satisfaction emails and Events' recording emails are not shown here. The page starts on
``STARTS``: earlier emails stay in their cases' history but are not listed.
"""
from datetime import datetime, timedelta

from django.utils.dateparse import parse_datetime

from django.utils import timezone

from .models import EmailDelivery, ReviewMeetingEvent
from .review_meetings import LABELS, coach_note_email, reason_text
from .rules import LONDON

BOOKING_KINDS = {
    'booking_manual': 'Booking link to the learner',
    'booking_confirmation': 'Booking confirmation to the learner',
    'booking_coach_notice': 'Booking notice to the coach',
}
CATCH_UP_CASES = {'attendance'}
GROUPS = {'catch_up': 'Catch-up', 'booking': 'Booking', 'cancellation': 'Cancellation'}
STATUSES = {'sent': 'Sent', 'failed': 'Failed', 'uncertain': 'Not confirmed', 'dry_run': 'Not sent (dry run)',
            'sending': 'Sending', 'skipped': 'Not sent'}
# callcenter_email's own words for a delivery's state.
DELIVERY_STATUS = {'accepted': 'sent', 'failed': 'failed', 'unknown': 'uncertain', 'dry_run': 'dry_run',
                   'sending': 'sending', 'pending': 'sending'}
DRY_RUN_NOTE = 'Email is in dry-run mode.'
CHANGES = {'cancelled_by_specialist': 'cancelled', 'rescheduled_by_specialist': 'moved'}
LIMIT = 1000
# The director chose to start the page fresh on this day (2026-12-07).
STARTS = datetime(2026, 12, 7, tzinfo=LONDON)


def _case_emails(since):
    rows = []
    deliveries = (EmailDelivery.objects.filter(kind__in=BOOKING_KINDS, created_at__gte=since)
                  .select_related('ticket').order_by('-created_at')[:LIMIT])
    for delivery in deliveries:
        ticket = delivery.ticket
        rows.append({
            'id': f'case-{delivery.pk}', 'at': (delivery.sent_at or delivery.created_at).isoformat(),
            'group': 'catch_up' if ticket.source_type in CATCH_UP_CASES else 'booking',
            'what': BOOKING_KINDS[delivery.kind], 'recipient': delivery.recipient, 'subject': delivery.subject,
            'status': DELIVERY_STATUS.get(delivery.status, delivery.status), 'error': delivery.error,
            'learner': ticket.learner_name or ticket.learner_email, 'case_id': ticket.pk, 'by': '',
            'preview': f'case-{delivery.pk}',
        })
    return rows


def _cancellation_notes(since):
    notes = list(ReviewMeetingEvent.objects.filter(kind='coach_note', at__gte=since)
                 .select_related('meeting').order_by('-at')[:LIMIT])
    # Each note follows the change it tells the coach about.
    changes = {}
    for change in (ReviewMeetingEvent.objects.filter(meeting_id__in={n.meeting_id for n in notes}, kind__in=CHANGES)
                   .order_by('id').values('id', 'meeting_id', 'kind', 'detail')):
        changes.setdefault(change['meeting_id'], []).append(change)
    rows = []
    for note in notes:
        meeting, detail = note.meeting, note.detail or {}
        change = next((c for c in reversed(changes.get(note.meeting_id, [])) if c['id'] < note.pk), None)
        what = CHANGES.get(change['kind'], 'cancelled or moved') if change else 'cancelled or moved'
        label = LABELS.get(meeting.review_type, 'review meeting')
        sent = detail.get('sent')
        why = str(detail.get('why') or '')
        rows.append({
            'id': f'review-{note.pk}', 'at': note.at.isoformat(), 'group': 'cancellation',
            'what': f'Coach told the {label} was {what}', 'recipient': detail.get('to') or meeting.coach_email,
            'subject': detail.get('subject') or f'{"Moved" if what == "moved" else "Cancelled"}: '
                                                f'{meeting.learner_name or meeting.learner_email} – {label}',
            'status': 'sent' if sent else ('dry_run' if why == DRY_RUN_NOTE else 'failed'),
            'error': '' if sent or why == DRY_RUN_NOTE else why[:500],
            'learner': meeting.learner_name or meeting.learner_email, 'case_id': (change or {}).get('detail', {}).get('case_id'),
            'by': note.actor, 'preview': f'review-{note.pk}' if detail.get('html') or change else None,
        })
    return rows


def listing(days=30, group='', status='', search=''):
    """Booking, catch-up and cancellation emails of the last ``days`` days, newest first, with totals per status."""
    since = max(timezone.now() - timedelta(days=days), STARTS)
    rows = _case_emails(since) + _cancellation_notes(since)
    if group:
        rows = [row for row in rows if row['group'] == group]
    totals = {key: sum(1 for row in rows if row['status'] == key) for key in STATUSES}
    if status:
        rows = [row for row in rows if row['status'] == status]
    needle = str(search or '').strip().lower()
    if needle:
        rows = [row for row in rows if any(needle in str(row[key] or '').lower()
                                           for key in ('recipient', 'subject', 'learner', 'what', 'by'))]
    rows.sort(key=lambda row: row['at'], reverse=True)
    return {'starts': STARTS.date().isoformat(), 'groups': GROUPS, 'statuses': STATUSES, 'totals': totals, 'emails': rows[:LIMIT]}


def preview(key):
    """The email as it was sent (or would have been): ``case-<id>`` a booking or catch-up email, ``review-<id>`` a note
    to the coach. A note from before notes were kept with their record is written again from the change it followed."""
    kind, _, pk = str(key).partition('-')
    if kind == 'case' and pk.isdigit():
        delivery = EmailDelivery.objects.get(pk=int(pk), kind__in=BOOKING_KINDS)
        return {'subject': delivery.subject, 'recipient': delivery.recipient, 'html': delivery.html, 'rebuilt': False}
    if kind != 'review' or not pk.isdigit():
        raise EmailDelivery.DoesNotExist
    note = ReviewMeetingEvent.objects.select_related('meeting').get(pk=int(pk), kind='coach_note')
    detail, meeting = note.detail or {}, note.meeting
    recipient = detail.get('to') or meeting.coach_email
    if detail.get('html'):
        return {'subject': detail.get('subject', ''), 'recipient': recipient, 'html': detail['html'], 'rebuilt': False}
    change = (ReviewMeetingEvent.objects.filter(meeting=meeting, kind__in=CHANGES, id__lt=note.pk).order_by('-id').first())
    if not change:
        raise ReviewMeetingEvent.DoesNotExist
    moved = change.kind == 'rescheduled_by_specialist'
    data = change.detail or {}
    old = parse_datetime(data['from']) if moved and data.get('from') else meeting.start_at
    new = parse_datetime(data['to']) if moved and data.get('to') else None
    subject, html = coach_note_email(meeting, old, new, reason_text(data.get('reason'), data.get('note')), note.actor)
    return {'subject': subject, 'recipient': recipient, 'html': html, 'rebuilt': True}
