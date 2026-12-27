import argparse
import hashlib
import os
import shutil
import sys
import tarfile
import tempfile
import urllib.request
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.package_model_artifacts import MODEL_FILES
from scripts.validate_model_artifacts import validate

class ArtifactError(RuntimeError):
    code= "artifact_error"

class ArtifactConfigurationError(ArtifactError):
    code= "configuration_missing"

class ArtifactDownloadError(ArtifactError):
    code= "download_failed"

class ArtifactHTTPError(ArtifactDownloadError):
    code= "http_error"

class ArtifactArchiveError(ArtifactError):
    code= "invalid_archive"

class ArtifactChecksumError(ArtifactError):
    code= "checksum_mismatch"

class ArtifactValidationError(ArtifactError):
    code= "model_validation_failed"

def artifact_configuration(url, expected_sha256):
    missing= []
    if not url:
        missing.append("DHUNDH_MODEL_ARTIFACT_URL")
    if not expected_sha256:
        missing.append("DHUNDH_MODEL_ARTIFACT_SHA256")
    if missing:
        raise ArtifactConfigurationError(", ".join(missing))

def checksum(path):
    digest= hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024* 1024), b""):
            digest.update(block)
    return digest.hexdigest()

def download(url, destination):
    scheme= urlparse(url).scheme.lower()
    if scheme not in {"https", "http", "file"}:
        raise ArtifactDownloadError("artifact URL must use https")
    try:
        with urllib.request.urlopen(url, timeout=60) as response, Path(destination).open("wb") as handle:
            shutil.copyfileobj(response, handle)
    except HTTPError as error:
        if error.code in {401, 403}:
            raise ArtifactHTTPError(f"artifact server rejected authentication (HTTP {error.code})") from error
        if error.code== 404:
            raise ArtifactHTTPError("artifact URL was not found (HTTP 404)") from error
        raise ArtifactHTTPError(f"artifact server returned HTTP {error.code}") from error
    except (URLError, TimeoutError, OSError) as error:
        raise ArtifactDownloadError(f"artifact download failed: {type(error).__name__}") from error

def extract_safe(archive_path, destination):
    destination= Path(destination).resolve()
    try:
        with tarfile.open(archive_path, "r:gz") as archive:
            members= archive.getmembers()
            names= {member.name for member in members}
            if names != set(MODEL_FILES) or any(member.isdir() or Path(member.name).name!=member.name for member in members):
                raise ArtifactArchiveError("model archive must contain exactly the four files at its root")
            for member in members:
                target= (destination/member.name).resolve()
                if destination not in target.parents:
                    raise ArtifactArchiveError("model archive contains an unsafe path")
            archive.extractall(destination)
    except ArtifactArchiveError:
        raise
    except (OSError, tarfile.TarError) as error:
        raise ArtifactArchiveError("model archive is not a readable gzip tar archive") from error

def install_archive(url, expected_sha256, models_dir):
    models_dir= Path(models_dir)
    with tempfile.TemporaryDirectory(prefix="dhundh-models-") as temporary:
        archive_path= Path(temporary)/"models.tar.gz"
        download(url, archive_path)
        actual= checksum(archive_path)
        if actual.lower()!= expected_sha256.lower():
            raise ArtifactChecksumError("model archive checksum mismatch")
        extracted= Path(temporary)/"extracted"
        extracted.mkdir()
        extract_safe(archive_path, extracted)
        try:
            validate(extracted)
        except (FileNotFoundError, ValueError, RuntimeError) as error:
            raise ArtifactValidationError(str(error)) from error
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
    try:
        artifact_configuration(args.url, args.sha256)
        install_archive(args.url, args.sha256, args.models_dir)
    except ArtifactError as error:
        if error.code== "configuration_missing":
            raise SystemExit(f"artifact configuration missing: {error}") from error
        raise SystemExit(f"{error.code}: {error}") from error
    print(f"installed validated model artifacts in {args.models_dir}")

if __name__== "__main__":
    main()
