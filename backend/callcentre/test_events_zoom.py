"""Event attendance from Zoom (events_zoom.py, events_hub.zoom_attendance): finding the event's occurrence of the
meeting, reading every page of its participant report, and Zoom's refusals turned into safe messages."""
import base64
import email
from email import policy
import json
import os
from unittest import mock

from django.test import SimpleTestCase, override_settings

from . import email_signature, event_emails, events_hub, events_zoom, gmail, mailer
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
        found = self.answers.get(path, answer(404, {'code': 3301, 'message': 'This recording does not exist.'}))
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
        # No cloud recording: the report still counts, without a link.
        self.assertEqual((report['recording_url'], report['recording_passcode']), ('', ''))

    def test_reads_the_cloud_recording_link_when_there_is_one(self):
        client = FakeClient({
            '/past_meetings/82574156051/instances': instances(('ours==', '2026-11-26T12:55:23Z')),
            '/report/meetings/ours%3D%3D/participants': answer(data={'participants': [ROW]}),
            '/meetings/ours%3D%3D/recordings': answer(data={'share_url': 'https://us06web.zoom.us/rec/share/abc', 'password': 'x1'}),
        })
        report = events_zoom.read(client, self.meeting())
        self.assertEqual((report['recording_url'], report['recording_passcode']), ('https://us06web.zoom.us/rec/share/abc', 'x1'))
        # A link that is not Zoom's is ignored.
        client = FakeClient({
            '/past_meetings/82574156051/instances': instances(('ours==', '2026-11-26T12:55:23Z')),
            '/report/meetings/ours%3D%3D/participants': answer(data={'participants': []}),
            '/meetings/ours%3D%3D/recordings': answer(data={'share_url': 'https://evil.example/rec'}),
        })
        self.assertEqual(events_zoom.read(client, self.meeting())['recording_url'], '')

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


EVENTS_MAIL = ('CALLCENTRE_EVENTS_MAIL_CLIENT_ID', 'CALLCENTRE_EVENTS_MAIL_CLIENT_SECRET', 'CALLCENTRE_EVENTS_MAIL_REFRESH_TOKEN')

COPY = {'id': 'c1', 'address': 'Came@Example.test', 'name': 'Came Along', 'subject': 'Recording: Project Control',
        'message': 'Thank you for booking.\n\nThe recording is ready.', 'recording_url': 'https://us06web.zoom.us/rec/share/abc',
        'passcode': 'x1', 'event_name': 'Project Control'}


