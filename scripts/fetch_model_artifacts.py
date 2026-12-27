import argparse
import hashlib
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.package_model_artifacts import MODEL_FILES
from scripts.validate_model_artifacts import validate

def checksum(path):
    digest= hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024* 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def download(url, destination):
    with urllib.request.urlopen(url, timeout=60) as response, Path(destination).open("wb") as handle:
        shutil.copyfileobj(response, handle)

def extract_safe(archive_path, destination):
    destination= Path(destination).resolve()
    with tarfile.open(archive_path, "r:gz") as archive:
        members= archive.getmembers()
        names= {member.name for member in members}
        if names != set(MODEL_FILES) or any(member.isdir() or Path(member.name).name!=member.name for member in members):
            raise ValueError("model archive must contain exactly the four files at its root")
        for member in members:
            target= (destination/member.name).resolve()
            if destination not in target.parents:
                raise ValueError("model archive contains an unsafe path")
        archive.extractall(destination)

def install_archive(url, expected_sha256, models_dir):
    models_dir= Path(models_dir)
    with tempfile.TemporaryDirectory(prefix="dhundh-models-") as temporary:
        archive_path= Path(temporary)/"models.tar.gz"
        download(url, archive_path)
        actual= checksum(archive_path)
        if actual.lower()!= expected_sha256.lower():
            raise ValueError(f"model archive checksum mismatch: expected {expected_sha256}, got {actual}")
        extracted= Path(temporary)/"extracted"
        extracted.mkdir()
        extract_safe(archive_path, extracted)
        validate(extracted)
        models_dir.mkdir(parents=True, exist_ok=True)
        for name in MODEL_FILES:
            temporary_target= models_dir/f".{name}.tmp"
            shutil.copyfile(extracted/name, temporary_target)
            os.replace(temporary_target, models_dir/name)
    return models_dir

def main():
    parser= argparse.ArgumentParser(description="Fetch and install an approved Dhundh model artifact bundle")
    parser.add_argument("--url", default= os.environ.get("DHUNDH_MODEL_ARTIFACT_URL"))
    parser.add_argument("--sha256", default= os.environ.get("DHUNDH_MODEL_ARTIFACT_SHA256"))
    parser.add_argument("--models-dir", default="models")
    args= parser.parse_args()
    if not args.url or not args.sha256:
        raise SystemExit("model artifact configuration missing: set DHUNDH_MODEL_ARTIFACT_URL and DHUNDH_MODEL_ARTIFACT_SHA256")
    install_archive(args.url, args.sha256, args.models_dir)
    print(f"installed validated model artifacts in {args.models_dir}")

if __name__== "__main__":
    main()
