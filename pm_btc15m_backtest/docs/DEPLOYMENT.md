# Deployment Guide

This guide covers deploying the BTC 15m Backtest Pipeline to various environments.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Local Development](#local-development)
3. [Docker Compose](#docker-compose)
4. [Kubernetes Deployment](#kubernetes-deployment)
5. [Production Checklist](#production-checklist)
6. [Monitoring Setup](#monitoring-setup)
7. [Troubleshooting](#troubleshooting)

---

## Prerequisites

### Required Tools

- **Docker**: 20.10+
- **Docker Compose**: 2.0+
- **kubectl**: 1.25+
- **Kustomize**: 4.5+ (included in kubectl 1.14+)
- **Python**: 3.11+
- **Git**: 2.30+

### Required Access

- Polymarket API key
- Cloud provider account (AWS, GCP, or Azure)
- Container registry access (Docker Hub, GitHub Container Registry, or ECR)
- Kubernetes cluster (EKS, GKE, or AKS)

### Required Services

- **Redis**: For state management
- **NATS**: For message queue
- **PostgreSQL**: For metadata
- **InfluxDB**: For metrics (optional)
- **Object Storage**: S3, GCS, or compatible

---

## Local Development

### 1. Initial Setup

```bash
# Clone repository
git clone <repo-url>
cd pm_btc15m_backtest

# Run setup script
./scripts/setup-dev.sh

# Or manual setup:
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### 2. Configure Environment

Edit `.env`:

```bash
# Required
POLYMARKET_API_KEY=your-api-key-here

# Optional (defaults work for local)
REDIS_HOST=localhost
NATS_URL=nats://localhost:4222
POSTGRES_HOST=localhost
```

### 3. Start Infrastructure

```bash
# Start all infrastructure services
docker-compose up -d redis nats postgres influxdb

# Verify services are running
docker-compose ps

# View logs
docker-compose logs -f redis
```

### 4. Run a Service

```bash
# Activate virtual environment
source venv/bin/activate

# Run discovery service
python -m src.discovery.main_discovery

# Or run with uvicorn (if using FastAPI)
uvicorn src.discovery.main_discovery:app --reload
```

---

## Docker Compose

Full stack deployment for development/testing.

### 1. Build Images

```bash
# Build all images
./scripts/build-images.sh

# Or build specific service
docker build -f docker/Dockerfile.discovery -t btc15m/discovery:latest .
```

### 2. Start All Services

```bash
# Start infrastructure + capture services
docker-compose up -d

# View status
docker-compose ps

# View logs
docker-compose logs -f book-capture
```

### 3. Run Batch Jobs

```bash
# Run joiner (process yesterday's data)
docker-compose --profile batch run joiner

# Run replay
docker-compose --profile batch run replay --date 2024-01-15

# Run KPI calculation
docker-compose --profile batch run kpi --date 2024-01-15
```

### 4. Stop Services

```bash
# Stop all services
docker-compose down

# Stop and remove volumes
docker-compose down -v
```

---

## Kubernetes Deployment

### 1. Prepare Cluster

```bash
# Create namespace
kubectl create namespace btc15m-backtest

# Or apply from manifest
kubectl apply -f k8s/base/namespace.yaml
```

### 2. Configure Secrets

```bash
# Create secrets from file
kubectl create secret generic btc15m-secrets \
  --from-literal=polymarket-api-key=YOUR_API_KEY \
  --from-literal=redis-password=YOUR_REDIS_PASSWORD \
  --from-literal=postgres-password=YOUR_POSTGRES_PASSWORD \
  --from-literal=influxdb-token=YOUR_INFLUXDB_TOKEN \
  --from-literal=aws-access-key-id=YOUR_AWS_KEY \
  --from-literal=aws-secret-access-key=YOUR_AWS_SECRET \
  -n btc15m-backtest

# Or apply from manifest (edit first!)
kubectl apply -f k8s/base/secret.yaml
```

### 3. Build and Push Images

```bash
# Set registry
export DOCKER_REGISTRY=ghcr.io/your-org
export VERSION=v1.0.0

# Build all images
./scripts/build-images.sh

# Push to registry
./scripts/push-images.sh
```

### 4. Deploy Services

```bash
# Deploy to development
kubectl apply -k k8s/overlays/dev

# Deploy to staging
kubectl apply -k k8s/overlays/staging

# Deploy to production
kubectl apply -k k8s/overlays/production

# Or use script
./scripts/deploy-k8s.sh production
```

### 5. Verify Deployment

```bash
# Check pod status
kubectl get pods -n btc15m-backtest

# Check deployments
kubectl get deployments -n btc15m-backtest

# View logs
kubectl logs -f deployment/discovery -n btc15m-backtest

# Check health
kubectl exec -it deployment/discovery -n btc15m-backtest -- curl localhost:8080/health
```

### 6. Expose Services (Optional)

```bash
# Create Ingress for Grafana
kubectl apply -f - <<EOF
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: grafana-ingress
  namespace: btc15m-backtest
spec:
  rules:
  - host: grafana.yourdomain.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: grafana
            port:
              number: 3000
EOF
```

---

## Production Checklist

### Before Deployment

- [ ] Environment variables configured
- [ ] Secrets created and stored securely
- [ ] Images built and pushed to registry
- [ ] Resource limits set appropriately
- [ ] Monitoring stack configured
- [ ] Alerting rules configured
- [ ] Backup strategy in place
- [ ] Disaster recovery plan documented

### Security

- [ ] API keys rotated and stored in secret manager
- [ ] Network policies configured
- [ ] RBAC roles defined
- [ ] Pod security policies applied
- [ ] Container images scanned for vulnerabilities
- [ ] TLS enabled for external endpoints
- [ ] Audit logging enabled

### Performance

- [ ] Resource requests/limits tuned
- [ ] HPA configured for autoscaling
- [ ] PDB (PodDisruptionBudget) configured
- [ ] Persistent volumes sized appropriately
- [ ] Network bandwidth sufficient

### Monitoring

- [ ] Prometheus scraping all services
- [ ] Grafana dashboards imported
- [ ] Alerts configured in Alertmanager
- [ ] Log aggregation configured (Loki/ELK)
- [ ] Distributed tracing enabled (Jaeger)
- [ ] Uptime monitoring configured (external)

### Operations

- [ ] Runbooks documented
- [ ] On-call rotation configured
- [ ] Incident response procedures defined
- [ ] Change management process in place
- [ ] Backup/restore tested
- [ ] Load testing performed

---

## Monitoring Setup

### Prometheus

Deploy Prometheus using Helm:

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm install prometheus prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace \
  --set prometheus.prometheusSpec.serviceMonitorSelectorNilUsesHelmValues=false \
  --values monitoring/prometheus-values.yaml
```

### Grafana

Grafana is included with kube-prometheus-stack. Access it:

```bash
# Get admin password
kubectl get secret --namespace monitoring prometheus-grafana -o jsonpath="{.data.admin-password}" | base64 --decode

# Port forward
kubectl port-forward -n monitoring svc/prometheus-grafana 3000:80

# Open browser to http://localhost:3000
```

Import dashboards from `monitoring/grafana/dashboards/`.

### Alerts

Configure Alertmanager:

```bash
# Create config
kubectl create configmap alertmanager-config \
  --from-file=monitoring/alerts/ \
  -n monitoring

# Reload Alertmanager
kubectl exec -it -n monitoring alertmanager-prometheus-kube-prometheus-alertmanager-0 -- \
  killall -HUP alertmanager
```

---

## Troubleshooting

### Pods Not Starting

```bash
# Check pod events
kubectl describe pod <pod-name> -n btc15m-backtest

# Common issues:
# - ImagePullBackOff: Image not found or credentials invalid
# - CrashLoopBackOff: Application crashing, check logs
# - Pending: Insufficient resources, check node capacity
```

### Service Unavailable

```bash
# Check service endpoints
kubectl get endpoints -n btc15m-backtest

# Check service selector
kubectl get svc discovery -n btc15m-backtest -o yaml | grep selector

# Verify pods have matching labels
kubectl get pods -n btc15m-backtest --show-labels
```

### High Latency

```bash
# Check metrics in Grafana
# Look for:
# - High CPU/memory usage
# - Network saturation
# - Disk I/O bottlenecks

# Scale up if needed
kubectl scale deployment/book-capture --replicas=6 -n btc15m-backtest
```

### Data Quality Issues

```bash
# Check joiner logs
kubectl logs -n btc15m-backtest job/daily-joiner-<timestamp>

# Review data quality report
# Download from S3 or check logs for inline report

# Common causes:
# - Network instability → Check latency metrics
# - Clock skew → Verify NTP sync
# - Missing data → Check capture service uptime
```

### Database Connection Errors

```bash
# Test PostgreSQL connection
kubectl run -it --rm psql --image=postgres:15 --restart=Never -- \
  psql -h postgresql.btc15m-backtest.svc.cluster.local -U btc15m -d btc15m_metadata

# Test Redis connection
kubectl run -it --rm redis-cli --image=redis:7 --restart=Never -- \
  redis-cli -h redis.btc15m-backtest.svc.cluster.local ping
```

---

## Rollback Procedure

If deployment fails:

```bash
# Rollback deployment
kubectl rollout undo deployment/book-capture -n btc15m-backtest

# Rollback to specific revision
kubectl rollout history deployment/book-capture -n btc15m-backtest
kubectl rollout undo deployment/book-capture --to-revision=2 -n btc15m-backtest

# Verify rollback
kubectl rollout status deployment/book-capture -n btc15m-backtest
```

---

## Scaling

### Manual Scaling

```bash
# Scale deployment
kubectl scale deployment/book-capture --replicas=10 -n btc15m-backtest

# Verify scaling
kubectl get pods -n btc15m-backtest -l app=book-capture
```

### Autoscaling

HPA is configured in `k8s/base/deployment-book-capture.yaml`.

Modify thresholds:

```bash
kubectl edit hpa book-capture-hpa -n btc15m-backtest
```

---

## Backup and Restore

### Backup Data

```bash
# Backup PostgreSQL
kubectl exec -it postgresql-0 -n btc15m-backtest -- \
  pg_dump -U btc15m btc15m_metadata > backup.sql

# Backup Redis
kubectl exec -it redis-0 -n btc15m-backtest -- \
  redis-cli --rdb /tmp/dump.rdb

# Backup S3 data
aws s3 sync s3://btc15m-backtest-raw s3://btc15m-backtest-backup
```

### Restore Data

```bash
# Restore PostgreSQL
kubectl exec -i postgresql-0 -n btc15m-backtest -- \
  psql -U btc15m btc15m_metadata < backup.sql

# Restore Redis
kubectl cp dump.rdb redis-0:/data/dump.rdb -n btc15m-backtest
kubectl exec -it redis-0 -n btc15m-backtest -- redis-cli shutdown nosave
# Wait for Redis to restart and load dump.rdb
```

---

## Cost Optimization

### Spot Instances

Use spot instances for batch jobs:

```yaml
# k8s/overlays/production/batch-spot.yaml
nodeSelector:
  workload-type: batch
  instance-type: spot
tolerations:
- key: "spot"
  operator: "Equal"
  value: "true"
  effect: "NoSchedule"
```

### Storage Tiering

Configure S3 lifecycle policies:

```bash
aws s3api put-bucket-lifecycle-configuration \
  --bucket btc15m-backtest-raw \
  --lifecycle-configuration file://s3-lifecycle.json
```

`s3-lifecycle.json`:
```json
{
  "Rules": [
    {
      "Id": "Archive old data",
      "Status": "Enabled",
      "Transitions": [
        {
          "Days": 30,
          "StorageClass": "STANDARD_IA"
        },
        {
          "Days": 90,
          "StorageClass": "GLACIER"
        }
      ]
    }
  ]
}
```

---

## Next Steps

- Review [OPERATIONS.md](OPERATIONS.md) for day-to-day operations
- Set up alerting and on-call rotation
- Configure automated backups
- Perform load testing
- Document runbooks for common scenarios