class RecordingEmailTests(SimpleTestCase):
    def live(self, mode='live'):
        return mock.patch.object(event_emails.email_settings, 'current', return_value={'email_mode': mode})

    def test_sends_each_copy_from_the_mailbox_in_the_college_template(self):
        with self.live(), mock.patch.object(event_emails.mailer, 'send') as send:
            results = event_emails.send_all([COPY])
        self.assertEqual([(item['id'], item['status']) for item in results], [('c1', 'sent')])
        args, kwargs = send.call_args
        self.assertEqual(args[:2], ('came@example.test', 'Recording: Project Control'))
        html = args[2]
        self.assertIn('Hello Came,', html)
        self.assertIn('href="https://us06web.zoom.us/rec/share/abc"', html)
        self.assertIn('Watch the recording', html)
        self.assertIn('Passcode: x1', html)
        self.assertEqual(kwargs['sender_name'], 'Kent Business College Events')

    def test_dry_run_records_without_sending(self):
        with self.live('dry_run'), mock.patch.object(event_emails.mailer, 'send') as send:
            self.assertEqual(event_emails.send_all([COPY])[0]['status'], 'dry_run')
        send.assert_not_called()

    def test_failures_are_reported_per_copy(self):
        uncertain = event_emails.mailer.MailError('timeout', uncertain=True)
        with self.live(), mock.patch.object(event_emails.mailer, 'send', side_effect=[uncertain, None]):
            results = event_emails.send_all([COPY, {**COPY, 'id': 'c2'}, {**COPY, 'id': 'c3', 'recording_url': 'http://insecure'}, 'junk'])
        self.assertEqual([(item['id'], item['status']) for item in results], [('c1', 'failed'), ('c2', 'sent'), ('c3', 'failed')])
        self.assertIn('Sent Items', results[0]['detail'])

    @override_settings(CALLCENTRE_MAIL_SENDER='no-reply@example.test', CALLCENTRE_EVENTS_MAIL_SENDER='')
    def test_sent_from_the_usual_mailbox_until_the_events_mailbox_is_set_up(self):
        with self.live(), mock.patch.dict(os.environ, {}, clear=False), mock.patch.object(event_emails.mailer, 'send') as send:
            for name in EVENTS_MAIL:
                os.environ.pop(name, None)
            event_emails.send_all([COPY])
        self.assertEqual((send.call_args.kwargs['profile'], send.call_args.kwargs['mailbox']), ('mail', 'no-reply@example.test'))

    @override_settings(CALLCENTRE_EVENTS_MAIL_SENDER='office@example.test')
    def test_sent_from_the_events_mailbox_through_gmail(self):
        app = {name: 'x' for name in EVENTS_MAIL}
        with self.live(), mock.patch.dict(os.environ, app), mock.patch.object(event_emails.mailer, 'send') as send:
            self.assertEqual(event_emails.send_all([COPY])[0]['status'], 'sent')
        self.assertEqual((send.call_args.kwargs['profile'], send.call_args.kwargs['mailbox']), ('gmail', 'office@example.test'))
        # Only partly set up: nothing is sent from the wrong mailbox.
        partial = {**app, 'CALLCENTRE_EVENTS_MAIL_CLIENT_SECRET': ''}
        with self.live(), mock.patch.dict(os.environ, partial), mock.patch.object(event_emails.mailer, 'send') as send:
            result = event_emails.send_all([COPY])[0]
        send.assert_not_called()
        self.assertEqual(result['status'], 'failed')
        self.assertIn('CALLCENTRE_EVENTS_MAIL_CLIENT_SECRET', result['detail'])

    def test_a_templated_copy_is_sent_with_its_own_body_in_the_college_style(self):
        body = ('<p>Thank you for attending &amp; more.</p><p class="button"><a href="https://zoom.us/rec/share/abc">Watch the recording</a></p>'
                '<p class="note">Passcode: x1</p><h3>Steps</h3><ol><li><strong>Sign</strong> <a href="https://sign.example.test/a?x=1&amp;y=2">here</a></li></ol>')
        copy = {**COPY, 'html': body, 'first_name': 'Camille', 'message': 'Thank you for attending & more.'}
        with self.live(), mock.patch.object(event_emails.mailer, 'send') as send:
            self.assertEqual(event_emails.send_all([copy])[0]['status'], 'sent')
        html = send.call_args.args[2]
        self.assertIn('Hello Camille,', html)
        self.assertEqual(html.count('Watch the recording'), 1)
        self.assertIn('<h3 style=', html)
        self.assertIn('<a href="https://sign.example.test/a?x=1&amp;y=2" target="_blank" rel="noopener noreferrer" style="color:#241453">here</a>', html)
        self.assertIn('background:#241453', html)

    @override_settings(CALLCENTRE_EVENTS_SIGNATURE_BOOKING_URL='https://book.example.test/s/1')
    def test_signed_by_sarah_with_the_three_logos_inside_the_email(self):
        with self.live(), mock.patch.object(event_emails.mailer, 'send') as send:
            event_emails.send_all([COPY])
        html = send.call_args.args[2]
        self.assertNotIn('Kind regards', html)
        for part in ('<strong>Best Regards,</strong>', 'Sarah Smith', 'Business Developer', '+441622958772 or +441622958955',
                     'Gidds Pond Way', 'href="https://book.example.test/s/1"', 'www.kentbusinesscollege.com'):
            self.assertIn(part, html)
        attachments = send.call_args.kwargs['attachments']
        self.assertEqual(len(attachments), 3)
        for attachment in attachments:
            self.assertTrue(attachment['isInline'])
            self.assertIn(f'src="cid:{attachment["contentId"]}"', html)
            self.assertTrue(base64.b64decode(attachment['contentBytes']).startswith(b'\x89PNG'))
        text, _ = event_emails.render(event_emails._valid(COPY))
        self.assertIn('Best Regards,\nSarah Smith', text)

    def test_a_templated_copy_with_other_markup_is_not_sent(self):
        bad = ['<p onclick="x">Hi</p>', '<script>alert(1)</script>', '<p><a href="http://plain.test">x</a></p>',
               '<p><img src="https://x.test/a.png"></p>', '<p>a > b</p>']
        with self.live(), mock.patch.object(event_emails.mailer, 'send') as send:
            results = event_emails.send_all([{**COPY, 'id': f'c{index}', 'html': html} for index, html in enumerate(bad)])
        send.assert_not_called()
        self.assertEqual([item['status'] for item in results], ['failed'] * len(bad))
        self.assertIn('formatting', results[0]['detail'])

    @override_settings(EVENTS_API_URL='https://events.example.test', EVENTS_INTEGRATION_KEY='key')
    def test_sync_sends_queued_copies_and_posts_the_results(self):
        sync = {'agents_synced': 0, 'dials': [], 'recording_emails': [COPY]}
        with mock.patch.object(events_hub, 'active_agents', return_value=[]),                 mock.patch.object(events_hub, 'call', side_effect=[sync, {'applied': 1}]) as send,                 mock.patch.object(event_emails, 'send_all', return_value=[{'id': 'c1', 'status': 'sent'}]):
            summary = events_hub.sync()
        self.assertEqual(summary['recording_emails'], {'asked': 1, 'sent': 1, 'failed': 0, 'dry_run': 0})
        args, kwargs = send.call_args
        self.assertEqual(args[:2], ('POST', '/api/v1/integration/recording-emails/'))
        self.assertEqual(kwargs['json'], {'results': [{'id': 'c1', 'status': 'sent'}]})


