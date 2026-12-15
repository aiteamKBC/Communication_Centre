"""Recurring learner and employer feedback calls, using existing cases/events (no source DB writes).

One open case per learner (``learner_satisfaction``) and per employer (``employer_feedback``: a line
manager from Aptem, with their learners listed); completed cycles remain separate, immutable history.
Only an explicit feedback completion (after a call; one Zoom reports as not answered is flagged), or closing a review
that cannot be done (wrong number, refused, unreachable), starts the three-calendar-month clock.
"""
import calendar
import hashlib

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .access import is_director
from .call_scope import system_case_calls
from .db import DB
from .learners import program_status
from .models import CallIntent, CaseTicket, CycleState
from .rules import LONDON, due_at, parse_moment
from .services import Conflict, can_work, close, event, latest_press, release_fields

SOURCE = 'learner_satisfaction'
EMPLOYER = 'employer_feedback'


def next_review_at(completed_at):
    local = completed_at.astimezone(LONDON)
    month_index = local.year * 12 + local.month - 1 + 3
    year, month = divmod(month_index, 12)
    month += 1
    return local.replace(year=year, month=month, day=min(local.day, calendar.monthrange(year, month)[1]))


def eligible(person):
    # Only Active (including Delivery, the LMS's equivalent active state).
    # Explicit confirmations only. Suspected test names are not evidence of a test account.
    confirmed = set(getattr(settings, 'CALLCENTRE_CONFIRMED_TEST_IDENTIFIERS', []))
    return (program_status(person['programme_status']) == 'active'
            and not confirmed.intersection(person['identifiers']))


def cycle_start(ticket):
    """When a finished review's three-month clock started: completed feedback, or closing it without."""
    value = ticket.source_data.get('last_completed_at') or ticket.source_data.get('last_closed_at')
    return parse_moment(value) if value else None


def cycle_due(ticket, now):
    if ticket.status != 'resolved':
        return False
    start = cycle_start(ticket)
    return bool(start and next_review_at(start) <= now)


def callable_from(previous, now):
    """A new review can be called straight away; its SLA runs from then (``rules.SLA_DAYS``)."""
    # A review that became due while the person was not eligible (e.g. on a break) starts now, not in the past.
    return max(next_review_at(cycle_start(previous)), now) if previous else now


