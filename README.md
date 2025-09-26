# OpenScanHub Scan Event Listener

A simple Django project to listen to OpenScanHub scan events and print scan information to the terminal. This project was inspired by the scan-results-collector project.

## Features

- Fetches scan events from OpenScanHub
- Prints scan ID and scan information to the terminal
- Stores scan events in a SQLite database
- Supports single scan processing, batch processing, and continuous monitoring
- Configurable polling intervals and batch sizes

## Project Structure

```
sast-ai-check/
├── sast_ai_check/          # Django project settings
├── scanevent_listener/     # Main application
│   ├── management/
│   │   └── commands/
│   │       └── watch_scan_events.py  # Management command
│   ├── models.py           # Database models
│   └── openscanhub_client.py  # OpenScanHub API client
├── deploy/                 # Kubernetes deployment
│   └── sast-ai-check/      # Helm chart
├── Dockerfile              # Container image
├── demo_with_mock_data.py  # Demo script with mock data
├── test_scan_listener.py   # Test script
└── README.md
```

## Installation

### Option 1: Kubernetes with Helm (Recommended)

1. **Clone the repository:**
```bash
git clone <repository-url>
cd sast-ai-check
```

2. **Build and push container image:**
```bash
docker build -t your-registry/sast-ai-check:latest .
docker push your-registry/sast-ai-check:latest
```

3. **Deploy with Helm:**
```bash
helm install sast-ai-check ./deploy/sast-ai-check --set image.repository=your-registry/sast-ai-check
```

4. **Monitor deployment:**
```bash
kubectl logs -l app.kubernetes.io/name=sast-ai-check -f
```

### Option 2: Docker (Standalone)

1. **Build image:**
```bash
docker build -t sast-ai-check .
```

2. **Run with default settings:**
```bash
docker run --rm sast-ai-check
```

3. **Run with custom settings:**
```bash
docker run --rm -e OSH_HUB_URL=https://your-osh.com/osh/xmlrpc -e BATCH_SIZE=20 sast-ai-check
```

4. **Run single scan:**
```bash
docker run --rm sast-ai-check python manage.py watch_scan_events --scan-id 995187
```

### Option 3: Local Installation

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```

2. **Configure environment:**
```bash
cp .env.example .env
# Edit .env with your settings
```

3. **Run database migrations:**
```bash
python3 manage.py migrate
```

## Usage

### Management Command Options

The main functionality is provided through the `watch_scan_events` management command:

```bash
python3 manage.py watch_scan_events --help
```

### Example Commands

1. **Run continuously (default behavior):**
```bash
python3 manage.py watch_scan_events
```

2. **Run continuously with custom poll interval:**
```bash
python3 manage.py watch_scan_events --poll-interval 30
```

3. **Process a specific scan ID:**
```bash
python3 manage.py watch_scan_events --scan-id 250001
```

4. **Process a single batch and exit:**
```bash
python3 manage.py watch_scan_events --once --start-from 250000 --batch-size 5
```

### Output Format

When a scan event is processed, it prints information like this:

```
=== SCAN EVENT ===
Scan ID: 250001
Component: openssl
Version: 3.0.8
State: PASSED
Owner: developer@redhat.com
Type: static-analysis
Raw Data: {...}
==================
```

## Configuration

### Environment Variables (.env file)

The project uses a `.env` file for configuration. Copy the example file and customize it:

```bash
cp .env.example .env
```

Available environment variables:

- `OSH_HUB_URL`: OpenScanHub URL (default: https://cov01.lab.eng.brq2.redhat.com/osh/xmlrpc)
- `BATCH_SIZE`: Number of scans to process per batch (default: 10)
- `MINIMUM_SCAN_ID`: Minimum scan ID to process (default: 0)
- `DEBUG`: Django debug mode (default: True)
- `SECRET_KEY`: Django secret key (not critical for this CLI-only project)
- `LOG_LEVEL`: Logging level (DEBUG, INFO, WARNING, ERROR)

### Example .env file

```bash
# OpenScanHub Configuration
OSH_HUB_URL=https://your-openscanhub-instance.com/osh/xmlrpc
BATCH_SIZE=20
MINIMUM_SCAN_ID=250000

# Django Configuration
DEBUG=True
SECRET_KEY=sast-ai-check-not-used-for-web-features
LOG_LEVEL=INFO
```

You can also still use environment variables the traditional way if preferred.

## Kubernetes Deployment

### Prerequisites

- Kubernetes cluster
- Helm 3.x installed
- Container image available in a registry

### Deploy with Helm

1. **Build and push container image:**
```bash
docker build -t your-registry/sast-ai-check:latest .
docker push your-registry/sast-ai-check:latest
```

2. **Configure values:**
```bash
# Edit deploy/sast-ai-check/values.yaml or create custom-values.yaml
cat > custom-values.yaml <<EOF
image:
  repository: your-registry/sast-ai-check
  tag: latest

config:
  oshHubUrl: "https://your-openscanhub.com/osh/xmlrpc"
  batchSize: 20
  pollInterval: 30

resources:
  limits:
    memory: 1Gi
  requests:
    memory: 256Mi

persistence:
  enabled: true
  size: 2Gi
EOF
```

3. **Deploy:**
```bash
helm install sast-ai-check ./deploy/sast-ai-check -f custom-values.yaml
```

4. **Monitor:**
```bash
# Check deployment status
kubectl get pods -l app.kubernetes.io/name=sast-ai-check

# View logs
kubectl logs -l app.kubernetes.io/name=sast-ai-check -f

# Check configuration
helm get values sast-ai-check
```

### Helm Commands

**Upgrade deployment:**
```bash
helm upgrade sast-ai-check ./deploy/sast-ai-check -f custom-values.yaml
```

**Uninstall:**
```bash
helm uninstall sast-ai-check
```

**Debug:**
```bash
# Dry run to see generated manifests
helm install sast-ai-check ./deploy/sast-ai-check --dry-run --debug

# Execute commands in pod
kubectl exec -it deployment/sast-ai-check -- python manage.py watch_scan_events --scan-id 995187
```

## Demo

Run the demo with mock data to see how the system works:

```bash
python3 demo_with_mock_data.py
```

This will create sample scan events and demonstrate the output format without requiring access to a real OpenScanHub instance.

## Database Models

### ScanEvent
Stores information about each scan:
- `scan_id`: Unique scan identifier
- `component`: Component being scanned
- `version`: Component version
- `state`: Scan state (PASSED, FAILED, IN_PROGRESS, etc.)
- `owner`: Scan owner
- `scan_type`: Type of scan performed
- `raw_data`: Complete scan data as JSON

### ScanProgress
Tracks the last processed scan ID for incremental processing.

## Development

The project follows Django best practices and is structured to be easily extensible. Key files:

- `openscanhub_client.py`: Handles communication with OpenScanHub API
- `listen_scan_events.py`: Main management command logic
- `models.py`: Database schema for storing scan events

## Inspiration

This project is based on the scan-results-collector project structure and uses similar patterns for OpenScanHub integration while providing a simplified version focused on displaying scan information rather than importing to DefectDojo.