class GmailTests(SimpleTestCase):
    """The Events mailbox on Google Workspace (gmail.py): the message Gmail receives and its refusals."""

    APP = {name: 'x' for name in EVENTS_MAIL}

    def setUp(self):
        gmail._tokens.clear()

    def test_the_message_holds_the_html_and_the_logos_it_shows(self):
        raw = gmail.mime('office@example.test', 'Kent Business College Events', 'learner@example.test', 'Hi',
                         '<p>Hello</p><img src="cid:kbc-crest">', email_signature.attachments())
        message = email.message_from_bytes(raw, policy=policy.default)
        self.assertEqual(message['From'], 'Kent Business College Events <office@example.test>')
        self.assertIn('<p>Hello</p>', message.get_body(('html',)).get_content())
        images = [part for part in message.walk() if part.get_content_maintype() == 'image']
        self.assertEqual(sorted(part['Content-ID'] for part in images),
                         ['<cim-apprenticeship-provider>', '<kbc-crest>', '<pmi-training-partner>'])
        self.assertTrue(images[0].get_content().startswith(b'\x89PNG'))

    def test_sent_as_the_mailbox_with_a_fresh_access_token(self):
        token = mock.Mock(status_code=200, json=lambda: {'access_token': 'at', 'expires_in': 3600})
        sent = mock.Mock(status_code=200)
        with mock.patch.dict(os.environ, self.APP), mock.patch.object(gmail.requests, 'post', side_effect=[token, sent]) as post:
            mailer.send('learner@example.test', 'Hi', '<p>x</p>', profile='gmail', mailbox='office@example.test')
        self.assertEqual(post.call_args_list[0].kwargs['data']['grant_type'], 'refresh_token')
        self.assertEqual(post.call_args.args[0], gmail.SEND_URL)
        self.assertEqual(post.call_args.kwargs['headers']['Authorization'], 'Bearer at')
        self.assertIn(b'To: learner@example.test', base64.urlsafe_b64decode(post.call_args.kwargs['json']['raw']))

    def test_a_revoked_sign_in_says_how_to_fix_it_and_is_not_uncertain(self):
        refused = mock.Mock(status_code=400, json=lambda: {'error': 'invalid_grant'})
        with mock.patch.dict(os.environ, self.APP), mock.patch.object(gmail.requests, 'post', return_value=refused), \
                self.assertRaises(mailer.MailError) as caught:
            mailer.send('learner@example.test', 'Hi', '<p>x</p>', profile='gmail', mailbox='office@example.test')
        self.assertIn('events_gmail_token', str(caught.exception))
        self.assertFalse(caught.exception.uncertain)

    def test_a_dropped_send_is_uncertain(self):
        token = mock.Mock(status_code=200, json=lambda: {'access_token': 'at', 'expires_in': 3600})
        with mock.patch.dict(os.environ, self.APP), \
                mock.patch.object(gmail.requests, 'post', side_effect=[token, gmail.requests.Timeout()]), \
                self.assertRaises(mailer.MailError) as caught:
            mailer.send('learner@example.test', 'Hi', '<p>x</p>', profile='gmail', mailbox='office@example.test')
        self.assertTrue(caught.exception.uncertain)


