# 🚀 Plano de Integração NautilusTrader - Market Maker Bot

**Objetivo**: Integrar NautilusTrader ao projeto mantendo compatibilidade com código existente, criando bot MM simples com bid/ask, cancel/replace, risk limits e suporte a mercados 15min do Polymarket.

**Data**: 2026-01-24
**Sessão**: claude/nautilus-trader-exploration-VcMbN

---

## 📋 Índice

1. [Visão Geral](#1-visão-geral)
2. [Arquitetura Proposta](#2-arquitetura-proposta)
3. [Estrutura de Diretórios](#3-estrutura-de-diretórios)
4. [Fase 1: Setup e Adapters](#fase-1-setup-e-adapters)
5. [Fase 2: Estratégia MM Simples](#fase-2-estratégia-mm-simples)
6. [Fase 3: Integração e Testes](#fase-3-integração-e-testes)
7. [Fase 4: Logs e Métricas](#fase-4-logs-e-métricas)
8. [Comandos de Execução](#comandos-de-execução)
9. [Evolução Futura](#evolução-futura)

---

## 1. Visão Geral

### 1.1 Princípios

- ✅ **Não quebrar o existente**: `market_maker_bot.py` continua funcionando
- ✅ **Isolamento**: Código Nautilus em `polymarket_bot/nautilus/`
- ✅ **Reutilização**: Aproveitar `markets.py`, `trading.py`, `config.py` existentes
- ✅ **Incremental**: Validar cada fase antes de avançar
- ✅ **Performance**: Rust core + Cython para latência baixa

### 1.2 Escopo da Implementação

**Bot MM Simples** (Fase 1-3):
- [x] Bid + Ask simultâneos
- [x] Cancel/Replace por threshold de preço
- [x] Risk limits (max_position, max_loss, max_orders)
- [x] Spread tracking
- [x] Suporte mercados 15min (abertura/fechamento automático)
- [x] Novos token_ids a cada rollover

**Fora do Escopo** (Futuro):
- [ ] Delta hedging avançado
- [ ] Volatility regime switching
- [ ] Multi-asset correlation
- [ ] ML-based pricing

---

## 2. Arquitetura Proposta

### 2.1 Diagrama de Componentes

```
┌─────────────────────────────────────────────────────────────┐
│                    NAUTILUS TRADER                          │
│  ┌────────────┐  ┌─────────────┐  ┌──────────────┐         │
│  │  Strategy  │──│ Risk Engine │──│ Order Engine │         │
│  │ (MM Basic) │  │  (Limits)   │  │ (Exec/Cancel)│         │
│  └────────────┘  └─────────────┘  └──────────────┘         │
│         │                 │                │                │
│         └─────────────────┴────────────────┘                │
│                          │                                  │
│                ┌─────────▼─────────┐                        │
│                │  Polymarket       │                        │
│                │  Data Adapter     │                        │
│                └─────────┬─────────┘                        │
│                          │                                  │
└──────────────────────────┼──────────────────────────────────┘
                           │
              ┌────────────▼────────────┐
              │  EXISTING COMPONENTS    │
              ├─────────────────────────┤
              │ markets.py (Market Mgr) │
              │ trading.py (Client)     │
              │ config.py (Settings)    │
              │ mm/order_manager.py     │
              └─────────────────────────┘
                           │
                ┌──────────▼──────────┐
                │  POLYMARKET API     │
                │  (CLOB REST/WS)     │
                └─────────────────────┘
```

### 2.2 Fluxo de Dados

```
1. MarketManager detecta novo mercado 15min
   │
   ▼
2. Nautilus Adapter cria Instrument
   │
   ▼
3. Strategy recebe OrderBook update
   │
   ▼
4. Strategy calcula bid/ask spread
   │
   ▼
5. Risk Engine valida limites
   │
   ▼
6. Order Engine envia para OrderManager
   │
   ▼
7. trading.py executa via Polymarket API
   │
   ▼
8. Fill event → Strategy atualiza posição
   │
   ▼
9. Se threshold atingido → Cancel/Replace
```

---

## 3. Estrutura de Diretórios

### 3.1 Nova Estrutura

```
snayderbot/
├── polymarket_bot/                    # EXISTENTE
│   ├── __init__.py
│   ├── config.py                      # Settings atuais
│   ├── trading.py                     # Cliente Polymarket
│   ├── markets.py                     # MarketManager 15min
│   ├── market_maker_bot.py            # Bot atual (mantido)
│   ├── mm/                            # Módulos MM atuais
│   │   ├── order_manager.py
│   │   ├── volatility.py
│   │   └── delta_hedge.py
│   │
│   └── nautilus/                      # ✨ NOVO - Integração Nautilus
│       ├── __init__.py
│       │
│       ├── adapters/                  # Adapters Polymarket
│       │   ├── __init__.py
│       │   ├── data.py                # PolymarketDataClient
│       │   ├── execution.py           # PolymarketExecutionClient
│       │   └── instruments.py         # Instrument definitions
│       │
│       ├── strategies/                # Estratégias Nautilus
│       │   ├── __init__.py
│       │   └── mm_basic.py            # MarketMakerBasicStrategy
│       │
│       ├── config/                    # Configs Nautilus
│       │   ├── __init__.py
│       │   ├── strategy.py            # Strategy config
│       │   └── risk.py                # Risk limits config
│       │
│       ├── core/                      # Core components
│       │   ├── __init__.py
│       │   ├── engine.py              # TradingEngine setup
│       │   └── market_sync.py         # Sync com MarketManager
│       │
│       └── run_nautilus.py            # Entry point Nautilus bot
│
├── data/                              # EXISTENTE (mantido)
├── config/                            # EXISTENTE (mantido)
├── src/                               # EXISTENTE (mantido)
└── requirements.txt                   # Adicionar nautilus_trader
```

### 3.2 Arquivos Criados (Total: ~12 arquivos)

#### Core (5 arquivos)
1. `polymarket_bot/nautilus/__init__.py`
2. `polymarket_bot/nautilus/core/__init__.py`
3. `polymarket_bot/nautilus/core/engine.py`
4. `polymarket_bot/nautilus/core/market_sync.py`
5. `polymarket_bot/nautilus/run_nautilus.py`

#### Adapters (4 arquivos)
6. `polymarket_bot/nautilus/adapters/__init__.py`
7. `polymarket_bot/nautilus/adapters/data.py`
8. `polymarket_bot/nautilus/adapters/execution.py`
9. `polymarket_bot/nautilus/adapters/instruments.py`

#### Strategies (2 arquivos)
10. `polymarket_bot/nautilus/strategies/__init__.py`
11. `polymarket_bot/nautilus/strategies/mm_basic.py`

#### Config (3 arquivos)
12. `polymarket_bot/nautilus/config/__init__.py`
13. `polymarket_bot/nautilus/config/strategy.py`
14. `polymarket_bot/nautilus/config/risk.py`

---

## Fase 1: Setup e Adapters

### Objetivo
Criar infraestrutura básica e adapters Polymarket para Nautilus.

### Tarefas

#### 1.1 Dependências

**Arquivo**: `requirements.txt`

```diff
+ nautilus_trader>=1.190.0  # Latest stable
+ msgspec>=0.18.0           # High-perf serialization (usado por Nautilus)
```

**Comandos**:
```bash
pip install nautilus_trader msgspec
```

#### 1.2 Adapter de Instrumentos

**Arquivo**: `polymarket_bot/nautilus/adapters/instruments.py`

**Responsabilidades**:
- Converter `Market` (markets.py) → `Instrument` (Nautilus)
- Criar instrument specs para YES/NO tokens
- Mapear token_id para InstrumentId

**Estrutura**:
```python
from nautilus_trader.model.instruments import BinaryOption
from nautilus_trader.model.identifiers import InstrumentId, Symbol, Venue
from ..markets import Market

VENUE = Venue("POLYMARKET")

def create_instrument_from_market(market: Market, outcome: str) -> BinaryOption:
    """
    Cria BinaryOption Nautilus a partir de Market Polymarket.

    Args:
        market: Market do markets.py
        outcome: "YES" ou "NO"

    Returns:
        BinaryOption instrument
    """
    # Symbol: BTC-UP-15MIN-YES ou BTC-UP-15MIN-NO
    symbol_str = f"{market.slug.upper()}-{outcome}"
    symbol = Symbol(symbol_str)
    instrument_id = InstrumentId(symbol, VENUE)

    return BinaryOption(
        id=instrument_id,
        raw_symbol=symbol,
        asset_class=AssetClass.ALTERNATIVE,  # Prediction market
        currency=Currency.from_str("USDC"),
        price_precision=4,  # $0.0001
        size_precision=2,   # 0.01 shares
        # ... outros campos
    )
```

**Campos importantes**:
- `expiration_ns`: Timestamp de fechamento do mercado (market.end_time)
- `strike_price`: Não aplicável (usar None)
- `option_kind`: CALL (YES sempre paga se ocorrer)
- `activation_ns`: Timestamp de abertura

#### 1.3 Data Adapter

**Arquivo**: `polymarket_bot/nautilus/adapters/data.py`

**Responsabilidades**:
- Buscar orderbook do Polymarket
- Converter para `OrderBookDeltas` / `QuoteTick`
- Detectar novos mercados 15min
- Streaming de updates (WebSocket futuro)

**Estrutura**:
```python
from nautilus_trader.adapters.base import DataClient
from nautilus_trader.model.data import QuoteTick, OrderBookDelta
from nautilus_trader.model.enums import BookAction
from nautilus_trader.common.component import MessageBus
from nautilus_trader.cache.cache import Cache

from ...trading import get_client
from ...markets import MarketManager

class PolymarketDataClient(DataClient):
    """
    Data adapter para Polymarket.

    Features:
    - Snapshot orderbook via REST
    - Auto-discovery mercados 15min
    - Quote ticks para bid/ask
    """

    def __init__(
        self,
        msgbus: MessageBus,
        cache: Cache,
        settings: dict,
    ):
        super().__init__(...)
        self._client = get_client(settings)
        self._market_manager = MarketManager(assets=settings.get('assets'))
        self._update_interval = 1.0  # 1s polling

    async def _connect(self):
        """Conecta ao Polymarket."""
        self._market_manager.discover_all()

    async def _subscribe_order_book_snapshots(
        self,
        instrument_id: InstrumentId,
        **kwargs
    ):
        """Subscreve orderbook snapshots."""
        # Mapear instrument_id → token_id
        token_id = self._get_token_id(instrument_id)

        # Task loop para polling
        asyncio.create_task(self._poll_orderbook(instrument_id, token_id))

    async def _poll_orderbook(self, instrument_id: InstrumentId, token_id: str):
        """Poll orderbook a cada N segundos."""
        while True:
            book = self._client.get_order_book(token_id)

            # Converter para QuoteTick
            tick = QuoteTick(
                instrument_id=instrument_id,
                bid_price=Price(book['best_bid'], precision=4),
                ask_price=Price(book['best_ask'], precision=4),
                bid_size=Quantity(book['bid_size'], precision=2),
                ask_size=Quantity(book['ask_size'], precision=2),
                ts_event=self._clock.timestamp_ns(),
                ts_init=self._clock.timestamp_ns(),
            )

            # Publicar no message bus
            self._msgbus.publish(topic=f"data.quotes.{instrument_id}", msg=tick)

            await asyncio.sleep(self._update_interval)

    def _handle_market_rollover(self):
        """Detecta rollover 15min e cria novos instruments."""
        if self._market_manager.refresh_if_needed():
            # Novos mercados detectados
            for asset, market in self._market_manager.markets.items():
                # Criar novos instruments YES/NO
                yes_inst = create_instrument_from_market(market, "YES")
                no_inst = create_instrument_from_market(market, "NO")

                # Adicionar ao cache
                self._cache.add_instrument(yes_inst)
                self._cache.add_instrument(no_inst)
```

**Pontos críticos**:
- **Rollover automático**: `_handle_market_rollover()` detecta novos token_ids
- **Polling vs WebSocket**: Começar com polling 1s, migrar para WS depois
- **Error handling**: Retry lógica para API failures

#### 1.4 Execution Adapter

**Arquivo**: `polymarket_bot/nautilus/adapters/execution.py`

**Responsabilidades**:
- Submit orders (BUY/SELL)
- Cancel orders
- Tracking order status (PENDING → FILLED/CANCELED)
- Position updates

**Estrutura**:
```python
from nautilus_trader.adapters.base import ExecutionClient
from nautilus_trader.model.orders import Order, LimitOrder
from nautilus_trader.model.events import OrderFilled, OrderCanceled
from nautilus_trader.execution.reports import OrderStatusReport

from ...mm.order_manager import OrderManager

class PolymarketExecutionClient(ExecutionClient):
    """
    Execution adapter para Polymarket.

    Features:
    - Submit limit orders
    - Cancel orders
    - Order status tracking
    """

    def __init__(
        self,
        msgbus: MessageBus,
        cache: Cache,
        settings: dict,
    ):
        super().__init__(...)
        self._order_manager = OrderManager(client=get_client(settings))
        self._active_orders = {}  # nautilus_order_id → polymarket_order_id

    async def _submit_order(self, command: SubmitOrder):
        """Submete ordem limit."""
        order: LimitOrder = command.order

        # Mapear instrument → token_id + market_id
        token_id = self._get_token_id(order.instrument_id)
        market_id = self._get_market_id(order.instrument_id)

        # Submit via OrderManager
        poly_order_id = await self._order_manager.submit_order(
            market_id=market_id,
            token=token_id,
            side="BUY" if order.side == OrderSide.BUY else "SELL",
            price=float(order.price),
            size=float(order.quantity),
            order_type="GTC",
        )

        if poly_order_id:
            self._active_orders[order.client_order_id] = poly_order_id

            # Gerar OrderAccepted event
            event = OrderAccepted(...)
            self._msgbus.publish(topic=f"events.order.{order.client_order_id}", msg=event)
        else:
            # Gerar OrderRejected
            event = OrderRejected(...)
            self._msgbus.publish(...)

    async def _cancel_order(self, command: CancelOrder):
        """Cancela ordem."""
        nautilus_id = command.client_order_id
        poly_id = self._active_orders.get(nautilus_id)

        if poly_id:
            success = await self._order_manager.cancel_order(poly_id)

            if success:
                event = OrderCanceled(...)
                self._msgbus.publish(...)
                del self._active_orders[nautilus_id]

    async def _check_order_status(self):
        """Poll order status (fills)."""
        # Buscar fills recentes
        fills = await self._get_recent_fills()

        for fill in fills:
            nautilus_id = self._find_nautilus_order_id(fill['order_id'])

            if nautilus_id:
                event = OrderFilled(
                    trader_id=self.trader_id,
                    strategy_id=...,
                    client_order_id=nautilus_id,
                    venue_order_id=VenueOrderId(fill['order_id']),
                    execution_id=ExecutionId(fill['trade_id']),
                    position_id=...,
                    order_side=...,
                    order_type=...,
                    last_qty=Quantity(fill['size']),
                    last_px=Price(fill['price']),
                    currency=Currency.from_str("USDC"),
                    commission=...,
                    ts_event=...,
                    ts_init=...,
                )

                self._msgbus.publish(...)
```

**Pontos críticos**:
- **Order ID mapping**: Nautilus ClientOrderId ↔ Polymarket order_id
- **Fill detection**: Polling de fills (1-5s interval)
- **Error recovery**: Handle API errors, resubmit if needed

---

## Fase 2: Estratégia MM Simples

### Objetivo
Criar estratégia Market Maker básica com bid/ask, cancel/replace e risk limits.

### Tarefas

#### 2.1 Risk Config

**Arquivo**: `polymarket_bot/nautilus/config/risk.py`

```python
from dataclasses import dataclass
from nautilus_trader.risk.config import RiskEngineConfig

@dataclass
class MarketMakerRiskConfig:
    """
    Risk limits para Market Maker.
    """
    # Position limits
    max_position_usd: float = 100.0       # Max $100 por mercado
    max_total_exposure_usd: float = 500.0  # Max $500 total
    max_orders_per_side: int = 1          # Apenas 1 bid + 1 ask

    # Loss limits
    max_loss_per_market: float = 10.0     # Stop se perder $10 em um mercado
    max_daily_loss: float = 50.0          # Stop se perder $50 no dia

    # Spread limits
    min_spread_pct: float = 0.01          # Min 1% spread (anti-loss)
    max_spread_pct: float = 0.10          # Max 10% spread (liquidez)

    # Cancel/Replace
    requote_threshold_pct: float = 0.005  # Re-quote se preço move 0.5%

    def to_nautilus_config(self) -> RiskEngineConfig:
        """Converte para RiskEngineConfig do Nautilus."""
        return RiskEngineConfig(
            max_order_submit_rate="100/1s",  # Max 100 orders/s
            max_notional_per_order={"USDC": self.max_position_usd},
        )
```

#### 2.2 Strategy Config

**Arquivo**: `polymarket_bot/nautilus/config/strategy.py`

```python
from dataclasses import dataclass

@dataclass
class MarketMakerStrategyConfig:
    """
    Configuração da estratégia MM.
    """
    # Spread
    base_spread_pct: float = 0.02         # 2% base spread

    # Sizing
    order_size_usd: float = 10.0          # $10 por ordem

    # Timing
    quote_update_interval_s: float = 5.0  # Re-quote a cada 5s

    # Assets
    assets: list[str] = None              # ["btc", "eth", "sol"]

    def __post_init__(self):
        if self.assets is None:
            self.assets = ["btc", "eth", "sol"]
```

#### 2.3 Estratégia MM

**Arquivo**: `polymarket_bot/nautilus/strategies/mm_basic.py`

**Estrutura completa**:

```python
from decimal import Decimal
from nautilus_trader.trading.strategy import Strategy
from nautilus_trader.model.data import QuoteTick
from nautilus_trader.model.orders import LimitOrder
from nautilus_trader.model.identifiers import InstrumentId
from nautilus_trader.model.enums import OrderSide, TimeInForce
from nautilus_trader.model.events import OrderFilled

from ..config.strategy import MarketMakerStrategyConfig
from ..config.risk import MarketMakerRiskConfig


class MarketMakerBasicStrategy(Strategy):
    """
    Market Maker Básico - Bid/Ask com Cancel/Replace.

    Lógica:
    1. Recebe QuoteTick (best_bid/best_ask)
    2. Calcula nosso bid/ask com spread
    3. Valida risk limits
    4. Submit bid + ask
    5. Se preço move > threshold → Cancel/Replace

    Risk limits:
    - Max position per market
    - Max total exposure
    - Max loss per market
    """

    def __init__(self, config: MarketMakerStrategyConfig, risk_config: MarketMakerRiskConfig):
        super().__init__()
        self.config = config
        self.risk = risk_config

        # State
        self._active_quotes = {}  # instrument_id → {"bid": Order, "ask": Order}
        self._last_mid_prices = {}  # instrument_id → Decimal
        self._positions_usd = {}  # instrument_id → float (signed)

    def on_start(self):
        """Callback quando strategy inicia."""
        self.log.info("MarketMakerBasicStrategy started")

        # Subscribe orderbook de todos assets
        for asset in self.config.assets:
            # YES token
            yes_id = InstrumentId.from_str(f"{asset.upper()}-15MIN-YES.POLYMARKET")
            self.subscribe_quote_ticks(yes_id)

            # NO token (opcional - por enquanto focar só YES)
            # no_id = InstrumentId.from_str(f"{asset.upper()}-15MIN-NO.POLYMARKET")
            # self.subscribe_quote_ticks(no_id)

    def on_quote_tick(self, tick: QuoteTick):
        """
        Callback quando recebe quote tick (orderbook update).

        Flow:
        1. Calculate mid price
        2. Check if should requote (threshold)
        3. Cancel old quotes
        4. Calculate new bid/ask
        5. Validate risk
        6. Submit new quotes
        """
        instrument_id = tick.instrument_id

        # 1. Calculate mid
        mid = (tick.bid_price + tick.ask_price) / 2
        last_mid = self._last_mid_prices.get(instrument_id)

        # 2. Check requote threshold
        if last_mid and not self._should_requote(mid, last_mid):
            return  # Preço não moveu suficiente

        self._last_mid_prices[instrument_id] = mid

        # 3. Cancel old quotes
        self._cancel_quotes(instrument_id)

        # 4. Calculate new bid/ask
        spread = self.config.base_spread_pct
        bid_price = mid * (1 - spread / 2)
        ask_price = mid * (1 + spread / 2)

        # Validar spread mínimo/máximo
        if not self._validate_spread(bid_price, ask_price):
            self.log.warning(f"Spread fora dos limites: {instrument_id}")
            return

        # 5. Validate risk limits
        if not self._validate_risk_limits(instrument_id):
            self.log.warning(f"Risk limits exceeded: {instrument_id}")
            return

        # 6. Submit bid + ask
        self._submit_quotes(instrument_id, bid_price, ask_price)

    def on_order_filled(self, event: OrderFilled):
        """
        Callback quando ordem é executada.

        Atualiza position tracking.
        """
        instrument_id = event.instrument_id

        # Update position
        if event.order_side == OrderSide.BUY:
            self._positions_usd[instrument_id] = (
                self._positions_usd.get(instrument_id, 0.0)
                + float(event.last_qty) * float(event.last_px)
            )
        else:
            self._positions_usd[instrument_id] = (
                self._positions_usd.get(instrument_id, 0.0)
                - float(event.last_qty) * float(event.last_px)
            )

        # Log
        self.log.info(
            f"FILL: {instrument_id} {event.order_side} "
            f"{event.last_qty} @ {event.last_px} | "
            f"Position: ${self._positions_usd[instrument_id]:.2f}"
        )

        # Check loss limits
        if abs(self._positions_usd[instrument_id]) > self.risk.max_loss_per_market:
            self.log.error(f"Max loss reached on {instrument_id}, stopping")
            self.stop()

    def _should_requote(self, current_mid: Decimal, last_mid: Decimal) -> bool:
        """Verifica se deve re-quotar baseado em threshold."""
        move_pct = abs((current_mid - last_mid) / last_mid)
        return move_pct >= Decimal(str(self.risk.requote_threshold_pct))

    def _validate_spread(self, bid: Decimal, ask: Decimal) -> bool:
        """Valida se spread está dentro dos limites."""
        spread_pct = (ask - bid) / ((ask + bid) / 2)
        return (
            Decimal(str(self.risk.min_spread_pct))
            <= spread_pct
            <= Decimal(str(self.risk.max_spread_pct))
        )

    def _validate_risk_limits(self, instrument_id: InstrumentId) -> bool:
        """Valida risk limits antes de quotar."""
        # Check position limit
        current_pos = abs(self._positions_usd.get(instrument_id, 0.0))
        if current_pos >= self.risk.max_position_usd:
            return False

        # Check total exposure
        total_exposure = sum(abs(p) for p in self._positions_usd.values())
        if total_exposure >= self.risk.max_total_exposure_usd:
            return False

        # Check max orders
        active = self._active_quotes.get(instrument_id, {})
        if len(active) >= self.risk.max_orders_per_side * 2:  # bid + ask
            return False

        return True

    def _cancel_quotes(self, instrument_id: InstrumentId):
        """Cancela quotes ativos."""
        active = self._active_quotes.get(instrument_id, {})

        for side, order in active.items():
            if order and order.is_open:
                self.cancel_order(order)

        self._active_quotes[instrument_id] = {}

    def _submit_quotes(self, instrument_id: InstrumentId, bid: Decimal, ask: Decimal):
        """Submete bid + ask."""
        instrument = self.cache.instrument(instrument_id)

        # Calculate size (USD → shares)
        # size = order_size_usd / price
        bid_size = self.config.order_size_usd / float(bid)
        ask_size = self.config.order_size_usd / float(ask)

        # Round to precision
        bid_size = round(bid_size, instrument.size_precision)
        ask_size = round(ask_size, instrument.size_precision)

        # Create BID order
        bid_order = self.order_factory.limit(
            instrument_id=instrument_id,
            order_side=OrderSide.BUY,
            quantity=Quantity(bid_size, precision=instrument.size_precision),
            price=Price(bid, precision=instrument.price_precision),
            time_in_force=TimeInForce.GTC,
        )

        # Create ASK order
        ask_order = self.order_factory.limit(
            instrument_id=instrument_id,
            order_side=OrderSide.SELL,
            quantity=Quantity(ask_size, precision=instrument.size_precision),
            price=Price(ask, precision=instrument.price_precision),
            time_in_force=TimeInForce.GTC,
        )

        # Submit
        self.submit_order(bid_order)
        self.submit_order(ask_order)

        # Track
        self._active_quotes[instrument_id] = {
            "bid": bid_order,
            "ask": ask_order,
        }

        # Log
        self.log.info(
            f"QUOTE: {instrument_id} BID {bid} x {bid_size} | ASK {ask} x {ask_size}"
        )

    def on_stop(self):
        """Callback quando strategy para."""
        # Cancel all quotes
        for instrument_id in list(self._active_quotes.keys()):
            self._cancel_quotes(instrument_id)

        self.log.info("MarketMakerBasicStrategy stopped")
```

**Features implementadas**:
- ✅ Bid + Ask simultâneos
- ✅ Cancel/Replace por threshold (0.5% move)
- ✅ Risk limits (max_position, max_loss, max_orders)
- ✅ Spread validation (min/max)
- ✅ Position tracking
- ✅ Auto-stop on max loss

---

## Fase 3: Integração e Testes

### Objetivo
Conectar estratégia Nautilus com componentes existentes (MarketManager, OrderManager).

### Tarefas

#### 3.1 Market Sync

**Arquivo**: `polymarket_bot/nautilus/core/market_sync.py`

**Responsabilidade**: Sincronizar `MarketManager` (15min rollover) com Nautilus instruments.

```python
import asyncio
from nautilus_trader.cache.cache import Cache
from ...markets import MarketManager
from ..adapters.instruments import create_instrument_from_market

class MarketSynchronizer:
    """
    Sincroniza MarketManager com Nautilus Cache.

    Detecta:
    - Novos mercados 15min (rollover)
    - Mercados fechados
    - Atualiza instruments no cache
    """

    def __init__(self, market_manager: MarketManager, cache: Cache):
        self._market_manager = market_manager
        self._cache = cache
        self._active_markets = set()  # market_ids ativos

    async def run(self, interval: float = 10.0):
        """Loop de sincronização."""
        while True:
            # Check for rollover
            if self._market_manager.refresh_if_needed():
                await self._handle_rollover()

            await asyncio.sleep(interval)

    async def _handle_rollover(self):
        """Trata rollover de mercados."""
        current_markets = set(self._market_manager.markets.keys())

        # Novos mercados
        new_markets = current_markets - self._active_markets

        for asset in new_markets:
            market = self._market_manager.markets[asset]

            # Criar instruments YES/NO
            yes_inst = create_instrument_from_market(market, "YES")
            no_inst = create_instrument_from_market(market, "NO")

            # Adicionar ao cache
            self._cache.add_instrument(yes_inst)
            self._cache.add_instrument(no_inst)

            print(f"✓ Novo mercado: {asset} - {market.slug}")

        # Mercados fechados
        closed_markets = self._active_markets - current_markets
        for asset in closed_markets:
            print(f"✗ Mercado fechado: {asset}")

        self._active_markets = current_markets
```

#### 3.2 Trading Engine

**Arquivo**: `polymarket_bot/nautilus/core/engine.py`

**Responsabilidade**: Setup do TradingEngine Nautilus com todos componentes.

```python
from nautilus_trader.trading.trader import Trader
from nautilus_trader.config import TradingNodeConfig, StrategyConfig
from nautilus_trader.cache.cache import Cache
from nautilus_trader.common.component import MessageBus

from ..adapters.data import PolymarketDataClient
from ..adapters.execution import PolymarketExecutionClient
from ..strategies.mm_basic import MarketMakerBasicStrategy
from ..config.strategy import MarketMakerStrategyConfig
from ..config.risk import MarketMakerRiskConfig
from ...config import load_settings

def create_trading_engine(dry_run: bool = True):
    """
    Cria TradingEngine Nautilus configurado.

    Args:
        dry_run: Se True, roda em modo simulação

    Returns:
        Trader instance
    """
    # Load settings existentes
    settings = load_settings()

    # Strategy config
    strategy_config = MarketMakerStrategyConfig(
        base_spread_pct=float(getattr(settings, 'mm_base_spread', 0.02)),
        order_size_usd=float(settings.order_size),
        assets=settings.asset_list,
    )

    # Risk config
    risk_config = MarketMakerRiskConfig(
        max_position_usd=float(getattr(settings, 'mm_max_position', 100.0)),
        max_total_exposure_usd=500.0,
    )

    # Create node config
    node_config = TradingNodeConfig(
        trader_id="POLYMARKET-MM-001",
        cache_database=None,  # In-memory cache (por enquanto)
        risk_engine=risk_config.to_nautilus_config(),
    )

    # Create message bus and cache
    msgbus = MessageBus(...)
    cache = Cache(...)

    # Create adapters
    data_client = PolymarketDataClient(
        msgbus=msgbus,
        cache=cache,
        settings=settings.__dict__,
    )

    exec_client = PolymarketExecutionClient(
        msgbus=msgbus,
        cache=cache,
        settings=settings.__dict__,
    )

    # Create strategy
    strategy = MarketMakerBasicStrategy(
        config=strategy_config,
        risk_config=risk_config,
    )

    # Create trader
    trader = Trader(
        msgbus=msgbus,
        cache=cache,
        portfolio=...,
        data_engine=...,
        risk_engine=...,
        exec_engine=...,
        strategies=[strategy],
    )

    # Add clients
    trader.add_data_client(data_client)
    trader.add_exec_client(exec_client)

    return trader
```

#### 3.3 Entry Point

**Arquivo**: `polymarket_bot/nautilus/run_nautilus.py`

```python
import asyncio
import logging
from .core.engine import create_trading_engine
from .core.market_sync import MarketSynchronizer
from ..markets import MarketManager
from ..config import load_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

async def main():
    """Entry point Nautilus MM Bot."""
    print("=" * 70)
    print("NAUTILUS TRADER - MARKET MAKER BOT")
    print("=" * 70)

    # Load settings
    settings = load_settings()

    # Create trading engine
    trader = create_trading_engine(dry_run=settings.dry_run)

    # Create market synchronizer
    market_manager = MarketManager(assets=settings.asset_list)
    sync = MarketSynchronizer(market_manager, trader.cache)

    # Start components
    print("\n✓ Starting Nautilus engine...")
    await trader.start()

    print("✓ Starting market synchronizer...")
    sync_task = asyncio.create_task(sync.run(interval=10.0))

    print("✓ Bot running. Press Ctrl+C to stop.\n")

    try:
        # Keep running
        await asyncio.Event().wait()
    except KeyboardInterrupt:
        print("\n\n✗ Stopping bot...")
    finally:
        sync_task.cancel()
        await trader.stop()
        print("✓ Stopped.\n")

if __name__ == "__main__":
    asyncio.run(main())
```

#### 3.4 Test Script

**Arquivo**: `test_nautilus_mm.py` (root do projeto)

```python
"""
Test script para validar integração Nautilus.

Usage:
    python test_nautilus_mm.py --dry-run
    python test_nautilus_mm.py --live  # CUIDADO!
"""
import sys
import asyncio

# Adicionar polymarket_bot ao path
sys.path.insert(0, '.')

from polymarket_bot.nautilus.run_nautilus import main

if __name__ == "__main__":
    asyncio.run(main())
```

---

## Fase 4: Logs e Métricas

### Objetivo
Validar fluxo Nautilus com logs estruturados e métricas básicas.

### Tarefas

#### 4.1 Logging Integration

Reutilizar `polymarket_bot/fast_logger.py` para logs JSONL:

```python
# Em MarketMakerBasicStrategy.on_order_filled()

from ...fast_logger import FastTradeLogger

class MarketMakerBasicStrategy(Strategy):
    def __init__(self, ...):
        # ...
        self._logger = FastTradeLogger(log_dir="logs/nautilus", format="jsonl")

    def on_order_filled(self, event: OrderFilled):
        # Log fill
        self._logger.log_event("fill", {
            "instrument": str(event.instrument_id),
            "side": str(event.order_side),
            "price": float(event.last_px),
            "size": float(event.last_qty),
            "position_usd": self._positions_usd.get(event.instrument_id, 0.0),
        })
```

#### 4.2 Métricas Nautilus

Nautilus tem métricas built-in via `PerformanceAnalyzer`:

```python
# Em run_nautilus.py, ao final

async def main():
    # ...
    try:
        await asyncio.Event().wait()
    finally:
        # Printar métricas
        print("\n" + "=" * 70)
        print("PERFORMANCE SUMMARY")
        print("=" * 70)

        analyzer = trader.analyzer

        print(f"Total trades:    {analyzer.total_trades}")
        print(f"Win rate:        {analyzer.win_rate:.1%}")
        print(f"PnL:             ${analyzer.realized_pnl:.2f}")
        print(f"Sharpe:          {analyzer.sharpe_ratio:.2f}")
        print(f"Max drawdown:    ${analyzer.max_drawdown:.2f}")
        print("=" * 70)

        await trader.stop()
```

#### 4.3 Dashboard (Futuro)

Para visualização real-time (Fase 5):
- Grafana + Prometheus
- Nautilus tem exporters para métricas
- Reutilizar `polymarket_bot/statistics.py` para análise offline

---

## Comandos de Execução

### Setup Inicial

```bash
# 1. Instalar dependências
pip install nautilus_trader msgspec

# 2. Validar imports
python -c "import nautilus_trader; print(nautilus_trader.__version__)"

# 3. Criar estrutura de pastas
mkdir -p polymarket_bot/nautilus/{adapters,strategies,config,core}
```

### Rodar Bot Nautilus

```bash
# Modo DRY-RUN (simulação)
python -m polymarket_bot.nautilus.run_nautilus

# Ou usando test script
python test_nautilus_mm.py --dry-run

# Modo LIVE (cuidado!)
# Editar .env: DRY_RUN=false
python -m polymarket_bot.nautilus.run_nautilus
```

### Rodar Bot Atual (sem Nautilus)

```bash
# Bot MM original (continua funcionando)
python -m polymarket_bot --market-maker

# Ou via script
./run_bot2.sh
```

### Logs

```bash
# Logs Nautilus
tail -f logs/nautilus/trades_*.jsonl

# Logs bot original
tail -f logs/trades_*.jsonl
```

---

## Evolução Futura

### Fase 5: Otimizações (após validação)

1. **WebSocket Streaming**
   - Trocar polling por WS real-time
   - Usar `wss_market.py` existente

2. **Backtesting**
   - Converter dados históricos (`data/processed/`)
   - Rodar BacktestEngine com MM strategy
   - Comparar com backtest atual

3. **Performance**
   - Compilar partes críticas com Cython
   - Profile latency (target: < 10ms order → API)

### Fase 6: Estratégias Avançadas

1. **Delta Hedging**
   - Reutilizar `mm/delta_hedge.py`
   - Integrar como RiskComponent

2. **Volatility Regime**
   - Reutilizar `mm/volatility.py`
   - Ajustar spread dinamicamente

3. **Inventory Management**
   - Reutilizar `mm/inventory.py`
   - Skew quotes baseado em posição

### Fase 7: Multi-Strategy

```python
# Rodar MM + Arbitrage simultâneos
trader = Trader(strategies=[
    MarketMakerBasicStrategy(...),
    ArbitrageStrategy(...),  # Bot 1 atual
])
```

---

## Checklist de Implementação

### Fase 1: Setup e Adapters
- [ ] Instalar nautilus_trader
- [ ] Criar estrutura de pastas
- [ ] `adapters/instruments.py` - Instrument mapping
- [ ] `adapters/data.py` - Data client (orderbook)
- [ ] `adapters/execution.py` - Execution client (orders)

### Fase 2: Estratégia MM
- [ ] `config/risk.py` - Risk limits
- [ ] `config/strategy.py` - Strategy params
- [ ] `strategies/mm_basic.py` - MM strategy
- [ ] Testar strategy standalone

### Fase 3: Integração
- [ ] `core/market_sync.py` - Market rollover sync
- [ ] `core/engine.py` - Trading engine setup
- [ ] `run_nautilus.py` - Entry point
- [ ] `test_nautilus_mm.py` - Test script

### Fase 4: Logs e Métricas
- [ ] Integrar FastTradeLogger
- [ ] Performance summary
- [ ] Validar fluxo completo

### Validação Final
- [ ] Rodar dry-run por 1h (3-4 rollovers)
- [ ] Verificar logs JSONL
- [ ] Conferir métricas (PnL, fills, cancels)
- [ ] Comparar com bot atual

---

## Riscos e Mitigações

| Risco | Impacto | Mitigação |
|-------|---------|-----------|
| Curva de aprendizado Nautilus | Alto | Começar com strategy simples, documentar bem |
| Bugs no adapter | Alto | Testes extensivos em dry-run, logs detalhados |
| Performance ruim (latency) | Médio | Profile early, otimizar hot paths |
| Incompatibilidade com código atual | Baixo | Isolamento em `nautilus/`, interfaces claras |
| Rollover 15min não sincronizar | Médio | MarketSynchronizer com retry logic |

---

## Próximos Passos Imediatos

1. **Criar branch Git**
   ```bash
   git checkout -b feature/nautilus-integration
   ```

2. **Instalar dependências**
   ```bash
   pip install nautilus_trader msgspec
   ```

3. **Criar estrutura de pastas**
   ```bash
   mkdir -p polymarket_bot/nautilus/{adapters,strategies,config,core}
   touch polymarket_bot/nautilus/__init__.py
   ```

4. **Implementar Fase 1** (Adapters)
   - Começar por `instruments.py` (mais simples)
   - Depois `data.py` (polling orderbook)
   - Por último `execution.py` (mais complexo)

5. **Testar incrementalmente**
   - Cada arquivo criado → test import
   - Cada adapter → test standalone
   - Só integrar quando validado

---

## Conclusão

Este plano implementa **NautilusTrader** de forma incremental e segura:

✅ **Sem quebrar código existente** (isolado em `nautilus/`)
✅ **Reutiliza componentes** (markets.py, trading.py, mm/)
✅ **Validação iterativa** (4 fases bem definidas)
✅ **Preparado para evolução** (arquitetura extensível)

**Tempo estimado**:
- Fase 1-2: 3-5 dias
- Fase 3-4: 2-3 dias
- **Total**: 1 semana para MVP funcional

**Pronto para começar?** 🚀

---

**Autor**: Claude
**Versão**: 1.0
**Data**: 2026-01-24
