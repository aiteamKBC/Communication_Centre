import logging
import uuid
from datetime import datetime, time, timedelta

from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, transaction
from django.db.models import Q
from django.utils import timezone

from .access import is_director
from .allocation import learner_owner, manager_owners, owners
from .call_log import ZOOM_WAIT
from .call_scope import system_case_calls, system_matches
from .db import DB
from .delegation import cover_of, work_rule
from .do_not_call import emails as do_not_call_emails
from .employer_desk import EMPLOYER, SATISFACTION, assigned_agent, given_apart, optional, scope_error, specialists
from .models import Agent, CallIntent, CallMatch, CaseCall, CaseTicket, TicketEvent, ZoomPhoneCall
from .recall import MAX_RECALLS, can_recall, states as recall_states
from .rules import (FAILED_RESULTS, LONDON, OPTIONS, PROMISES, SATISFACTION_TYPES, SPECIALIST_CLOSES, waiting_on_support,
                    add_workdays, case_kind, email_key, normalize_phone, parse_moment, promise_deadline, same_contact, working_day)
from .voicemail_calls import SPECIALIST, effective_result, mark as mark_voicemail
from .zoom_views import current_account_filter

logger = logging.getLogger(__name__)


class Conflict(ValueError):
    pass


def call_contact(ticket, role=''):
    """The phone/email used for a call; missing employer signatures are employer contacts."""
    data = ticket.source_data if isinstance(ticket.source_data, dict) else {}
    if ticket.source_type == 'signature' and data.get('employer_signature_missing') and role != 'learner':
        from .employer_check import manager_phone
        return email_key(ticket.manager_email), normalize_phone(manager_phone(ticket))
    return ticket.learner_email, normalize_phone(ticket.learner_phone)


def agent_for(user):
    return Agent.objects.filter(user=user, active=True, user__is_active=True).first()


def operating_agent(user, agent_id=None):
    """Resolve the Zoom identity an operator is authorized to use."""
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied('An active signed-in account is required.')
    own = agent_for(user)
    if is_director(user):
        if not agent_id:
            return own
        agent = Agent.objects.filter(pk=agent_id, active=True, user__is_active=True).first()
        if not agent:
            raise PermissionDenied('Choose an active Zoom account.')
        return agent
    if agent_id and (not own or own.pk != agent_id):
        raise PermissionDenied('You cannot operate another Zoom account.')
    return own


def event(ticket, kind, data=None, agent=None, actor=None, call=None):
    who = actor or (agent.display_name if agent else 'System')
    entry = TicketEvent.objects.create(ticket=ticket, kind=kind, data=data or {}, agent=agent, actor=who, call=call)
    CaseTicket.objects.filter(pk=ticket.pk).update(last_actor=who, last_action_at=entry.created_at)
    return entry


FORM_SAVED = 'form_saved'
# A satisfaction review on an answered call: its feedback, given on the call; or the learner declined to give it.
# Nothing else completes or skips it on an answered call (save_call): the specialist always asks.
FEEDBACK, DECLINED = 'feedback', 'declined'
ASK_FOR_FEEDBACK = ('They answered: ask for their satisfaction feedback and fill it in, or record that they declined '
                    'or asked to give it another time.')
# What each kind of case asks the learner about when it is discussed on an answered call: a rating out of 5 and what
# they said. Asked once per call, however many cases share it (three missed lectures and a missed coaching meeting:
# the tutor once, the coach once), and recorded on each of those cases (CASE_FEEDBACK).
CASE_SUBJECTS = {
    'attendance': ('tutor',), 'pr': ('coach',), 'mcm': ('coach',), 'pr_missed': ('coach',), 'mcm_missed': ('coach',),
    'epa': ('coach',), 'tech_support': ('lms',), 'signature': ('tutor', 'coach'), 'otj': ('tutor', 'coach'),
    'reminder': ('coach',),   # tomorrow's progress review or coaching meeting: ask about the coach on the reminder call
}
SUBJECT_NAMES = {'tutor': 'the tutor', 'coach': 'the coach', 'lms': 'the LMS'}
CASE_FEEDBACK = 'case_feedback'
# A missed coaching meeting or progress review does not ask about the coach again when the learner gave their coach
# feedback (a rating, not a decline) on another case in the last week, e.g. on the call about that appointment the day
# before. Declined, or not asked: the missed review asks.
COACH_GIVEN_DAYS = 7
COACH_ONCE_KINDS = ('mcm_missed', 'pr_missed')
# A case's outcome that means it was not talked about, so its question is not asked.
UNDISCUSSED = ('no_answer', 'wrong_number', 'callback', 'not_discussed')


# Why a learner would not give feedback on a question now. ``call_back``: they will ring back with it, so the question
# stays owed (``owed_feedback``) and is shown again when their case is opened, until it is answered.
DECLINE_REASONS = {'busy': 'Busy, no time now', 'call_back': 'Will call us back to give it',
                   'refused': 'Did not want to give feedback'}
CALL_BACK = 'call_back'
ANSWER_KEYS = ('rating', 'text', 'declined', 'reason')


def clean_subjects(answers, needed, rated):
    """The answers to a call's questions: ``{subject: {'rating', 'text', 'declined', 'reason'}}`` for each subject
    ``needed``. A rating out of 5 and what they said are required (the rating for those ``rated``), unless the learner
    would not give feedback now (``declined``, with one of ``DECLINE_REASONS``; anything they said is optional).
    Raises ValueError naming what is missing."""
    answers = answers if isinstance(answers, dict) else {}
    found = {}
    for subject in sorted(needed, key=list(SUBJECT_NAMES).index):
        answer = answers.get(subject)
        answer = answer if isinstance(answer, dict) else {}
        name = SUBJECT_NAMES[subject]
        declined = answer.get('declined') is True
        reason = str(answer.get('reason') or '') if declined else ''
        text = str(answer.get('text') or '').strip()
        if len(text) > 3500:
            raise ValueError('Each feedback field must be at most 3500 characters.')
        if declined:
            if reason not in DECLINE_REASONS:
                raise ValueError(f'Ask about {name}: choose why they would not give feedback.')
            found[subject] = {'rating': None, 'text': text or DECLINE_REASONS[reason], 'declined': True, 'reason': reason}
            continue
        if len(text) < 2:
            raise ValueError(f'Ask about {name}: write what they said.')
        rating = answer.get('rating')
        if rating is not None or subject in rated:
            from .learner_satisfaction import clean_rating   # learner_satisfaction imports this module
            rating = clean_rating(rating, f'a rating for {name}')
        found[subject] = {'rating': rating, 'text': text, 'declined': False, 'reason': ''}
    return found


def answer_key(data, pk):
    """What makes answers one: a later answer to an owed question replaces it (``answers_key``); else one save across
    its cases (``group``), else one call, else the event alone."""
    if data.get('answers_key') is not None:
        return data['answers_key']
    return f"group-{data['group']}" if data.get('group') else data.get('intent_id') or f'event-{pk}'


def form_url(ticket):
    """The form a director gave an extra call to fill in on the call (``manage_views.call_requests``), or ''."""
    data = ticket.source_data if isinstance(ticket.source_data, dict) else {}
    return str(data.get('form_url') or '') if ticket.source_type == 'manual' else ''


def release_fields(ticket):
    ticket.claimed_by = None
    ticket.claimed_at = None
    ticket.last_activity_at = None


