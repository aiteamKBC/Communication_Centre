"""Read-only check of event attendance from Zoom, before switching it on. Writes nothing and sends nothing to Events.

    python manage.py check_events_zoom 82574156051 2026-11-26T13:00:00Z 2026-11-26T15:00:00Z --account office

Signs in with the Zoom account (as saved on the Zoom Phone page), shows whether its token has the two scopes event
attendance needs, then reads that meeting's occurrence at the event's time and its participant report, as the worker
would. Prints counts and the first few joiners; never the credentials.
"""
from django.core.management.base import BaseCommand, CommandError
from django.test.utils import override_settings

from callcentre import events_zoom, zoom_accounts

NEEDED = (
    ('Past meeting occurrences', ('meeting:read:list_past_instances:admin', 'meeting:read:admin')),
    ('Meeting participant report', ('report:read:list_meeting_participants:admin', 'report:read:admin')),
    ('Cloud recording link (optional)', ('cloud_recording:read:list_recording_files:admin', 'recording:read:admin')),
)


class Command(BaseCommand):
    help = 'Read-only: test the Zoom account and scopes for event attendance on one past meeting.'

    def add_arguments(self, parser):
        parser.add_argument('meeting_id', help='The number in the Zoom link (zoom.us/j/<this>).')
        parser.add_argument('start', help='Event start, e.g. 2026-11-26T13:00:00Z')
        parser.add_argument('end', help='Event end, e.g. 2026-11-26T15:00:00Z')
        parser.add_argument('--account', default='', help='Zoom account key (default: EVENTS_ZOOM_ACCOUNT).')
        parser.add_argument('--show', type=int, default=5, help='How many joiners to list (default 5).')

    def handle(self, *args, **options):
        from django.conf import settings
        key = options['account'] or settings.EVENTS_ZOOM_ACCOUNT
        if not key:
            raise CommandError('Give --account (e.g. office) or set EVENTS_ZOOM_ACCOUNT.')
        account = zoom_accounts.find(key)
        if not account:
            raise CommandError(f'No Zoom account "{key}" on the Zoom Phone page. Keys: {", ".join(zoom_accounts.labels()) or "none"}.')
        self.stdout.write(f'Zoom account: {account["label"]} ({key})')

        client, problem = zoom_accounts._sign_in(account)
        if problem:
            raise CommandError(f'Sign-in failed: {problem["message"]}')
        client.close()
        granted = client.scopes
        self.stdout.write('Signed in to Zoom.')
        for label, scopes in NEEDED:
            ok = bool(granted & set(scopes))
            self.stdout.write(f'  {"OK     " if ok else "MISSING"} {label}: {scopes[0]}')

        meeting = {'event_id': 'check', 'meeting_id': options['meeting_id'], 'start_at': options['start'], 'end_at': options['end']}
        if not events_zoom._meetings([meeting]):
            raise CommandError('The meeting id must be 9 to 12 digits and the times like 2026-11-26T13:00:00Z.')
        with override_settings(EVENTS_ZOOM_ACCOUNT=key):
            report = events_zoom.read_reports([meeting])[0]
        if report['status'] != 'fetched':
            raise CommandError(f'Zoom report: {report["status"]}: {report.get("message", "")}')

        rows = report['participants']
        guests = [row for row in rows if row.get('internal_user') is not True]
        people = {(row.get('user_email') or '').lower() or (row.get('name') or '').lower() for row in guests}
        self.stdout.write(f'Occurrence started {report["meeting_started_at"]}.')
        self.stdout.write(f'Cloud recording: {"found" if report["recording_url"] else "none found (or no recording scope)"}.')
        self.stdout.write(f'Participant rows: {len(rows)} ({len(rows) - len(guests)} host/colleague rows); '
                          f'{len(people)} different guests; {sum(1 for row in guests if row.get("user_email"))} guest rows with an email.')
        for row in guests[:options['show']]:
            minutes = (row.get('duration') or 0) // 60
            self.stdout.write(f'  {row.get("name") or "-"} | {row.get("user_email") or "no email"} | '
                              f'{row.get("join_time")} -> {row.get("leave_time")} | {minutes} min')
        self.stdout.write(self.style.SUCCESS('Zoom attendance can be read. Nothing was written.'))
