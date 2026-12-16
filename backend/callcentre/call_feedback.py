"""What learners say about their tutor, their coach and the LMS, for the Satisfaction dashboard.

Two sources:

- each case's question on a call (``services.CASE_FEEDBACK``): a missed lecture asks about the tutor; a review, a
  coaching meeting or EPA preparation about the coach; a technical issue about the LMS. It is asked once per call and
  saved on every case on that call that asks it, so it is counted once per call (the latest answer, if changed);
- the learner satisfaction review's own tutor and coach feedback. On the same call as a case answer it is that same
  answer, so it is not counted twice.

A coach is judged on feedback about the coach only (``coach_feedback``), never on the learner's score for their whole
course: the learner's own 1-5 rating of the coach where they gave one, else a score from the AI's reading of what they
said about the coach (the typed review and, for new reviews, the call), marked as the AI's.
"""
from datetime import timedelta

from .models import CallIntent, TicketEvent
from .rules import case_kind
from .services import CASE_FEEDBACK, answer_key

SUBJECTS = ('tutor', 'coach', 'lms')
# The AI's reading of what a learner said about their coach, as a score out of 5 when they gave no rating and the AI
# gave none either. A mood alone is weaker evidence than a rating, so it never makes the extremes: 1 and 5 come only
# from the learner's own rating or the AI's reasoned judgement of the coach.
SENTIMENT_SCORE = {'positive': 4, 'mixed': 3, 'neutral': 3, 'negative': 2}
CASE_NAMES = {
    'attendance': 'Missed lecture', 'pr': 'Progress review', 'mcm': 'Monthly coaching', 'pr_missed': 'Missed progress review',
    'mcm_missed': 'Missed monthly coaching', 'epa': 'EPA preparation', 'tech_support': 'Technical issue',
    'signature': 'Missing signature', 'otj': 'Off-the-job hours', 'reminder': 'Tomorrow’s appointment',
}


def case_answers():
    """Every answer to a case's question, once per call and subject (the latest, if it was changed), with every case
    it was saved on. Oldest first."""
    found, firsts = {}, {}
    for item in (TicketEvent.objects.filter(kind=CASE_FEEDBACK, ticket__archived=False).select_related('ticket')
                 .order_by('id')):
        data = item.data or {}
        if data.get('subject') not in SUBJECTS:
            continue
        intent_id = data.get('intent_id') if isinstance(data.get('intent_id'), int) else None
        if intent_id:
            firsts.setdefault(intent_id, item.pk)
        # One answer per call and subject. One typed in the case before the call and taken by it keeps its group, so
        # the answer and the call's copy of it are one; feedback the learner called back with replaces their decline.
        key = (answer_key(data, item.pk), data['subject'])
        entry = found.setdefault(key, {'event': item, 'tickets': {}, 'intent': None})
        entry['event'] = item if item.pk >= entry['event'].pk else entry['event']
        entry['intent'] = intent_id or entry['intent']
        entry['tickets'][item.ticket_id] = item.ticket
    intents = dict(CallIntent.objects.filter(pk__in=list(firsts)).values_list('pk', 'matched_call_id'))
    # The AI's check of the typed answers against their call (satisfaction_calls.enrich_cases), keyed on its first answer.
    from .satisfaction_calls import case_readings
    readings = case_readings(list(firsts.values()))
    answers = []
    for (key, subject), entry in found.items():
        intent_id = entry['intent']
        item, tickets = entry['event'], list(entry['tickets'].values())
        data, first = item.data, tickets[0]
        rating = data.get('rating')
        answers.append({
            'key': f'case-{key}-{subject}', 'source': 'case', 'subject': subject,
            'rating': rating if type(rating) is int and rating in range(1, 6) else None,
            'text': str(data.get('text') or ''), 'declined': bool(data.get('declined')), 'at': item.created_at,
            'by': item.actor, 'learner_name': first.learner_name, 'learner_email': first.learner_email.lower(),
            'coach': (first.coach or '').strip(), 'programme': first.programme or '',
            'cases': [{'id': ticket.pk, 'kind': CASE_NAMES.get(case_kind(ticket), ticket.source_type),
                       'module': str((ticket.source_data or {}).get('module') or '')} for ticket in tickets],
            'intent_id': intent_id, 'call_id': intents.get(intent_id),
            'ai': checked(readings.get(firsts.get(intent_id), {}).get('subjects', {}).get(subject)),
        })
    answers.sort(key=lambda answer: answer['at'])
    return answers


def checked(reading):
    """The AI's check of one typed answer against the call, as the dashboard shows it; None when the learner said nothing
    about it on the call."""
    if not reading or reading['state'] not in SENTIMENT_SCORE:
        return None
    return {'state': reading['state'], 'point': reading['point'], 'rating_said': reading['rating_said'],
            'missed': [item['point'] for item in reading['missed']], 'mismatch': reading['mismatch'], 'asked': reading['asked']}


