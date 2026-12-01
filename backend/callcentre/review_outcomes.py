"""What happened at each past progress review and monthly coaching meeting, for a manager to review.

The meetings are the coaches' Outlook meetings already kept by review_meetings.py. After a meeting has ended the
cycle reads, through Microsoft Graph (the ``teams`` app registration), its Teams attendance report (did the learner
join and for how long, was the coach there, did anyone else join) and the length of its Teams recordings, and keeps
them in ``ReviewOutcome``. The page then joins that with Outlook:

* cancelled in Outlook (or from the Engagement Centre)        -> cancelled
* the learner joined for 10 minutes or more                   -> held
* the learner joined for less                                 -> short
* the learner is not in the report, but a guest joined and
  the meeting was recorded for 10 minutes or more             -> probably held (often the learner under another name)
* the learner is not in the report, others joined             -> learner absent
* no attendance report at all (nobody joined)                 -> didn't happen
* a later meeting for the same learner and review type in Outlook (within 35 days) -> rebooked

Nothing here changes a case, a call list or the LMS: a reviewer reads each outcome and records a decision, which is
kept on the outcome and in the meeting's history.
"""
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from urllib.parse import quote

from django.conf import settings
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from . import graph
from .db import DB
from .models import ReviewMeeting, ReviewOutcome
from .review_meetings import _plain, record
from .rules import LONDON, email_key

logger = logging.getLogger(__name__)

PROFILE = 'teams'
SHORT_SECONDS = 10 * 60
FIRST_CHECK_AFTER = timedelta(hours=2)   # Teams writes the report shortly after the meeting ends
RECHECK_AFTER = timedelta(hours=24)      # once more a day later: late joiners and recordings settle
RETRY_EVERY = timedelta(hours=1)
GIVE_UP_AFTER = timedelta(days=7)        # a meeting Graph still cannot read after a week stays "could not check"
LOOKBACK = timedelta(days=60)
BATCH = 40
WORKERS = 6
NEAR = timedelta(hours=3)                # an occurrence of a reused Teams link within 3 hours of the booked start
REBOOKED_WITHIN = timedelta(days=35)

OUTCOMES = {
    'held': 'Held', 'probably_held': 'Probably held – check', 'short': 'Short attendance',
    'learner_absent': 'Learner absent', 'didnt_happen': "Didn't happen", 'cancelled': 'Cancelled',
    'not_teams': 'Not on Teams', 'unknown': 'Could not check', 'pending': 'Not checked yet',
}
# Outcomes that need nobody's attention unless a reviewer says otherwise.
SETTLED = {'held'}
DECISIONS = {
    'agree': 'Agree with the outcome', 'held': 'It was held', 'learner_absent': 'Learner was absent',
    'didnt_happen': "It didn't happen", 'cancelled': 'It was cancelled', 'rebooked': 'It was rebooked',
    'not_a_review': 'Not a real review (test, group or staff meeting)',
}


def enabled():
    return graph.configured(PROFILE)


# --- Reading Teams -----------------------------------------------------------------------------------------------

def _when(value):
    return datetime.fromisoformat(str(value).replace('Z', '+00:00')) if value else None


def _get(path):
    return graph.request('GET', path, profile=PROFILE)


def check(meeting):
    """The Teams facts of one meeting as ReviewOutcome fields. Never raises: a Graph refusal is an ``error`` result."""
    try:
        return _check(meeting)
    except graph.GraphError as exc:
        return {'teams_result': ReviewOutcome.ERROR, 'detail': str(exc)[:500]}


