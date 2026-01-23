# Polymarket BTC 15m Backtest Pipeline - Cloud-Native Architecture

> **Objective**: Build a production-grade, cloud-native pipeline for capturing, replaying, and backtesting market microstructure data to test the hypothesis: *"Pre-market monitoring (up to 3 markets ahead) improves fills, reduces adverse selection, and enhances PnL/EV on BTC 15m markets."*

## Executive Summary

### Three-Layer Evidence Architecture
- **Layer A**: Order Book depth (pre-market + active markets)
- **Layer B**: Public fills/prints (trade tape)
- **Layer C**: Wallet trades (when publicly available)

### Key Design Principles
- **Cloud-Native**: Containerized services, horizontal scalability, managed infrastructure
- **Event-Driven**: Async message passing between agents via message queue
- **Resilient**: Automatic recovery, circuit breakers, backpressure handling
- **Observable**: Structured logging, metrics, distributed tracing
- **Cost-Optimized**: Tiered storage, compression, efficient resource allocation

---

## 1. System Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                      Load Balancer / API Gateway                 │
└───────────────────────────────┬─────────────────────────────────┘
                                │
        ┌───────────────────────┴───────────────────────┐
        │                                               │
┌───────▼────────┐                              ┌──────▼──────┐
│  Discovery     │                              │   Replay    │
│  Orchestrator  │                              │   API       │
└───────┬────────┘                              └─────────────┘
        │
        │         ┌─────────────────────────────────┐
        └────────▶│      Message Queue (NATS)       │◀────────┐
                  └─────────────────┬───────────────┘         │
                                    │                         │
        ┌───────────────────────────┼─────────────┐          │
        │                           │             │          │
┌───────▼────────┐  ┌──────────────▼──┐  ┌───────▼──────┐   │
│  Layer A       │  │  Layer B        │  │  Layer C     │   │
│  Book Capture  │  │  Prints Capture │  │  Wallet Fetch│   │
└───────┬────────┘  └──────────┬──────┘  └───────┬──────┘   │
        │                      │                  │          │
        └──────────────────────┴──────────────────┴──────────┘
                                │
                  ┌─────────────▼────────────────┐
                  │   Stream Joiner & Processor  │
                  └─────────────┬────────────────┘
                                │
        ┌───────────────────────┼─────────────────────┐
        │                       │                     │
┌───────▼────────┐  ┌──────────▼──────┐  ┌──────────▼──────┐
│  Object Store  │  │  TimeSeries DB  │  │  PostgreSQL     │
│  (S3/GCS)      │  │  (InfluxDB)     │  │  (Metadata)     │
│  - JSONL       │  │  - Metrics      │  │  - Markets      │
│  - Parquet     │  │  - Book ticks   │  │  - Events       │
└────────────────┘  └─────────────────┘  └─────────────────┘
```

---

## 2. Data Schemas (JSONL + Parquet)

### 2.1 Common Fields (All Records)
```json
{
  "ts_ms": 1704067200000,
  "market_id": "0x1234...",
  "stream": "book|prints|wallet|events",
  "seq": 12345,
  "capture_ts_ms": 1704067200001,
  "agent_id": "book-capture-01",
  "version": "1.0.0"
}
```

### 2.2 markets.jsonl
```json
{
  "ts_ms": 1704067200000,
  "market_id": "0x1234...",
  "event_start_ms": 1704067800000,
  "event_end_ms": 1704068700000,
  "status": "active|closed|resolved",
  "token_yes": "0xabc...",
  "token_no": "0xdef...",
  "phase": "pre|active|winddown|closed",
  "rank": 0,
  "question": "Will BTC close above $X at TIME?",
  "clob_enabled": true
}
```

### 2.3 book.jsonl
```json
{
  "ts_ms": 1704067200000,
  "market_id": "0x1234...",
  "bids": [[0.52, 100], [0.51, 250]],
  "asks": [[0.53, 150], [0.54, 300]],
  "mid": 0.525,
  "spread_bps": 190,
  "imbalance_top5": 0.15,
  "depth_bid_1k": 5,
  "depth_ask_1k": 7,
  "phase": "pre",
  "rank": 1,
  "book_hash": "abc123"
}
```

### 2.4 prints.jsonl
```json
{
  "ts_ms": 1704067200000,
  "market_id": "0x1234...",
  "trade_id": "trade_789",
  "price": 0.525,
  "size": 50,
  "side": "buy",
  "phase": "active",
  "rank": 0,
  "taker_addr": "0x...",
  "maker_addr": "0x..."
}
```

### 2.5 wallet.jsonl
```json
{
  "ts_ms": 1704067200000,
  "wallet": "0xgabagool...",
  "market_id": "0x1234...",
  "token": "0xabc...",
  "action": "buy|sell",
  "price": 0.525,
  "size": 100,
  "tx_hash": "0xtx...",
  "source": "polymarket_api",
  "phase": "pre",
  "rank": 1,
  "confidence": 0.95
}
```

### 2.6 events.jsonl
```json
{
  "ts_ms": 1704067200000,
  "event_type": "market_swap|phase_transition|ws_reconnect|stale_book|data_gap",
  "severity": "info|warning|error",
  "market_id": "0x1234...",
  "details": {},
  "agent_id": "book-capture-01"
}
```

---

## 3. Agent Architecture (Cloud-Native)

### Agent Communication Pattern
- **Message Queue**: NATS JetStream for reliable pub/sub
- **State Store**: Redis for shared state (market registry, circuit breakers)
- **Config**: Consul/etcd for dynamic configuration
- **Coordination**: Leader election for singleton agents

### Common Agent Framework
Every agent container includes:
- Health check endpoint (HTTP `/health`)
- Metrics endpoint (Prometheus `/metrics`)
- Graceful shutdown handler (SIGTERM)
- Retry logic with exponential backoff
- Circuit breaker for external dependencies
- Structured logging (JSON format)

---

## AGENT 1: Discovery & Market Registry Service

### Responsibility
Continuously discover and maintain state of:
- 1 active BTC 15m market (rank=0)
- 3 upcoming markets (rank=1,2,3)

### Subagents (Microservices)

#### 1.1 Market Finder
**Technology**: Python + APScheduler
**Deployment**: Single replica (leader-elected)
**Responsibilities**:
- Poll Polymarket API every 30s for BTC 15m markets
- Filter by: `question LIKE '%BTC%'` AND `duration = 15m`
- Normalize `event_start_ms`, `event_end_ms`
- Publish to `markets.discovered` topic

**Config**:
```yaml
finder:
  poll_interval_sec: 30
  lookback_hours: 2
  lookahead_hours: 24
  filters:
    - type: BTC
      duration_minutes: 15
