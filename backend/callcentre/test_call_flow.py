"""The call flow end to end on a real (in-memory) database: Zoom's call result, the outcome a specialist
records, the follow-up date and where the learner sits in the list.

Run with ``python check_isolated_tests.py callcentre.test_call_flow``. Skipped anywhere else, so a plain
``manage.py test`` never builds these tables on a configured server.
"""
import json
import unittest
import uuid
from datetime import datetime, time, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connections, transaction
from django.db.models import ProtectedError, Q
from django.test import TestCase
from django.utils import timezone

from .allocation import owners
from .models import Agent, Allocation, CallIntent, CallMatch, CaseCall, CaseTicket, Setting, ZoomPhoneCall, ZoomSyncState
from .recall import MAX_RECALLS, states as recall_states
from .rules import FAILED_RESULTS, LONDON, add_workdays, missed_call, promise_deadline
from .services import (Conflict, agent_for, allocated_owner, apply_call_result, apply_stale_outcomes, can_work, claim,
                       create_intent, event, open_call, plan_outcome, record_outcome, save_call)
from .zoom_phone import normalize_call
from .learner_satisfaction import held_feedback

# The learner review's form (score; tutor, coach, curriculum and overall), and the answers to a call's questions.
LEARNER_FORM = {'score': 5, 'tutor': 'Clear sessions.', 'coach': 'Very supportive.', 'curriculum': 'Relevant modules.',
                'note': 'Very happy with the course so far.', 'tutor_rating': 5, 'coach_rating': 4, 'curriculum_rating': 4}
ANSWERS = {subject: {'rating': 4, 'text': f'Happy with the {subject}.'} for subject in ('tutor', 'coach', 'lms')}
from .views import rank, with_followup_agent, with_last_call

# Without routers these tests write to 'default'; in production the call-centre tables are on login_db, the alias
# save_call's transaction uses. This is save_call in a transaction on the database the tests write to.
one_transaction = transaction.atomic(using='default')(save_call.__wrapped__)


