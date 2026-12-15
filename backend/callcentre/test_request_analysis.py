"""Extra calls by manager, read by the AI: each list's form from its purpose, every learner's form filled in from their
answered calls (each coach apart), the figures counted from them, the list's analysis, and the Results page.
OpenAI is faked; nothing leaves the test.

Run with ``python check_isolated_tests.py callcentre.test_request_analysis`` (in-memory SQLite only).
"""
import json
import unittest
import uuid
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import connections
from django.db.models import Q
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from . import extra_calls, request_analysis as analysis
from .models import (Agent, CallIntent, CallMatch, CaseCall, CaseTicket, CycleState, RequestForm, RequestInsight, RequestReading,
                     ZoomPhoneCall, ZoomPhoneRecording)
from .test_call_flow import Directory

AI_ON = dict(CALLCENTRE_AI_ENABLED=True, OPENAI_API_KEY='test-key', OPENAI_MODEL='test-model')
KEY = str(uuid.uuid4())
QUESTIONS = [
    {'id': 'q1', 'question': 'How would the learner rate Gareth?', 'type': 'scale', 'options': []},
    {'id': 'q2', 'question': 'Is the LMS working for them now?', 'type': 'yes_no', 'options': []},
    {'id': 'q3', 'question': 'What would they change?', 'type': 'text', 'options': []},
]
DANIEL = ("This is Biba from Kent Business College, calling for your feedback on the lecture with Gareth.\n"
          "He was quite engaging, and clearly quite knowledgeable. I feel it was probably a bit rushed.\n"
          "And Andrew? Andrew is pretty consistent, the structure was better. The LMS works fine now.")


def reading(**changes):
    return {
        'conversation': 'reached', 'purpose_discussed': 'fully',
        'answers': [{'id': 'q1', 'answered': True, 'value': 4, 'answer': 'Engaging but rushed.', 'quote': 'quite engaging'},
                    {'id': 'q2', 'answered': True, 'value': 'yes', 'answer': 'It works now.', 'quote': 'The LMS works fine now'},
                    {'id': 'q3', 'answered': True, 'value': 'ignored', 'answer': 'Slower slides.', 'quote': 'words never said'}],
        'satisfaction': 4, 'sentiment': 'positive',
        'people': [{'name': 'Gareth', 'role': 'tutor', 'sentiment': 'mixed', 'score': 4.0, 'praise': ['Engaging', 'Knowledgeable'],
                    'concerns': ['Rushed the slides'], 'quote': 'it was probably a bit rushed'},
                   {'name': 'Andrew', 'role': 'tutor', 'sentiment': 'positive', 'score': 5, 'praise': ['Consistent'], 'concerns': [],
                    'quote': 'Andrew is pretty consistent'}],
        'problems': [{'theme': 'teaching_quality', 'detail': 'Sessions feel rushed', 'severity': 'low', 'status': 'still_open',
                      'quote': 'a bit rushed'}],
        'actions': ['Pass the feedback to Gareth'], 'follow_up': False, 'follow_up_reason': '',
        'summary': 'Daniel liked both tutors; Gareth felt rushed.', 'confidence': 0.8, **changes}


def overall(case_ids, **changes):
    return {'headline': 'Learners rate both tutors well.', 'verdict': 'Most learners are positive.', 'confidence': 0.7,
            'findings': [{'title': 'Tutors liked', 'detail': 'Both tutors are rated well.', 'case_ids': case_ids + [999]}],
            'problems': [], 'people': [{'name': 'gareth', 'verdict': 'Engaging but rushes.', 'strengths': ['Engaging'], 'concerns': ['Pace']},
                                       {'name': 'Nobody Known', 'verdict': 'Invented.', 'strengths': [], 'concerns': []}],
            'recommendations': [{'title': 'Pace', 'detail': 'Slow down.', 'priority': 'medium', 'case_ids': case_ids}],
            'follow_ups': [{'case_id': 999, 'reason': 'Not on the list.'}], **changes}