def allocated_owner(learner_email, source_type, team=None, source_data=None):
    """The specialist who looks after this contact, or None for the shared queue. With employer specialists
    (``team``), employer cases are shared between them and a specialist's learners are in the shared queue.
    An optional call belongs to the specialist who made it, an extra call to the specialist a director gave it to."""
    if optional(source_data):
        return source_data.get('agent_id')
    assigned = assigned_agent(source_type, source_data)
    if assigned:
        return assigned
    team = specialists() if team is None else team
    if source_type == EMPLOYER:
        return None if team else manager_owners().get(learner_email)
    owner = learner_owner(learner_email, owners())
    return None if owner in team else owner


def can_work(ticket, user, now=None, acting_agent=None):
    now = now or timezone.now()
    agent = acting_agent or agent_for(user)
    director = is_director(user)
    if not agent and not director:
        raise PermissionDenied('An active agent profile or manager permission is required.')
    if ticket.claimed_by_id and ticket.last_activity_at and ticket.last_activity_at > now - timedelta(minutes=30):
        if not agent or ticket.claimed_by_id != agent.pk:
            raise Conflict('Another agent is working on this ticket.')
    if agent and not director:
        # A director's task decides first: its receiver works the learner whoever owns them, and nobody else works a
        # case on the delegated list.
        delegated = work_rule(ticket, agent)
        if delegated is True:
            return agent
        if delegated:
            raise PermissionDenied(delegated)
        team = specialists()
        owner = allocated_owner(ticket.learner_email, ticket.source_type, team, ticket.source_data)
        if owner and owner != agent.pk:
            raise PermissionDenied(f'{Agent.objects.get(pk=owner).display_name} looks after this learner. '
                                   'Ask a manager to change the allocation.')
        refused = scope_error(ticket.source_type, agent.pk, team, ticket.source_data)
        if refused:
            raise PermissionDenied(refused)
    return agent


def claim_refusal(ticket, agent, team=None):
    """Why this specialist may not take this case (a director's task, the allocation, the employer desk), or ''."""
    delegated = work_rule(ticket, agent) if ticket else None
    if delegated is True:
        return ''
    if delegated:
        return delegated
    learner, source, data = (ticket.learner_email, ticket.source_type, ticket.source_data) if ticket else ('', '', {})
    team = specialists() if team is None else team
    owner = allocated_owner(learner, source, team, data)
    if owner and owner != agent.pk:
        return f'{Agent.objects.get(pk=owner).display_name} looks after this learner. Ask a manager to change the allocation.'
    return scope_error(source, agent.pk, team, data)


@transaction.atomic(using=DB)
def claim(ticket_id, agent, now=None, actor=None):
    now = now or timezone.now()
    if not agent.active or not agent.user.is_active:
        raise PermissionDenied('Agent is inactive.')
    refused = claim_refusal(CaseTicket.objects.filter(pk=ticket_id).first(), agent)
    if refused:
        raise Conflict(refused)
    # A single conditional UPDATE is the arbiter, including on SQLite.
    available = Q(claimed_by__isnull=True) | Q(last_activity_at__lte=now - timedelta(minutes=30)) | Q(claimed_by=agent)
    changed = CaseTicket.objects.open().filter(available, pk=ticket_id).update(
        claimed_by=agent, claimed_at=now, last_activity_at=now, status='in_progress', updated_at=now,
    )
    if not changed:
        raise Conflict('Ticket is claimed, archived or already resolved.')
    ticket = CaseTicket.objects.get(pk=ticket_id)
    event(ticket, 'claimed', agent=agent, actor=actor)
    return ticket


@transaction.atomic(using=DB)
def release(ticket_id, user, acting_agent=None):
    ticket = CaseTicket.objects.select_for_update().get(pk=ticket_id)
    agent = can_work(ticket, user, acting_agent=acting_agent)
    if ticket.status == 'in_progress':
        ticket.status = 'new'
    release_fields(ticket)
    ticket.save()
    event(ticket, 'released', agent=agent, actor=None if agent else user.get_username())


def expire_claims(now, agent=None):
    """Release claims idle for 30 minutes, and every claim of a specialist who is switched off or whose login is closed
    (or only ``agent``'s, when one is given): their cases go straight back to the list."""
    gone = Q(claimed_by__active=False) | Q(claimed_by__user__is_active=False)
    claims = CaseTicket.objects.filter(claimed_by=agent) if agent else CaseTicket.objects.filter(
        Q(last_activity_at__lte=now - timedelta(minutes=30)) | gone, claimed_by__isnull=False)
    for pk in claims.values_list('pk', flat=True):
        with transaction.atomic(using=DB):
            # Lock the case only: Postgres cannot lock the nullable side of the claimed-by join.
            ticket = CaseTicket.objects.select_for_update(of=('self',)).select_related('claimed_by__user').get(pk=pk)
            switched_off = ticket.claimed_by and not (ticket.claimed_by.active and ticket.claimed_by.user.is_active)
            if switched_off or (ticket.last_activity_at and ticket.last_activity_at <= now - timedelta(minutes=30)):
                agent = ticket.claimed_by
                release_fields(ticket)
                if ticket.status == 'in_progress':
                    ticket.status = 'new'
                ticket.save()
                event(ticket, 'claim_expired', {'previous_agent': agent.pk if agent else None})


REDIAL_AFTER = timedelta(seconds=30)


@transaction.atomic(using=DB)
def create_intent(ticket_id, agent, actor=None, contact_role='', recall=False):
    """Press Call for a case. ``recall``: call it again now, although it is held after an unanswered call (recall.py)."""
    now = timezone.now()
    ticket = CaseTicket.objects.get(pk=ticket_id)
    if ticket.source_type == 'satisfaction':
        raise Conflict('Employer surveys are followed up by email, not by phone.')
    from .inbound import waiting_for_callback
    # A learner who rang and was missed is called back now, whatever follow-up their cases wait for.
    rang = waiting_for_callback(ticket.learner_email)
    held = bool(ticket.next_followup_at and ticket.next_followup_at > now and not rang)
    if held and not recall:
        raise Conflict('The next follow-up is not due yet.')
    if held:
        state = recall_states([ticket], now).get(ticket.pk)
        if not state:
            raise Conflict('Only a case waiting after an unanswered call can be recalled.')
        if not can_recall(state):
            raise Conflict(f'Recalled {MAX_RECALLS} times already: the case comes back to the list on its follow-up date.')
    call_email, number = call_contact(ticket, contact_role)
    if email_key(call_email) in do_not_call_emails():
        raise Conflict('This person is on the do-not-call list: do not phone them. You can still email them.')
    if not number:
        raise ValueError('A valid learner telephone number is required.')
    if not agent.zoom_email or not agent.zoom_account:
        raise ValueError('Configure the agent Zoom identity first.')
    # Claim every active issue included in the intent, or roll back the entire operation.
    tickets = call_cases(ticket, now, rang, recall=held)
    # An optional call is about that call alone; it is linked to the learner's open satisfaction review (not claimed,
    # so it stays on the other agents' lists) so feedback given on it can complete the review.
    linked = []
    if optional(ticket.source_data) or (ticket.source_type == 'signature' and ticket.source_data.get('employer_signature_missing')):
        tickets = [ticket]
        linked = list(CaseTicket.objects.open().filter(source_type=SATISFACTION, learner_email=ticket.learner_email))
    else:
        # An extra call by a manager may be given to someone other than the learner's specialist: then it is called
        # on its own, and calling the learner's other cases leaves it with whoever it was given to (given_apart).
        # Otherwise a call covers only the cases this specialist may take.
        team, allocated = specialists(), owners()
        apart = given_apart(ticket, allocated, team)
        tickets = [item for item in tickets if item.pk == ticket.pk or (
            given_apart(item, allocated, team) == apart
            and ('manual' not in (ticket.source_type, item.source_type) or not claim_refusal(item, agent, team)))]
    if not tickets:
        raise Conflict('This contact is no longer eligible for a call. Refresh the directory.')
    for item in tickets:
        claim(item.pk, agent, now, actor=actor)
    # A second press within seconds is the same call (a double click); a later one is a redial, a call of its own.
    prior = CallIntent.objects.filter(agent=agent, tickets=ticket, learner_email=call_email, number=number,
                                      matched_call__isnull=True, created_at__gte=now - REDIAL_AFTER).first()
    if prior:
        return prior
    intent = CallIntent.objects.create(agent=agent, learner_email=call_email, number=number)
    intent.tickets.add(*tickets, *linked)
    for item in tickets:
        # A case called for a director's task names it, for the task's summary.
        cover = cover_of(item)
        task = {'task_id': cover.task.pk} if cover and cover.direct and cover.task.to_agent_id == agent.pk else {}
        # A recall counts as a try on each case it calls before its follow-up (recall.py).
        tried = {'recall': True} if held and item.next_followup_at and item.next_followup_at > now else {}
        event(item, 'dial_requested', {'intent_id': intent.pk, 'number': number, **task, **tried}, agent=agent, actor=actor)
    return intent