```

#### 1.2 Registry Manager
**Technology**: Python + Redis
**Deployment**: Multi-replica (stateless)
**Responsibilities**:
- Subscribe to `markets.discovered`
- Maintain sorted set in Redis: `btc15m:markets` (sorted by `event_start_ms`)
- Assign `rank` (0-3) and `phase` (pre/active/winddown)
- Detect transitions:
  - `pre → active`: when `now >= event_start_ms`
  - `active → winddown`: when `now >= event_end_ms - 2min`
  - Market swap: when rank=0 closes, promote rank=1→0, discover new rank=3
- Publish to `markets.updated` topic
- Persist snapshots to `markets.jsonl` (S3)

**Redis Keys**:
```
btc15m:markets:active    → HASH {market_id: {rank, phase, ...}}
btc15m:markets:timeline  → ZSET {market_id: event_start_ms}
btc15m:events            → STREAM (phase transitions)
```

#### 1.3 Persistence Layer
**Technology**: Python + S3 SDK
**Deployment**: Sidecar or embedded
**Responsibilities**:
- Buffer writes to `markets.jsonl`
- Flush every 5s or 100 records
- Compress with gzip before upload
- Partition: `s3://bucket/raw/{YYYY-MM-DD}/markets.jsonl.gz`

**Output**:
- `src/discovery/market_finder.py`
- `src/discovery/registry_manager.py`
- `src/discovery/persistence.py`
- `Dockerfile.discovery`

---

## AGENT 2: Layer A - Order Book Capture Service

### Responsibility
Capture real-time L2 order book snapshots for 4 markets (rank 0-3).

### Subagents

#### 2.1 WebSocket Client Manager
**Technology**: Python + websockets + asyncio
**Deployment**: Multi-replica with sharding by market_id
**Responsibilities**:
- Subscribe to `markets.updated` to get active 4 markets
- Establish WS connections to Polymarket CLOB L2 feed
- Handle reconnections with exponential backoff (max 30s)
- Detect stale books (no update >5s)
- Publish raw WS messages to `book.raw` topic

**Resilience**:
```python
@circuit_breaker(failure_threshold=5, timeout=60)
async def connect_ws(market_id):
    # Connection logic
    pass
```

#### 2.2 Book Processor & Feature Extraction
**Technology**: Python + NumPy
**Deployment**: Multi-replica (stateless)
**Responsibilities**:
- Subscribe to `book.raw`
- Parse and validate L2 snapshots
- Throttle snapshots (configurable, default 200ms)
- Calculate microstructure features:
  - `mid = (best_bid + best_ask) / 2`
  - `spread_bps = (best_ask - best_bid) / mid * 10000`
  - `imbalance_topK = (sum(bid_size[0:K]) - sum(ask_size[0:K])) / total`
  - `depth_bid/ask_Xusd`: levels needed to execute $X
  - `volatility_1s`: stddev(mid) over 1s window
- Publish to `book.processed` topic
- Write to `book.jsonl` (buffered)

**Features**:
```python
def extract_features(bids, asks):
    return {
        'best_bid': bids[0][0],
        'best_ask': asks[0][0],
        'mid': (bids[0][0] + asks[0][0]) / 2,
        'spread_bps': ((asks[0][0] - bids[0][0]) / mid) * 10000,
        'imbalance_top5': imbalance(bids[:5], asks[:5]),
        'depth_bid_1k': depth_for_usd(bids, 1000),
        'depth_ask_1k': depth_for_usd(asks, 1000),
        'queue_at_best_bid': bids[0][1],
        'queue_at_best_ask': asks[0][1],
    }
```

#### 2.3 Latency Monitor
**Technology**: Python + InfluxDB
**Deployment**: Sidecar
**Responsibilities**:
- Measure latencies:
  - `ws_receive_latency`: server timestamp → receive
  - `processing_latency`: receive → feature extraction
  - `persistence_latency`: extraction → S3 write
- Emit metrics to InfluxDB
- Write `latency.jsonl` for detailed analysis

**Output**:
- `src/layer_a_book/ws_client.py`
- `src/layer_a_book/book_processor.py`
- `src/layer_a_book/features.py`
- `src/layer_a_book/latency_monitor.py`
- `Dockerfile.book-capture`

---

## AGENT 3: Layer B - Prints/Trade Tape Capture Service

### Responsibility
Capture executed trades (fills) for the 4 monitored markets.

### Subagents

#### 3.1 Prints Stream Consumer
**Technology**: Python + websockets or REST poller
**Deployment**: Multi-replica with sharding
**Responsibilities**:
- If WS available: subscribe to trade events for 4 markets
- If REST only: poll `/trades` endpoint every 500ms per market
- Normalize fields: `{trade_id, ts_ms, market_id, price, size, side}`
- Publish to `prints.raw` topic

