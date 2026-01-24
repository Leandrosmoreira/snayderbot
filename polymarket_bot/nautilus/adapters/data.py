"""
Data adapter for Polymarket orderbook streaming on Nautilus Trader.

Provides:
- OrderBook snapshots via REST polling
- QuoteTick streaming (best bid/ask)
- Automatic market rollover detection
"""

import asyncio
import logging
from typing import Dict, Optional, Set
from datetime import datetime

from nautilus_trader.adapters.base import LiveDataClient
from nautilus_trader.common.component import MessageBus
from nautilus_trader.cache.cache import Cache
from nautilus_trader.model.data import QuoteTick
from nautilus_trader.model.identifiers import InstrumentId, ClientId, Venue
from nautilus_trader.model.objects import Price, Quantity
from nautilus_trader.common.enums import LogColor
from nautilus_trader.core.datetime import unix_nanos_to_dt

from ...markets import MarketManager
from ...trading import get_client
from .instruments import (
    create_instrument_from_market,
    get_token_id_from_instrument,
    InstrumentProvider,
    get_instrument_provider,
)

logger = logging.getLogger(__name__)


class PolymarketDataClient(LiveDataClient):
    """
    Data client for Polymarket orderbook data.

    Features:
    - REST polling for orderbook snapshots (1s default)
    - QuoteTick generation (best bid/ask)
    - Automatic rollover detection for 15min markets
    - Support for both live and mock clients

    Architecture:
    - Polls orderbook via ClobClient.get_order_book()
    - Converts to QuoteTick and publishes to Nautilus message bus
    - Detects market rollover via MarketManager.refresh_if_needed()
    """

    def __init__(
        self,
        loop: asyncio.AbstractEventLoop,
        msgbus: MessageBus,
        cache: Cache,
        settings,
        config: dict = None,
    ):
        """
        Initialize data client.

        Args:
            loop: Event loop
            msgbus: Message bus for publishing data
            cache: Cache for instruments and data
            settings: Settings object from config.py
            config: Optional dict with additional configuration overrides
        """
        super().__init__(
            loop=loop,
            client_id=ClientId("POLYMARKET"),
            venue=Venue("POLYMARKET"),
            msgbus=msgbus,
            cache=cache,
        )

        # Settings and config
        self._settings = settings
        self._config = config or {}

        # Extract configuration (prefer config dict, fallback to settings)
        if hasattr(settings, 'asset_list'):
            self._assets = settings.asset_list
        else:
            self._assets = self._config.get("asset_list", ["btc", "eth", "sol"])

        self._update_interval = self._config.get("data_update_interval", 1.0)  # 1s
        self._rollover_check_interval = self._config.get("rollover_check_interval", 10.0)  # 10s

        # Polymarket client (needs Settings object, not dict)
        self._client = get_client(settings)

        # Market manager (15min rollover detection)
        self._market_manager = MarketManager(assets=self._assets)

        # Instrument provider
        self._instrument_provider = get_instrument_provider()

        # Subscriptions
        self._subscribed_instruments: Set[InstrumentId] = set()

        # Tasks
        self._orderbook_tasks: Dict[InstrumentId, asyncio.Task] = {}
        self._rollover_task: Optional[asyncio.Task] = None

        self._log.info(f"PolymarketDataClient initialized for assets: {self._assets}")

    async def _connect(self):
        """Connect to Polymarket."""
        self._log.info("Connecting to Polymarket...")

        # Discover markets
        self._market_manager.discover_all()

        # Create instruments
        for asset, market in self._market_manager.markets.items():
            yes_inst, no_inst = self._instrument_provider.add_market(market)

            # Add to cache
            self._cache.add_instrument(yes_inst)
            self._cache.add_instrument(no_inst)

            self._log.info(
                f"Added instruments for {asset.upper()}: {yes_inst.id}, {no_inst.id}",
                color=LogColor.GREEN,
            )

        # Start rollover monitoring
        self._rollover_task = self._loop.create_task(self._monitor_rollover())

        self._log.info("Connected to Polymarket", color=LogColor.GREEN)

    async def _disconnect(self):
        """Disconnect from Polymarket."""
        self._log.info("Disconnecting from Polymarket...")

        # Cancel all tasks
        if self._rollover_task:
            self._rollover_task.cancel()

        for task in self._orderbook_tasks.values():
            task.cancel()

        self._orderbook_tasks.clear()
        self._subscribed_instruments.clear()

        self._log.info("Disconnected from Polymarket")

    async def _subscribe(self, data_type: type, metadata: dict = None):
        """Subscribe to data type (QuoteTick, etc)."""
        # Not used - we override subscribe methods
        pass

    async def _subscribe_instruments(self):
        """Subscribe to instrument updates."""
        # Instruments updated via rollover monitoring
        pass

    async def _subscribe_quote_ticks(self, instrument_id: InstrumentId):
        """
        Subscribe to quote ticks (best bid/ask) for instrument.

        Starts a polling task for the instrument's orderbook.
        """
        if instrument_id in self._subscribed_instruments:
            self._log.warning(f"Already subscribed to {instrument_id}")
            return

        self._subscribed_instruments.add(instrument_id)

        # Start orderbook polling task
        task = self._loop.create_task(self._poll_orderbook(instrument_id))
        self._orderbook_tasks[instrument_id] = task

        self._log.info(
            f"Subscribed to quote ticks: {instrument_id}",
            color=LogColor.BLUE,
        )

    async def _unsubscribe_quote_ticks(self, instrument_id: InstrumentId):
        """Unsubscribe from quote ticks."""
        if instrument_id not in self._subscribed_instruments:
            return

        self._subscribed_instruments.remove(instrument_id)

        # Cancel polling task
        task = self._orderbook_tasks.pop(instrument_id, None)
        if task:
            task.cancel()

        self._log.info(f"Unsubscribed from quote ticks: {instrument_id}")

    async def _poll_orderbook(self, instrument_id: InstrumentId):
        """
        Poll orderbook for instrument at regular intervals.

        Converts orderbook to QuoteTick and publishes to message bus.
        """
        instrument = self._cache.instrument(instrument_id)
        if not instrument:
            self._log.error(f"Instrument not found: {instrument_id}")
            return

        token_id = get_token_id_from_instrument(instrument)

        self._log.debug(f"Starting orderbook polling for {instrument_id} (token: {token_id})")

        while True:
            try:
                # Fetch orderbook
                book_data = self._client.get_order_book(token_id=token_id)

                # Parse orderbook
                if isinstance(book_data, dict):
                    best_bid = book_data.get("best_bid")
                    best_ask = book_data.get("best_ask")
                    bid_size = book_data.get("bid_size", 0.0)
                    ask_size = book_data.get("ask_size", 0.0)
                else:
                    # Handle object attributes
                    best_bid = getattr(book_data, "best_bid", None)
                    best_ask = getattr(book_data, "best_ask", None)
                    bids = getattr(book_data, "bids", [])
                    asks = getattr(book_data, "asks", [])

                    # Calculate sizes
                    bid_size = sum(float(b.size if hasattr(b, "size") else b.get("size", 0)) for b in bids)
                    ask_size = sum(float(a.size if hasattr(a, "size") else a.get("size", 0)) for a in asks)

                # Validate prices
                if best_bid is None or best_ask is None:
                    self._log.warning(f"Invalid orderbook for {instrument_id}: bid={best_bid}, ask={best_ask}")
                    await asyncio.sleep(self._update_interval)
                    continue

                # Convert to floats
                best_bid = float(best_bid)
                best_ask = float(best_ask)
                bid_size = float(bid_size)
                ask_size = float(ask_size)

                # Ensure bid < ask
                if best_bid >= best_ask:
                    self._log.warning(
                        f"Invalid spread for {instrument_id}: bid={best_bid} >= ask={best_ask}"
                    )
                    await asyncio.sleep(self._update_interval)
                    continue

                # Create QuoteTick
                ts_now = self._clock.timestamp_ns()

                tick = QuoteTick(
                    instrument_id=instrument_id,
                    bid_price=Price(best_bid, precision=4),
                    ask_price=Price(best_ask, precision=4),
                    bid_size=Quantity(max(bid_size, 0.01), precision=2),  # Min 0.01
                    ask_size=Quantity(max(ask_size, 0.01), precision=2),
                    ts_event=ts_now,
                    ts_init=ts_now,
                )

                # Publish to message bus
                self._handle_data(tick)

            except asyncio.CancelledError:
                self._log.debug(f"Orderbook polling cancelled for {instrument_id}")
                break

            except Exception as e:
                self._log.error(f"Error polling orderbook for {instrument_id}: {e}")

            # Wait before next poll
            await asyncio.sleep(self._update_interval)

    async def _monitor_rollover(self):
        """
        Monitor market rollover (15min markets close and new ones open).

        Detects closed markets and creates new instruments.
        """
        self._log.info("Starting rollover monitoring")

        while True:
            try:
                # Check if any markets need refresh
                if self._market_manager.refresh_if_needed():
                    self._log.info("Market rollover detected!", color=LogColor.YELLOW)

                    # Get new markets
                    for asset, market in self._market_manager.markets.items():
                        # Check if we already have instruments for this market
                        expected_id = f"{market.asset.upper()}-15MIN-{market.start_timestamp}-YES.POLYMARKET"
                        existing = self._cache.instrument(InstrumentId.from_str(expected_id))

                        if existing:
                            self._log.debug(f"Instruments already exist for {asset}: {expected_id}")
                            continue

                        # Create new instruments
                        yes_inst, no_inst = self._instrument_provider.add_market(market)

                        # Add to cache
                        self._cache.add_instrument(yes_inst)
                        self._cache.add_instrument(no_inst)

                        self._log.info(
                            f"Rollover: New instruments for {asset.upper()}: {yes_inst.id}",
                            color=LogColor.GREEN,
                        )

                        # TODO: Notify strategies about new instruments
                        # For now, strategies need to re-subscribe

            except asyncio.CancelledError:
                self._log.debug("Rollover monitoring cancelled")
                break

            except Exception as e:
                self._log.error(f"Error in rollover monitoring: {e}")

            # Check every N seconds
            await asyncio.sleep(self._rollover_check_interval)

    async def _request_instruments(self, correlation_id: str, filters: dict = None):
        """Request instruments (for Nautilus queries)."""
        # Return all instruments in cache
        instruments = self._instrument_provider.get_all()

        for instrument in instruments:
            self._handle_data(instrument)

    def _handle_data(self, data):
        """Publish data to message bus."""
        self._msgbus.publish(
            topic=f"data.{data.__class__.__name__}.{self.id}",
            msg=data,
        )
