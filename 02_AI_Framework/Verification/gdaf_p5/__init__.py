"""GDAF P5 - Verification. Reuses the P4 safety helpers (read-only import, P4 is not modified)."""
import sys
from pathlib import Path

__version__ = "0.1.0"
_P4 = Path(__file__).resolve().parents[2] / "Review_Sandbox"
if str(_P4) not in sys.path:
    sys.path.insert(0, str(_P4))
