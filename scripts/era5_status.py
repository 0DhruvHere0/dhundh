import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhundh import config
from dhundh.data_sources import era5

def status(start, end, cache_dir, manifest_path):
    cache_dir= Path(cache_dir)
    manifest_path= Path(manifest_path)
    manifest= json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    chunks= era5._cache_chunks(config.ERA5_LAT, config.ERA5_LON, start, end, config.ERA5_VARS, cache_dir)
    rows= []
    for chunk_start, chunk_end, single_path, pressure_path, single_names in chunks:
        single_required= ["u10" if name=="u" else "v10" if name=="v" else name for name in single_names]
        single_valid= era5.validate_netcdf(single_path, single_required, start= chunk_start, end= chunk_end)
        pressure_valid= era5.validate_netcdf(pressure_path, ["t"], [925, 850], chunk_start, chunk_end)
        rows.append({"month": chunk_start.strftime("%Y-%m"), "single_valid": single_valid, "pressure_valid": pressure_valid, "ready": single_valid and pressure_valid, "single_path": str(single_path), "pressure_path": str(pressure_path)})
    manifest_states= Counter(item.get("status", "unknown") for item in manifest.values())
    return {"required_months": len(rows), "validated_single_months": sum(row["single_valid"] for row in rows), "validated_pressure_months": sum(row["pressure_valid"] for row in rows), "fully_validated_months": sum(row["ready"] for row in rows), "missing_months": [row["month"] for row in rows if not row["ready"]], "manifest_states": dict(manifest_states), "pending_requests": sum(manifest_states[state] for state in ("submitting", "accepted", "running", "download_pending")), "failed_requests": manifest_states.get("failed", 0), "downloaded_bytes": sum(path.stat().st_size for row in rows for path in (Path(row["single_path"]), Path(row["pressure_path"])) if path.is_file()), "m3_ready": all(row["ready"] for row in rows)}

def remote_status(request_id, manifest, client):
    remote= client.get_remote(request_id)
    matches= [entry["target"] for entry in manifest.values() if entry.get("dataset")==remote.collection_id and entry.get("request")==remote.request]
    return {"request_id": request_id, "dataset": remote.collection_id, "status": remote.status, "matching_targets": matches}

def main():
    parser= argparse.ArgumentParser(description="Report ERA5 cache readiness without contacting CDS")
    parser.add_argument("--start", default=config.ERA5_START)
    parser.add_argument("--end", default=config.ERA5_END)
    parser.add_argument("--cache-dir", default=config.RAW_DIR)
    parser.add_argument("--manifest", default=era5.DOWNLOAD_MANIFEST)
    parser.add_argument("--request-id", action="append", default=[], help="Check an existing CDS request without submitting or downloading")
    args= parser.parse_args()
    report= status(args.start, args.end, args.cache_dir, args.manifest)
    if args.request_id:
        client= era5._client()
        manifest= era5._read_manifest(args.manifest)
        report["remote_requests"]= []
        for request_id in args.request_id:
            try:
                report["remote_requests"].append(remote_status(request_id, manifest, client))
            except Exception as error:
                report["remote_requests"].append({"request_id": request_id, "error_type": type(error).__name__})
    print(json.dumps(report, indent= 2))

if __name__== "__main__":
    main()
