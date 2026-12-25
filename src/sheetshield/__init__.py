"""SheetShield: locally inspect and minimize spreadsheet data before sharing."""
from .core import ShieldError, scan, sanitize

__all__ = ["ShieldError", "scan", "sanitize"]
__version__ = "0.1.0"
