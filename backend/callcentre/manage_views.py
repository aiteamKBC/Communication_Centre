"""Call-centre endpoints that replace legacy dashboard pieces not ported as-is.

* ``agents`` / ``agent_detail`` replace the Django admin page managers used to set up
  Zoom agent profiles (directors only: Django super admins). Profiles are created by ticking
  Call centre access in Django admin (``access.sync_agent``).
* ``activity_log`` replaces ``GET /api/coaches/all``: instead of shipping every
  ``coaches_data`` column to the browser, it returns one month of outbound Zoom calls
  already matched to learners and coaches.
* ``learners`` / ``call_requests`` back the director's "Request a call": a manager picks a
  learner from the merged LMS + Aptem directory and adds a call to the calling register.
"""
from collections import Counter
import json
import random
import uuid
from datetime import date, datetime, time, timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError, IntegrityError, ProgrammingError, transaction
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from . import attendance_edits, booking_links, email_log, delegation, extra_calls, do_not_call, phone_numbers, email_settings, employer_desk, event_emails, mailer, zoom_accounts, zoom_lines
from .access import is_director
from .allocation import owners
from .call_scope import system_calls
from .db import DB
from .errors import FieldError
from .models import Agent, Allocation, AllocationHistory, CallMatch, CaseTicket, CoachBookingPage, ZoomPhoneCall
from .rules import LONDON, MISSED_REVIEWS, email_key, normalize_phone
from .services import Conflict, event, expire_claims
from .sources import coach_email, learner_directory, learner_modules, rows
from .views import authenticated, body

REQUEST_LIMIT = 300
AGENT_FIELDS = ('display_name', 'zoom_email', 'zoom_user_id', 'zoom_phone_number', 'zoom_account',
                'daily_talk_target_minutes', 'active')


def require_manager(user):
    if not is_director(user):
        raise PermissionDenied('Only managers can manage agents.')


def agent_json(agent):
    return {'id': agent.pk, 'user_id': agent.user_id, 'user_email': agent.user.email,
            **{field: getattr(agent, field) for field in AGENT_FIELDS}}


def save_agent(agent, data):
    account = str(data.get('zoom_account') or '') if 'zoom_account' in data else agent.zoom_account
    if account != agent.zoom_account and account not in zoom_accounts.labels():
        raise FieldError('zoom_account', 'Choose one of the Zoom accounts on this page.')
    for field in AGENT_FIELDS:
        if field in data:
            setattr(agent, field, data[field])
    check_line(agent)
    try:
        agent.full_clean()
    except ValidationError as exc:
        field, errors = next(iter(exc.message_dict.items()))
        raise FieldError(field, ' '.join(errors)) from None
    agent.save()
    if not agent.active:
        # Switched off: the cases they were working on go back to the list now, not after the 30-minute claim.
        expire_claims(timezone.now(), agent)
    return agent


def check_line(agent):
    """One listed number per specialist: a number from the Phone numbers list, held by no other active specialist,
    whose Zoom account the specialist then takes, so a call on it can only be theirs."""
    number = normalize_phone(agent.zoom_phone_number) if agent.zoom_phone_number else ''
    agent.zoom_phone_number = number
    if not number:
        return
    lines = {line['number']: line for line in zoom_lines.stored()}
    if lines and number not in lines:
        raise FieldError('zoom_phone_number', 'Choose the phone number from the Phone numbers list (add it there first).')
    if lines.get(number, {}).get('account'):
        agent.zoom_account = lines[number]['account']
    if agent.active:
        other = Agent.objects.filter(active=True, zoom_phone_number=number).exclude(pk=agent.pk).first()
        if other:
            raise FieldError('zoom_phone_number', f'{other.display_name} already has {number}: one number per specialist. '
                             'Give them another number first.')


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def agents(request):
    require_manager(request.user)
    if request.method == 'POST':
        data = body(request)
        user = get_user_model().objects.using(DB).filter(pk=int(data.get('user_id') or 0), is_active=True).first()
        if user is None:
            raise ValueError('Choose an active account.')
        if Agent.objects.filter(user=user).exists():
            raise ValueError('This account already has an agent profile.')
        agent = save_agent(Agent(user=user), data)
        return JsonResponse({'agent': agent_json(agent)}, status=201)
    taken = set(Agent.objects.values_list('user_id', flat=True))
    users = get_user_model().objects.using(DB).filter(is_active=True).order_by('first_name', 'last_name', 'email')
    return JsonResponse({
        'agents': [agent_json(agent) for agent in Agent.objects.select_related('user').order_by('display_name')],
        'accounts': [{'id': user.pk, 'email': user.email,
                      'name': f'{user.first_name} {user.last_name}'.strip() or user.username}
                     for user in users if user.pk not in taken],
    })


@authenticated
@require_http_methods(['PATCH'])
@csrf_protect
def agent_detail(request, pk):
    require_manager(request.user)
    agent = Agent.objects.select_related('user').get(pk=pk)
    return JsonResponse({'agent': agent_json(save_agent(agent, body(request)))})


