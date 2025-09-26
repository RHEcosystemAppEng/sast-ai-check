from django.core.management.base import BaseCommand
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync


class Command(BaseCommand):
    help = 'Debug channel layer configuration'

    def handle(self, *args, **options):
        channel_layer = get_channel_layer()

        self.stdout.write("🔍 Channel Layer Debug Info:")
        self.stdout.write(f"Channel layer: {channel_layer}")
        self.stdout.write(f"Channel layer type: {type(channel_layer)}")

        if hasattr(channel_layer, 'capacity'):
            self.stdout.write(f"Capacity: {channel_layer.capacity}")

        # Test basic channel operations
        try:
            self.stdout.write("\n🧪 Testing basic channel operations...")

            # Test creating a channel
            channel_name = async_to_sync(channel_layer.new_channel)()
            self.stdout.write(f"✅ Created channel: {channel_name}")

            # Test group operations
            group_name = 'test_group'
            async_to_sync(channel_layer.group_add)(group_name, channel_name)
            self.stdout.write(f"✅ Added channel to group: {group_name}")

            # Test sending to group
            test_message = {'type': 'test_message', 'text': 'Hello World'}
            async_to_sync(channel_layer.group_send)(group_name, test_message)
            self.stdout.write(f"✅ Sent message to group")

            # Test receiving
            message = async_to_sync(channel_layer.receive)(channel_name)
            self.stdout.write(f"✅ Received message: {message}")

            # Cleanup
            async_to_sync(channel_layer.group_discard)(group_name, channel_name)
            self.stdout.write(f"✅ Cleaned up group")

            self.stdout.write(self.style.SUCCESS("\n🎉 Channel layer is working correctly!"))

        except Exception as e:
            self.stdout.write(self.style.ERROR(f"\n❌ Channel layer error: {e}"))
            import traceback
            self.stdout.write(self.style.ERROR(f"Full traceback: {traceback.format_exc()}"))