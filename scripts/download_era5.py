import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhundh import config
from dhundh.data_sources import era5

def main():
    parser= argparse.ArgumentParser(description="Download and validate cached ERA5 monthly files")
    parser.add_argument("--start", default= config.ERA5_START)
    parser.add_argument("--end", default= config.ERA5_END)
    parser.add_argument("--cache-dir", default= config.RAW_DIR)
    parser.add_argument("--manifest", default= era5.DOWNLOAD_MANIFEST)
    args= parser.parse_args()
    paths= era5.download_cached(start= args.start, end= args.end, cache_dir= args.cache_dir, manifest_path= args.manifest)
    print(f"validated {len(paths)} ERA5 files")

if __name__== "__main__":
    main()
