"""Review outcomes (review_outcomes.py): who of a review is in its Teams attendance, the outcome a meeting gets, and
reading a meeting's Teams facts from Graph. No database: meetings and outcome rows are built in memory."""
from datetime import datetime, timedelta, timezone as dt_timezone
from unittest import mock

from django.test import SimpleTestCase, override_settings

from . import graph, review_outcomes
from .models import ReviewMeeting, ReviewOutcome

START = datetime(2026, 11, 19, 14, 0, tzinfo=dt_timezone.utc)
NOW = START + timedelta(days=3)


def meeting(**changes):
    values = {'pk': 1, 'review_type': 'mcm', 'status': 'scheduled', 'start_at': START, 'end_at': START + timedelta(hours=1),
              'learner_email': 'jane.doe@example.test', 'learner_name': 'Jane Doe', 'coach_email': 'coach@kentbusinesscollege.com',
              'event_mailbox': 'coach@kentbusinesscollege.com', 'event_id': 'AAMk1', 'cancelled_how': ''}
    values.update(changes)
    return ReviewMeeting(**{('id' if k == 'pk' else k): v for k, v in values.items()})


def record(email='', name='', seconds=0):
    return {'emailAddress': email, 'identity': {'displayName': name}, 'totalAttendanceInSeconds': seconds}


@override_settings(CALLCENTRE_STAFF_EMAIL_DOMAINS=['kentbusinesscollege.com'])
class AttendanceTests(SimpleTestCase):
    def facts(self, records):
        return review_outcomes.attendance(records, 'jane.doe@example.test', 'Jane Doe', 'coach@kentbusinesscollege.com')

    def test_the_learner_by_email_then_by_full_name(self):
        held = self.facts([record('coach@kentbusinesscollege.com', 'Coach', 3000), record('JANE.DOE@example.test', 'J', 2400)])
        self.assertEqual((held['teams_result'], held['learner_seconds'], held['coach_joined'], held['guest_joined']),
                         ('held', 2400, True, False))
        renamed = self.facts([record('', 'Doe, Jane (Guest)', 900)])
        self.assertEqual(renamed['teams_result'], 'held')
        # A first name alone is not the learner.
        self.assertEqual(self.facts([record('', 'Jane', 900)])['teams_result'], 'learner_absent')

    def test_short_absent_and_guests(self):
        self.assertEqual(self.facts([record('jane.doe@example.test', '', 300)])['teams_result'], 'short')
        absent = self.facts([record('coach@kentbusinesscollege.com', 'Coach', 1800)])
        self.assertEqual((absent['teams_result'], absent['guest_joined']), ('learner_absent', False))
        # Someone from outside the college who is not the learner is a guest (often the learner, renamed).
        guest = self.facts([record('coach@kentbusinesscollege.com', 'Coach', 1800), record('', 'iPhone', 1700)])
        self.assertEqual((guest['teams_result'], guest['guest_joined']), ('learner_absent', True))
        self.assertIs(self.facts([record('', 'Someone', 60)])['coach_joined'], False)


