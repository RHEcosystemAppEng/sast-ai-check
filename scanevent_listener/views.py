import json
from django.shortcuts import render
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import F
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from .models import ScanEvent, ScanProgress, FailedScanEvent


def scan_dashboard(request):
    """Main dashboard showing scan progress and recent scans."""
    # Normal paginated view
    scan_events = ScanEvent.objects.all().order_by('-scan_id')
    paginator = Paginator(scan_events, 20)  # Show 20 scans per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Get scan progress info
    try:
        scan_progress = ScanProgress.objects.first()
        last_processed_id = scan_progress.last_scan_id if scan_progress else 0
    except ScanProgress.DoesNotExist:
        last_processed_id = 0

    # Statistics
    total_scans = ScanEvent.objects.count()
    completed_scans = ScanEvent.objects.filter(state='CLOSED').count()
    failed_scans = ScanEvent.objects.filter(state='FAILED').count()
    in_progress_scans = ScanEvent.objects.filter(state='OPEN').count()
    pending_retries = FailedScanEvent.objects.filter(retry_count__lt=F('max_retries')).count()
    max_retries_exceeded = FailedScanEvent.objects.filter(retry_count__gte=F('max_retries')).count()

    context = {
        'page_obj': page_obj,
        'last_processed_id': last_processed_id,
        'total_scans': total_scans,
        'completed_scans': completed_scans,
        'failed_scans': failed_scans,
        'in_progress_scans': in_progress_scans,
        'pending_retries': pending_retries,
        'max_retries_exceeded': max_retries_exceeded,
    }

    return render(request, 'scanevent_listener/dashboard.html', context)


def scan_detail(request, scan_id):
    """Detail view for a specific scan."""
    try:
        scan_event = ScanEvent.objects.get(scan_id=scan_id)
        context = {'scan_event': scan_event}
        return render(request, 'scanevent_listener/scan_detail.html', context)
    except ScanEvent.DoesNotExist:
        context = {'error': f'Scan {scan_id} not found'}
        return render(request, 'scanevent_listener/scan_detail.html', context)


def api_scan_stats(request):
    """API endpoint for real-time statistics."""
    try:
        scan_progress = ScanProgress.objects.first()
        last_processed_id = scan_progress.last_scan_id if scan_progress else 0
    except ScanProgress.DoesNotExist:
        last_processed_id = 0

    stats = {
        'total_scans': ScanEvent.objects.count(),
        'completed_scans': ScanEvent.objects.filter(state='CLOSED').count(),
        'failed_scans': ScanEvent.objects.filter(state='FAILED').count(),
        'in_progress_scans': ScanEvent.objects.filter(state='OPEN').count(),
        'pending_retries': FailedScanEvent.objects.filter(retry_count__lt=F('max_retries')).count(),
        'max_retries_exceeded': FailedScanEvent.objects.filter(retry_count__gte=F('max_retries')).count(),
        'last_processed_id': last_processed_id,
    }

    return JsonResponse(stats)


def test_websocket_endpoint(request):
    """Test endpoint to trigger WebSocket message"""
    from channels.layers import get_channel_layer
    from asgiref.sync import async_to_sync
    import time

    channel_layer = get_channel_layer()

    if not channel_layer:
        return JsonResponse({'error': 'No channel layer'}, status=500)

    try:
        message = {
            'type': 'test_message',
            'data': {
                'test_counter': int(time.time()) % 1000,
                'timestamp': time.time(),
                'message': 'Test from HTTP endpoint'
            }
        }

        print(f"🌐 HTTP endpoint sending WebSocket message: {message}")

        async_to_sync(channel_layer.group_send)(
            'scan_updates',
            {
                'type': 'scan_update_message',
                'message': message
            }
        )

        return JsonResponse({
            'success': True,
            'message': 'WebSocket message sent',
            'data': message
        })

    except Exception as e:
        print(f"❌ HTTP endpoint WebSocket error: {e}")
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def update_last_processed_id(request):
    """API endpoint to update the last processed scan ID."""
    try:
        data = json.loads(request.body)
        new_last_processed_id = data.get('last_processed_id')

        # Validation
        if new_last_processed_id is None:
            return JsonResponse({'error': 'last_processed_id is required'}, status=400)

        try:
            new_last_processed_id = int(new_last_processed_id)
        except (ValueError, TypeError):
            return JsonResponse({'error': 'last_processed_id must be a valid integer'}, status=400)

        if new_last_processed_id < 0:
            return JsonResponse({'error': 'last_processed_id must be a positive integer'}, status=400)

        # Update or create ScanProgress record
        scan_progress, created = ScanProgress.objects.get_or_create(
            defaults={'last_scan_id': new_last_processed_id}
        )

        if not created:
            scan_progress.last_scan_id = new_last_processed_id
            scan_progress.save()

        return JsonResponse({
            'success': True,
            'message': f'Last processed ID updated to {new_last_processed_id}',
            'last_processed_id': new_last_processed_id
        })

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON in request body'}, status=400)
    except Exception as e:
        print(f"❌ Error updating last processed ID: {e}")
        return JsonResponse({'error': 'Internal server error'}, status=500)
