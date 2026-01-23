# Polymarket BTC 15m Backtest Pipeline

Cloud-native, production-grade pipeline for capturing, replaying, and backtesting Polymarket BTC 15-minute markets to test the hypothesis: *"Pre-market monitoring improves fills, reduces adverse selection, and enhances PnL."*

## Overview

This system implements a **three-layer evidence architecture**:

- **Layer A**: Order Book depth (L2 snapshots)
- **Layer B**: Public trade fills (print tape)
- **Layer C**: Wallet trade tracking (when available)

### Key Features

- **Cloud-Native**: Containerized microservices, horizontal scaling, managed infrastructure
- **Event-Driven**: Async message passing via NATS JetStream
- **Resilient**: Auto-recovery, circuit breakers, backpressure handling
- **Observable**: Structured logging, Prometheus metrics, distributed tracing
- **Cost-Optimized**: Tiered storage, compression, efficient resource allocation

## Architecture

```
Discovery → Book Capture → Stream Joiner → Replay Engine → KPI Calculator
              ↓               ↓               ↓               ↓
          Prints Capture   (NATS)        Backtest         Reports
              ↓
          Wallet Tracker
```

See [docs/PLAN_BTC15M_BACKTEST_CLOUD.md](docs/PLAN_BTC15M_BACKTEST_CLOUD.md) for detailed architecture.

## Quick Start

### Prerequisites

- Python 3.11+
- Docker & Docker Compose
- Kubernetes cluster (for production)
- Polymarket API key

### Local Development

1. **Clone and setup**:
```bash
git clone <repo-url>
cd pm_btc15m_backtest

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

2. **Configure environment**:
```bash
cp .env.example .env
# Edit .env and add your POLYMARKET_API_KEY
```

3. **Start infrastructure**:
```bash
docker-compose up -d redis nats postgres influxdb
```

4. **Run a service** (example: discovery):
```bash
python -m src.discovery.main_discovery
```

### Docker Compose (Full Stack)

Start all services locally:

```bash
# Start infrastructure + capture services
docker-compose up -d

# View logs
docker-compose logs -f book-capture

# Run batch jobs
docker-compose --profile batch run joiner
docker-compose --profile batch run replay
docker-compose --profile batch run kpi
```

## Deployment

### Kubernetes (Production)

1. **Build and push images**:
```bash
# Build all images
./scripts/build-images.sh

# Or build individually
docker build -f docker/Dockerfile.discovery -t <registry>/discovery:v1.0.0 .
docker push <registry>/discovery:v1.0.0
```

2. **Configure secrets**:
```bash
# Create namespace
kubectl apply -f k8s/base/namespace.yaml

# Edit and apply secrets
kubectl apply -f k8s/base/secret.yaml
```

3. **Deploy using Kustomize**:
```bash
# Development
kubectl apply -k k8s/overlays/dev

# Production
kubectl apply -k k8s/overlays/production
```

4. **Verify deployment**:
```bash
kubectl get pods -n btc15m-backtest
kubectl logs -f deployment/discovery -n btc15m-backtest
```

## Project Structure

```
pm_btc15m_backtest/
├── src/
│   ├── core/              # Shared utilities
│   ├── discovery/         # Market discovery & registry
│   ├── layer_a_book/      # Order book capture
│   ├── layer_b_prints/    # Trade prints capture
│   ├── layer_c_wallet/    # Wallet tracking
│   ├── joiner/            # Stream joiner
│   ├── replay/            # Backtest engine
│   ├── kpi/               # KPI calculation
│   └── orchestration/     # Orchestrator
├── config/
│   └── config.yaml        # Main configuration
├── docker/
│   ├── Dockerfile.*       # Service Dockerfiles
│   └── docker-compose.yml # Local development
├── k8s/
│   ├── base/              # Base K8s manifests
│   └── overlays/          # Environment overlays
├── monitoring/
│   ├── prometheus.yml     # Prometheus config
│   ├── alerts/            # Alert rules
│   └── grafana/           # Dashboards
├── data/                  # Local data storage
├── tests/                 # Unit & integration tests
├── scripts/               # Utility scripts
├── requirements.txt       # Python dependencies
├── pyproject.toml         # Project metadata
└── README.md
```

## Data Schemas

All data uses JSONL format with common fields:

```json
{
  "ts_ms": 1704067200000,
  "market_id": "0x1234...",
  "stream": "book|prints|wallet|events",
  "seq": 12345
}
```

See [docs/PLAN_BTC15M_BACKTEST_CLOUD.md#2-data-schemas](docs/PLAN_BTC15M_BACKTEST_CLOUD.md#2-data-schemas) for full schemas.

## Configuration

Main config: `config/config.yaml`

Key settings:
- `discovery.watch_ahead`: Number of future markets to monitor (default: 3)
- `book_capture.throttle_ms`: Book snapshot frequency (default: 200ms)
- `phases.pre_window_min`: Pre-market monitoring window (default: 20 min)
- `replay.scenarios`: List of backtest scenarios

## Monitoring

Access dashboards:

- **Grafana**: http://localhost:3000 (admin/admin)
- **Prometheus**: http://localhost:9090
- **NATS Monitoring**: http://localhost:8222

Key metrics:
- `up{job="book-capture"}`: Service health
- `ws_latency_ms`: WebSocket latency (p95, p99)
- `data_quality_score`: Overall data quality (0-1)
- `book_gap_seconds`: Data gaps detected

## Running Backtests

1. **Ensure data is captured** (run capture services for at least 24 hours)

2. **Run daily joiner**:
```bash
kubectl create job --from=cronjob/daily-joiner manual-join-$(date +%s) -n btc15m-backtest
```

3. **Run replay** for specific scenarios:
```bash
python -m src.replay.main_replay \
  --date 2024-01-15 \
  --scenarios S0_baseline,S1_pre_active,S3_warm_start \
  --output ./data/reports/