#### 3.2 Deduplication & Normalization
**Technology**: Python + Redis (for dedup cache)
**Deployment**: Multi-replica
**Responsibilities**:
- Subscribe to `prints.raw`
- Deduplicate by `trade_id` (or hash if ID missing)
- Use Redis SET with TTL (5min): `prints:seen:{trade_id}`
- Enrich with `phase` and `rank` from market registry
- Publish to `prints.processed` topic

#### 3.3 Persistence
**Technology**: Python + S3
**Responsibilities**:
- Buffer `prints.jsonl` writes
- Partition: `s3://bucket/raw/{YYYY-MM-DD}/prints.jsonl.gz`

**Output**:
- `src/layer_b_prints/prints_stream.py`
- `src/layer_b_prints/normalizer.py`
- `src/layer_b_prints/persistence.py`
- `Dockerfile.prints-capture`

---

## AGENT 4: Layer C - Wallet Trade Tracking Service

### Responsibility
Track trades from specific wallets (e.g., "gabagool") when publicly available.

### Subagents

#### 4.1 Wallet Fetcher
**Technology**: Python + aiohttp
**Deployment**: Multi-replica
**Config**:
```yaml
wallets:
  - address: "0xgabagool..."
    label: "gabagool"
    poll_interval_sec: 10
  - address: "0xother..."
    label: "whale_1"
    poll_interval_sec: 15
```

**Responsibilities**:
- Poll Polymarket API: `/users/{wallet}/trades?market_id={...}`
- Fetch only BTC 15m markets (filter by market_id from registry)
- Publish to `wallet.raw` topic

#### 4.2 Trade Normalizer
**Technology**: Python
**Deployment**: Multi-replica
**Responsibilities**:
- Subscribe to `wallet.raw`
- Map trade → `{wallet, market_id, token, action, price, size, ts_ms}`
- Derive `phase` and `rank` from timestamp + market registry
- Assign `confidence` score (0-1) based on data quality
- Publish to `wallet.processed`

#### 4.3 Signature Matcher (Optional)
**Technology**: Python + ML model (simple heuristics)
**Responsibilities**:
- Correlate wallet trades with prints (by timestamp + price + size)
- Detect patterns: "wallet X tends to trade in pre-market"
- Useful for Layer C validation

#### 4.4 Fallback Handler
**Responsibilities**:
- If wallet API unavailable:
  - Log to `events.jsonl`: `{event_type: "layer_c_unavailable"}`
  - Continue pipeline with Layers A + B only
  - Mark all reports with `layer_c_enabled: false`

**Output**:
- `src/layer_c_wallet/wallet_fetcher.py`
- `src/layer_c_wallet/normalizer.py`
- `src/layer_c_wallet/signature_matcher.py`
- `Dockerfile.wallet-tracker`

---

## AGENT 5: Stream Joiner & Processor

### Responsibility
Unify Layers A, B, C into a single timeline for replay/backtest.

### Subagents

#### 5.1 Temporal Join Engine
**Technology**: Python + Pandas/Polars
**Deployment**: Batch job (hourly or daily)
**Responsibilities**:
- Read JSONL files from S3 for time range
- Merge streams by `ts_ms` with tolerance window (e.g., ±100ms)
- For each print:
  - Join with nearest book snapshot (where `book.ts_ms <= print.ts_ms`)
  - Attach book features at time of print
  - Include wallet trade if exists within ±500ms
- Output: `joined.parquet` (columnar format for fast replay)

**Join Logic**:
```sql
SELECT
  p.ts_ms,
  p.market_id,
  p.price AS print_price,
  p.size AS print_size,
  b.mid AS book_mid_before,
  b.spread_bps,
  b.imbalance_top5,
  b.phase,
  b.rank,
  w.wallet,
  w.action AS wallet_action
FROM prints p
LEFT JOIN LATERAL (
  SELECT * FROM book
  WHERE book.market_id = p.market_id
    AND book.ts_ms <= p.ts_ms
  ORDER BY book.ts_ms DESC
  LIMIT 1
) b
LEFT JOIN wallet w
  ON w.market_id = p.market_id
  AND ABS(w.ts_ms - p.ts_ms) <= 500
ORDER BY p.ts_ms
```

#### 5.2 Feature Engineering
**Technology**: Python + TA-Lib (optional)
**Responsibilities**:
- Derive additional features:
  - `mid_change_bps`: change in mid from T-10s to T
  - `print_vs_mid`: (print_price - book_mid) / book_mid
  - `aggressive_side`: classify print as aggressive buy/sell
  - Rolling windows: `prints_per_sec_5s`, `volume_usd_1min`

#### 5.3 Data Quality Validator
**Technology**: Python + Great Expectations
**Checks**:
- No gaps > 10s in book snapshots
- Print timestamps within market active window
- No duplicates (by seq or trade_id)
- Monotonic sequence numbers per stream

**Output**: `data_quality.json`
```json
{
  "date": "2024-01-01",
  "total_markets": 12,
  "total_prints": 4521,
  "total_book_snapshots": 156830,
  "gaps_detected": 2,
  "duplicates_removed": 7,
  "join_coverage": 0.998,
  "quality_score": 0.95
}
```

**Output Files**:
- `src/joiner/temporal_join.py`
- `src/joiner/feature_engineering.py`
- `src/joiner/data_quality.py`
- `Dockerfile.joiner`

---

## AGENT 6: Replay & Backtest Engine

### Responsibility
Simulate strategies using joined data to test pre-market hypothesis.

### Subagents

#### 6.1 Replay Clock
**Technology**: Python + asyncio
**Deployment**: Batch job
**Responsibilities**:
- Read `joined.parquet` and replay events in order
- Support playback speeds: 1x, 10x, 100x, "instant" (just compute)
- Emit events to internal event bus (in-memory or NATS for distributed)