@unittest.skipUnless(connections['default'].vendor == 'sqlite', 'Run with check_isolated_tests.py (in-memory SQLite only).')
class CallFlowTests(TestCase):
    databases = {'default', 'login_db'}

    def setUp(self):
        patches = [mock.patch('callcentre.services.allocated_owner', return_value=None),
                   mock.patch('callcentre.sources.on_break_emails', return_value=frozenset()),
                   mock.patch('callcentre.sources.active_case_contacts', return_value=Q())]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.user = get_user_model().objects.create_user('alice')
        self.agent = Agent.objects.create(user=self.user, display_name='Alice', zoom_email='alice@kbc.test', zoom_account='student')
        self.now = timezone.now()

    def case(self, name, source_type='epa', **fields):
        ticket = CaseTicket.objects.create(
            source_type=source_type, reason_key=f'{source_type}:{name}', learner_email=f'{name}@x.test',
            learner_name=name.title(), learner_phone=f'+4477009000{len(name):02d}', due_at=self.now + timedelta(days=2),
            **fields)
        CaseTicket.objects.filter(pk=ticket.pk).update(created_at=self.now - timedelta(hours=1))
        return CaseTicket.objects.get(pk=ticket.pk)

    def zoom(self, ticket, result, minutes_ago=5):
        """A call Zoom reports for this case, matched to Alice, with its result applied as the sync does."""
        call = ZoomPhoneCall.objects.create(
            source_account='student', zoom_account_id='account', history_id=str(uuid.uuid4()), direction='outbound',
            started_at=self.now - timedelta(minutes=minutes_ago), ended_at=self.now - timedelta(minutes=minutes_ago - 1),
            result=result)
        match = CallMatch.objects.create(call=call, agent=self.agent, learner_email=ticket.learner_email)
        intent = CallIntent.objects.create(agent=self.agent, learner_email=ticket.learner_email,
                                          number=ticket.learner_phone, matched_call=call)
        intent.tickets.add(ticket)
        CaseCall.objects.create(ticket=ticket, match=match)
        apply_call_result(match)
        return call

    def listed(self):
        """The Engagement Centre's list, in the order the overview sends it."""
        tickets = list(with_last_call(CaseTicket.objects.open()))
        tickets.sort(key=lambda ticket: rank(ticket, timezone.now()), reverse=True)
        return [ticket.learner_name for ticket in tickets]

    def fresh(self, ticket):
        return with_last_call(CaseTicket.objects.filter(pk=ticket.pk)).get()

    def morning(self, workdays=1):
        return datetime.combine(add_workdays(timezone.now(), workdays).date(), time(9), tzinfo=LONDON)

    def test_missing_signature_call_intent_targets_the_requested_contact_role(self):
        for role, expected_email, expected_phone in (
                ('employer', 'manager@example.org', '+447700900999'),
                ('learner', 'signaturelearner@x.test', '+447700900016')):
            with self.subTest(role=role):
                ticket = self.case('signature' + role, source_type='signature',
                                   manager_email='manager@example.org', manager_name='Employer',
                                   overdue_since=self.now.date(),
                                   source_data={'employer_signature_missing': True, 'learner_signature_missing': True})
                with mock.patch('callcentre.employer_check.manager_phone', return_value='+447700900999'):
                    intent = create_intent(ticket.pk, self.agent, contact_role=role)
                self.assertEqual(intent.learner_email, expected_email)
                self.assertEqual(intent.number, expected_phone if role == 'employer' else ticket.learner_phone)
                self.assertEqual(list(intent.tickets.values_list('pk', flat=True)), [ticket.pk])

    def test_missing_employer_phone_never_falls_back_to_the_learner_phone(self):
        ticket = self.case('missingphone', source_type='signature', manager_email='manager@example.org',
                           overdue_since=self.now.date(), source_data={'employer_signature_missing': True})
        with mock.patch('callcentre.employer_check.manager_phone', return_value=''):
            with self.assertRaises(ValueError):
                create_intent(ticket.pk, self.agent, contact_role='employer')
        self.assertFalse(CallIntent.objects.filter(tickets=ticket).exists())

    # Not answered

    def test_zoom_reporting_an_unanswered_call_does_not_move_the_case(self):
        ann = self.case('ann', status='in_progress')
        self.zoom(ann, 'no_answer')
        ann = self.fresh(ann)
        # Counted and flagged, but only the specialist's saved outcome moves the case on.
        self.assertEqual((ann.status, ann.attempts, ann.next_followup_at), ('in_progress', 1, None))
        self.assertTrue(missed_call(ann))

    def test_an_unanswered_learner_waits_for_the_next_working_day_then_comes_back_at_the_bottom(self):
        ann = self.case('ann', risk='red', overdue_since=self.now.date() - timedelta(days=30))
        self.case('ben')
        self.case('cat')
        record_outcome(ann.pk, self.user, self.zoom(ann, 'no_answer').pk, 'no_answer')
        ann = self.fresh(ann)
        self.assertEqual((ann.status, ann.attempts, ann.next_followup_at), ('new', 1, self.morning()))
        self.assertTrue(missed_call(ann))
        with self.assertRaisesMessage(Conflict, 'The next follow-up is not due yet.'):
            create_intent(ann.pk, self.agent)
        # Red risk and 30 days overdue would put Ann first; the missed call puts her last.
        self.assertEqual(self.listed()[-1], 'Ann')

    def test_each_unanswered_call_is_counted_once(self):
        ann = self.case('ann')
        for minutes, result in ((30, 'no_answer'), (20, 'busy'), (10, 'voicemail')):
            call = self.zoom(ann, result, minutes)
        apply_call_result(CallMatch.objects.get(call=call))   # a re-sync of the same call
        self.assertEqual(self.fresh(ann).attempts, 3)

    def test_an_answered_call_after_missed_ones_takes_the_learner_off_the_bottom(self):
        ann = self.case('ann')
        self.case('ben')
        self.zoom(ann, 'no_answer', 30)
        record_outcome(ann.pk, self.user, self.zoom(ann, 'answered', 10).pk, 'reached', 'epa_step')
        ann = self.fresh(ann)
        self.assertFalse(missed_call(ann))
        self.assertEqual(ann.status, 'pending_verification')

    def test_an_unanswered_satisfaction_review_comes_back_next_working_morning(self):
        ann = self.case('ann', source_type='learner_satisfaction')
        record_outcome(ann.pk, self.user, self.zoom(ann, 'no_answer').pk, 'no_answer')
        self.assertEqual(self.fresh(ann).next_followup_at, self.morning())

    def test_no_answer_saved_before_zoom_reports_the_call_is_applied_at_once_and_the_call_attached_when_it_does(self):
        ann = self.case('ann')
        intent = CallIntent.objects.create(agent=self.agent, learner_email=ann.learner_email, number=ann.learner_phone)
        intent.tickets.add(ann)
        self.assertFalse(plan_outcome(ann.pk, self.user, 'no_answer'))   # no call attached yet
        self.assertEqual((self.fresh(ann).status, self.fresh(ann).next_followup_at), ('new', self.morning()))
        call = ZoomPhoneCall.objects.create(
            source_account='student', zoom_account_id='account', history_id=str(uuid.uuid4()), direction='outbound',
            started_at=self.now - timedelta(minutes=2), ended_at=self.now - timedelta(minutes=1), result='no_answer')
        match = CallMatch.objects.create(call=call, agent=self.agent, learner_email=ann.learner_email)
        CallIntent.objects.filter(pk=intent.pk).update(matched_call=call)
        CaseCall.objects.create(ticket=ann, match=match)
        apply_call_result(match)
        ann = self.fresh(ann)
        self.assertEqual((ann.status, ann.attempts, ann.next_followup_at), ('new', 1, self.morning()))
        self.assertEqual(CaseCall.objects.get(ticket=ann).outcome, 'no_answer')
        self.assertFalse(ann.events.filter(kind='outcome_call_mismatch').exists())
        self.assertEqual(ann.events.filter(kind='outcome').count(), 1)

    # Recall: calling again now a case held after an unanswered call

    def unanswered(self, ticket, recall=False):
        """Press Call (or Recall) for the case, then save No answer; the press is aged past the double-click window."""
        intent = create_intent(ticket.pk, self.agent, recall=recall)
        CallIntent.objects.filter(pk=intent.pk).update(created_at=timezone.now() - timedelta(minutes=2))
        plan_outcome(ticket.pk, self.user, 'no_answer')
        return CaseTicket.objects.get(pk=ticket.pk)

    def test_a_case_held_after_no_answer_can_be_recalled_three_times_then_waits_for_its_follow_up(self):
        ann = self.unanswered(self.case('ann'))
        self.assertGreater(ann.next_followup_at, timezone.now())
        self.assertEqual(recall_states([ann], timezone.now()), {ann.pk: {'used': 0, 'max': MAX_RECALLS}})
        # Call stays refused: only Recall calls a held case, so it never comes back by accident.
        with self.assertRaisesMessage(Conflict, 'not due yet'):
            create_intent(ann.pk, self.agent)
        for tries in range(1, MAX_RECALLS + 1):
            ann = self.unanswered(ann, recall=True)
            self.assertEqual(recall_states([ann], timezone.now())[ann.pk]['used'], tries)
        self.assertEqual((ann.status, ann.next_followup_at), ('new', self.morning()))
        with self.assertRaisesMessage(Conflict, f'Recalled {MAX_RECALLS} times'):
            create_intent(ann.pk, self.agent, recall=True)

    def test_a_double_click_on_recall_is_one_try(self):
        ann = self.unanswered(self.case('ann'))
        first = create_intent(ann.pk, self.agent, recall=True)
        self.assertEqual(create_intent(ann.pk, self.agent, recall=True), first)
        ann.refresh_from_db()
        self.assertEqual(recall_states([ann], timezone.now())[ann.pk]['used'], 1)

    def test_only_a_case_held_after_no_answer_can_be_recalled(self):
        ben = self.case('ben')
        create_intent(ben.pk, self.agent)
        CallIntent.objects.update(created_at=timezone.now() - timedelta(minutes=2))
        plan_outcome(ben.pk, self.user, 'callback', note='Rings back after work', callback_at=self.morning(2))
        ben.refresh_from_db()
        self.assertEqual(recall_states([ben], timezone.now()), {})
        with self.assertRaisesMessage(Conflict, 'Only a case waiting after an unanswered call'):
            create_intent(ben.pk, self.agent, recall=True)
        # A case that is due is simply called: recall changes nothing and counts no try.
        cat = self.case('cat')
        create_intent(cat.pk, self.agent, recall=True)
        cat.refresh_from_db()
        self.assertEqual(recall_states([cat], timezone.now()), {})

    def test_an_ordinary_call_once_the_case_is_due_starts_a_fresh_count(self):
        ann = self.unanswered(self.case('ann'))
        ann = self.unanswered(ann, recall=True)
        CaseTicket.objects.filter(pk=ann.pk).update(next_followup_at=timezone.now() - timedelta(minutes=1))
        ann = self.unanswered(CaseTicket.objects.get(pk=ann.pk))
        self.assertEqual(recall_states([ann], timezone.now())[ann.pk]['used'], 0)

    def test_a_recall_covers_the_persons_other_cases_held_after_the_same_call(self):
        first, second = self.learner_with('epa', 'manual')
        CallIntent.objects.update(created_at=timezone.now() - timedelta(minutes=2))
        save_call(first.pk, self.user, [{'id': first.pk, 'outcome': 'no_answer'}, {'id': second.pk, 'outcome': 'no_answer'}])
        recalled = create_intent(first.pk, self.agent, recall=True)
        self.assertEqual(set(recalled.tickets.values_list('pk', flat=True)), {first.pk, second.pk})
        held = CaseTicket.objects.filter(pk__in=[first.pk, second.pk])
        self.assertEqual({state['used'] for state in recall_states(held, timezone.now()).values()}, {1})

    # Which call an outcome belongs to: the specialist never picks it

    def press(self, ticket, minutes_ago=0):
        """Alice presses Call for this case ``minutes_ago``."""
        intent = CallIntent.objects.create(agent=self.agent, learner_email=ticket.learner_email, number=ticket.learner_phone)
        intent.tickets.add(ticket)
        CallIntent.objects.filter(pk=intent.pk).update(created_at=self.now - timedelta(minutes=minutes_ago))
        return CallIntent.objects.get(pk=intent.pk)

    def report(self, ticket, intent, result, minutes_ago=1):
        """Zoom reports the call made from this press."""
        call = ZoomPhoneCall.objects.create(
            source_account='student', zoom_account_id='account', history_id=str(uuid.uuid4()), direction='outbound',
            started_at=self.now - timedelta(minutes=minutes_ago + 1), ended_at=self.now - timedelta(minutes=minutes_ago), result=result)
        match = CallMatch.objects.create(call=call, agent=self.agent, learner_email=ticket.learner_email)
        CallIntent.objects.filter(pk=intent.pk).update(matched_call=call)
        CaseCall.objects.create(ticket=ticket, match=match)
        apply_call_result(match)
        return call

    def outcome_calls(self, ticket):
        return list(CaseCall.objects.filter(ticket=ticket).order_by('match__call__started_at').values_list('outcome', flat=True))

    def test_the_outcome_of_a_call_back_never_lands_on_the_first_call(self):
        ann = self.case('ann')
        first = self.press(ann, 60)
        self.report(ann, first, 'answered', 55)
        self.assertTrue(plan_outcome(ann.pk, self.user, 'callback', callback_at=add_workdays(self.now, 1)))
        CaseTicket.objects.filter(pk=ann.pk).update(next_followup_at=None)
        # The call-back: Zoom has not reported it yet. The case moves on now, and the outcome waits for that call
        # instead of taking the first one.
        second = self.press(ann, 2)
        self.assertFalse(plan_outcome(ann.pk, self.user, 'reached', 'epa_step'))
        self.assertEqual(self.fresh(ann).status, 'pending_verification')
        self.assertEqual(self.outcome_calls(ann), ['callback'])
        self.report(ann, second, 'answered')
        self.assertEqual(self.outcome_calls(ann), ['callback', 'reached'])

    def test_an_outcome_is_saved_without_a_call_when_there_is_none(self):
        ann = self.case('ann')
        self.assertFalse(plan_outcome(ann.pk, self.user, 'no_answer'))   # no Call press at all (dialled outside the system)
        ann = self.fresh(ann)
        self.assertEqual((ann.status, ann.next_followup_at), ('new', self.morning()))
        saved = ann.events.get(kind='outcome')
        self.assertIsNone(saved.call_id)
        self.assertTrue(saved.data['without_call'])

    def test_an_outcome_is_saved_without_the_call_when_zoom_never_reported_it(self):
        ann = self.case('ann')
        self.press(ann, 45)
        self.assertFalse(plan_outcome(ann.pk, self.user, 'callback', callback_at=add_workdays(self.now, 1)))
        self.assertEqual(self.fresh(ann).status, 'pending_learner')

    def test_zoom_contradicting_the_outcome_never_refuses_it_but_flags_it(self):
        # Zoom has already reported the call as cut off (under 10 seconds): Reached is saved and flagged.
        ann = self.case('ann')
        intent = self.press(ann, 10)
        call = self.report(ann, intent, 'cut_off', 5)
        self.assertTrue(plan_outcome(ann.pk, self.user, 'reached', 'epa_step'))
        self.assertEqual((self.fresh(ann).status, self.outcome_calls(ann)), ('pending_verification', ['reached']))
        flag = ann.events.get(kind='outcome_call_mismatch')
        self.assertEqual((flag.data, flag.call_id), ({'outcome': 'reached', 'result': 'cut_off'}, call.pk))
        # Zoom reports it after the save: the call is attached, then flagged the same way.
        ben = self.case('ben')
        intent = self.press(ben, 2)
        plan_outcome(ben.pk, self.user, 'callback', callback_at=add_workdays(self.now, 1))
        self.assertFalse(ben.events.filter(kind='outcome_call_mismatch').exists())
        self.report(ben, intent, 'no_answer')
        self.assertEqual((self.fresh(ben).status, self.outcome_calls(ben)), ('pending_learner', ['callback']))
        self.assertEqual(ben.events.get(kind='outcome_call_mismatch').data, {'outcome': 'callback', 'result': 'no_answer'})
        self.assertEqual(ben.events.filter(kind='outcome_call_linked').count(), 1)
        # An older call Zoom reported answered, with Reached saved on it, later recorded as cut off: flagged then.
        cat = self.case('cat')
        intent = self.press(cat, 10)
        call = self.report(cat, intent, 'answered', 5)
        plan_outcome(cat.pk, self.user, 'reached', 'epa_step')
        self.assertFalse(cat.events.filter(kind='outcome_call_mismatch').exists())
        ZoomPhoneCall.objects.filter(pk=call.pk).update(result='cut_off')
        apply_call_result(CallMatch.objects.get(call=call))
        self.assertEqual(cat.events.get(kind='outcome_call_mismatch').data, {'outcome': 'reached', 'result': 'cut_off'})
        self.assertEqual(self.fresh(cat).attempts, 1)

    def test_no_answer_on_a_call_zoom_reports_answered_is_not_flagged(self):
        # A voicemail picked up and the specialist left a message for 42 seconds: Zoom says answered; No answer is right.
        ann = self.case('ann')
        intent = self.press(ann, 10)
        self.report(ann, intent, 'answered', 5)
        self.assertTrue(plan_outcome(ann.pk, self.user, 'no_answer', note='Left voicemail.'))
        self.assertEqual((self.fresh(ann).status, self.outcome_calls(ann)), ('new', ['no_answer']))
        self.assertFalse(ann.events.filter(kind='outcome_call_mismatch').exists())

    def test_a_call_with_an_outcome_is_not_given_another_one(self):
        ann = self.case('ann')
        intent = self.press(ann, 30)
        self.report(ann, intent, 'answered', 25)
        plan_outcome(ann.pk, self.user, 'callback', callback_at=add_workdays(self.now, 1))
        plan_outcome(ann.pk, self.user, 'reached', 'epa_step')
        self.assertEqual(self.outcome_calls(ann), ['callback'])
        self.assertEqual(self.fresh(ann).status, 'pending_verification')

    def test_an_outcome_held_before_this_release_is_applied_without_the_call_when_zoom_is_too_late(self):
        ann = self.case('ann')
        intent = self.press(ann, 5)
        event(ann, 'outcome_pending', {'intent_id': intent.pk, 'outcome': 'reached', 'option': 'epa_step', 'note': '',
                                       'callback_at': None}, self.agent)   # held the old way
        self.assertEqual(apply_stale_outcomes(), 0)   # Zoom may still report it
        self.assertEqual(self.fresh(ann).status, 'new')
        CallIntent.objects.filter(pk=intent.pk).update(created_at=self.now - timedelta(minutes=31))
        self.assertEqual(apply_stale_outcomes(), 1)
        self.assertEqual(apply_stale_outcomes(), 0)   # once
        self.assertEqual(self.fresh(ann).status, 'pending_verification')
        # Zoom reports the call after all: it is attached to the outcome, and says whether its result fits.
        self.report(ann, intent, 'voicemail')
        self.assertEqual(self.outcome_calls(ann), ['reached'])
        self.assertEqual(ann.events.get(kind='outcome_call_linked').data['result'], 'voicemail')
        self.assertTrue(ann.events.filter(kind='outcome_call_mismatch').exists())
        self.assertEqual(ann.events.filter(kind='outcome').count(), 1)

    def test_a_short_answered_call_out_is_cut_off_and_not_answered(self):
        row = {'id': 'h1', 'direction': 'outbound', 'start_time': '2026-10-20T10:00:00Z', 'end_time': '2026-10-20T10:00:09Z',
               'call_result': 'answered'}
        self.assertEqual(normalize_call('student', 'account', {**row, 'duration': 9})['result'], 'cut_off')
        self.assertIn('cut_off', FAILED_RESULTS)
        self.assertEqual(normalize_call('student', 'account', {**row, 'duration': 10})['result'], 'answered')
        self.assertEqual(normalize_call('student', 'account', {**row, 'duration': 9})['raw_result'], 'answered')
        self.assertEqual(normalize_call('student', 'account', {**row, 'direction': 'inbound', 'duration': 4})['result'], 'answered')

    def test_a_broken_promise_ranks_with_red_risk_above_everyone_else(self):
        self.case('ben', overdue_since=self.now.date() - timedelta(days=30))
        self.case('ann', promised_at=self.now - timedelta(hours=1))
        self.case('cat', risk='red', overdue_since=self.now.date() - timedelta(days=40))
        # Ann's broken promise beats Ben's 30 days overdue; within the red tier the most overdue comes first.
        self.assertEqual(self.listed(), ['Cat', 'Ann', 'Ben'])

    # Follow-up dates

    def test_the_chosen_follow_up_date_is_kept_for_every_outcome(self):
        chosen = add_workdays(self.now, 3).replace(microsecond=0)
        for outcome, result, option, note in (('reached', 'answered', 'epa_step', ''),
                                              ('callback', 'answered', '', ''),
                                              ('wrong_number', 'answered', '', 'Number belongs to someone else'),
                                              ('refused', 'answered', '', 'Asked us not to call this week'),
                                              ('no_answer', 'no_answer', '', '')):
            with self.subTest(outcome):
                ticket = self.case(outcome)
                call = self.zoom(ticket, result)
                record_outcome(ticket.pk, self.user, call.pk, outcome, option, note, chosen)
                ticket.refresh_from_db()
                self.assertEqual(ticket.next_followup_at, chosen)

    def test_without_a_date_each_outcome_has_its_own_follow_up(self):
        reached = self.case('reached')
        record_outcome(reached.pk, self.user, self.zoom(reached, 'answered').pk, 'reached', 'epa_step')
        reached.refresh_from_db()
        self.assertEqual(reached.next_followup_at, promise_deadline('epa', 'epa_step', timezone.now()))
        wrong = self.case('wrong')
        record_outcome(wrong.pk, self.user, self.zoom(wrong, 'answered').pk, 'wrong_number', '', 'Not their number')
        wrong.refresh_from_db()
        self.assertEqual(wrong.next_followup_at, self.morning())
        missed = self.case('missed')
        record_outcome(missed.pk, self.user, self.zoom(missed, 'no_answer').pk, 'no_answer')
        missed.refresh_from_db()
        self.assertEqual(missed.next_followup_at, self.morning())

    def test_the_next_working_morning_skips_weekends_and_bank_holidays(self):
        from .services import next_workday_morning
        # Thursday 24 December 2026: Friday 25 and Monday 28 are bank holidays, so the next call is Tuesday 29.
        self.assertEqual(next_workday_morning(datetime(2026, 12, 24, 15, tzinfo=LONDON)), datetime(2026, 12, 29, 9, tzinfo=LONDON))

    def test_a_follow_up_in_the_past_is_refused(self):
        ann = self.case('ann')
        with self.assertRaisesMessage(ValueError, 'Choose a future follow-up time.'):
            record_outcome(ann.pk, self.user, self.zoom(ann, 'answered').pk, 'refused', '', 'Busy', self.now - timedelta(hours=1))

    def test_a_follow_up_on_a_bank_holiday_is_refused(self):
        ann = self.case('ann')
        with mock.patch('callcentre.services.timezone.now', return_value=datetime(2026, 12, 23, 12, tzinfo=LONDON)):
            with self.assertRaisesMessage(ValueError, 'not called at weekends or on bank holidays'):
                record_outcome(ann.pk, self.user, self.zoom(ann, 'answered').pk, 'callback', '', '',
                               datetime(2026, 12, 25, 10, tzinfo=LONDON))

    def test_a_closing_outcome_closes_the_case_whatever_the_date(self):
        ann = self.case('ann', source_type='manual')
        CaseTicket.objects.filter(pk=ann.pk).update(source_type='pr')
        record_outcome(ann.pk, self.user, self.zoom(ann, 'answered').pk, 'reached', 'book_pr', '', add_workdays(self.now, 5))
        ann.refresh_from_db()
        self.assertEqual((ann.status, ann.next_followup_at), ('resolved', None))

    def test_a_learner_cannot_be_called_before_their_follow_up(self):
        ann = self.case('ann')
        call = self.zoom(ann, 'answered')
        record_outcome(ann.pk, self.user, call.pk, 'callback', '', '', add_workdays(self.now, 3))
        with self.assertRaisesMessage(Conflict, 'The next follow-up is not due yet.'):
            create_intent(ann.pk, self.agent)
        CaseTicket.objects.filter(pk=ann.pk).update(next_followup_at=self.now - timedelta(minutes=1))
        create_intent(ann.pk, self.agent)   # due again: the call can start

    # One call, every case saved together

    def learner_with(self, *source_types):
        """Ann with one case per source type, all on the call started from the first."""
        tickets = [CaseTicket.objects.create(
            source_type=source_type, reason_key=f'{source_type}:ann:{index}', learner_email='ann@x.test', learner_name='Ann',
            learner_phone='+447700900001', due_at=self.now + timedelta(days=2)) for index, source_type in enumerate(source_types)]
        CaseTicket.objects.filter(pk__in=[ticket.pk for ticket in tickets]).update(created_at=self.now - timedelta(hours=1))
        create_intent(tickets[0].pk, self.agent)
        return tickets

    def outcomes(self, ticket):
        return list(ticket.events.filter(kind='outcome').values_list('data__outcome', flat=True))

    def test_an_unanswered_call_is_saved_for_every_case_at_once(self):
        tickets = self.learner_with('epa', 'epa', 'manual')
        items = [{'id': ticket.pk, 'outcome': 'no_answer'} for ticket in tickets]
        self.assertFalse(save_call(tickets[0].pk, self.user, items))   # applied; the call is attached when Zoom reports it
        self.assertEqual([self.outcomes(ticket) for ticket in tickets], [['no_answer']] * 3)

    def test_one_case_failing_saves_none_of_them(self):
        epa, manual = self.learner_with('epa', 'manual')
        # Refused needs a note: the second case fails, so the first one's outcome is rolled back too.
        with self.assertRaisesMessage(ValueError, 'Say what the learner said.'):
            one_transaction(epa.pk, self.user, [{'id': epa.pk, 'outcome': 'reached', 'option': 'epa_step'},
                                          {'id': manual.pk, 'outcome': 'refused'}])
        self.assertEqual((self.outcomes(epa), self.outcomes(manual)), ([], []))

    def test_a_case_that_was_not_on_the_call_is_refused(self):
        epa, = self.learner_with('epa')
        ben = self.case('ben')
        with self.assertRaisesMessage(Conflict, 'was not part of this call'):
            one_transaction(epa.pk, self.user, [{'id': epa.pk, 'outcome': 'no_answer'}, {'id': ben.pk, 'outcome': 'no_answer'}])
        self.assertEqual(self.outcomes(epa), [])

    def test_the_call_must_have_been_made(self):
        ann = self.case('ann')
        with self.assertRaisesMessage(ValueError, 'Call the learner first.'):
            save_call(ann.pk, self.user, [{'id': ann.pk, 'outcome': 'no_answer'}])

    def test_answered_cases_get_their_own_outcomes_and_an_undiscussed_one_waits(self):
        epa, manual, other = self.learner_with('epa', 'manual', 'epa')
        save_call(epa.pk, self.user, [{'id': epa.pk, 'outcome': 'reached', 'option': 'epa_step'},
                                      {'id': manual.pk, 'outcome': 'resolve'},
                                      {'id': other.pk, 'outcome': 'not_discussed'}], note='Agreed the EPA step by Friday.',
                  answers=ANSWERS)
        epa, manual, other = (self.fresh(ticket) for ticket in (epa, manual, other))
        self.assertEqual(self.outcomes(epa), ['reached'])
        self.assertEqual(manual.status, 'resolved')
        # Not discussed: no outcome, released and back in the list next working morning.
        self.assertEqual((self.outcomes(other), other.status, other.claimed_by_id, other.next_followup_at),
                         ([], 'new', None, self.morning()))


    def test_full_case_offers_the_unsaved_call_until_it_is_saved_once(self):
        epa, manual = self.learner_with('epa', 'manual')
        # Straight after Call, any of its cases offers the whole call, before Zoom reports anything.
        self.assertEqual(open_call(manual, self.agent), {'ticket_ids': sorted([epa.pk, manual.pk]), 'answers': {}})
        save_call(manual.pk, self.user, [{'id': epa.pk, 'outcome': 'no_answer'}, {'id': manual.pk, 'outcome': 'no_answer'}])
        self.assertIsNone(open_call(epa, self.agent))
        # Saved in Full case, so the Next call screen cannot record it a second time.
        with self.assertRaisesMessage(Conflict, 'This call has already been saved.'):
            save_call(epa.pk, self.user, [{'id': epa.pk, 'outcome': 'no_answer'}])
        self.assertEqual(self.outcomes(epa), ['no_answer'])

    # Whose follow-up it is (the Follow-ups page)

    def followup_agent(self, ticket):
        return with_followup_agent(CaseTicket.objects.filter(pk=ticket.pk)).get().followup_agent_id

    def test_a_follow_up_belongs_to_the_specialist_whose_call_set_it(self):
        ann, ben, cat = self.case('ann'), self.case('ben'), self.case('cat')
        record_outcome(ann.pk, self.user, self.zoom(ann, 'no_answer').pk, 'no_answer')
        record_outcome(ben.pk, self.user, self.zoom(ben, 'answered').pk, 'callback', '', '', add_workdays(self.now, 2))
        self.assertEqual([self.followup_agent(ticket) for ticket in (ann, ben, cat)], [self.agent.pk, self.agent.pk, None])

    def test_an_undiscussed_case_on_the_call_is_the_callers_follow_up_too(self):
        epa, other = self.learner_with('epa', 'epa')
        save_call(epa.pk, self.user, [{'id': epa.pk, 'outcome': 'not_discussed'}, {'id': other.pk, 'outcome': 'not_discussed'}])
        self.assertEqual((self.followup_agent(epa), self.followup_agent(other)), (self.agent.pk, self.agent.pk))

    def test_the_latest_call_owns_the_follow_up_and_a_reopen_clears_it(self):
        ann = self.case('ann')
        record_outcome(ann.pk, self.user, self.zoom(ann, 'no_answer').pk, 'no_answer')
        bob = Agent.objects.create(user=get_user_model().objects.create_user('bob'), display_name='Bob',
                                   zoom_email='bob@kbc.test', zoom_account='student')
        event(ann, 'outcome', {'outcome': 'callback'}, bob)
        self.assertEqual(self.followup_agent(ann), bob.pk)
        CaseTicket.objects.filter(pk=ann.pk).update(evidence_after=timezone.now() + timedelta(seconds=1))
        self.assertIsNone(self.followup_agent(ann))