def call_cases(ticket, now, rang=False, recall=False):
    """The cases one call to this contact covers: this one, and the person's other open cases that are due now (all of
    them when ``rang``: the learner rang us and is waiting for a call back; with ``recall``, also those held after the
    same unanswered call that can still be recalled)."""
    candidates = CaseTicket.objects.open().exclude(source_type='satisfaction')
    person_id = ticket.source_data.get('person_id')
    if person_id and ticket.source_type != 'employer_feedback':
        same_person = Q(source_data__person_id=person_id)
        if ticket.learner_email:
            same_person |= same_contact(ticket)
        candidates = candidates.exclude(source_type='employer_feedback').filter(same_person)
    else:
        candidates = candidates.filter(same_contact(ticket)) if ticket.learner_email else candidates.filter(pk=ticket.pk)
    # The clicked case, plus the person's other cases that are due now: one waiting on a callback or a promise
    # keeps its waiting state.
    if not rang:
        due = Q(pk=ticket.pk) | Q(next_followup_at__isnull=True) | Q(next_followup_at__lte=now)
        if recall:
            held = recall_states(list(candidates.filter(next_followup_at__gt=now)), now)
            due |= Q(pk__in=[pk for pk, state in held.items() if can_recall(state)])
        candidates = candidates.filter(due)
    # A technical issue still with support is not part of another call: the call would send it back to the list.
    candidates = candidates.filter(Q(pk=ticket.pk) | ~waiting_on_support())
    return list(candidates.order_by('pk'))


@transaction.atomic(using=DB)
def resolve(ticket_id, user=None, evidence=None, note='', option='other', acting_agent=None):
    ticket = CaseTicket.objects.select_for_update().get(pk=ticket_id)
    if ticket.status == 'resolved':
        return ticket
    if ticket.source_type in SATISFACTION_TYPES:
        raise ValueError('Complete the satisfaction feedback form to close this case.')
    if option not in OPTIONS:
        raise ValueError('Invalid resolution option.')
    agent = can_work(ticket, user, acting_agent=acting_agent) if user else None
    # Only proof closes a case. A manager may close one by hand; a specialist only closes cases with nothing to prove.
    if user is not None and ticket.source_type not in SPECIALIST_CLOSES and not is_director(user):
        raise PermissionDenied('This case closes when the learner’s action shows up.')
    if (user is not None and form_url(ticket) and not is_director(user)
            and not TicketEvent.objects.filter(ticket=ticket, kind=FORM_SAVED).exists()):
        raise PermissionDenied('Call the learner, fill in the form, then close the case from the call outcome with the form ticked as saved.')
    if user is None:
        from .evidence import valid_evidence
        if not valid_evidence(ticket, evidence):
            raise ValueError('New, unambiguous source evidence is required.')
    elif not note.strip():
        raise ValueError('A resolution reason is required.')
    if user is not None:
        from .employer_check import missing
        if missing(ticket):
            raise ValueError('Confirm the progress review with the employer too (Employer confirmation), then resolve it.')
    close(ticket, agent, 'agent' if user else 'system', option, {'note': note, 'evidence': evidence},
          None if agent or not user else user.get_username())
    return ticket


def close(ticket, agent, resolved_by, option, data, actor=None):
    """Resolve a locked case and record why."""
    previous = ticket.status
    ticket.status = 'resolved'
    ticket.resolved_at = timezone.now()
    ticket.resolved_by = resolved_by
    ticket.resolved_agent = agent
    ticket.resolution_option = option
    ticket.next_followup_at = ticket.promised_at = None
    release_fields(ticket)
    ticket.save()
    event(ticket, 'resolved', {'previous': previous, 'resolved_by': resolved_by, **data}, agent, actor)


@transaction.atomic(using=DB)
def reopen(ticket_id, user, note, acting_agent=None):
    ticket = CaseTicket.objects.select_for_update().get(pk=ticket_id)
    agent = can_work(ticket, user, acting_agent=acting_agent)
    if ticket.source_type in SATISFACTION_TYPES:
        raise ValueError('Completed satisfaction reviews are retained; the next case opens automatically when due.')
    if ticket.status != 'resolved' or not note.strip():
        raise ValueError('A resolved ticket and reopening reason are required.')
    if (not is_director(user) and ticket.source_type not in SPECIALIST_CLOSES
            and not (agent and ticket.resolved_agent_id == agent.pk)):
        raise PermissionDenied('Only a manager or the specialist who closed this case can reopen it.')
    ticket.status = 'new'
    ticket.resolved_at = None
    ticket.resolved_by = ''
    ticket.resolved_agent = None
    ticket.archived = False
    ticket.attempts = 0
    ticket.evidence_after = timezone.now()
    # The earlier catch-up belongs to the closed round: kept as history, never read as proof for this one.
    if 'catchup_booking' in ticket.source_data:
        data = dict(ticket.source_data)
        data['previous_catchup_bookings'] = [*data.get('previous_catchup_bookings', []), data.pop('catchup_booking')]
        ticket.source_data = data
    ticket.save()
    event(ticket, 'reopened', {'note': note}, agent, None if agent else user.get_username())


def next_workday_morning(moment):
    return datetime.combine(add_workdays(moment, 1).date(), time(9), tzinfo=LONDON)


def line_agents(call, agents=None):
    """The specialists who may have made the call: by Zoom user, else by their assigned Zoom number.

    A shared line (a common-area phone or team number) reports no user email, so several
    specialists can share it; the dial request then tells them apart."""
    if agents is None:
        agents = Agent.objects.filter(active=True, user__is_active=True, zoom_account=call.source_account)
    agents = [a for a in agents if a.zoom_account == call.source_account]
    # A line on the Zoom Phone page is the identity: a call on it is its specialist's, whatever email Zoom shows.
    from .zoom_lines import line_for   # zoom_lines reads this module's Conflict
    line = line_for(call)
    if line:
        return [a for a in agents if normalize_phone(a.zoom_phone_number) == line['number']]
    matches = [a for a in agents if (a.zoom_user_id and a.zoom_user_id == call.caller_user_id)
               or (a.zoom_email and a.zoom_email == email_key(call.caller_email))]
    if matches:
        return matches
    line = normalize_phone(call.caller_number)
    return [a for a in agents if line and normalize_phone(a.zoom_phone_number) == line]