@transaction.atomic(using=DB)
def generate(people, now=None):
    if not getattr(people, 'sources_complete', False):
        return {'skipped': 'Both learner sources must load successfully; existing cases retained.'}
    now = now or timezone.now()
    # Serialize every caller, including the dedicated refresh command, without schema changes.
    CycleState.objects.get_or_create(name=SOURCE)
    CycleState.objects.select_for_update().get(name=SOURCE)
    # Lock the case snapshots too: a concurrent completed review must not be overwritten
    # by the contact refresh or eligibility update at the end of this transaction.
    existing = list(CaseTicket.objects.select_for_update().filter(source_type=SOURCE).order_by('pk'))
    index = {}
    for ticket in existing:
        for identity in ticket.source_data.get('identifiers', []):
            index.setdefault(identity, set()).add(ticket.pk)
    by_pk = {ticket.pk: ticket for ticket in existing}
    seen, conflicts = set(), 0
    counts = {'created': 0, 'renewed': 0, 'eligible': 0}
    updates = {}
    # An ambiguous source identity must not merge people or randomly choose the first row.
    frequencies = {}
    for person in people.satisfaction:
        for identity in person['identifiers']:
            frequencies[identity] = frequencies.get(identity, 0) + 1
    for person in people.satisfaction:
        ids = person['identifiers']
        matches = set().union(*(index.get(identity, set()) for identity in ids)) if ids else set()
        matched = [by_pk[pk] for pk in matches]
        active = [item for item in matched if item.status != 'resolved']
        if not ids or len(active) > 1 or any(frequencies[identity] > 1 for identity in ids):
            conflicts += 1
            seen.update(matches)  # retain existing state rather than guess a new identity
            continue
        ticket = (active[0] if active else max(matched, key=lambda item: item.resolved_at or item.created_at)
                  if matched else None)
        seen.update(matches)
        allowed = eligible(person)
        if not ticket and not allowed:
            continue
        counts['eligible'] += int(allowed)
        renew = ticket is not None and allowed and cycle_due(ticket, now)
        if ticket is None or renew:
            previous = ticket
            key = (f'{SOURCE}:after:{previous.pk}' if previous else
                   SOURCE + ':' + hashlib.sha256(ids[0].encode()).hexdigest())
            inherited_ids = previous.source_data.get('identifiers', []) if previous else []
            identifiers = sorted(set(inherited_ids) | set(ids))
            due = due_at(SOURCE, callable_from(previous, now))
            ticket, fresh = CaseTicket.objects.get_or_create(reason_key=key, defaults={
                **person['profile'], 'source_type': SOURCE, 'due_at': due,
                'source_data': {'identifiers': identifiers, 'eligible': allowed,
                                'previous_case_id': previous.pk if previous else None},
            })
            if fresh:
                counts['created'] += 1
                counts['renewed'] += int(renew)
                event(ticket, 'created', {'source': SOURCE, 'reason': 'Quarterly learner satisfaction review',
                                          'previous_case_id': previous.pk if previous else None})
            by_pk[ticket.pk] = ticket
        if ticket.status == 'resolved':
            continue  # history, including its contact snapshot and reporting dates, stays unchanged
        seen.add(ticket.pk)
        old_eligible = ticket.source_data.get('eligible', True)
        identifiers = sorted(set(ticket.source_data.get('identifiers', [])) | set(ids))
        ticket.source_data = {**ticket.source_data, 'identifiers': identifiers, 'eligible': allowed,
                              'programme_status': person['programme_status'], 'status_source': person['status_source']}
        if person.get('person_id'):
            ticket.source_data['person_id'] = person['person_id']
            ticket.source_data['contact_sources'] = person.get('provenance', {})
        for name, value in person['profile'].items():
            setattr(ticket, name, value)
        if not allowed and old_eligible:
            release_fields(ticket)
            event(ticket, 'satisfaction_ineligible', {'programme_status': person['programme_status']})
        ticket.updated_at = now
        updates[ticket.pk] = ticket
        for identity in identifiers:
            index.setdefault(identity, set()).add(ticket.pk)
    # A successful full snapshot can hide leavers, without resolving or deleting their history.
    for ticket in existing:
        if ticket.pk not in seen and ticket.status != 'resolved' and ticket.source_data.get('eligible', True):
            ticket.source_data = {**ticket.source_data, 'eligible': False}
            release_fields(ticket)
            ticket.updated_at = now
            updates[ticket.pk] = ticket
            event(ticket, 'satisfaction_ineligible', {'reason': 'Not in current learner directory'})
    CaseTicket.objects.bulk_update(list(updates.values()), [
        'learner_email', 'learner_name', 'learner_phone', 'coach', 'organisation', 'programme',
        'manager_name', 'manager_email', 'source_data', 'claimed_by', 'claimed_at', 'last_activity_at', 'updated_at'], batch_size=100)
    counts['identity_conflicts'] = conflicts
    CycleState.objects.filter(name=SOURCE).update(last_success_at=now, details=counts)
    return counts


def employer_contacts(people):
    """{manager email: (case fields, learners)}: each line manager with the learners satisfaction calls cover.

    A manager whose learners have all left, are on a break or are confirmed test accounts is not called.
    """
    current = {person['profile']['learner_email'] for person in people.satisfaction if eligible(person)}
    contacts = {}
    for manager, emails in people.managers.items():
        learners = [people[email] for email in emails if email in current]
        if not learners:
            continue
        name = next((item['manager_name'] for item in learners if item['manager_name']), '') or manager
        profile = {'learner_email': manager, 'learner_name': name[:255], 'manager_email': manager, 'manager_name': name[:255],
                   'learner_phone': people.manager_phones.get(manager, ''),
                   'organisation': ', '.join(sorted({item['organisation'] for item in learners} - {''}))[:255]}
        listed = sorted(({'name': item['learner_name'] or item['learner_email'], 'email': item['learner_email'],
                          'programme': item['programme']} for item in learners), key=lambda item: item['name'].casefold())
        contacts[manager] = (profile, listed)
    return contacts