class Directory(dict):
    managers = {}


@unittest.skipUnless(connections['default'].vendor == 'sqlite', 'Run with check_isolated_tests.py (in-memory SQLite only).')
class AgentRemovalTests(TestCase):
    """What happens to a specialist's learners when the specialist is switched off or their account is closed."""
    databases = {'default', 'login_db'}

    def setUp(self):
        patches = [mock.patch('callcentre.sources.cached_directory', return_value=Directory()),
                   mock.patch('callcentre.sources.on_break_emails', return_value=frozenset()),
                   mock.patch('callcentre.sources.active_case_contacts', return_value=Q())]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        users = get_user_model().objects
        self.alice = Agent.objects.create(user=users.create_user('alice'), display_name='Alice', zoom_email='alice@kbc.test', zoom_account='student')
        self.bob = Agent.objects.create(user=users.create_user('bob'), display_name='Bob', zoom_email='bob@kbc.test', zoom_account='student')
        Allocation.objects.create(learner_email='ann@x.test', agent=self.bob, updated_by='manager')
        self.ticket = CaseTicket.objects.create(source_type='epa', reason_key='epa:ann', learner_email='ann@x.test', learner_name='Ann',
                                                learner_phone='+447700900001', due_at=timezone.now() + timedelta(days=2))

    def switch_off(self, agent):
        from .manage_views import save_agent   # what the Zoom Phone page does when Active is unticked
        save_agent(agent, {'active': False})

    def test_an_active_specialists_learner_is_theirs_alone(self):
        self.assertEqual(allocated_owner('ann@x.test', 'epa'), self.bob.pk)
        with self.assertRaisesMessage(PermissionDenied, 'Bob looks after this learner'):
            can_work(self.ticket, self.alice.user)

    def test_a_switched_off_specialists_learners_go_to_the_shared_queue(self):
        self.switch_off(self.bob)
        self.assertEqual(owners(), {})
        self.assertIsNone(allocated_owner('ann@x.test', 'epa'))
        self.assertEqual(can_work(self.ticket, self.alice.user), self.alice)   # anyone can now call Ann
        # The allocation is kept, so switching Bob back on gives him his learners again.
        self.assertEqual(Allocation.objects.get(learner_email='ann@x.test').agent, self.bob)
        self.bob.active = True
        self.bob.save()
        self.assertEqual(allocated_owner('ann@x.test', 'epa'), self.bob.pk)

    def test_a_closed_login_does_the_same(self):
        self.bob.user.is_active = False
        self.bob.user.save()
        self.assertIsNone(allocated_owner('ann@x.test', 'epa'))
        self.assertEqual(can_work(self.ticket, self.alice.user), self.alice)

    def test_a_switched_off_specialist_cannot_call_or_claim(self):
        self.switch_off(self.bob)
        self.assertIsNone(agent_for(self.bob.user))
        with self.assertRaisesMessage(PermissionDenied, 'Agent is inactive.'):
            claim(self.ticket.pk, self.bob)

    def test_a_case_a_switched_off_specialist_was_working_on_is_released_at_once(self):
        claim(self.ticket.pk, self.bob)
        self.switch_off(self.bob)
        self.ticket.refresh_from_db()
        self.assertEqual((self.ticket.claimed_by, self.ticket.status), (None, 'new'))
        self.assertEqual(can_work(self.ticket, self.alice.user), self.alice)

    def test_a_case_held_by_a_closed_login_is_released_by_the_next_cycle(self):
        from .services import expire_claims
        claim(self.ticket.pk, self.bob)
        self.bob.user.is_active = False
        self.bob.user.save()
        expire_claims(timezone.now())
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.claimed_by)

    def test_specialists_and_their_history_cannot_be_deleted(self):
        with self.assertRaises(ValidationError):
            self.bob.delete()
        with self.assertRaises(ProtectedError):
            self.bob.user.delete()

    def test_the_allocation_page_names_a_switched_off_specialists_learners(self):
        import json
        from django.test import RequestFactory
        from .manage_views import allocations
        people = {'ann@x.test': {'learner_email': 'ann@x.test', 'learner_name': 'Ann', 'programme': '', 'organisation': '',
                                 'coach': '', 'manager_email': '', 'manager_name': ''}}
        self.switch_off(self.bob)
        request = RequestFactory().get('/')
        request.user = get_user_model().objects.create_superuser('director', 'director@kbc.test', 'x')
        with mock.patch('callcentre.manage_views.learner_directory', return_value=people):
            data = json.loads(allocations(request).content)
        # Ann shows in the shared queue, still named as Bob's, and Bob is listed for a handover.
        self.assertEqual((data['learners'][0]['agent_id'], data['learners'][0]['allocated_to']), (None, self.bob.pk))
        self.assertEqual(data['inactive'], [{'id': self.bob.pk, 'display_name': 'Bob', 'learners': 1}])

    def test_a_manual_list_of_missed_reviews_books_and_emails_as_each_review(self):
        import json
        import uuid
        from django.test import RequestFactory
        from . import booking_email, lms_booking
        from .manage_views import call_requests
        from .rules import case_kind
        from .services import CASE_SUBJECTS
        people = {email: {'learner_email': email, 'learner_name': name, 'learner_phone': '+447700900002', 'programme': '',
                          'organisation': '', 'coach': 'Gareth Jones', 'manager_email': '', 'manager_name': ''}
                  for email, name in (('ann@x.test', 'Ann'), ('ben@x.test', 'Ben'))}
        director = get_user_model().objects.create_superuser('director', 'director@kbc.test', 'x')

        def send(missed):
            data = {'request_key': str(uuid.uuid4()), 'title': 'Cancelled reviews', 'purpose': 'Rebook the cancelled reviews.',
                    'due_date': timezone.now().astimezone(LONDON).date().isoformat(), 'learner_emails': list(people),
                    'assign': self.bob.pk, 'missed_reviews': missed}
            request = RequestFactory().post('/', data=json.dumps(data), content_type='application/json')
            request.user, request._dont_enforce_csrf_checks = director, True
            with mock.patch('callcentre.manage_views.learner_directory', return_value=people):
                return call_requests(request)

        refused = send({'ann@x.test': 'mcm'})   # Ben has no review chosen
        self.assertEqual(refused.status_code, 400)
        self.assertIn('Choose missed MCM or missed PR for Ben', json.loads(refused.content)['detail'])
        self.assertEqual(send({'ann@x.test': 'mcm', 'ben@x.test': 'pr'}).status_code, 201)
        ann = CaseTicket.objects.get(source_type='manual', learner_email='ann@x.test')
        ben = CaseTicket.objects.get(source_type='manual', learner_email='ben@x.test')
        self.assertEqual((ann.source_data['missed'], ann.source_data['assigned_agent_id']), ('mcm', self.bob.pk))
        self.assertEqual((case_kind(ann), case_kind(ben)), ('mcm_missed', 'pr_missed'))
        # Booked on the coach's review page, not as a support session; emailed and asked about as that review.
        self.assertEqual(lms_booking.session_types(ann), [])
        self.assertEqual(booking_email.service(ann)[0], 'mcm')
        self.assertEqual(booking_email.service(ben)[0], 'pr')
        links = {'mcm': 'https://book.test/mcm', 'pr': 'https://book.test/pr', 'support': 'https://book.test/support'}
        with mock.patch('callcentre.booking_email.booking_links', return_value=links):
            self.assertEqual(booking_email.defaults(ann)[1:4:2], ('https://book.test/mcm', 'Rebook your monthly coaching session'))
            self.assertEqual(booking_email.defaults(ben)[1], 'https://book.test/pr')
        self.assertEqual(CASE_SUBJECTS[case_kind(ann)], ('coach',))
        # An ordinary manager's call is unchanged.
        plain = CaseTicket.objects.create(source_type='manual', reason_key='manual:plain', learner_email='cy@x.test',
                                          learner_name='Cy', due_at=timezone.now() + timedelta(days=2), source_data={'title': 'x'})
        self.assertEqual((case_kind(plain), lms_booking.session_types(plain)), ('manual', [lms_booking.SUPPORT]))

    def test_the_request_form_lists_withdrawn_on_break_and_do_not_call_learners_but_they_cannot_be_chosen(self):
        import json
        import uuid
        from django.test import RequestFactory
        from .learners import Learners
        from .manage_views import call_requests, learners
        from .models import DoNotCall

        def profile(email, name, **extra):
            return {'learner_email': email, 'learner_name': name, 'learner_phone': '+447700900002', 'programme': 'Data',
                    'organisation': '', 'coach': 'Gareth Jones', 'manager_email': '', 'manager_name': '', **extra}
        people = Learners({'ann@x.test': profile('ann@x.test', 'Ann'), 'dee@x.test': profile('dee@x.test', 'Dee')}, {},
                          inactive={'wes@x.test': profile('wes@x.test', 'Wes', status='withdrawn'),
                                    'bea@x.test': profile('bea@x.test', 'Bea', status='break')})
        DoNotCall.objects.create(learner_email='DEE@x.test', learner_name='Dee', reason='other', note='Withdrawing in January',
                                 added_by='Coach', added_role='coach')
        director = get_user_model().objects.create_superuser('director', 'director@kbc.test', 'x')
        request = RequestFactory().get('/')
        request.user = director
        with mock.patch('callcentre.manage_views.learner_directory', return_value=people), \
                mock.patch('callcentre.manage_views.learner_modules', return_value={}):
            rows = {row['name']: row for row in json.loads(learners(request).content)['learners']}
        self.assertEqual({name: (row['blocked'], row['blocked_label']) for name, row in rows.items()}, {
            'Ann': ('', ''), 'Bea': ('break', 'On a break'), 'Dee': ('do_not_call', 'On the Do not call list'),
            'Wes': ('withdrawn', 'Withdrawn')})
        self.assertEqual(rows['Dee']['blocked_note'], 'Withdrawing in January')

        def send(emails):
            data = {'request_key': str(uuid.uuid4()), 'title': 'Check-in', 'purpose': 'A supportive check-in call.',
                    'due_date': timezone.now().astimezone(LONDON).date().isoformat(), 'learner_emails': emails, 'assign': self.bob.pk}
            post = RequestFactory().post('/', data=json.dumps(data), content_type='application/json')
            post.user, post._dont_enforce_csrf_checks = director, True
            with mock.patch('callcentre.manage_views.learner_directory', return_value=people):
                return call_requests(post)
        for emails, text in ((['ann@x.test', 'dee@x.test'], 'Dee is on the Do not call list'),
                             (['wes@x.test'], 'Withdrawn and on-break learners are not called')):
            refused = send(emails)
            self.assertEqual(refused.status_code, 400)
            self.assertIn(text, json.loads(refused.content)['detail'])
        self.assertFalse(CaseTicket.objects.filter(source_type='manual').exists())
        sent = send(['ann@x.test'])
        self.assertEqual(sent.status_code, 201, sent.content)

    def test_a_manager_approves_or_rejects_an_ai_suggestion_from_the_director_page(self):
        import json
        from django.test import RequestFactory
        from .views import action
        director = get_user_model().objects.create_superuser('director', 'director@kbc.test', 'x')

        def post(ticket, command, data):
            request = RequestFactory().post('/', data=json.dumps(data), content_type='application/json')
            request.user, request._dont_enforce_csrf_checks = director, True
            return action(request, ticket.pk, command)

        rejected = CaseTicket.objects.create(source_type='epa', reason_key='epa:ben', learner_email='ben@x.test', learner_name='Ben',
                                             status='ai_suggested_close', due_at=timezone.now() + timedelta(days=2))
        CaseTicket.objects.filter(pk=self.ticket.pk).update(status='ai_suggested_close')
        self.assertEqual(post(self.ticket, 'resolve', {'note': 'Learner confirmed the EPA date.', 'option': 'epa_step'}).status_code, 200)
        self.assertEqual(post(rejected, 'reject_ai', {'note': 'Not done yet.'}).status_code, 200)
        self.ticket.refresh_from_db()
        rejected.refresh_from_db()
        self.assertEqual((self.ticket.status, rejected.status), ('resolved', 'new'))