class FakeAI:
    """Answers each prompt with what the test gave it, and counts the calls."""
    def __init__(self, readings=None):
        self.calls = []
        self.readings = readings or {}

    def __call__(self, system, payload, max_tokens, timeout=180):
        if system == analysis.FORM_PROMPT:
            self.calls.append('form')
            return {'questions': QUESTIONS}
        if system == analysis.READING_PROMPT:
            self.calls.append('reading')
            for words, answer in self.readings.items():
                if words in payload['transcripts']:
                    return answer
            return reading()
        self.calls.append('overall')
        return overall(sorted(item['case_id'] for item in payload['readings']))


class FormTests(SimpleTestCase):
    def test_the_form_is_checked(self):
        self.assertEqual(analysis.validate_form({'questions': QUESTIONS}), QUESTIONS)
        for wrong in ({'questions': []}, {'questions': [{**QUESTIONS[0], 'id': 'q2'}]},
                      {'questions': [{'id': 'q1', 'question': 'Which?', 'type': 'choice', 'options': ['Only one']}]},
                      {'questions': [{'id': 'q1', 'question': 'Which?', 'type': 'essay', 'options': []}]}):
            with self.assertRaises(ValueError):
                analysis.validate_form(wrong)

    def test_a_reading_keeps_only_quotes_said_on_the_call_and_answers_that_fit_their_question(self):
        result = analysis.validate_reading(reading(), QUESTIONS, DANIEL)
        self.assertEqual([answer['value'] for answer in result['answers']], [4, 'yes', None])   # a text answer has no value
        self.assertEqual([answer['quote'] for answer in result['answers']], ['quite engaging', 'The LMS works fine now', ''])
        self.assertEqual(result['people'][0]['score'], 4)   # 4.0 is 4
        self.assertEqual(result['people'][0]['quote'], 'it was probably a bit rushed')
        bad_scale = reading(answers=[{**reading()['answers'][0], 'value': 7}] + reading()['answers'][1:])
        bad_yes = reading(answers=reading()['answers'][:1] + [{**reading()['answers'][1], 'value': 'maybe'}] + reading()['answers'][2:])
        for wrong in (bad_scale, bad_yes, reading(answers=reading()['answers'][:2]), reading(sentiment='happy'), {**reading(), 'extra': 1}):
            with self.assertRaises(ValueError):
                analysis.validate_reading(wrong, QUESTIONS, DANIEL)
        unanswered = reading(answers=[{**item, 'answered': False} for item in reading()['answers']])
        self.assertEqual([a['value'] for a in analysis.validate_reading(unanswered, QUESTIONS, DANIEL)['answers']], [None, None, None])

    def test_too_many_points_are_cut_not_refused(self):
        many = reading(actions=[f'Action {index}' for index in range(9)])
        self.assertEqual(len(analysis.validate_reading(many, QUESTIONS, DANIEL)['actions']), 6)

    def test_a_first_name_is_joined_to_the_only_full_name_that_starts_with_it(self):
        groups = analysis.people_groups([{'name': 'Gareth'}, {'name': 'gareth jones'}, {'name': 'Andrew'}, {'name': 'Sam Lee'},
                                         {'name': 'Sam Hill'}, {'name': 'Sam'}])
        self.assertEqual(groups['gareth'], 'gareth jones')
        self.assertEqual(groups['andrew'], 'andrew')
        self.assertEqual(groups['sam'], 'sam')   # two full names start with Sam: left apart


