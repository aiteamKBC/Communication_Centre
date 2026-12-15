"""Extra calls by manager, list by list: each list a director sent with "Request a call" (``manage_views.call_requests``)
is the open "manual" cases sharing its request key (the end of their ``reason_key``). The director sees each list's
results and can end one: its open cases close, so they leave the specialists' Extra Calls by Manager."""
import uuid

from django.db import transaction
from django.db.models import Q

from .allocation import learner_owner, owners
from .db import DB
from .models import Agent, CaseTicket, TicketEvent
from .services import FORM_SAVED, NOT_DISCUSSED, close, form_url

ENDED = 'task_ended'
# What a specialist recorded about a call, newest last: the latest is the list's result for that learner.
RESULT_KINDS = ('outcome', NOT_DISCUSSED, 'resolved')
LIST_LIMIT = 200


def request_key(value):
    try:
        return str(uuid.UUID(str(value or '')))
    except ValueError:
        raise ValueError('Choose a list of extra calls.') from None


def key_of(ticket):
    return ticket.reason_key.rsplit(':', 1)[-1]


def state(ticket):
    """open, done (resolved by a specialist or proof) or ended (closed by a director ending its list)."""
    if ticket.status != 'resolved':
        return 'open'
    return 'ended' if ticket.resolution_option == ENDED else 'done'


def details(ticket):
    return ticket.source_data if isinstance(ticket.source_data, dict) else {}


def manual_cases(key=None):
    cases = CaseTicket.objects.filter(source_type='manual', reason_key__startswith='manual:')
    if key:
        cases = cases.filter(reason_key__endswith=f':{key}')
    return cases.order_by('created_at', 'id')


def called(ids):
    """The cases with at least one call result recorded: an outcome, or closed by a specialist."""
    return set(TicketEvent.objects.filter(Q(kind__in=('outcome', NOT_DISCUSSED)) | Q(kind='resolved', agent__isnull=False),
                                          ticket_id__in=ids).values_list('ticket_id', flat=True).distinct())


def owner_of(ticket, allocated):
    """The specialist who makes this extra call: the one it was given to, else the learner's own (None: shared queue)."""
    return details(ticket).get('assigned_agent_id') or learner_owner(ticket.learner_email, allocated)


def lists(agent=None):
    """Each list, newest first: what it asked and how far its calls have got. With ``agent`` (a specialist's own
    Extra call report) only the lists with calls on their desk, counting those calls only."""
    found = {}
    allocated = owners() if agent else None
    for ticket in manual_cases():
        if agent is None or owner_of(ticket, allocated) == agent.pk:
            found.setdefault(key_of(ticket), []).append(ticket)
    names = dict(Agent.objects.values_list('pk', 'display_name'))
    newest = sorted(found.items(), key=lambda item: item[1][0].created_at, reverse=True)[:LIST_LIMIT]
    with_calls = called([ticket.pk for _, cases in newest for ticket in cases])
    result = []
    for key, cases in newest:
        first, states = cases[0], [state(ticket) for ticket in cases]
        given = {details(ticket).get('assigned_agent_id') for ticket in cases}
        result.append({
            'key': key, 'title': details(first).get('title') or 'Extra call', 'purpose': details(first).get('purpose') or '',
            'requested_by': details(first).get('requested_by') or first.last_actor, 'created_at': first.created_at,
            'due_at': first.due_at, 'form_url': form_url(first),
            'given_to': sorted(names.get(pk, 'A former specialist') if pk else 'Their own specialist' for pk in given),
            'total': len(cases), 'open': states.count('open'), 'done': states.count('done'), 'ended': states.count('ended'),
            'called': sum(ticket.pk in with_calls for ticket in cases),
        })
    return result


def cases(key, agent=None):
    """One list's learners, each with who makes the call, where it stands, what the last call recorded and every call
    made (with its recording), and the AI's analysis of the list (request_analysis). With ``agent`` only the learners
    on that specialist's desk (their own Extra call report)."""
    key = request_key(key)
    allocated = owners()
    tickets = [ticket for ticket in manual_cases(key).select_related('claimed_by', 'resolved_agent')
               if agent is None or owner_of(ticket, allocated) == agent.pk]
    if not tickets:
        raise ValueError('This list of extra calls was not found.')
    ids = [ticket.pk for ticket in tickets]
    names = dict(Agent.objects.values_list('pk', 'display_name'))
    last, calls, saved, ended = {}, {}, set(), {}
    for item in TicketEvent.objects.filter(ticket_id__in=ids, kind__in=(*RESULT_KINDS, FORM_SAVED)).select_related('agent'):
        if item.kind == FORM_SAVED:
            saved.add(item.ticket_id)
            continue
        if item.kind != 'resolved' or item.agent_id:
            calls[item.ticket_id] = calls.get(item.ticket_id, 0) + 1
        if item.kind == 'resolved' and item.data.get('task_ended'):
            ended[item.ticket_id] = {'by': item.actor, 'at': item.created_at, 'note': item.data.get('note') or ''}
            continue
        last[item.ticket_id] = {
            'kind': item.kind, 'outcome': item.data.get('outcome') or ('resolve' if item.kind == 'resolved' else item.kind),
            'option': item.data.get('option') or '', 'note': item.data.get('note') or '', 'at': item.created_at,
            'by': item.agent.display_name if item.agent else item.actor,
        }
    from . import request_analysis
    call_lists = request_analysis.case_calls(tickets)
    rows = []
    for ticket in tickets:
        assigned = details(ticket).get('assigned_agent_id')
        owner = owner_of(ticket, allocated)
        rows.append({
            'id': ticket.pk, 'learner_name': ticket.learner_name, 'learner_email': ticket.learner_email,
            'learner_phone': ticket.learner_phone, 'programme': ticket.programme, 'coach': ticket.coach,
            'given_to': names.get(owner, 'A former specialist') if owner else 'Shared queue', 'assigned': bool(assigned),
            'state': state(ticket), 'status': ticket.status, 'next_followup_at': ticket.next_followup_at,
            'claimed_by': ticket.claimed_by.display_name if ticket.claimed_by else '',
            'calls': calls.get(ticket.pk, 0), 'last': last.get(ticket.pk), 'form_saved': ticket.pk in saved,
            'resolved_at': ticket.resolved_at,
            'resolved_by': ticket.resolved_agent.display_name if ticket.resolved_agent else ticket.resolved_by,
            'ended': ended.get(ticket.pk),
            # Every call made for this learner on the list, with its recordings (played, read and AI-reviewed there).
            'call_list': call_lists.get(ticket.pk, []),
        })
    return {'key': key, 'cases': rows, 'analysis': request_analysis.dashboard(key, rows, tickets, call_lists)}


def end(key, actor, note=''):
    """End a list: close its open cases, so they leave the specialists' desks. Closed cases keep their result."""
    key = request_key(key)
    note = str(note or '').strip()[:1000]
    if not manual_cases(key).exists():
        raise ValueError('This list of extra calls was not found.')
    ended = 0
    with transaction.atomic(using=DB):
        for ticket in manual_cases(key).select_for_update().exclude(status='resolved'):
            close(ticket, None, 'manager', ENDED, {'note': note or 'The director ended this list of extra calls.',
                                                    'task_ended': True}, actor=actor)
            ended += 1
    return ended
