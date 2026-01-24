"""
Risk configuration for Market Maker strategy.

Defines risk limits for position sizing, loss limits, and spread constraints.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class MarketMakerRiskConfig:
    """
    Risk limits configuration for Market Maker.

    Controls:
    - Position limits (per market and total)
    - Loss limits (per market and daily)
    - Spread constraints (min/max)
    - Cancel/replace thresholds
    """

    # ==================== Position Limits ====================

    max_position_usd: float = 100.0
    """Maximum position size per market in USD."""

    max_total_exposure_usd: float = 500.0
    """Maximum total exposure across all markets in USD."""

    max_orders_per_side: int = 1
    """Maximum number of orders per side (bid/ask) per market."""

    # ==================== Loss Limits ====================

    max_loss_per_market: float = 10.0
    """Stop trading market if loss exceeds this USD amount."""

    max_daily_loss: float = 50.0
    """Stop all trading if daily loss exceeds this USD amount."""

    max_drawdown_pct: float = 0.05
    """Maximum drawdown percentage (5% default)."""

    # ==================== Spread Limits ====================

    min_spread_pct: float = 0.01
    """Minimum spread percentage (1% = 100 bps). Prevents adverse selection."""

    max_spread_pct: float = 0.10
    """Maximum spread percentage (10%). Ensures competitive pricing."""

    # ==================== Cancel/Replace ====================

    requote_threshold_pct: float = 0.005
    """
    Price movement threshold to trigger requote (0.5% = 50 bps).

    If mid price moves more than this percentage, cancel old quotes
    and submit new ones.
    """

    requote_min_interval_s: float = 1.0
    """
    Minimum time between requotes in seconds.

    Prevents excessive order churn and API rate limiting.
    """

    # ==================== Order Constraints ====================

    min_order_value_usd: float = 0.50
    """Minimum order value in USD (Polymarket requirement)."""

    max_order_value_usd: float = 100.0
    """Maximum order value in USD per single order."""

    # ==================== Validation ====================

    def validate(self) -> tuple[bool, list[str]]:
        """
        Validate risk configuration.

        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors = []

        # Position limits
        if self.max_position_usd <= 0:
            errors.append("max_position_usd must be > 0")

        if self.max_total_exposure_usd < self.max_position_usd:
            errors.append("max_total_exposure_usd must be >= max_position_usd")

        if self.max_orders_per_side < 1:
            errors.append("max_orders_per_side must be >= 1")

        # Loss limits
        if self.max_loss_per_market <= 0:
            errors.append("max_loss_per_market must be > 0")

        if self.max_daily_loss < self.max_loss_per_market:
            errors.append("max_daily_loss must be >= max_loss_per_market")

        if not (0 < self.max_drawdown_pct <= 1.0):
            errors.append("max_drawdown_pct must be between 0 and 1.0")

        # Spread limits
        if not (0 < self.min_spread_pct < self.max_spread_pct):
            errors.append("min_spread_pct must be < max_spread_pct")

        if self.max_spread_pct > 0.50:  # 50% spread is absurd
            errors.append("max_spread_pct must be <= 0.50")

        # Requote
        if self.requote_threshold_pct <= 0:
            errors.append("requote_threshold_pct must be > 0")

        if self.requote_min_interval_s < 0.1:  # At least 100ms
            errors.append("requote_min_interval_s must be >= 0.1")

        # Order constraints
        if self.min_order_value_usd < 0.50:  # Polymarket minimum
            errors.append("min_order_value_usd must be >= 0.50 (Polymarket requirement)")

        if self.max_order_value_usd < self.min_order_value_usd:
            errors.append("max_order_value_usd must be >= min_order_value_usd")

        return (len(errors) == 0, errors)

    def __post_init__(self):
        """Validate config after initialization."""
        is_valid, errors = self.validate()
        if not is_valid:
            raise ValueError(f"Invalid risk configuration:\n" + "\n".join(f"  - {e}" for e in errors))


# ==================== Presets ====================


def conservative_risk_config() -> MarketMakerRiskConfig:
    """
    Conservative risk configuration.

    - Lower position limits
    - Tighter spread constraints
    - More frequent requoting
    """
    return MarketMakerRiskConfig(
        max_position_usd=50.0,
        max_total_exposure_usd=200.0,
        max_orders_per_side=1,
        max_loss_per_market=5.0,
        max_daily_loss=20.0,
        max_drawdown_pct=0.03,  # 3%
        min_spread_pct=0.015,  # 1.5% (150 bps)
        max_spread_pct=0.08,  # 8%
        requote_threshold_pct=0.003,  # 0.3% (30 bps)
        requote_min_interval_s=2.0,
    )


def aggressive_risk_config() -> MarketMakerRiskConfig:
    """
    Aggressive risk configuration.

    - Higher position limits
    - Wider spread tolerance
    - Less frequent requoting
    """
    return MarketMakerRiskConfig(
        max_position_usd=200.0,
        max_total_exposure_usd=1000.0,
        max_orders_per_side=2,
        max_loss_per_market=20.0,
        max_daily_loss=100.0,
        max_drawdown_pct=0.10,  # 10%
        min_spread_pct=0.005,  # 0.5% (50 bps)
        max_spread_pct=0.15,  # 15%
        requote_threshold_pct=0.01,  # 1% (100 bps)
        requote_min_interval_s=0.5,
    )


def default_risk_config() -> MarketMakerRiskConfig:
    """
    Default balanced risk configuration.

    Good starting point for most users.
    """
    return MarketMakerRiskConfig()  # Uses dataclass defaults
