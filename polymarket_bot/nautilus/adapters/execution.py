"""
Execution adapter for Polymarket order management on Nautilus Trader.

Provides:
- Order submission (BUY/SELL limit orders)
- Order cancellation
- Order status tracking and fill detection
- Integration with existing OrderManager
"""

import asyncio
import logging
from typing import Dict, Optional
from decimal import Decimal

from nautilus_trader.adapters.base import LiveExecutionClient
from nautilus_trader.common.component import MessageBus
from nautilus_trader.cache.cache import Cache
from nautilus_trader.model.identifiers import (
    InstrumentId,
    ClientId,
    Venue,
    ClientOrderId,
    VenueOrderId,
    AccountId,
    StrategyId,
    PositionId,
    TradeId,
)
from nautilus_trader.model.enums import OrderSide, OrderType, TimeInForce, OrderStatus, LiquiditySide
from nautilus_trader.model.objects import Price, Quantity, Money, Currency
from nautilus_trader.model.orders import LimitOrder
from nautilus_trader.model.events import (
    OrderAccepted,
    OrderRejected,
    OrderFilled,
    OrderCanceled,
    OrderSubmitted,
)
from nautilus_trader.common.enums import LogColor

from ...mm.order_manager import OrderManager
from ...trading import get_client
from .instruments import get_token_id_from_instrument, get_market_id_from_instrument

logger = logging.getLogger(__name__)