#### 6.2 Book Reconstructor
**Technology**: Python + SortedDict
**Responsibilities**:
- Maintain in-memory order book state per market
- Apply snapshots/deltas chronologically
- Provide query interface: `get_book_at(market_id, ts_ms)`

#### 6.3 Strategy Simulator (Multi-Scenario)
**Technology**: Python + NumPy
**Config**:
```yaml
scenarios:
  S0_baseline:
    description: "Trade only rank=0 when phase=active"
    enabled_phases: [active]
    enabled_ranks: [0]

  S1_pre_active:
    description: "Trade rank=0 from phase=pre onwards"
    enabled_phases: [pre, active]
    enabled_ranks: [0]

  S2_observe_next3:
    description: "Trade rank=0 active, observe rank 1-3"
    enabled_phases: [active]
    enabled_ranks: [0]
    observe_ranks: [1, 2, 3]

  S3_warm_start:
    description: "Small size in pre (rank 0,1), full size in active"
    rules:
      - phase: pre
        ranks: [0, 1]
        size_multiplier: 0.2
      - phase: active
        ranks: [0]
        size_multiplier: 1.0
```

**Simulation Logic** (Simple Market Making):
- Place passive orders at `mid ± spread/2`
- Assume fill if print crosses your price AND queue time allows
- Track:
  - Fill rate (% of intended orders filled)
  - Adverse selection: measure `Δmid` after fills (250ms, 1s, 3s)
  - Inventory drift
  - Simulated PnL

**Important**: This is an approximation (no real queue position data).

#### 6.4 Event Processor
**Responsibilities**:
- Handle events: `market_swap`, `phase_transition`, `stale_book`
- Trigger strategy actions: cancel orders, rebalance, etc.

**Output**:
- `src/replay/replay_clock.py`
- `src/replay/book_reconstructor.py`
- `src/replay/strategy_simulator.py`
- `src/replay/event_processor.py`
- `Dockerfile.replay`

---

## AGENT 7: KPI Calculator & Reporting Service

### Responsibility
Compute metrics to answer: *"Does pre-market monitoring improve performance?"*

### Subagents

#### 7.1 Microstructure KPIs
**Technology**: Python + Pandas
**Metrics** (by phase and rank):
- `spread_bps_mean`, `spread_bps_p50`, `spread_bps_p95`
- `imbalance_mean`, `imbalance_std`
- `prints_per_minute`
- `depth_1k_usd_mean` (bid and ask)
- `volatility_mid_1s` (rolling stddev)

**Segmentation**:
```python
kpis = data.groupby(['phase', 'rank']).agg({
    'spread_bps': ['mean', 'median', 'std'],
    'imbalance_top5': ['mean', 'std'],
    # ...
})
```

#### 7.2 Execution KPIs (from simulation)
**Metrics** (per scenario):
- `fill_rate_first_30s`: % of orders filled in first 30s of active phase
- `adverse_selection_250ms`: avg `abs(mid_after - mid_before)` after fill
- `adverse_selection_1s`, `adverse_selection_3s`
- `inventory_drift_std`: stddev of inventory position
- `effective_spread_bps`: `2 * abs(fill_price - mid_before)`

#### 7.3 Performance KPIs
**Metrics** (per scenario):
- `pnl_total_usd`: simulated cumulative PnL
- `pnl_sharpe`: (mean daily PnL) / (std daily PnL) * sqrt(365)
- `max_drawdown_usd`
- `win_rate`: % of profitable markets
- `edge_opportunities_pct`: % of time where `best_yes + best_no < 0.98`

#### 7.4 Statistical Significance
**Technology**: Python + scipy.stats
**Tests**:
- Bootstrap resampling (1000 iterations) to get confidence intervals
- T-test: compare S0 vs S1, S0 vs S3
- Report: `p_value`, `confidence_interval_95`, `effect_size`

#### 7.5 Report Generator
**Output Formats**:
- `report.json`: structured metrics
- `report.html`: interactive dashboard (Plotly/Dash)
- `report.pdf`: summary for stakeholders

**JSON Structure**:
```json
{
  "date_range": "2024-01-01 to 2024-01-07",
  "markets_analyzed": 48,
  "layer_c_enabled": true,
  "scenarios": {
    "S0_baseline": {
      "pnl_total_usd": 125.50,
      "pnl_sharpe": 1.8,
      "fill_rate_first_30s": 0.65,
      "adverse_selection_1s_bps": 8.2
    },
    "S1_pre_active": {
      "pnl_total_usd": 178.30,
      "pnl_sharpe": 2.1,
      "fill_rate_first_30s": 0.82,
      "adverse_selection_1s_bps": 5.1
    }
  },
  "statistical_tests": {
    "S0_vs_S1_pnl": {
      "p_value": 0.023,
      "effect_size": 0.42,
      "conclusion": "S1 significantly better"
    }
  },
  "microstructure": {
    "spread_bps_by_phase": {
      "pre": 45.2,
      "active": 28.3
    }
  }
}
```

**Output**:
- `src/kpi/microstructure.py`
- `src/kpi/execution.py`
- `src/kpi/performance.py`
- `src/kpi/statistics.py`
- `src/kpi/report_generator.py`
- `Dockerfile.kpi`

---

## AGENT 8: Orchestration & Operations Service

### Responsibility
Manage lifecycle of all services, handle failures, coordinate batch jobs.

### Subagents

#### 8.1 Capture Orchestrator
**Technology**: Python + Kubernetes CronJob or Airflow
**Deployment**: Single replica (leader-elected)
**Responsibilities**:
- Ensure 4 core services running:
  - Discovery & Registry
  - Book Capture
  - Prints Capture
  - Wallet Tracker (if enabled)
- Monitor health endpoints
- Restart failed containers
- Scale up/down based on market count