@unittest.skipUnless(connections['default'].vendor == 'sqlite', 'Run with check_isolated_tests.py (in-memory SQLite only).')
class EmployerSpecialistTests(TestCase):
    """The director hands employer satisfaction calls to chosen specialists: only they work them, and only those."""
    databases = {'default', 'login_db'}

    def setUp(self):
        patches = [mock.patch('callcentre.sources.cached_directory', return_value=Directory()),
                   mock.patch('callcentre.sources.on_break_emails', return_value=frozenset()),
                   mock.patch('callcentre.sources.active_case_contacts', return_value=Q())]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        users = get_user_model().objects
        self.alice = Agent.objects.create(user=users.create_user('alice'), display_name='Alice', zoom_email='alice@kbc.test', zoom_account='student')
        self.bob = Agent.objects.create(user=users.create_user('bob'), display_name='Bob', zoom_email='bob@kbc.test', zoom_account='student')
        # Ann is Bob's learner; Max is a line manager with an employer satisfaction case.
        Allocation.objects.create(learner_email='ann@x.test', agent=self.bob, updated_by='manager')
        due = timezone.now() + timedelta(days=2)
        self.learner = CaseTicket.objects.create(source_type='epa', reason_key='epa:ann', learner_email='ann@x.test', learner_name='Ann',
                                                 learner_phone='+447700900001', due_at=due)
        self.employer = CaseTicket.objects.create(source_type='employer_feedback', reason_key='employer:max', learner_email='max@x.test',
                                                  learner_name='Max', learner_phone='+447700900002', due_at=due)

    def make_specialists(self, *agents, enabled=True, revision=0):
        from .employer_desk import save
        return save({'enabled': enabled, 'agent_ids': [agent.pk for agent in agents]}, revision, 'Employer calls week', 'director')

    def test_it_is_off_until_a_director_switches_it_on(self):
        from .employer_desk import specialists
        self.assertEqual(specialists(), frozenset())
        claim(self.employer.pk, self.alice)   # anyone may call an employer
        self.assertEqual(allocated_owner('ann@x.test', 'epa'), self.bob.pk)

    def test_only_the_specialists_call_employers_and_they_call_nobody_else(self):
        self.make_specialists(self.bob)
        with self.assertRaisesMessage(Conflict, 'made by the employer specialists'):
            create_intent(self.employer.pk, self.alice)
        with self.assertRaisesMessage(PermissionDenied, 'made by the employer specialists'):
            can_work(self.employer, self.alice.user)
        create_intent(self.employer.pk, self.bob)
        with self.assertRaisesMessage(Conflict, 'employer satisfaction calls only'):
            create_intent(self.learner.pk, self.bob)

    def test_a_specialists_learners_go_to_the_shared_queue_and_come_back_when_it_is_switched_off(self):
        revision = self.make_specialists(self.bob)
        self.assertIsNone(allocated_owner('ann@x.test', 'epa'))
        self.assertIsNone(allocated_owner('max@x.test', 'employer_feedback'))
        claim(self.learner.pk, self.alice)   # Ann is in the shared queue now
        self.make_specialists(enabled=False, revision=revision)
        self.assertEqual(allocated_owner('ann@x.test', 'epa'), self.bob.pk)

    def test_a_switched_off_specialist_no_longer_counts(self):
        self.make_specialists(self.bob)
        Agent.objects.filter(pk=self.bob.pk).update(active=False)
        from .employer_desk import specialists
        self.assertEqual(specialists(), frozenset())

    def test_the_choice_is_checked_and_kept_with_its_reason(self):
        from .employer_desk import history
        with self.assertRaisesMessage(ValueError, 'Choose at least one employer specialist'):
            self.make_specialists()
        revision = self.make_specialists(self.alice)
        with self.assertRaisesMessage(Conflict, 'since you opened them'):
            self.make_specialists(self.bob)   # an out-of-date revision
        self.make_specialists(self.bob, revision=revision)
        self.assertEqual([entry['value']['agent_ids'] for entry in history()], [[self.bob.pk], [self.alice.pk]])

    # Optional calls: the employer specialist calls any learner, and can complete their satisfaction review

    def optional_call(self, agent):
        ann_review = CaseTicket.objects.create(source_type='learner_satisfaction', reason_key='satisfaction:ann', learner_email='ann@x.test',
                                               learner_name='Ann', learner_phone='+447700900001', due_at=timezone.now() + timedelta(days=2))
        case = CaseTicket.objects.create(source_type='manual', reason_key='optional:ann', learner_email='ann@x.test', learner_name='Ann',
                                         learner_phone='+447700900001', due_at=timezone.now() + timedelta(days=365),
                                         source_data={'title': 'Optional call', 'optional': True, 'agent_id': agent.pk})
        return case, ann_review, create_intent(case.pk, agent)

    def zoom_reports(self, intent, result):
        # The call made just now, after the review was opened.
        call = ZoomPhoneCall.objects.create(
            source_account='student', zoom_account_id='account', history_id=str(uuid.uuid4()), direction='outbound',
            started_at=timezone.now(), ended_at=timezone.now(), result=result)
        match = CallMatch.objects.create(call=call, agent=intent.agent, learner_email=intent.learner_email)
        CallIntent.objects.filter(pk=intent.pk).update(matched_call=call)
        for ticket in intent.tickets.all():
            CaseCall.objects.create(ticket=ticket, match=match)
        apply_call_result(match)
        return call

    def test_an_optional_call_covers_only_itself_and_the_learners_satisfaction_review(self):
        self.make_specialists(self.bob)
        case, review, intent = self.optional_call(self.bob)
        self.assertEqual(set(intent.tickets.all()), {case, review})
        # Only the call itself is Bob's: the review and Ann's other case stay on everyone else's lists.
        review.refresh_from_db()
        self.learner.refresh_from_db()
        self.assertEqual((review.claimed_by_id, self.learner.claimed_by_id), (None, None))
        with self.assertRaisesMessage(PermissionDenied, 'Bob looks after this learner'):
            can_work(case, self.alice.user)

    def test_saving_an_optional_call_closes_it_unless_a_callback_is_booked(self):
        self.make_specialists(self.bob)
        case, _, _ = self.optional_call(self.bob)
        save_call(case.pk, self.bob.user, [{'id': case.pk, 'outcome': 'no_answer'}])
        case.refresh_from_db()
        self.assertEqual(case.status, 'resolved')

    def test_feedback_completes_the_review_at_once_and_zoom_s_call_is_attached_when_it_reports(self):
        from .learner_satisfaction import complete
        self.make_specialists(self.bob)
        _, review, intent = self.optional_call(self.bob)
        self.assertFalse(complete(review.pk, self.bob.user, LEARNER_FORM))   # no call attached yet: Zoom has not reported it
        review.refresh_from_db()
        self.assertEqual((review.status, review.source_data['feedback']['score']), ('resolved', 5))
        self.assertEqual((review.source_data['feedback']['call_id'], review.source_data['feedback']['without_call']), (None, True))
        self.assertIn('next_due_at', review.source_data)
        self.assertIsNone(held_feedback(review))
        call = self.zoom_reports(intent, 'answered')
        review.refresh_from_db()
        self.assertEqual((review.source_data['feedback']['call_id'], review.source_data['feedback']['without_call']), (call.pk, False))
        self.assertEqual(review.events.filter(kind='feedback_call_linked').count(), 1)
        self.assertFalse(review.events.filter(kind='feedback_call_mismatch').exists())

    def test_feedback_on_a_call_zoom_reports_unanswered_stands_and_is_flagged(self):
        from .learner_satisfaction import complete
        self.make_specialists(self.bob)
        _, review, intent = self.optional_call(self.bob)
        complete(review.pk, self.bob.user, {**LEARNER_FORM, 'score': 4, 'note': 'Happy with the coaching.'})
        self.zoom_reports(intent, 'cut_off')
        review.refresh_from_db()
        self.assertEqual(review.status, 'resolved')
        self.assertEqual(review.events.get(kind='feedback_call_mismatch').data, {'result': 'cut_off'})

    def test_feedback_given_on_a_reported_call_is_checked_again_if_zoom_changes_its_result(self):
        from .learner_satisfaction import complete
        self.make_specialists(self.bob)
        _, review, intent = self.optional_call(self.bob)
        call = self.zoom_reports(intent, 'answered')
        self.assertTrue(complete(review.pk, self.bob.user, {**LEARNER_FORM, 'score': 5, 'note': 'Very happy with the course so far.'}))
        self.assertFalse(review.events.filter(kind='feedback_call_mismatch').exists())
        ZoomPhoneCall.objects.filter(pk=call.pk).update(result='cut_off')
        apply_call_result(CallMatch.objects.get(call=call))
        self.assertEqual(review.events.get(kind='feedback_call_mismatch').data, {'result': 'cut_off'})

    # The call log: every call and what it did to each case on it

    def logged(self, agents=None):
        from .call_log import call_log
        return call_log(timezone.now() - timedelta(days=1), timezone.now() + timedelta(seconds=1), agents)

    def test_the_call_log_shows_the_feedback_and_the_closing_an_optional_call_brought(self):
        from .learner_satisfaction import complete
        self.make_specialists(self.bob)
        case, review, intent = self.optional_call(self.bob)
        complete(review.pk, self.bob.user, {**LEARNER_FORM, 'score': 5, 'note': 'Very happy with the course so far.'})
        save_call(case.pk, self.bob.user, [{'id': case.pk, 'outcome': 'reached'}])
        row, = self.logged()['calls']
        cases = {item['id']: item for item in row['cases']}
        self.assertEqual((row['agent']['name'], row['zoom']['state'], row['saved']), ('Bob', 'waiting', True))
        self.assertEqual(cases[review.pk]['feedback']['state'], 'completed')   # completed straight away
        self.assertIsNotNone(cases[case.pk]['closed'])
        self.zoom_reports(intent, 'cut_off')
        row, = self.logged()['calls']
        review_row = next(item for item in row['cases'] if item['id'] == review.pk)
        self.assertEqual((row['zoom']['state'], review_row['feedback']['state'], review_row['feedback']['score'],
                          review_row['feedback']['mismatch']), ('cut_off', 'completed', 5, 'cut_off'))
        self.assertEqual((review_row['status'], self.logged()['summary']['feedback']), ('resolved', 1))

    def test_the_call_log_shows_the_outcome_once_zoom_reports_it_and_the_booking_made_on_the_call(self):
        intent = create_intent(self.learner.pk, self.bob)
        event(self.learner, 'session_booked', {'session_type': 'pr', 'start': '2026-11-02T10:00:00+00:00', 'coach': 'Coach Carter',
                                               'join_url': 'https://zoom.test/j/1', 'link_warning': ''}, self.bob)
        save_call(self.learner.pk, self.bob.user, [{'id': self.learner.pk, 'outcome': 'reached', 'option': 'epa_step'}], answers=ANSWERS)
        case, = self.logged()['calls'][0]['cases']
        self.assertEqual((case['outcome']['state'], case['outcome']['outcome']), ('applied', 'reached'))
        self.assertEqual(case['bookings'][0]['coach'], 'Coach Carter')
        self.zoom_reports(intent, 'voicemail')
        case, = self.logged()['calls'][0]['cases']
        # Zoom says voicemail: the outcome stands, flagged for a manager to check.
        self.assertEqual((case['outcome']['state'], case['outcome']['option'], case['outcome']['mismatch']), ('applied', 'epa_step', 'voicemail'))
        self.assertEqual(self.logged()['summary'], {'calls': 1, 'answered': 0, 'not_matched': 0, 'closed': 0, 'booked': 1, 'feedback': 0})

    def test_what_happens_after_the_next_call_belongs_to_the_next_call(self):
        first = create_intent(self.learner.pk, self.bob)
        save_call(self.learner.pk, self.bob.user, [{'id': self.learner.pk, 'outcome': 'not_discussed'}])
        CallIntent.objects.filter(pk=first.pk).update(created_at=timezone.now() - timedelta(minutes=15))   # a new call, not a redial
        CaseTicket.objects.filter(pk=self.learner.pk).update(next_followup_at=None)   # due again
        create_intent(self.learner.pk, self.bob)
        event(self.learner, 'session_booked', {'session_type': 'pr', 'start': '2026-11-02T10:00:00+00:00', 'coach': 'Coach Carter'}, self.bob)
        newer, older = self.logged()['calls']
        self.assertEqual((len(newer['cases'][0]['bookings']), len(older['cases'][0]['bookings'])), (1, 0))
        self.assertEqual(older['cases'][0]['outcome']['state'], 'not_discussed')
        self.assertFalse(newer['saved'])

    def test_an_outcome_zoom_never_reported_a_call_for_is_still_applied(self):
        intent = create_intent(self.learner.pk, self.bob)
        save_call(self.learner.pk, self.bob.user, [{'id': self.learner.pk, 'outcome': 'no_answer'}])
        CallIntent.objects.filter(pk=intent.pk).update(created_at=timezone.now() - timedelta(minutes=40))
        row, = self.logged()['calls']
        self.assertEqual((row['zoom']['state'], row['cases'][0]['outcome']['state']), ('not_matched', 'applied'))

    def test_a_specialist_sees_only_their_own_calls_and_a_manager_sees_everyones(self):
        import json
        from django.test import RequestFactory
        from .views import call_log_view
        create_intent(self.learner.pk, self.bob)
        create_intent(self.employer.pk, self.alice)

        def get(user, **query):
            request = RequestFactory().get('/', query)
            request.user = user
            with mock.patch('callcentre.views.refused', return_value=None):
                response = call_log_view(request)
            return response.status_code, json.loads(response.content)

        status, data = get(self.bob.user)
        self.assertEqual((status, [row['agent']['name'] for row in data['calls']], 'agents' in data), (200, ['Bob'], False))
        self.assertEqual(get(self.bob.user, agent_id=self.alice.pk)[0], 403)
        director = get_user_model().objects.create_superuser('director', 'director@kbc.test', 'x')
        status, data = get(director)
        self.assertEqual(sorted(row['agent']['name'] for row in data['calls']), ['Alice', 'Bob'])
        self.assertEqual([row['agent']['name'] for row in get(director, agent_id=self.alice.pk)[1]['calls']], ['Alice'])
        self.assertEqual(get(director, days=5)[0], 400)


