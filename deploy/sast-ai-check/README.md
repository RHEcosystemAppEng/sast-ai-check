# SAST AI Check Helm Chart

This Helm chart deploys the SAST AI Check - OpenScanHub Scan Event Watcher with Web UI to Kubernetes.

## Prerequisites

- Kubernetes 1.19+
- Helm 3.x
- Container image available in a registry

## Installation

### Quick Start

```bash
# Install with default values
helm install sast-ai-check ./deploy/sast-ai-check

# Install with custom values
helm install sast-ai-check ./deploy/sast-ai-check -f custom-values.yaml
```

### Configuration

The following table lists the configurable parameters and their default values:

| Parameter | Description | Default |
|-----------|-------------|---------|
| `image.repository` | Container image repository | `sast-ai-check` |
| `image.tag` | Container image tag | `latest` |
| `image.pullPolicy` | Image pull policy | `IfNotPresent` |
| `config.oshHubUrl` | OpenScanHub URL | `https://cov01.lab.eng.brq2.redhat.com/osh/xmlrpc` |
| `config.batchSize` | Number of scans to process per batch | `10` |
| `config.minimumScanId` | Minimum scan ID to process | `0` |
| `config.pollInterval` | Polling interval in seconds | `60` |
| `config.logLevel` | Logging level | `INFO` |
| `service.type` | Kubernetes service type | `ClusterIP` |
| `service.port` | Service port for web UI | `8000` |
| `persistence.enabled` | Enable persistent storage | `true` |
| `persistence.size` | Size of the persistent volume | `1Gi` |
| `resources.limits.cpu` | CPU limit | `500m` |
| `resources.limits.memory` | Memory limit | `512Mi` |
| `resources.requests.cpu` | CPU request | `100m` |
| `resources.requests.memory` | Memory request | `128Mi` |

### Example Configuration

```yaml
# custom-values.yaml
image:
  repository: your-registry/sast-ai-check
  tag: v1.0.0

config:
  oshHubUrl: "https://your-openscanhub.com/osh/xmlrpc"
  batchSize: 20
  pollInterval: 30

service:
  type: LoadBalancer  # To expose the web UI externally

resources:
  limits:
    memory: 1Gi
  requests:
    memory: 256Mi

persistence:
  size: 2Gi
```

## Features

### Web UI
The application includes a web dashboard accessible at `http://<service-ip>:8000` that provides:

- Real-time scan progress statistics
- Paginated list of recent scans with their status
- Detailed scan information view
- Auto-refreshing statistics (every 30 seconds)

### Scan Monitoring
The background process continuously monitors OpenScanHub for new scan events and stores them in a local SQLite database.

## Accessing the Web UI

### Using kubectl port-forward (Development)
```bash
kubectl port-forward service/sast-ai-check 8080:8000
# Access at http://localhost:8080
```

### Using LoadBalancer (Production)
```yaml
# In your values file
service:
  type: LoadBalancer
```

### Using Ingress
```yaml
# Example ingress configuration (not included in chart)
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: sast-ai-check-ingress
spec:
  rules:
  - host: sast-ai-check.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: sast-ai-check
            port:
              number: 8000
```

## Upgrading

```bash
helm upgrade sast-ai-check ./deploy/sast-ai-check -f custom-values.yaml
```

## Uninstalling

```bash
helm uninstall sast-ai-check
```

## Monitoring

### Check Deployment Status
```bash
kubectl get pods -l app.kubernetes.io/name=sast-ai-check
```

### View Logs
```bash
kubectl logs -l app.kubernetes.io/name=sast-ai-check -f
```

### Access Web UI
```bash
kubectl port-forward service/sast-ai-check 8080:8000
# Open http://localhost:8080 in your browser
```

### Execute Commands
```bash
kubectl exec -it deployment/sast-ai-check -- python manage.py watch_scan_events --scan-id 995187
```

## Security

The chart includes the following security features:

- Non-root user (UID 1000)
- Read-only root filesystem capability
- Security context with dropped capabilities
- Service account with minimal permissions

## Persistence

By default, the chart creates a PersistentVolumeClaim for the SQLite database. If you prefer to use an external database or don't need persistence, you can disable it:

```yaml
persistence:
  enabled: false
```

## Troubleshooting

### Pod Crashes
Check the logs for connectivity issues:
```bash
kubectl logs deployment/sast-ai-check
```

### Configuration Issues
Verify the ConfigMap:
```bash
kubectl get configmap sast-ai-check-config -o yaml
```

### Storage Issues
Check PVC status:
```bash
kubectl get pvc sast-ai-check-data
kubectl describe pvc sast-ai-check-data
```

### Web UI Not Accessible
1. Verify the service is running:
   ```bash
   kubectl get service sast-ai-check
   ```

2. Check if the pod is ready:
   ```bash
   kubectl get pods -l app.kubernetes.io/name=sast-ai-check
   ```

3. Port-forward to test locally:
   ```bash
   kubectl port-forward service/sast-ai-check 8080:8000
   ```