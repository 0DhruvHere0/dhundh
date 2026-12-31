import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhundh.models import lgbm
from dhundh.models import registry

def validate(models_dir):
    models_dir= Path(models_dir)
    metadata_path= models_dir/ "metadata.json"
    metadata= registry.load_metadata(metadata_path)
    if not metadata:
        raise FileNotFoundError(f"model metadata not found or invalid: {metadata_path}")
    if metadata.get("feature_names")!= lgbm.feature_names():
        raise ValueError("model metadata feature schema does not match the current inference schema")
    failures= []
    for horizon in (12, 24, 36):
        model_path= models_dir/ f"model_h{horizon}.txt"
        if not model_path.is_file() or model_path.stat().st_size== 0:
            failures.append(str(model_path))
            continue
        expected= metadata.get("model_checksums", {}).get(str(horizon))
        if not expected:
            failures.append(f"missing-checksum:{model_path}")
            continue
        if registry.file_checksum(model_path)!= expected:
            failures.append(f"checksum:{model_path}")
            continue
        try:
            registry.load_validated_horizon(models_dir, horizon)
        except Exception as error:
            failures.append(f"load:{model_path}:{error}")
    if failures:
        raise FileNotFoundError("invalid model artifacts: " + "; ".join(failures))
    return metadata

def main():
    parser= argparse.ArgumentParser(description="Validate Dhundh model files and metadata")
    parser.add_argument("--models-dir", default="models")
    args= parser.parse_args()
    metadata= validate(args.models_dir)
    print(f"validated horizons: {metadata.get('supported_horizons', [])}")

if __name__== "__main__":
    main()
