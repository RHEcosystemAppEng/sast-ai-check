import os
import sys
import threading
import time
from django.core.management.commands.runserver import Command as BaseRunserverCommand
from django.core.management import call_command


class Command(BaseRunserverCommand):
    help = 'Run Django development server with scan watcher in background'

    def add_arguments(self, parser):
        super().add_arguments(parser)
        parser.add_argument(
            '--no-watcher',
            action='store_true',
            help='Run server without scan watcher'
        )
        parser.add_argument(
            '--poll-interval',
            type=int,
            default=10,
            help='Polling interval for scan watcher in seconds (default: 10)'
        )

    def handle(self, *args, **options):
        if not options.get('no_watcher'):
            poll_interval = options.get('poll_interval', 10)

            self.stdout.write(
                self.style.SUCCESS(
                    f'🚀 Starting Django server with scan watcher (poll interval: {poll_interval}s)'
                )
            )

            # Start scan watcher in background thread
            watcher_thread = threading.Thread(
                target=self.run_scan_watcher,
                args=(poll_interval,),
                daemon=True
            )
            watcher_thread.start()

            # Give watcher a moment to start
            time.sleep(2)
        else:
            self.stdout.write(
                self.style.WARNING('📱 Starting Django server only (scan watcher disabled)')
            )

        # Call the original runserver command
        super().handle(*args, **options)

    def run_scan_watcher(self, poll_interval):
        """Run the scan watcher in a background thread."""
        try:
            self.stdout.write(
                self.style.SUCCESS(
                    f'🔍 Scan watcher started (polling every {poll_interval}s)...'
                )
            )
            call_command('watch_scan_events', poll_interval=poll_interval)
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'❌ Scan watcher error: {e}')
            )