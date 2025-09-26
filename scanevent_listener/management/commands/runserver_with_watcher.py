import os
import sys
import threading
import time
from django.core.management.base import BaseCommand
from django.core.management import call_command
from django.conf import settings


class Command(BaseCommand):
    help = 'Run Django development server with scan watcher in background'

    def add_arguments(self, parser):
        parser.add_argument(
            '--poll-interval',
            type=int,
            default=10,
            help='Polling interval for scan watcher in seconds (default: 10)'
        )
        parser.add_argument(
            'addrport',
            nargs='?',
            default='8000',
            help='Optional port number, or ipaddr:port'
        )

    def handle(self, *args, **options):
        poll_interval = options['poll_interval']
        addrport = options['addrport']

        self.stdout.write(
            self.style.SUCCESS(
                f'Starting Django server with scan watcher (poll interval: {poll_interval}s)'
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

        # Start Django development server
        try:
            call_command('runserver', addrport, verbosity=1)
        except KeyboardInterrupt:
            self.stdout.write(
                self.style.SUCCESS('\nShutting down server and scan watcher...')
            )
            sys.exit(0)

    def run_scan_watcher(self, poll_interval):
        """Run the scan watcher in a background thread."""
        try:
            self.stdout.write(
                self.style.SUCCESS(
                    f'🔍 Starting scan watcher (poll interval: {poll_interval}s)...'
                )
            )
            call_command('watch_scan_events', poll_interval=poll_interval)
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'Scan watcher error: {e}')
            )