def zoom_accounts(*accounts):
    """Zoom accounts as the Zoom Phone page saves them: (key, name, Zoom Account ID), no secret."""
    Setting.objects.update_or_create(key='zoom_accounts', defaults={'updated_by': 'director', 'value': {'accounts': [
        {'key': key, 'label': label, 'account_id': account_id, 'client_id': 'client', 'secret': '', 'secret_end': ''}
        for key, label, account_id in accounts]}})


@unittest.skipUnless(connections['default'].vendor == 'sqlite', 'Run with check_isolated_tests.py (in-memory SQLite only).')
class ExtraCallAssignmentTests(TestCase):
    """A director gives extra calls to one specialist, or spreads them at random: the call is on that specialist's desk
    whoever looks after the learner."""
    databases = {'default', 'login_db'}

    def setUp(self):
        patches = [mock.patch('callcentre.sources.cached_directory', return_value=Directory()),
                   mock.patch('callcentre.sources.on_break_emails', return_value=frozenset()),
                   mock.patch('callcentre.sources.active_case_contacts', return_value=Q())]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        users = get_user_model().objects
        self.alice = Agent.objects.create(user=users.create_user('alice'), display_name='Alice', zoom_email='alice@kbc.test', zoom_account='student')
        self.bob = Agent.objects.create(user=users.create_user('bob'), display_name='Bob', zoom_email='bob@kbc.test', zoom_account='student')
        Allocation.objects.create(learner_email='ann@x.test', agent=self.bob, updated_by='manager')   # Ann is Bob's learner

    def extra(self, agent):
        data = {'title': 'Check-in', 'purpose': 'Agree the next step.', 'requested_by': 'director'}
        if agent:
            data['assigned_agent_id'] = agent.pk
        return CaseTicket.objects.create(source_type='manual', reason_key=f'manual:ann@x.test:{uuid.uuid4()}', learner_email='ann@x.test',
                                         learner_name='Ann', learner_phone='+447700900001', due_at=timezone.now() + timedelta(days=1),
                                         source_data=data)

    def test_a_call_given_to_a_specialist_is_theirs_only(self):
        case = self.extra(self.alice)
        self.assertEqual(allocated_owner(case.learner_email, 'manual', source_data=case.source_data), self.alice.pk)
        with self.assertRaisesMessage(PermissionDenied, 'Alice looks after this learner'):
            can_work(case, self.bob.user)
        claim(case.pk, self.alice)

    def test_an_extra_call_given_to_someone_else_is_called_without_the_learners_other_cases(self):
        epa = CaseTicket.objects.create(source_type='epa', reason_key='epa:ann', learner_email='ann@x.test', learner_name='Ann',
                                        learner_phone='+447700900001', due_at=timezone.now() + timedelta(days=2))
        case = self.extra(self.alice)
        intent = create_intent(case.pk, self.alice)
        self.assertEqual(list(intent.tickets.values_list('pk', flat=True)), [case.pk])
        self.assertIsNone(CaseTicket.objects.get(pk=epa.pk).claimed_by_id)   # still Bob's
        # Bob's own call still takes his learner's cases, but not the extra call Alice was given.
        self.assertEqual(list(create_intent(epa.pk, self.bob).tickets.values_list('pk', flat=True)), [epa.pk])

    def epa(self):
        return CaseTicket.objects.create(source_type='epa', reason_key=f'epa:ann:{uuid.uuid4()}', learner_email='ann@x.test',
                                         learner_name='Ann', learner_phone='+447700900001', due_at=timezone.now() + timedelta(days=2))

    def issues(self, case, user):
        from django.test import RequestFactory
        from .views import detail
        request = RequestFactory().get('/')
        request.user = user
        def crash(request, exc):
            raise exc
        directory = Directory()
        directory.coach_emails = {}
        with mock.patch('callcentre.sources.cached_directory', return_value=directory), mock.patch('callcentre.views.refused', return_value=None), \
                mock.patch('callcentre.views.server_error', crash):
            data = json.loads(detail(request, case.pk).content)
        return sorted(issue['id'] for issue in data['issues']), data['ticket']['contact_key']

    def desk_keys(self):
        """{case id: (contact key, desk)} as the overview gives them to the screens."""
        from django.test import RequestFactory
        from .views import overview
        request = RequestFactory().get('/')
        request.user = get_user_model().objects.create_superuser(f'director{uuid.uuid4().hex[:6]}', 'd@kbc.test', 'x')
        # Only who is active matters here: the overview's call figures are tested elsewhere.
        figures = dict.fromkeys(('calls', 'answered', 'seconds', 'event_calls', 'event_answered', 'event_seconds', 'resolved', 'pending',
                                 'sla_breaches', 'unique_learners', 'emails'), 0)
        report = {'agents': [{'id': agent.pk, 'name': agent.display_name, 'account': 'student', 'zoom_phone_number': '',
                              'daily_target_minutes': 0, 'daily': [], 'sync': None, **figures} for agent in (self.alice, self.bob)],
                  'resolutions': {}, 'unclaimed_breaches': 0}
        def crash(request, exc):
            raise exc
        directory = Directory()
        directory.coach_emails = {}
        with mock.patch('callcentre.sources.cached_directory', return_value=directory), mock.patch('callcentre.views.refused', return_value=None), mock.patch('callcentre.views.performance', return_value=report), \
                mock.patch('callcentre.views.call_reviews', return_value=None), mock.patch('callcentre.views.server_error', crash):
            data = json.loads(overview(request).content)
        return {case['id']: (case['contact_key'], case['allocated_agent_id']) for case in data['cases']}

    def test_an_extra_call_given_to_someone_else_is_apart_from_the_learners_other_cases_on_both_desks(self):
        epa, case = self.epa(), self.extra(self.alice)
        keys = self.desk_keys()
        self.assertEqual(keys[epa.pk], ('ann@x.test', self.bob.pk))
        self.assertEqual(keys[case.pk], (f'ann@x.test#extra:{self.alice.pk}', self.alice.pk))
        # Alice's case shows her extra call alone; Bob's shows Ann's cases without it.
        self.assertEqual(self.issues(case, self.alice.user), ([case.pk], f'ann@x.test#extra:{self.alice.pk}'))
        self.assertEqual(self.issues(epa, self.bob.user), ([epa.pk], 'ann@x.test'))

    def test_an_extra_call_for_a_learner_in_the_shared_queue_is_called_on_its_own(self):
        Allocation.objects.all().delete()
        epa, case = self.epa(), self.extra(self.alice)
        self.assertEqual(list(create_intent(case.pk, self.alice).tickets.values_list('pk', flat=True)), [case.pk])
        CaseTicket.objects.filter(pk=case.pk).update(claimed_by=None)
        self.assertEqual(list(create_intent(epa.pk, self.alice).tickets.values_list('pk', flat=True)), [epa.pk])

    def test_an_extra_call_given_to_the_learners_own_specialist_goes_with_their_other_cases(self):
        epa, case = self.epa(), self.extra(self.bob)
        self.assertEqual(self.desk_keys()[case.pk], ('ann@x.test', self.bob.pk))
        self.assertEqual(self.issues(case, self.bob.user)[0], sorted([epa.pk, case.pk]))
        self.assertEqual(set(create_intent(case.pk, self.bob).tickets.values_list('pk', flat=True)), {epa.pk, case.pk})

    def test_a_shared_call_follows_the_allocation_and_a_switched_off_receiver_hands_it_back(self):
        self.assertEqual(allocated_owner('ann@x.test', 'manual', source_data=self.extra(None).source_data), self.bob.pk)
        case = self.extra(self.alice)
        Agent.objects.filter(pk=self.alice.pk).update(active=False)
        self.assertEqual(allocated_owner(case.learner_email, 'manual', source_data=case.source_data), self.bob.pk)

    def test_an_employer_specialist_makes_the_extra_calls_given_to_them(self):
        from .employer_desk import save
        save({'enabled': True, 'agent_ids': [self.alice.pk]}, 0, 'Employer calls week', 'director')
        claim(self.extra(self.alice).pk, self.alice)
        Allocation.objects.all().delete()   # Ann in the shared queue: still not for an employer specialist
        with self.assertRaisesMessage(Conflict, 'employer satisfaction calls only'):
            claim(self.extra(None).pk, self.alice)

    def test_a_call_with_a_form_closes_only_with_the_form_ticked_as_saved(self):
        from .services import FORM_SAVED, resolve, save_call
        case = self.extra(self.alice)
        CaseTicket.objects.filter(pk=case.pk).update(source_data={**case.source_data, 'form_url': 'https://forms.zohopublic.eu/x'})
        user = self.alice.user
        with self.assertRaisesMessage(PermissionDenied, 'fill in the form'):
            resolve(case.pk, user)
        create_intent(case.pk, self.alice)
        with self.assertRaisesMessage(ValueError, 'Tick that you saved the form'):
            one_transaction(case.pk, user, [{'id': case.pk, 'outcome': 'resolve'}], note='Form done on the call.')
        one_transaction(case.pk, user, [{'id': case.pk, 'outcome': 'resolve', 'form_saved': True}], note='Form done on the call.')
        self.assertEqual(CaseTicket.objects.get(pk=case.pk).status, 'resolved')
        self.assertTrue(case.events.filter(kind=FORM_SAVED).exists())

    def test_a_list_shows_its_results_and_ending_it_takes_its_open_calls_off_the_desks(self):
        from . import extra_calls
        key = str(uuid.uuid4())
        made = []
        for name in ('ann', 'ben', 'cat'):
            made.append(CaseTicket.objects.create(
                source_type='manual', reason_key=f'manual:{name}@x.test:{key}', learner_email=f'{name}@x.test', learner_name=name.title(),
                learner_phone='+447700900001', due_at=timezone.now() + timedelta(days=1),
                source_data={'title': 'Check-in', 'purpose': 'Agree the next step.', 'requested_by': 'director', 'assigned_agent_id': self.alice.pk}))
        other = self.extra(self.bob)   # another list: never touched by ending this one
        ann, ben, cat = made
        create_intent(ann.pk, self.alice)
        one_transaction(ann.pk, self.alice.user, [{'id': ann.pk, 'outcome': 'resolve'}], note='All sorted.')
        create_intent(ben.pk, self.alice)
        one_transaction(ben.pk, self.alice.user, [{'id': ben.pk, 'outcome': 'no_answer'}])

        listed = next(item for item in extra_calls.lists() if item['key'] == key)
        self.assertEqual((listed['total'], listed['open'], listed['done'], listed['ended'], listed['called']), (3, 2, 1, 0, 2))
        self.assertEqual(listed['given_to'], ['Alice'])
        rows = {row['learner_name']: row for row in extra_calls.cases(key)['cases']}
        self.assertEqual((rows['Ann']['state'], rows['Ann']['last']['outcome']), ('done', 'resolve'))
        self.assertEqual((rows['Ben']['state'], rows['Ben']['last']['outcome'], rows['Ben']['calls']), ('open', 'no_answer', 1))
        self.assertIsNone(rows['Cat']['last'])

        self.assertEqual(extra_calls.end(key, 'director', 'Campaign over.'), 2)
        states = {ticket.learner_name: (ticket.status, ticket.resolution_option)
                  for ticket in CaseTicket.objects.filter(pk__in=[ann.pk, ben.pk, cat.pk])}
        self.assertEqual(states['Ann'], ('resolved', 'other'))   # its own result kept
        self.assertEqual({states['Ben'], states['Cat']}, {('resolved', extra_calls.ENDED)})
        self.assertFalse(CaseTicket.objects.open().filter(pk__in=[ben.pk, cat.pk]).exists())
        self.assertEqual(CaseTicket.objects.get(pk=other.pk).status, 'new')
        rows = {row['learner_name']: row for row in extra_calls.cases(key)['cases']}
        self.assertEqual((rows['Cat']['state'], rows['Cat']['ended']['note'], rows['Ben']['last']['outcome']), ('ended', 'Campaign over.', 'no_answer'))
        self.assertEqual(extra_calls.end(key, 'director'), 0)
        with self.assertRaisesMessage(ValueError, 'not found'):
            extra_calls.end(str(uuid.uuid4()), 'director')

    def test_random_spreads_the_calls_evenly_and_leaves_out_absent_and_employer_specialists(self):
        from .manage_views import request_receivers
        from .models import Absence
        given = request_receivers('random', 4)
        self.assertEqual(sorted(agent.pk for agent in given), sorted([self.alice.pk, self.bob.pk] * 2))
        Absence.objects.create(agent=self.bob, started_by='director')
        self.assertEqual({agent.pk for agent in request_receivers('random', 3)}, {self.alice.pk})
        self.assertEqual(request_receivers('shared', 2), [None, None])
        self.assertEqual(request_receivers(self.bob.pk, 2), [self.bob, self.bob])
        Agent.objects.filter(pk=self.alice.pk).update(active=False)
        with self.assertRaisesMessage(ValueError, 'No specialist is available'):
            request_receivers('random', 1)
        with self.assertRaisesMessage(ValueError, 'Choose an active specialist'):
            request_receivers(self.alice.pk, 1)


