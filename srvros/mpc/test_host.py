"""Check MPC with retained GMP and MPFR builds."""
from pathlib import Path
import sys

from stage import CACHE, stage

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gmp"))
from check_static import check

if __name__ == "__main__":
    check(stage, CACHE, "mpc", ["mpfr", "gmp"])
