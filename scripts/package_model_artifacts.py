import argparse
import hashlib
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.validate_model_artifacts import validate

MODEL_FILES= ("model_h12.txt", "model_h24.txt", "model_h36.txt", "metadata.json")

def checksum(path):
    digest= hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024* 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def package(models_dir, output):
    models_dir= Path(models_dir)
    validate(models_dir)
    output= Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(output, "w:gz") as archive:
        for name in MODEL_FILES:
            archive.add(models_dir/name, arcname=name, recursive=False)
    return output, checksum(output)

def main():
    parser= argparse.ArgumentParser(description="Package validated Dhundh model artifacts")
    parser.add_argument("--models-dir", default="models")
    parser.add_argument("--output", default="models/dhundh-models.tar.gz")
    args= parser.parse_args()
    output, digest= package(args.models_dir, args.output)
    print(f"artifact={output}")
    print(f"sha256={digest}")

if __name__== "__main__":
    main()