@unittest.skipUnless(connections['default'].vendor == 'sqlite', 'Run with check_isolated_tests.py (in-memory SQLite only).')
class PhoneLineTests(TestCase):
    """The director's Zoom numbers: add them, test them, and see whether each line's calls reach a specialist."""
    databases = {'default', 'login_db'}
    LINE = '+441622958989'

    def setUp(self):
        patches = [mock.patch('callcentre.zoom_lines.zoom_lookup', return_value={
                       'checked': False, 'found': None, 'account': '', 'status': '', 'assignee': '', 'problem': 'no scope'}),
                   mock.patch('callcentre.sources.cached_directory', return_value=Directory()),
                   mock.patch('callcentre.sources.on_break_emails', return_value=frozenset()),
                   mock.patch('callcentre.sources.active_case_contacts', return_value=Q())]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.tina = Agent.objects.create(user=get_user_model().objects.create_user('tina'), display_name='Tina',
                                         zoom_email='tina@kbc.test', zoom_account='student')
        zoom_accounts(('student', 'Student', 'account'), ('office', 'Office', 'office-account'))

    def call(self, matched, **fields):
        call = ZoomPhoneCall.objects.create(**{
            'source_account': 'student', 'zoom_account_id': 'account', 'history_id': str(uuid.uuid4()), 'direction': 'outbound',
            'caller_number': self.LINE, 'callee_number': '+447700900001', 'started_at': timezone.now() - timedelta(minutes=5),
            'ended_at': timezone.now(), 'result': 'answered', **fields})
        if matched:
            CallMatch.objects.create(call=call, agent=self.tina, learner_email='ann@x.test')
        return call

    def line(self, **fields):
        from .zoom_lines import add
        return add({'number': self.LINE, 'account': 'student', 'label': 'Student line', **fields}, 'director')

    def give(self, agent, number):
        from .manage_views import save_agent
        return save_agent(agent, {'zoom_phone_number': number})

    def test_a_number_is_added_once_with_its_zoom_account(self):
        from .zoom_lines import add, stored
        with self.assertRaisesMessage(ValueError, 'international format'):
            add({'number': 'hello', 'account': 'student'}, 'director')
        with self.assertRaisesMessage(ValueError, 'Choose the Zoom account'):
            add({'number': self.LINE}, 'director')
        self.line(zoom_email='Student@KBC.test')
        with self.assertRaisesMessage(ValueError, 'already in the list'):
            self.line()
        with self.assertRaisesMessage(ValueError, 'already has the Zoom user email'):
            add({'number': '+441622958990', 'account': 'student', 'zoom_email': 'student@kbc.test'}, 'director')
        self.assertEqual([(line['number'], line['account'], line['zoom_email']) for line in stored()],
                         [(self.LINE, 'student', 'student@kbc.test')])

    def test_a_specialist_gets_one_listed_number_and_takes_its_zoom_account(self):
        from .zoom_lines import add
        self.line()
        add({'number': '+441622958955', 'account': 'office'}, 'director')
        with self.assertRaisesMessage(ValueError, 'Phone numbers list'):
            self.give(self.tina, '+441622000000')
        self.assertEqual(self.give(self.tina, '+441622958955').zoom_account, 'office')   # the number's account
        self.give(self.tina, self.LINE)
        safiyah = Agent.objects.create(user=get_user_model().objects.create_user('safiyah'), display_name='Safiyah',
                                       zoom_email='safiyah@kbc.test', zoom_account='student')
        with self.assertRaisesMessage(ValueError, 'Tina already has +441622958989: one number per specialist'):
            self.give(safiyah, self.LINE)

    def test_a_call_on_a_listed_line_is_its_specialists_whatever_email_zoom_shows(self):
        from .services import match_call
        self.line()
        self.give(self.tina, self.LINE)
        ann = CaseTicket.objects.create(source_type='epa', reason_key='epa:ann', learner_email='ann@x.test', learner_name='Ann',
                                        learner_phone='+447700900001', due_at=timezone.now() + timedelta(days=2))
        CaseTicket.objects.filter(pk=ann.pk).update(created_at=timezone.now() - timedelta(hours=1))
        CallIntent.objects.filter(pk=create_intent(ann.pk, self.tina).pk).update(created_at=timezone.now() - timedelta(minutes=6))
        # Zoom names a team user, not Tina's sign-in email: the line still says it is Tina's call.
        call = self.call(matched=False, caller_email='team@zoom.test')
        self.assertEqual(match_call(call.pk).agent_id, self.tina.pk)

    def test_the_status_follows_the_lines_calls_setup_and_who_has_it(self):
        from .zoom_lines import test, update
        self.line()
        self.call(matched=False)
        self.assertEqual(test(self.LINE, 'director')['status'], 'no_agent')   # nobody has the number
        self.give(self.tina, self.LINE)
        result = test(self.LINE, 'director')
        self.assertEqual((result['status'], result['unmatched_7_days'], result['agents']), ('unmatched', 1, ['Tina']))
        CallMatch.objects.create(call=ZoomPhoneCall.objects.get(), agent=self.tina, learner_email='ann@x.test')
        self.assertEqual(test(self.LINE, 'director')['status'], 'working')
        # Zoom attaches a user to the line's calls that the number does not have yet.
        self.call(matched=True, caller_email='student@kbc.test')
        result = test(self.LINE, 'director')
        self.assertEqual(result['status'], 'check_setup')
        self.assertIn('student@kbc.test', result['warnings'][0])
        update(self.LINE, {'account': 'student', 'zoom_email': 'student@kbc.test'}, 'director')
        self.assertEqual(test(self.LINE, 'director')['status'], 'ready')   # no call since the change yet
        self.call(matched=True, caller_email='student@kbc.test', started_at=timezone.now())
        self.assertEqual(test(self.LINE, 'director')['status'], 'working')

    def test_changing_a_numbers_account_moves_its_specialist_too(self):
        from .zoom_lines import update
        self.line()
        self.give(self.tina, self.LINE)
        update(self.LINE, {'account': 'office'}, 'director')
        self.tina.refresh_from_db()
        self.assertEqual(self.tina.zoom_account, 'office')

    def test_refresh_brings_each_number_up_to_date_with_zoom_and_tests_them_all(self):
        from .zoom_lines import add, refresh, stored
        add({'number': self.LINE, 'account': 'student', 'label': 'Alice Saunders', 'from_zoom': True}, 'director')
        add({'number': '+441622958955', 'account': 'student', 'label': 'My own name'}, 'director')
        add({'number': '+441622958000', 'account': 'student'}, 'director')
        self.give(self.tina, self.LINE)
        in_zoom = {'student': [{'number': '+441622958955', 'display_name': 'Engagement Team', 'assignee': 'Team', 'status': 'normal'}],
                   'office': [{'number': self.LINE, 'display_name': 'Tina line', 'assignee': 'Tina Wright', 'status': 'normal'}]}
        with mock.patch('callcentre.zoom_accounts.zoom_numbers', side_effect=lambda key: in_zoom[key]):
            result = refresh('director')
        lines = {line['number']: line for line in stored()}
        # Zoom renamed and moved the first number; the second keeps the name typed here; the third is not in Zoom any more.
        self.assertEqual((lines[self.LINE]['label'], lines[self.LINE]['account'], lines[self.LINE]['zoom_owner']), ('Tina line', 'office', 'Tina Wright'))
        self.assertEqual((lines['+441622958955']['label'], lines['+441622958955']['zoom_name']), ('My own name', 'Engagement Team'))
        self.assertEqual(result['not_in_zoom'], ['+441622958000'])
        self.assertEqual(len(result['changes']), 2)
        self.tina.refresh_from_db()
        self.assertEqual(self.tina.zoom_account, 'office')   # the specialist follows the number
        self.assertTrue(all(line['test'] for line in lines.values()))
        self.assertEqual(lines['+441622958000']['test']['status'], 'not_found')

    def test_calls_from_before_a_change_no_longer_raise_warnings(self):
        from .zoom_lines import test, update
        self.line()
        self.give(self.tina, self.LINE)
        self.call(matched=True, caller_email='old@kbc.test', started_at=timezone.now() - timedelta(hours=2))
        self.assertIn('old@kbc.test', test(self.LINE, 'director')['warnings'][0])
        update(self.LINE, {'account': 'student', 'zoom_email': 'new@kbc.test'}, 'director')
        self.assertEqual(test(self.LINE, 'director')['warnings'], [])   # the old call was made before the change

    def test_calls_not_matched_before_a_change_are_shown_but_no_longer_count(self):
        from .zoom_lines import test, update
        self.line()
        self.give(self.tina, self.LINE)
        self.call(matched=False, started_at=timezone.now() - timedelta(hours=2))   # from the Zoom app, under the old setup
        self.assertEqual(test(self.LINE, 'director')['status'], 'unmatched')
        update(self.LINE, {'account': 'student', 'zoom_email': 'tina@kbc.test'}, 'director')
        result = test(self.LINE, 'director')
        self.assertEqual((result['status'], result['unmatched_7_days'], result['unmatched_since_change']), ('ready', 1, 0))
        self.assertTrue(result['changed_at'])
        self.call(matched=False, started_at=timezone.now())   # a new one does count
        self.assertEqual(test(self.LINE, 'director')['status'], 'unmatched')

    def test_a_number_in_use_cannot_be_removed(self):
        from .zoom_lines import remove, stored
        self.line()
        self.give(self.tina, self.LINE)
        with self.assertRaisesMessage(ValueError, 'Tina has this number'):
            remove(self.LINE, 'director')
        self.give(self.tina, '')
        remove(self.LINE, 'director')
        self.assertEqual(stored(), [])