def coach_sentiment(review, row):
    """What the AI read about the coach in this review: from its call (new reviews) when read, else from the typed
    feedback's reading (praise and concerns about the coach). None when nothing was said about the coach."""
    area = ((review.get('call') or {}).get('areas') or {}).get('coach')
    if area and area['state'] != 'not_discussed':
        return area['state'], area['point']
    if not row or row.state != 'ready':
        return None
    judged = row.result.get('coach')
    if judged is not None:   # the reading's reasoned judgement of the coach personally (satisfaction_insights v3)
        if not judged['judged']:
            return None
        rating = judged['rating']
        return ('positive' if rating >= 4 else 'mixed' if rating == 3 else 'negative'), judged['reason'], rating
    praise = [point['point'] for point in row.result['praise'] if point.get('about') == 'coach']
    concerns = [point['point'] for point in row.result['concerns'] if point.get('about') == 'coach']
    if not praise and not concerns:
        return None
    state = 'mixed' if praise and concerns else 'positive' if praise else 'negative'
    return state, '; '.join(praise + concerns)


def review_items(reviews, found, answers):
    """The tutor and coach feedback in each review, one item each. A review given on a call whose case already asked
    about the same thing is that answer: left out here (the case answer is counted)."""
    asked = {(answer['subject'], key) for answer in answers
             for key in (('intent', answer['intent_id']), ('call', answer['call_id'])) if key[1]}
    items = []
    for review in reviews:
        parts = review.get('parts') or {}
        keys = {('intent', review.get('intent_id')), ('call', review.get('call_id'))}
        heard = coach_sentiment(review, found.get(review['id']))
        for subject in ('tutor', 'coach'):
            if any((subject, key) in asked for key in keys if key[1]):
                continue
            text, rating = parts.get(subject) or '', parts.get(f'{subject}_rating')
            ai = heard if subject == 'coach' else None
            if not text and not rating and not ai:
                continue   # an older review that says nothing about the coach
            items.append({
                'key': f'review-{review["id"]}-{subject}', 'source': 'review', 'subject': subject,
                'rating': rating if type(rating) is int and rating in range(1, 6) else None, 'text': text, 'declined': False,
                'at': review['completed_at'], 'by': '', 'learner_name': review['learner_name'],
                'learner_email': review['learner_email'], 'coach': review['coach'].strip(), 'programme': review['programme'],
                'cases': [{'id': review['case_id'], 'kind': 'Learner satisfaction', 'module': ''}], 'review_id': review['id'],
                'ai': {'state': ai[0], 'point': ai[1], **({'rating': ai[2]} if len(ai) > 2 else {})} if ai else None,
            })
    return items


def scored(item):
    """The item's score out of 5 and where it comes from: the learner's rating, else the AI's reading."""
    if item['rating']:
        return item['rating'], 'rated'
    if item.get('ai'):
        return item['ai'].get('rating') or SENTIMENT_SCORE[item['ai']['state']], 'ai'
    return None, None


def summary(items):
    scores = [scored(item) for item in items]
    rated = [score for score, how in scores if how == 'rated']
    every = [score for score, how in scores if score is not None]
    distribution = {str(value): rated.count(value) for value in range(1, 6)}
    return {
        'count': len(items), 'rated': len(rated), 'ai_scored': len(every) - len(rated),
        'rating': round(sum(rated) / len(rated), 2) if rated else None,
        'score': round(sum(every) / len(every), 2) if every else None,
        'distribution': distribution, 'declined': sum(item['declined'] for item in items),
    }


def item_json(item):
    score, how = scored(item)
    return {**{key: value for key, value in item.items() if key not in ('intent_id', 'call_id')}, 'score': score, 'scored_by': how}


def feedback(reviews, found, since=None):
    """Every tutor, coach and LMS item (in the period: completed or answered from ``since``), each subject's figures,
    and each coach's figures from feedback about the coach only."""
    answers = case_answers()
    items = answers + review_items(reviews, found, answers)
    if since:
        items = [item for item in items if item['at'] >= since]
    items.sort(key=lambda item: item['at'], reverse=True)
    coaches = {}
    for item in items:
        if item['subject'] == 'coach' and item['coach']:
            coaches.setdefault(item['coach'], []).append(item)
    return {
        'subjects': {subject: summary([item for item in items if item['subject'] == subject]) for subject in SUBJECTS},
        'coaches': {name: summary(group) for name, group in coaches.items()},
        'items': [item_json(item) for item in items],
    }


def period_start(period_days, now):
    return now - timedelta(days=period_days) if period_days else None