**Health Check**:
```python
async def check_health():
    services = ['discovery', 'book-capture', 'prints-capture', 'wallet-tracker']
    for svc in services:
        resp = await http.get(f'http://{svc}:8080/health')
        if resp.status != 200:
            await restart_service(svc)
```

#### 8.2 Batch Replay Scheduler
**Technology**: Airflow DAG or Temporal Workflow
**Schedule**: Daily at 02:00 UTC
**Steps**:
1. Check if previous day's data is complete
2. Trigger Stream Joiner (Agent 5)
3. Validate joined data quality
4. Trigger Replay Engine (Agent 6) for all scenarios
5. Trigger KPI Calculator (Agent 7)
6. Upload reports to S3
7. Send alert if quality score < 0.90

**Airflow DAG**:
```python
from airflow import DAG
from airflow.operators.python import PythonOperator

with DAG('btc15m_backtest', schedule='0 2 * * *') as dag:
    join = PythonOperator(task_id='join_streams', python_callable=run_joiner)
    validate = PythonOperator(task_id='validate_quality', python_callable=check_quality)
    replay = PythonOperator(task_id='run_replay', python_callable=run_scenarios)
    kpi = PythonOperator(task_id='compute_kpis', python_callable=calculate_kpis)

    join >> validate >> replay >> kpi
```

#### 8.3 Configuration Manager
**Technology**: Consul or ConfigMap (K8s)
**Dynamic Configs**:
```yaml
global:
  enable_layer_c: true
  max_days_backfill: 30

capture:
  book_levels: 20
  book_throttle_ms: 200
  prints_throttle_ms: 0

markets:
  target: BTC_15M
  watch_ahead: 3

phases:
  pre_window_min: 20
  winddown_min: 10

replay:
  playback_speed: 100x
  post_fill_windows_ms: [250, 1000, 3000]
```

#### 8.4 Alert Manager
**Technology**: Prometheus Alertmanager
**Alerts**:
- `CaptureServiceDown`: service unhealthy > 1min
- `DataGapDetected`: gap > 30s in book snapshots
- `HighLatency`: p95 latency > 500ms
- `LowDataQuality`: quality_score < 0.90

**Output**:
- `src/orchestration/capture_manager.py`
- `src/orchestration/batch_scheduler.py`
- `src/orchestration/config_manager.py`
- `airflow/dags/btc15m_backtest.py`
- `k8s/orchestrator-deployment.yaml`

---

## 4. Infrastructure & Deployment

### 4.1 Container Strategy

**Base Image**:
```dockerfile
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Add healthcheck
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD curl -f http://localhost:8080/health || exit 1

# Non-root user
RUN useradd -m -u 1000 appuser
USER appuser

WORKDIR /app
COPY --chown=appuser:appuser . .

CMD ["python", "main.py"]
```

**Images**:
- `polymarket-btc15m/discovery:v1.0.0`
- `polymarket-btc15m/book-capture:v1.0.0`
- `polymarket-btc15m/prints-capture:v1.0.0`
- `polymarket-btc15m/wallet-tracker:v1.0.0`
- `polymarket-btc15m/joiner:v1.0.0`
- `polymarket-btc15m/replay:v1.0.0`
- `polymarket-btc15m/kpi:v1.0.0`
- `polymarket-btc15m/orchestrator:v1.0.0`

### 4.2 Kubernetes Manifests

**Namespace**:
```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: btc15m-backtest
```

**ConfigMap**:
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: btc15m-config
  namespace: btc15m-backtest
data:
  config.yaml: |
    # Full config from section 4.3
```

**Secret** (for API keys):
```yaml
apiVersion: v1
kind: Secret
metadata:
  name: polymarket-api
  namespace: btc15m-backtest
type: Opaque
stringData:
  api_key: "your-api-key"
  ws_endpoint: "wss://..."
```

**Deployment Example** (Discovery):
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: discovery
  namespace: btc15m-backtest
spec:
  replicas: 1
  selector:
    matchLabels:
      app: discovery
  template:
    metadata:
      labels:
        app: discovery
    spec:
      containers:
      - name: discovery
        image: polymarket-btc15m/discovery:v1.0.0
        env:
        - name: REDIS_HOST
          value: "redis.btc15m-backtest.svc.cluster.local"
        - name: NATS_URL
          value: "nats://nats.btc15m-backtest.svc.cluster.local:4222"
        - name: CONFIG_PATH
          value: "/config/config.yaml"
        volumeMounts:
        - name: config
          mountPath: /config
        resources:
          requests:
            cpu: 100m
            memory: 256Mi
          limits:
            cpu: 500m
            memory: 512Mi
        livenessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 10
          periodSeconds: 30
      volumes:
      - name: config
        configMap:
          name: btc15m-config
```

**Service**:
```yaml
apiVersion: v1
kind: Service
metadata:
  name: discovery
  namespace: btc15m-backtest
spec:
  selector:
    app: discovery
  ports:
  - port: 8080
    targetPort: 8080
```

**HPA** (Horizontal Pod Autoscaler):
```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: book-capture-hpa
  namespace: btc15m-backtest
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: book-capture
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
```

### 4.3 Managed Services

**Message Queue**: NATS JetStream
```yaml
# Helm values for NATS
nats:
  jetstream:
    enabled: true
    memStorage:
      enabled: true
      size: 10Gi
    fileStorage:
      enabled: true
      size: 50Gi
  streams:
  - name: markets
    subjects: ["markets.>"]
    retention: limits
    max_age: 7d
  - name: book
    subjects: ["book.>"]
    retention: limits
    max_age: 7d
```

**State Store**: Redis
```yaml
# Helm values for Redis
redis:
  auth:
    enabled: true
  master:
    persistence:
      enabled: true
      size: 10Gi
  replica:
    replicaCount: 2
```