@unittest.skipUnless(connections['default'].vendor == 'sqlite', 'Run with check_isolated_tests.py (in-memory SQLite only).')
class RequestAnalysisTests(TestCase):
    databases = {'default', 'login_db'}

    def setUp(self):
        patches = [mock.patch('callcentre.sources.cached_directory', return_value=Directory()),
                   mock.patch('callcentre.sources.on_break_emails', return_value=frozenset()),
                   mock.patch('callcentre.sources.active_case_contacts', return_value=Q())]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        users = get_user_model().objects
        self.biba = Agent.objects.create(user=users.create_user('biba'), display_name='Biba', zoom_email='biba@kbc.test', zoom_account='student')
        self.director = users.create_superuser('director', 'director@kbc.test', 'x')
        self.now = timezone.now()

    def case(self, name, key=KEY, purpose='Feedback on the lectures with Gareth and Andrew.'):
        return CaseTicket.objects.create(
            source_type='manual', reason_key=f'manual:{name}@x.test:{key}', learner_email=f'{name}@x.test', learner_name=name.title(),
            learner_phone='+447700900001', coach='Gareth Jones', due_at=self.now + timedelta(days=2),
            source_data={'title': 'Lecture feedback', 'purpose': purpose, 'requested_by': 'director', 'assigned_agent_id': self.biba.pk})

    def called(self, ticket, result='answered', text=None, minutes_ago=30, duration=300):
        call = ZoomPhoneCall.objects.create(
            source_account='student', zoom_account_id='account', history_id=str(uuid.uuid4()), call_id=str(uuid.uuid4()),
            direction='outbound', started_at=self.now - timedelta(minutes=minutes_ago), result=result, duration_seconds=duration)
        match = CallMatch.objects.create(call=call, agent=self.biba, learner_email=ticket.learner_email)
        intent = CallIntent.objects.create(agent=self.biba, learner_email=ticket.learner_email, number=ticket.learner_phone, matched_call=call)
        intent.tickets.add(ticket)
        CaseCall.objects.create(ticket=ticket, match=match)
        if text is not None:
            ZoomPhoneRecording.objects.create(
                source_account='student', zoom_account_id='account', recording_id=str(uuid.uuid4()), call_id=call.call_id,
                call_log_id=call.history_id, started_at=call.started_at, duration_seconds=duration, transcript_status='ready',
                transcript_text=text)
        return call

    def run_ai(self, fake=None):
        fake = fake or FakeAI()
        with mock.patch('callcentre.request_analysis.ask', side_effect=fake):
            result = analysis.run()
        return fake, result

    @override_settings(**AI_ON)
    def test_each_learner_s_calls_fill_in_the_form_and_the_list_is_analysed(self):
        daniel, mia, nobody = self.case('daniel'), self.case('mia'), self.case('nobody')
        self.called(daniel, text=DANIEL)
        self.called(mia, text='Hi Mia, this is Biba from Kent Business College. The LMS still does not let me log in.')
        self.called(mia, result='no_answer', minutes_ago=60)
        self.called(nobody, result='answered', text='Please leave a message after the tone.', duration=20)   # a voicemail greeting
        fake = FakeAI({'log in': reading(sentiment='negative', satisfaction=2, follow_up=True, follow_up_reason='LMS login fails.',
                                         people=[], answers=[{**reading()['answers'][0], 'answered': False}] + reading()['answers'][1:])})
        fake, result = self.run_ai(fake)
        self.assertEqual(sorted(fake.calls), ['form', 'overall', 'reading', 'reading'])
        self.assertEqual(result, {'read': 2, 'lists': 1, 'analysed': 1})
        self.assertEqual(RequestForm.objects.get(request_key=KEY).questions, QUESTIONS)
        self.assertEqual(set(RequestReading.objects.values_list('ticket_id', flat=True)), {daniel.pk, mia.pk})
        insight = RequestInsight.objects.get(request_key=KEY)
        self.assertEqual(insight.result['findings'][0]['case_ids'], sorted([daniel.pk, mia.pk]))   # 999 is not on the list
        self.assertEqual([person['name'] for person in insight.result['people']], ['Gareth'])     # an invented person dropped
        self.assertEqual(insight.result['follow_ups'], [])
        # Nothing new: nothing is asked again.
        again, result = self.run_ai()
        self.assertEqual((again.calls, result['read'], result['analysed']), ([], 0, 0))

        page = extra_calls.cases(KEY)
        rows = {row['id']: row for row in page['cases']}
        self.assertEqual([call['result'] for call in rows[mia.pk]['call_list']], ['no_answer', 'answered'])
        self.assertEqual(rows[daniel.pk]['call_list'][0]['recordings'][0]['transcript'], 'ready')
        data = page['analysis']
        self.assertEqual(data['form']['questions'], QUESTIONS)
        self.assertEqual(set(data['readings']), {daniel.pk, mia.pk})
        figures = data['figures']
        self.assertEqual((figures['learners'], figures['called'], figures['analysed'], figures['reached']), (3, 3, 2, 2))
        self.assertEqual(figures['satisfaction'], {'average': 3.0, 'count': 2, 'counts': {'1': 0, '2': 1, '3': 0, '4': 1, '5': 0}})
        self.assertEqual(figures['follow_up'], [mia.pk])
        q1, q2, q3 = figures['questions']
        self.assertEqual((q1['answered'], q1['average'], q2['counts'], q3['answers'][0]['answer']), (1, 4.0, {'yes': 2, 'no': 0}, 'Slower slides.'))
        people = {person['name']: person for person in figures['people']}
        self.assertEqual((people['Gareth']['average'], people['Gareth']['sentiments']['mixed'], people['Andrew']['average']), (4.0, 1, 5.0))
        self.assertEqual(figures['problems'][0]['open'], 2)
        self.assertFalse(data['insight']['out_of_date'])
        self.assertEqual(data['waiting'], 0)

    @override_settings(**AI_ON)
    def test_a_new_call_is_read_again_and_a_changed_purpose_makes_a_new_form(self):
        daniel = self.case('daniel')
        self.called(daniel, text=DANIEL)
        self.run_ai()
        self.called(daniel, text='Biba again from Kent Business College. Gareth sent the slides, thank you.', minutes_ago=5)
        self.assertEqual(extra_calls.cases(KEY)['analysis']['waiting'], 1)
        fake, _ = self.run_ai()
        self.assertEqual(fake.calls, ['reading'])   # read again; the analysis waits AUTO_GAP after the last one
        self.assertTrue(extra_calls.cases(KEY)['analysis']['insight']['out_of_date'])
        CaseTicket.objects.filter(pk=daniel.pk).update(source_data={**daniel.source_data, 'purpose': 'Is the LMS fixed for you?'})
        fake, _ = self.run_ai()
        self.assertEqual(fake.calls[:2], ['form', 'reading'])

    @override_settings(**AI_ON)
    def test_a_reading_the_ai_gets_wrong_is_an_error_until_a_director_asks_again(self):
        daniel = self.case('daniel')
        self.called(daniel, text=DANIEL)
        fake, _ = self.run_ai(FakeAI({'Gareth': {'summary': 'not the form'}}))
        self.assertEqual(RequestReading.objects.get(ticket=daniel).state, 'error')
        self.assertEqual(extra_calls.cases(KEY)['analysis']['readings'][daniel.pk]['state'], 'error')
        fake, _ = self.run_ai()
        self.assertEqual(fake.calls, [])   # not retried on its own
        self.assertTrue(analysis.ask_for_analysis(KEY, 'director'))
        self.assertTrue(analysis.analysis_requested())
        self.assertTrue(extra_calls.cases(KEY)['analysis']['requested'])
        fake, _ = self.run_ai()
        self.assertEqual(fake.calls, ['reading', 'overall'])
        self.assertEqual(RequestReading.objects.get(ticket=daniel).state, 'ready')
        self.assertEqual(RequestInsight.objects.get(request_key=KEY).requested_by, 'director')
        self.assertFalse(analysis.analysis_requested())

    def test_without_the_ai_nothing_is_asked_and_the_page_still_lists_every_call(self):
        daniel = self.case('daniel')
        self.called(daniel, text=DANIEL)
        with mock.patch('callcentre.request_analysis.ask') as asked:
            self.assertEqual(analysis.run(), {'skipped': 'AI analysis is off.'})
        asked.assert_not_called()
        page = extra_calls.cases(KEY)
        self.assertEqual(len(page['cases'][0]['call_list']), 1)
        self.assertFalse(page['analysis']['ai_enabled'])
        with self.assertRaisesMessage(ValueError, 'switched off'):
            analysis.ask_for_analysis(KEY, 'director')

    @override_settings(**AI_ON)
    def test_a_director_asks_for_an_analysis_from_the_page(self):
        from .manage_views import call_request_lists
        self.called(self.case('daniel'), text=DANIEL)

        def post(user, data):
            request = RequestFactory().post('/', json.dumps(data), content_type='application/json')
            request.user, request._dont_enforce_csrf_checks = user, True
            with mock.patch('callcentre.views.refused', return_value=None):
                response = call_request_lists(request)
            return response.status_code, json.loads(response.content)
        self.assertEqual(post(self.director, {'action': 'analyse', 'key': KEY}), (200, {'requested': True}))
        self.assertEqual(post(self.biba.user, {'action': 'analyse', 'key': KEY})[0], 403)
        self.assertEqual(post(self.director, {'action': 'analyse', 'key': str(uuid.uuid4())})[0], 400)
        self.assertEqual(CycleState.objects.get(name=analysis.ANALYSE_REQUEST).details['keys'], [KEY])

    @override_settings(**AI_ON)
    def test_a_specialist_sees_only_the_tasks_and_learners_on_their_desk_and_can_ask_for_an_analysis(self):
        from .manage_views import my_call_request_lists
        users = get_user_model().objects
        safiyah = Agent.objects.create(user=users.create_user('safiyah'), display_name='Safiyah', zoom_email='s@kbc.test',
                                       zoom_account='student')
        mine = self.case('daniel')
        theirs = self.case('ella')
        CaseTicket.objects.filter(pk=theirs.pk).update(source_data={**theirs.source_data, 'assigned_agent_id': safiyah.pk})
        other_key = str(uuid.uuid4())
        self.case('fred', key=other_key)   # Biba's only

        def call(user, method='get', data=None, query=''):
            factory = RequestFactory()
            request = (factory.get(f'/{query}') if method == 'get'
                       else factory.post('/', json.dumps(data), content_type='application/json'))
            request.user, request._dont_enforce_csrf_checks = user, True
            with mock.patch('callcentre.views.refused', return_value=None):
                response = my_call_request_lists(request)
            return response.status_code, json.loads(response.content)
        status, data = call(safiyah.user)
        self.assertEqual((status, [(item['key'], item['total']) for item in data['lists']]), (200, [(KEY, 1)]))
        status, data = call(safiyah.user, query=f'?key={KEY}')
        self.assertEqual([row['id'] for row in data['cases']], [theirs.pk])
        self.assertEqual(call(safiyah.user, query=f'?key={other_key}')[0], 400)   # no learner of theirs on it
        self.assertEqual(call(safiyah.user, 'post', {'action': 'analyse', 'key': other_key})[0], 400)
        self.assertEqual(call(safiyah.user, 'post', {'action': 'analyse', 'key': KEY}), (200, {'requested': True}))
        self.assertEqual(call(safiyah.user, 'post', {'action': 'end', 'key': KEY})[0], 400)
        status, data = call(self.biba.user)
        self.assertEqual(sorted((item['key'], item['total']) for item in data['lists']), sorted([(KEY, 1), (other_key, 1)]))
        self.assertEqual(mine.pk, call(self.biba.user, query=f'?key={KEY}')[1]['cases'][0]['id'])