@transaction.atomic(using=DB)
def generate_employers(people, now=None):
    """One open feedback call per employer; due again three months after the last completed one."""
    if not getattr(people, 'sources_complete', False):
        return {'skipped': 'Both learner sources must load successfully; existing cases retained.'}
    now = now or timezone.now()
    CycleState.objects.get_or_create(name=EMPLOYER)
    CycleState.objects.select_for_update().get(name=EMPLOYER)
    latest = {}
    for ticket in CaseTicket.objects.select_for_update().filter(source_type=EMPLOYER).order_by('pk'):
        latest[ticket.manager_email] = ticket   # a renewal is newer than the cycle it follows
    contacts = employer_contacts(people)
    counts = {'created': 0, 'renewed': 0, 'employers': len(contacts)}
    for manager, (profile, listed) in contacts.items():
        ticket = latest.get(manager)
        if ticket is None or cycle_due(ticket, now):
            previous = ticket
            key = (f'{EMPLOYER}:after:{previous.pk}' if previous else
                   f'{EMPLOYER}:' + hashlib.sha256(manager.encode()).hexdigest())
            due = due_at(EMPLOYER, callable_from(previous, now))
            ticket, fresh = CaseTicket.objects.get_or_create(reason_key=key, defaults={
                **profile, 'source_type': EMPLOYER, 'due_at': due,
                'source_data': {'eligible': True, 'learners': listed, 'previous_case_id': previous.pk if previous else None},
            })
            if fresh:
                counts['created'] += 1
                counts['renewed'] += int(previous is not None)
                event(ticket, 'created', {'source': EMPLOYER, 'reason': 'Quarterly employer feedback call',
                                          'previous_case_id': previous.pk if previous else None})
            latest[manager] = ticket
        if ticket.status == 'resolved':
            continue   # completed: hidden until the next cycle is due
        for name, value in profile.items():
            setattr(ticket, name, value)
        ticket.source_data = {**ticket.source_data, 'eligible': True, 'learners': listed}
        ticket.save(update_fields=[*profile, 'source_data', 'updated_at'])
    # An employer with no current learner drops off the list; their history stays.
    for manager, ticket in latest.items():
        if manager not in contacts and ticket.status != 'resolved' and ticket.source_data.get('eligible', True):
            ticket.source_data = {**ticket.source_data, 'eligible': False}
            release_fields(ticket)
            ticket.save()
            event(ticket, 'satisfaction_ineligible', {'reason': 'No current learners'})
    CycleState.objects.filter(name=EMPLOYER).update(last_success_at=now, details=counts)
    return counts


def clean_rating(value, what='a satisfaction score'):
    if type(value) is not int or value not in range(1, 6):
        raise ValueError(f'Choose {what} from 1 to 5.')
    return value


def clean_feedback(score, problem, action, note):
    """The employer feedback form's fields, checked; raises ValueError with what to fix."""
    clean_rating(score)
    note, problem, action = (str(value or '').strip() for value in (note, problem, action))
    if len(note) < 10 or not action or not problem:
        raise ValueError('Record the feedback, any issue (or None) and the agreed action (or No action needed).')
    if any(len(value) > 3500 for value in (note, problem, action)):
        raise ValueError('Each feedback field must be at most 3500 characters.')
    return {'score': score, 'problem': problem, 'agreed_action': action, 'note': note}


# The learner's review: a rating out of 5 and what they said for each of their tutor, their coach, the curriculum and
# the course overall (the overall rating is the review's ``score``, the overall words its ``note``). On a call the
# tutor and coach are the call's questions; one the learner would not give feedback on now has no rating
# (``tutor_declined``/``coach_declined``) and its reason as its words.
LEARNER_TEXTS = (('tutor', 'their tutor'), ('coach', 'their coach'), ('curriculum', 'the curriculum'), ('note', 'the course overall'))
LEARNER_RATINGS = ('tutor_rating', 'coach_rating', 'curriculum_rating')
FORM_KEYS = ('score', 'problem', 'agreed_action', 'note', 'tutor', 'coach', 'curriculum') + LEARNER_RATINGS
DECLINED_KEYS = ('tutor_declined', 'coach_declined')