def phone_keys(value):
    """Unified mode uses exact normalized numbers, never ambiguous suffixes."""
    from .identity import enabled
    from .rules import normalize_phone
    if enabled():
        phone = normalize_phone(value)
        return [phone] if phone else []
    digits = ''.join(ch for ch in str(value or '') if ch.isdigit())
    if digits.startswith('0044'):
        digits = digits[2:]
    if digits.startswith('44'):
        digits = '0' + digits[2:]
    if len(digits) == 10 and not digits.startswith('0'):
        digits = '0' + digits
    return [key for key in (digits, digits[-10:], digits[-9:]) if key]


def activity_phone_directory(people=None):
    """Coach caseloads keyed by phone, for labelling calls in the activity log."""
    from .identity import enabled
    if enabled():
        people = people if people is not None else learner_directory()
        return {phone: {'learner_name': p['name'], 'learner_email': p['email'], 'coach': p['coach']}
                for phone, p in people.phone_contacts().items()}
    directory = {}
    for coach in rows(DB, 'SELECT case_owner, learners_json FROM public.coaches_data'):
        learners = coach['learners_json']
        if isinstance(learners, str):
            try:
                learners = json.loads(learners)
            except ValueError:
                learners = []
        for learner in learners if isinstance(learners, list) else []:
            if not isinstance(learner, dict):
                continue
            entry = {'learner_name': str(learner.get('FullName') or ''), 'learner_email': str(learner.get('Email') or ''),
                     'coach': str(coach['case_owner'] or learner.get('LMS__Tutor_Name') or '')}
            for key in phone_keys(learner.get('learner_phone')):
                directory[key] = entry
    return directory


