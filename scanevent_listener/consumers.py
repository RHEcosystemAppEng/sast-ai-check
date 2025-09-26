import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.db.models import F
from .models import ScanEvent, ScanProgress, FailedScanEvent


class ScanUpdateConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.group_name = 'scan_updates'
        print(f"🔌 WebSocket connection attempt from {self.scope['client']}")

        # Join group
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )

        await self.accept()
        print(f"✅ WebSocket connected: {self.channel_name}")

        # Send initial stats when client connects
        stats = await self.get_scan_stats()
        await self.send(text_data=json.dumps({
            'type': 'stats_update',
            'data': stats
        }))
        print(f"📊 Sent initial stats: {stats}")

    async def disconnect(self, close_code):
        print(f"🔌 WebSocket disconnected: {self.channel_name} (code: {close_code})")
        # Leave group
        await self.channel_layer.group_discard(
            self.group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        """Handle messages from WebSocket (if needed)"""
        print(f"📥 Consumer received from browser: {text_data}")
        try:
            data = json.loads(text_data)
            message_type = data.get('type')

            if message_type == 'get_stats':
                # Client requesting current stats
                stats = await self.get_scan_stats()
                await self.send(text_data=json.dumps({
                    'type': 'stats_update',
                    'data': stats
                }))
                print(f"📤 Sent stats to browser")
            elif message_type == 'ping':
                # Ping/pong test
                await self.send(text_data=json.dumps({
                    'type': 'pong',
                    'data': {'message': 'pong from server', 'original': data.get('message', 'no message')}
                }))
                print(f"📤 Sent pong to browser")
            elif message_type == 'test_group':
                # Test group messaging from within consumer
                print(f"🧪 Testing group send from consumer...")
                await self.channel_layer.group_send(
                    self.group_name,
                    {
                        'type': 'scan_update_message',
                        'message': {
                            'type': 'group_test',
                            'data': {
                                'test_counter': 999,
                                'message': 'Group message sent from consumer'
                            }
                        }
                    }
                )
                print(f"🧪 Group message sent from consumer")
        except json.JSONDecodeError:
            print(f"❌ Failed to parse JSON from browser: {text_data}")

    async def scan_update_message(self, event):
        """Handle messages from group"""
        print(f"🔄 Consumer received group message: {event}")
        print(f"🔄 Event keys: {list(event.keys())}")
        print(f"🔄 Message content: {event.get('message', 'NO MESSAGE FIELD')}")

        try:
            message_data = event.get('message', {})
            print(f"🔄 About to send to WebSocket: {message_data}")

            # Send the message to the WebSocket
            await self.send(text_data=json.dumps(message_data))
            print(f"📤 Consumer successfully sent group message to browser")

        except Exception as e:
            print(f"❌ Error sending group message: {e}")
            import traceback
            print(f"Full error: {traceback.format_exc()}")

    @database_sync_to_async
    def get_scan_stats(self):
        """Get current scan statistics"""
        # Get scan progress info
        try:
            scan_progress = ScanProgress.objects.first()
            last_processed_id = scan_progress.last_scan_id if scan_progress else 0
        except ScanProgress.DoesNotExist:
            last_processed_id = 0

        # Calculate statistics
        total_scans = ScanEvent.objects.count()
        completed_scans = ScanEvent.objects.filter(state='CLOSED').count()
        failed_scans = ScanEvent.objects.filter(state='FAILED').count()
        in_progress_scans = ScanEvent.objects.filter(state='OPEN').count()
        pending_retries = FailedScanEvent.objects.filter(retry_count__lt=F('max_retries')).count()
        max_retries_exceeded = FailedScanEvent.objects.filter(retry_count__gte=F('max_retries')).count()

        return {
            'total_scans': total_scans,
            'completed_scans': completed_scans,
            'failed_scans': failed_scans,
            'in_progress_scans': in_progress_scans,
            'pending_retries': pending_retries,
            'max_retries_exceeded': max_retries_exceeded,
            'last_processed_id': last_processed_id,
        }