class OutcomeTests(SimpleTestCase):
    def outcome(self, result='', **changes):
        row = ReviewOutcome(teams_result=result, **changes) if result else None
        return review_outcomes.outcome(meeting(), row, NOW)

    def test_each_teams_result_has_an_outcome(self):
        self.assertEqual(self.outcome('held', learner_seconds=1800), 'held')
        self.assertEqual(self.outcome('short', learner_seconds=120), 'short')
        self.assertEqual(self.outcome('learner_absent'), 'learner_absent')
        self.assertEqual(self.outcome('learner_absent', guest_joined=True, recorded_seconds=1200), 'probably_held')
        # A guest without a real recording stays absent.
        self.assertEqual(self.outcome('learner_absent', guest_joined=True, recorded_seconds=120), 'learner_absent')
        self.assertEqual(self.outcome('nobody_joined'), 'didnt_happen')
        self.assertEqual(self.outcome('not_teams'), 'not_teams')
        self.assertEqual(self.outcome('error'), 'unknown')

    def test_cancelled_and_not_yet_checked(self):
        self.assertEqual(review_outcomes.outcome(meeting(status='cancelled'), None, NOW), 'cancelled')
        self.assertEqual(review_outcomes.outcome(meeting(), None, NOW), 'pending')
        # Waiting for the cycle, however long ago, unless it is too old to be read at all.
        self.assertEqual(review_outcomes.outcome(meeting(), None, NOW + timedelta(days=30)), 'pending')
        self.assertEqual(review_outcomes.outcome(meeting(), None, NOW + timedelta(days=90)), 'unknown')

    def test_a_cancelled_copy_of_a_booked_meeting_is_one_review(self):
        booked, copy = meeting(pk=1), meeting(pk=2, status='cancelled')
        other = meeting(pk=3, status='cancelled', start_at=START + timedelta(days=1))
        self.assertEqual([m.pk for m in review_outcomes._without_copies([copy, booked, other])], [1, 3])

    def test_item_follow_up(self):
        row = ReviewOutcome(teams_result='nobody_joined', recorded_seconds=None)
        entry = review_outcomes.item(meeting(), row, None, NOW)
        self.assertEqual((entry['outcome'], entry['follow_up']), ('didnt_happen', True))
        self.assertFalse(review_outcomes.item(meeting(), row, START + timedelta(days=7), NOW)['follow_up'])
        self.assertFalse(review_outcomes.item(meeting(), ReviewOutcome(teams_result='held', learner_seconds=1800), None, NOW)['follow_up'])


class CheckTests(SimpleTestCase):
    JOIN = 'https://teams.microsoft.com/l/meetup-join/x?context=%7b%22Oid%22%3a%2211111111-2222-3333-4444-555555555555%22%7d'

    def answers(self, path):
        if '/events/' in path:
            return {'onlineMeeting': {'joinUrl': self.JOIN}, 'organizer': {'emailAddress': {'address': 'coach@kentbusinesscollege.com'}}}
        if path.endswith('/recordings'):
            return {'value': [{'createdDateTime': '2026-11-19T14:02:00Z', 'endDateTime': '2026-11-19T14:47:00Z'}]}
        if path.endswith('/attendanceReports'):
            return {'value': [{'id': 'r1', 'meetingStartDateTime': '2026-11-19T14:01:00Z'},
                              {'id': 'old', 'meetingStartDateTime': '2026-10-01T14:01:00Z'}]}
        if 'attendanceRecords' in path:
            assert '/r1/' in path, path   # another occurrence of a reused link is not read
            return {'value': [record('jane.doe@example.test', 'Jane Doe', 2500)]}
        return {'value': [{'id': 'MSo1'}]}

    @override_settings(CALLCENTRE_STAFF_EMAIL_DOMAINS=['kentbusinesscollege.com'])
    def test_reads_attendance_and_recording_length(self):
        with mock.patch.object(graph, 'request', side_effect=lambda method, path, **kw: self.answers(path)) as call:
            facts = review_outcomes.check(meeting())
        self.assertEqual((facts['teams_result'], facts['learner_seconds'], facts['recorded_seconds']), ('held', 2500, 2700))
        self.assertTrue(all(kw.get('profile') == 'teams' for _, kw in call.call_args_list))
        self.assertIn('users/11111111-2222-3333-4444-555555555555/onlineMeetings', call.call_args_list[1].args[1])

    def test_no_report_is_nobody_joined_and_refusals_are_errors(self):
        def empty(method, path, **kw):
            return {'value': []} if path.endswith('/attendanceReports') else self.answers(path)
        with mock.patch.object(graph, 'request', side_effect=empty):
            self.assertEqual(review_outcomes.check(meeting())['teams_result'], 'nobody_joined')
        with mock.patch.object(graph, 'request', side_effect=graph.GraphError('Microsoft Graph GET failed (403).', 403)):
            facts = review_outcomes.check(meeting())
        self.assertEqual(facts['teams_result'], 'error')
        self.assertIn('403', facts['detail'])
        with mock.patch.object(graph, 'request', return_value={'onlineMeeting': None}):
            self.assertEqual(review_outcomes.check(meeting())['teams_result'], 'not_teams')
