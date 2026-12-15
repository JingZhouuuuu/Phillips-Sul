"""Run the complete Python pipeline with the current interpreter."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--prepare-only", action="store_true", help="Create the two Stata inputs and stop."
    )
    args = parser.parse_args()
    if sys.flags.optimize:
        raise SystemExit("Use normal Python mode so all validation checks run.")
    inputs = (ROOT / "INPUT_SHA256.txt").read_text(encoding="utf-8").splitlines()
    missing = [line.split("  ", 1)[1] for line in inputs if not (ROOT / line.split("  ", 1)[1]).is_file()]
    if missing:
        raise SystemExit("Local inputs required (see DATA_SOURCES.md). For the public release run python verify_public.py. Missing files: " + ", ".join(missing))
    for line in inputs:
        digest, path = line.split("  ", 1)
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
            raise SystemExit("Input differs from the published research version: " + path)
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    marker = ROOT / "SUCCESS.txt"
    marker.unlink(missing_ok=True)
    files = ["01_preprocess.py", "02_empirical.py", "03_audit.py", "04_tables.py", "05_figures.py"]
    for script in files:
        print("Running", script, flush=True)
        subprocess.run(
            [sys.executable, "-X", "utf8", str(ROOT / script)], check=True, env=env, cwd=ROOT
        )
        if args.prepare_only:
            return
    for name in [
        "tables/appendix.xlsx",
        "figures/python/figure2_horizontal.png",
        "figures/python/figure2_horizontal.pdf",
        "tables/parcel_imputation.xlsx",
        "tables/empirical_results.xlsx",
        *[f"figures/python/figure{i}.{ext}" for i in [1, 2, 3] for ext in ["pdf", "png"]],
    ]:
        if (ROOT / name).stat().st_size < 100:
            raise RuntimeError(name)
    marker.write_text(
        "Python full run and independent validation completed. See checks/audit.json.\n",
        encoding="utf-8",
    )
    print("Verified Python outputs in", ROOT, flush=True)


if __name__ == "__main__":
    main()
