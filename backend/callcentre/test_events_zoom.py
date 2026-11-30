"""Event attendance from Zoom (events_zoom.py, events_hub.zoom_attendance): finding the event's occurrence of the
meeting, reading every page of its participant report, and Zoom's refusals turned into safe messages."""
from unittest import mock

from django.test import SimpleTestCase, override_settings

from . import events_hub, events_zoom
from .zoom_phone import ZoomError

MEETING = {'event_id': 'e1', 'meeting_id': '82574156051', 'start_at': '2026-11-26T13:00:00+00:00', 'end_at': '2026-11-26T15:00:00+00:00'}
ROW = {'id': 'x', 'name': 'Ivan Vitic', 'user_email': 'ivan.vitic@wbd.com', 'join_time': '2026-11-26T12:55:25Z',
       'leave_time': '2026-11-26T12:56:51Z', 'duration': 86, 'status': 'in_meeting', 'internal_user': False,
       'attentiveness_score': '', 'customer_key': 'private'}


def answer(status=200, data=None):
    response = mock.Mock(status_code=status)
    response.json.return_value = data if data is not None else {}
    response.text = '' if data is None else str(data)
    return response


class FakeClient:
    """Answers by path; records every request."""

    def __init__(self, answers):
        self.answers, self.requests = answers, []

    def api_get(self, path, params=None):
        self.requests.append((path, params or {}))
        found = self.answers[path]
        return found.pop(0) if isinstance(found, list) else found


def instances(*items):
    return answer(data={'meetings': [{'uuid': uuid, 'start_time': start} for uuid, start in items]})


@override_settings(EVENTS_ZOOM_ACCOUNT='office')
class ReadTests(SimpleTestCase):
    def meeting(self, **changes):
        return events_zoom._meetings([{**MEETING, **changes}])[0]

    def test_picks_the_occurrence_nearest_the_event_and_reads_every_page(self):
        client = FakeClient({
            '/past_meetings/82574156051/instances': instances(
                ('earlier==', '2026-11-19T12:55:00Z'), ('ours==', '2026-11-26T12:55:23Z'), ('later==', '2026-12-03T12:58:00Z')),
            '/report/meetings/ours%3D%3D/participants': [
                answer(data={'participants': [ROW], 'next_page_token': 'next'}),
                answer(data={'participants': [{**ROW, 'name': 'Second page'}], 'next_page_token': ''}),
            ],
        })
        report = events_zoom.read(client, self.meeting())
        self.assertEqual(report['status'], 'fetched')
        self.assertEqual((report['meeting_uuid'], report['meeting_started_at']), ('ours==', '2026-11-26T12:55:23Z'))
        self.assertEqual([row['name'] for row in report['participants']], ['Ivan Vitic', 'Second page'])
        # Only what Events uses leaves this server.
        self.assertEqual(set(report['participants'][0]), set(events_zoom.KEEP))
        self.assertEqual(client.requests[2][1], {'page_size': 300, 'next_page_token': 'next'})

    def test_no_occurrence_at_the_events_time_is_not_found(self):
        client = FakeClient({'/past_meetings/82574156051/instances': instances(('other==', '2026-11-19T12:55:00Z'))})
        self.assertEqual(events_zoom.read(client, self.meeting())['status'], 'not_found')
        client = FakeClient({'/past_meetings/82574156051/instances': answer(404, {'code': 3001, 'message': 'Meeting does not exist'})})
        self.assertEqual(events_zoom.read(client, self.meeting())['status'], 'not_found')

    def test_a_missing_scope_is_named(self):
        refusal = answer(400, {'code': 4711, 'message': 'Invalid access token, does not contain scopes:[report:read:list_meeting_participants:admin]'})
        client = FakeClient({'/past_meetings/82574156051/instances': instances(('ours==', '2026-11-26T12:55:23Z')),
                             '/report/meetings/ours%3D%3D/participants': refusal})
        report = events_zoom.read(client, self.meeting())
        self.assertEqual(report['status'], 'failed')
        self.assertIn('report:read:list_meeting_participants:admin', report['message'])
        self.assertNotIn('participants', report)

    def test_zoom_errors_become_failed_reports(self):
        client = mock.Mock(api_get=mock.Mock(side_effect=ZoomError('Zoom connection failed; the next sync will retry.')))
        self.assertEqual(events_zoom.read(client, self.meeting()),
                         {'event_id': 'e1', 'meeting_id': '82574156051', 'status': 'failed', 'message': 'Zoom connection failed; the next sync will retry.'})

    def test_uuids_with_slashes_are_encoded_twice(self):
        self.assertEqual(events_zoom.path_uuid('abc=='), 'abc%3D%3D')
        self.assertEqual(events_zoom.path_uuid('/abc=='), '%252Fabc%253D%253D')
        self.assertEqual(events_zoom.path_uuid('a//b'), 'a%252F%252Fb')

    def test_malformed_entries_are_ignored(self):
        self.assertEqual(events_zoom._meetings([{**MEETING, 'meeting_id': '../users/me'}, {**MEETING, 'end_at': ''}, 'junk', None]), [])
        self.assertEqual(events_zoom.read_reports('junk'), [])

    @override_settings(EVENTS_ZOOM_ACCOUNT='gone')
    def test_an_account_that_is_not_set_up_fails_every_report(self):
        with mock.patch.object(events_zoom, 'validate_config', side_effect=ZoomError('Zoom account setup is incomplete: Client Secret.')):
            reports = events_zoom.read_reports([MEETING])
        self.assertEqual([(item['status'], item['message']) for item in reports], [('failed', 'Zoom account setup is incomplete: Client Secret.')])


