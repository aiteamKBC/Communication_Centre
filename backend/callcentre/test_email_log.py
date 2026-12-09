from datetime import datetime, timezone as tz
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from . import email_log


def delivery(pk, kind, status, source='attendance', error=''):
    return SimpleNamespace(
        pk=pk, kind=kind, status=status, error=error, recipient='amy@learners.uk', subject=f'Subject {pk}',
        created_at=datetime(2026, 12, pk, 9, tzinfo=tz.utc), sent_at=None,
        ticket=SimpleNamespace(pk=100 + pk, source_type=source, learner_name='Amy Smith', learner_email='amy@learners.uk'))


def note(pk, meeting_id, detail, at_day):
    return SimpleNamespace(pk=pk, meeting_id=meeting_id, detail=detail, actor='Sara', at=datetime(2026, 12, at_day, tzinfo=tz.utc),
                           meeting=SimpleNamespace(review_type='mcm', coach_email='coach@kbc.uk', learner_name='Ben Jones',
                                                   learner_email='ben@learners.uk'))


class EmailLogTests(SimpleTestCase):
    def listing(self, deliveries, notes, changes, **filters):
        emails, events = MagicMock(), MagicMock()
        emails.filter.return_value.select_related.return_value.order_by.return_value.__getitem__.return_value = deliveries
        noted = MagicMock()
        noted.select_related.return_value.order_by.return_value.__getitem__.return_value = notes
        changed = MagicMock()
        changed.order_by.return_value.values.return_value = changes
        events.filter.side_effect = lambda **kw: noted if kw.get('kind') == 'coach_note' else changed
        with patch('callcentre.email_log.STARTS', datetime(2026, 1, 1, tzinfo=tz.utc)), \
                patch('callcentre.email_log.EmailDelivery.objects', emails), \
                patch('callcentre.email_log.ReviewMeetingEvent.objects', events):
            result = email_log.listing(30, **filters)
        return result, emails

    def test_only_booking_catch_up_and_cancellation_emails_with_their_result(self):
        result, emails = self.listing(
            [delivery(1, 'booking_confirmation', 'accepted'), delivery(2, 'booking_manual', 'failed', 'pr', 'Refused'),
             delivery(3, 'booking_coach_notice', 'dry_run')],
            [note(9, 5, {'to': 'coach@kbc.uk', 'sent': True}, 4),
             note(10, 6, {'to': 'coach@kbc.uk', 'sent': False, 'why': 'Email is in dry-run mode.'}, 5)],
            [{'id': 8, 'meeting_id': 5, 'kind': 'rescheduled_by_specialist', 'detail': {'case_id': 77}},
             {'id': 7, 'meeting_id': 6, 'kind': 'cancelled_by_specialist', 'detail': {}}])
        self.assertEqual(set(emails.filter.call_args.kwargs['kind__in']),
                         {'booking_manual', 'booking_confirmation', 'booking_coach_notice'})
        rows = {row['id']: row for row in result['emails']}
        self.assertEqual([row['id'] for row in result['emails']], ['review-10', 'review-9', 'case-3', 'case-2', 'case-1'])
        self.assertEqual((rows['case-1']['group'], rows['case-1']['status']), ('catch_up', 'sent'))
        self.assertEqual((rows['case-2']['group'], rows['case-2']['status'], rows['case-2']['error']), ('booking', 'failed', 'Refused'))
        self.assertEqual(rows['case-3']['status'], 'dry_run')
        self.assertEqual((rows['review-9']['subject'], rows['review-9']['status'], rows['review-9']['case_id']),
                         ('Moved: Ben Jones – monthly coaching meeting', 'sent', 77))
        self.assertEqual((rows['review-10']['subject'], rows['review-10']['status'], rows['review-10']['error']),
                         ('Cancelled: Ben Jones – monthly coaching meeting', 'dry_run', ''))
        self.assertEqual(result['totals']['sent'], 2)
        self.assertEqual(result['totals']['dry_run'], 2)
        self.assertEqual(result['totals']['failed'], 1)

    def test_filters(self):
        deliveries = [delivery(1, 'booking_confirmation', 'accepted'), delivery(2, 'booking_manual', 'failed', 'pr')]
        result, _ = self.listing(deliveries, [], [], group='booking')
        self.assertEqual([row['id'] for row in result['emails']], ['case-2'])
        result, _ = self.listing(deliveries, [], [], status='sent')
        self.assertEqual([row['id'] for row in result['emails']], ['case-1'])
        self.assertEqual(result['totals']['failed'], 1)   # totals are before the result filter
        result, _ = self.listing(deliveries, [], [], search='subject 2')
        self.assertEqual([row['id'] for row in result['emails']], ['case-2'])

    def test_the_page_starts_on_the_chosen_day(self):
        emails = MagicMock()
        emails.filter.return_value.select_related.return_value.order_by.return_value.__getitem__.return_value = []
        events = MagicMock()
        events.filter.return_value.select_related.return_value.order_by.return_value.__getitem__.return_value = []
        with patch('callcentre.email_log.EmailDelivery.objects', emails), \
                patch('callcentre.email_log.ReviewMeetingEvent.objects', events):
            result = email_log.listing(365)
        self.assertEqual(emails.filter.call_args.kwargs['created_at__gte'], email_log.STARTS)
        self.assertEqual(result['starts'], '2026-12-07')


class CoachNotePreviewTests(SimpleTestCase):
    """The note to the coach can be opened on the Emails page: as kept, or written again for a note from before."""

    def preview(self, detail, change=None):
        meeting = SimpleNamespace(review_type='mcm', coach_email='coach@kbc.uk', learner_name='Ben Jones', learner_email='ben@learners.uk',
                                  start_at=datetime(2026, 12, 15, 10, tzinfo=tz.utc))
        events = MagicMock()
        events.select_related.return_value.get.return_value = SimpleNamespace(pk=5, detail=detail, meeting=meeting, actor='Alice')
        events.filter.return_value.order_by.return_value.first.return_value = change
        with patch('callcentre.email_log.ReviewMeetingEvent.objects', events):
            return email_log.preview('review-5')

    def test_a_kept_note_is_shown_as_sent(self):
        shown = self.preview({'to': 'coach@kbc.uk', 'subject': 'Cancelled: Ben', 'html': '<p>Kept</p>', 'sent': True})
        self.assertEqual(shown, {'subject': 'Cancelled: Ben', 'recipient': 'coach@kbc.uk', 'html': '<p>Kept</p>', 'rebuilt': False})

    def test_an_older_note_is_written_again_from_the_move_it_followed(self):
        change = SimpleNamespace(kind='rescheduled_by_specialist', detail={
            'from': '2026-12-09T10:00:00+00:00', 'to': '2026-12-16T14:00:00+00:00', 'reason': 'learner_asked', 'note': 'Exams'})
        shown = self.preview({'to': 'coach@kbc.uk', 'sent': True}, change)
        self.assertTrue(shown['rebuilt'])
        self.assertIn('Moved: Ben Jones – monthly coaching meeting to Wed 16 Dec 14:00', shown['subject'])
        self.assertIn('Wednesday 09 December at 10:00', shown['html'])
        self.assertIn('The learner asked to cancel: Exams', shown['html'])
        self.assertIn('was moved by Alice', shown['html'])

    def test_unknown_keys_are_not_found(self):
        with self.assertRaises(email_log.EmailDelivery.DoesNotExist):
            email_log.preview('other-1')
