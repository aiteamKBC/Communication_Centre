"""Satisfaction on the call: an answered call never leaves the learner's review undone (the feedback is given on the call,
or they declined or asked for another time), and the AI enriches each review from its call's transcript, kept apart
from what the specialist typed. OpenAI is faked; nothing leaves the test.

Run with ``python check_isolated_tests.py callcentre.test_satisfaction_calls`` (in-memory SQLite only).
"""
import json
import unittest
import uuid
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.db import connections
from django.db.models import Q
from django.test import TestCase, override_settings
from django.utils import timezone

from . import satisfaction_calls, satisfaction_insights as insights
from .models import (Agent, CallIntent, CallMatch, CaseCall, CaseTicket, CycleState, SatisfactionCallAI, TicketEvent,
                     ZoomPhoneCall, ZoomPhoneRecording)
from .services import ASK_FOR_FEEDBACK, CASE_FEEDBACK, apply_call_result, create_intent, plan_outcome, save_call
from .test_call_flow import Directory

AI_ON = dict(CALLCENTRE_AI_ENABLED=True, OPENAI_API_KEY='test-key', OPENAI_MODEL='test-model')
# The learner's review on the call: the score, the curriculum and overall; their tutor and coach feedback are the
# call's answers about them (ANSWERS), asked once with any other case about them.
FEEDBACK = {'score': 4, 'curriculum': 'The modules are relevant.', 'curriculum_rating': 4, 'note': 'Happy with the course so far.'}
ANSWERS = {'tutor': {'rating': 5, 'text': 'Gareth explains clearly.'}, 'coach': {'rating': 2, 'text': 'Andrew does not reply.'}}
TRANSCRIPT = ("Hi, it's Alice from Kent Business College, how satisfied are you with your course?\n"
              "I'd say a three really. Gareth is brilliant, he explains everything clearly.\n"
              "But the LMS keeps logging me out and Andrew never replies to my emails.")


def heard(**changes):
    return {
        'areas': {'coach': {'state': 'negative', 'point': 'Andrew does not reply to emails', 'quote': 'Andrew never replies to my emails'},
                  'curriculum': {'state': 'not_discussed', 'point': 'ignored', 'quote': 'ignored'},
                  'tutor': {'state': 'positive', 'point': 'Gareth explains clearly', 'quote': 'he explains everything clearly'},
                  'lms': {'state': 'negative', 'point': 'Keeps logging them out', 'quote': 'the LMS keeps logging me out'},
                  },
        'asked': True, 'score_said': 3, 'score_heard': 3, 'sentiment': 'mixed',
        'praise': [{'theme': 'coach_support', 'point': 'Gareth explains clearly', 'about': 'coach', 'person': 'Gareth',
                    'quote': 'Gareth is brilliant'}],
        'concerns': [{'theme': 'lms_platform', 'point': 'LMS logs them out', 'about': 'college', 'person': '', 'severity': 'medium',
                      'quote': 'the LMS keeps logging me out'},
                     {'theme': 'communication', 'point': 'Andrew does not reply to emails', 'about': 'coach', 'person': 'Andrew',
                      'severity': 'medium', 'quote': 'words never said'}],
        'people': [{'name': 'Gareth', 'role': 'tutor', 'sentiment': 'positive', 'praise': ['Explains clearly'], 'concerns': [],
                    'quote': 'he explains everything clearly'},
                   {'name': 'Andrew', 'role': 'coach', 'sentiment': 'negative', 'praise': [], 'concerns': ['Does not reply'],
                    'quote': 'Andrew never replies to my emails'}],
        'missed': [{'point': 'The LMS keeps logging them out', 'quote': 'the LMS keeps logging me out'}],
        'mismatches': [{'field': 'score', 'detail': '4 typed; the learner said three.'},
                       {'field': 'overall', 'detail': 'Happy typed; the learner raised the LMS and Andrew.'}],
        'actions': [], 'follow_up': True, 'follow_up_reason': 'LMS logouts and no replies from Andrew.',
        'summary': 'Rates the course three: Gareth is great, the LMS and Andrew are problems.', 'confidence': 0.8, **changes}