@unittest.skipUnless(connections['default'].vendor == 'sqlite', 'Run with check_isolated_tests.py (in-memory SQLite only).')
class ZoomAccountTests(TestCase):
    """The director adds the Zoom accounts on the Zoom Phone page: the secret is kept encrypted and never sent back."""
    databases = {'default', 'login_db'}
    APP = {'label': 'Student', 'account_id': 'AbC123', 'client_id': 'client_1', 'client_secret': 'top-secret-9f2a'}

    def setUp(self):
        from cryptography.fernet import Fernet
        patch = mock.patch.dict('os.environ', {'ZOOM_SECRETS_KEY': Fernet.generate_key().decode()})
        patch.start()
        self.addCleanup(patch.stop)

    def test_an_account_is_saved_with_its_secret_encrypted_and_never_shown(self):
        from .zoom_accounts import add, public, stored
        from .zoom_phone import account_config, account_labels, validate_config
        add(self.APP, 'director')
        account, = stored()
        self.assertNotIn('top-secret', str(account))
        self.assertEqual((public(account)['secret_end'], 'secret' in public(account)), ('9f2a', False))
        self.assertEqual(account_labels(), {'student': 'Student'})
        self.assertEqual(account_config('student')['client_secret'], 'top-secret-9f2a')
        self.assertEqual(validate_config('student')['account_id'], 'AbC123')

    def test_without_the_servers_key_nothing_is_saved_and_the_page_is_told_why(self):
        from .errors import FieldError
        from .zoom_accounts import add, stored
        with mock.patch.dict('os.environ', {'ZOOM_SECRETS_KEY': ''}):
            with self.assertRaisesMessage(FieldError, 'ZOOM_SECRETS_KEY is missing') as raised:
                add(self.APP, 'director')
        self.assertEqual((raised.exception.field, stored()), ('client_secret', []))

    def test_each_mistake_names_its_field(self):
        from .errors import FieldError
        from .zoom_accounts import add
        for field, value, message in (('label', '', 'Enter the name'), ('account_id', 'has spaces', 'does not look like'),
                                      ('client_secret', '', 'Enter the Client Secret')):
            with self.assertRaisesMessage(FieldError, message) as raised:
                add({**self.APP, field: value}, 'director')
            self.assertEqual(raised.exception.field, field)
        add(self.APP, 'director')
        with self.assertRaisesMessage(FieldError, 'already uses this Account ID') as raised:
            add({**self.APP, 'label': 'Again'}, 'director')
        self.assertEqual(raised.exception.field, 'account_id')

    def test_an_account_synced_before_gets_its_call_history_back(self):
        from .zoom_accounts import add, stored
        ZoomSyncState.objects.create(source_account='office', zoom_account_id='Off1ce')
        ZoomSyncState.objects.create(source_account='finance', zoom_account_id='0ther')
        add({**self.APP, 'label': 'Accounts team', 'account_id': 'Off1ce'}, 'director')
        add({**self.APP, 'label': 'Finance', 'account_id': 'New1'}, 'director')
        # Finance is new: it never takes the key another Zoom account's calls were synced under.
        self.assertEqual([account['key'] for account in stored()], ['office', 'finance_2'])

    def test_an_edit_keeps_the_secret_unless_a_new_one_is_given(self):
        from .zoom_accounts import add, update
        from .zoom_phone import account_config
        add(self.APP, 'director')
        update('student', {'label': 'Students', 'client_id': 'client_2', 'client_secret': ''}, 'director')
        self.assertEqual(account_config('student'), {'account_id': 'AbC123', 'client_id': 'client_2', 'client_secret': 'top-secret-9f2a'})
        update('student', {'label': 'Students', 'client_id': 'client_2', 'client_secret': 'new-secret'}, 'director')
        self.assertEqual(account_config('student')['client_secret'], 'new-secret')

    def test_an_account_with_numbers_on_it_cannot_be_removed(self):
        from .zoom_accounts import add, remove, stored
        from .zoom_lines import add as add_line
        add(self.APP, 'director')
        add_line({'number': '+441622958989', 'account': 'student'}, 'director')
        with self.assertRaisesMessage(ValueError, '+441622958989'):
            remove('student', 'director')
        self.assertEqual(len(stored()), 1)

    def test_the_test_names_the_field_or_the_missing_zoom_scope(self):
        from .zoom_accounts import add, test

        class Response:
            def __init__(self, status, payload):
                self.status_code, self.ok, self.payload = status, status < 400, payload

            def json(self):
                return self.payload

            def close(self):
                pass

        add(self.APP, 'director')
        refused = {'field': 'client_id', 'message': 'Zoom does not accept the Client ID and Client Secret together.'}
        with mock.patch('callcentre.zoom_accounts._sign_in', return_value=(None, refused)):
            result = test('student', 'director')
        self.assertEqual((result['status'], result['problem']['field']), ('failed', 'client_id'))
        client = mock.Mock()
        client.api_get.side_effect = [Response(200, {}), Response(200, {}), Response(400, {
            'code': 4711, 'message': 'Invalid access token, does not contain scopes:[phone:read:list_numbers:admin].'}), Response(200, {})]
        with mock.patch('callcentre.zoom_accounts._sign_in', return_value=(client, None)):
            result = test('student', 'director')
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['checks'][2]['scopes'], ['phone:read:list_numbers:admin'])
        self.assertIn('phone:read:list_numbers:admin', result['checks'][2]['message'])
        # Zoom's token lists the granted scopes: the Zoom status needs one of them.
        client = mock.Mock(scopes=frozenset({'phone:read:list_call_logs:admin', 'user:read:presence_status:admin'}))
        client.api_get.return_value = Response(200, {})
        with mock.patch('callcentre.zoom_accounts._sign_in', return_value=(client, None)):
            result = test('student', 'director')
        found = {check['name']: check for check in result['checks']}
        self.assertEqual((result['status'], found['presence']['ok']), ('working', True))
        client.scopes = frozenset({'phone:read:list_call_logs:admin'})
        with mock.patch('callcentre.zoom_accounts._sign_in', return_value=(client, None)):
            result = test('student', 'director')
        found = {check['name']: check for check in result['checks']}
        self.assertEqual((result['status'], found['presence']['scopes']), ('partial', ['user:read:presence_status:admin']))

    def test_an_unexpected_server_error_reaches_the_page_with_a_reference(self):
        import json
        from django.test import RequestFactory
        from .views import authenticated

        @authenticated
        def broken(request):
            raise RuntimeError('boom')
        request = RequestFactory().get('/api/callcentre/broken/')
        request.user = get_user_model().objects.create_user('someone')
        with mock.patch('callcentre.views.refused', return_value=None), self.assertLogs('callcentre.views', 'ERROR') as logged, \
                self.settings(DEBUG=True):
            response = broken(request)
        data = json.loads(response.content)
        self.assertEqual(response.status_code, 500)
        self.assertIn(data['reference'], logged.output[0])
        self.assertIn('RuntimeError: boom', data['debug']['error'])
        self.assertIn('in broken', data['debug']['where'])

    def test_the_accounts_numbers_are_listed_with_their_zoom_owner_and_whether_they_are_in_our_list(self):
        from .zoom_accounts import add, numbers
        from .zoom_lines import add as add_line

        class Response:
            ok, status_code = True, 200

            def __init__(self, payload):
                self.payload = payload

            def json(self):
                return self.payload

            def close(self):
                pass

        add(self.APP, 'director')
        add_line({'number': '+441622958989', 'account': 'student'}, 'director')
        pages = [Response({'next_page_token': 'next', 'phone_numbers': [
                     {'number': '+44 1622 958989', 'display_name': 'Student line', 'status': 'normal',
                      'assignee': {'id': 'u1', 'name': 'Team', 'type': 'user', 'extension_number': 801}}]}),
                 Response({'next_page_token': '', 'phone_numbers': [{'number': '+441622958955', 'status': 'normal'}]}),
                 Response({'policy': {'auto_call_recording': {'enable': True, 'recording_calls': 'both', 'recording_transcription': True}}})]
        with mock.patch('callcentre.zoom_phone.ZoomClient.api_get', side_effect=pages) as api_get:
            found = numbers('student')
        self.assertEqual(api_get.call_args_list[1].kwargs['params']['next_page_token'], 'next')   # every page is read
        self.assertEqual([(item['number'], item['listed'], item['assignee'], item['extension']) for item in found],
                         [('+441622958955', False, '', ''), ('+441622958989', True, 'Team', '801')])
        self.assertEqual(api_get.call_args_list[2].args[0], '/phone/users/u1')
        self.assertEqual((found[1]['recording']['state'], found[1]['recording']['calls'], found[1]['recording']['transcription']),
                         ('on', 'all calls', True))
        self.assertEqual(found[0]['recording']['state'], 'not_user')   # nobody has it in Zoom

    def test_a_missing_phone_users_scope_is_named_once_for_every_number(self):
        from .zoom_accounts import add, numbers

        class Response:
            def __init__(self, status, payload):
                self.status_code, self.ok, self.payload = status, status < 400, payload

            def json(self):
                return self.payload

            def close(self):
                pass

        add(self.APP, 'director')
        owned = [{'number': f'+44162295890{n}', 'assignee': {'id': f'u{n}', 'name': f'User {n}', 'type': 'user'}} for n in (1, 2)]
        pages = [Response(200, {'phone_numbers': owned}),
                 Response(400, {'code': 4711, 'message': 'Invalid access token, does not contain scopes:[phone:read:user:admin].'})]
        with mock.patch('callcentre.zoom_phone.ZoomClient.api_get', side_effect=pages) as api_get:
            found = numbers('student')
        self.assertEqual(api_get.call_count, 2)   # asked once, not once per user
        self.assertEqual({item['recording']['reason'] for item in found},
                         {'The Zoom app needs the scope phone:read:user:admin to read it.'})