@authenticated
@require_GET
def activity_log(request):
    today = datetime.now(LONDON).date()
    month = request.GET.get('month') or today.strftime('%Y-%m')
    start = date.fromisoformat(month + '-01')
    end = date(start.year + start.month // 12, start.month % 12 + 1, 1)
    outbound = system_calls().filter(direction='outbound')
    # order_by() clears the model's default ordering, which would otherwise defeat DISTINCT.
    months = sorted({value.astimezone(LONDON).strftime('%Y-%m') for value in outbound.order_by().annotate(
        month=TruncMonth('started_at', tzinfo=LONDON)).values_list('month', flat=True).distinct()} | {today.strftime('%Y-%m')},
        reverse=True)
    calls = outbound.filter(started_at__gte=datetime.combine(start, time.min, tzinfo=LONDON),
                            started_at__lt=datetime.combine(end, time.min, tzinfo=LONDON)).exclude(callee_number='')
    from .identity import enabled
    people = learner_directory() if enabled() else None
    directory = activity_phone_directory(people)
    linked = dict(CallMatch.objects.filter(call__in=calls).values_list('call_id', 'learner_email')) if people is not None else {}
    daily, details = {}, []
    for call in calls.order_by('started_at').values('id', 'callee_number', 'started_at', 'result'):
        day = call['started_at'].astimezone(LONDON).date().isoformat()
        answered = call['result'] == 'answered'
        totals = daily.setdefault(day, {'date': day, 'calls': 0, 'answered': 0, 'not_answered': 0})
        totals['calls'] += 1
        totals['answered' if answered else 'not_answered'] += 1
        learner = next((directory[key] for key in phone_keys(call['callee_number']) if key in directory), {})
        if call['id'] in linked:
            person = people.resolve(email=linked[call['id']])
            # Existing call attribution wins over a phone that may have changed owner.
            learner = person['profile'] if person else {'learner_email': linked[call['id']]}
        details.append({'id': call['id'], 'date': day, 'phone': call['callee_number'], 'answered': answered,
                        'learner_name': learner.get('learner_name', ''), 'learner_email': learner.get('learner_email', ''),
                        'coach': learner.get('coach', '')})
    return JsonResponse({'month': month, 'months': months, 'daily': list(daily.values()),
                         'total_calls': len(details), 'recent_calls': details[::-1][:30]})


@authenticated
@require_GET
def learners(request):
    """The merged learner directory for the request form (managers only), with what it filters on: coach, programme,
    cohort, group, employer and the modules each learner is on (from the LMS attendance register; ``modules_available``
    is false when the register could not be read)."""
    require_manager(request.user)
    directory = learner_directory()
    try:
        modules, modules_available = learner_modules(directory), True
    except DatabaseError:
        modules, modules_available = {}, False
    cohorts = getattr(directory, 'cohorts', {})
    off_list = not_callable(directory)
    # Withdrawn and on-break learners are listed too, so a director sees why they cannot be chosen.
    people = sorted([*directory.values(), *getattr(directory, 'inactive', {}).values()],
                    key=lambda p: (p['learner_name'].lower(), p['learner_email']))
    return JsonResponse({'modules_available': modules_available, 'learners': [{
        'email': p['learner_email'], 'name': p['learner_name'], 'phone': p['learner_phone'],
        'programme': p['programme'], 'coach': p['coach'], 'organisation': p['organisation'],
        'cohort': cohorts.get(p['learner_email'], {}).get('cohort', ''),
        'group': cohorts.get(p['learner_email'], {}).get('group', ''),
        'modules': modules.get(p['learner_email'], []),
        **blocked_json(p, off_list),
    } for p in people]})


BLOCKED = {'do_not_call': 'On the Do not call list', 'withdrawn': 'Withdrawn', 'break': 'On a break'}


def not_callable(directory):
    """{main learner email: Do not call entry} for the learners on the Do not call list today."""
    found = {}
    for entry in do_not_call.current() or []:
        email = email_key(entry.learner_email)
        found[directory[email]['learner_email'] if email in directory else email] = entry
    return found


def blocked_json(person, off_list):
    """Why this learner cannot be given an extra call ('' when they can): withdrawn, on a break, or Do not call."""
    status = person.get('status')
    entry = off_list.get(person['learner_email'])
    blocked = status if status in BLOCKED else 'do_not_call' if entry else ''
    note = entry.note if blocked == 'do_not_call' and entry else ''
    return {'blocked': blocked, 'blocked_label': BLOCKED.get(blocked, ''), 'blocked_note': note}


@authenticated
@require_GET
def identity_status(request):
    """Manager-only, read-only identity provenance and review queue (no secret values)."""
    require_manager(request.user)
    from .sources import unified_directory
    try:
        people = unified_directory()
    except Exception:
        return JsonResponse({'detail': 'Identity sources unavailable; no records were changed.'}, status=503)
    return JsonResponse(people.summary())


@authenticated
@require_POST
@csrf_protect
def call_requests(request):
    """Add a manager-requested call for each learner of a list to the calling register as open "manual" cases: on the
    desk of the learner's own specialist (or the shared queue), given to one specialist, or spread at random across the
    specialists on learner calls."""
    require_manager(request.user)
    data = body(request)
    try:
        request_key = str(uuid.UUID(str(data.get('request_key', ''))))
    except ValueError:
        raise ValueError('The request key is missing or invalid.') from None
    title = str(data.get('title', '')).strip()
    purpose = str(data.get('purpose', '')).strip()
    if not 3 <= len(title) <= 180:
        raise ValueError('Enter a call title of 3 to 180 characters.')
    if not 10 <= len(purpose) <= 4000:
        raise ValueError('Explain the purpose and approach in 10 to 4,000 characters.')
    today = timezone.now().astimezone(LONDON).date()
    due = date.fromisoformat(str(data.get('due_date', '')))
    if not today <= due <= today + timedelta(days=365):
        raise ValueError('Choose a due date from today up to a year ahead.')
    emails = data.get('learner_emails')
    if not isinstance(emails, list) or not emails:
        raise ValueError('Choose at least one learner.')
    emails = list(dict.fromkeys(email_key(item) for item in emails))
    if len(emails) > REQUEST_LIMIT:
        raise ValueError(f'Choose at most {REQUEST_LIMIT} learners at a time.')
    people = learner_directory()
    if any(email not in people for email in emails):
        raise ValueError('Choose the learners from the directory. Withdrawn and on-break learners are not called.')
    chosen = [people[email] for email in emails]
    off_list = not_callable(people)
    stopped = [person['learner_name'] or person['learner_email'] for person in chosen if person['learner_email'] in off_list]
    if stopped:
        names = ', '.join(stopped[:5]) + (f' and {len(stopped) - 5} more' if len(stopped) > 5 else '')
        raise ValueError(f'{names} {"is" if len(stopped) == 1 else "are"} on the Do not call list: remove them from the list.')
    typed = str(data.get('phone', '')).strip()
    if typed and len(chosen) > 1:
        raise ValueError('A phone number can be typed for one learner only. Each learner of a list is called on their own number.')
    phones = {person['learner_email']: normalize_phone(typed) if typed else person['learner_phone'] for person in chosen}
    if typed and not phones[chosen[0]['learner_email']]:
        raise ValueError('Enter a valid UK or international phone number.')
    missing = [person['learner_name'] or person['learner_email'] for person in chosen if not phones[person['learner_email']]]
    if missing:
        names = ', '.join(missing[:5]) + (f' and {len(missing) - 5} more' if len(missing) > 5 else '')
        raise ValueError(f'No phone number is recorded for {names}. '
                         + ('Enter the number to call.' if len(chosen) == 1 else 'Remove them from the list.'))
    form = str(data.get('form_url') or '').strip()
    if form and (len(form) > 1000 or urlsplit(form).scheme != 'https' or not urlsplit(form).netloc):
        raise ValueError('Paste the form link as it starts, with https://.')
    # "Manual cancelled MCMs and PRs": each learner's missed review (mcm or pr), so the case books and emails for it.
    missed = {}
    if data.get('missed_reviews') is not None:
        given_missed = data.get('missed_reviews')
        if not isinstance(given_missed, dict):
            raise ValueError('Choose missed MCM or missed PR for each learner.')
        missed = {email_key(key): value for key, value in given_missed.items()}
        unset = [person['learner_name'] or person['learner_email'] for person in chosen
                 if missed.get(person['learner_email']) not in MISSED_REVIEWS]
        if unset:
            names = ', '.join(unset[:5]) + (f' and {len(unset) - 5} more' if len(unset) > 5 else '')
            raise ValueError(f'Choose missed MCM or missed PR for {names}.')
    receivers = request_receivers(data.get('assign'), len(chosen))
    actor = request.user.get_username()
    created = 0
    given = Counter()
    with transaction.atomic(using=DB):
        for person, agent in zip(chosen, receivers):
            details = {'title': title, 'purpose': purpose, 'requested_by': actor}
            if agent:
                details['assigned_agent_id'] = agent.pk
            if form:
                details['form_url'] = form
            if missed:
                details['missed'] = missed[person['learner_email']]
            case, new = CaseTicket.objects.get_or_create(reason_key=f'manual:{person["learner_email"]}:{request_key}', defaults={
                **person, 'learner_phone': phones[person['learner_email']], 'source_type': 'manual', 'risk': 'amber',
                'last_actor': actor, 'due_at': datetime.combine(due, time(17), tzinfo=LONDON), 'source_data': details,
            })
            if new:
                created += 1
                given[agent.display_name if agent else 'their own specialist'] += 1
                event(case, 'created', {'source': 'manual', 'title': title, 'purpose': purpose, 'form_url': form or None,
                                        'missed': details.get('missed'),
                                        'assigned_to': agent.display_name if agent else None}, actor=actor)
    return JsonResponse({'created': created, 'already': len(chosen) - created, 'given': dict(given)},
                        status=201 if created else 200)


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def call_request_lists(request):
    """Director's Extra calls page: each list sent with Request a call and its results; ``?key=`` one list's learners;
    POST ``{"action": "end", "key"}`` ends a list, closing its open calls so they leave the specialists' desks;
    ``{"action": "analyse", "key"}`` asks the worker for a fresh AI analysis of the list now."""
    require_manager(request.user)
    if request.method == 'POST':
        data = body(request)
        if data.get('action') == 'analyse':
            from .request_analysis import ask_for_analysis
            return JsonResponse({'requested': ask_for_analysis(data.get('key'), request.user.get_username())})
        if data.get('action') != 'end':
            raise ValueError('Unknown action.')
        return JsonResponse({'ended': extra_calls.end(data.get('key'), request.user.get_username(), data.get('note'))})
    if request.GET.get('key'):
        return JsonResponse(extra_calls.cases(request.GET['key']))
    return JsonResponse({'lists': extra_calls.lists()})


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def my_call_request_lists(request):
    """A specialist's Extra call report: the lists with extra calls on their desk, each with only their learners and
    calls, and the AI's analysis of the list; POST ``{"action": "analyse", "key"}`` asks for a fresh analysis of a list
    they have calls on. A director previewing a desk passes ``?agent_id=``."""
    from .services import operating_agent
    agent_id = request.GET.get('agent_id')
    agent = operating_agent(request.user, int(agent_id) if agent_id and agent_id.isdigit() else None)
    if not agent:
        raise PermissionDenied('Ask a manager to set up your agent profile first.')
    if request.method == 'POST':
        data = body(request)
        if data.get('action') != 'analyse':
            raise ValueError('Unknown action.')
        extra_calls.cases(data.get('key'), agent)   # a list with none of their calls is not found
        from .request_analysis import ask_for_analysis
        return JsonResponse({'requested': ask_for_analysis(data.get('key'), request.user.get_username())})
    if request.GET.get('key'):
        return JsonResponse(extra_calls.cases(request.GET['key'], agent))
    return JsonResponse({'lists': extra_calls.lists(agent)})


MATCH_LIMIT = 1000


def name_key(value):
    return ' '.join(str(value or '').lower().split())


@authenticated
@require_POST
@csrf_protect
def call_request_match(request):
    """Match the rows of an imported list (name and email) to learners in the directory, for the request form: by
    email (main or second email), else by name when only one learner has it. Nothing is saved."""
    require_manager(request.user)
    entries = body(request).get('rows')
    if not isinstance(entries, list) or not entries or not all(isinstance(entry, dict) for entry in entries):
        raise ValueError('The file has no learners in it.')
    if len(entries) > MATCH_LIMIT:
        raise ValueError(f'Import at most {MATCH_LIMIT} learners at a time.')
    people = learner_directory()
    named = {}
    for person in people.values():
        named.setdefault(name_key(person['learner_name']), []).append(person)
    results = []
    for entry in entries:
        name, email = str(entry.get('name', '')).strip()[:255], email_key(entry.get('email'))[:255]
        result = {'name': name, 'email': email, 'match': None, 'how': '', 'problem': ''}
        same_name = named.get(name_key(name), []) if name_key(name) else []
        if email and email in people:
            person = people[email]
            result['how'] = 'email' if person['learner_email'] == email else 'second email'
        elif len(same_name) == 1:
            person = same_name[0]
            result['how'] = 'name'
        else:
            person = None
            result['problem'] = (f'{len(same_name)} learners are called {name}; add their email to the file.' if same_name
                                 else 'Not found among the active learners (it may be on a break, completed or misspelt).')
        if person:
            result['match'] = {'email': person['learner_email'], 'name': person['learner_name'], 'phone': person['learner_phone']}
        results.append(result)
    return JsonResponse({'rows': results})


def request_receivers(assign, count):
    """Who gets each of ``count`` extra calls: ``'shared'`` (None each: the learner's own specialist), ``'random'`` (the active
    specialists on learner calls who are not marked absent, in random order, each getting an even share), or a
    specialist's id."""
    if assign == 'shared':
        return [None] * count
    if assign == 'random':
        left_out = set(delegation.open_absences()) | employer_desk.specialists()
        pool = [agent for agent in Agent.objects.filter(active=True, user__is_active=True) if agent.pk not in left_out]
        if not pool:
            raise ValueError('No specialist is available to share the calls between. Choose one, or the shared queue.')
        random.shuffle(pool)
        return [pool[index % len(pool)] for index in range(count)]
    if type(assign) is not int:
        raise ValueError('Choose who makes the calls.')
    agent = Agent.objects.filter(pk=assign, active=True, user__is_active=True).first()
    if not agent:
        raise ValueError('Choose an active specialist.')
    return [agent] * count


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def settings_view(request):
    """Director settings (Settings tab): the automatic reminder emails and the sending mode."""
    require_manager(request.user)
    if request.method == 'POST':
        data = body(request)
        if type(data.get('revision')) is not int:
            raise ValueError('Reload the settings and try again.')
        revision = email_settings.save(data.get('values'), data['revision'], data.get('reason'),
                                       request.user.get_username(), mailer.configured())
        return JsonResponse({'ok': True, 'revision': revision})
    values, revision, set_up = email_settings.stored()
    try:
        profile, events_sender = mailer.events_route()
        events = {'sender': events_sender, 'gmail': profile == 'gmail', 'problem': ''}
    except mailer.MailError as exc:
        events = {'sender': '', 'gmail': False, 'problem': str(exc)}
    return JsonResponse({
        'values': values, 'defaults': email_settings.defaults(), 'revision': revision, 'set_up': set_up,
        'not_set_up': '' if set_up else email_settings.NOT_SET_UP,
        'reminder_types': [{'key': key, 'label': label} for key, label in email_settings.REMINDER_TYPES.items()],
        'sending': {'configured': mailer.configured(), 'sender': mailer.sender(), 'missing': mailer.missing(),
                    'live_allowed': settings.CALLCENTRE_EMAIL_LIVE_ALLOWED},
        'events_sending': events,
        'history': email_settings.history(),
    })


@authenticated
@require_POST
@csrf_protect
def events_test_email(request):
    """Settings tab: send one sample Events recording email to the address the director typed (event_emails.send_test),
    whatever the sending mode, to check the Events mailbox works."""
    require_manager(request.user)
    try:
        mailbox = event_emails.send_test(body(request).get('address'))
    except mailer.MailError as exc:
        detail = ('The mail service did not confirm the email; check the sending mailbox’s Sent folder before trying again.'
                  if exc.uncertain else str(exc))
        return JsonResponse({'detail': detail}, status=502)
    return JsonResponse({'ok': True, 'sender': mailbox})


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def employer_specialists(request):
    """Director overview card: whether employer satisfaction calls go to chosen specialists, and to whom."""
    require_manager(request.user)
    if request.method == 'POST':
        data = body(request)
        if type(data.get('revision')) is not int:
            raise ValueError('Reload the page and try again.')
        revision = employer_desk.save(data.get('values'), data['revision'], data.get('reason'), request.user.get_username())
        return JsonResponse({'ok': True, 'revision': revision})
    values, revision, set_up = employer_desk.stored()
    # Learners still allocated to each specialist: they wait in the shared queue while that specialist calls employers.
    allocated = Counter(owners().values())
    agents = Agent.objects.filter(active=True, user__is_active=True).order_by('display_name')
    return JsonResponse({
        'values': values, 'revision': revision, 'set_up': set_up, 'not_set_up': '' if set_up else employer_desk.NOT_SET_UP,
        'agents': [{'id': agent.pk, 'display_name': agent.display_name, 'allocated_learners': allocated.get(agent.pk, 0)}
                   for agent in agents],
        'open_employer_cases': CaseTicket.objects.open().filter(source_type=employer_desk.EMPLOYER).count(),
        'history': employer_desk.history(),
    })


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def phone_numbers_view(request):
    """Director card: change any learner's or line manager's number for the call centre (the LMS and Aptem are not
    changed), or put the LMS/Aptem number back; with the history."""
    require_manager(request.user)
    if request.method == 'POST':
        data = body(request)
        role, email = data.get('role'), email_key(data.get('email'))
        people = learner_directory()
        if role == 'learner':
            person = people.resolve(email=email) if hasattr(people, 'resolve') else None
            profile = person['profile'] if person else people.get(email)
            if not profile:
                raise ValueError('Choose a learner from the list.')
            main = email_key(profile['learner_email'])
            emails = set(person['emails']) if person else {email, main, *(alias for alias, to in people.aliases.items() if to == main)}
            name, current, email = profile['learner_name'], profile['learner_phone'], profile['learner_email']
        elif role == 'employer':
            if email not in people.managers:
                raise ValueError('Choose a line manager from the list.')
            first = people[people.managers[email][0]]
            emails, name, current = {email}, first.get('manager_name') or email, people.manager_phones.get(email, '')
        else:
            raise ValueError('Choose a learner or a line manager.')
        change, cases = phone_numbers.set_number(role, email, emails, name, data.get('phone'), current, data.get('note'),
                                                 request.user.get_username())
        payload = phone_numbers.listing(learner_directory())
        payload['saved'] = {**phone_numbers.change_json(change), 'cases': cases}
        return JsonResponse(payload)
    return JsonResponse(phone_numbers.listing(learner_directory()))


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def do_not_call_view(request):
    """Director card: learners taken off every call list (no calls, emails allowed), and the history."""
    require_manager(request.user)
    if request.method == 'POST':
        data = body(request)
        actor = request.user.get_username()
        if data.get('action') == 'add':
            people, email = learner_directory(), email_key(data.get('learner_email'))
            person = people.resolve(email=email) if hasattr(people, 'resolve') else people.get(email)
            if not person:
                raise ValueError('Choose a learner from the list.')
            do_not_call.add(person['learner_email'], person['learner_name'], data.get('reason'), data.get('note'), actor)
        elif data.get('action') == 'remove':
            do_not_call.remove(data.get('id'), data.get('note'), actor)
        else:
            raise ValueError('Unknown action.')
    return JsonResponse(do_not_call.listing())


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def attendance_edits_view(request):
    """Director page: every attendance correction made on missed-lecture calls, with the AI's check, and undo."""
    require_manager(request.user)
    if request.method == 'POST':
        data = body(request)
        if data.get('action') != 'undo':
            raise ValueError('Unknown action.')
        attendance_edits.undo(data.get('id'), request.user, data.get('note'))
        days, ai_state = int(data.get('days') or 30), str(data.get('ai_state') or '')
    else:
        days, ai_state = int(request.GET.get('days') or 30), request.GET.get('ai_state', '')
    if not 1 <= days <= 365:
        raise ValueError('Choose a period of 1 to 365 days.')
    return JsonResponse(attendance_edits.listing(days, ai_state))


@authenticated
@require_GET
def email_log_view(request):
    """Director's Emails page: the booking, catch-up and cancellation emails, sent and not sent."""
    require_manager(request.user)
    days = int(request.GET.get('days') or 30)
    if not 1 <= days <= 365:
        raise ValueError('Choose a period of 1 to 365 days.')
    group, status = request.GET.get('group', ''), request.GET.get('status', '')
    if group and group not in email_log.GROUPS or status and status not in email_log.STATUSES:
        raise ValueError('Unknown filter.')
    return JsonResponse(email_log.listing(days, group, status, request.GET.get('q', '')[:200]))


@authenticated
@require_GET
def email_log_preview(request, key):
    """One email of the Emails page as it was sent: a booking or catch-up email, or a note to the coach."""
    require_manager(request.user)
    return JsonResponse(email_log.preview(key))


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def phone_lines(request):
    """Zoom Phone page: the director's list of Zoom numbers, who has each, and the Test that checks a number works."""
    require_manager(request.user)
    actor = request.user.get_username()
    if request.method == 'POST':
        data = body(request)
        action = data.get('action')
        if action == 'add':
            zoom_lines.add(data, actor)
        elif action == 'update':
            zoom_lines.update(data.get('number'), data, actor)
        elif action == 'discover':
            return JsonResponse({'ok': True, 'found': zoom_lines.discover(data.get('number'))})
        elif action == 'remove':
            zoom_lines.remove(data.get('number'), actor)
        elif action == 'test':
            return JsonResponse({'ok': True, 'test': zoom_lines.test(data.get('number'), actor)})
        elif action == 'refresh':
            return JsonResponse({'ok': True, 'refresh': zoom_lines.refresh(actor)})
        else:
            raise ValueError('Unknown action.')
        return JsonResponse({'ok': True})
    using = zoom_lines.agents_by_number()
    lines = zoom_lines.stored()
    listed = {line['number'] for line in lines}
    return JsonResponse({
        'lines': [{**line, 'agents': using.get(line['number'], [])} for line in lines],
        # Numbers on a specialist's profile that are not in the list yet (added before the list existed).
        'unlisted': [{'number': number, 'agents': agents} for number, agents in using.items() if number not in listed],
        'scope': zoom_lines.NUMBERS_SCOPE,
    })


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def zoom_account_list(request):
    """Zoom Phone page: the Zoom accounts (Server-to-Server OAuth apps) calls are read from. Secrets go in, never out."""
    require_manager(request.user)
    actor = request.user.get_username()
    if request.method == 'POST':
        data = body(request)
        action = data.get('action')
        if action == 'add':
            zoom_accounts.add(data, actor)
        elif action == 'update':
            zoom_accounts.update(str(data.get('key') or ''), data, actor)
        elif action == 'remove':
            zoom_accounts.remove(str(data.get('key') or ''), actor)
        elif action == 'test':
            return JsonResponse({'ok': True, 'test': zoom_accounts.test(str(data.get('key') or ''), actor)})
        elif action == 'numbers':
            return JsonResponse({'ok': True, 'numbers': zoom_accounts.numbers(str(data.get('key') or ''))})
        else:
            raise ValueError('Unknown action.')
        return JsonResponse({'ok': True})
    try:
        zoom_accounts._cipher()
        secrets = ''
    except FieldError as exc:
        secrets = str(exc)
    return JsonResponse({'accounts': [zoom_accounts.public(account) for account in zoom_accounts.stored()],
                         'secrets_problem': secrets, 'secret_setting': zoom_accounts.SECRET_SETTING})


COACH_PAGES_NOT_SET_UP = ('Linking coach booking pages is not set up yet. Run docs/callcentre-port/coach_booking_pages.sql '
                          'on the call-centre database.')


def register_coaches():
    """Coach name -> email for every coach with an open case; the email from the LMS enrolment records ('' if unknown)."""
    names = {name.strip() for name in CaseTicket.objects.open().values_list('coach', flat=True).distinct() if name and name.strip()}
    return {name: coach_email(name) for name in sorted(names, key=str.casefold)}


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def coach_pages(request):
    """Directors link each coach (by email) to their page in the LMS coach directory, which is only read.
    A coach's links then follow that page as it is edited in the LMS."""
    require_manager(request.user)
    coaches = register_coaches()
    if request.method == 'POST':
        data = body(request)
        email = email_key(data.get('email'))
        slug = data.get('slug')
        if not email or email not in {email_key(value) for value in coaches.values()}:
            raise ValueError('Choose a coach from the current register.')
        if not isinstance(slug, str):
            raise ValueError('Choose a booking page.')
        directory = booking_links.pages()
        if slug and (directory is None or slug not in directory):
            raise ValueError('That page is not in the LMS coach directory. Reload and choose again.')
        try:
            booking_links.confirm(email, slug, request.user.get_username())
        except ProgrammingError:
            return JsonResponse({'detail': COACH_PAGES_NOT_SET_UP}, status=503)
        return JsonResponse({'ok': True})
    directory = booking_links.pages()
    try:
        CoachBookingPage.objects.exists()   # the table is there
        set_up = True
    except ProgrammingError:
        set_up = False
    rows_out = []
    for name, email in coaches.items():
        slug, source = booking_links.page_for(email) if email else ('', '')
        rows_out.append({
            'coach': name, 'email': email, 'slug': slug, 'source': source,
            'page_found': directory is None or not slug or slug in directory,
            'suggestion': booking_links.suggest(name, directory) if email and not source else '',
        })
    return JsonResponse({
        'coaches': rows_out, 'set_up': set_up, 'not_set_up': '' if set_up else COACH_PAGES_NOT_SET_UP,
        'directory_readable': directory is not None,
        'pages': sorted(({'slug': slug, 'name': page['name']} for slug, page in (directory or {}).items()),
                        key=lambda page: (page['name'].casefold(), page['slug'])),
    })


ALLOCATION_NOT_SET_UP = 'Learner allocation is not set up yet. Run docs/callcentre-port/allocation.sql on the call-centre database.'


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def allocations(request):
    """Managers allocate learners to engagement specialists; every change is kept with its reason."""
    require_manager(request.user)
    people = learner_directory()
    try:
        if request.method == 'POST':
            return JsonResponse(save_allocations(request, people))
        current = {row.learner_email: row for row in Allocation.objects.all()}
        history = list(AllocationHistory.objects.order_by('-created_at', '-id').values(
            'id', 'learner_email', 'previous_agent_id', 'agent_id', 'reason', 'actor', 'created_at')[:50])
    except ProgrammingError:
        return JsonResponse({'detail': ALLOCATION_NOT_SET_UP}, status=503)

    def main_email(email):
        return people[email]['learner_email'] if email in people else email

    work = {}
    for row in CaseTicket.objects.open().values('learner_email').annotate(cases=Count('id')):
        key = main_email(row['learner_email'])
        work[key] = work.get(key, 0) + row['cases']
    names = {p['learner_email']: p['learner_name'] for p in people.values()}
    operators = list(Agent.objects.filter(active=True, user__is_active=True).order_by('display_name').values('id', 'display_name'))
    active = {operator['id'] for operator in operators}

    allocated = Counter(current[p['learner_email']].agent_id for p in people.values() if p['learner_email'] in current)
    inactive = [{'id': agent.pk, 'display_name': agent.display_name, 'learners': allocated[agent.pk]}
                for agent in Agent.objects.filter(Q(active=False) | Q(user__is_active=False)).order_by('display_name')]

    def owner(email):
        # A switched-off specialist's learners are in the shared queue (allocation.owners).
        agent_id = current[email].agent_id if email in current else None
        return agent_id if agent_id in active else None

    return JsonResponse({
        'learners': [{
            'email': p['learner_email'], 'name': p['learner_name'], 'programme': p['programme'],
            'organisation': p['organisation'], 'coach': p['coach'],
            'manager_email': p['manager_email'], 'manager_name': p['manager_name'],
            'agent_id': owner(p['learner_email']),
            # The specialist the allocation names, even when switched off (then the learner is in the shared queue).
            'allocated_to': current[p['learner_email']].agent_id if p['learner_email'] in current else None,
            'revision': current[p['learner_email']].revision if p['learner_email'] in current else 0,
            'active_cases': work.get(p['learner_email'], 0),
        } for p in sorted(people.values(), key=lambda p: (p['learner_name'].lower(), p['learner_email']))],
        'operators': operators,
        # Switched-off specialists (or closed logins) whose learners are still allocated to them: hand them over.
        'inactive': [item for item in inactive if item['learners']],
        'history': [{**h, 'learner_name': names.get(h['learner_email'], h['learner_email'])} for h in history],
    })


def save_allocations(request, people):
    """Apply a reviewed allocation plan. Each change carries the revision the manager saw, so a stale plan is refused."""
    data = body(request, limit=200000)
    reason = str(data.get('reason', '')).strip()
    changes = data.get('changes')
    if not 5 <= len(reason) <= 1000:
        raise ValueError('Add an allocation reason of 5 to 1,000 characters.')
    if not isinstance(changes, list) or not 1 <= len(changes) <= 1000:
        raise ValueError('Select between 1 and 1,000 learners.')
    operators = set(Agent.objects.filter(active=True, user__is_active=True).values_list('pk', flat=True))
    plan = {}
    for change in changes:
        if not isinstance(change, dict) or type(change.get('revision')) is not int or change['revision'] < 0:
            raise ValueError('Refresh the allocation screen and review the selection again.')
        email = email_key(change.get('email'))
        if email not in people:
            raise ValueError('A selected learner is no longer in the directory. Refresh and try again.')
        agent_id = change.get('agent_id')
        if agent_id is not None and (type(agent_id) is not int or agent_id not in operators):
            raise ValueError('Choose an active engagement specialist.')
        email = people[email]['learner_email']
        if email in plan:
            raise ValueError('Select each learner only once.')
        plan[email] = (agent_id, change['revision'])
    actor = request.user.get_username()
    changed = 0
    try:
        with transaction.atomic(using=DB):
            current = {row.learner_email: row for row in Allocation.objects.select_for_update().filter(learner_email__in=list(plan))}
            for email, (agent_id, revision) in plan.items():
                row = current.get(email)
                if (row.revision if row else 0) != revision:
                    raise Conflict('Allocations changed since you loaded them. Refresh and review again.')
                previous = row.agent_id if row else None
                if previous == agent_id:
                    continue
                if row:
                    row.agent_id, row.revision, row.updated_by = agent_id, row.revision + 1, actor
                    row.save()
                else:
                    Allocation.objects.create(learner_email=email, agent_id=agent_id, updated_by=actor)
                AllocationHistory.objects.create(learner_email=email, previous_agent_id=previous, agent_id=agent_id,
                                                 reason=reason, actor=actor)
                changed += 1
    except IntegrityError:
        raise Conflict('Allocations changed since you loaded them. Refresh and review again.') from None
    return {'ok': True, 'changed': changed}


def absence_json(item):
    return {'id': item.pk, 'agent_id': item.agent_id, 'agent_name': item.agent.display_name, 'line_cover_id': item.line_cover_id,
            'line_cover_name': item.line_cover.display_name if item.line_cover else '', 'started_at': item.started_at,
            'started_by': item.started_by}


@authenticated
@require_http_methods(['GET', 'POST'])
@csrf_protect
def task_delegation(request):
    """Director's Task delegation page: hand a list to another specialist, recall it, mark someone absent or back; and
    for a day (?day=YYYY-MM-DD, today by default) each task with what its receiver did, and the audit."""
    require_manager(request.user)
    actor = request.user.get_username()
    if request.method == 'POST':
        data = body(request, limit=256000)
        action = data.get('action')
        if action == 'delegate':
            return JsonResponse({'ok': True, 'task_ids': delegation.delegate(data, actor)})
        if action == 'recall':
            return JsonResponse({'ok': True, 'recalled': delegation.recall(data.get('task_ids'), actor)})
        if action == 'absent':
            return JsonResponse({'ok': True, 'absence_id': delegation.mark_absent(data, actor)})
        if action == 'back':
            return JsonResponse({'ok': True, 'recalled': delegation.mark_back(data, actor)})
        raise ValueError('Unknown action.')
    today = timezone.now().astimezone(LONDON).date()
    asked = request.GET.get('day')
    day = date.fromisoformat(asked) if asked else today
    if not date(2026, 1, 1) <= day <= today:
        raise ValueError('Choose a day up to today.')
    found = delegation.summary(day)
    agents = Agent.objects.filter(active=True, user__is_active=True).order_by('display_name')
    return JsonResponse({
        'set_up': found['set_up'], 'not_set_up': '' if found['set_up'] else delegation.NOT_SET_UP, 'day': day,
        'tasks': found['tasks'], 'absences': [absence_json(item) for item in delegation.open_absences().values()],
        'agents': [{'id': agent.pk, 'display_name': agent.display_name} for agent in agents],
        'history': delegation.history(),
    })
