"""Event attendance from Zoom: who joined each event's Zoom meeting and for how long.

The Events hub lists, in each sync response, the events whose participant report it still needs (``meetings``: the
event, its Zoom meeting id, start and end). This reads each one through the Zoom account named by
EVENTS_ZOOM_ACCOUNT (one of the accounts on the Zoom Phone page) and hands the rows back as they are; Events joins
them per person, matches them to bookings and marks attendance.

1. ``/past_meetings/{id}/instances``: the meeting's past occurrences. One link may be reused for several events, so
   the occurrence that started closest to the event's start (from three hours before it to its end) is the one.
2. ``/report/meetings/{uuid}/participants``: every join of that occurrence (Zoom's "Meeting and webinar history" >
   Participants), page by page.

The Zoom app needs the scopes ``meeting:read:list_past_instances:admin`` and
``report:read:list_meeting_participants:admin`` (classic: ``meeting:read:admin`` and ``report:read:admin``); a
refusal names the missing one. With ``cloud_recording:read:list_recording_files:admin`` it also reads the cloud
recording's share link and passcode (``/meetings/{uuid}/recordings``) to prefill Events' recording email. Nothing here raises: each event gets a report with a status (fetched, not_found or
failed) and a message safe to show.
"""
import re
from datetime import timedelta
from urllib.parse import quote

from django.conf import settings
from django.utils.dateparse import parse_datetime

from .zoom_phone import ZoomClient, ZoomError, validate_config

MEETING_ID = re.compile(r'^\d{9,12}$')
# A host may open the meeting early; an occurrence that starts after the event ended is another event's.
EARLY_START = timedelta(hours=3)
PAGE_SIZE = 300
MAX_PAGES = 20
# Zoom's codes for "no such meeting" (3001) and "the meeting has not happened / no report" (12702, 3301).
NOT_FOUND_CODES = {'3001', '3301', '12702'}
KEEP = ('name', 'user_email', 'join_time', 'leave_time', 'duration', 'status', 'internal_user')
RECORDING_URL = re.compile(r'^https://(?:[a-z0-9-]+\.)*zoom\.us/', re.IGNORECASE)


def enabled():
    return bool(settings.EVENTS_ZOOM_ACCOUNT)


def _meetings(raw):
    """The well-formed entries of Events' list, with the times parsed."""
    meetings = []
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        start, end = parse_datetime(str(item.get('start_at') or '')), parse_datetime(str(item.get('end_at') or ''))
        if isinstance(item.get('event_id'), str) and MEETING_ID.match(str(item.get('meeting_id') or '')) and start and end:
            meetings.append({'event_id': item['event_id'], 'meeting_id': item['meeting_id'], 'start': start, 'end': end})
    return meetings


def path_uuid(uuid):
    """A meeting UUID in a path: Zoom wants it encoded twice when it starts with / or holds //."""
    once = quote(uuid, safe='')
    return quote(once, safe='') if uuid.startswith('/') or '//' in uuid else once


def _refusal(response, what):
    """(status, message) for a Zoom answer that was not 200."""
    from .zoom_accounts import _zoom_reason
    code, scopes, _ = _zoom_reason(response)
    if response.status_code == 404 or code in NOT_FOUND_CODES:
        return 'not_found', f'Zoom has no {what} for this meeting yet.'
    if scopes:
        return 'failed', f'The Zoom app needs the scope {", ".join(scopes)}: add it in the app’s Scopes on Zoom.'
    return 'failed', f'Zoom refused to give the {what} (HTTP {response.status_code}{f", code {code}" if code else ""}).'


def _json(response):
    try:
        payload = response.json()
    except ValueError:
        return None
    return payload if isinstance(payload, dict) else None


def occurrence(client, meeting):
    """(uuid, start time text) of the meeting's occurrence for this event, or (None, (status, message))."""
    response = client.api_get(f'/past_meetings/{meeting["meeting_id"]}/instances')
    try:
        if response.status_code != 200:
            return None, _refusal(response, 'past meetings')
        payload = _json(response)
    finally:
        response.close()
    best = None
    for item in (payload or {}).get('meetings') or []:
        started = parse_datetime(str(item.get('start_time') or '')) if isinstance(item, dict) else None
        if not started or not isinstance(item.get('uuid'), str) or not item['uuid']:
            continue
        if meeting['start'] - EARLY_START <= started <= meeting['end']:
            gap = abs(started - meeting['start'])
            if best is None or gap < best[0]:
                best = (gap, item['uuid'], item['start_time'])
    if best is None:
        return None, ('not_found', 'Zoom has no occurrence of this meeting at the event’s time.')
    return (best[1], best[2]), None


def participants(client, uuid):
    """Every participant row of the occurrence (only the fields Events uses), or (None, (status, message))."""
    rows, token = [], ''
    for _ in range(MAX_PAGES):
        params = {'page_size': PAGE_SIZE, **({'next_page_token': token} if token else {})}
        response = client.api_get(f'/report/meetings/{path_uuid(uuid)}/participants', params=params)
        try:
            if response.status_code != 200:
                return None, _refusal(response, 'participant report')
            payload = _json(response) or {}
        finally:
            response.close()
        rows.extend({field: item.get(field) for field in KEEP if field in item}
                    for item in payload.get('participants') or [] if isinstance(item, dict))
        token = payload.get('next_page_token') or ''
        if not token:
            return rows, None
    return rows, None


def recording(client, uuid):
    """(share link, passcode) of the occurrence's cloud recording; ('', '') when there is none or the Zoom app lacks
    ``cloud_recording:read:list_recording_files:admin``. Only prefills the recording email, so never an error."""
    try:
        response = client.api_get(f'/meetings/{path_uuid(uuid)}/recordings')
    except ZoomError:
        return '', ''
    try:
        payload = _json(response) if response.status_code == 200 else None
    finally:
        response.close()
    url = str((payload or {}).get('share_url') or '')
    if not RECORDING_URL.match(url):
        return '', ''
    return url[:2048], str((payload or {}).get('password') or (payload or {}).get('recording_play_passcode') or '')[:64]


def read(client, meeting):
    report = {'event_id': meeting['event_id'], 'meeting_id': meeting['meeting_id']}
    try:
        found, problem = occurrence(client, meeting)
        if problem:
            return {**report, 'status': problem[0], 'message': problem[1]}
        uuid, started = found
        rows, problem = participants(client, uuid)
        if problem:
            return {**report, 'status': problem[0], 'message': problem[1]}
    except ZoomError as exc:
        return {**report, 'status': 'failed', 'message': str(exc)}
    recording_url, passcode = recording(client, uuid)
    return {**report, 'status': 'fetched', 'meeting_uuid': uuid, 'meeting_started_at': started, 'participants': rows,
            'recording_url': recording_url, 'recording_passcode': passcode}


def read_reports(raw):
    """A report for each well-formed entry of Events' list."""
    meetings = _meetings(raw)
    if not meetings:
        return []
    try:
        config = validate_config(settings.EVENTS_ZOOM_ACCOUNT)
    except ZoomError as exc:
        return [{'event_id': meeting['event_id'], 'meeting_id': meeting['meeting_id'], 'status': 'failed', 'message': str(exc)}
                for meeting in meetings]
    client = ZoomClient(config)
    try:
        return [read(client, meeting) for meeting in meetings]
    finally:
        client.close()
