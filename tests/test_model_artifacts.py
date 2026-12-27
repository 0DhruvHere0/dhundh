import hashlib
import tarfile

import pytest

from scripts import fetch_model_artifacts

def archive(path, files):
    for name, content in files.items():
        (path.parent/name).write_text(content)
    with tarfile.open(path, "w:gz") as output:
        for name in files:
            output.add(path.parent/name, arcname=name, recursive=False)

def test_fetch_requires_artifact_configuration(tmp_path):
    with pytest.raises(fetch_model_artifacts.ArtifactConfigurationError, match="DHUNDH_MODEL_ARTIFACT_URL"):
        fetch_model_artifacts.artifact_configuration(None, "abc")
    with pytest.raises(fetch_model_artifacts.ArtifactConfigurationError, match="DHUNDH_MODEL_ARTIFACT_SHA256"):
        fetch_model_artifacts.artifact_configuration("https://example.invalid/model.tar.gz", None)

def test_fetch_rejects_checksum_mismatch(tmp_path):
    path= tmp_path/"models.tar.gz"
    archive(path, {name: name for name in fetch_model_artifacts.MODEL_FILES})
    with pytest.raises(fetch_model_artifacts.ArtifactChecksumError, match="checksum mismatch"):
        fetch_model_artifacts.install_archive(path.as_uri(), "0"*64, tmp_path/"models")

def test_fetch_rejects_invalid_archive(tmp_path):
    path= tmp_path/"models.tar.gz"
    path.write_bytes(b"not-an-archive")
    digest= hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(fetch_model_artifacts.ArtifactArchiveError):
        fetch_model_artifacts.install_archive(path.as_uri(), digest, tmp_path/"models")

def test_fetch_wraps_model_validation_failure(tmp_path, monkeypatch):
    path= tmp_path/"models.tar.gz"
    archive(path, {name: name for name in fetch_model_artifacts.MODEL_FILES})
    monkeypatch.setattr(fetch_model_artifacts, "validate", lambda path: (_ for _ in ()).throw(FileNotFoundError("missing model_h24.txt")))
    digest= hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(fetch_model_artifacts.ArtifactValidationError, match="missing model_h24"):
        fetch_model_artifacts.install_archive(path.as_uri(), digest, tmp_path/"models")

def test_fetch_extracts_only_expected_root_files(tmp_path, monkeypatch):
    path= tmp_path/"models.tar.gz"
    archive(path, {name: name for name in fetch_model_artifacts.MODEL_FILES})
    monkeypatch.setattr(fetch_model_artifacts, "validate", lambda path: {})
    digest= hashlib.sha256(path.read_bytes()).hexdigest()
    target= tmp_path/"models"
    fetch_model_artifacts.install_archive(path.as_uri(), digest, target)
    assert sorted(item.name for item in target.iterdir())== sorted(fetch_model_artifacts.MODEL_FILES)