class PolymarketExecutionClient(LiveExecutionClient):
    """
    Execution client for Polymarket order management.

    Features:
    - Submit limit orders via OrderManager
    - Track order status (PENDING → FILLED/CANCELED)
    - Cancel orders
    - Fill detection via polling

    Architecture:
    - Uses existing OrderManager for order submission
    - Maps Nautilus ClientOrderId ↔ Polymarket order_id
    - Polls for fills at regular intervals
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
        Initialize execution client.

        Args:
            loop: Event loop
            msgbus: Message bus for publishing events
            cache: Cache for orders and positions
            settings: Settings object from config.py
            config: Optional dict with additional configuration overrides
        """
        super().__init__(
            loop=loop,
            client_id=ClientId("POLYMARKET"),
            venue=Venue("POLYMARKET"),
            account_id=AccountId("POLYMARKET-001"),
            msgbus=msgbus,
            cache=cache,
        )

        # Settings and config
        self._settings = settings
        self._config = config or {}
        self._fill_check_interval = self._config.get("fill_check_interval", 2.0)  # 2s

        # Polymarket client (needs Settings object, not dict)
        self._client = get_client(settings)

        # Order manager
        self._order_manager = OrderManager(
            client=self._client,
            max_active_orders=settings.get("max_active_orders", 20),
        )

        # Order ID mapping: ClientOrderId → VenueOrderId (Polymarket order_id)
        self._order_id_map: Dict[ClientOrderId, VenueOrderId] = {}

        # Reverse mapping: VenueOrderId → ClientOrderId
        self._venue_to_client: Dict[VenueOrderId, ClientOrderId] = {}

        # Fill checking task
        self._fill_check_task: Optional[asyncio.Task] = None

        self._log.info("PolymarketExecutionClient initialized")

    async def _connect(self):
        """Connect to Polymarket execution."""
        self._log.info("Connecting to Polymarket execution...")

        # Start fill checking
        self._fill_check_task = self._loop.create_task(self._check_fills_loop())

        self._log.info("Connected to Polymarket execution", color=LogColor.GREEN)

    async def _disconnect(self):
        """Disconnect from Polymarket execution."""
        self._log.info("Disconnecting from Polymarket execution...")

        # Cancel fill checking
        if self._fill_check_task:
            self._fill_check_task.cancel()

        # Cancel all active orders
        await self._order_manager.cancel_all()

        self._log.info("Disconnected from Polymarket execution")

    async def _submit_order(self, command):
        """
        Submit order to Polymarket.

        Args:
            command: SubmitOrder command from Nautilus
        """
        order: LimitOrder = command.order

        # Only support limit orders for now
        if order.order_type != OrderType.LIMIT:
            self._log.error(f"Only LIMIT orders supported, got {order.order_type}")
            self._generate_order_rejected(
                strategy_id=command.strategy_id,
                client_order_id=order.client_order_id,
                reason=f"Unsupported order type: {order.order_type}",
                ts_event=self._clock.timestamp_ns(),
            )
            return

        # Get instrument
        instrument = self._cache.instrument(order.instrument_id)
        if not instrument:
            self._log.error(f"Instrument not found: {order.instrument_id}")
            self._generate_order_rejected(
                strategy_id=command.strategy_id,
                client_order_id=order.client_order_id,
                reason=f"Instrument not found: {order.instrument_id}",
                ts_event=self._clock.timestamp_ns(),
            )
            return

        # Extract Polymarket identifiers
        token_id = get_token_id_from_instrument(instrument)
        market_id = get_market_id_from_instrument(instrument)

        # Convert Nautilus order to Polymarket format
        side = "BUY" if order.side == OrderSide.BUY else "SELL"
        price = float(order.price)
        size = float(order.quantity)

        # Submit order via OrderManager
        try:
            poly_order_id = await self._order_manager.submit_order(
                market_id=market_id,
                token=token_id,
                side=side,
                price=price,
                size=size,
                order_type="GTC",  # Always GTC for now
            )

            if poly_order_id:
                # Store mapping
                venue_order_id = VenueOrderId(poly_order_id)
                self._order_id_map[order.client_order_id] = venue_order_id
                self._venue_to_client[venue_order_id] = order.client_order_id

                # Generate OrderSubmitted event
                self._generate_order_submitted(
                    strategy_id=command.strategy_id,
                    instrument_id=order.instrument_id,
                    client_order_id=order.client_order_id,
                    ts_event=self._clock.timestamp_ns(),
                )

                # Generate OrderAccepted event
                self._generate_order_accepted(
                    strategy_id=command.strategy_id,
                    instrument_id=order.instrument_id,
                    client_order_id=order.client_order_id,
                    venue_order_id=venue_order_id,
                    ts_event=self._clock.timestamp_ns(),
                )

                self._log.info(
                    f"Order submitted: {order.client_order_id} → {poly_order_id} "
                    f"({side} {size} @ {price})",
                    color=LogColor.GREEN,
                )

            else:
                # Order rejected
                self._generate_order_rejected(
                    strategy_id=command.strategy_id,
                    client_order_id=order.client_order_id,
                    reason="OrderManager returned None",
                    ts_event=self._clock.timestamp_ns(),
                )

        except Exception as e:
            self._log.error(f"Error submitting order: {e}")
            self._generate_order_rejected(
                strategy_id=command.strategy_id,
                client_order_id=order.client_order_id,
                reason=str(e),
                ts_event=self._clock.timestamp_ns(),
            )

    async def _cancel_order(self, command):
        """
        Cancel order on Polymarket.

        Args:
            command: CancelOrder command from Nautilus
        """
        client_order_id = command.client_order_id

        # Get venue order ID
        venue_order_id = self._order_id_map.get(client_order_id)
        if not venue_order_id:
            self._log.warning(f"Order not found in mapping: {client_order_id}")
            return

        # Cancel via OrderManager
        try:
            success = await self._order_manager.cancel_order(str(venue_order_id))

            if success:
                # Generate OrderCanceled event
                self._generate_order_canceled(
                    strategy_id=command.strategy_id,
                    instrument_id=command.instrument_id,
                    client_order_id=client_order_id,
                    venue_order_id=venue_order_id,
                    ts_event=self._clock.timestamp_ns(),
                )

                # Remove from mapping
                del self._order_id_map[client_order_id]
                del self._venue_to_client[venue_order_id]

                self._log.info(
                    f"Order canceled: {client_order_id} ({venue_order_id})",
                    color=LogColor.YELLOW,
                )

        except Exception as e:
            self._log.error(f"Error canceling order {client_order_id}: {e}")

    async def _cancel_all_orders(self, command):
        """Cancel all orders."""
        try:
            await self._order_manager.cancel_all()

            # Generate OrderCanceled for all tracked orders
            for client_order_id, venue_order_id in list(self._order_id_map.items()):
                order = self._cache.order(client_order_id)
                if order:
                    self._generate_order_canceled(
                        strategy_id=order.strategy_id,
                        instrument_id=order.instrument_id,
                        client_order_id=client_order_id,
                        venue_order_id=venue_order_id,
                        ts_event=self._clock.timestamp_ns(),
                    )

            # Clear mappings
            self._order_id_map.clear()
            self._venue_to_client.clear()

            self._log.info("All orders canceled", color=LogColor.YELLOW)

        except Exception as e:
            self._log.error(f"Error canceling all orders: {e}")

    async def _check_fills_loop(self):
        """
        Poll for order fills at regular intervals.

        Checks OrderManager for filled orders and generates OrderFilled events.
        """
        self._log.info("Starting fill checking loop")

        while True:
            try:
                await self._check_fills()
            except asyncio.CancelledError:
                self._log.debug("Fill checking cancelled")
                break
            except Exception as e:
                self._log.error(f"Error checking fills: {e}")

            await asyncio.sleep(self._fill_check_interval)

    async def _check_fills(self):
        """Check for filled orders."""
        # Get stats from OrderManager
        stats = self._order_manager.get_stats()

        # Check active orders for fills
        for poly_order_id, poly_order in list(self._order_manager.active_orders.items()):
            # Check if filled
            if poly_order.status.value in ("filled", "partial"):
                # Find corresponding Nautilus order
                venue_order_id = VenueOrderId(poly_order_id)
                client_order_id = self._venue_to_client.get(venue_order_id)

                if not client_order_id:
                    continue

                order = self._cache.order(client_order_id)
                if not order:
                    continue

                # Generate OrderFilled event
                filled_qty = poly_order.filled_size
                avg_price = poly_order.price  # Simplified - should track actual fill price

                self._generate_order_filled(
                    strategy_id=order.strategy_id,
                    instrument_id=order.instrument_id,
                    client_order_id=client_order_id,
                    venue_order_id=venue_order_id,
                    venue_position_id=None,  # Polymarket doesn't have position IDs
                    trade_id=TradeId(f"{poly_order_id}_FILL"),
                    order_side=order.side,
                    order_type=order.order_type,
                    last_qty=Quantity(filled_qty, precision=2),
                    last_px=Price(avg_price, precision=4),
                    quote_currency=Currency.from_str("USDC"),
                    commission=Money(0, Currency.from_str("USDC")),  # No commission on Polymarket
                    liquidity_side=LiquiditySide.MAKER,  # Assume maker for limit orders
                    ts_event=self._clock.timestamp_ns(),
                )

                # Remove from mappings if fully filled
                if poly_order.status.value == "filled":
                    del self._order_id_map[client_order_id]
                    del self._venue_to_client[venue_order_id]

                    self._log.info(
                        f"Order filled: {client_order_id} ({filled_qty} @ {avg_price})",
                        color=LogColor.GREEN,
                    )

    async def _modify_order(self, command):
        """Modify order (not supported - cancel and replace)."""
        self._log.warning("ModifyOrder not supported, use cancel and submit instead")

    async def _generate_order_status_report(self, command):
        """Generate order status report."""
        # Not implemented yet
        pass

    async def _generate_position_status_report(self, command):
        """Generate position status report."""
        # Not implemented yet
        pass

    async def _generate_mass_status_report(self, command):
        """Generate mass status report."""
        # Not implemented yet
        pass
