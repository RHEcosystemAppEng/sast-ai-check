from django.core.management.base import BaseCommand
from scanevent_listener.models import ScanEvent, ScanProgress, FailedScanEvent


class Command(BaseCommand):
    help = 'Clear all scan data from the database'

    def add_arguments(self, parser):
        parser.add_argument(
            '--confirm',
            action='store_true',
            help='Confirm that you want to delete all scan data',
        )

    def handle(self, *args, **options):
        if not options['confirm']:
            self.stdout.write(
                self.style.WARNING(
                    'This will delete ALL scan data. Run with --confirm to proceed.'
                )
            )
            return

        # Count records before deletion
        scan_count = ScanEvent.objects.count()
        progress_count = ScanProgress.objects.count()
        failed_count = FailedScanEvent.objects.count()

        # Delete all data
        ScanEvent.objects.all().delete()
        ScanProgress.objects.all().delete()
        FailedScanEvent.objects.all().delete()

        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully deleted:\n'
                f'- {scan_count} scan events\n'
                f'- {progress_count} scan progress records\n'
                f'- {failed_count} failed scan events'
            )
        )