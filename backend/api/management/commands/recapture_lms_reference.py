from django.core.management.base import BaseCommand, CommandError

from api.training_plan_lms_reference import LmsReferenceSourceError, SOURCE_ERROR_DETAILS, recapture_lms_reference


class Command(BaseCommand):
    help = ('Replace the LMS Training Plan reference with the LMS as it is now. '
            'The previous capture is archived in training_plan_lms_reference_history.')

    def add_arguments(self, parser):
        parser.add_argument('--confirm', action='store_true', help='Required: confirms the reference should be replaced.')
        parser.add_argument('--by', default='LMS reference recapture command', help='Name recorded as the capturer.')

    def handle(self, *args, **options):
        if not options['confirm']:
            raise CommandError('Pass --confirm to replace the LMS reference. The previous capture will be archived.')
        try:
            record = recapture_lms_reference({'id': '', 'name': options['by']})
        except LmsReferenceSourceError as error:
            self.stderr.write(SOURCE_ERROR_DETAILS.get(error.code, 'The LMS could not be read. The previous capture was kept.'))
            raise CommandError(f'LMS recapture failed: {error.code}') from None
        self.stdout.write(f'Recaptured {len(record.records)} LMS modules at {record.created_at.isoformat()}. '
                          'The previous capture was archived.')
