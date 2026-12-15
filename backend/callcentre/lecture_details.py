"""Read-only, batched lecture schedule details for existing and newly created cases."""
import logging
import time
from collections import defaultdict
from datetime import date

from django.db import DatabaseError

from .db import DB, LMS
from .sources import rows

logger = logging.getLogger(__name__)


def add_lecture_times(cases):
    """Only an unambiguous, non-cancelled date/module match can supply a time.

    Attendance records contain a date and module, but no lecture ID or clock time.
    Do not guess between multiple sessions or substitute ticket/record creation time.
    This enriches response dictionaries only; existing case progress is never written.
    """
    lectures = [case['missed_lecture'] for case in cases if case.get('missed_lecture')]
    dated = [lecture for lecture in lectures if lecture['date'] and lecture['module']]
    if not dated:
        return
    try:
        scheduled = rows(DB, '''SELECT session_date, module, subject, scheduled_start, scheduled_end
            FROM public.lecture_sessions
            WHERE session_date = ANY(%s) AND trim(module) = ANY(%s)
                AND is_cancelled IS NOT TRUE''',
            [sorted({date.fromisoformat(str(lecture['date'])) for lecture in dated}),
             sorted({lecture['module'] for lecture in dated})])
    except (DatabaseError, RuntimeError):
        logger.warning('Lecture schedule unavailable; displaying attendance dates only.')
        for lecture in dated:
            lecture['time_status'] = 'unavailable'
        return
    matches = defaultdict(list)
    for row in scheduled:
        matches[(str(row['session_date']), str(row['module'] or '').strip())].append(row)
    for lecture in dated:
        candidates = matches[(str(lecture['date']), lecture['module'])]
        if len(candidates) > 1:
            lecture['time_status'] = 'ambiguous'
        elif len(candidates) == 1:
            row = candidates[0]
            if row['scheduled_start'] is not None:
                lecture.update(
                    title=str(row['subject'] or '').strip() or lecture['module'],
                    starts_at=row['scheduled_start'], ends_at=row['scheduled_end'],
                    time_status='matched',
                )


# Each missed lecture's tutor, from the LMS (curriculum.modules.tutor_name), so the specialist asks about them by name.
# Module tutors are read at most every 10 minutes; a lecture's own attendance row is read once (it never changes).
TUTOR_REFRESH_SECONDS = 600
_module_tutors = {'until': 0.0, 'titles': {}}
_lecture_tutors = {}


def module_tutors():
    """{module title: [(programme, tutor)]} of the LMS modules that name a tutor."""
    now = time.monotonic()
    if now >= _module_tutors['until']:
        titles = defaultdict(list)
        for row in rows(LMS, '''SELECT trim(title) AS title, lower(trim(coalesce(programme_name, ''))) AS programme,
                trim(tutor_name) AS tutor FROM curriculum.modules
            WHERE deleted_at IS NULL AND coalesce(trim(tutor_name), '') <> '' AND coalesce(trim(title), '') <> '' '''):
            titles[row['title']].append((row['programme'], row['tutor']))
        _module_tutors.update(until=now + TUTOR_REFRESH_SECONDS, titles=dict(titles))
    return _module_tutors['titles']


def attendance_tutors(refs):
    """{(attendance row id, module): tutor} for LMS live-session attendance rows, read once each."""
    wanted = sorted({ref for ref in refs if ref.isdigit() and ref not in _lecture_tutors})
    if wanted:
        if len(_lecture_tutors) > 50000:
            _lecture_tutors.clear()
        for ref in wanted:
            _lecture_tutors[ref] = {}
        for row in rows(LMS, '''SELECT la.id::text AS ref, COALESCE(NULLIF(trim(m.title), ''), la.module_catalogue_id) AS module,
                trim(coalesce(m.tutor_name, '')) AS tutor
            FROM curriculum.live_session_learner_attendance la
            LEFT JOIN curriculum.modules m ON m.module_catalogue_id = la.module_catalogue_id
            WHERE la.id = ANY(%s::bigint[])''', [wanted]):
            _lecture_tutors[row['ref']] = {str(row['module'] or '').strip(): row['tutor']}
    return _lecture_tutors


