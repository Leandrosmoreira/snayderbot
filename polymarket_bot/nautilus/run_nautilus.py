"""
Entry point for Nautilus Trader Market Maker bot on Polymarket.

Usage:
    # Dry-run (simulation):
    python -m polymarket_bot.nautilus.run_nautilus --dry-run

    # Live trading:
    python -m polymarket_bot.nautilus.run_nautilus --live

    # Custom assets:
    python -m polymarket_bot.nautilus.run_nautilus --dry-run --assets btc eth

    # Custom risk profile:
    python -m polymarket_bot.nautilus.run_nautilus --dry-run --risk conservative
"""

import asyncio
import argparse
import logging
import sys
from pathlib import Path

from .core.engine import PolymarketTradingEngine
from .config.strategy import (
    MarketMakerStrategyConfig,
    conservative_strategy_config,
    aggressive_strategy_config,
)
from .config.risk import (
    MarketMakerRiskConfig,
    conservative_risk_config,
    aggressive_risk_config,
)


def setup_logging(log_level: str = "INFO"):
    """Setup logging configuration."""
    # Create logs directory
    Path("logs/nautilus").mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("logs/nautilus/trading.log"),
        ],
    )


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Nautilus Trader Market Maker for Polymarket"
    )

    # Mode
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run in simulation mode (default)",
    )
    mode_group.add_argument(
        "--live",
        action="store_true",
        help="Run in LIVE mode (real trading)",
    )

    # Assets
    parser.add_argument(
        "--assets",
        nargs="+",
        choices=["btc", "eth", "sol"],
        default=["btc", "eth", "sol"],
        help="Assets to trade (default: btc eth sol)",
    )

    # Strategy preset
    parser.add_argument(
        "--strategy",
        choices=["conservative", "aggressive", "default"],
        default="default",
        help="Strategy preset (default: default)",
    )

    # Risk preset
    parser.add_argument(
        "--risk",
        choices=["conservative", "aggressive", "default"],
        default="default",
        help="Risk preset (default: default)",
    )

    # Custom params
    parser.add_argument(
        "--spread",
        type=float,
        help="Custom base spread (e.g., 0.02 for 2%%)",
    )

    parser.add_argument(
        "--size",
        type=float,
        help="Custom order size in USD (e.g., 10.0)",
    )

    parser.add_argument(
        "--max-position",
        type=float,
        help="Custom max position per market in USD",
    )

    # Logging
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Logging level (default: INFO)",
    )

    return parser.parse_args()


def build_configs(args):
    """
    Build strategy and risk configs from CLI arguments.

    Args:
        args: Parsed arguments

    Returns:
        Tuple of (strategy_config, risk_config)
    """
    # Strategy preset
    if args.strategy == "conservative":
        strategy_config = conservative_strategy_config()
    elif args.strategy == "aggressive":
        strategy_config = aggressive_strategy_config()
    else:
        strategy_config = MarketMakerStrategyConfig()

    # Risk preset
    if args.risk == "conservative":
        risk_config = conservative_risk_config()
    elif args.risk == "aggressive":
        risk_config = aggressive_risk_config()
    else:
        risk_config = MarketMakerRiskConfig()

    # Apply custom params
    if args.assets:
        strategy_config.assets = args.assets

    if args.spread is not None:
        strategy_config.base_spread_pct = args.spread

    if args.size is not None:
        strategy_config.order_size_usd = args.size

    if args.max_position is not None:
        risk_config.max_position_usd = args.max_position

    return strategy_config, risk_config


async def main():
    """Main entry point."""
    # Parse arguments
    args = parse_args()

    # Setup logging
    setup_logging(log_level=args.log_level)

    logger = logging.getLogger(__name__)

    # Determine mode
    dry_run = not args.live

    if args.live:
        logger.warning("\n" + "!" * 70)
        logger.warning("LIVE TRADING MODE - REAL MONEY AT RISK")
        logger.warning("!" * 70 + "\n")

        # Confirmation
        response = input("Are you sure you want to continue? (yes/no): ")
        if response.lower() != "yes":
            logger.info("Aborted")
            return

    # Build configs
    strategy_config, risk_config = build_configs(args)

    # Create engine
    engine = PolymarketTradingEngine(
        dry_run=dry_run,
        strategy_config=strategy_config,
        risk_config=risk_config,
    )

    try:
        # Start engine
        await engine.start()

        logger.info("\n✓ Bot running. Press Ctrl+C to stop.\n")

        # Run until interrupted
        await asyncio.Event().wait()

    except KeyboardInterrupt:
        logger.info("\n\nShutdown requested...\n")

    except Exception as e:
        logger.error(f"\nFatal error: {e}", exc_info=True)

    finally:
        # Stop engine
        await engine.stop()

        logger.info("\nGoodbye!\n")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
