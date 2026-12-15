"""Validate all native Stata files against an independently checked Python run."""

from pathlib import Path
from verify import check_stata

if __name__ == "__main__":
    if not Path(__file__).with_name("SUCCESS.txt").exists():
        raise SystemExit("Run python run_all.py first.")
    check_stata()