@unittest.skipUnless(connections['default'].vendor == 'sqlite', 'Run with check_isolated_tests.py (in-memory SQLite only).')
class SatisfactionOnTheCallTests(TestCase):
    databases = {'default', 'login_db'}

    def setUp(self):
        patches = [mock.patch('callcentre.sources.cached_directory', return_value=Directory()),
                   mock.patch('callcentre.sources.on_break_emails', return_value=frozenset()),
                   mock.patch('callcentre.sources.active_case_contacts', return_value=Q())]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.user = get_user_model().objects.create_user('alice')
        self.agent = Agent.objects.create(user=self.user, display_name='Alice', zoom_email='alice@kbc.test', zoom_account='student')
        self.now = timezone.now()
        # Reading the calls started an hour ago: the feedback in these tests is new.
        CycleState.objects.create(name=satisfaction_calls.SINCE, last_success_at=self.now - timedelta(hours=1))

    def case(self, source_type, **fields):
        fields.setdefault('source_data', {'eligible': True})
        ticket = CaseTicket.objects.create(source_type=source_type, reason_key=f'{source_type}:{uuid.uuid4()}', learner_email='ann@x.test',
                                           learner_name='Ann', learner_phone='+447700900001', coach='Gareth Jones', programme='Data',
                                           due_at=self.now + timedelta(days=2), **fields)
        CaseTicket.objects.filter(pk=ticket.pk).update(created_at=self.now - timedelta(hours=1))
        return CaseTicket.objects.get(pk=ticket.pk)

    def call(self, *tickets):
        intent = create_intent(tickets[0].pk, self.agent)
        self.assertEqual({ticket.pk for ticket in tickets}, set(intent.tickets.values_list('pk', flat=True)))
        return intent

    def zoom(self, intent, result='answered', text=TRANSCRIPT, seconds=300):
        call = ZoomPhoneCall.objects.create(
            source_account='student', zoom_account_id='account', history_id=str(uuid.uuid4()), call_id=str(uuid.uuid4()),
            direction='outbound', started_at=timezone.now(), ended_at=timezone.now(), duration_seconds=seconds, result=result)
        match = CallMatch.objects.create(call=call, agent=self.agent, learner_email=intent.learner_email)
        CallIntent.objects.filter(pk=intent.pk).update(matched_call=call)
        for ticket in intent.tickets.all():
            CaseCall.objects.create(ticket=ticket, match=match)
        apply_call_result(match)
        if text:
            ZoomPhoneRecording.objects.create(
                source_account='student', zoom_account_id='account', recording_id=str(uuid.uuid4()), call_id=call.call_id,
                call_log_id=call.history_id, started_at=call.started_at, duration_seconds=seconds, transcript_status='ready',
                transcript_text=text)
        return call

    # The boundary: an answered call never leaves the review undone

    def test_an_answered_call_cannot_skip_the_review_or_reach_it_without_feedback(self):
        epa, review = self.case('epa'), self.case('learner_satisfaction')
        self.call(epa, review)
        for outcome in ('not_discussed', 'reached', 'refused', 'resolve', 'feedback'):
            with self.assertRaisesMessage(ValueError, ASK_FOR_FEEDBACK):
                save_call(epa.pk, self.user, [{'id': epa.pk, 'outcome': 'not_discussed'}, {'id': review.pk, 'outcome': outcome}],
                          note='Talked about the EPA.')
        self.assertEqual(CaseTicket.objects.get(pk=review.pk).status, 'in_progress')   # nothing saved: one call, all or nothing
        self.assertFalse(TicketEvent.objects.filter(kind='call_saved').exists())
        with self.assertRaisesMessage(ValueError, 'Choose a satisfaction score'):
            save_call(epa.pk, self.user, [{'id': epa.pk, 'outcome': 'not_discussed'},
                                          {'id': review.pk, 'outcome': 'feedback', 'feedback': {**FEEDBACK, 'score': 0}}], note='EPA call.')

    def test_the_feedback_given_on_the_call_completes_the_review_with_the_call(self):
        epa, review = self.case('epa'), self.case('learner_satisfaction')
        intent = self.call(epa, review)
        save_call(epa.pk, self.user, [{'id': epa.pk, 'outcome': 'not_discussed'},
                                      {'id': review.pk, 'outcome': 'feedback', 'feedback': FEEDBACK}], note='Talked about the EPA.',
                  answers=ANSWERS)
        review = CaseTicket.objects.get(pk=review.pk)
        self.assertEqual((review.status, review.source_data['feedback']['score'], review.source_data['feedback']['without_call']),
                         ('resolved', 4, True))
        call = self.zoom(intent)
        review.refresh_from_db()
        self.assertEqual(review.source_data['feedback']['call_id'], call.pk)   # attached when Zoom reports the call

    def test_declined_or_another_time_are_recorded_and_not_answered_is_never_blocked(self):
        review = self.case('learner_satisfaction')
        self.call(review)
        with self.assertRaisesMessage(ValueError, 'Say what they said when they declined'):
            save_call(review.pk, self.user, [{'id': review.pk, 'outcome': 'declined'}], note='short')
        save_call(review.pk, self.user, [{'id': review.pk, 'outcome': 'declined'}], note='Does not want to give feedback today.')
        review.refresh_from_db()
        self.assertEqual((review.status, review.source_data['closed_without_feedback']['reason']), ('resolved', 'refused'))
        later = self.case('learner_satisfaction')
        self.call(later)
        callback = (self.now + timedelta(days=7)).replace(hour=10)
        while callback.weekday() >= 5:
            callback += timedelta(days=1)
        save_call(later.pk, self.user, [{'id': later.pk, 'outcome': 'callback'}], note='Busy now: call back next week.', callback_at=callback)
        self.assertEqual(CaseTicket.objects.get(pk=later.pk).status, 'pending_learner')
        missed = self.case('learner_satisfaction')
        self.call(missed)
        save_call(missed.pk, self.user, [{'id': missed.pk, 'outcome': 'no_answer'}])
        self.assertEqual(CaseTicket.objects.get(pk=missed.pk).status, 'new')

    def test_a_review_is_not_reached_one_case_at_a_time_without_its_feedback(self):
        review = self.case('learner_satisfaction')
        self.call(review)
        for outcome in ('reached', 'refused'):
            with self.assertRaisesMessage(ValueError, 'Complete the feedback form'):
                plan_outcome(review.pk, self.user, outcome, note='Spoke to them.')
        self.assertFalse(plan_outcome(review.pk, self.user, 'no_answer'))

    # Each case's question: asked once per call, recorded on every case that asks it

    def asked(self, ticket):
        return list(TicketEvent.objects.filter(ticket=ticket, kind=CASE_FEEDBACK).values_list('data__subject', 'data__rating', 'data__text'))

    def test_each_subject_is_asked_once_for_every_case_on_the_call_that_asks_it(self):
        lectures = [self.case('attendance') for _ in range(3)]
        meeting, review = self.case('mcm_missed'), self.case('learner_satisfaction')
        self.call(*lectures, meeting, review)
        items = [{'id': c.pk, 'outcome': 'refused'} for c in lectures + [meeting]]   # discussed, nothing agreed
        save_call(lectures[0].pk, self.user, items + [{'id': review.pk, 'outcome': 'feedback', 'feedback': FEEDBACK}],
                  note='Talked about the lectures and the meeting.', answers=ANSWERS)
        for lecture in lectures:
            self.assertEqual(self.asked(lecture), [('tutor', 5, 'Gareth explains clearly.')])
        self.assertEqual(self.asked(meeting), [('coach', 2, 'Andrew does not reply.')])
        # The review's tutor and coach feedback are the same answers, not asked again.
        feedback = CaseTicket.objects.get(pk=review.pk).source_data['feedback']
        self.assertEqual((feedback['tutor'], feedback['tutor_rating'], feedback['coach'], feedback['coach_rating'], feedback['curriculum']),
                         ('Gareth explains clearly.', 5, 'Andrew does not reply.', 2, 'The modules are relevant.'))
        self.assertFalse(self.asked(review))

    def test_a_discussed_case_needs_its_rating_unless_the_learner_would_not_say(self):
        lecture, sign = self.case('attendance'), self.case('signature')
        self.call(lecture, sign)
        items = [{'id': lecture.pk, 'outcome': 'refused'}, {'id': sign.pk, 'outcome': 'refused'}]
        for answers, message in (({}, 'Ask about the tutor'), ({**ANSWERS, 'tutor': {'text': 'Fine.'}}, 'Choose a rating for the tutor'),
                                 ({'tutor': ANSWERS['tutor']}, 'Ask about the coach'),
                                 ({**ANSWERS, 'coach': {'declined': True, 'text': 'No.'}}, 'choose why they would not give feedback')):
            with self.assertRaisesMessage(ValueError, message):
                save_call(lecture.pk, self.user, items, note='Talked about both.', answers=answers)
        self.assertFalse(TicketEvent.objects.filter(kind__in=(CASE_FEEDBACK, 'refused', 'call_saved')).exists())   # nothing saved
        save_call(lecture.pk, self.user, items, note='Talked about both.',
                  answers={**ANSWERS, 'coach': {'declined': True, 'reason': 'refused', 'text': 'Did not want to talk about the coach.'}})
        self.assertEqual(self.asked(sign), [('tutor', 5, 'Gareth explains clearly.'), ('coach', None, 'Did not want to talk about the coach.')])

    def test_complete_and_close_says_what_is_missing_then_closes_the_case(self):
        from .services import CloseBlocked, answer_question, case_blockers, complete_case
        lecture = self.case('attendance')
        with self.assertRaises(CloseBlocked) as refused:
            complete_case(lecture.pk, self.user, option='', note='')
        self.assertEqual([item['field'] for item in refused.exception.missing], ['outcome', 'note', 'question-tutor'])
        self.assertEqual([item['field'] for item in case_blockers(lecture)], ['question-tutor'])
        self.assertEqual(CaseTicket.objects.get(pk=lecture.pk).status, 'new')   # nothing saved
        answer_question(lecture.pk, self.user, 'tutor', {'rating': 4, 'text': 'Sara is clear.'})
        self.assertEqual(case_blockers(lecture), [])
        # A promise that used to wait 7 days for proof closes now: the specialist completed the case.
        complete_case(lecture.pk, self.user, option='catch_up_session', note='Booked onto Thursday catch-up.')
        closed = CaseTicket.objects.get(pk=lecture.pk)
        self.assertEqual((closed.status, closed.resolved_by, closed.resolution_option), ('resolved', 'agent', 'catch_up_session'))
        self.assertTrue(TicketEvent.objects.get(ticket=lecture, kind='resolved').data['completed'])
        self.assertTrue(TicketEvent.objects.filter(ticket=lecture, kind='outcome', data__outcome='reached').exists())

    def test_an_extra_call_about_a_missed_mcm_asks_about_the_coach_as_the_missed_review_does(self):
        from .call_feedback import case_answers as heard
        from .services import CloseBlocked, answer_question, complete_case
        extra = self.case('manual', source_data={'title': 'Cancelled reviews', 'purpose': 'Rebook it.', 'missed': 'mcm'})
        plain = self.case('manual', source_data={'title': 'Check-in', 'purpose': 'Say hello.'})
        with self.assertRaises(CloseBlocked) as refused:
            complete_case(extra.pk, self.user, note='Rebooked for next week.')
        self.assertEqual([item['field'] for item in refused.exception.missing], ['question-coach'])
        with self.assertRaisesMessage(ValueError, 'does not ask about that'):
            answer_question(plain.pk, self.user, 'coach', {'rating': 4, 'text': 'Fine.'})   # an ordinary extra call asks nothing
        answer_question(extra.pk, self.user, 'coach', {'rating': 3, 'text': 'Gareth cancelled twice.'})
        answer, = [item for item in heard() if item['subject'] == 'coach']
        self.assertEqual((answer['rating'], answer['cases'][0]['kind']), (3, 'Missed monthly coaching'))
        complete_case(extra.pk, self.user, note='Rebooked for next week.')
        self.assertEqual(CaseTicket.objects.get(pk=extra.pk).status, 'resolved')

    def test_tomorrows_appointment_asks_about_the_coach_before_it_completes(self):
        from .services import CASE_SUBJECTS, CloseBlocked, answer_question, complete_case
        self.assertEqual(CASE_SUBJECTS['reminder'], ('coach',))
        reminder = self.case('reminder', booking_at=self.now + timedelta(days=1))
        with self.assertRaises(CloseBlocked) as refused:
            complete_case(reminder.pk, self.user, note='Confirmed for tomorrow.')
        self.assertEqual([item['field'] for item in refused.exception.missing], ['question-coach'])
        answer_question(reminder.pk, self.user, 'coach', {'declined': True, 'reason': 'busy'})
        complete_case(reminder.pk, self.user, note='Confirmed for tomorrow.')
        self.assertEqual(CaseTicket.objects.get(pk=reminder.pk).status, 'resolved')

    def test_a_missed_review_does_not_ask_about_the_coach_again_within_a_week_of_their_answer(self):
        from unittest import mock
        from django.utils import timezone
        from . import services
        from .services import answer_question, case_blockers, case_subjects, coach_given
        reminder = self.case('reminder', booking_at=self.now + timedelta(days=1))
        answer_question(reminder.pk, self.user, 'coach', {'declined': True, 'reason': 'busy'})
        missed = self.case('mcm_missed')
        self.assertEqual(case_subjects(missed), ('coach',))   # declined: the missed meeting still asks
        answer_question(reminder.pk, self.user, 'coach', {'rating': 4, 'text': 'Gareth is supportive.'})
        self.assertEqual(case_subjects(missed), ())
        self.assertEqual(coach_given(missed)['rating'], 4)
        self.assertEqual(case_blockers(missed), [])   # nothing left to ask before it can close
        # An extra call about a missed PR is spared too; a missing signature (tutor and coach) is not.
        extra = self.case('manual', source_data={'title': 'Cancelled', 'purpose': 'Rebook it.', 'missed': 'pr'})
        self.assertEqual((case_subjects(extra), case_subjects(self.case('signature'))), ((), ('tutor', 'coach')))
        # More than a week after their answer: asked again.
        later = self.case('pr_missed')
        with mock.patch.object(services.timezone, 'now', return_value=timezone.now() + timedelta(days=8)):
            self.assertEqual(case_subjects(later), ('coach',))
            self.assertEqual([item['field'] for item in case_blockers(later)], ['question-coach'])

    def test_a_coach_answer_given_on_the_missed_review_itself_still_shows_there(self):
        from .services import answer_question, case_subjects
        reminder, missed = self.case('reminder', booking_at=self.now + timedelta(days=1)), self.case('mcm_missed')
        answer_question(reminder.pk, self.user, 'coach', {'rating': 5, 'text': 'Great.'}, case_ids=[missed.pk])
        self.assertEqual(case_subjects(missed), ('coach',))   # answered on it too: its own answer, asked once
        answer_question(missed.pk, self.user, 'coach', {'rating': 4, 'text': 'Changed my mind a little.'})

    def test_a_case_not_talked_about_asks_nothing(self):
        lecture, meeting = self.case('attendance'), self.case('mcm_missed')
        self.call(lecture, meeting)
        save_call(lecture.pk, self.user, [{'id': lecture.pk, 'outcome': 'not_discussed'}, {'id': meeting.pk, 'outcome': 'refused'}],
                  note='Only the coaching meeting.', answers={'coach': {'rating': 3, 'text': 'Helpful but hard to reach.'}})
        self.assertEqual((self.asked(lecture), self.asked(meeting)), ([], [('coach', 3, 'Helpful but hard to reach.')]))
        missed = self.case('attendance')
        self.call(missed)
        save_call(missed.pk, self.user, [{'id': missed.pk, 'outcome': 'no_answer'}])   # not answered: nothing asked
        self.assertFalse(self.asked(missed))

    def test_a_review_alone_rates_the_tutor_and_coach_unless_the_learner_would_not_give_feedback_now(self):
        review = self.case('learner_satisfaction')
        self.call(review)
        item = [{'id': review.pk, 'outcome': 'feedback', 'feedback': FEEDBACK}]
        with self.assertRaisesMessage(ValueError, 'Ask about the tutor'):
            save_call(review.pk, self.user, item, note='Feedback given.')
        with self.assertRaisesMessage(ValueError, 'Write what they said about the curriculum'):
            save_call(review.pk, self.user, [{**item[0], 'feedback': {**FEEDBACK, 'curriculum': ''}}], note='Feedback given.', answers=ANSWERS)
        with self.assertRaisesMessage(ValueError, 'Choose a rating for the tutor'):
            save_call(review.pk, self.user, item, note='Feedback given.', answers={'tutor': {'text': 'Good.'}, 'coach': ANSWERS['coach']})
        with self.assertRaisesMessage(ValueError, 'Choose a rating for the curriculum'):
            save_call(review.pk, self.user, [{**item[0], 'feedback': {**FEEDBACK, 'curriculum_rating': None}}], note='Feedback given.',
                      answers=ANSWERS)
        save_call(review.pk, self.user, item, note='Feedback given.',
                  answers={'tutor': {'rating': 4, 'text': 'Good.'}, 'coach': {'declined': True, 'reason': 'busy'}})
        feedback = CaseTicket.objects.get(pk=review.pk).source_data['feedback']
        self.assertEqual((feedback['tutor'], feedback['tutor_rating'], feedback['coach'], feedback['curriculum_rating'], feedback['note']),
                         ('Good.', 4, 'Busy, no time now', 4, 'Happy with the course so far.'))
        self.assertNotIn('coach_rating', feedback)

    def test_the_answer_saved_in_a_case_goes_on_every_case_asking_it_and_is_not_asked_again(self):
        from .services import answer_question, open_call
        lectures = [self.case('attendance') for _ in range(3)]
        review = self.case('learner_satisfaction')
        self.call(*lectures, review)
        with self.assertRaisesMessage(ValueError, 'does not ask about that'):
            answer_question(lectures[0].pk, self.user, 'coach', ANSWERS['coach'])
        with self.assertRaisesMessage(ValueError, 'Choose a rating for the tutor'):
            answer_question(lectures[0].pk, self.user, 'tutor', {'text': 'Fine.'})
        answer_question(lectures[1].pk, self.user, 'tutor', {'rating': 3, 'text': 'Sessions are rushed.'})
        saved = answer_question(lectures[1].pk, self.user, 'tutor', ANSWERS['tutor'])   # changed: the latest counts
        self.assertEqual(saved['case_ids'], [lecture.pk for lecture in lectures])
        self.assertEqual(open_call(lectures[0], self.agent)['answers'],
                         {'tutor': {'rating': 5, 'text': 'Gareth explains clearly.', 'declined': False, 'reason': ''}})
        # Saving the call: the tutor is not asked again, and the review takes the tutor answer saved in the case.
        items = [{'id': c.pk, 'outcome': 'refused'} for c in lectures] + [{'id': review.pk, 'outcome': 'feedback', 'feedback': FEEDBACK}]
        save_call(lectures[0].pk, self.user, items, note='Talked about the lectures.', answers={'coach': ANSWERS['coach']})
        for lecture in lectures:
            self.assertEqual(self.asked(lecture), [('tutor', 3, 'Sessions are rushed.'), ('tutor', 5, 'Gareth explains clearly.')])
        feedback = CaseTicket.objects.get(pk=review.pk).source_data['feedback']
        self.assertEqual((feedback['tutor'], feedback['tutor_rating'], feedback['coach']), ('Gareth explains clearly.', 5, 'Andrew does not reply.'))

    def test_the_answer_typed_in_the_case_before_the_call_is_saved_once_and_taken_by_the_call(self):
        from .services import answer_question, case_answers, open_call
        lectures = [self.case('attendance') for _ in range(3)]
        other = self.case('attendance')
        CaseTicket.objects.filter(pk=other.pk).update(learner_email='bob@x.test')   # another learner: never written to
        saved = answer_question(lectures[0].pk, self.user, 'tutor', ANSWERS['tutor'],
                                case_ids=[c.pk for c in lectures[1:]] + [other.pk])
        self.assertEqual(saved['case_ids'], [c.pk for c in lectures])
        self.assertEqual(case_answers(lectures[2]), {'tutor': {'rating': 5, 'text': 'Gareth explains clearly.', 'declined': False, 'reason': ''}})
        self.assertFalse(TicketEvent.objects.filter(ticket=other, kind=CASE_FEEDBACK).exists())
        # Counted once on the dashboard, not once per lecture.
        self.assertEqual(insights.dashboard()['call_feedback']['subjects']['tutor']['count'], 1)
        # The call takes it: not asked again, and linked to the call so the AI checks it against the recording.
        intent = self.call(*lectures)
        self.assertEqual(open_call(lectures[0], self.agent)['answers']['tutor']['rating'], 5)
        save_call(lectures[0].pk, self.user, [{'id': c.pk, 'outcome': 'refused'} for c in lectures], note='Talked it through.')
        typed = TicketEvent.objects.filter(kind=CASE_FEEDBACK, data__intent_id=None)
        taken = TicketEvent.objects.filter(kind=CASE_FEEDBACK, data__intent_id=intent.pk)
        self.assertEqual((typed.count(), taken.count()), (3, 3))   # the typed answer stays; the call has it on each case
        self.assertEqual({e.data['group'] for e in taken}, {typed.first().data['group']})
        self.assertEqual(insights.dashboard()['call_feedback']['subjects']['tutor']['count'], 1)

    def test_feedback_they_will_call_back_with_stays_owed_until_they_give_it(self):
        from .services import Conflict, answer_owed, learner_case_id, owed_feedback
        lectures = [self.case('attendance') for _ in range(2)]
        meeting = self.case('mcm_missed')
        self.call(*lectures, meeting)
        save_call(lectures[0].pk, self.user, [{'id': c.pk, 'outcome': 'refused'} for c in lectures + [meeting]], note='Talked it through.',
                  answers={'tutor': {'declined': True, 'reason': 'call_back'}, 'coach': {'declined': True, 'reason': 'busy'}})
        # Only "will call us back" stays owed: busy closes with the cases.
        owed, = owed_feedback('ann@x.test')
        self.assertEqual((owed['subject'], owed['case_ids']), ('tutor', sorted(c.pk for c in lectures)))
        self.assertEqual(self.asked(lectures[0]), [('tutor', None, 'Will call us back to give it')])
        # When they ring, their case opens even with every case closed, and the question is taken there.
        CaseTicket.objects.filter(learner_email='ann@x.test').update(status='resolved')
        self.assertIn(learner_case_id('ann@x.test'), owed['case_ids'])
        with self.assertRaisesMessage(ValueError, 'Choose a rating for the tutor'):
            answer_owed(meeting.pk, self.user, 'tutor', {'text': 'Fine.'})
        saved = answer_owed(meeting.pk, self.user, 'tutor', {'rating': 4, 'text': 'Sara is great, I was ill that week.'})
        self.assertEqual(saved['case_ids'], sorted(c.pk for c in lectures))
        self.assertEqual(owed_feedback('ann@x.test'), [])
        self.assertIsNone(learner_case_id('ann@x.test'))
        with self.assertRaises(Conflict):
            answer_owed(meeting.pk, self.user, 'tutor', {'rating': 5, 'text': 'Again.'})
        # The answer they called back with replaces the decline: one tutor answer, rated 4.
        tutor = insights.dashboard()['call_feedback']['subjects']['tutor']
        self.assertEqual((tutor['count'], tutor['rating'], tutor['declined']), (1, 4.0, 0))

    def test_the_dashboard_counts_each_answer_once_and_rates_the_coach_on_feedback_about_them(self):
        lectures = [self.case('attendance', source_data={'eligible': True, 'module': 'Data modelling'}) for _ in range(2)]
        meeting, review = self.case('mcm_missed'), self.case('learner_satisfaction')
        intent = self.call(*lectures, meeting, review)
        self.zoom(intent, text='')
        items = [{'id': c.pk, 'outcome': 'refused'} for c in lectures + [meeting]]
        save_call(lectures[0].pk, self.user, items + [{'id': review.pk, 'outcome': 'feedback', 'feedback': {**FEEDBACK, 'score': 5}}],
                  note='Talked it all through.', answers=ANSWERS)
        data = insights.dashboard()
        subjects = data['call_feedback']['subjects']
        # Two lectures and the review: one tutor answer. The meeting and the review: one coach answer.
        self.assertEqual((subjects['tutor']['count'], subjects['tutor']['rating'], subjects['coach']['count'], subjects['coach']['rating']),
                         (1, 5.0, 1, 2.0))
        tutor = next(item for item in data['call_feedback']['items'] if item['subject'] == 'tutor')
        self.assertEqual(sorted(case['id'] for case in tutor['cases']), sorted(c.pk for c in lectures))
        self.assertEqual(tutor['cases'][0]['module'], 'Data modelling')
        coach, = [p for p in data['coach_profiles'] if p['name'] == 'Gareth Jones']
        # The learner scored their course 5, but rated the coach 2: the coach is judged on the 2.
        self.assertEqual((coach['average'], coach['about_coach']['score'], coach['about_coach']['rated']), (5.0, 2.0, 1))

    def test_the_employer_keeps_its_own_form(self):
        from .learner_satisfaction import clean_form
        self.assertEqual(clean_form('employer_feedback', {'score': 3, 'note': 'Happy with the apprentice.', 'problem': 'None',
                                                          'agreed_action': 'No action needed'})['problem'], 'None')
        with self.assertRaisesMessage(ValueError, 'Write what they said about their tutor'):
            clean_form('learner_satisfaction', {'score': 3, 'note': 'Happy with the apprentice.', 'problem': 'None',
                                                'agreed_action': 'No action needed'})

    # The AI: what the learner said on the call, next to the typed feedback

    def completed(self, text=TRANSCRIPT, result='answered', seconds=300):
        review = self.case('learner_satisfaction')
        intent = self.call(review)
        self.zoom(intent, result, text, seconds)
        save_call(review.pk, self.user, [{'id': review.pk, 'outcome': 'feedback', 'feedback': FEEDBACK}], note='Feedback given.',
                  answers=ANSWERS)
        return review, TicketEvent.objects.get(ticket=review, kind='learner_feedback_completed')

    @override_settings(**AI_ON)
    def test_the_ai_adds_what_was_said_on_the_call_marked_as_its_own(self):
        review, done = self.completed()
        without = self.completed(text='')   # no transcript: nothing to read
        reviews = insights.completed_reviews()
        with mock.patch('callcentre.satisfaction_insights.ask', return_value=heard()) as asked:
            self.assertEqual(satisfaction_calls.enrich(reviews), 1)
            self.assertEqual(satisfaction_calls.enrich(insights.completed_reviews()), 0)   # each once
        payload = asked.call_args.args[1]
        self.assertEqual((payload['form']['score'], payload['coach_on_record'], payload['transcript']), (4, 'Gareth Jones', TRANSCRIPT))
        self.assertNotIn('ann', json.dumps(payload).lower())   # the learner's name and email are not sent
        result = SatisfactionCallAI.objects.get(event=done).result
        self.assertEqual([person['name'] for person in result['people']], ['Gareth', 'Andrew'])
        self.assertEqual({area: value['state'] for area, value in result['areas'].items()},
                         {'coach': 'negative', 'tutor': 'positive', 'lms': 'negative', 'curriculum': 'not_discussed'})
        self.assertEqual(result['areas']['curriculum'], {'state': 'not_discussed', 'point': '', 'quote': ''})
        self.assertEqual(payload['form'], {'score': 4, 'overall': 'Happy with the course so far.', 'tutor': 'Gareth explains clearly.',
                                           'coach': 'Andrew does not reply.', 'curriculum': 'The modules are relevant.', 'curriculum_rating': 4,
                                           'tutor_rating': 5, 'coach_rating': 2})
        self.assertEqual([item['quote'] for item in result['concerns']], ['the LMS keeps logging me out', ''])   # not said: dropped
        # The typed feedback is untouched; the AI's additions are a note of its own on the case.
        self.assertEqual(CaseTicket.objects.get(pk=review.pk).source_data['feedback']['score'], 4)
        note = TicketEvent.objects.get(ticket=review, kind=satisfaction_calls.NOTE)
        self.assertEqual((note.actor, note.data['score_said'], note.data['missed']), (satisfaction_calls.ACTOR, 3, ['The LMS keeps logging them out']))
        # The dashboard: the call's points counted with the typed ones, its checks, and the call in the analyses.
        rows = {row['id']: row for row in insights.completed_reviews()}
        self.assertEqual(rows[done.pk]['call']['score_said'], 3)
        self.assertIsNone(rows[without[1].pk]['call'])
        data = insights.dashboard()
        self.assertEqual({key: data['quality'][key] for key in ('enriched', 'not_asked', 'mismatched', 'call_follow_up')},
                         {'enriched': 1, 'not_asked': 0, 'mismatched': 1, 'call_follow_up': 1})
        self.assertEqual((data['areas']['coach']['negative'], data['areas']['tutor']['positive'], data['areas']['curriculum']['positive']), (1, 1, 0))
        themes = {row['theme']: row for row in data['themes']}
        self.assertEqual((themes['lms_platform']['concerns'], themes['lms_platform']['from_call']), (1, 1))
        found = insights.readings([done.pk])
        item = next(item for item in insights.synthesis_payload(list(rows.values()), found, insights.score_figures(list(rows.values())), [])['reviews']
                    if item['id'] == done.pk)
        self.assertEqual(item['call']['form_disagrees'][0], 'score: 4 typed; the learner said three.')
        self.assertIn('Andrew does not reply to emails (about Andrew), medium', item['call']['concerns'])

    @override_settings(**AI_ON)
    def test_the_typed_case_answers_are_checked_against_the_call_and_the_ai_adds_what_is_missing(self):
        lectures = [self.case('attendance') for _ in range(2)]
        meeting = self.case('mcm_missed')
        intent = self.call(*lectures, meeting)
        self.zoom(intent)
        save_call(lectures[0].pk, self.user, [{'id': c.pk, 'outcome': 'refused'} for c in lectures + [meeting]],
                  note='Talked it through.', answers=ANSWERS)
        reading = {'subjects': {
            'tutor': {'asked': True, 'state': 'positive', 'rating_said': None, 'point': 'Gareth explains everything clearly',
                      'missed': [], 'mismatch': ''},
            'coach': {'asked': True, 'state': 'negative', 'rating_said': None, 'point': 'Andrew never replies to emails',
                      'missed': [{'point': 'Has emailed Andrew several times', 'quote': 'words never said'},
                                 {'point': 'Also unhappy about LMS logouts', 'quote': 'the LMS keeps logging me out'}],
                      'mismatch': ''}},
            'summary': 'Happy with Gareth; Andrew does not reply.', 'confidence': 0.7}
        with mock.patch('callcentre.satisfaction_insights.ask', return_value=reading) as asked:
            self.assertEqual(satisfaction_calls.enrich_cases(), 1)
            self.assertEqual(satisfaction_calls.enrich_cases(), 0)   # once per call, until the answers or transcript change
        payload = asked.call_args.args[1]
        self.assertEqual({subject: (value['typed_rating'], value['typed']) for subject, value in payload['asked'].items()},
                         {'tutor': (5, 'Gareth explains clearly.'), 'coach': (2, 'Andrew does not reply.')})
        self.assertNotIn('ann', json.dumps(payload).lower())
        # The typed answers stay as typed; the AI's check is a note of its own on each case the answers are on.
        notes = TicketEvent.objects.filter(kind=satisfaction_calls.CASE_NOTE)
        self.assertEqual(sorted(notes.values_list('ticket_id', flat=True)), sorted(c.pk for c in lectures + [meeting]))
        self.assertEqual(notes.first().actor, satisfaction_calls.ACTOR)
        # The dashboard shows the typed rating with the AI's check beside it; a quote not said on the call is dropped.
        items = {item['subject']: item for item in insights.dashboard()['call_feedback']['items']}
        self.assertEqual((items['coach']['rating'], items['coach']['ai']['state']), (2, 'negative'))
        self.assertEqual(items['coach']['ai']['missed'], ['Has emailed Andrew several times', 'Also unhappy about LMS logouts'])
        row = SatisfactionCallAI.objects.get(event_id=min(TicketEvent.objects.filter(kind=CASE_FEEDBACK).values_list('pk', flat=True)))
        self.assertEqual([item['quote'] for item in row.result['subjects']['coach']['missed']], ['', 'the LMS keeps logging me out'])

    @override_settings(**AI_ON)
    def test_only_feedback_completed_since_reading_started_is_read(self):
        _, old = self.completed()
        CycleState.objects.get_or_create(name=satisfaction_calls.BACKFILL)   # the one backfill already done
        CycleState.objects.filter(name=satisfaction_calls.SINCE).update(last_success_at=timezone.now())
        _, new = self.completed()
        with mock.patch('callcentre.satisfaction_insights.ask', return_value=heard()) as asked:
            self.assertEqual(satisfaction_calls.enrich(insights.completed_reviews(), retry_failed=True), 1)
        self.assertEqual(asked.call_count, 1)
        self.assertEqual(list(SatisfactionCallAI.objects.values_list('event_id', flat=True)), [new.pk])

    @override_settings(**AI_ON)
    def test_older_feedback_is_read_back_once_and_never_again(self):
        CycleState.objects.filter(name__in=(satisfaction_calls.SINCE, satisfaction_calls.BACKFILL)).delete()
        _, old = self.completed()
        CycleState.objects.filter(name=satisfaction_calls.SINCE).delete()   # as if reading had started after it
        with mock.patch('callcentre.satisfaction_insights.ask', return_value=heard()) as asked:
            self.assertEqual(satisfaction_calls.enrich(insights.completed_reviews()), 1)   # the backfill reads it
            self.assertEqual(satisfaction_calls.enrich(insights.completed_reviews()), 0)   # and never again
            self.assertEqual(satisfaction_calls.enrich(insights.completed_reviews()), 0)
        self.assertEqual(asked.call_count, 1)
        self.assertEqual(list(SatisfactionCallAI.objects.values_list('event_id', flat=True)), [old.pk])
        # The backfill is done once: a start set later is kept, not moved back again.
        later = timezone.now()
        CycleState.objects.filter(name=satisfaction_calls.SINCE).update(last_success_at=later)
        self.assertEqual(satisfaction_calls.since(), later)
        self.assertEqual(CycleState.objects.filter(name=satisfaction_calls.BACKFILL).count(), 1)

    def test_the_first_run_after_the_backfill_starts_from_now(self):
        CycleState.objects.get_or_create(name=satisfaction_calls.BACKFILL)
        CycleState.objects.filter(name=satisfaction_calls.SINCE).delete()
        before = timezone.now()
        self.assertGreaterEqual(satisfaction_calls.since(), before)
        self.assertEqual(satisfaction_calls.since(before + timedelta(days=9)), satisfaction_calls.since())   # set once

    @override_settings(**AI_ON)
    def test_the_ai_is_told_what_else_the_call_was_about(self):
        epa, lecture, review = self.case('epa'), self.case('attendance'), self.case('learner_satisfaction')
        intent = self.call(epa, lecture, review)
        self.zoom(intent)
        save_call(epa.pk, self.user, [{'id': epa.pk, 'outcome': 'not_discussed'}, {'id': lecture.pk, 'outcome': 'not_discussed'},
                                      {'id': review.pk, 'outcome': 'feedback', 'feedback': FEEDBACK}], note='Talked about the EPA.',
                  answers=ANSWERS)
        with mock.patch('callcentre.satisfaction_insights.ask', return_value=heard()) as asked:
            satisfaction_calls.enrich(insights.completed_reviews())
        self.assertEqual(asked.call_args.args[1]['call_about'],
                         [satisfaction_calls.CASE_TOPICS['epa'], satisfaction_calls.CASE_TOPICS['attendance']])

    @override_settings(**AI_ON)
    def test_the_analysis_is_out_of_date_once_a_call_is_read(self):
        _, done = self.completed()
        before = insights.fingerprint(insights.completed_reviews())
        with mock.patch('callcentre.satisfaction_insights.ask', return_value=heard()):
            satisfaction_calls.enrich(insights.completed_reviews())
        self.assertNotEqual(insights.fingerprint(insights.completed_reviews()), before)

    @override_settings(**AI_ON)
    def test_a_reading_the_ai_gets_wrong_is_kept_as_an_error_until_a_director_asks_again(self):
        _, done = self.completed()
        with mock.patch('callcentre.satisfaction_insights.ask', return_value={'summary': 'not the form'}):
            self.assertEqual(satisfaction_calls.enrich(insights.completed_reviews()), 0)
        with mock.patch('callcentre.satisfaction_insights.ask', return_value=heard()) as asked:
            satisfaction_calls.enrich(insights.completed_reviews())
            asked.assert_not_called()
            self.assertEqual(satisfaction_calls.enrich(insights.completed_reviews(), retry_failed=True), 1)
        self.assertEqual(SatisfactionCallAI.objects.get(event=done).state, 'ready')

    @override_settings(**AI_ON)
    def test_a_voicemail_greeting_or_an_unanswered_call_is_not_read(self):
        self.completed(text='Please leave a message after the tone.', seconds=25)
        self.completed(result='no_answer')
        with mock.patch('callcentre.satisfaction_insights.ask') as asked:
            self.assertEqual(satisfaction_calls.enrich(insights.completed_reviews()), 0)
        asked.assert_not_called()

    def test_validation_keeps_only_what_fits(self):
        checked = satisfaction_calls.validate(heard(score_said=3.0), TRANSCRIPT)
        self.assertEqual(checked['score_said'], 3)
        self.assertEqual(checked['people'][1]['quote'], 'Andrew never replies to my emails')
        for bad in (heard(sentiment='happy'), heard(score_heard=7), heard(areas={'coach': heard()['areas']['coach']}),
                    heard(areas={**heard()['areas'], 'lms': {'state': 'great', 'point': '', 'quote': ''}}), {**heard(), 'extra': 1}, heard(asked='yes')):
            with self.assertRaises(ValueError):
                satisfaction_calls.validate(bad, TRANSCRIPT)
        # One malformed entry (a mismatch, a point, a person) is left out; the rest of the reading stands.
        base = heard()
        kept = satisfaction_calls.validate(heard(
            mismatches=[{'field': 'name', 'detail': 'x'}, {'field': 'score', 'detail': 'Typed 5, sounded unhappy.'}],
            praise=[{**base['praise'][0], 'theme': 'made_up'}, *base['praise']],
            people=[{**base['people'][0], 'sentiment': 'thrilled'}, *base['people']]), TRANSCRIPT)
        self.assertEqual([item['field'] for item in kept['mismatches']], ['score'])
        self.assertEqual((len(kept['praise']), len(kept['people'])), (len(base['praise']), len(base['people'])))
        many = satisfaction_calls.validate(heard(missed=[{'point': f'Point {i}', 'quote': ''} for i in range(12)]), TRANSCRIPT)
        self.assertEqual(len(many['missed']), 8)   # too many: cut, not refused