@override_settings(EVENTS_API_URL='https://events.example.test', EVENTS_INTEGRATION_KEY='key')
class HubTests(SimpleTestCase):
    @override_settings(EVENTS_ZOOM_ACCOUNT='')
    def test_off_without_an_account(self):
        with mock.patch.object(events_hub, 'call') as send:
            self.assertEqual(events_hub.zoom_attendance([MEETING])['asked'], 1)
        send.assert_not_called()

    @override_settings(EVENTS_ZOOM_ACCOUNT='office')
    def test_reports_are_posted_back_and_counted(self):
        reports = [{'event_id': 'e1', 'status': 'fetched', 'participants': []},
                   {'event_id': 'e2', 'status': 'failed', 'message': 'The Zoom app needs the scope report:read:admin'}]
        with mock.patch.object(events_zoom, 'read_reports', return_value=reports), \
                mock.patch.object(events_hub, 'call', return_value={'applied': 2, 'marked': 7}) as send:
            result = events_hub.zoom_attendance([MEETING, MEETING])
        self.assertEqual(result, {'asked': 2, 'fetched': 1, 'not_found': 0, 'failed': 1, 'marked': 7,
                                  'problems': ['The Zoom app needs the scope report:read:admin']})
        args, kwargs = send.call_args
        self.assertEqual(args[:2], ('POST', '/api/v1/integration/zoom-attendance/'))
        self.assertEqual(kwargs['json'], {'reports': reports})

    @override_settings(EVENTS_ZOOM_ACCOUNT='office')
    def test_sync_reads_attendance_after_matching_calls(self):
        with mock.patch.object(events_hub, 'active_agents', return_value=[]), \
                mock.patch.object(events_hub, 'call', return_value={'agents_synced': 0, 'dials': [], 'meetings': [MEETING]}), \
                mock.patch.object(events_hub, 'zoom_attendance', return_value={'asked': 1}) as attendance:
            summary = events_hub.sync()
        attendance.assert_called_once_with([MEETING])
        self.assertEqual(summary['zoom_attendance'], {'asked': 1})
        self.assertNotIn('meetings', summary)