```

4. **View reports**:
```bash
# JSON report
cat data/reports/2024-01-15/report.json

# HTML dashboard
open data/reports/2024-01-15/report.html
```

## Scenarios

Four backtest scenarios:

| Scenario | Description | Phases | Ranks |
|----------|-------------|--------|-------|
| **S0_baseline** | Trade only active market | active | 0 |
| **S1_pre_active** | Trade from pre-market | pre, active | 0 |
| **S2_observe_next3** | Observe 3 future markets | active | 0 (observe 1-3) |
| **S3_warm_start** | Small pre, full active | pre, active | 0, 1 (pre), 0 (active) |

## Development

### Running Tests

```bash
# All tests
pytest

# With coverage
pytest --cov=src --cov-report=html

# Specific module
pytest tests/test_discovery.py -v
```

### Code Quality

```bash
# Format code
black src/ tests/
isort src/ tests/

# Lint
flake8 src/ tests/
mypy src/

# Run all checks
./scripts/check-code.sh
```

## Operations

### Health Checks

Each service exposes:
- `GET /health`: Health status
- `GET /metrics`: Prometheus metrics

### Logs

Structured JSON logs to stdout:

```bash
# View service logs
kubectl logs -f deployment/book-capture -n btc15m-backtest

# Filter by level
kubectl logs deployment/book-capture -n btc15m-backtest | jq 'select(.level=="ERROR")'
```

### Alerts

Configured alerts:
- `CaptureServiceDown`: Service unhealthy >1 min
- `DataGapDetected`: Gap >30s in book snapshots
- `HighLatency`: p95 latency >500ms
- `LowDataQuality`: Quality score <0.90

See `monitoring/alerts/` for full list.

## Troubleshooting

### Service won't start

```bash
# Check logs
kubectl logs deployment/book-capture -n btc15m-backtest --tail=100

# Check events
kubectl get events -n btc15m-backtest --sort-by='.lastTimestamp'

# Describe pod
kubectl describe pod <pod-name> -n btc15m-backtest
```

### Data gaps detected

1. Check WebSocket connection:
```bash
kubectl logs deployment/book-capture | grep "ws_reconnect"
```

2. Verify market is active:
```bash
# Check Redis
redis-cli -h redis.btc15m-backtest.svc.cluster.local
> HGETALL btc15m:markets:active
```

3. Review latency metrics in Grafana

### Low data quality

1. Check joiner logs:
```bash
kubectl logs job/daily-joiner -n btc15m-backtest
```

2. Review `data_quality.json`:
```bash
cat data/processed/YYYY-MM-DD/data_quality.json
```

3. Backfill missing data if gap <1 hour

## Cost Estimation

Approximate monthly costs (AWS us-east-1):

| Service | Cost |
|---------|------|
| EKS Compute (3 nodes) | $300 |
| S3 Storage (1.5TB) | $75 |
| RDS PostgreSQL | $50 |
| InfluxDB Cloud | $100 |
| NATS (self-hosted) | $0 |
| Monitoring | $50 |
| **Total** | **~$575/month** |

## Roadmap

- [ ] Add support for other market types (binary, categorical)
- [ ] Implement live trading mode (paper trading)
- [ ] ML-based adverse selection prediction
- [ ] Real-time strategy optimization
- [ ] Multi-exchange support

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Make changes and add tests
4. Run quality checks: `./scripts/check-code.sh`
5. Commit: `git commit -m "feat: add my feature"`
6. Push: `git push origin feature/my-feature`
7. Create Pull Request

## License

MIT License - see [LICENSE](LICENSE) file

## Support

- **Documentation**: [docs/](docs/)
- **Issues**: [GitHub Issues](https://github.com/your-org/polymarket-btc15m-backtest/issues)
- **Discussions**: [GitHub Discussions](https://github.com/your-org/polymarket-btc15m-backtest/discussions)
- **Contact**: quant@example.com

---

**Built by the Quant Team** | [Documentation](docs/) | [Architecture](docs/PLAN_BTC15M_BACKTEST_CLOUD.md)