def identify_agent(call, agents=None):
    matches = line_agents(call, agents)
    return matches[0] if len(matches) == 1 else None


@transaction.atomic(using=DB)
def match_call(call_id):
    call = ZoomPhoneCall.objects.select_for_update().filter(current_account_filter(), pk=call_id, direction='outbound').first()
    if not call or call.started_at > timezone.now():
        return None
    match = CallMatch.objects.filter(call=call).first()
    if match:
        if not system_matches().filter(pk=match.pk).exists():
            return None
        apply_call_result(match)
        return match
    agents = line_agents(call)
    number = normalize_phone(call.callee_number)
    if not agents or not number:
        return None
    intents = list(CallIntent.objects.select_for_update().filter(
        agent__in=agents, number=number, matched_call__isnull=True,
        created_at__lte=call.started_at, created_at__gte=call.started_at - timedelta(minutes=10),
    ).order_by('-created_at'))
    # Presses by two specialists on a shared line cannot tell whose call it is. One specialist's redials each have their
    # own press: the call belongs to the last press before it.
    if not intents or len({item.agent_id for item in intents}) > 1:
        return None
    intent = intents[0]
    agent = intent.agent
    candidates = CaseTicket.objects.filter(created_at__lte=call.started_at, intents=intent)
    learner_email = intent.learner_email
    tickets = list(candidates.exclude(source_type='satisfaction').order_by('pk'))
    if not tickets:
        return None
    match = CallMatch.objects.create(call=call, agent=agent, learner_email=learner_email, manual=False)
    intent.matched_call = call
    intent.save(update_fields=['matched_call'])
    for ticket in tickets:
        CaseCall.objects.create(ticket=ticket, match=match)
        event(ticket, 'zoom_call', {'manual': match.manual, 'match_id': match.pk}, agent=agent, call=call)
    apply_call_result(match)
    return match


def apply_call_result(match):
    if not system_matches().filter(pk=match.pk).exists():
        return
    call = match.call
    # A voicemail that picked up counts as not answered (voicemail_calls).
    result = effective_result(call)
    if not call.ended_at or result not in FAILED_RESULTS | {'answered'}:
        return
    for link in system_case_calls(match.cases.all()).select_for_update().select_related('ticket'):
        if link.processed_result == result:
            continue
        ticket = CaseTicket.objects.select_for_update().get(pk=link.ticket_id)
        link.processed_result = result
        link.save(update_fields=['processed_result'])
        # Recompute from distinct real calls so re-syncs and out-of-order imports cannot inflate counts.
        eligible = system_case_calls(ticket.calls.all())
        failed = eligible.filter(processed_result__in=FAILED_RESULTS)
        if ticket.evidence_after:
            # A reopened or sent-back case starts a fresh count.
            failed = failed.filter(match__call__started_at__gt=ticket.evidence_after)
        ticket.attempts = failed.count()
        latest = eligible.exclude(processed_result='').select_related('match__call').order_by('-match__call__started_at', '-match__call_id').first()
        before_reopen = bool(latest and ticket.evidence_after and latest.match.call.started_at <= ticket.evidence_after)
        # Zoom's result is evidence only: the case moves on when the specialist saves the call's outcome.
        if ticket.status != 'resolved' and latest and not before_reopen:
            ticket.last_contact_at = latest.match.call.started_at
            ticket.save(update_fields=['attempts', 'last_contact_at'])
        else:
            ticket.save(update_fields=['attempts'])
        event(ticket, 'zoom_result', {'result': result, 'failed_attempts': ticket.attempts}, agent=match.agent, call=call)
        apply_pending_outcome(ticket, link, match)
        from .learner_satisfaction import apply_pending_feedback   # learner_satisfaction imports this module
        apply_pending_feedback(ticket, match)


OUTCOMES = {'reached', 'no_answer', 'wrong_number', 'callback', 'refused'}
# How long after pressing Call the after-call form is offered for that call.
PENDING_OUTCOME_WINDOW = timedelta(hours=2)


def check_outcome(ticket, outcome, option, note, callback_at):
    """Validate an outcome against the case; Zoom's call result is checked separately."""
    if outcome not in OUTCOMES:
        raise ValueError('Invalid outcome.')
    promises = PROMISES.get(ticket.source_type, {})
    if outcome == 'reached' and promises and option not in promises:
        raise ValueError('Choose what the learner agreed to.')
    if option and option not in OPTIONS:
        raise ValueError('Invalid resolution option.')
    if outcome == 'refused' and not note.strip():
        raise ValueError('Say what the learner said.')
    if outcome == 'callback' and (not callback_at or callback_at <= timezone.now()):
        raise ValueError('Choose a future callback time.')
    if outcome == 'wrong_number' and not note.strip():
        raise ValueError('Explain why this is the wrong number.')
    if callback_at and callback_at <= timezone.now():
        raise ValueError('Choose a future follow-up time.')
    if callback_at and not working_day(callback_at.astimezone(LONDON).date()):
        raise ValueError('Learners are not called at weekends or on bank holidays: choose a working day.')


def check_call_result(outcome, call):
    # No answer is never questioned: a voicemail that picks up is "answered" to Zoom, however long the message left.
    if outcome in {'reached', 'callback', 'refused'} and effective_result(call) != 'answered':
        raise ValueError('Zoom must confirm an answered call.')


@transaction.atomic(using=DB)
def record_outcome(ticket_id, user, call_id, outcome, option='', note='', callback_at=None, acting_agent=None):
    ticket = CaseTicket.objects.select_for_update().get(pk=ticket_id)
    agent = can_work(ticket, user, acting_agent=acting_agent)
    if ticket.status == 'resolved':
        raise Conflict('Reopen the case before recording another outcome.')
    link = system_case_calls().select_related('match__call', 'match__agent').filter(ticket=ticket, match__call_id=call_id).first()
    if not link:
        raise ValueError('A verified call started from this system is required.')
    if link.match.call.started_at < (ticket.evidence_after or ticket.created_at):
        raise ValueError('Use a call made since this case was opened or last reopened.')
    # can_work admits a manager without an Agent profile; only a non-manager is limited to their own calls.
    if not is_director(user) and link.match.agent_id != agent.pk:
        raise PermissionDenied('Only the calling agent or a manager can record this outcome.')
    check_outcome(ticket, outcome, option, note, callback_at)
    check_call_result(outcome, link.match.call)
    apply_outcome(ticket, link, agent, None if agent else user.get_username(), outcome, option, note, callback_at)


def latest_press(ticket, agent):
    """The last time Call was pressed for this case since it was opened or reopened: by this specialist, or by anyone
    for a manager without an agent profile."""
    presses = ticket.intents.filter(created_at__gte=ticket.evidence_after or ticket.created_at)
    return (presses.filter(agent=agent) if agent else presses).select_related('matched_call').order_by('-created_at', '-pk').first()


def fits_call(outcome, call):
    """Whether Zoom's result for the call agrees with the outcome saved (check_call_result)."""
    try:
        check_call_result(outcome, call)
    except ValueError:
        return False
    return True


