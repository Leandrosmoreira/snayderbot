"""
Instrument definitions and conversions for Polymarket on Nautilus Trader.

Converts Market objects to Nautilus BinaryOption instruments.
"""

from typing import Dict, Optional
from decimal import Decimal

from nautilus_trader.model.instruments import BinaryOption
from nautilus_trader.model.identifiers import InstrumentId, Symbol, Venue
from nautilus_trader.model.enums import AssetClass, OptionKind
from nautilus_trader.model.objects import Currency, Price, Quantity

from ...markets import Market

# Polymarket venue identifier
VENUE = Venue("POLYMARKET")

# USDC currency (Polymarket's native currency)
USDC = Currency.from_str("USDC")


def create_instrument_id(market: Market, outcome: str) -> InstrumentId:
    """
    Create Nautilus InstrumentId from Market.

    Args:
        market: Market object from markets.py
        outcome: "YES" or "NO"

    Returns:
        InstrumentId for the instrument

    Example:
        BTC-15MIN-1737340800-YES.POLYMARKET
    """
    # Symbol format: {ASSET}-15MIN-{TIMESTAMP}-{OUTCOME}
    # Example: BTC-15MIN-1737340800-YES
    symbol_str = f"{market.asset.upper()}-15MIN-{market.start_timestamp}-{outcome}"
    symbol = Symbol(symbol_str)

    return InstrumentId(symbol=symbol, venue=VENUE)


def create_instrument_from_market(market: Market, outcome: str) -> BinaryOption:
    """
    Create Nautilus BinaryOption from Polymarket Market.

    BinaryOption represents a prediction market token (YES or NO).

    Args:
        market: Market object from markets.py
        outcome: "YES" or "NO"

    Returns:
        BinaryOption instrument configured for Polymarket

    Notes:
        - Price precision: 4 decimals ($0.0001)
        - Size precision: 2 decimals (0.01 shares)
        - Min order value: $0.50 (Polymarket requirement)
        - Currency: USDC
    """
    instrument_id = create_instrument_id(market, outcome)

    # Token ID (used by execution adapter)
    token_id = market.yes_token_id if outcome == "YES" else market.no_token_id

    # Timestamps in nanoseconds (Nautilus requirement)
    activation_ns = market.start_timestamp * 1_000_000_000
    expiration_ns = market.end_timestamp * 1_000_000_000

    # Create BinaryOption
    instrument = BinaryOption(
        instrument_id=instrument_id,
        raw_symbol=Symbol(token_id),  # Store token_id in raw_symbol for adapter
        asset_class=AssetClass.ALTERNATIVE,  # Prediction markets
        currency=USDC,
        activation_ns=activation_ns,
        expiration_ns=expiration_ns,
        price_precision=4,  # $0.0001 (Polymarket standard)
        size_precision=2,   # 0.01 shares
        price_increment=Price.from_str("0.0001"),
        size_increment=Quantity.from_str("0.01"),
        multiplier=Quantity.from_int(1),  # 1:1 share to payout
        lot_size=Quantity.from_int(1),
        # Binary options don't have strike price
        strike_price=None,
        kind=OptionKind.CALL,  # YES = CALL (pays if event occurs)
        ts_event=activation_ns,
        ts_init=activation_ns,
        # Additional metadata
        info={
            "market_id": market.market_id,
            "token_id": token_id,
            "outcome": outcome,
            "asset": market.asset,
            "slug": market.slug,
            "min_order_value": 0.50,  # Polymarket minimum
        }
    )

    return instrument


def get_token_id_from_instrument(instrument: BinaryOption) -> str:
    """
    Extract token_id from instrument.

    Args:
        instrument: BinaryOption instrument

    Returns:
        Polymarket token_id
    """
    return instrument.info.get("token_id")


def get_market_id_from_instrument(instrument: BinaryOption) -> str:
    """
    Extract market_id from instrument.

    Args:
        instrument: BinaryOption instrument

    Returns:
        Polymarket market_id
    """
    return instrument.info.get("market_id")


class InstrumentProvider:
    """
    Manages instrument creation and caching for Polymarket markets.

    Handles:
    - Instrument creation from Markets
    - Caching by token_id and InstrumentId
    - Lookups and conversions
    """

    def __init__(self):
        self._instruments: Dict[InstrumentId, BinaryOption] = {}
        self._token_to_instrument: Dict[str, BinaryOption] = {}

    def add_market(self, market: Market) -> tuple[BinaryOption, BinaryOption]:
        """
        Add a market and create both YES and NO instruments.

        Args:
            market: Market object

        Returns:
            Tuple of (yes_instrument, no_instrument)
        """
        # Create instruments
        yes_inst = create_instrument_from_market(market, "YES")
        no_inst = create_instrument_from_market(market, "NO")

        # Cache
        self._instruments[yes_inst.id] = yes_inst
        self._instruments[no_inst.id] = no_inst
        self._token_to_instrument[market.yes_token_id] = yes_inst
        self._token_to_instrument[market.no_token_id] = no_inst

        return yes_inst, no_inst

    def get_by_id(self, instrument_id: InstrumentId) -> Optional[BinaryOption]:
        """Get instrument by InstrumentId."""
        return self._instruments.get(instrument_id)

    def get_by_token_id(self, token_id: str) -> Optional[BinaryOption]:
        """Get instrument by Polymarket token_id."""
        return self._token_to_instrument.get(token_id)

    def get_all(self) -> list[BinaryOption]:
        """Get all instruments."""
        return list(self._instruments.values())

    def remove_by_id(self, instrument_id: InstrumentId):
        """Remove instrument by InstrumentId."""
        if instrument_id in self._instruments:
            instrument = self._instruments[instrument_id]
            token_id = get_token_id_from_instrument(instrument)

            del self._instruments[instrument_id]
            if token_id in self._token_to_instrument:
                del self._token_to_instrument[token_id]

    def clear(self):
        """Clear all instruments."""
        self._instruments.clear()
        self._token_to_instrument.clear()


# Singleton instance
_provider = InstrumentProvider()


def get_instrument_provider() -> InstrumentProvider:
    """Get the global InstrumentProvider instance."""
    return _provider
