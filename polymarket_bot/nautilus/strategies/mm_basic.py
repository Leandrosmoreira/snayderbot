"""
Basic Market Maker strategy for Polymarket.

Features:
- Bid + Ask quotes around mid price
- Cancel/Replace on price threshold
- Risk limits (position, loss, orders)
- Spread tracking and validation
"""

import time
from decimal import Decimal
from typing import Dict, Optional
from collections import defaultdict

from nautilus_trader.trading.strategy import Strategy
from nautilus_trader.model.data import QuoteTick
from nautilus_trader.model.orders import LimitOrder
from nautilus_trader.model.identifiers import InstrumentId
from nautilus_trader.model.enums import OrderSide, TimeInForce, OrderType
from nautilus_trader.model.events import OrderFilled, OrderCanceled, OrderRejected, OrderAccepted
from nautilus_trader.model.objects import Price, Quantity
from nautilus_trader.common.enums import LogColor

from ..config.strategy import MarketMakerStrategyConfig
from ..config.risk import MarketMakerRiskConfig
from ...fast_logger import FastTradeLogger


class MarketMakerBasicStrategy(Strategy):
    """
    Basic Market Maker strategy with bid/ask quotes.

    Logic:
    1. Subscribe to QuoteTicks for configured instruments
    2. On each tick, calculate mid price
    3. Check if price moved enough to requote (threshold)
    4. Calculate bid/ask with spread
    5. Validate risk limits
    6. Cancel old quotes and submit new ones
    7. Track fills and update positions
    8. Stop if loss limits exceeded

    Risk Management:
    - Max position per market
    - Max total exposure
    - Max loss per market
    - Spread validation (min/max)
    - Order count limits
    """

    def __init__(
        self,
        config: MarketMakerStrategyConfig,
        risk_config: MarketMakerRiskConfig,
    ):
        """
        Initialize Market Maker strategy.

        Args:
            config: Strategy configuration
            risk_config: Risk limits configuration
        """
        super().__init__()

        self.config = config
        self.risk = risk_config

        # ==================== State Tracking ====================

        # Last mid prices: {instrument_id: Decimal}
        self._last_mid_prices: Dict[InstrumentId, Decimal] = {}

        # Last quote times: {instrument_id: float (timestamp)}
        self._last_quote_times: Dict[InstrumentId, float] = {}

        # Active quotes: {instrument_id: {"bid": Order, "ask": Order}}
        self._active_quotes: Dict[InstrumentId, Dict[str, LimitOrder]] = {}

        # Position tracking (USD): {instrument_id: float (signed, positive=long)}
        self._positions_usd: Dict[InstrumentId, float] = defaultdict(float)

        # PnL tracking: {instrument_id: float}
        self._pnl_per_market: Dict[InstrumentId, float] = defaultdict(float)
        self._daily_pnl: float = 0.0

        # Stats
        self._total_quotes_sent: int = 0
        self._total_fills: int = 0
        self._total_requotes: int = 0

        # Fast logger for JSONL logs
        self._trade_logger = FastTradeLogger(log_dir="logs/nautilus", format="jsonl")

    # ==================== Lifecycle Callbacks ====================

    def on_start(self):
        """
        Called when strategy starts.

        Subscribe to QuoteTicks for all configured instruments.
        """
        self.log.info("=" * 70, color=LogColor.BLUE)
        self.log.info("MARKET MAKER BASIC STRATEGY - STARTING", color=LogColor.BLUE)
        self.log.info("=" * 70, color=LogColor.BLUE)

        # Log configuration
        self.log.info(f"Assets: {', '.join(self.config.assets)}")
        self.log.info(f"Base spread: {self.config.base_spread_pct * 100:.1f}%")
        self.log.info(f"Order size: ${self.config.order_size_usd:.2f}")
        self.log.info(f"Max position: ${self.risk.max_position_usd:.2f}")
        self.log.info(f"Requote threshold: {self.risk.requote_threshold_pct * 100:.2f}%")

        # Get all instruments from cache
        instruments = self.cache.instruments(venue=self.venue)

        if not instruments:
            self.log.warning("No instruments found in cache!")
            return

        # Filter by configured assets and outcome
        subscribed_count = 0

        for instrument in instruments:
            inst_id = instrument.id

            # Check if matches our assets
            matches_asset = any(
                asset.upper() in str(inst_id) for asset in self.config.assets
            )

            # Check if matches outcome focus
            matches_outcome = (
                self.config.focus_outcome == "BOTH"
                or self.config.focus_outcome in str(inst_id)
            )

            if matches_asset and matches_outcome:
                # Subscribe to quote ticks
                self.subscribe_quote_ticks(inst_id)
                subscribed_count += 1

                self.log.info(
                    f"Subscribed: {inst_id}",
                    color=LogColor.GREEN,
                )

                # Initialize state
                self._active_quotes[inst_id] = {}

        self.log.info(f"\nSubscribed to {subscribed_count} instruments")
        self.log.info("=" * 70 + "\n", color=LogColor.BLUE)

    def on_stop(self):
        """
        Called when strategy stops.

        Cancel all active quotes.
        """
        self.log.info("\n" + "=" * 70, color=LogColor.YELLOW)
        self.log.info("MARKET MAKER BASIC STRATEGY - STOPPING", color=LogColor.YELLOW)
        self.log.info("=" * 70, color=LogColor.YELLOW)

        # Cancel all quotes
        for inst_id in list(self._active_quotes.keys()):
            self._cancel_quotes(inst_id)

        # Stop logger
        self._trade_logger.stop()

        # Print summary
        self._print_summary()

        # Log file location
        stats = self._trade_logger.get_stats()
        self.log.info(f"\nLogs saved to: {stats['trades_file']}")

        self.log.info("=" * 70 + "\n", color=LogColor.YELLOW)

    # ==================== Data Callbacks ====================

    def on_quote_tick(self, tick: QuoteTick):
        """
        Called when quote tick (best bid/ask) is received.

        This is the main entry point for the strategy logic.

        Flow:
        1. Calculate mid price
        2. Check if should requote (threshold or interval)
        3. Cancel old quotes
        4. Calculate new bid/ask
        5. Validate risk limits
        6. Submit new quotes
        """
        instrument_id = tick.instrument_id

        # Calculate mid price
        mid = (tick.bid_price + tick.ask_price) / Decimal("2")
        last_mid = self._last_mid_prices.get(instrument_id)

        # Check if should requote
        should_requote = self._should_requote(instrument_id, mid, last_mid)

        if not should_requote:
            return  # No action needed

        # Update last mid price
        self._last_mid_prices[instrument_id] = mid

        # Cancel old quotes
        self._cancel_quotes(instrument_id)

        # Calculate new quotes
        bid_price, ask_price = self._calculate_quotes(mid)

        # Validate spread
        if not self._validate_spread(bid_price, ask_price):
            self.log.warning(
                f"Invalid spread for {instrument_id}: "
                f"bid={bid_price}, ask={ask_price}"
            )
            return

        # Validate risk limits
        if not self._validate_risk_limits(instrument_id):
            self.log.warning(f"Risk limits exceeded for {instrument_id}")
            return

        # Submit quotes
        self._submit_quotes(instrument_id, bid_price, ask_price)

        # Update stats
        self._total_requotes += 1
        self._last_quote_times[instrument_id] = time.time()

    # ==================== Order Callbacks ====================

    def on_order_filled(self, event: OrderFilled):
        """
        Called when order is filled.

        Update position tracking and check loss limits.
        """
        instrument_id = event.instrument_id

        # Update position (USD notional)
        fill_value = float(event.last_qty) * float(event.last_px)

        if event.order_side == OrderSide.BUY:
            self._positions_usd[instrument_id] += fill_value
        else:  # SELL
            self._positions_usd[instrument_id] -= fill_value

        # Update stats
        self._total_fills += 1

        # Log fill
        self.log.info(
            f"FILL: {instrument_id.symbol} {event.order_side} "
            f"{event.last_qty} @ {event.last_px} | "
            f"Position: ${self._positions_usd[instrument_id]:.2f}",
            color=LogColor.GREEN,
        )

        # Log to JSONL
        self._trade_logger.log_event("fill", {
            "instrument": str(instrument_id.symbol),
            "side": str(event.order_side),
            "price": float(event.last_px),
            "size": float(event.last_qty),
            "value_usd": fill_value,
            "position_usd": self._positions_usd[instrument_id],
        })

        # Check loss limits
        position_abs = abs(self._positions_usd[instrument_id])

        if position_abs > self.risk.max_loss_per_market:
            self.log.error(
                f"Max loss reached on {instrument_id}: ${position_abs:.2f}",
                color=LogColor.RED,
            )
            # Stop quoting this market
            self._cancel_quotes(instrument_id)
            # TODO: Could implement partial shutdown per market

    def on_order_accepted(self, event: OrderAccepted):
        """Called when order is accepted by exchange."""
        # Just log for now
        self.log.debug(f"Order accepted: {event.client_order_id}")

    def on_order_rejected(self, event: OrderRejected):
        """Called when order is rejected."""
        self.log.error(
            f"Order rejected: {event.client_order_id} - {event.reason}",
            color=LogColor.RED,
        )

    def on_order_canceled(self, event: OrderCanceled):
        """Called when order is canceled."""
        self.log.debug(f"Order canceled: {event.client_order_id}")

    # ==================== Helper Methods ====================

    def _should_requote(
        self,
        instrument_id: InstrumentId,
        current_mid: Decimal,
        last_mid: Optional[Decimal],
    ) -> bool:
        """
        Check if should requote based on threshold or time interval.

        Args:
            instrument_id: Instrument to check
            current_mid: Current mid price
            last_mid: Last mid price

        Returns:
            True if should requote
        """
        # No active quotes - always quote
        if not self._active_quotes.get(instrument_id):
            return True

        # Price moved enough?
        if last_mid:
            move_pct = abs((current_mid - last_mid) / last_mid)
            if move_pct >= Decimal(str(self.risk.requote_threshold_pct)):
                return True

        # Time-based requote
        last_quote_time = self._last_quote_times.get(instrument_id, 0)
        time_since_quote = time.time() - last_quote_time

        if time_since_quote >= self.config.quote_update_interval_s:
            return True

        # Check quote staleness
        if time_since_quote >= self.config.max_quote_staleness_s:
            self.log.warning(f"Quotes stale for {instrument_id}, forcing refresh")
            return True

        return False

    def _calculate_quotes(self, mid: Decimal) -> tuple[Decimal, Decimal]:
        """
        Calculate bid and ask prices around mid price.

        Args:
            mid: Mid price

        Returns:
            Tuple of (bid_price, ask_price)
        """
        spread = Decimal(str(self.config.base_spread_pct))

        # Simple symmetric spread
        bid_price = mid * (Decimal("1") - spread / Decimal("2"))
        ask_price = mid * (Decimal("1") + spread / Decimal("2"))

        # Ensure bid < ask
        if bid_price >= ask_price:
            # Fallback: force minimum spread
            half_min = Decimal(str(self.risk.min_spread_pct)) / Decimal("2")
            bid_price = mid * (Decimal("1") - half_min)
            ask_price = mid * (Decimal("1") + half_min)

        # Clamp to valid range [0.01, 0.99]
        bid_price = max(Decimal("0.01"), min(Decimal("0.99"), bid_price))
        ask_price = max(Decimal("0.01"), min(Decimal("0.99"), ask_price))

        # Round to precision
        bid_price = round(bid_price, 4)
        ask_price = round(ask_price, 4)

        return bid_price, ask_price

    def _validate_spread(self, bid: Decimal, ask: Decimal) -> bool:
        """
        Validate that spread is within configured limits.

        Args:
            bid: Bid price
            ask: Ask price

        Returns:
            True if spread is valid
        """
        if bid >= ask:
            return False

        mid = (bid + ask) / Decimal("2")
        spread_pct = (ask - bid) / mid

        min_spread = Decimal(str(self.risk.min_spread_pct))
        max_spread = Decimal(str(self.risk.max_spread_pct))

        return min_spread <= spread_pct <= max_spread

    def _validate_risk_limits(self, instrument_id: InstrumentId) -> bool:
        """
        Validate risk limits before quoting.

        Checks:
        - Position limit per market
        - Total exposure limit
        - Max orders per side

        Args:
            instrument_id: Instrument to check

        Returns:
            True if within limits
        """
        # Check position limit
        current_pos = abs(self._positions_usd.get(instrument_id, 0.0))
        if current_pos >= self.risk.max_position_usd:
            return False

        # Check total exposure
        total_exposure = sum(abs(p) for p in self._positions_usd.values())
        if total_exposure >= self.risk.max_total_exposure_usd:
            return False

        # Check max orders (we always submit 1 bid + 1 ask, so check if we have < 2)
        active = self._active_quotes.get(instrument_id, {})
        if len(active) >= self.risk.max_orders_per_side * 2:
            return False

        return True

    def _cancel_quotes(self, instrument_id: InstrumentId):
        """
        Cancel all active quotes for instrument.

        Args:
            instrument_id: Instrument to cancel quotes for
        """
        active = self._active_quotes.get(instrument_id, {})

        for side, order in list(active.items()):
            if order and order.is_open:
                self.cancel_order(order)

        # Clear active quotes
        self._active_quotes[instrument_id] = {}

    def _submit_quotes(
        self,
        instrument_id: InstrumentId,
        bid: Decimal,
        ask: Decimal,
    ):
        """
        Submit bid and ask quotes.

        Args:
            instrument_id: Instrument to quote
            bid: Bid price
            ask: Ask price
        """
        instrument = self.cache.instrument(instrument_id)
        if not instrument:
            self.log.error(f"Instrument not found: {instrument_id}")
            return

        # Calculate sizes (USD → shares)
        # size = order_size_usd / price
        # Ensure meets Polymarket minimum ($0.50)

        bid_size_shares = self.config.order_size_usd / float(bid)
        ask_size_shares = self.config.order_size_usd / float(ask)

        # Ensure minimum value
        min_value = self.risk.min_order_value_usd
        if float(bid) * bid_size_shares < min_value:
            bid_size_shares = min_value / float(bid)
        if float(ask) * ask_size_shares < min_value:
            ask_size_shares = min_value / float(ask)

        # Round to precision
        bid_size = round(bid_size_shares, instrument.size_precision)
        ask_size = round(ask_size_shares, instrument.size_precision)

        # Create BID order
        bid_order = self.order_factory.limit(
            instrument_id=instrument_id,
            order_side=OrderSide.BUY,
            quantity=Quantity(bid_size, precision=instrument.size_precision),
            price=Price(bid, precision=instrument.price_precision),
            time_in_force=TimeInForce.GTC,
            post_only=True,  # Maker-only
        )

        # Create ASK order
        ask_order = self.order_factory.limit(
            instrument_id=instrument_id,
            order_side=OrderSide.SELL,
            quantity=Quantity(ask_size, precision=instrument.size_precision),
            price=Price(ask, precision=instrument.price_precision),
            time_in_force=TimeInForce.GTC,
            post_only=True,  # Maker-only
        )

        # Submit orders
        self.submit_order(bid_order)
        self.submit_order(ask_order)

        # Track active quotes
        self._active_quotes[instrument_id] = {
            "bid": bid_order,
            "ask": ask_order,
        }

        # Update stats
        self._total_quotes_sent += 2

        # Log
        spread_pct = (ask - bid) / ((ask + bid) / Decimal("2")) * Decimal("100")

        self.log.info(
            f"QUOTE: {instrument_id.symbol} | "
            f"BID {bid} x {bid_size:.2f} | "
            f"ASK {ask} x {ask_size:.2f} | "
            f"Spread: {spread_pct:.2f}%"
        )

        # Log to JSONL
        self._trade_logger.log_event("quote", {
            "instrument": str(instrument_id.symbol),
            "bid_price": float(bid),
            "bid_size": float(bid_size),
            "ask_price": float(ask),
            "ask_size": float(ask_size),
            "spread_pct": float(spread_pct),
            "mid_price": float((bid + ask) / Decimal("2")),
        })

    def _print_summary(self):
        """Print strategy summary."""
        self.log.info("\nSTRATEGY SUMMARY:")
        self.log.info(f"  Total quotes sent:  {self._total_quotes_sent}")
        self.log.info(f"  Total fills:        {self._total_fills}")
        self.log.info(f"  Total requotes:     {self._total_requotes}")

        if self._positions_usd:
            self.log.info("\nPOSITIONS:")
            for inst_id, pos in self._positions_usd.items():
                self.log.info(f"  {inst_id.symbol}: ${pos:.2f}")

        total_exposure = sum(abs(p) for p in self._positions_usd.values())
        self.log.info(f"\nTotal exposure: ${total_exposure:.2f}")