def flag_mismatch(ticket, outcome, match):
    """Zoom's result contradicts the saved outcome (e.g. Reached on a call Zoom reports as voicemail): kept, and flagged
    on the case and the call for a manager to check."""
    if not fits_call(outcome, match.call):
        event(ticket, 'outcome_call_mismatch', {'outcome': outcome, 'result': match.call.result}, match.agent, call=match.call)


@transaction.atomic(using=DB)
def plan_outcome(ticket_id, user, outcome, option='', note='', callback_at=None, acting_agent=None):
    """Save a case's outcome and move the case on now; the specialist never picks the call and never waits for Zoom.
    The outcome belongs to the last Call press for the case, never to an earlier call, so the outcome of a call-back
    cannot land on the first call. When Zoom has reported that call it is recorded against it now; otherwise it is saved
    without a call and the call is attached when Zoom reports it (apply_pending_outcome). Zoom's result never refuses an
    outcome: one it contradicts is flagged (flag_mismatch). Returns True when the call was attached now."""
    ticket = CaseTicket.objects.select_for_update().get(pk=ticket_id)
    agent = can_work(ticket, user, acting_agent=acting_agent)
    if ticket.status == 'resolved':
        raise Conflict('Reopen the case before recording another outcome.')
    check_outcome(ticket, outcome, option, note, callback_at)
    if ticket.source_type in SATISFACTION_TYPES and outcome in ('reached', 'refused'):
        # Reaching them completes the review with its feedback, or closes it as declined: never left half-done.
        raise ValueError('Complete the feedback form, or close the review without feedback if they declined.')
    actor = None if agent else user.get_username()
    intent = latest_press(ticket, agent)
    link = (system_case_calls().select_related('match__call', 'match__agent').filter(ticket=ticket, match__call_id=intent.matched_call_id).first()
            if intent and intent.matched_call_id else None)
    if link and not link.outcome and link.processed_result:
        apply_outcome(ticket, link, agent, actor, outcome, option, note, callback_at)
        flag_mismatch(ticket, outcome, link.match)
        return True
    # A call that already has its outcome keeps it: this one is saved on the case alone.
    apply_outcome(ticket, None, agent, actor, outcome, option, note, callback_at,
                  intent=intent if intent and not (link and link.outcome) else None)
    return False


def complete_blockers(ticket, option, note, form_saved=False):
    """What is still missing before a specialist can complete and close this case, as [{field, message}]; empty when
    it can close. The Full case form shows the same list in red."""
    missing = []
    if ticket.source_type in SATISFACTION_TYPES:
        return [{'field': 'feedback', 'message': 'Complete the satisfaction feedback form, or close the review without feedback.'}]
    promises = PROMISES.get(ticket.source_type, {})
    if promises and option not in promises:
        missing.append({'field': 'outcome', 'message': 'Choose what the learner agreed to in Call outcome.'})
    if not note.strip():
        missing.append({'field': 'note', 'message': 'Write the outcome and agreed action.'})
    # Asked in this round of the case (since it opened or was last reopened): in the case, or on a call.
    since = ticket.evidence_after or ticket.created_at
    saved = set(TicketEvent.objects.filter(ticket=ticket, kind=CASE_FEEDBACK, created_at__gte=since).values_list('data__subject', flat=True))
    for subject in case_subjects(ticket):
        if subject not in saved:
            missing.append({'field': f'question-{subject}', 'message':
                            f'Answer the {SUBJECT_NAMES[subject].removeprefix("the ")} feedback question in the case '
                            '(or tick that they would not give feedback now).'})
    from .employer_check import missing as employer_missing
    if employer_missing(ticket):
        missing.append({'field': 'employer', 'message': 'Confirm the progress review with the employer (Employer confirmation).'})
    if form_url(ticket) and not form_saved and not TicketEvent.objects.filter(ticket=ticket, kind=FORM_SAVED).exists():
        missing.append({'field': 'form', 'message': 'Fill in the call form and tick that it is saved.'})
    return missing


def case_blockers(ticket):
    """What the case itself still needs before it can be completed (its questions, the employer, its form), whatever
    the specialist types in the form: shown in red in Full case before they press Complete."""
    if ticket.status == 'resolved':
        return []
    option = next(iter(PROMISES.get(ticket.source_type, {})), '')
    return [item for item in complete_blockers(ticket, option, 'x') if item['field'] not in ('outcome', 'note')]


class CloseBlocked(ValueError):
    """A case that cannot be completed yet: ``missing`` names each thing to do."""
    def __init__(self, missing):
        super().__init__(' '.join(item['message'] for item in missing))
        self.missing = missing


@transaction.atomic(using=DB)
def complete_case(ticket_id, user, option='', note='', form_saved=False, acting_agent=None):
    """Full case's "Complete and close case": the learner was reached and the case is done. Saves the outcome with the
    case's last call (as plan_outcome) and closes the case now, by the specialist's hand. Refused with what is missing
    (CloseBlocked) while anything the case needs is not done."""
    ticket = CaseTicket.objects.select_for_update().get(pk=ticket_id)
    agent = can_work(ticket, user, acting_agent=acting_agent)
    if ticket.status == 'resolved':
        raise Conflict('This case is already closed.')
    missing = complete_blockers(ticket, option, note, form_saved)
    if missing:
        raise CloseBlocked(missing)
    if form_saved and form_url(ticket):
        event(ticket, FORM_SAVED, {}, agent, None if agent else user.get_username())
    plan_outcome(ticket_id, user, 'reached', option=option, note=note, acting_agent=acting_agent)
    ticket.refresh_from_db()
    if ticket.status != 'resolved':
        close(ticket, agent, 'agent', option or 'other', {'note': note, 'completed': True},
              None if agent else user.get_username())
    return ticket


def apply_stale_outcomes(now=None):
    """Outcomes held for Zoom before outcomes were applied straight away (saved just before that release) are applied
    without the call once Zoom is ZOOM_WAIT late, so none is left stuck. Zoom reporting the call later still attaches
    it. Returns how many."""
    now = now or timezone.now()
    applied = 0
    held = TicketEvent.objects.filter(kind='outcome_pending', created_at__gte=now - timedelta(days=1)).order_by('id')
    for pending in held:
        intent = CallIntent.objects.filter(pk=pending.data.get('intent_id')).first()
        if not intent or intent.matched_call_id or intent.created_at > now - ZOOM_WAIT:
            continue
        with transaction.atomic(using=DB):
            ticket = CaseTicket.objects.select_for_update().get(pk=pending.ticket_id)
            # Something saved on the case since (another outcome, or the case closed) replaces the held outcome.
            later = ticket.events.filter(pk__gt=pending.pk, kind__in=('outcome', 'outcome_pending', 'outcome_pending_dropped',
                                                                      NOT_DISCUSSED, 'optional_outcome', 'resolved')).exists()
            if later or ticket.status == 'resolved':
                continue
            data = pending.data
            try:
                callback_at = parse_moment(data['callback_at']) if data.get('callback_at') else None
                check_outcome(ticket, data['outcome'], data.get('option', ''), data.get('note', ''), callback_at)
            except ValueError as exc:
                event(ticket, 'outcome_pending_dropped', {'reason': str(exc), 'pending_event': pending.pk, 'intent_id': intent.pk},
                      pending.agent)
                continue
            apply_outcome(ticket, None, pending.agent, None, data['outcome'], data.get('option', ''), data.get('note', ''),
                          callback_at, intent=intent)
            applied += 1
    return applied


ALREADY_SAVED = 'This call has already been saved.'


