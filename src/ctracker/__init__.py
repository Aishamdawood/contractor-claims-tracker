"""Contractor performance and claims early-warning tracker."""

from .detect import Alert, alerts_until, scan
from .scorecard import scorecard
from .store import Store

__version__ = "0.1.0"
__all__ = ["Alert", "Store", "alerts_until", "scan", "scorecard"]