def clean_learner_feedback(form):
    """The learner review's fields, checked; raises ValueError with what to fix."""
    fields = {'score': clean_rating(form.get('score'))}
    for key, about in LEARNER_TEXTS:
        text = str(form.get(key) or '').strip()
        if len(text) < (10 if key == 'note' else 2):
            raise ValueError(f'Write what they said about {about}.')
        if len(text) > 3500:
            raise ValueError('Each feedback field must be at most 3500 characters.')
        fields[key] = text
    for key in LEARNER_RATINGS:
        subject = key.split('_')[0]
        if form.get(key) is None and form.get(f'{subject}_declined') is True:
            continue
        fields[key] = clean_rating(form.get(key), f'a rating for the {subject}')
    return fields


def clean_form(source_type, form):
    """A review's feedback form, checked for its kind: the employer's (score, issue, action, what they said) or the
    learner's (score; tutor, coach, curriculum and overall)."""
    if source_type == EMPLOYER:
        return clean_feedback(form.get('score'), form.get('problem'), form.get('agreed_action'), form.get('note'))
    return clean_learner_feedback(form)


COMPLETED = ('learner_feedback_completed', 'employer_feedback_completed')


@transaction.atomic(using=DB)
def complete(ticket_id, user, form, acting_agent=None):
    """Complete the review now, like any outcome; nobody waits for Zoom. The feedback goes with the last Call press for
    the review, never an earlier call. When Zoom has reported that call it is recorded with it; otherwise the review is
    completed without a call and the call is attached when Zoom reports it (``apply_pending_feedback``). Zoom never
    refuses feedback: a call it reports as not answered is flagged (``flag_unanswered``).
    ``form`` is the review's fields (``clean_form``). Returns True when the call was attached now."""
    ticket = CaseTicket.objects.select_for_update().get(pk=ticket_id)
    agent = can_work(ticket, user, acting_agent=acting_agent)
    if ticket.source_type not in (SOURCE, EMPLOYER) or ticket.archived or not ticket.source_data.get('eligible', True):
        raise Conflict('This is not an active satisfaction case.')
    if ticket.status == 'resolved':
        raise Conflict('This satisfaction review has already been completed.')
    fields = clean_form(ticket.source_type, form)
    actor = None if agent else user.get_username()
    intent = latest_press(ticket, agent)
    link = (system_case_calls(ticket.calls.all()).select_related('match__call', 'match__agent')
            .filter(match__call_id=intent.matched_call_id).first() if intent and intent.matched_call_id else None)
    if link and link.processed_result:
        record_feedback(ticket, agent, actor, fields, link.match.call)
        flag_unanswered(ticket, link.match)
        return True
    record_feedback(ticket, agent, actor, fields, None, intent=intent)
    return False


def record_feedback(ticket, agent, actor, fields, call, intent=None):
    """Complete a locked review with its feedback, given on ``call``; the next review is due in three months. Without
    ``call`` (Zoom has not reported one) ``intent`` is the Call press whose call is attached when Zoom reports it."""
    now = timezone.now()
    feedback = {**fields, 'completed_at': now.isoformat(), 'call_id': call.pk if call else None, 'next_due_at': next_review_at(now).isoformat()}
    if not call:
        feedback['without_call'] = True
        if intent:
            feedback['intent_id'] = intent.pk
    ticket.source_data = {**ticket.source_data, 'feedback': feedback, 'last_completed_at': now.isoformat(),
                          'next_due_at': feedback['next_due_at']}
    kind = 'employer_feedback_completed' if ticket.source_type == EMPLOYER else 'learner_feedback_completed'
    event(ticket, kind, feedback, agent, actor, call=call)
    close(ticket, agent, 'agent', kind, feedback, actor)


def flag_unanswered(ticket, match):
    """Feedback was saved on a call Zoom reports as not answered (e.g. cut off): kept, and flagged for a manager to check."""
    if match.call.result != 'answered':
        event(ticket, 'feedback_call_mismatch', {'result': match.call.result}, match.agent, call=match.call)