def call_saved(intent):
    return TicketEvent.objects.filter(kind='call_saved', data__intent_id=intent.pk).exists()


def open_call(ticket, agent):
    """The call this specialist made in the last two hours that covers this case and is not saved yet: its cases,
    for the after-call form. None when there is no such call."""
    if not agent:
        return None
    intent = (CallIntent.objects.filter(agent=agent, tickets=ticket, created_at__gte=timezone.now() - PENDING_OUTCOME_WINDOW)
              .order_by('-created_at').first())
    if not intent or call_saved(intent):
        return None
    return {'ticket_ids': sorted(intent.tickets.values_list('pk', flat=True)), 'answers': call_answers(intent)}


# An answer typed in a case with no call in progress counts for the next call covering that case within this time.
UNLINKED_WINDOW = timedelta(hours=24)


def unlinked_answers(ticket_ids):
    """Answers typed in these cases with no call in progress, recently enough to belong to the call being made."""
    return (TicketEvent.objects.filter(kind=CASE_FEEDBACK, ticket_id__in=list(ticket_ids), data__intent_id=None,
                                       created_at__gte=timezone.now() - UNLINKED_WINDOW).order_by('id'))


def call_answers(intent):
    """The answers to this call's questions already saved in its cases (``answer_question``): ``{subject: answer}``,
    the latest for each subject. An answer typed in one of its cases before the call counts too: saving the call
    records it on the call's cases with the call, keeping its ``group`` so it is still one answer."""
    found = {}
    events = list(unlinked_answers(intent.tickets.values_list('pk', flat=True)))
    events += list(TicketEvent.objects.filter(kind=CASE_FEEDBACK, data__intent_id=intent.pk).order_by('id'))
    for item in sorted(events, key=lambda item: item.pk):
        found[item.data['subject']] = {key: item.data.get(key) for key in (*ANSWER_KEYS, 'group')
                                       if key != 'group' or item.data.get('group')}
    return found


def case_answers(ticket):
    """The answers typed in this case with no call in progress (recent ones): ``{subject: answer}``, shown in the case."""
    found = {}
    for item in unlinked_answers([ticket.pk]):
        found[item.data['subject']] = {key: item.data.get(key) for key in ANSWER_KEYS}
    return found


OWED_DAYS = 60


def owed_feedback(email, now=None):
    """The questions this learner said they would call back to answer and has not answered since (the latest answer to
    each subject is a ``call_back`` decline), from the last ``OWED_DAYS``: ``[{'subject', 'event_id', 'case_ids', 'at',
    'by'}]``. Shown in their case until answered (``answer_owed``), whatever became of the case."""
    if not email:
        return []
    latest = {}
    for item in (TicketEvent.objects.filter(kind=CASE_FEEDBACK, ticket__learner_email__iexact=email,
                                            created_at__gte=(now or timezone.now()) - timedelta(days=OWED_DAYS)).order_by('id')):
        data = item.data or {}
        if data.get('subject') not in SUBJECT_NAMES:
            continue
        key = answer_key(data, item.pk)
        entry = latest.get(data['subject'])
        if entry and entry['key'] == key:
            entry['case_ids'].append(item.ticket_id)
            entry['last'] = item
            continue
        latest[data['subject']] = {'key': key, 'first': item, 'last': item, 'case_ids': [item.ticket_id]}
    return [{'subject': subject, 'event_id': entry['first'].pk, 'case_ids': sorted(set(entry['case_ids'])),
             'at': entry['first'].created_at, 'by': entry['first'].actor}
            for subject, entry in latest.items()
            if entry['last'].data.get('declined') and entry['last'].data.get('reason') == CALL_BACK]


@transaction.atomic(using=DB)
def answer_owed(ticket_id, user, subject, answer, acting_agent=None):
    """The learner called back with the feedback they owed: saved on the cases the question was declined on, as the same
    answer (it replaces the decline wherever answers are counted). Not checked against the original call, where they
    gave none. Returns the answer and its cases."""
    ticket = CaseTicket.objects.get(pk=ticket_id)
    agent = can_work(ticket, user, acting_agent=acting_agent)
    if not agent:
        raise PermissionDenied('Only a specialist can record the learner’s feedback.')
    owed = next((item for item in owed_feedback(ticket.learner_email) if item['subject'] == subject), None)
    if not owed:
        raise Conflict('This feedback is no longer owed: refresh the case.')
    first = TicketEvent.objects.get(pk=owed['event_id'])
    found = clean_subjects({subject: answer}, {subject}, {subject})[subject]
    cases = list(CaseTicket.objects.filter(pk__in=owed['case_ids']).order_by('pk'))
    for case in cases:
        event(case, CASE_FEEDBACK, {'subject': subject, **found, 'intent_id': None,
                                    'answers_key': answer_key(first.data, first.pk), 'owed_from': first.pk}, agent)
    return {'subject': subject, **found, 'case_ids': [case.pk for case in cases]}


def learner_case_id(email):
    """The case to open for this learner (a call from them): their first open case, else the case a question they owe
    us was asked on, so the specialist can take the feedback they ring back with."""
    if not email:
        return None
    found = (CaseTicket.objects.open().filter(learner_email__iexact=email).exclude(source_type='satisfaction')
             .order_by('pk').values_list('pk', flat=True).first())
    if found:
        return found
    owed = owed_feedback(email)
    return owed[0]['case_ids'][0] if owed else None


def recent_coach_answers(emails, now=None):
    """{learner email (lower case): {case id: {'at', 'rating', 'by'}}}: the coach feedback these learners gave (a rating,
    not a decline) in the last ``COACH_GIVEN_DAYS``."""
    found = {}
    emails = {email.lower() for email in emails if email}
    if not emails:
        return found
    since = (now or timezone.now()) - timedelta(days=COACH_GIVEN_DAYS)
    # A week of coach answers is small: read them all and match emails without regard to case.
    rows = (TicketEvent.objects.filter(kind=CASE_FEEDBACK, data__subject='coach', created_at__gte=since)
            .select_related('ticket').order_by('id'))
    for item in rows:
        email = item.ticket.learner_email.lower()
        if email not in emails:
            continue
        data = item.data or {}
        cases = found.setdefault(email, {})
        if data.get('declined') or not data.get('rating'):
            cases.pop(item.ticket_id, None)   # the latest answer on a case counts: a decline replaces a rating
            continue
        cases[item.ticket_id] = {'at': item.created_at, 'rating': data['rating'], 'by': item.actor}
    return found


def coach_given(ticket, recent=None):
    """The coach feedback that spares this missed coaching meeting or progress review its coach question (``{'at',
    'rating', 'by'}``), else None. Only an answer on another case counts: once answered in this case, it still asks (and
    shows the answer)."""
    if case_kind(ticket) not in COACH_ONCE_KINDS or optional(ticket.source_data):
        return None
    if recent is None:
        recent = recent_coach_answers([ticket.learner_email])
    answers = recent.get((ticket.learner_email or '').lower(), {})
    if ticket.pk in answers or not answers:
        return None
    return max(answers.values(), key=lambda answer: answer['at'])


def case_subjects(ticket, recent=None):
    """What this case asks the learner about (``CASE_SUBJECTS``), less the coach when they gave that feedback this
    week (``coach_given``)."""
    subjects = CASE_SUBJECTS.get(case_kind(ticket), ())
    if 'coach' in subjects and coach_given(ticket, recent):
        subjects = tuple(subject for subject in subjects if subject != 'coach')
    return subjects