**TimeSeries DB**: InfluxDB
```yaml
influxdb:
  persistence:
    enabled: true
    size: 100Gi
  resources:
    requests:
      cpu: 500m
      memory: 2Gi
```

**Object Storage**: S3 (AWS) or GCS (Google Cloud)
```
Buckets:
- btc15m-backtest-raw/        # Raw JSONL files
- btc15m-backtest-processed/  # Parquet files
- btc15m-backtest-reports/    # Reports and dashboards
```

**Metadata DB**: PostgreSQL
```yaml
postgresql:
  auth:
    database: btc15m_metadata
  persistence:
    size: 20Gi

# Schema
CREATE TABLE markets (
  market_id VARCHAR(66) PRIMARY KEY,
  event_start_ms BIGINT,
  event_end_ms BIGINT,
  question TEXT,
  status VARCHAR(20),
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE capture_sessions (
  session_id UUID PRIMARY KEY,
  start_ts TIMESTAMPTZ,
  end_ts TIMESTAMPTZ,
  markets_captured INT[],
  data_quality_score FLOAT
);
```

### 4.4 Observability Stack

**Prometheus** (metrics):
```yaml
# ServiceMonitor for discovery
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: discovery
  namespace: btc15m-backtest
spec:
  selector:
    matchLabels:
      app: discovery
  endpoints:
  - port: metrics
    interval: 15s
```

**Grafana Dashboards**:
- **Capture Health**: WS connections, message rate, latencies
- **Data Quality**: gaps, duplicates, coverage
- **Backtest Results**: PnL curves, fill rates, adverse selection
- **Infrastructure**: CPU, memory, network

**Loki** (logs):
```yaml
promtail:
  config:
    snippets:
      pipelineStages:
      - json:
          expressions:
            level: level
            ts: ts_ms
            agent: agent_id
      - labels:
          level:
          agent:
```

**Jaeger** (distributed tracing):
```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.jaeger.thrift import JaegerExporter

provider = TracerProvider()
jaeger_exporter = JaegerExporter(
    agent_host_name="jaeger-agent",
    agent_port=6831,
)
provider.add_span_processor(BatchSpanProcessor(jaeger_exporter))
trace.set_tracer_provider(provider)

# Usage
tracer = trace.get_tracer(__name__)
with tracer.start_as_current_span("capture_book_snapshot"):
    # ...
```

---

## 5. Configuration Management

### 5.1 config.yaml (Full Spec)

```yaml
# Global settings
global:
  environment: production  # dev | staging | production
  log_level: INFO
  enable_layer_c: true
  max_days_backfill: 30
  timezone: UTC

# Polymarket API
polymarket:
  api_base_url: https://gamma-api.polymarket.com
  ws_clob_url: wss://ws-subscriptions-clob.polymarket.com/ws/market
  api_key_env: POLYMARKET_API_KEY
  rate_limit_per_sec: 10
  timeout_sec: 30

# Market discovery
discovery:
  target_market: BTC_15M
  watch_ahead: 3  # Monitor 3 future markets
  poll_interval_sec: 30
  lookback_hours: 2
  lookahead_hours: 24
  filters:
    keywords: ["BTC", "Bitcoin"]
    duration_minutes: 15
    exclude_resolved: true

# Phase definitions
phases:
  pre_window_min: 20      # Start capturing 20min before event_start
  winddown_min: 10        # Continue 10min after event_end
  phase_transitions:
    pre_to_active: event_start_ms
    active_to_winddown: event_end_ms - 2min

# Layer A: Order Book
book_capture:
  enabled: true
  levels: 20              # Top 20 bid/ask levels
  throttle_ms: 200        # Snapshot every 200ms max
  ws_reconnect_delay_sec: [1, 2, 4, 8, 16, 30]  # Exponential backoff
  stale_threshold_sec: 5  # Mark book stale if no update
  features:
    - mid
    - spread_bps
    - imbalance_top5
    - imbalance_top10
    - depth_bid_1k
    - depth_ask_1k
    - queue_at_best
    - volatility_1s

# Layer B: Prints
prints_capture:
  enabled: true
  throttle_ms: 0          # No throttle, capture all
  dedup_ttl_sec: 300
  source: websocket       # websocket | rest_poll
  rest_poll_interval_ms: 500

# Layer C: Wallet tracking
wallet_tracking:
  enabled: true
  wallets:
    - address: "0x..."
      label: gabagool
      poll_interval_sec: 10
    - address: "0x..."
      label: whale_1
      poll_interval_sec: 15
  confidence_threshold: 0.8

# Stream joiner
joiner:
  schedule: "0 2 * * *"   # Daily at 02:00 UTC
  join_tolerance_ms: 100
  output_format: parquet
  compression: snappy
  partition_by: [date, market_id]

# Replay engine
replay:
  playback_speed: 100x    # 1x | 10x | 100x | instant
  scenarios:
    - name: S0_baseline
      enabled_phases: [active]
      enabled_ranks: [0]
    - name: S1_pre_active
      enabled_phases: [pre, active]
      enabled_ranks: [0]
    - name: S2_observe_next3
      enabled_phases: [active]
      enabled_ranks: [0]
      observe_ranks: [1, 2, 3]
    - name: S3_warm_start
      rules:
        - phase: pre
          ranks: [0, 1]
          size_multiplier: 0.2
        - phase: active
          ranks: [0]
          size_multiplier: 1.0
  post_fill_windows_ms: [250, 1000, 3000]

# KPI calculation
kpi:
  segments:
    - [phase, rank]
    - [phase]
    - [rank]
  statistical_tests:
    - type: ttest
      compare: [S0_baseline, S1_pre_active]
      metric: pnl_total_usd
    - type: bootstrap
      iterations: 1000
      confidence_level: 0.95
  report_formats: [json, html, pdf]

# Infrastructure
redis:
  host: redis.btc15m-backtest.svc.cluster.local
  port: 6379
  db: 0
  password_env: REDIS_PASSWORD

nats:
  url: nats://nats.btc15m-backtest.svc.cluster.local:4222
  max_reconnects: 10

s3:
  bucket: btc15m-backtest-raw
  region: us-east-1
  prefix_raw: raw/
  prefix_processed: processed/
  prefix_reports: reports/

influxdb:
  url: http://influxdb.btc15m-backtest.svc.cluster.local:8086
  org: polymarket
  bucket: btc15m_metrics
  token_env: INFLUXDB_TOKEN

postgresql:
  host: postgresql.btc15m-backtest.svc.cluster.local
  port: 5432
  database: btc15m_metadata
  user: btc15m
  password_env: POSTGRES_PASSWORD

# Monitoring
monitoring:
  metrics_port: 9090
  health_port: 8080
  enable_tracing: true
  jaeger_agent: jaeger-agent.monitoring.svc.cluster.local:6831

  alerts:
    - name: CaptureServiceDown
      condition: up{job="book-capture"} == 0
      duration: 1m
      severity: critical
    - name: DataGapDetected
      condition: book_gap_seconds > 30
      duration: 30s
      severity: warning
    - name: HighLatency
      condition: histogram_quantile(0.95, ws_latency_ms) > 500
      duration: 2m
      severity: warning
```

