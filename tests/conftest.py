"""
tests/conftest.py
Configuration pytest — injection du path vers app/ pour tous les tests.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "app"))
