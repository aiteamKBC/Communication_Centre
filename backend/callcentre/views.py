import json
import logging
import uuid
from datetime import date, datetime, time, timedelta
from functools import wraps
from urllib.parse import urlencode

from django.conf import settings
from django.core import signing
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied, SuspiciousOperation
from django.db import DatabaseError, transaction
from django.db.models import Avg, Count, F, Max, OuterRef, Q, Subquery
from django.http import Http404, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import attendance_edits, contact_history, delegation, email_settings, employer_check, helpdesk, lms_booking, optional_calls, review_meetings, satisfaction_email
from .aptem_summaries import parse_date_safe
from .learner_satisfaction import FORM_KEYS as FEEDBACK_FORM_KEYS, close_without_feedback, complete as complete_learner_feedback, held_feedback
from .access import is_director, refused
from .ai import ai_enabled, call_reviews
from .cycle_requests import request_call_sync
from .allocation import learner_owner, manager_owners, owners
from .employer_desk import apart_key, assigned_agent, given_apart, optional, specialists
from .booking_email import (NO_BOOKING_EMAIL, employer_signature_missing, readiness as booking_email_readiness,
                            recipient_for, render as render_booking_email, send as send_booking_email, send_coach_notice,
                            send_confirmation)
from .booking_links import booking_links
from .call_log import call_log, call_snapshot
from .db import DB
from .zoom_phone import ZoomError
from .evidence import satisfaction_evidence
from .models import Agent, CaseCall, CaseTicket, CycleState, EmployerSatisfaction, TicketEvent
from .reports import performance
from .call_scope import system_case_calls
from .history import monthly_history
from .lecture_details import add_learner_tutors, add_lecture_times, add_lecture_tutors
from .case_filters import add_filter_contexts
from .rules import (LONDON, OPTIONS, PROMISES, REVIEW_CATEGORIES, SPECIALIST_CLOSES, case_kind, contact_key, contact_keys, days_late, email_key, holidays_from,
                    is_late, late_cutoff, missed_call, next_workday, normalize_phone, parse_moment, priority, promise_missed, same_contact)
from .recall import states as recall_states
from .services import COACH_ONCE_KINDS, NOT_DISCUSSED, CloseBlocked, Conflict, case_blockers, coach_given, recent_coach_answers, complete_case, answer_owed, answer_question, case_answers, owed_feedback, form_url, agent_for, call_contact, can_work, claim, close, create_intent, event, open_call, operating_agent, plan_outcome, record_outcome, release, release_fields, reopen, resolve, save_call

logger = logging.getLogger(__name__)


ISSUE_NAMES = {
    'attendance': 'Lecture',
    'pr': 'Progress review',
    'mcm': 'MCM',
    'pr_missed': 'Missed progress review',
    'mcm_missed': 'Missed MCM',
    'signature': 'Missing signature',
    'otj': 'OTJ',
    'epa': 'EPA',
    'reminder': 'Reminder',
    'manual': 'Extra call',
    'learner_satisfaction': 'Learner satisfaction',
    'employer_feedback': 'Employer satisfaction',
    'tech_support': 'Technical issue',
}
# Tomorrow's appointments, by the session type the booking source records (sources.load_bookings).
APPOINTMENT_NAMES = {
    'pr': 'Progress review',
    'mcm': 'Monthly coaching meeting',
    'support': 'Coach support session',
    'first-session': 'First session',
    'lms-introduction': 'LMS introduction',
}


def issue_json(ticket):
    data = ticket.source_data if isinstance(ticket.source_data, dict) else {}
    name = ''
    if ticket.source_type == 'attendance':
        name = str(data.get('module') or '').strip()
        if data.get('catchup_no_show'):
            name = 'Missed catch-up' + (f' — {name}' if name else '')
    elif ticket.source_type == 'reminder':
        kind = str(data.get('session_type') or '').strip()
        name = APPOINTMENT_NAMES.get(kind, kind.replace('-', ' ').capitalize())
    elif ticket.source_type == 'manual':
        name = str(data.get('title') or '').strip()
    elif ticket.source_type == 'tech_support':
        name = ' · '.join(str(data.get(key) or '') for key in ('ticket', 'subcategory') if data.get(key))
    elif ticket.source_type in REVIEW_CATEGORIES:
        name = str(data.get('review_type') or '').strip()
    return {
        'id': ticket.pk,
        'source_type': ticket.source_type,
        'status': ticket.status,
        'issue_name': name or ISSUE_NAMES.get(ticket.source_type, ticket.source_type.title()),
        'issue_date': ticket.overdue_since,
        'missed_lecture': {
            'module': str(data.get('module') or '').strip(),
            'title': str(data.get('module') or '').strip(),
            'date': ticket.overdue_since,
            'starts_at': None, 'ends_at': None, 'time_status': 'missing',
            # The LMS attendance row it came from, to name its tutor (add_lecture_tutors); empty until named.
            'ref': str(data.get('attendance_key') or ''), 'tutor': '',
        } if ticket.source_type == 'attendance' else None,
    }


def epa_dates(ticket):
    """Dates from the last Aptem snapshot, without querying or changing source records."""
    if ticket.source_type != 'epa':
        return {}
    data = ticket.source_data if isinstance(ticket.source_data, dict) else {}
    metrics = data.get('epa_metrics')
    metrics = metrics if isinstance(metrics, dict) else {}
    return {
        'programme_end_date': parse_date_safe(metrics.get('end_date')),
        'gateway_review_date': parse_date_safe(metrics.get('gateway_review_date')),
    }


