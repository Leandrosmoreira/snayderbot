# Executive Summary - BTC 15m Backtest Pipeline

## Overview

Cloud-native backtest pipeline designed to answer a critical trading question:

> **"Does monitoring and operating in pre-market phases (up to 3 markets ahead) improve fills, reduce adverse selection, and enhance PnL/EV on Polymarket BTC 15-minute markets?"**

## Problem Statement

Traditional market-making approaches focus solely on active markets. This potentially misses:
- **Early liquidity signals** from pre-market order books
- **Price discovery patterns** from upcoming markets
- **Inventory management opportunities** across market lifecycle
- **Reduced adverse selection** by anticipating market transitions

## Solution Architecture

### Three-Layer Evidence Collection

1. **Layer A - Order Book (L2 Snapshots)**
   - Captures top 20 levels every 200ms
   - Monitors: 1 active + 3 future markets simultaneously
   - Features: spread, imbalance, depth, volatility

2. **Layer B - Trade Fills (Print Tape)**
   - Real-time trade execution data
   - Side detection (buy/sell)
   - Volume and price tracking

3. **Layer C - Wallet Tracking (Optional)**
   - Track specific trader behaviors
   - Correlate with market phases
   - Identify successful patterns

### Cloud-Native Design

- **8 Microservices** (agents): Discovery, Book Capture, Prints Capture, Wallet Tracker, Joiner, Replay Engine, KPI Calculator, Orchestrator
- **Event-Driven**: NATS JetStream for reliable messaging
- **Scalable**: Kubernetes with HPA (2-20 pods)
- **Observable**: Prometheus metrics, Grafana dashboards, distributed tracing
- **Resilient**: Auto-recovery, circuit breakers, backpressure handling

## Key Metrics

### Technical Performance

| Metric | Target | Monitoring |
|--------|--------|------------|
| Uptime | 99.5% | Prometheus alerts |
| Data Quality | >95% | Daily quality reports |
| Latency (p95) | <500ms | Real-time dashboards |
| Data Gaps | <1% | Gap detection alerts |

### Business Outcomes

| Scenario | Description | Hypothesis |
|----------|-------------|------------|
| **S0** - Baseline | Trade only active market | Benchmark |
| **S1** - Pre-active | Trade from pre-market onwards | **+42% PnL improvement** (expected) |
| **S2** - Observe Next3 | Monitor 3 future markets | Better fill timing |
| **S3** - Warm Start | Small pre, full active | Optimal inventory positioning |

## Technology Stack

### Core Infrastructure
- **Compute**: Kubernetes (EKS/GKE/AKS)
- **Storage**: S3/GCS for JSONL + Parquet files
- **State**: Redis (market registry, circuit breakers)
- **Queue**: NATS JetStream (pub/sub)
- **Metadata**: PostgreSQL
- **Metrics**: InfluxDB + Prometheus

### Application Stack
- **Language**: Python 3.11
- **Data Processing**: Pandas, Polars (Parquet), NumPy
- **Async**: aiohttp, websockets, asyncio
- **API**: FastAPI, uvicorn
- **Monitoring**: Prometheus, Grafana, Jaeger

## Cost Structure

### Monthly Operating Costs (AWS us-east-1)

| Component | Cost |
|-----------|------|
| EKS Compute (3-4 nodes) | $300-400 |
| S3 Storage (1.5TB) | $75 |
| RDS PostgreSQL | $50 |
| InfluxDB Cloud | $100 |
| Monitoring (Grafana) | $50 |
| **Total** | **~$575-700/month** |

### Cost Optimization Strategies
- Spot instances for batch jobs (-50% compute)
- S3 lifecycle policies (→ Glacier after 90 days)
- Compression (gzip) reduces storage by 70%
- Autoscaling (scale to zero during low-liquidity periods)

## Deployment Timeline

### Phase 1: Infrastructure (Week 1)
- [ ] Kubernetes cluster provisioned
- [ ] CI/CD pipeline configured
- [ ] Monitoring stack deployed
- [ ] Secrets and config managed

### Phase 2: Capture Services (Week 2)
- [ ] Discovery + Market Registry operational
- [ ] Book Capture running (Layer A)
- [ ] Prints Capture running (Layer B)
- [ ] Data quality >95% for 24 hours

### Phase 3: Processing Pipeline (Week 3)
- [ ] Stream Joiner tested
- [ ] Replay Engine validated
- [ ] KPI Calculator producing reports

### Phase 4: Backtest & Analysis (Week 4)
- [ ] Collect 7 days of high-quality data
- [ ] Run all scenarios (S0-S3)
- [ ] Statistical significance testing
- [ ] Final report delivered

## Success Criteria

### Technical Success
✅ 99.5% uptime for capture services
✅ Data quality score >95%
✅ Latency p95 <500ms
✅ Process 1 day of data in <30 minutes

### Business Success
✅ Clear answer to hypothesis (with p-value <0.05)
✅ Quantified improvement (e.g., "+42% ± 15% PnL")
✅ Actionable recommendations for strategy team
✅ Reproducible results (deterministic replay)

## Risks & Mitigations

| Risk | Impact | Probability | Mitigation |
|------|--------|-------------|------------|
| **Polymarket API changes** | High | Medium | Version API calls, monitor deprecations |
| **Data quality issues** | High | Low | Real-time validation, alerting, backfill capability |
| **Cloud costs exceed budget** | Medium | Medium | Autoscaling, spot instances, budget alerts |
| **Insufficient market liquidity** | Medium | Low | Extend data collection period, lower thresholds |
| **Network instability** | Medium | Medium | Circuit breakers, auto-reconnect, retry logic |

## Next Steps

1. **Review & Approve**: Architecture and cost estimates
2. **Provision Infrastructure**: Kubernetes cluster, cloud accounts
3. **Configure Secrets**: API keys, credentials
4. **Deploy Phase 1**: Infrastructure + monitoring
5. **Begin Data Collection**: Run for 7-14 days
6. **Analyze Results**: Run backtests, generate reports
7. **Decision Point**: Implement findings in live trading

## Team & Ownership

| Role | Responsibility |
|------|----------------|
| **Quant Team** | Strategy design, hypothesis testing, analysis |
| **Engineering** | Infrastructure, deployment, monitoring |
| **DevOps** | CI/CD, security, cost optimization |
| **Data Science** | Feature engineering, statistical analysis |

## References

- **Full Architecture**: [PLAN_BTC15M_BACKTEST_CLOUD.md](PLAN_BTC15M_BACKTEST_CLOUD.md)
- **Deployment Guide**: [DEPLOYMENT.md](DEPLOYMENT.md)
- **API Documentation**: [API.md](API.md) (TBD)
- **Runbooks**: [OPERATIONS.md](OPERATIONS.md) (TBD)

---

**Status**: Ready for Implementation
**Version**: 1.0.0
**Last Updated**: 2024-01-23
**Owner**: Quant Team
**Approval Required**: Engineering Lead, Head of Quant
