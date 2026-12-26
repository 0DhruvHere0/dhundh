import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhundh import config
from dhundh.data_processing import era5
from dhundh.data_processing import observations
from dhundh.data_processing.training_data import build_training_frame
from dhundh.data_processing.training_data import save_training_frame

def main():
    parser= argparse.ArgumentParser()
    parser.add_argument("--start", default= config.ERA5_START)
    parser.add_argument("--end", default= config.ERA5_END)
    parser.add_argument("--output", default= "data/processed/training_dataset.parquet")
    args= parser.parse_args()
    dataset= era5.load_dataset(start= args.start, end= args.end)
    visibility= observations.load_hourly(args.start, args.end)
    frame= build_training_frame(dataset, visibility)
    save_training_frame(frame, args.output)
    print(f"wrote {len(frame)} issue-time rows to {args.output}")

if __name__== "__main__":
    main()
