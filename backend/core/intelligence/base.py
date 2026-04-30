"""Base class for all intelligence data collectors."""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional


class IntelSource(ABC):
    """Base class for a single intelligence data source."""

    def __init__(self, name: str, weight: float = 1.0):
        self.name = name
        self.weight = weight  # Default weight in fusion
        self.last_run: Optional[datetime] = None
        self.last_error: Optional[str] = None

    @abstractmethod
    async def collect(self, symbols: list[str]) -> dict[str, float]:
        """Collect intelligence data for given symbols.

        Returns: dict[symbol, score] where score is -1.0 to 1.0
          > 0  = bullish / positive sentiment
          < 0  = bearish / negative sentiment
          0.0  = neutral / no data
        """
        ...

    def get_status(self) -> dict:
        return {
            "name": self.name,
            "weight": self.weight,
            "last_run": self.last_run.isoformat() if self.last_run else None,
            "last_error": self.last_error,
        }