---

## 6. Development Workflow

### 6.1 Local Development

**Docker Compose** (for local testing):
```yaml
version: '3.8'

services:
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"

  nats:
    image: nats:2-alpine
    command: "-js -m 8222"
    ports:
      - "4222:4222"
      - "8222:8222"

  influxdb:
    image: influxdb:2
    ports:
      - "8086:8086"
    environment:
      DOCKER_INFLUXDB_INIT_MODE: setup
      DOCKER_INFLUXDB_INIT_ORG: polymarket
      DOCKER_INFLUXDB_INIT_BUCKET: btc15m_metrics

  postgres:
    image: postgres:15
    environment:
      POSTGRES_DB: btc15m_metadata
      POSTGRES_USER: btc15m
      POSTGRES_PASSWORD: dev123
    ports:
      - "5432:5432"

  discovery:
    build:
      context: .
      dockerfile: docker/Dockerfile.discovery
    environment:
      REDIS_HOST: redis
      NATS_URL: nats://nats:4222
    depends_on:
      - redis
      - nats

  book-capture:
    build:
      context: .
      dockerfile: docker/Dockerfile.book-capture
    environment:
      REDIS_HOST: redis
      NATS_URL: nats://nats:4222
    depends_on:
      - redis
      - nats
      - discovery
    deploy:
      replicas: 2
```

### 6.2 CI/CD Pipeline

**GitHub Actions**:
```yaml
name: Build and Deploy

on:
  push:
    branches: [main, develop]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      - run: pip install -r requirements-dev.txt
      - run: pytest tests/ --cov=src --cov-report=xml
      - uses: codecov/codecov-action@v3

  build:
    needs: test
    runs-on: ubuntu-latest
    strategy:
      matrix:
        service: [discovery, book-capture, prints-capture, wallet-tracker, joiner, replay, kpi, orchestrator]
    steps:
      - uses: actions/checkout@v3
      - uses: docker/setup-buildx-action@v2
      - uses: docker/login-action@v2
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - uses: docker/build-push-action@v4
        with:
          context: .
          file: docker/Dockerfile.${{ matrix.service }}
          push: true
          tags: ghcr.io/${{ github.repository }}/${{ matrix.service }}:${{ github.sha }}
          cache-from: type=gha
          cache-to: type=gha,mode=max

  deploy:
    needs: build
    runs-on: ubuntu-latest
    if: github.ref == 'refs/heads/main'
    steps:
      - uses: actions/checkout@v3
      - uses: azure/k8s-set-context@v3
        with:
          kubeconfig: ${{ secrets.KUBE_CONFIG }}
      - run: |
          for svc in discovery book-capture prints-capture wallet-tracker joiner replay kpi orchestrator; do
            kubectl set image deployment/$svc \
              $svc=ghcr.io/${{ github.repository }}/$svc:${{ github.sha }} \
              -n btc15m-backtest
          done
```

---

## 7. Operational Procedures

### 7.1 Deployment Checklist

**Pre-Deployment**:
- [ ] Run full test suite (unit, integration, E2E)
- [ ] Verify data quality from staging environment > 0.95
- [ ] Review config changes in `config.yaml`
- [ ] Check resource quotas (CPU, memory, storage)
- [ ] Backup current production data

**Deployment**:
- [ ] Deploy to staging first
- [ ] Run smoke tests
- [ ] Blue-green deployment to production
- [ ] Monitor metrics for 30 minutes
- [ ] Verify data quality remains high

**Post-Deployment**:
- [ ] Check all service health endpoints
- [ ] Verify message queue lag < 1000
- [ ] Review logs for errors
- [ ] Test backtest pipeline end-to-end
- [ ] Update runbook if needed

### 7.2 Incident Response

**Runbook: Capture Service Down**
1. Check pod status: `kubectl get pods -n btc15m-backtest`
2. View logs: `kubectl logs -n btc15m-backtest deployment/book-capture --tail=100`
3. Common causes:
   - WebSocket connection dropped → Auto-reconnect should handle
   - API rate limit exceeded → Check `rate_limit_errors` metric
   - Out of memory → Scale up resources or reduce `book_levels`
4. If persistent, restart: `kubectl rollout restart deployment/book-capture -n btc15m-backtest`
5. Check data gaps: Query InfluxDB for `book_gap_seconds > 30`