def asks(ticket, subject):
    return not optional(ticket.source_data) and subject in case_subjects(ticket)


@transaction.atomic(using=DB)
def answer_question(ticket_id, user, subject, answer, acting_agent=None, case_ids=None):
    """The learner's answer to a case's question (a rating out of 5 and what they said about the tutor, the coach or the
    LMS), typed in the case: once, on every open case that asks the same thing (five missed lectures: the tutor once).
    During a call: the cases on the call. Otherwise: this case and ``case_ids``, the learner's other open cases asking
    it on this desk; the next call covering them takes the answer (``call_answers``, linked when it is saved) and the
    AI checks it against that call. Saving again replaces it. Returns the answer and the cases it is on."""
    ticket = CaseTicket.objects.get(pk=ticket_id)
    agent = can_work(ticket, user, acting_agent=acting_agent)
    if not agent:
        raise PermissionDenied('Only the specialist making the call can record its feedback.')
    if subject not in SUBJECT_NAMES or not asks(ticket, subject):
        raise ValueError('This case does not ask about that.')
    intent = (CallIntent.objects.filter(agent=agent, tickets=ticket, created_at__gte=timezone.now() - PENDING_OUTCOME_WINDOW)
              .order_by('-created_at').first())
    found = clean_subjects({subject: answer}, {subject}, {subject})[subject]
    if intent and not call_saved(intent):
        cases = [case for case in intent.tickets.all().order_by('pk') if case.status != 'resolved' and asks(case, subject)]
        link = {'intent_id': intent.pk}
    else:
        # No call in progress: this case and the learner's other open cases asking it that this specialist can work.
        ids = {int(pk) for pk in (case_ids or []) if str(pk).isdigit()} | {ticket.pk}
        cases = [ticket] + [case for case in CaseTicket.objects.filter(pk__in=ids - {ticket.pk}).order_by('pk')
                            if case.learner_email.lower() == ticket.learner_email.lower() and case.status != 'resolved'
                            and asks(case, subject) and can_work(case, user, acting_agent=acting_agent)]
        link = {'intent_id': None, 'group': uuid.uuid4().hex}
    for case in cases:
        event(case, CASE_FEEDBACK, {'subject': subject, **found, **link}, agent)
    return {'subject': subject, **found, 'case_ids': [case.pk for case in cases]}


# A case on the call that was not talked about: no outcome, it goes back to the list on the follow-up date.
NOT_DISCUSSED = 'not_discussed'
# Closes a case the specialist closes (nothing to prove): the call itself was the work.
RESOLVE = 'resolve'


@transaction.atomic(using=DB)
def save_call(ticket_id, user, items, note='', callback_at=None, acting_agent=None, answers=None):
    """Save the outcome of every case on one call together, or none of them: one case failing rolls back the rest.
    ``ticket_id`` is the case the call was started from; ``items`` are ``{'id', 'outcome', 'option', 'note'}`` for
    cases on that call, a per-case note added to the shared one. ``answers`` are the learner's answers to the call's
    questions (``CASE_SUBJECTS``), each asked once for every case discussed that asks it, and for a learner's review
    completed on the call (its tutor and coach feedback). Returns True when every outcome was applied now (False when
    one is held until Zoom reports the call)."""
    agent = can_work(CaseTicket.objects.get(pk=ticket_id), user, acting_agent=acting_agent)
    if not agent:
        raise PermissionDenied('Only the specialist who made the call can save its outcome.')
    intent = (CallIntent.objects.filter(agent=agent, tickets=ticket_id, created_at__gte=timezone.now() - PENDING_OUTCOME_WINDOW)
              .order_by('-created_at').first())
    if not intent:
        raise ValueError('Call the learner first.')
    if call_saved(intent):
        raise Conflict(ALREADY_SAVED)
    on_call = {ticket.pk: ticket for ticket in intent.tickets.all()}
    if not items:
        raise ValueError('Record an outcome for at least one case.')
    if callback_at and callback_at <= timezone.now():
        raise ValueError('Choose a future follow-up time.')
    if callback_at and not working_day(callback_at.astimezone(LONDON).date()):
        raise ValueError('Learners are not called at weekends or on bank holidays: choose a working day.')
    for item in items:
        if item['id'] not in on_call:
            raise Conflict('A case on the screen was not part of this call. Refresh the page and record the call again.')
    # The call's questions: each kind of case discussed asks about its subject, once for the call.
    discussed = [(on_call[item['id']], item['outcome']) for item in items if item['outcome'] not in UNDISCUSSED]
    recent = recent_coach_answers({ticket.learner_email for ticket, _ in discussed})
    rated = {subject for ticket, _ in discussed if not optional(ticket.source_data)
             for subject in case_subjects(ticket, recent)}
    reviewed = any(ticket.source_type == 'learner_satisfaction' and outcome == FEEDBACK for ticket, outcome in discussed)
    needed = rated | ({'tutor', 'coach'} if reviewed else set())
    saved = call_answers(intent)
    applied = True
    for item in items:
        ticket = on_call[item['id']]
        outcome, option = item['outcome'], str(item.get('option') or '')
        text = '\n\n'.join(part for part in (note.strip(), str(item.get('note') or '')[:3500].strip()) if part)
        try:
            if ticket.source_type in SATISFACTION_TYPES and not optional(ticket.source_data) and outcome not in (
                    'no_answer', 'wrong_number', 'callback'):
                applied = satisfaction_outcome(ticket, user, agent, item, outcome, text, answers, rated, saved) and applied
            elif optional(ticket.source_data) and outcome != 'callback':
                # An optional call is never a task: saving it closes it, whatever happened (a callback keeps it).
                event(ticket, 'optional_outcome', {'outcome': outcome, 'option': option, 'note': text, 'intent_id': intent.pk}, agent)
                resolve(ticket.pk, user, note=text or f'Optional call: {outcome.replace("_", " ")}', option='other', acting_agent=agent)
            elif outcome == RESOLVE:
                if form_url(ticket):
                    # The form itself is filled in outside (e.g. Zoho Forms): the specialist confirms they saved it.
                    if item.get('form_saved') is not True:
                        raise ValueError('Tick that you saved the form, or choose another outcome.')
                    event(ticket, FORM_SAVED, {'intent_id': intent.pk, 'form_url': form_url(ticket)}, agent)
                resolve(ticket.pk, user, note=text, option='other', acting_agent=agent)
            elif outcome == NOT_DISCUSSED:
                locked = CaseTicket.objects.select_for_update().get(pk=ticket.pk)
                if locked.status == 'resolved':
                    raise Conflict('This case is already closed.')
                if locked.status == 'in_progress':
                    locked.status = 'new'
                locked.next_followup_at = callback_at or next_workday_morning(timezone.now())
                release_fields(locked)
                locked.save()
                event(locked, NOT_DISCUSSED, {'note': text, 'intent_id': intent.pk,
                                              'callback_at': locked.next_followup_at.isoformat()}, agent)
            else:
                applied = plan_outcome(ticket.pk, user, outcome, option=option, note=text, callback_at=callback_at,
                                       acting_agent=agent) and applied
        except (ValueError, PermissionDenied) as exc:
            # Name the case, so the specialist knows which row to fix.
            raise type(exc)(f'{ticket.get_source_type_display()}: {exc}') from exc
    # Checked once every case's own outcome is: a case's own problem is named first. Nothing is saved if this fails.
    # A question already answered in the case during the call (answer_question) is not asked again.
    subjects = {**clean_subjects(answers, needed - set(saved), rated), **saved}
    for ticket, outcome in discussed:
        if optional(ticket.source_data):
            continue
        for subject in case_subjects(ticket, recent):
            if not ticket.events.filter(kind=CASE_FEEDBACK, data__intent_id=intent.pk, data__subject=subject).exists():
                event(ticket, CASE_FEEDBACK, {'subject': subject, **subjects[subject], 'intent_id': intent.pk}, agent)
    # Marks the call as recorded, so it is not offered or saved again (Next call and Full case show the same call).
    event(on_call[ticket_id], 'call_saved', {'intent_id': intent.pk}, agent)
    return applied