def add_lecture_tutors(cases):
    """Name each missed lecture's tutor (``missed_lecture.tutor``), or leave it empty when the LMS cannot say which.

    The lecture's own LMS attendance row names its module and so its tutor; the register key is checked against the
    module too, since the older register's keys are numbers as well. Otherwise the module's tutor by title, narrowed to
    the learner's programme when modules of that title have different tutors. Response dictionaries only.
    """
    lectures = [(case, case['missed_lecture']) for case in cases if case.get('missed_lecture') and case['missed_lecture'].get('module')]
    if not lectures:
        return
    try:
        exact = attendance_tutors([str(lecture.get('ref') or '') for _, lecture in lectures])
        titles = module_tutors()
    except (DatabaseError, RuntimeError):
        logger.warning('Module tutors unavailable; missed lectures shown without their tutor.')
        return
    for case, lecture in lectures:
        tutor = exact.get(str(lecture.get('ref') or ''), {}).get(lecture['module'], '')
        if not tutor:
            found = titles.get(lecture['module'], [])
            names = {name for _, name in found}
            if len(names) > 1:
                programme = str(case.get('programme') or '').strip().lower()
                names = {name for course, name in found if programme and course == programme}
            tutor = next(iter(names)) if len(names) == 1 else ''
        lecture['tutor'] = tutor


# A learner's tutors for their satisfaction review: the tutors of the modules they had live sessions in lately, most
# recent first, so the specialist asks about them by name. Read at most every 10 minutes per learner.
LEARNER_TUTOR_DAYS = 120
LEARNER_TUTORS_SHOWN = 3
_learner_tutors = {}


def learner_tutors(emails):
    """{email: [tutor names, most recent first]}; learners the LMS names no tutor for are left out."""
    now = time.monotonic()
    wanted = sorted({email for email in emails if email and _learner_tutors.get(email, (0.0, []))[0] <= now})
    if wanted:
        if len(_learner_tutors) > 20000:
            _learner_tutors.clear()
        found = defaultdict(list)
        for row in rows(LMS, f'''SELECT lower(trim(la.learner_email)) AS email, trim(m.tutor_name) AS tutor, max(o.scheduled_start) AS last
            FROM curriculum.live_session_learner_attendance la
            JOIN curriculum.live_session_occurrences o ON o.id = la.occurrence_id
            JOIN curriculum.modules m ON m.module_catalogue_id = la.module_catalogue_id
            WHERE lower(trim(la.learner_email)) = ANY(%s) AND o.scheduled_start <= now()
                AND o.scheduled_start >= now() - interval '{LEARNER_TUTOR_DAYS} days' AND coalesce(trim(m.tutor_name), '') <> ''
            GROUP BY 1, 2 ORDER BY 1, 3 DESC''', [wanted]):
            found[row['email']].append(row['tutor'])
        for email in wanted:
            _learner_tutors[email] = (now + TUTOR_REFRESH_SECONDS, found.get(email, [])[:LEARNER_TUTORS_SHOWN])
    return {email: _learner_tutors[email][1] for email in emails if email in _learner_tutors and _learner_tutors[email][1]}


def add_learner_tutors(cases):
    """Name the learner's tutors on each learner satisfaction case (``tutors``); empty when the LMS cannot say."""
    reviews = [case for case in cases if case.get('source_type') == 'learner_satisfaction']
    for case in reviews:
        case['tutors'] = []
    if not reviews:
        return
    try:
        found = learner_tutors([str(case.get('learner_email') or '').strip().lower() for case in reviews])
    except (DatabaseError, RuntimeError):
        logger.warning("Learners' tutors unavailable; satisfaction reviews shown without them.")
        return
    for case in reviews:
        case['tutors'] = found.get(str(case.get('learner_email') or '').strip().lower(), [])
