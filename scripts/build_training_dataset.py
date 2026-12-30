import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhundh import config
from dhundh.data_processing import era5
from dhundh.data_processing import observations
from dhundh.data_processing.training_data import build_training_frame
from dhundh.data_processing.training_data import save_training_frame
from dhundh.data_processing.training_data import save_dataset_report
from scripts.audit_era5_cache import audit_cache

def main():
    parser= argparse.ArgumentParser()
    parser.add_argument("--start", default= config.ERA5_START)
    parser.add_argument("--end", default= config.ERA5_END)
    parser.add_argument("--output", default= "data/processed/training_dataset.parquet")
    args= parser.parse_args()
    audit= audit_cache(args.start, args.end, config.RAW_DIR)
    if audit["validated_chunks"]!=audit["required_chunks"]:
        missing= [chunk["month"] for chunk in audit["chunks"] if not chunk["ready"]]
        raise SystemExit(f"ERA5 cache is incomplete or invalid for: {', '.join(missing)}. Run scripts/audit_era5_cache.py for details.")
    dataset= era5.load_dataset(start= args.start, end= args.end)
    visibility= observations.load_cached_winters(args.start, args.end)
    frame= build_training_frame(dataset, visibility)
    save_training_frame(frame, args.output)
    save_dataset_report(frame, Path(args.output).with_suffix(".report.json"))
    print(f"wrote {len(frame)} issue-time rows to {args.output}")

if __name__== "__main__":
    main()
