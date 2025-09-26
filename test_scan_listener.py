#!/usr/bin/env python3
"""
Simple test script to demonstrate the OpenScanHub scan event listener.
This will simulate processing a few scan IDs.
"""

import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'sast_ai_check.settings')
django.setup()

from scanevent_listener.openscanhub_client import OpenScanHubClient
from scanevent_listener.models import ScanEvent, ScanProgress
from django.conf import settings


def test_client():
    """Test the OpenScanHub client functionality"""
    print("Testing OpenScanHub client...")

    client = OpenScanHubClient(settings.OSH_HUB_URL, verify_ssl=False)

    # Test with a few sample scan IDs (these might not exist)
    test_scan_ids = [250000, 250001, 250002]

    for scan_id in test_scan_ids:
        print(f"\n--- Testing Scan ID: {scan_id} ---")
        scan_info = client.get_scan_info(scan_id)

        if scan_info:
            print(f"✓ Found scan {scan_id}")
            print(f"  Component: {scan_info.get('component', 'N/A')}")
            print(f"  State: {scan_info.get('state', 'N/A')}")
            print(f"  Owner: {scan_info.get('owner', 'N/A')}")

            # Save to database
            scan_event, created = ScanEvent.objects.get_or_create(
                scan_id=scan_id,
                defaults={
                    'component': scan_info.get('component', 'Unknown'),
                    'state': scan_info.get('state', 'Unknown'),
                    'owner': scan_info.get('owner', 'Unknown'),
                    'raw_data': scan_info,
                }
            )

            if created:
                print(f"  ✓ Saved to database as new record")
            else:
                print(f"  ✓ Updated existing record in database")

        else:
            print(f"✗ Scan {scan_id} not found or failed to fetch")


def show_database_contents():
    """Show what's stored in the database"""
    print("\n" + "="*50)
    print("DATABASE CONTENTS")
    print("="*50)

    scan_events = ScanEvent.objects.all()
    if scan_events:
        for event in scan_events:
            print(f"Scan ID: {event.scan_id}")
            print(f"  Component: {event.component}")
            print(f"  State: {event.state}")
            print(f"  Owner: {event.owner}")
            print(f"  Created: {event.created_at}")
            print(f"  Raw data keys: {list(event.raw_data.keys()) if event.raw_data else 'None'}")
            print("-" * 30)
    else:
        print("No scan events found in database")

    progress = ScanProgress.objects.first()
    if progress:
        print(f"\nLast processed scan ID: {progress.last_scan_id}")
    else:
        print("\nNo scan progress recorded")


if __name__ == "__main__":
    print("OpenScanHub Scan Event Listener Test")
    print("====================================")

    test_client()
    show_database_contents()

    print("\n" + "="*50)
    print("Test completed!")
    print("\nTo run the actual listener, use:")
    print("  python3 manage.py listen_scan_events --help")
    print("\nExample commands:")
    print("  python3 manage.py listen_scan_events --scan-id 250000")
    print("  python3 manage.py listen_scan_events --start-from 250000 --batch-size 5")
    print("  python3 manage.py listen_scan_events --continuous --poll-interval 30")