def _check(meeting):
    event = _get(f'{graph.user_path(meeting.event_mailbox)}/events/{quote(meeting.event_id, safe="")}'
                 '?$select=onlineMeeting,organizer')
    join = (event.get('onlineMeeting') or {}).get('joinUrl') or ''
    if not join:
        return {'teams_result': ReviewOutcome.NOT_TEAMS, 'detail': 'The Outlook meeting has no Teams link.'}
    organiser = ((event.get('organizer') or {}).get('emailAddress') or {}).get('address') or meeting.event_mailbox
    owner = quote(graph.meeting_owner_id(organiser, join), safe='')
    found = _get(f"users/{owner}/onlineMeetings?$filter=" + quote(f"JoinWebUrl eq '{join.replace(chr(39), chr(39) * 2)}'",
                                                                   safe="=' "))
    online = (found.get('value') or [None])[0]
    if not online:
        return {'teams_result': ReviewOutcome.ERROR, 'detail': 'Teams has no meeting for this link.'}
    base = f"users/{owner}/onlineMeetings/{quote(online['id'], safe='')}"

    def near(value):
        moment = _when(value)
        return bool(moment) and abs(moment - meeting.start_at) <= NEAR

    recorded = None
    try:
        recordings = [r for r in _get(f'{base}/recordings').get('value') or [] if near(r.get('createdDateTime'))]
        recorded = int(sum(max(0, (_when(r['endDateTime']) - _when(r['createdDateTime'])).total_seconds())
                           for r in recordings if r.get('endDateTime')))
    except graph.GraphError:
        pass   # recordings only support the outcome; attendance decides it
    reports = [r for r in _get(f'{base}/attendanceReports').get('value') or [] if near(r.get('meetingStartDateTime'))]
    if not reports:
        return {'teams_result': ReviewOutcome.NOBODY, 'recorded_seconds': recorded, 'detail': ''}
    records = []
    for report in reports:
        records += _get(f"{base}/attendanceReports/{quote(report['id'], safe='')}/attendanceRecords").get('value') or []
    return {**attendance(records, meeting.learner_email, meeting.learner_name, meeting.coach_email),
            'recorded_seconds': recorded, 'detail': ''}


def attendance(records, learner_email, learner_name, coach_email):
    """Who of the review is in the attendance records: the learner (by email, then by first and last name), the coach,
    and anyone else from outside the college."""
    learner_email, coach_email = email_key(learner_email), email_key(coach_email)
    name = _plain(learner_name).split()[:2]

    def address(record):
        return email_key(record.get('emailAddress'))

    def is_learner(record):
        if learner_email and address(record) == learner_email:
            return True
        shown = set(_plain((record.get('identity') or {}).get('displayName')).split())
        return len(name) == 2 and set(name) <= shown

    learner = [r for r in records if is_learner(r)]
    domains = tuple('@' + domain for domain in settings.CALLCENTRE_STAFF_EMAIL_DOMAINS)
    guest = any(r not in learner and address(r) != coach_email and not address(r).endswith(domains) for r in records)
    seconds = sum(int(r.get('totalAttendanceInSeconds') or 0) for r in learner)
    if not learner:
        result = ReviewOutcome.ABSENT
    else:
        result = ReviewOutcome.HELD if seconds >= SHORT_SECONDS else ReviewOutcome.SHORT
    return {'teams_result': result, 'learner_seconds': seconds, 'guest_joined': guest,
            'coach_joined': any(address(r) == coach_email for r in records) if coach_email else None}


def due(now):
    """The ended, still-booked meetings whose Teams facts are missing or worth reading again, newest first."""
    meetings = ReviewMeeting.objects.filter(
        status=ReviewMeeting.SCHEDULED, end_at__lt=now - FIRST_CHECK_AFTER, start_at__gte=now - LOOKBACK,
    ).exclude(learner_email='').exclude(event_id='')
    return meetings.filter(
        Q(outcome__isnull=True)
        | Q(outcome__teams_result=ReviewOutcome.ERROR, outcome__checked_at__lt=now - RETRY_EVERY,
            end_at__gt=now - GIVE_UP_AFTER)
        # The one later look: first read before the day after the meeting, and that day has come.
        | (Q(outcome__checks=1, end_at__lt=now - RECHECK_AFTER, outcome__checked_at__lt=F('end_at') + RECHECK_AFTER)
           & ~Q(outcome__teams_result=ReviewOutcome.HELD))
    ).select_related('outcome').order_by('-end_at')