def apply_pending_feedback(ticket, match):
    """Attach this call to the feedback already completed for its Call press (flagged if Zoom reports it not answered),
    or complete a review whose feedback was held for Zoom before feedback was completed straight away."""
    if ticket.source_type not in (SOURCE, EMPLOYER):
        return
    if ticket.events.filter(kind__in=COMPLETED, call=match.call).exists():
        # Zoom changed the result of the call the feedback was given on (e.g. answered, now cut off): check it again.
        flag_unanswered(ticket, match)
        return
    intent = CallIntent.objects.filter(matched_call=match.call).first()
    if not intent:
        return
    done = ticket.events.filter(kind__in=COMPLETED, data__intent_id=intent.pk, call__isnull=True).order_by('-id').first()
    if done:
        if ticket.events.filter(kind='feedback_call_linked', data__feedback_event=done.pk).exists():
            return
        feedback = ticket.source_data.get('feedback') or {}
        if feedback.get('intent_id') == intent.pk:
            ticket.source_data = {**ticket.source_data, 'feedback': {**feedback, 'call_id': match.call.pk, 'without_call': False}}
            ticket.save(update_fields=['source_data'])
        event(ticket, 'feedback_call_linked', {'result': match.call.result, 'feedback_event': done.pk}, match.agent, call=match.call)
        flag_unanswered(ticket, match)
        return
    if ticket.status == 'resolved':
        return
    pending = ticket.events.filter(kind='feedback_pending', data__intent_id=intent.pk).order_by('-id').first()
    if not pending:
        return
    call = match.call
    if call.result != 'answered' or call.started_at < (ticket.evidence_after or ticket.created_at):
        event(ticket, 'feedback_pending_dropped', {'reason': 'Zoom did not report an answered call.', 'pending_event': pending.pk},
              match.agent, call=call)
        return
    fields = {key: pending.data[key] for key in FORM_KEYS if key in pending.data}
    record_feedback(ticket, match.agent, None, fields, call)


def held_feedback(ticket):
    """Feedback given before Zoom reported its call, for an open review: ``held`` while it waits for Zoom, ``dropped``
    when Zoom reported the call not answered. None when nothing is waiting (or the review is closed)."""
    if ticket.source_type not in (SOURCE, EMPLOYER) or ticket.status == 'resolved':
        return None
    latest = ticket.events.filter(kind__in=('feedback_pending', 'feedback_pending_dropped'),
                                  created_at__gte=ticket.evidence_after or ticket.created_at).order_by('-id').first()
    if not latest:
        return None
    return {'state': 'held' if latest.kind == 'feedback_pending' else 'dropped', 'at': latest.created_at,
            'by': latest.actor, 'reason': str(latest.data.get('reason') or '')}


CLOSE_REASONS = {'wrong_number': 'Wrong number', 'refused': 'Refused feedback', 'unreachable': 'Could not be reached'}


@transaction.atomic(using=DB)
def close_without_feedback(ticket_id, user, reason, note, acting_agent=None, on_call=False):
    """The specialist (or a manager) closes a review that cannot be done; the next one is due three months later,
    like completed feedback. ``on_call``: saved with the call it was declined on (``services.save_call``), which is the
    call this cycle even before Zoom reports it."""
    ticket = CaseTicket.objects.select_for_update().get(pk=ticket_id)
    agent = can_work(ticket, user, acting_agent=acting_agent)
    # A specialist closes a review only after trying to call in this cycle; a manager may close it outright.
    if not on_call and not is_director(user) and not system_case_calls(ticket.calls.all()).filter(
            match__call__started_at__gte=ticket.evidence_after or ticket.created_at).exists():
        raise ValueError('Call them first: a review is closed without feedback only after a call in this cycle.')
    if ticket.source_type not in (SOURCE, EMPLOYER) or ticket.archived:
        raise Conflict('This is not a satisfaction review.')
    if ticket.status == 'resolved':
        raise Conflict('This satisfaction review is already closed.')
    note = str(note or '').strip()
    if reason not in CLOSE_REASONS or not note:
        raise ValueError('Choose why the review cannot be done and add a note.')
    now = timezone.now()
    closed = {'reason': reason, 'note': note[:3500], 'closed_at': now.isoformat(), 'next_due_at': next_review_at(now).isoformat()}
    ticket.source_data = {**ticket.source_data, 'closed_without_feedback': closed, 'last_closed_at': now.isoformat(),
                          'next_due_at': closed['next_due_at']}
    close(ticket, agent, 'agent', 'closed_without_feedback', closed, None if agent else user.get_username())
    return ticket