def satisfaction_outcome(ticket, user, agent, item, outcome, note, answers=None, rated=frozenset(), saved=None):
    """A satisfaction review on an answered call: completed with the feedback given on it, or closed as declined (with
    what they said). Not answered, a wrong number or a callback are saved like any case's; nothing else is accepted, so
    a review is never left undone on an answered call. A learner's tutor and coach feedback are the call's answers about
    them (``answers``; a rating is required for those another case asks, ``rated``), asked once with any other case
    about them. Returns True when the call was attached now."""
    from .learner_satisfaction import FORM_KEYS, clean_rating, close_without_feedback, complete   # it imports this module
    if outcome == FEEDBACK:
        fields = item.get('feedback')
        if not isinstance(fields, dict):
            raise ValueError(ASK_FOR_FEEDBACK)
        form = {key: fields.get(key) for key in FORM_KEYS}
        if ticket.source_type == 'learner_satisfaction':
            clean_rating(form['score'])   # the review's own score first, then its tutor and coach (the call's questions)
            saved = {key: value for key, value in (saved or {}).items() if key in ('tutor', 'coach')}
            # The review rates each, unless the learner would not give feedback on it now.
            subjects = {**clean_subjects(answers, {'tutor', 'coach'} - set(saved), set(rated) | {'tutor', 'coach'}), **saved}
            for subject in ('tutor', 'coach'):
                form[subject], form[f'{subject}_rating'] = subjects[subject]['text'], subjects[subject]['rating']
                form[f'{subject}_declined'] = bool(subjects[subject].get('declined'))
        return complete(ticket.pk, user, form, acting_agent=agent)
    if outcome == DECLINED:
        if len(note.strip()) < 10:
            raise ValueError('Say what they said when they declined to give feedback (at least 10 characters).')
        close_without_feedback(ticket.pk, user, 'refused', note, acting_agent=agent, on_call=True)
        return True
    raise ValueError(ASK_FOR_FEEDBACK)


def apply_pending_outcome(ticket, link, match):
    """Attach this call to the outcome already saved for its Call press (flagged if Zoom's result contradicts it), or
    apply an outcome held for Zoom before outcomes were applied straight away."""
    if link.outcome:
        # Zoom changed the result of a call that already has its outcome (e.g. answered, now cut off): check it again.
        flag_mismatch(ticket, link.outcome, match)
        return
    intent = CallIntent.objects.filter(matched_call=match.call).first()
    if not intent:
        return
    saved = ticket.events.filter(kind='outcome', data__intent_id=intent.pk, call__isnull=True).order_by('-id').first()
    if saved:
        link.outcome, link.outcome_at = saved.data.get('outcome', ''), timezone.now()
        link.save(update_fields=['outcome', 'outcome_at'])
        if link.outcome == 'no_answer':
            mark_voicemail(match, SPECIALIST)
        event(ticket, 'outcome_call_linked', {'outcome': link.outcome, 'result': match.call.result,
                                              'outcome_event': saved.pk}, match.agent, call=match.call)
        flag_mismatch(ticket, link.outcome, match)
        return
    pending = ticket.events.filter(kind='outcome_pending', data__intent_id=intent.pk).order_by('-id').first()
    if not pending or ticket.status == 'resolved':
        return
    data = pending.data
    try:
        callback_at = parse_moment(data['callback_at']) if data.get('callback_at') else None
        check_call_result(data['outcome'], match.call)
        check_outcome(ticket, data['outcome'], data.get('option', ''), data.get('note', ''), callback_at)
    except ValueError as exc:
        event(ticket, 'outcome_pending_dropped', {'reason': str(exc), 'pending_event': pending.pk}, match.agent, call=match.call)
        return
    apply_outcome(ticket, link, match.agent, None, data['outcome'], data.get('option', ''), data.get('note', ''), callback_at)


def confirm_review_meeting(ticket, agent, actor):
    """A reached next-day call confirms the learner's Outlook review meeting. Never stops the call being saved (for
    example before the review meeting tables exist)."""
    from .review_meetings import confirmed
    try:
        with transaction.atomic(using=DB):
            confirmed(ticket, agent, actor)
    except DatabaseError:
        logger.exception('Review meeting of case %s not marked confirmed', ticket.pk)


def apply_outcome(ticket, link, agent, actor, outcome, option, note, callback_at, intent=None):
    """Record a validated outcome on a locked case and move the case on. Without ``link`` (no call from Zoom) it is
    saved on the case alone; ``intent`` is then the Call press whose call is attached if Zoom reports it later."""
    if link is not None:
        if not system_case_calls().filter(pk=link.pk).exists():
            raise ValueError('A verified call started from this system is required.')
        link.outcome, link.outcome_at = outcome, timezone.now()
        link.save(update_fields=['outcome', 'outcome_at'])
        if outcome == 'no_answer':
            mark_voicemail(link.match, SPECIALIST)
    promises = PROMISES.get(ticket.source_type, {})
    # MVP: agreeing to book is accepted as the close, because booking proof is not connected yet.
    closes_now = outcome == 'reached' and option in promises and promises[option] is None
    ticket.resolution_option = option
    ticket.promised_at = None  # any new outcome replaces an earlier promise
    # callback_at is the follow-up the specialist chose; without one each outcome has its own default.
    if outcome == 'callback':
        ticket.status, ticket.next_followup_at = 'pending_learner', callback_at
    elif outcome in {'wrong_number', 'refused'}:
        # Recorded with the note on the case; the case comes back to the list next working day.
        ticket.status, ticket.next_followup_at = 'pending_verification', callback_at or next_workday_morning(timezone.now())
    elif outcome == 'reached' and not closes_now:
        # The promise's deadline is when the case returns if no proof has closed it by then.
        if promises:
            ticket.promised_at = promise_deadline(ticket.source_type, option, timezone.now())
        ticket.status = 'pending_verification'
        ticket.next_followup_at = callback_at or ticket.promised_at or next_workday_morning(timezone.now())
    elif outcome == 'no_answer':
        # Held until the chosen follow-up, else the next working morning, then back at the bottom of the list.
        ticket.status, ticket.next_followup_at = 'new', callback_at or next_workday_morning(timezone.now())
    release_fields(ticket)
    ticket.save()
    data = {'outcome': outcome, 'option': option, 'note': note, 'callback_at': callback_at.isoformat() if callback_at else None,
            'promised_at': ticket.promised_at.isoformat() if ticket.promised_at else None}
    if link is None:
        data['without_call'] = True
        if intent:
            data['intent_id'] = intent.pk
    event(ticket, 'outcome', data, agent, actor, call=link.match.call if link else None)
    if outcome == 'reached' and ticket.source_type == 'reminder':
        confirm_review_meeting(ticket, agent, actor)
    if closes_now:
        close(ticket, agent, 'agent', option, {'note': note, 'promise': option}, actor)