**Runbook: Data Quality Low**
1. Check `data_quality.json` report for specifics
2. Identify gaps or duplicates
3. Possible causes:
   - Network instability → Review `latency.jsonl`
   - Clock skew → Verify NTP sync
   - Deduplication cache eviction → Increase Redis memory
4. Backfill missing data if < 1 hour gap
5. Mark affected periods in metadata DB

### 7.3 Cost Optimization

**Strategies**:
- Use spot instances for batch jobs (joiner, replay, KPI)
- Compress JSONL with gzip before S3 upload (-70% storage)
- Use S3 Intelligent-Tiering for archival
- Scale down capture services during low-liquidity periods
- Cache frequently accessed reports in CDN

**Estimated Costs** (AWS us-east-1):
- Compute (EKS): $200-400/month (2-4 nodes)
- Storage (S3): $50-100/month (1TB raw + 500GB processed)
- Database (RDS Postgres): $50/month (db.t3.medium)
- Message Queue (managed NATS): $100/month
- Monitoring (Grafana Cloud): $50/month
- **Total**: ~$450-700/month

---

## 8. Definition of Done

### Capture Pipeline
- [ ] All 4 services (discovery, book, prints, wallet) running without gaps > 30s for 72 hours
- [ ] Data quality score > 0.95 consistently
- [ ] Latency p95 < 500ms
- [ ] Zero data loss during network reconnections

### Joiner & Processing
- [ ] Daily batch jobs complete in < 30 minutes
- [ ] Joined parquet files cover > 99.5% of prints
- [ ] No duplicate records in output
- [ ] Schema validation passes for all outputs

### Replay & Backtest
- [ ] All 4 scenarios (S0-S3) execute without errors
- [ ] Results are reproducible (deterministic)
- [ ] Simulation matches expected fill behavior (validated against sample prints)

### Reporting
- [ ] KPIs calculated for all scenarios
- [ ] Statistical tests show significant difference (if exists) with p < 0.05
- [ ] Report includes:
  - Clear conclusion: "Pre-market improves/worsens/no effect"
  - Effect size quantified (e.g., "S1 improves PnL by 42% ± 15%")
  - Breakdown by microstructure metrics
  - HTML dashboard accessible and interactive

### Operational Readiness
- [ ] All services deployed to production
- [ ] Monitoring dashboards configured
- [ ] Alerts tested and routing to on-call
- [ ] Runbooks documented for top 5 incidents
- [ ] Cost tracking enabled and under budget

---

## 9. Success Metrics

### Technical Metrics
- **Uptime**: 99.5% for capture services
- **Data Quality**: > 95% coverage, < 1% duplicates
- **Latency**: p95 < 500ms, p99 < 1s
- **Replay Speed**: Process 1 day of data in < 30 min

### Business Metrics
- **Hypothesis Validated**: Clear answer to "Does pre-market help?"
- **Actionable Insights**: Specific recommendations for strategy team
- **Cost Efficiency**: < $1000/month for full pipeline
- **Scalability**: Can handle 10x markets without architecture change

---

## Appendix A: Agent Communication Patterns

### Pub/Sub Topics (NATS)
```
markets.discovered      → Published by: Market Finder
                         → Consumed by: Registry Manager

markets.updated         → Published by: Registry Manager
                         → Consumed by: Book Capture, Prints Capture, Wallet Tracker

book.raw                → Published by: WS Client
                         → Consumed by: Book Processor

book.processed          → Published by: Book Processor
                         → Consumed by: Stream Joiner, Monitoring

prints.raw              → Published by: Prints Stream
                         → Consumed by: Normalizer

prints.processed        → Published by: Normalizer
                         → Consumed by: Stream Joiner

wallet.raw              → Published by: Wallet Fetcher
                         → Consumed by: Normalizer

wallet.processed        → Published by: Wallet Normalizer
                         → Consumed by: Stream Joiner

events.system           → Published by: All agents
                         → Consumed by: Orchestrator, Alerting
```

### State Synchronization (Redis)
- **Market Registry**: `btc15m:markets:active` (HASH)
- **Circuit Breakers**: `circuit:{service}:{endpoint}` (STRING with TTL)
- **Dedup Cache**: `prints:seen:{trade_id}` (SET with TTL)
- **Leader Election**: `leader:discovery` (STRING with TTL + watch)

---

## Appendix B: Sample Commands

### Deploy to Kubernetes
```bash
# Apply all manifests
kubectl apply -k k8s/overlays/production

# Check rollout status
kubectl rollout status deployment/discovery -n btc15m-backtest

# View logs
kubectl logs -f deployment/book-capture -n btc15m-backtest --tail=50

# Scale service
kubectl scale deployment/book-capture --replicas=4 -n btc15m-backtest

# Trigger manual backtest
kubectl create job --from=cronjob/daily-backtest manual-backtest-001 -n btc15m-backtest
```

### Local Development
```bash
# Start infrastructure
docker-compose up -d redis nats postgres influxdb

# Run single service
export REDIS_HOST=localhost
export NATS_URL=nats://localhost:4222
python src/discovery/main.py

# Run tests
pytest tests/ -v --cov=src

# Generate sample data
python scripts/generate_test_data.py --markets=5 --duration=1h
```

### Data Analysis
```bash
# Query InfluxDB for book spreads
influx query 'from(bucket:"btc15m_metrics")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "book" and r._field == "spread_bps")
  |> mean()'

# Export joined data to CSV
python scripts/export_parquet.py \
  --input s3://btc15m-backtest-processed/2024-01-01/joined.parquet \
  --output /tmp/joined.csv

# Run backtest for specific scenario
python src/replay/main.py \
  --date 2024-01-01 \
  --scenarios S1_pre_active \
  --output /tmp/report.json
```

---

**Version**: 1.0.0
**Last Updated**: 2024-01-23
**Owner**: Quant Team
**Status**: Ready for Implementation
