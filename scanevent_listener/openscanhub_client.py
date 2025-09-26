import logging
import requests
import json
from urllib.parse import urljoin
from typing import Dict, List, Optional, Any
import urllib3
from bs4 import BeautifulSoup
import re

# Disable SSL warnings when verification is disabled
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = logging.getLogger(__name__)


class OpenScanHubClient:
    """Client for interacting with OpenScanHub to fetch scan events."""

    def __init__(self, osh_url: str, verify_ssl: bool = False):
        self.osh_url = osh_url.rstrip('/')
        self.verify_ssl = verify_ssl
        if not self.osh_url.endswith('/osh/xmlrpc'):
            self.osh_url = urljoin(self.osh_url, '/osh/xmlrpc')

    def parse_html_response(self, html_content: str, scan_id: int) -> Optional[Dict[str, Any]]:
        """Parse HTML response from OpenScanHub task page to extract scan information."""
        try:
            soup = BeautifulSoup(html_content, 'html.parser')

            # Find the details table
            details_table = soup.find('table', class_='details')
            if not details_table:
                logger.warning(f"No details table found in HTML for scan {scan_id}")
                return None

            scan_data = {'id': scan_id, 'scan_id': scan_id}

            # Extract information from table rows
            for row in details_table.find_all('tr'):
                th = row.find('th')
                td = row.find('td')

                if th and td:
                    key = th.get_text().strip().lower()
                    value = td.get_text().strip()

                    # Map the fields to our expected format
                    if key == 'id':
                        scan_data['scan_id'] = int(value)
                    elif key == 'method':
                        scan_data['scan_type'] = value
                    elif key == 'label':
                        # Extract component and version from label like "rubygem-smart_proxy_openscap-0.12.1-1.el9sat"
                        scan_data['component'] = value
                        # Try to extract version from the label
                        version_match = re.search(r'-(\d+\.\d+[\.\d]*)', value)
                        if version_match:
                            scan_data['version'] = version_match.group(1)
                    elif key == 'state':
                        scan_data['state'] = value
                    elif key == 'owner':
                        scan_data['owner'] = value
                    elif key == 'args':
                        # Store raw args for additional info
                        scan_data['args'] = value
                    elif key == 'created':
                        scan_data['created'] = value
                    elif key == 'started':
                        scan_data['started'] = value
                    elif key == 'finished':
                        scan_data['finished'] = value
                    elif key == 'worker':
                        scan_data['worker'] = value
                    elif key == 'channel':
                        scan_data['channel'] = value
                    elif key == 'arch':
                        scan_data['arch'] = value

            # Set defaults if not found
            if 'component' not in scan_data:
                scan_data['component'] = 'Unknown'
            if 'version' not in scan_data:
                scan_data['version'] = 'Unknown'
            if 'state' not in scan_data:
                scan_data['state'] = 'Unknown'
            if 'owner' not in scan_data:
                scan_data['owner'] = 'Unknown'
            if 'scan_type' not in scan_data:
                scan_data['scan_type'] = 'Unknown'

            # Override scan_type with method if it was found
            if 'scan_type' in scan_data and scan_data['scan_type'] != 'Unknown':
                scan_data['type'] = scan_data['scan_type']

            return scan_data

        except Exception as e:
            logger.error(f"Error parsing HTML for scan {scan_id}: {e}")
            return None

    def get_scan_info(self, scan_id: int) -> Optional[Dict[str, Any]]:
        """Fetch information about a specific scan from OpenScanHub."""
        try:
            # Using the HTTP API instead of XMLRPC for simplicity
            api_url = self.osh_url.replace('/osh/xmlrpc', '/osh/task')
            url = f"{api_url}/{scan_id}"

            logger.debug(f"Fetching scan info from: {url}")
            response = requests.get(url, timeout=30, verify=self.verify_ssl)

            logger.debug(f"Response status: {response.status_code}")
            logger.debug(f"Response headers: {response.headers}")
            logger.debug(f"Response content (first 200 chars): {response.text[:200]}")

            if response.status_code == 200:
                if response.text.strip():
                    # First try JSON
                    try:
                        return response.json()
                    except json.JSONDecodeError:
                        # If JSON fails, try parsing HTML
                        logger.debug(f"JSON decode failed for scan {scan_id}, trying HTML parsing")
                        return self.parse_html_response(response.text, scan_id)
                else:
                    logger.warning(f"Empty response for scan {scan_id}")
                    return None
            elif response.status_code == 404:
                logger.warning(f"Scan {scan_id} not found")
                return None
            else:
                logger.error(f"Failed to fetch scan {scan_id}: {response.status_code}")
                logger.error(f"Response content: {response.text}")
                return None

        except requests.exceptions.ConnectionError as e:
            logger.error(f"Connection error: Cannot reach OpenScanHub at {self.osh_url}")
            logger.error(f"Please check if the URL is correct and the service is running")
            logger.debug(f"Detailed error: {e}")
            return None
        except requests.exceptions.Timeout as e:
            logger.error(f"Timeout error: OpenScanHub at {self.osh_url} did not respond within 30 seconds")
            logger.error(f"The service might be slow or overloaded")
            logger.debug(f"Detailed error: {e}")
            return None
        except requests.exceptions.SSLError as e:
            logger.error(f"SSL error: Certificate verification failed for {self.osh_url}")
            logger.error(f"This might be due to self-signed certificates")
            logger.debug(f"Detailed error: {e}")
            return None
        except requests.RequestException as e:
            logger.error(f"Network error fetching scan {scan_id} from {self.osh_url}: {e}")
            return None

    def get_scan_list(self, start_id: int, limit: int = 10) -> List[Dict[str, Any]]:
        """Fetch a list of scans starting from start_id."""
        scans = []

        for scan_id in range(start_id, start_id + limit):
            scan_info = self.get_scan_info(scan_id)
            if scan_info:
                scans.append(scan_info)

        return scans

    def get_latest_scan_id(self) -> Optional[int]:
        """Try to determine the latest scan ID by checking recent scans."""
        try:
            # Start from a reasonable recent scan ID and work backwards
            for scan_id in range(300000, 299000, -1):  # Check last 1000 scans
                scan_info = self.get_scan_info(scan_id)
                if scan_info:
                    return scan_id
            return None
        except Exception as e:
            logger.error(f"Error finding latest scan ID: {e}")
            return None