@unittest.skipUnless(connections['default'].vendor == 'sqlite', 'Run with check_isolated_tests.py (in-memory SQLite only).')
class ZoomWebhookTests(TestCase):
    """Zoom's webhooks: only a request signed with the account's Secret Token is answered, and a phone event asks the
    worker for a quick call sync."""
    databases = {'default', 'login_db'}
    TOKEN = 'webhook_token_1234'

    def setUp(self):
        from cryptography.fernet import Fernet
        from .zoom_accounts import add
        patch = mock.patch.dict('os.environ', {'ZOOM_SECRETS_KEY': Fernet.generate_key().decode()})
        patch.start()
        self.addCleanup(patch.stop)
        add({**ZoomAccountTests.APP, 'webhook_secret': self.TOKEN}, 'director')

    def send(self, payload, token=TOKEN, stamp=None, key='student'):
        import hashlib
        import hmac
        import json
        import time as clock
        body = json.dumps(payload)
        stamp = str(int(clock.time()) if stamp is None else stamp)
        signature = 'v0=' + hmac.new(token.encode(), f'v0:{stamp}:{body}'.encode(), hashlib.sha256).hexdigest()
        return self.client.post(f'/api/zoom-webhook/{key}/', body, content_type='application/json',
                                headers={'x-zm-request-timestamp': stamp, 'x-zm-signature': signature})

    def test_zoom_validates_the_url_with_the_secret_token(self):
        import hashlib
        import hmac
        from .zoom_accounts import public, stored
        response = self.send({'event': 'endpoint.url_validation', 'payload': {'plainToken': 'abc'}})
        self.assertEqual(response.status_code, 200)   # no session needed
        self.assertEqual(response.json(), {'plainToken': 'abc',
                                           'encryptedToken': hmac.new(self.TOKEN.encode(), b'abc', hashlib.sha256).hexdigest()})
        account = public(stored()[0])
        self.assertNotIn(self.TOKEN, str(stored()))
        self.assertEqual((account['webhook_end'], bool(account['webhook']['validated_at'])), ('1234', True))

    def test_a_phone_event_asks_for_a_quick_call_sync(self):
        from .cycle_requests import call_sync_requested
        before = timezone.now() - timedelta(seconds=1)
        response = self.send({'event': 'phone.caller_call_log_completed', 'payload': {}})
        self.assertEqual((response.status_code, response.json()['queued']), (200, True))
        self.assertTrue(call_sync_requested(before))

    def test_events_that_are_not_a_call_ending_do_not_read_the_call_history(self):
        from .cycle_requests import ZOOM_CHECK_REQUEST, call_sync_requested, requested
        before = timezone.now() - timedelta(seconds=1)
        self.assertFalse(self.send({'event': 'phone.caller_ringing', 'payload': {}}).json()['queued'])   # live calls only
        # Something else changed in Zoom: the numbers are checked, once within the hour.
        self.assertEqual([self.send({'event': event, 'payload': {}}).json()['queued'] for event in ('phone.sms_sent', 'phone.fax_log_deleted')],
                         [True, False])
        self.assertFalse(call_sync_requested(before))
        self.assertTrue(requested(ZOOM_CHECK_REQUEST, before))

    def test_a_request_not_signed_with_the_token_is_refused_and_the_reason_kept(self):
        from .cycle_requests import call_sync_requested
        from .zoom_accounts import public, stored
        before = timezone.now() - timedelta(seconds=1)
        self.assertEqual(self.send({'event': 'phone.caller_ended'}, token='wrong').status_code, 401)
        self.assertEqual(self.send({'event': 'phone.caller_ended'}, stamp=1).status_code, 401)   # an old request replayed
        self.assertEqual(self.send({'event': 'phone.caller_ended'}, key='nobody').status_code, 404)
        self.assertFalse(call_sync_requested(before))
        self.assertIn('too old', public(stored()[0])['webhook']['rejected'])

    def test_the_token_is_kept_when_left_empty_and_can_be_turned_off(self):
        from .zoom_accounts import stored, update
        update('student', {'label': 'Student', 'client_id': 'client_1'}, 'director')
        self.assertEqual(stored()[0]['webhook_end'], '1234')
        update('student', {'label': 'Student', 'client_id': 'client_1', 'remove_webhook': 'true'}, 'director')
        self.assertNotIn('webhook_secret', stored()[0])
        self.assertEqual(self.send({'event': 'phone.caller_ended'}).status_code, 401)