def refresh(now=None, limit=BATCH):
    """Read the Teams facts of the meetings that are due (a batch per cycle). The cycle's ``review_outcomes`` step."""
    if not enabled():
        return {'skipped': 'Teams attendance is not configured (CALLCENTRE_TEAMS_*).'}
    now = now or timezone.now()
    meetings = list(due(now)[:limit])
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        facts = list(pool.map(check, meetings))
    counts = {}
    for meeting, values in zip(meetings, facts):
        with transaction.atomic(using=DB):
            row, _ = ReviewOutcome.objects.select_for_update().get_or_create(meeting=meeting)
            for key, default in (('teams_result', ''), ('learner_seconds', 0), ('recorded_seconds', None),
                                 ('guest_joined', False), ('coach_joined', None), ('detail', '')):
                setattr(row, key, values.get(key, default))
            row.checks += 1
            row.checked_at = now
            row.save()
        counts[values['teams_result']] = counts.get(values['teams_result'], 0) + 1
    return {'checked': len(meetings), **counts}


# --- The page ----------------------------------------------------------------------------------------------------

def outcome(meeting, row, now):
    """The outcome key of one meeting from Outlook and its Teams facts."""
    if meeting.status == ReviewMeeting.CANCELLED:
        return 'cancelled'
    if not row or not row.teams_result:
        # The cycle reads every meeting of the last LOOKBACK days; older ones are never read.
        return 'pending' if meeting.start_at > now - LOOKBACK else 'unknown'
    result = row.teams_result
    if result == ReviewOutcome.HELD:
        return 'held'
    if result == ReviewOutcome.SHORT:
        return 'short'
    if result == ReviewOutcome.ABSENT:
        return 'probably_held' if row.guest_joined and (row.recorded_seconds or 0) >= SHORT_SECONDS else 'learner_absent'
    if result == ReviewOutcome.NOBODY:
        return 'didnt_happen'
    if result == ReviewOutcome.NOT_TEAMS:
        return 'not_teams'
    return 'unknown'


def _rebookings(meetings, end):
    """{meeting id: start of the learner's next live meeting of the same review type, 1 hour to 35 days later}."""
    learners = {m.learner_email for m in meetings}
    later = {}
    for other in ReviewMeeting.objects.filter(status=ReviewMeeting.SCHEDULED, learner_email__in=learners,
                                              start_at__lt=end + REBOOKED_WITHIN).only('learner_email', 'review_type', 'start_at'):
        later.setdefault((other.learner_email, other.review_type), []).append(other.start_at)
    found = {}
    for meeting in meetings:
        starts = [s for s in later.get((meeting.learner_email, meeting.review_type), [])
                  if timedelta(hours=1) < s - meeting.start_at <= REBOOKED_WITHIN]
        if starts:
            found[meeting.pk] = min(starts)
    return found


def _without_copies(meetings):
    """One row per review: a cancelled copy of a meeting that is still booked for the same learner, type and time goes."""
    live = {(m.learner_email, m.review_type, m.start_at) for m in meetings if m.status == ReviewMeeting.SCHEDULED}
    return [m for m in meetings if m.status == ReviewMeeting.SCHEDULED
            or (m.learner_email, m.review_type, m.start_at) not in live]


