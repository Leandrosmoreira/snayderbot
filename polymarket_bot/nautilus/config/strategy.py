"""
Strategy configuration for Market Maker.

Defines parameters for quote calculation, sizing, and timing.
"""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class MarketMakerStrategyConfig:
    """
    Configuration for Market Maker strategy.

    Controls:
    - Spread calculation
    - Order sizing
    - Quote timing
    - Asset selection
    """

    # ==================== Spread Parameters ====================

    base_spread_pct: float = 0.02
    """
    Base spread percentage (2% = 200 bps).

    This is the target spread between bid and ask around mid price.
    Actual spread may be adjusted based on volatility and inventory.
    """

    spread_adjustment_enabled: bool = False
    """
    Enable dynamic spread adjustment based on volatility.

    When enabled, spread will widen during high volatility periods.
    """

    min_edge_bps: float = 10.0
    """
    Minimum edge in basis points (10 bps = 0.1%).

    Ensures we always quote with at least this much edge over fair value.
    """

    # ==================== Order Sizing ====================

    order_size_usd: float = 10.0
    """
    Target order size in USD.

    This is the notional value (price * size) we want to quote.
    Actual size will be calculated to meet Polymarket's min value requirement.
    """

    size_adjustment_enabled: bool = False
    """
    Enable dynamic size adjustment based on inventory.

    When enabled, order sizes will be adjusted to manage inventory risk.
    """

    # ==================== Timing ====================

    quote_update_interval_s: float = 5.0
    """
    Interval between quote updates in seconds.

    Even if price doesn't move enough to trigger requote, we'll
    refresh quotes at least every N seconds.
    """

    initial_quote_delay_s: float = 1.0
    """
    Delay before sending first quote after market discovery.

    Allows orderbook to stabilize.
    """

    # ==================== Asset Selection ====================

    assets: List[str] = field(default_factory=lambda: ["btc", "eth", "sol"])
    """
    List of assets to trade.

    Default: BTC, ETH, SOL 15min markets.
    """

    focus_outcome: str = "YES"
    """
    Which outcome to focus on: "YES", "NO", or "BOTH".

    - "YES": Only quote YES tokens
    - "NO": Only quote NO tokens
    - "BOTH": Quote both (not recommended for simple MM)
    """

    # ==================== Advanced ====================

    use_mid_price: bool = True
    """
    Calculate quotes around mid price (best_bid + best_ask) / 2.

    If False, use fair value from external source (not implemented).
    """

    skew_on_inventory: bool = False
    """
    Skew quotes based on inventory position.

    If we're long, skew quotes to encourage selling (bid lower, ask unchanged).
    If we're short, skew to encourage buying (bid unchanged, ask higher).
    """

    max_quote_staleness_s: float = 10.0
    """
    Maximum age of quote before forcing refresh.

    If we haven't updated quotes in this many seconds, force a refresh
    even if price hasn't moved.
    """

    # ==================== Validation ====================

    def validate(self) -> tuple[bool, list[str]]:
        """
        Validate strategy configuration.

        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors = []

        # Spread
        if self.base_spread_pct <= 0:
            errors.append("base_spread_pct must be > 0")

        if self.base_spread_pct > 0.50:  # 50% spread
            errors.append("base_spread_pct too large (> 0.50)")

        if self.min_edge_bps < 0:
            errors.append("min_edge_bps must be >= 0")

        # Sizing
        if self.order_size_usd < 0.50:  # Polymarket minimum
            errors.append("order_size_usd must be >= 0.50 (Polymarket requirement)")

        if self.order_size_usd > 1000.0:  # Sanity check
            errors.append("order_size_usd too large (> 1000)")

        # Timing
        if self.quote_update_interval_s < 0.1:
            errors.append("quote_update_interval_s must be >= 0.1")

        if self.initial_quote_delay_s < 0:
            errors.append("initial_quote_delay_s must be >= 0")

        if self.max_quote_staleness_s < self.quote_update_interval_s:
            errors.append("max_quote_staleness_s must be >= quote_update_interval_s")

        # Assets
        if not self.assets:
            errors.append("assets list cannot be empty")

        valid_assets = {"btc", "eth", "sol"}
        invalid = [a for a in self.assets if a.lower() not in valid_assets]
        if invalid:
            errors.append(f"Invalid assets: {invalid}. Valid: {valid_assets}")

        # Focus outcome
        if self.focus_outcome not in ("YES", "NO", "BOTH"):
            errors.append("focus_outcome must be 'YES', 'NO', or 'BOTH'")

        return (len(errors) == 0, errors)

    def __post_init__(self):
        """Validate and normalize config after initialization."""
        # Normalize assets to lowercase
        self.assets = [a.lower() for a in self.assets]

        # Validate
        is_valid, errors = self.validate()
        if not is_valid:
            raise ValueError(
                f"Invalid strategy configuration:\n" + "\n".join(f"  - {e}" for e in errors)
            )

    def get_instruments_to_trade(self) -> List[str]:
        """
        Get list of instrument patterns to trade.

        Returns:
            List of instrument ID patterns (e.g., ["BTC-15MIN-*-YES"])
        """
        patterns = []

        for asset in self.assets:
            if self.focus_outcome == "YES":
                patterns.append(f"{asset.upper()}-15MIN-*-YES.POLYMARKET")
            elif self.focus_outcome == "NO":
                patterns.append(f"{asset.upper()}-15MIN-*-NO.POLYMARKET")
            else:  # BOTH
                patterns.append(f"{asset.upper()}-15MIN-*-YES.POLYMARKET")
                patterns.append(f"{asset.upper()}-15MIN-*-NO.POLYMARKET")

        return patterns


# ==================== Presets ====================


def conservative_strategy_config() -> MarketMakerStrategyConfig:
    """
    Conservative strategy configuration.

    - Wider spreads
    - Smaller sizes
    - More frequent requoting
    """
    return MarketMakerStrategyConfig(
        base_spread_pct=0.03,  # 3% (300 bps)
        min_edge_bps=15.0,  # 15 bps
        order_size_usd=5.0,
        quote_update_interval_s=3.0,
        assets=["btc"],  # Start with just BTC
        focus_outcome="YES",
    )


def aggressive_strategy_config() -> MarketMakerStrategyConfig:
    """
    Aggressive strategy configuration.

    - Tighter spreads
    - Larger sizes
    - Less frequent requoting
    """
    return MarketMakerStrategyConfig(
        base_spread_pct=0.01,  # 1% (100 bps)
        min_edge_bps=5.0,  # 5 bps
        order_size_usd=20.0,
        quote_update_interval_s=10.0,
        assets=["btc", "eth", "sol"],  # All assets
        focus_outcome="YES",
    )


def default_strategy_config() -> MarketMakerStrategyConfig:
    """
    Default balanced strategy configuration.

    Good starting point for most users.
    """
    return MarketMakerStrategyConfig()  # Uses dataclass defaults


def from_settings(settings) -> MarketMakerStrategyConfig:
    """
    Create strategy config from existing settings.py.

    Args:
        settings: Settings object from config.py

    Returns:
        MarketMakerStrategyConfig
    """
    return MarketMakerStrategyConfig(
        base_spread_pct=float(getattr(settings, "mm_base_spread", 0.02)),
        order_size_usd=float(getattr(settings, "order_size", 10.0)),
        quote_update_interval_s=float(getattr(settings, "mm_requote_interval", 5.0)),
        assets=getattr(settings, "asset_list", ["btc", "eth", "sol"]),
    )