class TestEmailTests(SimpleTestCase):
    """Settings tab: a director sends one sample recording email to a typed address (event_emails.send_test)."""

    def post(self, account, payload):
        from django.test import RequestFactory
        from . import manage_views
        request = RequestFactory().post('/', json.dumps(payload), content_type='application/json')
        request._dont_enforce_csrf_checks = True
        request.user = account
        return manage_views.events_test_email(request)

    @override_settings(CALLCENTRE_EVENTS_MAIL_SENDER='office@example.test')
    def test_sends_the_sample_from_the_events_mailbox_even_in_dry_run(self):
        app = {name: 'x' for name in EVENTS_MAIL}
        dry_run = mock.patch.object(event_emails.email_settings, 'current', return_value={'email_mode': 'dry_run'})
        with dry_run, mock.patch.dict(os.environ, app), mock.patch.object(event_emails.mailer, 'send') as send:
            self.assertEqual(event_emails.send_test(' Tester@Example.test '), 'office@example.test')
        args, kwargs = send.call_args
        self.assertEqual(args[:2], ('tester@example.test', 'Test: event recording email'))
        self.assertIn('Watch the recording', args[2])
        self.assertIn('Passcode: TEST-1234', args[2])
        self.assertEqual((kwargs['profile'], kwargs['mailbox'], kwargs['sender_name']),
                         ('gmail', 'office@example.test', 'Kent Business College Events'))
        self.assertTrue(kwargs['attachments'])

    def test_a_bad_address_is_refused_before_sending(self):
        with mock.patch.object(event_emails.mailer, 'send') as send:
            for address in ('', 'not-an-email', None):
                with self.assertRaises(ValueError):
                    event_emails.send_test(address)
        send.assert_not_called()

    def test_only_directors_and_failures_come_back_as_messages(self):
        from .test_events_hub import AGENT_GROUP, DIRECTOR_GROUP, user
        with mock.patch.object(event_emails.mailer, 'send') as send:
            self.assertEqual(self.post(user(AGENT_GROUP), {'address': 'a@example.test'}).status_code, 403)
            self.assertEqual(self.post(user(DIRECTOR_GROUP), {'address': 'nope'}).status_code, 400)
        send.assert_not_called()
        with mock.patch.object(event_emails, 'send_test', return_value='office@example.test'):
            reply = self.post(user(DIRECTOR_GROUP), {'address': 'a@example.test'})
        self.assertEqual((reply.status_code, json.loads(reply.content)['sender']), (200, 'office@example.test'))
        refused = mailer.MailError('Gmail refused the email (403 PERMISSION_DENIED).')
        with mock.patch.object(event_emails, 'send_test', side_effect=refused):
            reply = self.post(user(DIRECTOR_GROUP), {'address': 'a@example.test'})
        self.assertEqual((reply.status_code, json.loads(reply.content)['detail']), (502, str(refused)))
