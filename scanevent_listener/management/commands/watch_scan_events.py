import logging
import time
import asyncio
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from django.core.management.base import BaseCommand
from django.conf import settings
from django.db.models import F
from scanevent_listener.models import ScanEvent, ScanProgress, FailedScanEvent
from scanevent_listener.openscanhub_client import OpenScanHubClient

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Watch OpenScanHub scan events and print scan information (runs continuously by default)'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.channel_layer = get_channel_layer()

    def add_arguments(self, parser):
        parser.add_argument(
            '--scan-id',
            type=int,
            help='Process a specific scan ID',
        )
        parser.add_argument(
            '--start-from',
            type=int,
            help='Start processing from a specific scan ID',
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=settings.BATCH_SIZE,
            help=f'Number of scans to process in each batch (default: {settings.BATCH_SIZE})',
        )
        parser.add_argument(
            '--poll-interval',
            type=int,
            default=10,
            help='Polling interval in seconds (default: 10)',
        )
        parser.add_argument(
            '--once',
            action='store_true',
            help='Run once instead of continuously',
        )

    def handle(self, *args, **options):
        logger.info("Starting OpenScanHub scan event watcher")

        client = OpenScanHubClient(settings.OSH_HUB_URL, verify_ssl=False)

        # Test connectivity first
        if not self.test_connectivity(client):
            return

        if options.get('scan_id'):
            self.process_single_scan(client, options['scan_id'])
        elif options.get('once'):
            self.process_batch(client, options)
        else:
            self.run_continuous(client, options)

    def test_connectivity(self, client: OpenScanHubClient) -> bool:
        """Test if we can connect to OpenScanHub"""
        self.stdout.write(f"Testing connection to OpenScanHub at {client.osh_url}...")

        try:
            # Try to fetch a recent scan to test connectivity
            import requests
            api_url = client.osh_url.replace('/osh/xmlrpc', '/osh/task')
            test_url = f"{api_url}/999999"  # Use a high number that likely doesn't exist

            response = requests.get(test_url, timeout=10, verify=client.verify_ssl)

            if response.status_code in [200, 404]:  # 404 is fine, means we connected
                self.stdout.write(self.style.SUCCESS("✓ Connection to OpenScanHub successful"))
                return True
            else:
                self.stdout.write(self.style.ERROR(f"✗ OpenScanHub returned unexpected status: {response.status_code}"))
                return False

        except requests.exceptions.ConnectionError:
            self.stdout.write(self.style.ERROR("✗ Cannot connect to OpenScanHub"))
            self.stdout.write(f"  URL: {client.osh_url}")
            self.stdout.write("  Please check:")
            self.stdout.write("  - Is the URL correct in your .env file?")
            self.stdout.write("  - Is the OpenScanHub service running?")
            self.stdout.write("  - Are you connected to the network?")
            return False

        except requests.exceptions.Timeout:
            self.stdout.write(self.style.ERROR("✗ Connection to OpenScanHub timed out"))
            self.stdout.write(f"  URL: {client.osh_url}")
            self.stdout.write("  The service might be slow or overloaded")
            return False

        except requests.exceptions.SSLError:
            self.stdout.write(self.style.ERROR("✗ SSL certificate verification failed"))
            self.stdout.write(f"  URL: {client.osh_url}")
            self.stdout.write("  This might be due to self-signed certificates")
            return False

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"✗ Unexpected error connecting to OpenScanHub: {e}"))
            return False

    def process_single_scan(self, client: OpenScanHubClient, scan_id: int):
        """Process a single scan ID"""
        logger.info(f"Processing scan ID: {scan_id}")

        scan_info = client.get_scan_info(scan_id)
        if scan_info:
            self.print_and_save_scan_info(scan_id, scan_info)
        else:
            self.stdout.write(f"Scan {scan_id} not found or failed to fetch")

    def process_batch(self, client: OpenScanHubClient, options):
        """Process a batch of scans including failed scan retries"""
        start_from = options.get('start_from')
        if not start_from:
            progress, _ = ScanProgress.objects.get_or_create(
                defaults={'last_scan_id': settings.MINIMUM_SCAN_ID}
            )
            start_from = max(progress.last_scan_id + 1, settings.MINIMUM_SCAN_ID)

        batch_size = options['batch_size']

        logger.info(f"Processing batch of {batch_size} scans starting from {start_from}")
        self.stdout.write(f"🔍 Checking for scans starting from ID {start_from}...")

        # Get failed scans that can be retried
        failed_scans_to_retry = list(FailedScanEvent.objects.filter(
            retry_count__lt=F('max_retries')
        ).values_list('scan_id', flat=True))

        if failed_scans_to_retry:
            self.stdout.write(f"🔄 Found {len(failed_scans_to_retry)} failed scans to retry: {failed_scans_to_retry}")

        # Get new scans from OpenScanHub
        scans = client.get_scan_list(start_from, batch_size)
        new_scan_ids = []
        if scans:
            new_scan_ids = [scan_info.get('id') or scan_info.get('scan_id') for scan_info in scans if scan_info.get('id') or scan_info.get('scan_id')]

        # Combine new scans and failed scans for retry
        all_scan_ids = new_scan_ids + failed_scans_to_retry

        if not all_scan_ids:
            self.stdout.write(f"⏸️  No scans found starting from {start_from} and no failed scans to retry")
            return

        processed_count = 0
        retry_success_count = 0
        highest_scan_id = start_from - 1

        # Process all scan IDs (new + retry)
        for scan_id in all_scan_ids:
            is_retry = scan_id in failed_scans_to_retry

            try:
                if is_retry:
                    # For retries, fetch scan info directly
                    scan_info = client.get_scan_info(scan_id)
                    if scan_info:
                        self.print_and_save_scan_info(scan_id, scan_info)
                        self.mark_retry_success(scan_id)
                        retry_success_count += 1
                        self.stdout.write(f"✅ Retry successful for scan {scan_id}")
                    else:
                        self.mark_retry_failed(scan_id, "Failed to fetch scan info during retry")
                else:
                    # For new scans, we already have the scan_info from the list
                    scan_info = next((s for s in scans if (s.get('id') or s.get('scan_id')) == scan_id), None)
                    if scan_info:
                        self.print_and_save_scan_info(scan_id, scan_info)
                        processed_count += 1
                        highest_scan_id = max(highest_scan_id, scan_id)

            except Exception as e:
                error_msg = f"Error processing scan {scan_id}: {str(e)}"
                logger.error(error_msg)
                self.stdout.write(self.style.ERROR(f"❌ {error_msg}"))

                if is_retry:
                    self.mark_retry_failed(scan_id, error_msg)
                else:
                    self.mark_scan_failed(scan_id, error_msg)

        # Update progress to the highest scan ID we processed (only for new scans)
        if processed_count > 0:
            progress, _ = ScanProgress.objects.get_or_create(
                defaults={'last_scan_id': highest_scan_id}
            )
            progress.last_scan_id = highest_scan_id
            progress.save()

        # Summary message
        messages = []
        if processed_count > 0:
            messages.append(f"Processed {processed_count} new scans")
        if retry_success_count > 0:
            messages.append(f"Successfully retried {retry_success_count} failed scans")

        if messages:
            summary = ". ".join(messages)
            if processed_count > 0:
                summary += f". Updated last processed ID to {highest_scan_id}"
            self.stdout.write(self.style.SUCCESS(f"✅ {summary}"))
        else:
            self.stdout.write("⏸️  No scans processed in this batch")

    def run_continuous(self, client: OpenScanHubClient, options):
        """Run continuously, polling for new scans"""
        poll_interval = options['poll_interval']
        self.stdout.write(
            self.style.SUCCESS(f"🔍 Starting continuous scan monitoring (polling every {poll_interval}s)...")
        )

        try:
            while True:
                try:
                    # Get current progress from database
                    progress, _ = ScanProgress.objects.get_or_create(
                        defaults={'last_scan_id': settings.MINIMUM_SCAN_ID}
                    )

                    # Set start_from to continue from last processed ID
                    options_copy = options.copy()
                    options_copy['start_from'] = progress.last_scan_id + 1

                    self.process_batch(client, options_copy)
                    time.sleep(poll_interval)

                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f"❌ Error during batch processing: {e}")
                    )
                    logger.error(f"Error in continuous mode: {e}")
                    time.sleep(poll_interval)

        except KeyboardInterrupt:
            self.stdout.write(
                self.style.SUCCESS('\n🛑 Stopping scan watcher...')
            )

    def print_and_save_scan_info(self, scan_id: int, scan_info: dict):
        """Print scan information to terminal and save to database"""

        # Extract key information
        component = scan_info.get('component', 'Unknown')
        version = scan_info.get('version', 'Unknown')
        state = scan_info.get('state', 'Unknown')
        owner = scan_info.get('owner', 'Unknown')
        scan_type = scan_info.get('type', 'Unknown')

        # Print to terminal
        print(f"=== SCAN EVENT ===")
        print(f"Scan ID: {scan_id}")
        print(f"Component: {component}")
        print(f"Version: {version}")
        print(f"State: {state}")
        print(f"Owner: {owner}")
        print(f"Type: {scan_type}")
        print(f"Raw Data: {scan_info}")
        print("==================")

        # Save to database
        try:
            scan_event, created = ScanEvent.objects.get_or_create(
                scan_id=scan_id,
                defaults={
                    'component': component,
                    'version': version,
                    'state': state,
                    'owner': owner,
                    'scan_type': scan_type,
                    'raw_data': scan_info,
                }
            )

            if not created:
                # Update existing record
                scan_event.component = component
                scan_event.version = version
                scan_event.state = state
                scan_event.owner = owner
                scan_event.scan_type = scan_type
                scan_event.raw_data = scan_info
                scan_event.save()

            logger.info(f"Saved scan event for scan ID {scan_id}")

            # Send WebSocket update for new scan
            self.send_websocket_update('new_scan', {
                'scan_id': scan_id,
                'component': component,
                'state': state,
                'stats': self.get_current_stats()
            })

        except Exception as e:
            logger.error(f"Failed to save scan event for scan ID {scan_id}: {e}")

    def mark_scan_failed(self, scan_id: int, error_message: str):
        """Mark a scan as failed and store it for retry."""
        try:
            failed_scan, created = FailedScanEvent.objects.get_or_create(
                scan_id=scan_id,
                defaults={
                    'error_message': error_message,
                    'retry_count': 0,
                    'max_retries': 3
                }
            )

            if not created:
                # Update existing failed scan
                failed_scan.error_message = error_message
                failed_scan.increment_retry()

            logger.error(f"Marked scan {scan_id} as failed for retry: {error_message}")

            # Send WebSocket update for failed scan
            self.send_websocket_update('scan_failed', {
                'scan_id': scan_id,
                'error_message': error_message,
                'stats': self.get_current_stats()
            })

        except Exception as e:
            logger.error(f"Failed to mark scan {scan_id} as failed: {e}")

    def mark_retry_failed(self, scan_id: int, error_message: str):
        """Mark a retry attempt as failed."""
        try:
            failed_scan = FailedScanEvent.objects.get(scan_id=scan_id)
            failed_scan.error_message = error_message
            failed_scan.increment_retry()

            if not failed_scan.can_retry():
                self.stdout.write(
                    self.style.ERROR(f"❌ Scan {scan_id} has exceeded maximum retries ({failed_scan.max_retries})")
                )

        except FailedScanEvent.DoesNotExist:
            logger.error(f"Attempted to mark retry failed for non-existent failed scan {scan_id}")
        except Exception as e:
            logger.error(f"Failed to update retry failure for scan {scan_id}: {e}")

    def mark_retry_success(self, scan_id: int):
        """Mark a retry as successful and remove from failed scans."""
        try:
            FailedScanEvent.objects.filter(scan_id=scan_id).delete()
            logger.info(f"Successfully processed scan {scan_id} on retry, removed from failed scans")

            # Send WebSocket update for successful retry
            self.send_websocket_update('retry_success', {
                'scan_id': scan_id,
                'stats': self.get_current_stats()
            })

        except Exception as e:
            logger.error(f"Failed to remove scan {scan_id} from failed scans after successful retry: {e}")

    def send_websocket_update(self, message_type, data=None):
        """Send real-time update via WebSocket"""
        if self.channel_layer:
            try:
                message = {
                    'type': message_type,
                    'data': data or {}
                }

                self.stdout.write(f"📡 Sending WebSocket message: {message_type}")
                self.stdout.write(f"📦 Message data: {message}")

                async_to_sync(self.channel_layer.group_send)(
                    'scan_updates',
                    {
                        'type': 'scan_update_message',
                        'message': message
                    }
                )
                self.stdout.write(self.style.SUCCESS("✅ WebSocket message sent successfully"))
            except Exception as e:
                self.stdout.write(self.style.ERROR(f"❌ Failed to send WebSocket update: {e}"))
                import traceback
                self.stdout.write(self.style.ERROR(f"Full error: {traceback.format_exc()}"))
        else:
            self.stdout.write(self.style.WARNING("⚠️ No channel layer available for WebSocket updates"))

    def get_current_stats(self):
        """Get current scan statistics for WebSocket updates"""
        try:
            scan_progress = ScanProgress.objects.first()
            last_processed_id = scan_progress.last_scan_id if scan_progress else 0
        except ScanProgress.DoesNotExist:
            last_processed_id = 0

        return {
            'total_scans': ScanEvent.objects.count(),
            'completed_scans': ScanEvent.objects.filter(state='CLOSED').count(),
            'failed_scans': ScanEvent.objects.filter(state='FAILED').count(),
            'in_progress_scans': ScanEvent.objects.filter(state='OPEN').count(),
            'pending_retries': FailedScanEvent.objects.filter(retry_count__lt=F('max_retries')).count(),
            'max_retries_exceeded': FailedScanEvent.objects.filter(retry_count__gte=F('max_retries')).count(),
            'last_processed_id': last_processed_id,
        }