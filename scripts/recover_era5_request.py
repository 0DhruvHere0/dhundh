import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhundh import config
from dhundh.data_sources import era5


def downloader_running():
    processes= subprocess.run(["ps", "-axo", "pid=,command="], capture_output= True, text= True, check= True)
    for line in processes.stdout.splitlines():
        pid, _, command= line.strip().partition(" ")
        if pid != str(os.getpid()) and "scripts/download_era5.py" in command:
            return True
    return False


def main():
    parser= argparse.ArgumentParser(description="Recover a completed existing CDS request without submitting one")
    parser.add_argument("--request-id", required= True)
    parser.add_argument("--target", required= True)
    parser.add_argument("--manifest", default= era5.DOWNLOAD_MANIFEST)
    parser.add_argument("--cache-dir", default= config.RAW_DIR)
    args= parser.parse_args()
    if downloader_running():
        raise SystemExit("Downloader is running; do not recover concurrently with its manifest writes.")
    target= Path(args.target)
    manifest= era5._read_manifest(args.manifest)
    matches= [entry for entry in manifest.values() if Path(entry["target"])==target]
    if len(matches)!=1:
        raise SystemExit("Target must identify exactly one existing manifest entry.")
    entry= matches[0]
    for start, end, single, pressure, names in era5._cache_chunks(config.ERA5_LAT, config.ERA5_LON, config.ERA5_START, config.ERA5_END, config.ERA5_VARS, args.cache_dir):
        if target==single and entry["dataset"]==era5.SINGLE_DATASET:
            variables= ["u10" if name=="u" else "v10" if name=="v" else name for name in names]
            levels= ()
            break
        if target==pressure and entry["dataset"]==era5.PRESSURE_DATASET:
            variables, levels= ["t"], (925, 850)
            break
    else:
        raise SystemExit("Target is outside the configured ERA5 acquisition plan.")
    try:
        path= era5.recover_request(entry["dataset"], entry["request"], target, args.request_id, variables, levels, start, end, args.manifest)
    except Exception as error:
        raise SystemExit(f"Recovery failed ({type(error).__name__}); inspect the manifest and CDS request status.") from None
    print(f"Recovered and validated {path}")


if __name__== "__main__":
    main()
