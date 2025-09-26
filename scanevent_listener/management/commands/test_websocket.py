from django.core.management.base import BaseCommand
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync


class Command(BaseCommand):
    help = 'Test WebSocket message sending'

    def handle(self, *args, **options):
        channel_layer = get_channel_layer()

        if not channel_layer:
            self.stdout.write(self.style.ERROR("❌ No channel layer configured"))
            return

        try:
            self.stdout.write("🧪 Testing WebSocket message sending...")

            message = {
                'type': 'new_scan',
                'data': {
                    'scan_id': 999999,
                    'component': 'test-component',
                    'state': 'FINISHED',
                    'stats': {
                        'total_scans': 999,
                        'completed_scans': 100,
                        'failed_scans': 5,
                        'in_progress_scans': 1,
                        'pending_retries': 2,
                        'max_retries_exceeded': 1,
                        'last_processed_id': 999999,
                    }
                }
            }

            async_to_sync(channel_layer.group_send)(
                'scan_updates',
                {
                    'type': 'scan_update_message',
                    'message': message
                }
            )

            self.stdout.write(self.style.SUCCESS("✅ Test WebSocket message sent!"))
            self.stdout.write("Check your browser - you should see:")
            self.stdout.write("1. A notification: 'New scan processed: 999999 (test-component)'")
            self.stdout.write("2. Stats updated to show 999 total scans")

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"❌ Failed to send WebSocket message: {e}"))
            import traceback
            self.stdout.write(self.style.ERROR(f"Full error: {traceback.format_exc()}"))