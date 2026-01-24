"""
Trading engine setup for Nautilus Trader on Polymarket.

Configures and wires all components:
- Data client (orderbook streaming)
- Execution client (order management)
- Strategy (Market Maker)
- Market synchronizer (15min rollover)
"""

import asyncio
import logging
from pathlib import Path

from nautilus_trader.live.node import TradingNode
from nautilus_trader.config import TradingNodeConfig, LoggingConfig
from nautilus_trader.model.identifiers import TraderId

from ...config import load_settings
from ...markets import MarketManager
from ..adapters.data import PolymarketDataClient
from ..adapters.execution import PolymarketExecutionClient
from ..strategies.mm_basic import MarketMakerBasicStrategy
from ..config.strategy import MarketMakerStrategyConfig, from_settings
from ..config.risk import MarketMakerRiskConfig, default_risk_config
from .market_sync import MarketSynchronizer

logger = logging.getLogger(__name__)


class PolymarketTradingEngine:
    """
    Trading engine for Polymarket on Nautilus Trader.

    Manages:
    - Trading node lifecycle
    - Adapter registration
    - Strategy instantiation
    - Market synchronization

    Usage:
        engine = PolymarketTradingEngine(dry_run=True)
        await engine.start()
        # ... trading happens ...
        await engine.stop()
    """

    def __init__(
        self,
        dry_run: bool = True,
        strategy_config: MarketMakerStrategyConfig | None = None,
        risk_config: MarketMakerRiskConfig | None = None,
    ):
        """
        Initialize trading engine.

        Args:
            dry_run: If True, use mock client (no real trades)
            strategy_config: Strategy configuration (or None for default)
            risk_config: Risk configuration (or None for default)
        """
        self._dry_run = dry_run

        # Load settings
        self._settings = load_settings()
        self._settings.dry_run = dry_run  # Override

        # Configs
        self._strategy_config = strategy_config or from_settings(self._settings)
        self._risk_config = risk_config or default_risk_config()

        # Components (created in _build)
        self._node: TradingNode | None = None
        self._data_client: PolymarketDataClient | None = None
        self._exec_client: PolymarketExecutionClient | None = None
        self._strategy: MarketMakerBasicStrategy | None = None
        self._market_sync: MarketSynchronizer | None = None

        logger.info("=" * 70)
        logger.info("POLYMARKET TRADING ENGINE - NAUTILUS TRADER")
        logger.info("=" * 70)
        logger.info(f"Mode:          {'DRY-RUN' if dry_run else 'LIVE'}")
        logger.info(f"Assets:        {', '.join(self._strategy_config.assets)}")
        logger.info(f"Base spread:   {self._strategy_config.base_spread_pct * 100:.1f}%")
        logger.info(f"Order size:    ${self._strategy_config.order_size_usd:.2f}")
        logger.info(f"Max position:  ${self._risk_config.max_position_usd:.2f}")
        logger.info("=" * 70)

    async def start(self):
        """
        Start trading engine.

        Steps:
        1. Build trading node with configuration
        2. Create and register adapters
        3. Instantiate strategy
        4. Start market synchronizer
        5. Start trading node
        """
        logger.info("\nStarting Polymarket Trading Engine...")

        # Build node
        self._build_node()

        # Register adapters
        await self._register_adapters()

        # Create strategy
        self._create_strategy()

        # Start market sync
        await self._start_market_sync()

        # Start node
        await self._node.start()

        logger.info("✓ Trading engine started\n")

    async def stop(self):
        """
        Stop trading engine.

        Steps:
        1. Stop trading node (cancels orders, etc.)
        2. Stop market synchronizer
        3. Print performance summary
        """
        logger.info("\nStopping Polymarket Trading Engine...")

        # Stop market sync
        if self._market_sync:
            await self._market_sync.stop()

        # Stop node
        if self._node:
            await self._node.stop()

        # Print summary
        self._print_summary()

        logger.info("✓ Trading engine stopped\n")

    def _build_node(self):
        """Build trading node with configuration."""
        # Node config
        config = TradingNodeConfig(
            trader_id=TraderId("POLYMARKET-MM-001"),
            logging=LoggingConfig(
                log_level="INFO",
                log_level_file="DEBUG",
                log_directory=Path("logs/nautilus"),
            ),
            # Cache config
            cache_database=None,  # In-memory cache
            # Message bus config
            message_bus=None,  # Default
        )

        # Create node
        self._node = TradingNode(config=config)

        logger.info("✓ Trading node built")

    async def _register_adapters(self):
        """Register data and execution adapters."""
        loop = asyncio.get_event_loop()

        # Config dict for adapters (additional configuration overrides)
        config_dict = {
            "asset_list": self._strategy_config.assets,
            "data_update_interval": 1.0,  # 1s orderbook polling
            "fill_check_interval": 2.0,  # 2s fill checking
            "rollover_check_interval": 10.0,  # 10s rollover check
        }

        # Create data client
        self._data_client = PolymarketDataClient(
            loop=loop,
            msgbus=self._node.msgbus,
            cache=self._node.cache,
            settings=self._settings,  # Pass Settings object
            config=config_dict,  # Pass additional config as dict
        )

        # Create execution client
        self._exec_client = PolymarketExecutionClient(
            loop=loop,
            msgbus=self._node.msgbus,
            cache=self._node.cache,
            settings=self._settings,  # Pass Settings object
            config=config_dict,  # Pass additional config as dict
        )

        # Register clients with node
        self._node.add_data_client(self._data_client)
        self._node.add_exec_client(self._exec_client)

        logger.info("✓ Adapters registered")

    def _create_strategy(self):
        """Create and add Market Maker strategy."""
        self._strategy = MarketMakerBasicStrategy(
            config=self._strategy_config,
            risk_config=self._risk_config,
        )

        # Add to node
        self._node.add_strategy(self._strategy)

        logger.info("✓ Strategy created")

    async def _start_market_sync(self):
        """Start market synchronizer for 15min rollover."""
        # Create market manager
        market_manager = MarketManager(assets=self._strategy_config.assets)

        # Create synchronizer
        self._market_sync = MarketSynchronizer(
            market_manager=market_manager,
            cache=self._node.cache,
            check_interval=10.0,  # Check every 10s
        )

        # Start
        await self._market_sync.start()

        logger.info("✓ Market synchronizer started")

    def _print_summary(self):
        """Print performance summary."""
        if not self._strategy:
            return

        logger.info("\n" + "=" * 70)
        logger.info("PERFORMANCE SUMMARY")
        logger.info("=" * 70)

        # Get strategy stats
        logger.info(f"Quotes sent:     {self._strategy._total_quotes_sent}")
        logger.info(f"Fills:           {self._strategy._total_fills}")
        logger.info(f"Requotes:        {self._strategy._total_requotes}")

        # Positions
        if self._strategy._positions_usd:
            logger.info("\nPositions:")
            for inst_id, pos in self._strategy._positions_usd.items():
                logger.info(f"  {inst_id.symbol}: ${pos:+.2f}")

        total_exposure = sum(abs(p) for p in self._strategy._positions_usd.values())
        logger.info(f"\nTotal exposure: ${total_exposure:.2f}")

        logger.info("=" * 70)

    @property
    def node(self) -> TradingNode:
        """Get trading node."""
        return self._node

    @property
    def strategy(self) -> MarketMakerBasicStrategy:
        """Get strategy instance."""
        return self._strategy

    @property
    def is_running(self) -> bool:
        """Check if engine is running."""
        return self._node is not None and self._node.is_running
