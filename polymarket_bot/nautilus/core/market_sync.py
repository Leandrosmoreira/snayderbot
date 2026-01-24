"""
Market synchronization for Polymarket 15-minute rollover.

Monitors MarketManager for market closes/opens and updates Nautilus instruments.
"""

import asyncio
import logging
from typing import Set

from nautilus_trader.cache.cache import Cache
from nautilus_trader.model.identifiers import InstrumentId

from ...markets import MarketManager
from ..adapters.instruments import (
    create_instrument_from_market,
    InstrumentProvider,
    get_instrument_provider,
)

logger = logging.getLogger(__name__)


class MarketSynchronizer:
    """
    Synchronizes Polymarket 15min markets with Nautilus instruments.

    Responsibilities:
    - Monitor MarketManager for rollover (markets closing/opening)
    - Create new instruments when markets open
    - Mark old instruments as expired when markets close
    - Notify strategies about market changes

    Architecture:
    - Runs as background async task
    - Polls MarketManager.refresh_if_needed() every N seconds
    - Creates instruments via InstrumentProvider
    - Adds to Nautilus Cache

    Usage:
        sync = MarketSynchronizer(market_manager, cache)
        await sync.start()
        # ... later ...
        await sync.stop()
    """

    def __init__(
        self,
        market_manager: MarketManager,
        cache: Cache,
        check_interval: float = 10.0,
    ):
        """
        Initialize market synchronizer.

        Args:
            market_manager: MarketManager instance for 15min markets
            cache: Nautilus cache for storing instruments
            check_interval: Interval in seconds to check for rollover
        """
        self._market_manager = market_manager
        self._cache = cache
        self._check_interval = check_interval

        # Instrument provider
        self._instrument_provider = get_instrument_provider()

        # Track active markets: {asset: market_slug}
        self._active_market_slugs: dict[str, str] = {}

        # Running state
        self._running = False
        self._task: asyncio.Task | None = None

        logger.info(f"MarketSynchronizer initialized (check_interval={check_interval}s)")

    async def start(self):
        """Start market synchronization."""
        if self._running:
            logger.warning("MarketSynchronizer already running")
            return

        self._running = True

        # Initial market discovery
        await self._sync_markets()

        # Start monitoring task
        self._task = asyncio.create_task(self._monitor_loop())

        logger.info("MarketSynchronizer started")

    async def stop(self):
        """Stop market synchronization."""
        if not self._running:
            return

        self._running = False

        # Cancel monitoring task
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        logger.info("MarketSynchronizer stopped")

    async def _monitor_loop(self):
        """
        Main monitoring loop.

        Checks for market rollover at regular intervals.
        """
        logger.info("Market monitoring loop started")

        while self._running:
            try:
                # Check if refresh needed
                if self._market_manager.refresh_if_needed():
                    logger.info("Market rollover detected!")
                    await self._sync_markets()

            except asyncio.CancelledError:
                logger.debug("Monitor loop cancelled")
                break

            except Exception as e:
                logger.error(f"Error in monitor loop: {e}", exc_info=True)

            # Wait before next check
            await asyncio.sleep(self._check_interval)

        logger.info("Market monitoring loop stopped")

    async def _sync_markets(self):
        """
        Synchronize markets with Nautilus cache.

        Process:
        1. Get current markets from MarketManager
        2. Detect new markets (not in active_market_slugs)
        3. Create instruments for new markets
        4. Add to cache
        5. Update active_market_slugs
        """
        current_markets = self._market_manager.markets

        # Detect new markets
        new_markets = []
        closed_markets = []

        for asset, market in current_markets.items():
            old_slug = self._active_market_slugs.get(asset)

            if old_slug != market.slug:
                # Market changed (new or rollover)
                if old_slug:
                    closed_markets.append((asset, old_slug))

                new_markets.append((asset, market))
                self._active_market_slugs[asset] = market.slug

        # Log closed markets
        if closed_markets:
            logger.info(f"Closed markets: {len(closed_markets)}")
            for asset, slug in closed_markets:
                logger.info(f"  ✗ {asset.upper()}: {slug}")

        # Create instruments for new markets
        if new_markets:
            logger.info(f"New markets: {len(new_markets)}")

            for asset, market in new_markets:
                try:
                    # Create instruments (YES and NO)
                    yes_inst, no_inst = self._instrument_provider.add_market(market)

                    # Add to cache
                    self._cache.add_instrument(yes_inst)
                    self._cache.add_instrument(no_inst)

                    logger.info(
                        f"  ✓ {asset.upper()}: {market.slug}\n"
                        f"    - YES: {yes_inst.id}\n"
                        f"    - NO:  {no_inst.id}"
                    )

                except Exception as e:
                    logger.error(f"Error creating instruments for {asset}: {e}", exc_info=True)

        # Summary
        open_count = len([m for m in current_markets.values() if m.is_open])
        logger.info(
            f"Market sync complete: {open_count} open markets, "
            f"{len(new_markets)} new, {len(closed_markets)} closed"
        )

    def get_active_instruments(self) -> Set[InstrumentId]:
        """
        Get set of currently active instrument IDs.

        Returns:
            Set of InstrumentId for open markets
        """
        active = set()

        for asset in self._active_market_slugs.keys():
            market = self._market_manager.get_market(asset)

            if market and market.is_open:
                # Get instruments from provider
                instruments = self._instrument_provider.get_all()

                # Filter by this market's slug
                for inst in instruments:
                    if market.slug in str(inst.id):
                        active.add(inst.id)

        return active

    def is_market_active(self, asset: str) -> bool:
        """
        Check if market is currently active for asset.

        Args:
            asset: Asset name (e.g., "btc", "eth", "sol")

        Returns:
            True if market is open
        """
        market = self._market_manager.get_market(asset)
        return market is not None and market.is_open

    def get_market_info(self, asset: str) -> dict | None:
        """
        Get current market info for asset.

        Args:
            asset: Asset name

        Returns:
            Dict with market info or None if not found
        """
        market = self._market_manager.get_market(asset)

        if not market:
            return None

        return {
            "asset": market.asset,
            "slug": market.slug,
            "market_id": market.market_id,
            "yes_token_id": market.yes_token_id,
            "no_token_id": market.no_token_id,
            "start_timestamp": market.start_timestamp,
            "end_timestamp": market.end_timestamp,
            "time_remaining": market.time_remaining,
            "is_open": market.is_open,
        }