def item(meeting, row, rebooked_at, now):
    key = outcome(meeting, row, now)
    reviewed = bool(row and row.decision)
    return {
        'id': meeting.pk, 'review_type': meeting.review_type, 'subject': meeting.subject,
        'start_at': meeting.start_at.isoformat(), 'end_at': meeting.end_at.isoformat() if meeting.end_at else None,
        'learner_name': meeting.learner_name, 'learner_email': meeting.learner_email, 'coach_email': meeting.coach_email,
        'organizer_email': meeting.organizer_email, 'learner_response': meeting.learner_response,
        'cancelled_how': meeting.cancelled_how, 'cancel_reason': meeting.cancel_reason,
        'outcome': key, 'outcome_label': OUTCOMES[key],
        'rebooked_at': rebooked_at.isoformat() if rebooked_at else None,
        # Needs following up: not held, not rebooked, and no reviewer has settled it.
        'follow_up': key not in SETTLED and not rebooked_at and key != 'pending',
        'learner_minutes': round(row.learner_seconds / 60) if row and row.teams_result else None,
        'recorded_minutes': round(row.recorded_seconds / 60) if row and row.recorded_seconds is not None else None,
        'guest_joined': bool(row and row.guest_joined), 'coach_joined': row.coach_joined if row else None,
        'checked_at': row.checked_at.isoformat() if row and row.checked_at else None, 'detail': row.detail if row else '',
        'decision': row.decision if reviewed else '', 'decision_label': DECISIONS.get(row.decision, '') if reviewed else '',
        'note': row.note if row else '', 'reviewed_by': row.reviewed_by if row else '',
        'reviewed_at': row.reviewed_at.isoformat() if row and row.reviewed_at else None,
    }


def listing(start, end, excluded=(), now=None):
    """Every past review meeting between two London dates with its outcome, and how many have each outcome."""
    now = now or timezone.now()
    since = datetime.combine(start, time.min, LONDON)
    until = min(datetime.combine(end + timedelta(days=1), time.min, LONDON), now)
    meetings = list(ReviewMeeting.objects.filter(start_at__gte=since, start_at__lt=until).exclude(learner_email='')
                    .exclude(learner_email__in=list(excluded)).select_related('outcome').order_by('start_at', 'id')[:3000])
    meetings = _without_copies(meetings)
    rebooked = _rebookings(meetings, until)
    items = [item(m, outcome_row(m), rebooked.get(m.pk), now) for m in meetings]
    counts = {key: 0 for key in OUTCOMES}
    for entry in items:
        counts[entry['outcome']] += 1
    counts.update(total=len(items), follow_up=sum(e['follow_up'] and not e['decision'] for e in items),
                  rebooked=sum(bool(e['rebooked_at']) for e in items if e['outcome'] not in SETTLED),
                  reviewed=sum(bool(e['decision']) for e in items))
    return {'items': items, 'counts': counts}


def outcome_row(meeting):
    """The meeting's ReviewOutcome, or None before the cycle has read it."""
    try:
        return meeting.outcome
    except ReviewOutcome.DoesNotExist:
        return None


def review(meeting_id, decision, note, actor, now=None):
    """Record a reviewer's decision on one meeting's outcome (an empty decision clears it); kept in its history."""
    decision, note = str(decision or '').strip(), str(note or '').strip()[:2000]
    if decision and decision not in DECISIONS:
        raise ValueError('Choose one of the listed decisions.')
    now = now or timezone.now()
    with transaction.atomic(using=DB):
        meeting = ReviewMeeting.objects.select_for_update().get(pk=meeting_id)
        if meeting.start_at > now:
            raise ValueError('This meeting has not happened yet.')
        row, _ = ReviewOutcome.objects.select_for_update().get_or_create(meeting=meeting)
        previous = row.decision
        row.decision, row.note = decision, note
        row.reviewed_by, row.reviewed_at = (actor, now) if decision else ('', None)
        row.save()
        record(meeting, 'outcome_reviewed', {'decision': decision, 'previous': previous, 'note': note,
                                             'outcome': outcome(meeting, row, now)}, actor=actor)
    rebooked = _rebookings([meeting], meeting.start_at).get(meeting.pk)
    return item(meeting, row, rebooked, now)
