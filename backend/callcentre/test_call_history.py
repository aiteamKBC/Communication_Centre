"""The director's Zoom call history: every call on the accounts (not only those started with Call), what each was as
Zoom's app shows it, the filters, who may read recordings and voicemails, and the AI over calls and voicemails.

Run with ``python check_isolated_tests.py callcentre.test_call_history`` (in-memory SQLite only).
"""
import json
import unittest
import uuid
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import connections
from django.test import RequestFactory, override_settings
from django.utils import timezone

from . import call_history
from .models import (AIAnalysis, CallIntent, CallMatch, VoicemailAI, ZoomCallEvent, ZoomPhoneCall, ZoomPhoneRecording,
                     ZoomVoicemail)
from .rules import LONDON
from .test_inbound import ANN, LINE, InboundBase

AI_ON = dict(CALLCENTRE_AI_ENABLED=True, OPENAI_API_KEY='test-key', OPENAI_MODEL='test-model')
STRANGER = '+447911000111'


def ai_answer(content):
    response = mock.Mock()
    response.json.return_value = {'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(content)}}]}
    return response


@unittest.skipUnless(connections['default'].vendor == 'sqlite', 'Run with check_isolated_tests.py (in-memory SQLite only).')
class CallHistoryTests(InboundBase):

    def today(self):
        day = timezone.now().astimezone(LONDON).date().isoformat()
        return {'from': day, 'to': day}

    def history(self, **params):
        return call_history.history({**self.today(), **params})

    def recording(self, call, text, **fields):
        return ZoomPhoneRecording.objects.create(
            source_account='student', zoom_account_id='account', recording_id=str(uuid.uuid4()), call_id=call.call_id,
            call_log_id=call.history_id, started_at=call.started_at, transcript_status='ready', transcript_text=text, **fields)

    def voicemail(self, call, text='Hi, it is Ann, please call me back about my course.'):
        return ZoomVoicemail.objects.create(
            source_account='student', zoom_account_id='account', voicemail_id=str(uuid.uuid4()), call_history_id=call.history_id,
            caller_number=call.caller_number, callee_number=call.callee_number, received_at=call.started_at,
            transcript_status='ready', transcript_text=text)

    def test_each_call_is_what_zoom_shows_it_was(self):
        answered_in = self.call('inbound', ANN, 'answered', minutes_ago=10, duration_seconds=120)
        left = self.call('inbound', ANN, 'no_answer', minutes_ago=20)
        self.voicemail(left)
        declined = self.call('inbound', STRANGER, 'other', minutes_ago=30, call_id='declined-1')
        ZoomCallEvent.objects.create(source_account='student', call_id='declined-1', event=call_history.REJECTED)
        missed = self.call('inbound', STRANGER, 'no_answer', minutes_ago=40, call_id='missed-1')
        ZoomCallEvent.objects.create(source_account='student', call_id='missed-1', event=call_history.MISSED)
        talked = self.call('outbound', ANN, 'answered', minutes_ago=50, duration_seconds=300)
        self.recording(talked, 'Hello Ann, this is Alice from Kent Business College.')
        greeting = self.call('outbound', STRANGER, 'answered', minutes_ago=60, duration_seconds=25)
        self.recording(greeting, 'The person you are calling is not available. Please leave a message after the tone.')
        long_greeting = self.call('outbound', STRANGER, 'answered', minutes_ago=65, duration_seconds=400)
        self.recording(long_greeting, 'Please leave a message. Oh hello, sorry, I picked up!')
        self.call('outbound', STRANGER, 'cut_off', minutes_ago=70, duration_seconds=4)
        self.call('outbound', STRANGER, 'no_answer', minutes_ago=80)
        data = self.history()
        kinds = {row['id']: row['result'] for row in data['calls']}
        self.assertEqual(kinds[answered_in.pk], 'answered')
        self.assertEqual(kinds[left.pk], 'voicemail')
        self.assertEqual(kinds[declined.pk], 'rejected')
        self.assertEqual(kinds[missed.pk], 'missed')
        self.assertEqual(kinds[talked.pk], 'answered')
        self.assertEqual(kinds[greeting.pk], 'voicemail')
        self.assertEqual(kinds[long_greeting.pk], 'answered')   # a conversation that began at a voicemail
        self.assertEqual(data['summary']['counts'], {'answered': 3, 'missed': 1, 'rejected': 1, 'voicemail': 2, 'no_answer': 1, 'cut_off': 1})
        self.assertEqual(data['summary']['talk_seconds'], 820)
        self.assertEqual([row['id'] for row in self.history(result='voicemail')['calls']], [left.pk, greeting.pk])
        self.assertEqual(self.history(result='voicemail')['summary']['counts']['answered'], 3)   # counts ignore the result filter
        with self.assertRaisesMessage(ValueError, 'Choose a call result.'):
            self.history(result='nonsense')

    def test_calls_made_in_the_zoom_app_are_listed_with_who_they_were_with_and_whose_they_were(self):
        app_call = self.call('outbound', STRANGER, 'answered', minutes_ago=10, duration_seconds=60)   # dialled in Zoom: no Call press
        learner = self.call('inbound', ANN, 'answered', minutes_ago=20)
        internal = self.call('inbound', '+441622958775', 'answered', minutes_ago=30)
        self.bob.zoom_phone_number = '+441622958775'
        self.bob.save()
        other_line = self.call('outbound', STRANGER, 'answered', minutes_ago=40, caller_number='+441622958775', callee_number=STRANGER)
        data = self.history()
        rows = {row['id']: row for row in data['calls']}
        self.assertEqual(set(rows), {app_call.pk, learner.pk, internal.pk, other_line.pk})
        self.assertEqual((rows[app_call.pk]['party']['kind'], rows[app_call.pk]['agent']['name'], rows[app_call.pk]['in_system']),
                         ('unknown', 'Alice', False))
        self.assertEqual((rows[learner.pk]['party']['kind'], rows[learner.pk]['party']['name']), ('learner', 'Ann Smith'))
        self.assertEqual((rows[internal.pk]['party']['kind'], rows[internal.pk]['party']['name']), ('internal', 'Bob'))
        self.assertEqual(rows[other_line.pk]['agent']['name'], 'Bob')
        self.assertEqual({row['id'] for row in self.history(party='learner')['calls']}, {learner.pk})
        self.assertEqual({row['id'] for row in self.history(party='unknown')['calls']}, {app_call.pk, other_line.pk})
        self.assertEqual({row['id'] for row in self.history(party='internal')['calls']}, {internal.pk})
        self.assertEqual({row['id'] for row in self.history(agent_id=self.bob.pk)['calls']}, {other_line.pk})
        self.assertEqual({row['id'] for row in self.history(direction='inbound')['calls']}, {learner.pk, internal.pk})
        self.assertEqual({row['id'] for row in self.history(q='ann smith')['calls']}, {learner.pk})
        self.assertEqual({row['id'] for row in self.history(q='07911 000111')['calls']}, {app_call.pk, other_line.pk})

    def test_a_call_started_with_call_is_the_specialists_who_pressed_it(self):
        call = self.call('outbound', ANN, 'answered', minutes_ago=10)
        CallMatch.objects.create(call=call, agent=self.bob, learner_email='ann@x.test')
        CallIntent.objects.create(agent=self.bob, learner_email='ann@x.test', number=ANN, matched_call=call)
        row, = self.history()['calls']
        self.assertEqual((row['agent']['name'], row['in_system']), ('Bob', True))
        self.assertEqual([item['id'] for item in self.history(agent_id=self.bob.pk)['calls']], [call.pk])

    def test_the_period_is_checked(self):
        with self.assertRaisesMessage(ValueError, 'The start date must not be after the end date.'):
            call_history.history({'from': '2026-12-10', 'to': '2026-12-01'})
        with self.assertRaisesMessage(ValueError, 'at most a year'):
            call_history.history({'from': '2024-01-01', 'to': '2026-12-01'})
        old = self.call('outbound', STRANGER, 'answered', minutes_ago=60 * 24 * 3)
        self.assertNotIn(old.pk, [row['id'] for row in self.history()['calls']])

    def test_the_webhook_keeps_a_declined_ring_once_and_nothing_else(self):
        payload = {'object': {'call_id': 'c-1'}}
        self.assertTrue(call_history.remember('student', call_history.REJECTED, payload))
        self.assertFalse(call_history.remember('student', call_history.REJECTED, payload))
        self.assertFalse(call_history.remember('student', 'phone.caller_ringing', payload))
        self.assertFalse(call_history.remember('student', call_history.MISSED, {'object': {}}))
        self.assertEqual(list(ZoomCallEvent.objects.values_list('call_id', 'event')), [('c-1', call_history.REJECTED)])

    def get(self, view, user, *args, **query):
        request = RequestFactory().get('/', query)
        request.user = user
        with mock.patch('callcentre.views.refused', return_value=None):
            response = view(request, *args)
        return response.status_code, response

    def test_only_a_director_sees_the_history_and_reads_any_call_or_voicemail(self):
        from .views import voicemail_audio, zoom_history_view, zoom_history_voicemail
        from .zoom_views import zoom_recording_transcript
        call = self.call('outbound', STRANGER, 'answered', minutes_ago=10, duration_seconds=60)
        recording = self.recording(call, 'Hello, this is Alice from Kent Business College about the course.')
        missed = self.call('inbound', STRANGER, 'no_answer', minutes_ago=20)
        voicemail = self.voicemail(missed)
        status, response = self.get(zoom_history_view, self.director, **self.today())
        self.assertEqual(status, 200)
        rows = json.loads(response.content)['calls']
        self.assertEqual({row['id']: row['recordings'][0]['id'] if row['recordings'] else row['voicemail']['id'] for row in rows},
                         {call.pk: recording.pk, missed.pk: voicemail.pk})
        self.assertEqual(self.get(zoom_history_view, self.alice.user)[0], 403)
        self.assertEqual(self.get(zoom_history_voicemail, self.alice.user, voicemail.pk)[0], 403)
        status, response = self.get(zoom_history_voicemail, self.director, voicemail.pk)
        self.assertEqual((status, json.loads(response.content)['transcript']), (200, voicemail.transcript_text))
        self.assertEqual(self.get(zoom_history_voicemail, self.director, 99999)[0], 404)
        # A recording of a call not started with Call: the director reads it, a specialist does not find it.
        with mock.patch('callcentre.zoom_views.refused', return_value=None):
            request = RequestFactory().get('/')
            request.user = self.director
            self.assertEqual(json.loads(zoom_recording_transcript(request, recording.pk).content)['text'], recording.transcript_text)
            request.user = self.alice.user
            self.assertEqual(zoom_recording_transcript(request, recording.pk).status_code, 404)
        # Voicemail audio: the director plays any; a specialist only one of their missed calls (none here).
        with mock.patch('callcentre.voicemails.audio', return_value=(iter([b'x']), 'audio/mpeg')):
            self.assertEqual(self.get(voicemail_audio, self.director, voicemail.pk)[0], 200)
            self.assertEqual(self.get(voicemail_audio, self.alice.user, voicemail.pk)[0], 403)

    @override_settings(**AI_ON)
    def test_the_ai_reviews_calls_made_in_the_zoom_app_and_reads_voicemails(self):
        call = self.call('outbound', STRANGER, 'answered', minutes_ago=10, duration_seconds=200)
        recording = self.recording(call, 'Hello, this is Alice from Kent Business College about the course you asked about.')
        greeting = self.call('outbound', STRANGER, 'answered', minutes_ago=15, duration_seconds=20)
        self.recording(greeting, 'Please leave a message after the tone.')
        voicemail = self.voicemail(self.call('inbound', ANN, 'no_answer', minutes_ago=20))
        review = {'outcome': 'reached', 'absence_reason': '', 'chosen_option': 'other', 'promised_date': None, 'commitments': [],
                  'sentiment': 'positive', 'call_rating': 'good', 'went_wrong': [], 'needs_change': [], 'summary': 'Course enquiry.',
                  'confidence': 0.8}
        reading = {'caller_kind': 'learner', 'caller_said_name': 'Ann', 'reason': 'Question about her course.', 'request': 'Call back',
                   'callback_requested': True, 'callback_number': '', 'urgency': 'normal', 'sentiment': 'neutral',
                   'summary': 'Ann asks for a call back.', 'confidence': 0.9}
        asked = []

        def answer(url, **kwargs):   # one requests.post for both: told apart by the prompt
            voicemail_prompt = kwargs['json']['messages'][0]['content'] == call_history.VOICEMAIL_PROMPT
            asked.append('voicemail' if voicemail_prompt else 'call')
            return ai_answer(reading if voicemail_prompt else review)
        with mock.patch('requests.post', side_effect=answer):
            self.assertEqual(call_history.analyse(), 2)
            self.assertEqual(sorted(asked), ['call', 'voicemail'])   # the voicemail greeting is not reviewed
            self.assertEqual(call_history.analyse(), 0)   # each once
        self.assertEqual(AIAnalysis.objects.get(recording=recording).result['call_rating'], 'good')
        self.assertEqual(VoicemailAI.objects.get(voicemail=voicemail).result['urgency'], 'normal')
        detail = call_history.voicemail_detail(voicemail.pk)
        self.assertEqual(detail['ai']['result']['summary'], 'Ann asks for a call back.')
        row = next(row for row in self.history()['calls'] if row['id'] == call.pk)
        self.assertEqual(row['recordings'][0]['rating'], 'good')

    @override_settings(**AI_ON)
    def test_an_invalid_voicemail_reading_is_kept_as_an_error_and_not_retried_each_cycle(self):
        voicemail = self.voicemail(self.call('inbound', ANN, 'no_answer', minutes_ago=20))
        with mock.patch('callcentre.call_history.requests.post', return_value=ai_answer({'summary': 'missing fields'})):
            call_history.analyse()
            call_history.analyse()
        self.assertEqual(list(VoicemailAI.objects.filter(voicemail=voicemail).values_list('state', flat=True)), ['error'])

    def test_nothing_goes_to_the_ai_while_it_is_off(self):
        call = self.call('outbound', STRANGER, 'answered', minutes_ago=10, duration_seconds=200)
        self.recording(call, 'Hello from Kent Business College.')
        with mock.patch('callcentre.ai.requests.post') as posted:
            self.assertEqual(call_history.analyse(), 0)
        posted.assert_not_called()