def guarded(refuse):
    """A view for active signed-in accounts that ``refuse`` lets in (it answers None for them, else the response),
    answering every error in JSON."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated or not request.user.is_active:
                return JsonResponse({'detail': 'An active signed-in account is required.'}, status=401)
            denied = refuse(request.user)
            if denied:
                return denied
            try:
                return fn(request, *args, **kwargs)
            except ObjectDoesNotExist:
                return JsonResponse({'detail': 'Record not found.'}, status=404)
            except PermissionDenied as exc:
                return JsonResponse({'detail': str(exc)}, status=403)
            except Conflict as exc:
                return JsonResponse({'detail': str(exc)}, status=409)
            except (ValueError, TypeError, KeyError) as exc:
                # A FieldError names the form field to fix; the page shows the message next to it.
                field = getattr(exc, 'field', '')
                return JsonResponse({'detail': str(exc) or 'Invalid request.', **({'field': field} if field else {})}, status=400)
            except ZoomError as exc:
                return JsonResponse({'detail': str(exc), 'source': 'zoom'}, status=502)
            except DatabaseError:
                return JsonResponse({'detail': 'Call Centre is temporarily unavailable. Check database connectivity.'}, status=503)
            except (Http404, SuspiciousOperation):
                raise   # Django answers these itself
            except Exception as exc:  # noqa: BLE001 - always answer the page in JSON, with a reference to find it in the log
                return server_error(request, exc)
        return never_cache(wrapper)
    return decorator


# Engagement Centre directors and specialists. ``refused`` is looked up on each request, so tests can replace it.
authenticated = guarded(lambda user: refused(user))


def server_error(request, exc):
    """An unexpected error: logged in full with a reference the page shows, so it can be found in the server log. While
    DEBUG is on (a developer's machine) the page is also told what failed and where."""
    reference = uuid.uuid4().hex[:8].upper()
    logger.exception('Call Centre error %s on %s %s', reference, request.method, request.path)
    payload = {'detail': f'Something went wrong on the server (reference {reference}). Nothing was changed if the action '
                         'was not completed; tell the developer this reference.', 'reference': reference}
    if settings.DEBUG:
        import traceback
        frames = [frame for frame in traceback.extract_tb(exc.__traceback__) if 'site-packages' not in frame.filename]
        where = frames[-1] if frames else None
        payload['debug'] = {'error': f'{type(exc).__name__}: {exc}'[:500],
                            'where': f'{where.filename.rsplit("backend", 1)[-1]}:{where.lineno} in {where.name}' if where else ''}
    return JsonResponse(payload, status=500)


def body(request, limit=16000):
    if len(request.body) > limit:
        raise ValueError('Request too large.')
    data = json.loads(request.body or '{}')
    if not isinstance(data, dict):
        raise ValueError('A JSON object is required.')
    return data


def with_last_call(cases):
    """Annotate each case with its latest call's Zoom result, which flags a missed call."""
    latest = system_case_calls().filter(ticket=OuterRef('pk')).exclude(processed_result='').order_by(
        '-match__call__started_at', '-match__call_id')
    return cases.annotate(last_call_result=Subquery(latest.values('processed_result')[:1]))


def with_followup_agent(cases):
    """Annotate each case with the specialist whose saved call set its current follow-up: the latest outcome
    recorded on the case since it was last reopened. Null when no specialist's call has set one."""
    latest = TicketEvent.objects.filter(ticket=OuterRef('pk'), kind__in=('outcome', NOT_DISCUSSED)).filter(
        Q(ticket__evidence_after__isnull=True) | Q(created_at__gt=F('ticket__evidence_after'))).order_by('-created_at', '-id')
    return cases.annotate(followup_agent_id=Subquery(latest.values('agent_id')[:1]))


def rank(ticket, now):
    """List order: a learner who called and was missed first, then the case priority."""
    return (bool(getattr(ticket, 'called_back_at', None)), *priority(ticket, now))


def with_callbacks(tickets):
    """Mark each case whose learner called and is still waiting for a call back (inbound.open_callbacks)."""
    from .inbound import open_callbacks
    waiting = open_callbacks()
    for ticket in tickets:
        ticket.called_back_at = waiting.get(email_key(ticket.learner_email))
    return tickets


def ticket_json(ticket):
    now = timezone.now()
    active_claim = bool(ticket.claimed_by_id and ticket.last_activity_at and ticket.last_activity_at > now - timedelta(minutes=30))
    score = priority(ticket, now)
    call_email, call_phone = call_contact(ticket)
    call_name = ticket.manager_name if employer_signature_missing(ticket) else ticket.learner_name
    employer_learners = ticket.source_data.get('learners', []) if ticket.source_type == 'employer_feedback' else []
    if employer_learners and ticket.status != 'resolved' and not ticket.archived:
        from .sources import cached_directory
        active = cached_directory().active
        employer_learners = [person for person in employer_learners if person.get('email', '').strip().lower() in active]
    return {
        **issue_json(ticket), **epa_dates(ticket), 'source_id': ticket.source_id,
        'module': str(ticket.source_data.get('module') or '').strip(),
        'learner_email': ticket.learner_email, 'learner_name': ticket.learner_name, 'learner_phone': ticket.learner_phone,
        'call_email': call_email, 'call_name': call_name, 'call_phone': call_phone,
        'contact_key': contact_key(ticket),
        'programme_status': ticket.source_data.get('programme_status', ''),
        'contact_sources': ticket.source_data.get('contact_sources', {}),
        'satisfaction_next_due_at': ticket.source_data.get('next_due_at'),
        'employer_learners': employer_learners,
        'coach': ticket.coach, 'organisation': ticket.organisation, 'programme': ticket.programme,
        'manager_name': ticket.manager_name, 'manager_email': ticket.manager_email,
        'status': ticket.status, 'risk': ticket.risk, 'claimed_by': ticket.claimed_by.display_name if active_claim else None,
        'claimed_agent_id': ticket.claimed_by_id if active_claim else None, 'last_actor': ticket.last_actor,
        'last_action_at': ticket.last_action_at, 'attempts': ticket.attempts, 'next_followup_at': ticket.next_followup_at,
        'due_at': ticket.due_at, 'sla_breached': ticket.status != 'resolved' and is_late(ticket.due_at, now),
        'sla_days_overdue': days_late(ticket.due_at, now),
        'learner_days_overdue': score[3], 'misses': ticket.misses, 'booking_at': ticket.booking_at,
        'ai_summary': ticket.ai_summary, 'ai_confidence': ticket.ai_confidence, 'resolution_option': ticket.resolution_option,
        'resolved_at': ticket.resolved_at, 'resolved_by': ticket.resolved_by, 'archived': ticket.archived,
        'created_at': ticket.created_at, 'escalated': ticket.escalated, 'source_data': ticket.source_data,
        'booking_links': booking_links(ticket.coach), 'bookable': lms_booking.session_types(ticket),
        'booking_email': ticket.source_type not in NO_BOOKING_EMAIL or employer_signature_missing(ticket),
        'learner_signature_missing': bool((ticket.source_data or {}).get('learner_signature_missing')),
        'employer_signature_missing': employer_signature_missing(ticket),
        'promised_at': ticket.promised_at, 'promise_missed': promise_missed(ticket, now), 'missed_call': missed_call(ticket),
        'called_back_at': getattr(ticket, 'called_back_at', None),
        # What the learner can agree to (option -> days to do it); without options the specialist closes the case.
        'promises': PROMISES.get(ticket.source_type, {}), 'specialist_closes': ticket.source_type in SPECIALIST_CLOSES,
        # Missed lectures: the same session with another group of the learner's cohort (alternative_sessions.py).
        # Not shown to specialists for now (user decision 2026-10-28): the group and date are not suggested to learners
        # until the LMS has a confirmed alternative-lecture logic. Without it the call guide and the "Attend this lecture
        # with another group" option use the general wording. The worker still records them on the case.
        # 'alternative_session': {'starts_at': ticket.alternative_session_at, 'group': ticket.alternative_group}
        # if ticket.alternative_session_at else None,
        # Next-day progress reviews: the employer (line manager) is confirmed too.
        'employer_check': employer_check.state(ticket),
        'purpose': str(ticket.source_data.get('purpose') or '') if isinstance(ticket.source_data, dict) else '',
        # A manager's call about a missed review listed by hand: 'mcm' or 'pr' (rules.case_kind); booking follows it.
        'missed_review': str(ticket.source_data.get('missed') or '') if ticket.source_type == 'manual' and isinstance(ticket.source_data, dict) else '',
        'requested_by': str(ticket.source_data.get('requested_by') or '') if isinstance(ticket.source_data, dict) else '',
        # An extra call's form (e.g. Zoho Forms) the specialist fills in on the call; closing it asks them to tick it saved.
        'form_url': form_url(ticket),
        'helpdesk': {key: ticket.source_data.get(key) for key in (
            'ticket', 'subcategory', 'description', 'raised_by', 'helpdesk_status', 'helpdesk_reason', 'helpdesk_checked_at',
            'helpdesk_error')} if ticket.source_type == 'tech_support' else None,
        'priority_why': f"Risk: {ticket.risk}; SLA: {'overdue' if score[2] else 'within due date'}; learner overdue: {score[3]} days; misses: {ticket.misses}; tomorrow: {bool(score[5])}; failed attempts: {ticket.attempts}",
    }


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def satisfaction_email_view(request, pk):
    data = body(request) if request.method == 'POST' else {}
    agent_id = data.get('agent_id') if request.method == 'POST' else request.GET.get('agent_id')
    agent = operating_agent(request.user, int(agent_id) if agent_id else None)
    if request.method == 'POST':
        return JsonResponse(satisfaction_email.send(pk, request.user, data, acting_agent=agent))
    ticket = CaseTicket.objects.get(pk=pk)
    can_work(ticket, request.user, acting_agent=agent)
    return JsonResponse(satisfaction_email.draft(ticket))


@authenticated
@require_POST
@csrf_protect
def call_sync(request):
    """An in-page (Smart Embed) call ended: the worker syncs Zoom's call history straight away.

    Only a nudge: nothing the browser reports is stored. The call, its result and the case evidence still come
    from Zoom's own call history.
    """
    if not agent_for(request.user) and not is_director(request.user):
        raise PermissionDenied('An active agent profile is required.')
    return JsonResponse({'queued': request_call_sync(request.user.get_username())})


@authenticated
@require_GET
def config(request):
    agent = agent_for(request.user)
    agents = Agent.objects.filter(active=True, user__is_active=True)
    if not is_director(request.user):
        agents = agents.filter(user=request.user)
    return JsonResponse({
        'csrf_token': get_token(request), 'agent_id': agent.pk if agent else None,
        'is_manager': is_director(request.user), 'is_superuser': request.user.is_superuser,
        'agents': list(agents.order_by('zoom_account').values(
            'id', 'display_name', 'zoom_account', 'zoom_phone_number')),
        'email_mode': email_settings.current()['email_mode'], 'ai_enabled': ai_enabled(),
        'helpdesk': helpdesk.enabled(),
        'sources': list(CycleState.objects.filter(name__startswith='source:').values('name', 'last_success_at', 'details')),
        'cycle': CycleState.objects.filter(name='cycle').values('last_success_at', 'details', 'locked_until').first(),
    })


OVERVIEW_CASE_LIMIT = 3000


def report_month(request, today):
    """The requested report month as (first day, last day so far), plus London-time bounds [lower, upper)."""
    month = request.GET.get('month') or today.strftime('%Y-%m')
    start = date.fromisoformat(month + '-01')
    if start > today or start.year < 2020:
        raise ValueError('Choose a month up to the current month.')
    following = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    end = min(following - timedelta(days=1), today)
    return month, start, end, (datetime.combine(start, time.min, tzinfo=LONDON),
                               datetime.combine(end + timedelta(days=1), time.min, tzinfo=LONDON))


def review_meeting_summaries(tickets):
    """Each next-day reminder's Outlook meeting: its status, the learner's reply, whether it can be cancelled here."""
    try:
        with transaction.atomic(using=DB):
            return {pk: review_meetings.summary_json(meeting) for pk, meeting in review_meetings.meetings_for(tickets).items()}
    except DatabaseError:   # before review_meetings.sql has run
        logger.warning('Review meetings unavailable; reminders are shown without their Outlook meeting.')
        return {}


@authenticated
@require_GET
def overview(request):
    """Everything the Engagement Centre screens render: active cases in priority order and call stats for a month."""
    now = timezone.now()
    today = now.astimezone(LONDON).date()
    month, start, end, bounds = report_month(request, today)
    report = performance(start, end)
    agent = agent_for(request.user)
    is_manager = is_director(request.user)

    tickets = with_callbacks(list(with_followup_agent(with_last_call(CaseTicket.objects.open().select_related('claimed_by')))))
    tickets.sort(key=lambda ticket: rank(ticket, now), reverse=True)
    allocated = owners()
    employers = manager_owners(allocated)
    # With employer specialists, employer cases are shared between them and their own learners are in the shared queue.
    team = specialists()
    active = {row['id'] for row in report['agents']}
    cases = []
    listed = tickets[:OVERVIEW_CASE_LIMIT]
    # One contact per person, also when only some of their cases carry the person ID.
    keys = contact_keys(listed)
    # An extra call given to someone other than the learner's specialist is a contact of its own (given_apart).
    keys = {ticket.pk: apart_key(keys[ticket.pk], given_apart(ticket, allocated, team, active)) for ticket in listed}
    meetings = review_meeting_summaries(listed)
    # The director's tasks: which cases another specialist covers for now.
    coverage = delegation.Coverage(today=today)
    covers = coverage.resolve(tickets, {ticket.pk: ticket.followup_agent_id for ticket in tickets})
    # Cases held after an unanswered call, which their list can recall now, with the tries used.
    recalls = recall_states(listed, now)
    # Missed reviews that do not ask about the coach again: the learner gave that feedback this week (coach_given).
    recent = recent_coach_answers({ticket.learner_email for ticket in listed if case_kind(ticket) in COACH_ONCE_KINDS})
    for ticket in listed:
        item = ticket_json(ticket)
        item['coach_given'] = coach_given(ticket, recent)
        item['contact_key'] = keys[ticket.pk]
        item['meeting'] = meetings.get(ticket.pk)
        # An optional call (optional_calls) belongs to the specialist who made it and is on nobody else's list.
        item['optional'] = optional(ticket.source_data)
        item.pop('source_data')
        item.pop('priority_why')
        item['followup_agent_id'] = ticket.followup_agent_id
        # An extra call a director gave a specialist is on their desk only, whoever looks after the learner.
        assigned = assigned_agent(ticket.source_type, ticket.source_data, active)
        item['assigned'] = bool(assigned)
        if item['optional']:
            owner = ticket.source_data.get('agent_id')
        elif assigned:
            owner = assigned
        elif ticket.source_type == 'employer_feedback' or employer_signature_missing(ticket):
            owner = None if team else employers.get(ticket.learner_email)
        else:
            owner = learner_owner(ticket.learner_email, allocated)
        item['allocated_agent_id'] = owner if item['optional'] or assigned or owner not in team else None
        item['cover'] = delegation.cover_json(covers[ticket.pk]) if ticket.pk in covers else None
        item['recall'] = recalls.get(ticket.pk)
        cases.append(item)

    add_lecture_times(cases)
    add_lecture_tutors(cases)
    add_learner_tutors(cases)
    add_filter_contexts(cases)
    agents = []
    for row in report['agents']:
        current = next((day for day in row['daily'] if day['date'] == today.isoformat()), None)
        agents.append({
            'id': row['id'], 'display_name': row['name'], 'zoom_account': row['account'],
            'zoom_phone_number': row['zoom_phone_number'], 'target_seconds': row['daily_target_minutes'] * 60,
            # Calls, answered and seconds include calls made from the Events hub; event_* is that part of them.
            'today': {'attempts': current['calls'], 'connected': current['answered'], 'seconds': current['seconds'],
                      'event_attempts': current['event_calls'], 'event_connected': current['event_answered'],
                      'event_seconds': current['event_seconds']} if current
            else {'attempts': 0, 'connected': 0, 'seconds': 0, 'event_attempts': 0, 'event_connected': 0, 'event_seconds': 0},
            'month': {'attempts': row['calls'], 'connected': row['answered'], 'seconds': row['seconds'],
                      'event_attempts': row['event_calls'], 'event_connected': row['event_answered'],
                      'event_seconds': row['event_seconds'],
                      'resolved': row['resolved'], 'pending': row['pending'], 'sla_breaches': row['sla_breaches'],
                      'unique_learners': row['unique_learners'], 'emails': row['emails'],
                      'daily': [{'day': day['date'], 'attempts': day['calls'], 'connected': day['answered'],
                                 'seconds': day['seconds'], 'event_seconds': day['event_seconds']} for day in row['daily']]},
            'sync': row['sync'],
        })

    return JsonResponse({
        'today': today.isoformat(), 'next_workday': next_workday(today).isoformat(), 'holidays': holidays_from(today),
        'month': month, 'generated_at': now,
        'access': {
            'role': 'director' if is_manager else 'operator' if agent else 'viewer',
            'agent_id': agent.pk if agent else None, 'is_superuser': request.user.is_superuser,
            'display_name': (agent.display_name if agent else '') or request.user.get_full_name() or request.user.get_username(),
            'email': request.user.email,
        },
        'agents': agents, 'employer_specialists': sorted(team), 'cases': cases,
        'tasks': [delegation.task_json(task) for task in coverage.tasks],
        'absences': [{'agent_id': item.agent_id, 'line_cover_id': item.line_cover_id, 'started_at': item.started_at,
                      'started_by': item.started_by} for item in delegation.open_absences().values()], 'cases_truncated': len(tickets) > OVERVIEW_CASE_LIMIT,
        'resolutions': report['resolutions'], 'unclaimed_breaches': report['unclaimed_breaches'],
        'sources': list(CycleState.objects.filter(name__startswith='source:').values('name', 'last_success_at', 'details')),
        'cycle': CycleState.objects.filter(name='cycle').values('last_success_at', 'details').first(),
        'connections': {'calling': bool(agent), 'email_mode': email_settings.current()['email_mode'], 'ai': ai_enabled()},
        # AI call ratings name specialists' weak calls: managers see everyone's, a specialist only their own.
        'call_reviews': call_reviews(*bounds, list(Agent.objects.filter(active=True, user__is_active=True))) if is_manager
        else call_reviews(*bounds, [agent], own_only=True) if agent else None,
    })


@authenticated
@require_GET
def queue(request):
    view = request.GET.get('view', 'queue')
    if view not in {'queue', 'tomorrow', 'due', 'ai', 'history'}:
        raise ValueError('Invalid queue view.')
    page = int(request.GET.get('page', 1))
    if not 1 <= page <= 100000:
        raise ValueError('Invalid page.')
    qs = CaseTicket.objects.select_related('claimed_by').exclude(source_type='satisfaction')
    if view == 'history':
        qs = qs.filter(Q(status='resolved') | Q(archived=True))
    else:
        qs = qs.open()
        if view == 'due':
            qs = qs.filter(due_at__lt=late_cutoff(timezone.now()))
        if view == 'ai':
            qs = qs.filter(status='ai_suggested_close')
        if view == 'tomorrow':
            tomorrow = next_workday(timezone.now().astimezone(LONDON).date())
            from datetime import datetime, time
            qs = qs.filter(source_type='reminder', booking_at__gte=datetime.combine(tomorrow, time.min, tzinfo=LONDON),
                           booking_at__lt=datetime.combine(tomorrow + timedelta(days=1), time.min, tzinfo=LONDON))
    for name in ('coach', 'source_type', 'status'):
        value = request.GET.get(name, '').strip()
        if value:
            qs = qs.filter(**{name: value})
    if request.GET.get('due') == 'overdue':
        qs = qs.filter(due_at__lt=late_cutoff(timezone.now()))
    elif request.GET.get('due') == 'within':
        qs = qs.filter(due_at__gte=late_cutoff(timezone.now()))
    text = request.GET.get('q', '').strip()[:200]
    if text:
        qs = qs.filter(Q(learner_email__icontains=text) | Q(learner_name__icontains=text) | Q(learner_phone__icontains=text))
    claimed = Q(claimed_by__isnull=False, last_activity_at__gt=timezone.now() - timedelta(minutes=30))
    if request.GET.get('claimed') == 'yes':
        qs = qs.filter(claimed)
    elif request.GET.get('claimed') == 'no':
        qs = qs.exclude(claimed)
    emails = None
    if view == 'history':
        latest = (qs.values('learner_email').annotate(latest=Max('resolved_at'))
                  .order_by(F('latest').desc(nulls_last=True), 'learner_email'))
        total = latest.count()
        emails = [row['learner_email'] for row in latest[(page - 1) * 30:page * 30]]
        qs = qs.filter(learner_email__in=emails)
    groups = {}
    now = timezone.now()
    for ticket in with_callbacks(list(with_last_call(qs))):
        group = groups.setdefault(ticket.learner_email, {'learner_email': ticket.learner_email,
            'learner_name': ticket.learner_name, 'coach': ticket.coach, 'learner_phone': ticket.learner_phone,
            'tickets': [], '_priority': rank(ticket, now)})
        group['tickets'].append(ticket_json(ticket))
        group['_priority'] = max(group['_priority'], rank(ticket, now))
    if emails is not None:
        selected = sorted(groups.values(), key=lambda g: emails.index(g['learner_email']))
    else:
        ordered = sorted(groups.values(), key=lambda g: (g['_priority'], g['learner_email']), reverse=True)
        total = len(groups)
        selected = ordered[(page - 1) * 30:page * 30]
    for group in selected:
        group.pop('_priority')
    add_lecture_times([item for group in selected for item in group['tickets']])
    add_lecture_tutors([item for group in selected for item in group['tickets']])
    add_learner_tutors([item for group in selected for item in group['tickets']])
    coaches = list(CaseTicket.objects.exclude(coach='').values_list('coach', flat=True).distinct().order_by('coach'))
    return JsonResponse({'groups': selected, 'total': total, 'page': page, 'has_next': page * 30 < total, 'coaches': coaches})


@authenticated
@require_GET
def detail(request, pk):
    ticket = with_last_call(CaseTicket.objects.select_related('claimed_by')).get(pk=pk)
    page = int(request.GET.get('event_page', 1))
    if not 1 <= page <= 100000:
        raise ValueError('Invalid timeline page.')
    events = ticket.events.order_by('-id')
    calls = system_case_calls(ticket.calls.all()).select_related('match__call', 'match__agent').order_by('-match__call__started_at')
    issues = CaseTicket.objects.open().filter(same_contact(ticket) if ticket.learner_email else Q(pk=ticket.pk))
    person_id = ticket.source_data.get('person_id')
    if person_id and ticket.source_type != 'employer_feedback':
        same_person = Q(source_data__person_id=person_id)
        if ticket.learner_email:
            same_person |= same_contact(ticket)
        issues = CaseTicket.objects.open().exclude(source_type='employer_feedback').filter(same_person)
    # An extra call given to someone other than the learner's specialist is not with the learner's other cases, and
    # they are not with it (given_apart).
    allocated, team = owners(), specialists()
    apart = given_apart(ticket, allocated, team)
    issues = [issue for issue in issues if given_apart(issue, allocated, team) == apart]
    payload = ticket_json(ticket)
    if apart:
        payload['contact_key'] = apart_key(payload['contact_key'], apart)
    payload['meeting'] = review_meeting_summaries([ticket]).get(ticket.pk)
    payload['manager_phone'] = employer_check.manager_phone(ticket)
    # What the case still needs before the specialist can complete and close it (Full case shows it in red).
    payload['complete_missing'] = case_blockers(ticket)
    recent = recent_coach_answers([ticket.learner_email])
    payload['coach_given'] = coach_given(ticket, recent)
    add_lecture_times([payload])
    issue_rows = [{**issue_json(issue), 'programme': issue.programme, 'learner_email': issue.learner_email, 'created_at': issue.created_at, 'booking_at': issue.booking_at,
                   'next_followup_at': issue.next_followup_at, 'coach_given': coach_given(issue, recent)} for issue in issues]
    add_lecture_tutors([payload, *issue_rows])
    add_learner_tutors([payload, *issue_rows])
    return JsonResponse({'ticket': payload,
        'issues': issue_rows,
        'events': list(events.values('id', 'kind', 'actor', 'data', 'call_id', 'created_at')[(page - 1) * 50:page * 50]),
        'has_more_events': events.count() > page * 50,
        'calls': [{'call_id': item.match.call_id, 'agent': item.match.agent.display_name, 'agent_id': item.match.agent_id,
                   'manual': item.match.manual, 'result': item.match.call.result, 'started_at': item.match.call.started_at,
                   'duration_seconds': item.match.call.duration_seconds, 'outcome': item.outcome,
                   'current': item.match.call.started_at >= (ticket.evidence_after or ticket.created_at)} for item in calls],
        'emails': list(ticket.emails.order_by('-id').values('id', 'kind', 'status', 'mode', 'subject', 'text', 'error', 'created_at')[:30]),
        # A call just made to this learner whose outcome is not saved yet: recorded for all its cases at once.
        'open_call': open_call(ticket, operating_agent(request.user, int(request.GET['agent_id'])) if request.GET.get('agent_id')
                               else agent_for(request.user)),
        # Satisfaction feedback saved before Zoom reported its call: still waiting, or dropped (call not answered).
        'held_feedback': held_feedback(ticket),
        # Feedback typed in the case with no call in progress (tutor, coach or LMS), shown under its question.
        'answers': case_answers(ticket),
        # Questions the learner said they would call back to answer: shown until answered, whatever became of the case.
        'owed': owed_feedback(ticket.learner_email),
        # Full case: everything done with this person across all their cases (?history=1).
        **({'history': contact_history.history(ticket, request.user, agent_for(request.user))} if request.GET.get('history') else {}),
    })


def dial_json(intent, agent):
    """What the browser needs to dial a call: the Zoom Phone link, and the cases the call covers."""
    zoom_url = 'zoomphonecall://' + intent.number
    caller_id = normalize_phone(agent.zoom_phone_number)
    if caller_id:
        zoom_url += '?' + urlencode({'callerid': caller_id})
    return {'intent_id': intent.pk, 'zoom_url': zoom_url, 'tel_url': 'tel:' + intent.number,
            'number': intent.number, 'caller_id': caller_id,
            # The cases this call covers: the after-call form records exactly these.
            'ticket_ids': sorted(intent.tickets.values_list('pk', flat=True))}


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def optional_call(request):
    """An employer specialist's optional calls: GET the learner directory to choose from, POST to call a learner."""
    if request.method == 'GET':
        agent = operating_agent(request.user, int(request.GET['agent_id']) if request.GET.get('agent_id') else None)
        optional_calls.require_caller(request.user, agent)
        return JsonResponse({'learners': optional_calls.directory()})
    data = body(request)
    agent = operating_agent(request.user, data.get('agent_id'))
    optional_calls.require_caller(request.user, agent)
    case, intent = optional_calls.start(agent, data.get('learner_email'), request.user.get_username())
    satisfaction = intent.tickets.exclude(pk=case.pk).filter(source_type='learner_satisfaction').first()
    return JsonResponse({**dial_json(intent, agent), 'case_id': case.pk, 'satisfaction_case_id': satisfaction.pk if satisfaction else None})


@authenticated
@require_POST
@csrf_protect
def action(request, pk, command):
    # A whole call carries every case's outcome and note.
    data = body(request, limit=64000 if command == 'save_call' else 16000)
    agent = operating_agent(request.user, data.get('agent_id'))
    if command in ('claim', 'call'):
        if not agent:
            raise PermissionDenied('Ask a manager to set up your agent profile before claiming or calling.')
        if command == 'claim':
            ticket = claim(pk, agent, actor=request.user.get_username())
            return JsonResponse({'ticket': ticket_json(ticket)})
        intent = create_intent(pk, agent, actor=request.user.get_username(), contact_role=str(data.get('call_role') or ''),
                               recall=data.get('recall') is True)
        return JsonResponse(dial_json(intent, agent))
    if command == 'complete_feedback':
        completed = complete_learner_feedback(pk, request.user, {key: data.get(key) for key in FEEDBACK_FORM_KEYS}, acting_agent=agent)
        # Completed now; when Zoom has not reported the call yet, the worker fetches it now to attach it.
        if not completed:
            request_call_sync(request.user.get_username())
        return JsonResponse({'ok': True, 'held': False})
    elif command == 'extra_feedback':
        optional_calls.extra_feedback(pk, request.user, data, acting_agent=agent)
    elif command == 'answer_question':
        return JsonResponse({'ok': True, 'answer': answer_question(pk, request.user, str(data.get('subject') or ''),
                                                                   data.get('answer'), acting_agent=agent,
                                                                   case_ids=data.get('case_ids') if isinstance(data.get('case_ids'), list) else None)})
    elif command == 'answer_owed':
        return JsonResponse({'ok': True, 'answer': answer_owed(pk, request.user, str(data.get('subject') or ''),
                                                               data.get('answer'), acting_agent=agent)})
    elif command == 'release':
        release(pk, request.user, acting_agent=agent)
    elif command == 'resolve':
        resolve(pk, request.user, note=str(data.get('note', ''))[:5000], option=data.get('option', 'other'), acting_agent=agent)
    elif command == 'complete':
        try:
            complete_case(pk, request.user, option=str(data.get('option') or ''), note=str(data.get('note', ''))[:5000],
                          form_saved=data.get('form_saved') is True, acting_agent=agent)
        except CloseBlocked as exc:
            return JsonResponse({'detail': str(exc), 'missing': exc.missing}, status=400)
    elif command == 'plan':
        # A case's outcome, applied now: the case's last call is attached now or when Zoom reports it; never refused for want of one.
        applied = plan_outcome(pk, request.user, data.get('outcome', ''), option=data.get('option', ''),
                               note=str(data.get('note', ''))[:5000],
                               callback_at=parse_moment(data['callback_at']) if data.get('callback_at') else None, acting_agent=agent)
        if not applied:
            request_call_sync(request.user.get_username())
        return JsonResponse({'ok': True, 'applied': applied})
    elif command == 'save_call':
        items = data.get('items')
        if not isinstance(items, list) or len(items) > 50 or not all(
                isinstance(item, dict) and type(item.get('id')) is int and isinstance(item.get('outcome'), str) for item in items):
            raise ValueError('Send each case with its outcome.')
        applied = save_call(pk, request.user, items, note=str(data.get('note', ''))[:5000],
                            callback_at=parse_moment(data['callback_at']) if data.get('callback_at') else None, acting_agent=agent,
                            answers=data.get('answers'))
        if not applied:
            request_call_sync(request.user.get_username())
        return JsonResponse({'ok': True, 'applied': applied})
    elif command == 'employer_check':
        return JsonResponse({'ok': True, 'employer_check': employer_check.record(
            pk, request.user, str(data.get('result', '')), data.get('note', ''), acting_agent=agent)})
    elif command == 'employer_call':
        return JsonResponse(employer_check.dial(pk, request.user, acting_agent=agent))
    elif command == 'close_review':
        close_without_feedback(pk, request.user, data.get('reason', ''), data.get('note', ''), acting_agent=agent)
    elif command == 'reopen':
        reopen(pk, request.user, str(data.get('note', ''))[:5000], acting_agent=agent)
    elif command == 'outcome':
        record_outcome(pk, request.user, int(data['call_id']), data['outcome'], option=data.get('option', ''),
                       note=str(data.get('note', ''))[:5000], callback_at=parse_moment(data['callback_at']) if data.get('callback_at') else None,
                       acting_agent=agent)
    elif command in ('note', 'archive', 'reject_ai'):
        with transaction.atomic(using=DB):
            ticket = CaseTicket.objects.select_for_update().get(pk=pk)
            agent = can_work(ticket, request.user, acting_agent=agent)
            note = str(data.get('note', '')).strip()[:5000]
            if command == 'archive':
                if not is_director(request.user) or ticket.status != 'resolved':
                    raise PermissionDenied('Only managers can archive resolved cases.')
                ticket.archived = True
            elif command == 'reject_ai':
                if ticket.status != 'ai_suggested_close':
                    raise Conflict('There is no pending AI suggestion.')
                ticket.status = 'new'
                release_fields(ticket)
            elif not note:
                raise ValueError('Enter a note.')
            if ticket.claimed_by_id and agent and ticket.claimed_by_id == agent.pk:
                ticket.last_activity_at = timezone.now()
            ticket.save()
            event(ticket, command, {'note': note}, agent, None if agent else request.user.get_username())
    else:
        raise ValueError('Unknown action.')
    return JsonResponse({'ok': True})


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def booking(request, pk):
    """Book a coach session in the LMS calendar for this case's learner (GET: who, what and the free times)."""
    ticket = CaseTicket.objects.get(pk=pk)
    data = body(request) if request.method == 'POST' else {}
    agent_id = data.get('agent_id') if request.method == 'POST' else request.GET.get('agent_id')
    agent = operating_agent(request.user, int(agent_id) if agent_id else None)
    can_work(ticket, request.user, acting_agent=agent)
    if ticket.status == 'resolved' or ticket.archived:
        raise Conflict('This case is closed.')
    if not lms_booking.session_types(ticket):
        raise Conflict('Coach sessions are not booked from employer calls.')
    try:
        if request.method == 'GET':
            person = lms_booking.lms_learner(ticket.learner_email)
            lecture = lms_booking.missed_lecture(ticket) if ticket.source_type == 'attendance' else None
            slots = lms_booking.free_slots(person['coach_email'])
            return JsonResponse({
                'coach': {'name': person['coach_name'], 'email': person['coach_email']},
                'learner': {'name': person['name'], 'email': person['email']},
                'types': [{'key': key, 'label': lms_booking.TITLES[key]} for key in lms_booking.session_types(ticket)],
                'lecture': lecture and {'date': lecture['date'], 'title': lecture['title']},
                'reasons': [{'key': key, 'label': label} for key, label in lms_booking.REASONS.items()],
                'timezone': 'Europe/London',
                'slots': [{'start': s.isoformat(), 'date': s.date().isoformat(), 'time': s.strftime('%H:%M')} for s in slots],
            })
        booked = lms_booking.book(ticket, str(data.get('session_type', '')), parse_moment(data['start']),
                                  data.get('request_id'), agent.display_name if agent else request.user.get_username(),
                                  str(data.get('reason_category', '')), str(data.get('reason_note', '')))
    except lms_booking.Unavailable as exc:
        return JsonResponse({'detail': str(exc)}, status=503)
    return booked_response(request, pk, data, agent, booked)


def booked_response(request, pk, data, agent, booked):
    """Record a made booking on the case (a booked catch-up closes a missed-lecture case), then email the learner."""
    record = {'session_type': data['session_type'], 'event_key': booked['event_key'], 'start': booked['start'].isoformat(),
              'coach': booked['coach'], 'join_url': booked['join_url'], 'lms_report_id': booked['report_id'],
              'link_warning': booked['link_warning']}
    actor = None if agent else request.user.get_username()
    with transaction.atomic(using=DB):
        ticket = CaseTicket.objects.select_for_update().get(pk=pk)
        if not booked['replayed'] or not ticket.events.filter(kind='session_booked', data__event_key=record['event_key']).exists():
            event(ticket, 'session_booked', record, agent, actor)
        # Booking completes the calling task; a no-show creates a separate case.
        if data['session_type'] == lms_booking.CATCH_UP and ticket.status != 'resolved':
            previous_booking = ticket.source_data.get('catchup_booking') or {}
            if booked['replayed'] and previous_booking.get('event_key') == record['event_key']:
                record = previous_booking  # Replay does not carry the report linkage.
            ticket.source_data = {**ticket.source_data, 'catchup_booking': record}
            close(ticket, agent, 'agent', 'catch_up_session',
                  {'note': 'Catch-up booked in the LMS.', 'booking': record}, actor)
    try:
        confirmation = send_confirmation(pk, booked, data['session_type'], agent, actor)
    except Exception:
        # The booking is made and recorded; a confirmation problem must not report it as failed.
        logger.exception('Booking confirmation email failed for case %s', pk)
        confirmation = {'status': 'failed', 'recipient': booked.get('learner_email', ''),
                        'error': 'Something went wrong while sending it.'}
    try:
        who = agent.display_name if agent else request.user.get_username()
        coach_notice = send_coach_notice(pk, booked, data['session_type'], who, agent, actor)
    except Exception:
        logger.exception('Booking email to the coach failed for case %s', pk)
        coach_notice = {'status': 'failed', 'recipient': booked.get('coach_email', ''),
                        'error': 'Something went wrong while sending it.'}
    return JsonResponse({'booking': record, 'warning': booked['link_warning'] or booked.get('option_warning', ''),
                         'confirmation': confirmation, 'coach_notice': coach_notice}, status=201)


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def ticket_attendance(request, pk):
    """A missed-lecture case's attendance panel: the learner's lectures around the missed one (GET), and a correction
    made on the call, written to the LMS register (POST)."""
    ticket = CaseTicket.objects.get(pk=pk)
    if ticket.source_type != 'attendance':
        raise ValueError('Attendance is shown for missed-lecture cases only.')
    if request.method == 'POST':
        data = body(request)
        agent = operating_agent(request.user, int(data['agent_id']) if data.get('agent_id') else None)
        can_work(ticket, request.user, acting_agent=agent)
        changes = data.get('changes')
        if not isinstance(changes, list) or not all(isinstance(item, dict) for item in changes):
            raise ValueError('Choose the lectures to correct.')
        attendance_edits.apply_edits(ticket, request.user, agent, [(str(item.get('ref', '')), str(item.get('action', '')))
                                                                    for item in changes],
                                     str(data.get('reason', '')), data.get('note', ''))
    return JsonResponse(attendance_edits.panel(ticket))


@authenticated
@require_POST
@csrf_protect
def booking_email(request, pk):
    """Render the booking email for this case (default or reworded) with what it still needs to be sent. Sends nothing."""
    ticket = CaseTicket.objects.get(pk=pk)
    if ticket.source_type in NO_BOOKING_EMAIL and not employer_signature_missing(ticket):
        raise ValueError('This case has no booking email.')
    data = body(request)
    agent = operating_agent(request.user, int(data['agent_id']) if data.get('agent_id') else None)
    if not agent and not is_director(request.user):
        raise PermissionDenied('An active agent profile or manager permission is required.')
    sender = agent.display_name if agent else (request.user.get_full_name() or request.user.get_username())
    recipient_role = str(data.get('recipient_role') or '')
    if recipient_role not in ('', 'learner', 'employer'):
        raise ValueError('Invalid email recipient.')
    draft = render_booking_email(ticket, sender, data.get('subject'), data.get('message'), recipient_role=recipient_role)
    return JsonResponse({**draft, 'recipient': recipient_for(ticket, recipient_role), 'checks': booking_email_readiness(ticket, recipient_role),
                         'mode': email_settings.current()['email_mode']})


@authenticated
@require_POST
@csrf_protect
def booking_email_send(request, pk):
    """Send the booking email (as shown in the preview) to the learner and record it on the case."""
    data = body(request)
    agent = operating_agent(request.user, int(data['agent_id']) if data.get('agent_id') else None)
    if not agent and not is_director(request.user):
        raise PermissionDenied('An active agent profile or manager permission is required.')
    sender = agent.display_name if agent else (request.user.get_full_name() or request.user.get_username())
    return JsonResponse(send_booking_email(pk, request.user, sender, data, acting_agent=agent))


@authenticated
@require_POST
@csrf_protect
def tech_issue(request, pk):
    """Raise the learner of case ``pk`` as a technical support ticket and open a technical-issue case to follow it.
    The requester is the case's learner, never an email from the request."""
    data = body(request)
    agent = operating_agent(request.user, int(data['agent_id']) if data.get('agent_id') else None)
    if not agent:
        raise PermissionDenied('An agent profile is required to raise a technical issue.')
    try:
        request_key = str(uuid.UUID(str(data.get('request_key', ''))))
    except ValueError:
        raise ValueError('The request key is missing or invalid.') from None
    origin = CaseTicket.objects.get(pk=pk)
    can_work(origin, request.user, acting_agent=agent)
    try:
        case, created = helpdesk.raise_issue(origin, agent, request.user.get_username(), str(data.get('subcategory', '')),
                                             str(data.get('description', '')), request_key)
    except helpdesk.HelpdeskError as exc:
        return JsonResponse({'detail': str(exc)}, status=502)
    return JsonResponse({'id': case.pk, 'ticket': case.source_data['ticket'], 'created': created}, status=201 if created else 200)


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def ticket_meeting(request, pk):
    """The Outlook review meeting of a next-day reminder. GET: the times it can move to (the coach's free slots).
    POST ``cancel``: cancel it at the learner's request; ``reschedule``: move it to one of those times. Outlook tells the
    attendees, the LMS calendar entry follows, the coach gets a note, and the case and the meeting record it."""
    data = body(request) if request.method == 'POST' else {}
    agent_id = data.get('agent_id') if request.method == 'POST' else request.GET.get('agent_id')
    agent = operating_agent(request.user, int(agent_id) if agent_id else None)
    with transaction.atomic(using=DB):
        ticket = CaseTicket.objects.select_for_update().get(pk=pk)
        can_work(ticket, request.user, acting_agent=agent)
        if ticket.status == 'resolved' or ticket.archived:
            raise Conflict('This case is closed.')
    meeting = review_meetings.meeting_for(ticket)
    if meeting is None:
        raise Conflict('No Outlook meeting is linked to this case.')
    try:
        if request.method == 'GET':
            refused = review_meetings.cancellable(meeting)
            if refused:
                raise Conflict(refused)
            return JsonResponse({'meeting': review_meetings.summary_json(meeting), 'start': meeting.start_at.isoformat(),
                                 'coach': meeting.coach_email, 'timezone': 'Europe/London',
                                 'times': [{'start': s.isoformat(), 'date': s.date().isoformat(), 'time': s.strftime('%H:%M')}
                                           for s in review_meetings.free_times(meeting)]})
        actor = request.user.get_full_name() or request.user.get_username()
        action = data.get('action')
        if action == 'cancel':
            meeting = review_meetings.cancel(meeting.pk, str(data.get('reason', '')), data.get('note', ''), agent, actor, ticket=ticket)
            event(ticket, 'meeting_cancelled', {'meeting_id': meeting.pk, 'start': meeting.start_at.isoformat(),
                                                'reason': meeting.cancel_reason}, agent, None if agent else actor)
        elif action == 'reschedule':
            old = meeting.start_at
            meeting = review_meetings.reschedule(meeting.pk, parse_moment(data['start']), str(data.get('reason', '')),
                                                 data.get('note', ''), agent, actor, ticket=ticket)
            event(ticket, 'meeting_rescheduled', {'meeting_id': meeting.pk, 'from': old.isoformat(), 'to': meeting.start_at.isoformat(),
                                                  'reason': str(data.get('reason', ''))}, agent, None if agent else actor)
        else:
            raise ValueError('Choose to cancel or reschedule the meeting.')
    except lms_booking.Unavailable as exc:
        return JsonResponse({'detail': str(exc)}, status=503)
    return JsonResponse({'ok': True, 'meeting': review_meetings.summary_json(meeting), 'start': meeting.start_at.isoformat()})


@authenticated
@require_GET
def review_meetings_view(request):
    """The audit of the coaches' review meetings for a director: each with its status, the learner's reply, who
    confirmed or cancelled it and when; one meeting with its full history when ``id`` is given."""
    if not is_director(request.user):
        raise PermissionDenied('Only managers can see the review meeting audit.')
    if request.GET.get('id'):
        meeting = review_meetings.ReviewMeeting.objects.get(pk=int(request.GET['id']))
        item = review_meetings.meeting_json(meeting, meeting.events.order_by('at', 'id'))
        reminders = CaseTicket.objects.filter(source_type='reminder', learner_email=meeting.learner_email,
                                              booking_at=meeting.start_at).values_list('pk', flat=True) if meeting.learner_email else []
        return JsonResponse({'meeting': item, 'case_ids': list(reminders)})
    today = timezone.now().astimezone(LONDON).date()
    start = date.fromisoformat(request.GET.get('from') or today.isoformat())
    end = date.fromisoformat(request.GET.get('to') or (today + timedelta(days=review_meetings.DAYS_AHEAD)).isoformat())
    if start > end or (end - start).days > 120:
        raise ValueError('Choose up to 120 days, with the start before the end.')
    status = request.GET.get('status', 'all')
    result = review_meetings.listing(start, end, status, request.GET.get('q', ''))
    state = CycleState.objects.filter(name='source:outlook_reviews').first()
    result['sync'] = {'last_success_at': state.last_success_at.isoformat() if state and state.last_success_at else None,
                      'error': (state.details or {}).get('error', '') if state else ''}
    result['from'], result['to'] = start.isoformat(), end.isoformat()
    return JsonResponse(result)


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def review_outcomes_view(request):
    """What happened at each past review meeting (review_outcomes.py), for a manager to review. GET ``from``/``to``:
    the meetings and their outcomes. POST ``id``, ``decision``, ``note``: record the reviewer's decision."""
    if not is_director(request.user):
        raise PermissionDenied('Only managers can review meeting outcomes.')
    from . import review_outcomes
    from .sources import test_learner_emails
    actor = request.user.get_full_name() or request.user.get_username()
    if request.method == 'POST':
        data = body(request)
        return JsonResponse({'item': review_outcomes.review(int(data['id']), data.get('decision', ''), data.get('note', ''), actor)})
    today = timezone.now().astimezone(LONDON).date()
    start = date.fromisoformat(request.GET.get('from') or (today - timedelta(days=14)).isoformat())
    end = date.fromisoformat(request.GET.get('to') or today.isoformat())
    if start > end or (end - start).days > 120:
        raise ValueError('Choose up to 120 days, with the start before the end.')
    result = review_outcomes.listing(start, end, excluded=test_learner_emails())
    state = CycleState.objects.filter(name='source:review_outcomes').first()
    result['sync'] = {'configured': review_outcomes.enabled(),
                      'last_success_at': state.last_success_at.isoformat() if state and state.last_success_at else None,
                      'error': (state.details or {}).get('error', '') if state else ''}
    result['decisions'] = review_outcomes.DECISIONS
    result['from'], result['to'] = start.isoformat(), end.isoformat()
    return JsonResponse(result)


@authenticated
@require_GET
def my_call_reviews(request):
    """Every AI-rated call of one specialist in a month: their own, or any specialist's for a manager."""
    today = timezone.now().astimezone(LONDON).date()
    _, _, _, bounds = report_month(request, today)
    agent_id = request.GET.get('agent_id')
    if agent_id and is_director(request.user):
        agent = Agent.objects.get(pk=int(agent_id))
    else:
        agent = agent_for(request.user)
        if agent is None or (agent_id and int(agent_id) != agent.pk):
            raise PermissionDenied('You can only see your own call reviews.')
    reviews = call_reviews(*bounds, [agent], own_only=True, all_calls=True)
    return JsonResponse({'agent_id': agent.pk, 'counts': reviews['agents'][agent.pk], 'calls': reviews['calls']})


@authenticated
@require_GET
def agent_report(request):
    today = timezone.now().astimezone(LONDON).date()
    start = date.fromisoformat(request.GET.get('from', today.isoformat()))
    end = date.fromisoformat(request.GET.get('to', today.isoformat()))
    if start > end or end > today or (end - start).days > 365:
        raise ValueError('Choose a date range of at most 366 days, ending no later than today.')
    return JsonResponse(performance(start, end))


@never_cache
@authenticated
@require_GET
def my_history(request):
    now = timezone.now()
    today = now.astimezone(LONDON).date()
    month, _, _, (lower, upper) = report_month(request, today)
    page = int(request.GET.get('page', '1'))
    if not 1 <= page <= 1000000:
        raise ValueError('Invalid page.')
    agent_id = request.GET.get('agent_id')
    if agent_id and is_director(request.user):
        agent = Agent.objects.select_related('user').get(pk=int(agent_id))
    else:
        agent = agent_for(request.user)
        if agent is None or (agent_id and int(agent_id) != agent.pk):
            raise PermissionDenied('You can only see your own monthly achievements.')
    return JsonResponse({
        'month': month, 'current_month': today.strftime('%Y-%m'), 'timezone': 'Europe/London',
        'agent': {'id': agent.pk, 'name': agent.display_name, 'email': agent.user.email},
        **monthly_history(agent, lower, upper, now, page),
    })


CALL_LOG_DAYS = {1, 7, 30, 90}


@authenticated
@require_GET
def desk_progress_view(request):
    """What each specialist worked today, for the progress of their lists (desk_progress): a director sees everyone's,
    a specialist only their own (the counts on their Your lists cards)."""
    from .desk_progress import worked
    today = timezone.now().astimezone(LONDON).date()
    if is_director(request.user):
        return JsonResponse({'day': today.isoformat(), 'worked': worked(today)})
    agent = agent_for(request.user)
    if agent is None:
        raise PermissionDenied('Only a specialist or a manager can see list progress.')
    return JsonResponse({'day': today.isoformat(), 'worked': [row for row in worked(today) if row['agent_id'] == agent.pk]})


@authenticated
@require_GET
def call_log_view(request):
    """Calls started from the system and what each did to its cases: a specialist's own, or for a manager everyone's
    (or one specialist's)."""
    now = timezone.now()
    days = int(request.GET.get('days', '7'))
    page = int(request.GET.get('page', '1'))
    if days not in CALL_LOG_DAYS or not 1 <= page <= 100000:
        raise ValueError('Invalid period or page.')
    agent_id = request.GET.get('agent_id')
    manager = is_director(request.user)
    if manager:
        agents = [Agent.objects.get(pk=int(agent_id))] if agent_id else None
    else:
        agent = agent_for(request.user)
        if agent is None or (agent_id and int(agent_id) != agent.pk):
            raise PermissionDenied('You can only see your own calls.')
        agents = [agent]
    # Today means since midnight in London; longer periods are rolling.
    lower = (datetime.combine(now.astimezone(LONDON).date(), time.min, tzinfo=LONDON) if days == 1 else now - timedelta(days=days))
    payload = call_log(lower, now + timedelta(seconds=1), agents, page, now=now)
    if manager:
        payload['agents'] = list(Agent.objects.filter(active=True).order_by('display_name').values('id', 'display_name'))
    return JsonResponse(payload)


@authenticated
@require_GET
def call_snapshot_view(request, pk):
    """One call and its cases as they were when the specialist called: a manager's review, read only."""
    if not is_director(request.user):
        raise PermissionDenied('Only a manager can review a call this way.')
    return JsonResponse(call_snapshot(pk))


@authenticated
@require_GET
def satisfaction_report(request):
    surveys = EmployerSatisfaction.objects.select_related('ticket').order_by('-quarter', 'manager_email')
    quarter = request.GET.get('quarter', '')
    if quarter:
        surveys = surveys.filter(quarter=quarter)
    page = int(request.GET.get('page', 1))
    if page < 1:
        raise ValueError('Invalid page.')
    return JsonResponse({'surveys': list(surveys.values('id', 'ticket_id', 'manager_email', 'organisation', 'quarter',
        'score', 'comment', 'responded_at', 'expires_at', 'ticket__status', 'ticket__escalated')[(page - 1) * 30:page * 30]),
        'has_next': surveys.count() > page * 30,
        'trend': list(EmployerSatisfaction.objects.filter(score__isnull=False).values('quarter', 'organisation')
                      .annotate(average=Avg('score'), responses=Count('id')).order_by('quarter', 'organisation'))})


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def satisfaction_dashboard_view(request):
    """The director's satisfaction dashboard (GET ``period``: all, 30, 90 or 365 days); POST asks the worker for a new AI
    analysis of every review."""
    from . import satisfaction_insights
    if not is_director(request.user):
        raise PermissionDenied('Only managers can see the satisfaction dashboard.')
    if request.method == 'POST':
        if not satisfaction_insights.ai_enabled():
            raise ValueError('AI analysis is switched off on the server (CALLCENTRE_AI_ENABLED and an OpenAI key).')
        asked = satisfaction_insights.ask_for_analysis(request.user.get_username())
        return JsonResponse({'ok': True, 'asked': asked})
    return JsonResponse(satisfaction_insights.dashboard(request.GET.get('period', 'all')))


@never_cache
@require_http_methods(['GET', 'POST'])
@csrf_protect
def survey(request, token):
    try:
        signed = signing.loads(token, salt='callcentre-survey', max_age=30 * 86400)
        with transaction.atomic(using=DB):
            item = EmployerSatisfaction.objects.select_for_update().get(pk=signed['id'], nonce=signed['nonce'])
            if item.responded_at or item.expires_at <= timezone.now():
                return render(request, 'callcenter/survey.html', {'message': 'This survey link has expired or has already been used.'}, status=410)
            if request.method == 'POST':
                score = int(request.POST.get('score', '0'))
                if score not in range(1, 6):
                    raise ValueError('Choose a score from 1 to 5.')
                item.score, item.comment, item.responded_at = score, request.POST.get('comment', '').strip()[:5000], timezone.now()
                item.save(update_fields=['score', 'comment', 'responded_at'])
                ticket = CaseTicket.objects.select_for_update().get(pk=item.ticket_id)
                ticket.escalated = score <= 2
                ticket.save(update_fields=['escalated'])
                event(ticket, 'survey_response', {'survey_id': item.pk, 'score': score, 'low_score': score <= 2}, actor='Employer')
                resolve(ticket.pk, evidence=satisfaction_evidence(ticket))
                return render(request, 'callcenter/survey.html', {'message': 'Thank you. Your feedback has been recorded.'})
            score = request.GET.get('score', '')
            return render(request, 'callcenter/survey.html', {'scores': range(1, 6), 'selected': score})
    except (signing.BadSignature, ObjectDoesNotExist, ValueError, KeyError, TypeError):
        return render(request, 'callcenter/survey.html', {'message': 'This survey link or response is invalid.'}, status=400)


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def inbound_view(request):
    """Missed calls to follow up: learners' call-backs (their specialist) and enquiries from unknown numbers (directors,
    and the specialist an enquiry was given to)."""
    from . import inbound
    agent = agent_for(request.user)
    if not agent and not is_director(request.user):
        raise PermissionDenied('An agent profile or director access is required.')
    if request.method == 'POST':
        data = body(request)
        assign_to = data.get('agent_id')
        inbound.change(int(data.get('id') or 0), request.user, agent, str(data.get('action') or ''), data.get('note', ''),
                       int(assign_to) if assign_to else None)
        return JsonResponse({'ok': True})
    kind = request.GET.get('kind', 'callback')
    status = request.GET.get('status', 'open')
    days = int(request.GET.get('days', '7'))
    if kind not in (inbound.Inbound.CALLBACK, inbound.Inbound.ENQUIRY, inbound.VOICEMAIL) or status not in ('open', 'done', 'all')             or days not in CALL_LOG_DAYS:
        raise ValueError('Invalid list, status or period.')
    of_agent = None
    if request.GET.get('agent_id') and is_director(request.user):
        of_agent = Agent.objects.filter(pk=int(request.GET['agent_id']) if request.GET['agent_id'].isdigit() else 0).select_related('user').first()
        if not of_agent:
            raise ValueError('That specialist is not in the list.')
    payload = inbound.listing(request.user, agent, kind, status, days, of_agent=of_agent)
    if is_director(request.user):
        payload['agents'] = list(Agent.objects.filter(active=True).order_by('display_name').values('id', 'display_name'))
    return JsonResponse(payload)


@authenticated
@require_GET
def scorecard_view(request):
    """One week's scorecards (any past week, Monday to Sunday): a director sees every specialist, a specialist their own."""
    from .scorecard import scorecards, week_of
    today = timezone.now().astimezone(LONDON).date()
    monday = week_of(date.fromisoformat(request.GET.get('week') or today.isoformat()))
    if monday > today:
        raise ValueError('Choose this week or an earlier one.')
    if is_director(request.user):
        return JsonResponse(scorecards(monday))
    agent = agent_for(request.user)
    if not agent:
        raise PermissionDenied('An agent profile is required.')
    return JsonResponse(scorecards(monday, [agent]))


@authenticated
@require_GET
def missing_recordings_view(request):
    """Answered calls Zoom kept no recording of (no transcript, no AI review): everyone's for a director, else one's own."""
    from .scorecard import missing_recordings
    days = int(request.GET.get('days', '7'))
    if days not in CALL_LOG_DAYS:
        raise ValueError('Invalid period.')
    now = timezone.now()
    agents = None
    if not is_director(request.user):
        agent = agent_for(request.user)
        if not agent:
            raise PermissionDenied('An agent profile is required.')
        agents = [agent]
    return JsonResponse({'calls': missing_recordings(now - timedelta(days=days), now, agents, now)})


@authenticated
@require_GET
def transcript_search_view(request):
    """Which calls mentioned a phrase: every specialist's for a director, else one's own."""
    from .transcript_search import search
    days = int(request.GET.get('days', '30'))
    if days not in CALL_LOG_DAYS:
        raise ValueError('Invalid period.')
    agent = None
    if not is_director(request.user):
        agent = agent_for(request.user)
        if not agent:
            raise PermissionDenied('An agent profile is required.')
    return JsonResponse(search(request.GET.get('q', ''), days, agent))


@authenticated
@require_GET
def live_view(request):
    """Calls ringing or in progress now (Zoom's webhooks): everyone's for a director, one's own for a specialist, with
    whether webhooks are on at all (without them nothing is live)."""
    from . import live_calls, presence, zoom_accounts
    enabled = any(account.get('webhook_secret') for account in zoom_accounts.stored())
    if is_director(request.user):
        return JsonResponse({'enabled': enabled, 'calls': live_calls.current(), 'presence': presence.current()})
    agent = agent_for(request.user)
    if not agent:
        raise PermissionDenied('An agent profile is required.')
    return JsonResponse({'enabled': enabled, 'calls': live_calls.current(agent)})


@authenticated
@require_GET
def zoom_changes_view(request):
    """What changed in Zoom on the team's numbers (directors)."""
    from .zoom_watch import recent
    if not is_director(request.user):
        raise PermissionDenied('Only a director sees the changes in Zoom.')
    days = int(request.GET.get('days', '30'))
    if days not in CALL_LOG_DAYS:
        raise ValueError('Invalid period.')
    return JsonResponse(recent(days))


@authenticated
@require_GET
def voicemail_audio(request, pk):
    """Play a voicemail: streamed from Zoom, to a director (any voicemail: the Zoom call history) or the specialist who
    sees its missed call."""
    from django.http import FileResponse
    from . import inbound
    from .models import Inbound, ZoomVoicemail
    from .voicemails import audio
    from .zoom_views import current_account_filter
    if is_director(request.user):
        voicemail = ZoomVoicemail.objects.filter(current_account_filter(), pk=pk).first()
        if not voicemail:
            raise PermissionDenied('This voicemail was not found.')
    else:
        agent = agent_for(request.user)
        item = Inbound.objects.filter(voicemail_id=pk).select_related('voicemail').first()
        if not item or not inbound.visible(Inbound.objects.filter(pk=item.pk), request.user, agent).exists():
            raise PermissionDenied('This voicemail is not one of yours.')
        voicemail = item.voicemail
    file, content_type = audio(voicemail)
    response = FileResponse(file, content_type=content_type)
    response['Cache-Control'] = 'no-store'
    return response


@authenticated
@require_GET
def zoom_history_view(request):
    """Directors: every call on the team's Zoom accounts, as Zoom's call history lists them, with filters."""
    from .call_history import history
    if not is_director(request.user):
        raise PermissionDenied('Only a director sees the Zoom call history.')
    keys = ('from', 'to', 'agent_id', 'party', 'direction', 'result', 'q', 'page')
    return JsonResponse(history({key: request.GET.get(key, '') for key in keys}))


@authenticated
@require_GET
def zoom_history_voicemail(request, pk):
    """Directors: one voicemail's transcript and the AI's reading of it."""
    from .call_history import voicemail_detail
    if not is_director(request.user):
        raise PermissionDenied('Only a director sees the Zoom call history.')
    return JsonResponse(voicemail_detail(pk))


@authenticated
@require_POST
@csrf_protect
def delegation_seen(request):
    """The receiver opened their new tasks from the director: their Today banner stops showing them."""
    agent = agent_for(request.user)
    if not agent:
        raise PermissionDenied('Only the specialist the tasks were given to can mark them seen.')
    return JsonResponse({'ok': True, 'seen': delegation.mark_seen(agent, body(request).get('task_ids'))})
