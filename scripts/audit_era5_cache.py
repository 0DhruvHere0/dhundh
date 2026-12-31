import argparse
import sys
from pathlib import Path

ROOT= Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dhundh import config
from dhundh.data_sources import era5
from dhundh.data_processing.era5_validation import audit_file


def audit_cache(start, end, cache_dir):
    rows= []
    for first, last, single, pressure, names in era5._cache_chunks(config.ERA5_LAT, config.ERA5_LON, start, end, config.ERA5_VARS, cache_dir):
        variables= ["u10" if name=="u" else "v10" if name=="v" else name for name in names]
        single_result= audit_file(single, variables, (), first, last)
        pressure_result= audit_file(pressure, ["t"], (925, 850), first, last)
        aligned= False
        if single_result["valid"] and pressure_result["valid"]:
            with era5._open_netcdf(single) as a, era5._open_netcdf(pressure) as b:
                a= era5._with_time_coordinate(a)
                b= era5._with_time_coordinate(b)
                aligned= a.time.equals(b.time) and single_result["grid_latitude"]==pressure_result["grid_latitude"] and single_result["grid_longitude"]==pressure_result["grid_longitude"]
        rows.append({"month": first.strftime("%Y-%m"), "single": single_result, "pressure": pressure_result, "aligned": aligned, "ready": aligned})
    return {"required_chunks": len(rows), "validated_chunks": sum(row["ready"] for row in rows), "chunks": rows}


def main():
    parser= argparse.ArgumentParser(description="Audit local ERA5 files without contacting CDS")
    parser.add_argument("--start", default= config.ERA5_START)
    parser.add_argument("--end", default= config.ERA5_END)
    parser.add_argument("--cache-dir", default= config.RAW_DIR)
    parser.add_argument("--output", default= "data/raw/era5_validation.json")
    args= parser.parse_args()
    report= audit_cache(args.start, args.end, args.cache_dir)
    era5._write_manifest(args.output, report)
    print(f"Validated {report['validated_chunks']}/{report['required_chunks']} chunks; report: {args.output}")


if __name__== "__main__":
    main()
