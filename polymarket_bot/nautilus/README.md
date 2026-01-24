# Nautilus Trader Integration for Polymarket

Complete Market Making bot using Nautilus Trader framework for Polymarket prediction markets.

## 🎯 Features

### Market Making Strategy
- ✅ **Bid + Ask quotes** around mid price
- ✅ **Cancel/Replace** on price threshold (0.5% default)
- ✅ **Risk limits**: max position, max loss, max orders
- ✅ **Spread validation**: min 1%, max 10%
- ✅ **Position tracking** in USD (long/short)
- ✅ **Auto-stop** on max loss reached

### Infrastructure
- ✅ **Rust-powered core** (Nautilus Trader)
- ✅ **15min market rollover** detection and sync
- ✅ **Orderbook streaming** (REST polling)
- ✅ **Fill detection** with position updates
- ✅ **JSONL logging** for analytics
- ✅ **Multi-asset support** (BTC, ETH, SOL)

---

## 📦 Installation

Nautilus Trader and dependencies are already installed:

```bash
# Verify installation
python -c "import nautilus_trader; print(nautilus_trader.__version__)"
# Expected: 1.221.0
```

---

## 🚀 Quick Start

### 1. Dry-Run Mode (Simulation)

Test the bot without risking real money:

```bash
python -m polymarket_bot.nautilus.run_nautilus --dry-run
```

**Output**:
```
==================================================================
POLYMARKET TRADING ENGINE - NAUTILUS TRADER
==================================================================
Mode:          DRY-RUN
Assets:        btc, eth, sol
Base spread:   2.0%
Order size:    $10.00
Max position:  $100.00
==================================================================

Starting Polymarket Trading Engine...
✓ Trading node built
✓ Adapters registered
✓ Strategy created
✓ Market synchronizer started
✓ Trading engine started

✓ Bot running. Press Ctrl+C to stop.
```

### 2. Live Mode (Real Trading)

⚠️ **WARNING**: This mode trades with real money!

```bash
python -m polymarket_bot.nautilus.run_nautilus --live
```

You'll be prompted for confirmation:
```
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
LIVE TRADING MODE - REAL MONEY AT RISK
!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!

Are you sure you want to continue? (yes/no):
```

---

## ⚙️ Configuration

### Command Line Options

```bash
# Custom assets
python -m polymarket_bot.nautilus.run_nautilus --dry-run --assets btc eth

# Custom spread (2% = 0.02)
python -m polymarket_bot.nautilus.run_nautilus --dry-run --spread 0.03

# Custom order size
python -m polymarket_bot.nautilus.run_nautilus --dry-run --size 5.0

# Custom max position
python -m polymarket_bot.nautilus.run_nautilus --dry-run --max-position 50.0

# Strategy preset
python -m polymarket_bot.nautilus.run_nautilus --dry-run --strategy conservative

# Risk preset
python -m polymarket_bot.nautilus.run_nautilus --dry-run --risk conservative

# Debug logging
python -m polymarket_bot.nautilus.run_nautilus --dry-run --log-level DEBUG
```

### Presets

**Conservative** (lower risk):
- Spread: 3% (vs 2% default)
- Order size: $5 (vs $10)
- Max position: $50 (vs $100)
- Requote threshold: 0.3% (vs 0.5%)

**Aggressive** (higher risk):
- Spread: 1% (vs 2% default)
- Order size: $20 (vs $10)
- Max position: $200 (vs $100)
- Requote threshold: 1% (vs 0.5%)

---

## 📊 Logs and Metrics

### JSONL Logs

All events logged to `logs/nautilus/trades_YYYYMMDD_HHMMSS.jsonl`:

**Quote Event**:
```json
{
  "timestamp": "2026-01-24T12:34:56.789Z",
  "event": "quote",
  "instrument": "BTC-15MIN-1737340800-YES",
  "bid_price": 0.4850,
  "bid_size": 20.62,
  "ask_price": 0.5150,
  "ask_size": 19.42,
  "spread_pct": 6.00,
  "mid_price": 0.5000
}
```

**Fill Event**:
```json
{
  "timestamp": "2026-01-24T12:35:10.123Z",
  "event": "fill",
  "instrument": "BTC-15MIN-1737340800-YES",
  "side": "BUY",
  "price": 0.4850,
  "size": 20.62,
  "value_usd": 10.00,
  "position_usd": 10.00
}
```

### Analyze Logs

```bash
# Count quotes and fills
cat logs/nautilus/trades_*.jsonl | jq -r '.event' | sort | uniq -c

# Average spread
cat logs/nautilus/trades_*.jsonl | jq -r 'select(.event=="quote") | .spread_pct' | awk '{sum+=$1; n++} END {print sum/n "%"}'

# Total volume
cat logs/nautilus/trades_*.jsonl | jq -r 'select(.event=="fill") | .value_usd' | awk '{sum+=$1} END {print "$" sum}'

# Position tracking
cat logs/nautilus/trades_*.jsonl | jq -r 'select(.event=="fill") | [.timestamp, .instrument, .position_usd] | @csv'
```

### Standard Logs

Text logs in `logs/nautilus/trading.log`:

```
12:34:56 [INFO] QUOTE: BTC-15MIN-1737340800-YES | BID 0.4850 x 20.62 | ASK 0.5150 x 19.42 | Spread: 6.00%
12:35:10 [INFO] FILL: BTC-15MIN-1737340800-YES BUY 20.62 @ 0.4850 | Position: $10.00
```

---

## 🏗️ Architecture

### Directory Structure

```
polymarket_bot/nautilus/
├── adapters/           # Polymarket integration
│   ├── instruments.py  # Market → BinaryOption conversion
│   ├── data.py         # OrderBook streaming
│   └── execution.py    # Order management
│
├── strategies/         # Trading strategies
│   └── mm_basic.py     # Market Maker
│
├── config/             # Configuration
│   ├── risk.py         # Risk limits
│   └── strategy.py     # Strategy params
│
├── core/               # Engine & sync
│   ├── engine.py       # TradingEngine
│   └── market_sync.py  # 15min rollover
│
└── run_nautilus.py     # Entry point
```

### Data Flow

```
1. MarketManager detects new 15min market
   │
   ▼
2. MarketSynchronizer creates Nautilus Instruments
   │
   ▼
3. DataClient polls orderbook → QuoteTick
   │
   ▼
4. Strategy receives QuoteTick
   │
   ▼
5. Strategy calculates bid/ask with spread
   │
   ▼
6. Risk Engine validates limits
   │
   ▼
7. ExecutionClient submits orders
   │
   ▼
8. OrderManager posts to Polymarket
   │
   ▼
9. Fill detection → OrderFilled event
   │
   ▼
10. Strategy updates position → Log to JSONL
```

---

## 🎛️ Risk Management

### Position Limits
- **Max position per market**: $100 (default)
- **Max total exposure**: $500
- **Max orders per side**: 1 (bid + ask)

### Loss Limits
- **Max loss per market**: $10 → Stop quoting
- **Max daily loss**: $50 → Shutdown
- **Max drawdown**: 5%

### Spread Constraints
- **Min spread**: 1% (prevents adverse selection)
- **Max spread**: 10% (ensures competitive pricing)

### Cancel/Replace
- **Requote threshold**: 0.5% price move
- **Min interval**: 1s (prevents order churn)
- **Max staleness**: 10s (force refresh)

---

## 🔧 Troubleshooting

### ImportError: No module named 'nautilus_trader'

```bash
pip install nautilus_trader msgspec
```

### No instruments found in cache

Markets might not be open. Check market hours:

```bash
python -c "from polymarket_bot.markets import discover_markets; discover_markets().print_status()"
```

### Orders rejected: "not enough balance"

Check USDC balance:

```bash
python -c "from polymarket_bot.trading import get_balance; from polymarket_bot.config import load_settings; print(f'Balance: ${get_balance(load_settings()):.2f}')"
```

### High spread warnings

Increase max spread in risk config:

```bash
python -m polymarket_bot.nautilus.run_nautilus --dry-run --risk aggressive
```

---

## 📈 Performance Tips

### 1. Latency Optimization
- **Reduce polling interval**: Edit `data_update_interval` in engine.py (default: 1s)
- **Increase requote threshold**: Less frequent requotes = less API calls

### 2. Risk Optimization
- **Start conservative**: Use `--risk conservative` initially
- **Monitor fills**: Check if getting filled (might be too aggressive)
- **Adjust spread**: Widen if getting adverse selected

### 3. Capital Efficiency
- **Multiple markets**: Spread risk across BTC, ETH, SOL
- **Smaller sizes**: Better to fill 10x $5 than miss 1x $50

---

## 🔮 Future Enhancements

### Phase 5: Optimizations
- [ ] WebSocket streaming (replace REST polling)
- [ ] Backtest engine integration
- [ ] Performance profiling (< 10ms latency)

### Phase 6: Advanced Strategies
- [ ] Delta hedging (reuse `mm/delta_hedge.py`)
- [ ] Volatility regime switching (reuse `mm/volatility.py`)
- [ ] Inventory management (reuse `mm/inventory.py`)

### Phase 7: Multi-Strategy
- [ ] Run MM + Arbitrage simultaneously
- [ ] Portfolio optimization
- [ ] Cross-market correlation

---

## 🤝 Integration with Existing Bots

### Comparison with `market_maker_bot.py`

| Feature | Nautilus MM | Original MM |
|---------|-------------|-------------|
| Framework | Nautilus Trader | Custom |
| Performance | Rust core | Python |
| Backtesting | Built-in | Manual |
| Metrics | Auto | Manual |
| Complexity | Higher | Lower |
| Flexibility | Very High | Medium |

**Recommendation**: Start with Nautilus for institutional-grade features, fall back to original for simplicity.

### Running Both

```bash
# Terminal 1: Original MM bot
python -m polymarket_bot --market-maker

# Terminal 2: Nautilus MM bot (different assets)
python -m polymarket_bot.nautilus.run_nautilus --dry-run --assets sol
```

---

## 📝 License

Same as parent project (check root README).

## 🙏 Credits

- **Nautilus Trader**: https://github.com/nautechsystems/nautilus_trader
- **Polymarket API**: https://docs.polymarket.com/
- **Original Bot**: `polymarket_bot/market_maker_bot.py`

---

**Happy Trading! 🚀**
